#pragma once
#include <WebServer.h>
#include <Preferences.h>
#include <mbedtls/gcm.h>
#include <vector>
#include "wifi_profiles.hpp"

static Preferences prefs;
static WebServer web(80);
static WifiProfiles profiles;
static Credentials pending{};
static bool provisioning=false, trying=false, restartAfterJoin=false, apStarted=false, queued=false;
static uint32_t trialAt=0, joinedAt=0, apAt=0, lastScan=0;
static uint8_t progressCode=0;
static uint8_t challenge[12];
static bool challengeValid=false;
static uint32_t challengeAt=0;
static std::vector<String> networks;
static String escapeHTML(String s) {
  s.replace("&","&amp;"); s.replace("<","&lt;"); s.replace(">","&gt;");
  s.replace("\"","&quot;"); s.replace("'","&#39;"); return s;
}
static bool localAP() { return apStarted && web.client().localIP()==WiFi.softAPIP(); }
static bool checkAP() { if(localAP()) return true; web.send(403,"text/plain","Solo rete di configurazione"); return false; }
static bool submitCred(const uint8_t* s,size_t ns,const uint8_t* p,size_t np) {
  if(queued || trying || restartAfterJoin || !ns || ns>32 || np>64 || memchr(s,0,ns) || (np && memchr(p,0,np))) return false;
  pending=Credentials{}; memcpy(pending.ssid,s,ns); if(np) memcpy(pending.pass,p,np);
  queued=true; progressCode=1; return true;
}
static String hexEncode(const uint8_t* p,size_t n) {
  static const char digits[]="0123456789abcdef"; String s; s.reserve(n*2);
  for(size_t i=0;i<n;++i){s+=digits[p[i]>>4];s+=digits[p[i]&15];} return s;
}
static int hexDigit(char c) { if(c>='0'&&c<='9')return c-'0'; if(c>='a'&&c<='f')return c-'a'+10; if(c>='A'&&c<='F')return c-'A'+10;return -1; }
static bool unhex(const String& s,uint8_t* out,size_t n) {
  if(s.length()!=2*n)return false; for(size_t i=0;i<n;++i){int a=hexDigit(s[2*i]),b=hexDigit(s[2*i+1]);if(a<0||b<0)return false;out[i]=uint8_t(a*16+b);}return true;
}
static void startProvision() {
  if(provisioning)return;
  provisioning=true; apAt=millis(); lastScan=apAt;
  WiFi.setAutoReconnect(false); WiFi.disconnect(false,false); WiFi.mode(WIFI_AP_STA); WiFi.setSleep(false);
  web.on("/",HTTP_GET,[](){
    if(!checkAP())return;
    String page=F("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'><title>NEXUS Wi-Fi</title><style>body{background:#121923;color:#ecf4ff;font:18px system-ui;max-width:28em;margin:8vh auto;padding:1em}input,button{padding:.75em;margin:.4em 0;display:block;width:90%}</style><h1>NEXUS Wi-Fi</h1>");
    page+=NX_NAME; page+=F("<form action='/wifi' method=post><label>Rete Wi-Fi<input name=s list=n required maxlength=32></label><datalist id=n>");
    for(const String& n:networks)page+="<option value=\""+escapeHTML(n)+"\">";
    page+=F("</datalist><label>Password Wi-Fi<input name=p type=password maxlength=64></label><button>Collega scheda</button></form><a style='color:aqua' href='/'>Aggiorna elenco</a>");
    web.send(200,"text/html; charset=utf-8",page);
  });
  web.on("/wifi",HTTP_POST,[](){
    if(!checkAP())return; String s=web.arg("s"),p=web.arg("p");
    bool ok=submitCred((const uint8_t*)s.c_str(),s.length(),(const uint8_t*)p.c_str(),p.length());
    web.send(ok?202:400,"text/html; charset=utf-8",ok?"<meta http-equiv='refresh' content='2;url=/stato'>Connessione in corso.":"Dati non validi o scheda occupata.");
  });
  web.on("/stato",HTTP_GET,[](){
    if(!checkAP())return;
    const char* msg=progressCode==2?"Rete salvata. Ricollega il PC alla rete locale.":progressCode==3?"Connessione fallita. <a href='/'>Riprova</a>.":"<meta http-equiv='refresh' content='1'>Connessione in corso.";
    web.send(200,"text/html; charset=utf-8",msg);
  });
  web.on("/api/info",HTTP_GET,[](){
    if(!checkAP())return; esp_fill_random(challenge,sizeof(challenge)); challengeValid=true;challengeAt=millis();
    web.send(200,"text/plain",String(NX_NAME)+"\n"+hexEncode(challenge,sizeof(challenge)));
  });
  web.on("/api/status",HTTP_GET,[](){
    if(!checkAP())return; web.send(200,"text/plain",String(NX_NAME)+"\n"+String(progressCode)+"\n"+(progressCode==2?WiFi.localIP().toString():String("")));
  });
  web.on("/api/networks",HTTP_GET,[](){
    if(!checkAP())return; String data=String(NX_NAME)+"\n";
    for(const String& s:networks)data+=hexEncode((const uint8_t*)s.c_str(),s.length())+"\n";
    web.send(200,"text/plain",data);
  });
  web.on("/api/wifi",HTTP_POST,[](){
    if(!checkAP())return; String raw=web.arg("data"); size_t n=raw.length()/2;
    bool fresh=challengeValid && elapsed(millis(),challengeAt)<30000; challengeValid=false;
    uint8_t blob[114]{}, plain[98]{}, aad[]={'N','X','P','1',NX_ROLE}; bool ok=false;
    if(fresh && n>=18 && n<=sizeof(blob) && unhex(raw,blob,n)) {
      mbedtls_gcm_context g;mbedtls_gcm_init(&g);
      if(mbedtls_gcm_setkey(&g,MBEDTLS_CIPHER_ID_AES,NX_SETUP_KEY,256)==0 &&
         mbedtls_gcm_auth_decrypt(&g,n-16,challenge,12,aad,sizeof(aad),blob+n-16,16,blob,plain)==0 &&
         size_t(2+plain[0]+plain[1])==n-16)
        ok=submitCred(plain+2,plain[0],plain+2+plain[0],plain[1]);
      mbedtls_gcm_free(&g);
    }
    memset(plain,0,sizeof(plain)); web.send(ok?202:400,"text/plain",ok?"OK":"Credenziali, chiave o stato non validi");
  });
  apStarted=WiFi.softAP((String("NEXUS-")+NX_NAME).c_str(),NX_AP_PASSWORD);
  if(apStarted) {web.begin(); WiFi.scanNetworks(true,true);}
  Serial.printf("[NEXUS] SoftAP %s: %s IP=%s\n",NX_NAME,apStarted?"OK":"FAILED",WiFi.softAPIP().toString().c_str());
}
static void provisionTick(uint32_t now) {
  if(!apStarted){if(elapsed(now,apAt)>5000){apAt=now;apStarted=WiFi.softAP((String("NEXUS-")+NX_NAME).c_str(),NX_AP_PASSWORD);if(apStarted){web.begin();WiFi.scanNetworks(true,true);Serial.println("[NEXUS] SoftAP OK");}}return;}
  web.handleClient(); now=millis();
  if(restartAfterJoin){if(elapsed(now,joinedAt)>12000)ESP.restart();return;}
  if(queued && !trying){
    // Aspetta la scansione asincrona prima di cambiare canale radio.
    if(WiFi.scanComplete()==WIFI_SCAN_RUNNING)return;
    WiFi.scanDelete(); WiFi.disconnect(false,false); WiFi.begin(pending.ssid,pending.pass);
    queued=false;trying=true;trialAt=now=millis();
  }
  if(trying){
    if(WiFi.status()==WL_CONNECTED && WiFi.SSID()==pending.ssid && WiFi.localIP()!=IPAddress(0,0,0,0)){
      WifiProfiles updated=profiles;updated.remember(pending);
      if(prefs.putBytes("wifilist",&updated,sizeof(updated))==sizeof(updated) && prefs.putBool("wifiSetup",false)==1){
        profiles=updated;
        // Legacy key retained for downgrade compatibility; wifilist is authoritative.
        prefs.putBytes("wifi",&pending,sizeof(pending));
        progressCode=2;restartAfterJoin=true;joinedAt=millis();Serial.printf("[NEXUS] Wi-Fi salvato, IP=%s\n",WiFi.localIP().toString().c_str());
      }else{progressCode=3;WiFi.disconnect(false,false);}
      memset(&pending,0,sizeof(pending));trying=false;
    }else if(elapsed(now,trialAt)>20000){WiFi.disconnect(false,false);trying=false;progressCode=3;memset(&pending,0,sizeof(pending));Serial.println("[NEXUS] Wi-Fi non connesso: riprovare");}
    return;
  }
  int n=WiFi.scanComplete();
  if(n>=0){networks.clear();for(int i=0;i<n && networks.size()<48;++i){String s=WiFi.SSID(i);if(s.length()&&std::find(networks.begin(),networks.end(),s)==networks.end())networks.push_back(s);}WiFi.scanDelete();}
  if(n!=WIFI_SCAN_RUNNING && elapsed(now,lastScan)>30000){WiFi.scanNetworks(true,true);lastScan=now;}
}
