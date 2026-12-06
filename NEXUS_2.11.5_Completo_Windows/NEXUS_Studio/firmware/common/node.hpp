#pragma once
#include <algorithm>
#include <WiFi.h>
#include <ESPmDNS.h>
#include <ArduinoOTA.h>
#include <driver/gpio.h>
#include <esp_task_wdt.h>
#include <esp_idf_version.h>
#include <esp_timer.h>
#include <atomic>
#include <esp_system.h>
#include "safety.hpp"
#include "wire.hpp"
#include "microphone.hpp"
#include "provision.hpp"

#ifndef NEXUS_DEFAULT_ACTIVE_LOW
#define NEXUS_DEFAULT_ACTIVE_LOW 1
#endif
static OutputBank bank;
static Microphone mic;
static Credentials saved{};
static uint8_t wifiIndex=0, wifiAttempts=0;
static constexpr uint32_t wifiTrialMs=10000;
static bool services=false, ota=false, updating=false;
static uint32_t lastPing, pingSeq, lastCtl, lastSet, lastKeys, lastReport, otaAt, downAt, retryAt, resetAt;
static uint32_t buttonAt=0;
static uint8_t lastResult, lastOp, painted=255;
static bool haveSaved=false, watchdogReady=false, forceSetup=false;
static_assert(sizeof(NX_WIFI_SSID)<=33 && sizeof(NX_WIFI_PASSWORD)<=65,"Credenziali Wi-Fi troppo lunghe");
static constexpr uint16_t PORT=42170;
#if NX_ROLE == 1
// Task esp_timer indipendente dal loop Wi-Fi. Può solo diseccitare CH7.
static esp_timer_handle_t fogCut=nullptr;
static std::atomic<uint32_t> fogIdle{1};
static void cutFog(void*) { gpio_set_level((gpio_num_t)OUTPUT_PINS[6],fogIdle.load()); }
#endif
static void drive(bool force=false) {
  uint8_t changed=force ? 255 : painted ^ bank.mask;
  for(size_t i=0;i<sizeof(OUTPUT_PINS)/sizeof(int);++i) if(changed & (1u<<i)) {
    bool on=bank.mask & (1u<<i);
    gpio_set_level((gpio_num_t)OUTPUT_PINS[i],(bank.cfg.flags&1) ? !on : on);
  }
  painted=bank.mask;
}
static void applyConfig() {
#if NX_ROLE == 1
  fogIdle.store((bank.cfg.flags&1)?1u:0u);
#endif
  bank.allowed=NX_ROLE==1 ? 0xbf : uint8_t(0x02 | ((bank.cfg.flags&2)?1:0));
  mic.noise=prefs.getUShort(bank.cfg.mic==2?"noise_adc":"noise_i2s",0);
  drive(true);
}
static void cancelCut() {
#if NX_ROLE == 1
  if(fogCut) esp_timer_stop(fogCut);
#endif
}
static void stopOutputs(uint32_t now) { bank.off(now); drive(); cancelCut(); }
static void releaseOwner(uint32_t now) {
  stopOutputs(now); mic.stop(); session=0; epoch=nonce();
  pingSeq=lastCtl=lastSet=lastKeys=stateSeq=0;
}
static void report() {
  if(!session) return;
  uint8_t flags=(bank.armed?1:0)|((bank.cfg.flags&1)?2:0)|((bank.cfg.flags&2)?4:0)|
                (mic.mode?8:0)|(ota?16:0)|(mic.calibrating?32:0);
  State s{pingSeq,bank.mask,flags,int8_t(WiFi.RSSI()),bank.cfg.mic,bank.cfg.gap,
          bank.cfg.fogMax,bank.cfg.pause,bank.cfg.lease,bank.remaining(millis()),mic.overruns,mic.noise};
  sendTo(owner,ownerPort,STATE,session,++stateSeq,&s,sizeof(s));
  lastReport=millis();
}
static void acknowledge(uint32_t seq,uint8_t op,uint8_t code) {
  uint8_t data[2]={op,code}; sendTo(owner,ownerPort,ACK,session,seq,data,2);
}
static uint8_t control(const Header& h,const uint8_t* d,size_t n,uint32_t now) {
  switch(h.op) {
    case OFF:
      stopOutputs(now); lastSet=std::max(lastSet,h.seq); return 0;
    case ARM:
      if(n || ota || resetAt || mic.calibrating || !watchdogReady) return 2;
      if(!bank.armed) {bank.target=0; bank.armed=true;}
      lastSet=std::max(lastSet,h.seq); return 0;
    case FOG: {
      if(NX_ROLE!=1 || n!=3) return 3;
      uint16_t ms; memcpy(&ms,d,2);
      uint8_t rc=bank.fog(ms,d[2]==1,now);
#if NX_ROLE == 1
      if(!rc && (!fogCut || esp_timer_start_once(fogCut,uint64_t(ms)*1000)!=ESP_OK)) {
        bank.stopFog(now); return 5;
      }
#endif
      drive(); return rc;
    }
    case FOGSTOP: bank.stopFog(now); drive(); cancelCut(); return 0;
    case FOGHOLD: {
      if(NX_ROLE!=1 || n!=1 || d[0]>1) return 3;
      uint8_t rc=bank.holdFog(d[0]!=0,now);
      if(!rc || !d[0]) cancelCut();
      drive();return rc;
    }
    case CONFIG: {
      if(n!=sizeof(Limits) || ota) return 2;
      Limits next; memcpy(&next,d,n);
      if(!next.valid()) return 3;
      if(bank.armed && ((bank.mask&64) || next.flags!=bank.cfg.flags || next.mic!=bank.cfg.mic ||
          next.gap!=bank.cfg.gap || next.lease!=bank.cfg.lease)) return 2;
      if(memcmp(&next,&bank.cfg,n)) {
        if(prefs.putBytes("limits",&next,n)!=n) return 5;
        bool onlyFog = next.flags==bank.cfg.flags && next.mic==bank.cfg.mic &&
                       next.gap==bank.cfg.gap && next.lease==bank.cfg.lease;
        bank.cfg=next;
        if(!onlyFog) {mic.stop();applyConfig();}
      }
      return 0;
    }
    case STREAM:
      if(n!=1 || d[0]>1 || ota) return 3;
      if(!d[0]) {mic.stop(); return 0;}
      if(!bank.cfg.mic) return 3;
      return mic.mode==bank.cfg.mic || mic.start(bank.cfg.mic) ? 0 : 5;
    case CALIBRATE: {
      if(n || bank.armed || ota || mic.calibrating) return 2;
      if(!bank.cfg.mic) return 3;
      bool temp=mic.mode==0;
      if(temp && !mic.start(bank.cfg.mic)) return 5;
      mic.calibrate(temp);return 0;
    }
    case RESETCREDS:
      if(bank.armed || ota) return 2;
      if(prefs.putBool("wifiSetup",true)!=1) return 5;
      WiFi.setAutoReconnect(false); resetAt=now|1u; return 0;
    case OTAWINDOW:
      if(bank.armed || resetAt) return 2;
      mic.stop(); if(!ota) ArduinoOTA.begin(); ota=true; otaAt=now; return 0;
    default: return 3;
  }
}
static void receive(uint32_t now) {
  int n=udp.parsePacket();
  if(!n) return;
  uint8_t buf[160];
  if(n>int(sizeof(buf))) {udp.flush();return;}
  if(udp.read(buf,n)!=n || !authentic(buf,n)) return;
  Header h; memcpy(&h,buf,sizeof(h));
  if(memcmp(h.magic,"NXL2",4) || h.version!=2 || h.role!=NX_ROLE || h.reserved) return;
  IPAddress ip=udp.remoteIP(); uint16_t port=udp.remotePort();
  if(h.op==DISC) {
    // Conserva il marcatore anche nel binario, per il controllo ruolo pre-OTA.
    static const char id[]=NX_MARK;
    sendTo(ip,port,HELLO,h.session,h.seq,id,sizeof(id)-1); return;
  }
  if(h.epoch!=epoch || !h.session) return;
  if(h.op==OPEN && !session) {
    session=h.session; owner=ip; ownerPort=port; lastPing=now;
  }
  if(h.session!=session || ip!=owner || port!=ownerPort) return;
  size_t len=n-sizeof(h)-TAG; const uint8_t* d=buf+sizeof(h);
  if(h.op==OPEN) {report();return;}
  if(h.op==PING) {
    if(h.seq>pingSeq) {pingSeq=h.seq; lastPing=now;report();} return;
  }
  if(h.op==KEYS) {
    if(bank.armed && !ota && len==1 && h.seq>lastKeys) {
      lastKeys=h.seq;
      uint8_t next=d[0] & (NX_ROLE==1 ? uint8_t(0xbf) : uint8_t(3));
      next &= bank.allowed;
      uint8_t released=bank.held & ~next;
      bank.target &= uint8_t(~(bank.held|next));
      bank.held=next;
      bank.releaseMask=(bank.releaseMask & ~next) | (released & bank.mask);
      bank.tick(now);drive();
    }
    return;
  }
  if(h.op==SET) {
    if(len==1 && h.seq>lastSet && bank.armed && !ota) {
      lastSet=h.seq; bank.target=d[0] & bank.allowed;
    }
    return;
  }
  if(h.seq==lastCtl && h.op==lastOp) { acknowledge(h.seq,h.op,lastResult);return; }
  if(h.seq<=lastCtl) return;
  lastCtl=h.seq; lastOp=h.op; lastResult=control(h,d,len,now);
  acknowledge(h.seq,h.op,lastResult); report();
}
static void nodeSetup() {
  Serial.begin(115200);
  Serial.printf("\n[NEXUS] Boot %s\n", NX_NAME);
  prefs.begin("nexus2",false);
  bank.cfg.flags=(NEXUS_DEFAULT_ACTIVE_LOW?1:0)|(NX_ROLE==2?2:0);
  bank.cfg.mic=NX_ROLE==2?1:0;
  Limits stored;
  if(prefs.getBytesLength("limits")==sizeof(stored) &&
     prefs.getBytes("limits",&stored,sizeof(stored))==sizeof(stored) && stored.valid()) bank.cfg=stored;
  if(NX_ROLE==2 && !prefs.getBool("mobile21",false)) {
    bank.cfg.flags|=2;
    if(prefs.putBytes("limits",&bank.cfg,sizeof(bank.cfg))==sizeof(bank.cfg)) prefs.putBool("mobile21",true);
  }
#if NX_ROLE == 1 || NX_ROLE == 2
  if(!prefs.getBool("nodeSpeed27",false)) {
    // Prior UI never offered a responsive factory default. 340 ms is a
    // conservative mechanical contact interval; keyboard has separate path.
    if(bank.cfg.gap==1000) {
      bank.cfg.gap=340;
      prefs.putBytes("limits",&bank.cfg,sizeof(bank.cfg));
    }
    prefs.putBool("nodeSpeed27",true);
  }
#endif
  // Precarica il livello inattivo nel latch prima di abilitare l'uscita.
  applyConfig();
  gpio_config_t outputs{};
  outputs.mode=GPIO_MODE_OUTPUT; outputs.intr_type=GPIO_INTR_DISABLE;
  for(int pin:OUTPUT_PINS) outputs.pin_bit_mask|=1ULL<<pin;
  gpio_config(&outputs); // seleziona la funzione GPIO nel mux dopo il preload.
#if NX_ROLE == 1
  esp_timer_create_args_t timer{};timer.callback=cutFog;timer.name="nexus-fog";
  esp_timer_create(&timer,&fogCut);
#endif
  pinMode(0,INPUT_PULLUP);
  // Arduino-ESP32 2.x (IDF 4) e 3.x (IDF 5): stesso timeout e panic.
#if ESP_IDF_VERSION_MAJOR >= 5
  esp_task_wdt_config_t wdt_config{};
  wdt_config.timeout_ms=6000;
  wdt_config.idle_core_mask=(1u << portNUM_PROCESSORS)-1u;
  wdt_config.trigger_panic=true;
  esp_err_t wdt_rc=esp_task_wdt_init(&wdt_config);
  if(wdt_rc==ESP_ERR_INVALID_STATE) wdt_rc=esp_task_wdt_reconfigure(&wdt_config);
  if(wdt_rc!=ESP_OK) Serial.printf("[NEXUS] WDT config: %d\n", int(wdt_rc));
#else
  esp_task_wdt_init(6,true);
#endif
  watchdogReady=esp_task_wdt_status(nullptr)==ESP_OK || esp_task_wdt_add(nullptr)==ESP_OK;
  Serial.printf("[NEXUS] Watchdog: %s\n",watchdogReady?"OK":"ERRORE - uscite bloccate");
  WiFi.persistent(false); WiFi.mode(WIFI_STA); WiFi.setHostname(NX_NAME);
  WiFi.setSleep(false); WiFi.setAutoReconnect(false); epoch=nonce();
  // Migrate the single Wi-Fi profile from 2.2 without erasing flash.
  if(prefs.getBytesLength("wifilist")!=sizeof(profiles) ||
     prefs.getBytes("wifilist",&profiles,sizeof(profiles))!=sizeof(profiles) || !profiles.valid()) {
    profiles=WifiProfiles{};
    if(prefs.getBytesLength("wifi")==sizeof(saved) && prefs.getBytes("wifi",&saved,sizeof(saved))==sizeof(saved))
      profiles.remember(saved);
  }
  forceSetup=prefs.getBool("wifiSetup",false);
  if(!profiles.count && sizeof(NX_WIFI_SSID)>1) {
    saved=Credentials{};memcpy(saved.ssid,NX_WIFI_SSID,sizeof(NX_WIFI_SSID));
    memcpy(saved.pass,NX_WIFI_PASSWORD,sizeof(NX_WIFI_PASSWORD));profiles.remember(saved);
  }
  haveSaved=profiles.count!=0;
  downAt=retryAt=millis();wifiIndex=0;wifiAttempts=0;
  if(haveSaved && !forceSetup){saved=profiles.entries[wifiIndex];Serial.printf("[NEXUS] Connessione Wi-Fi: %s\n",saved.ssid);WiFi.begin(saved.ssid,saved.pass);wifiAttempts=1;}else startProvision();
  ArduinoOTA.setHostname(NX_NAME); ArduinoOTA.setPort(3232);
  ArduinoOTA.setPassword(NX_OTA_PASSWORD); ArduinoOTA.setMdnsEnabled(false);
  ArduinoOTA.onStart([](){ updating=true; releaseOwner(millis()); });
  ArduinoOTA.onProgress([](unsigned int,unsigned int){ if(watchdogReady) esp_task_wdt_reset(); });
  ArduinoOTA.onError([](ota_error_t){ updating=false; stopOutputs(millis()); });
}
static void nodeLoop() {
  if(watchdogReady) esp_task_wdt_reset(); uint32_t now=millis();
  if(!digitalRead(0)) {
    if(!buttonAt) buttonAt=now;
    else if(elapsed(now,buttonAt)>5000) { stopOutputs(now); prefs.putBool("wifiSetup",true); ESP.restart(); }
  } else buttonAt=0;
  if(resetAt && elapsed(now,resetAt)>450 && int32_t(now-resetAt)>=0) ESP.restart();
  if(provisioning) {
    provisionTick(now);
    // Recupera la vecchia rete solo in assenza di utenti e tentativi di setup.
    if(haveSaved && !forceSetup && apStarted && !queued && !trying && !restartAfterJoin && progressCode==0 && WiFi.softAPgetStationNum()==0) {
      if(WiFi.status()==WL_CONNECTED && WiFi.SSID()==saved.ssid) ESP.restart();
      if(elapsed(now,retryAt)>60000 && WiFi.scanComplete()!=WIFI_SCAN_RUNNING) {
        wifiIndex=(wifiIndex+1)%profiles.count;saved=profiles.entries[wifiIndex];
        WiFi.disconnect(false,false);WiFi.begin(saved.ssid,saved.pass);retryAt=now;
      }
    }
    delay(2); return;
  }
  if(WiFi.status()!=WL_CONNECTED) {
    if(services) {
      releaseOwner(now); udp.stop(); MDNS.end(); if(ota) ArduinoOTA.end();
      ota=false; services=false; downAt=retryAt=now; wifiAttempts=1; WiFi.begin(saved.ssid,saved.pass);
    }
    if(elapsed(now,retryAt)>wifiTrialMs) {
      if(!haveSaved || wifiAttempts>=profiles.count) {stopOutputs(now);startProvision();}
      else {
        wifiIndex=(wifiIndex+1)%profiles.count;saved=profiles.entries[wifiIndex];++wifiAttempts;
        WiFi.disconnect(false,false);WiFi.begin(saved.ssid,saved.pass);retryAt=now;
        Serial.printf("[NEXUS] Tentativo rete salvata: %s\n",saved.ssid);
      }
    }
    delay(2);return;
  }
  if(!services) {
    if(!udp.begin(PORT)) {delay(10);return;}
    if(MDNS.begin(NX_NAME)) {
      MDNS.addService("nexus","udp",PORT);
      MDNS.addServiceTxt("nexus","udp","role",NX_ROLE_NAME);
    }
    services=true;
    Serial.printf("[NEXUS] ONLINE %s IP=%s\n",NX_NAME,WiFi.localIP().toString().c_str());
  }
  if(session && elapsed(now,lastPing)>bank.cfg.lease) releaseOwner(now);
  for(unsigned i=0;i<4;++i) receive(now);
  bank.tick(now);
  if(bank.mask!=painted){ drive(); report(); }
  if(ota) {
    ArduinoOTA.handle();
    if(!updating && elapsed(now,otaAt)>180000){ ArduinoOTA.end();ota=false; }
  }
  if(session && mic.mode) {
    int16_t block[Microphone::frames];
    if(mic.read(block)) sendTo(owner,ownerPort,AUDIO,session,mic.seq,block,sizeof(block));
    if(mic.measured) {
      prefs.putUShort(bank.cfg.mic==2?"noise_adc":"noise_i2s",mic.noise);
      mic.measured=false; if(mic.temporary) mic.stop(); report();
    }
  }
  if(session && elapsed(now,lastReport)>250) report();
  delay(1);
}
