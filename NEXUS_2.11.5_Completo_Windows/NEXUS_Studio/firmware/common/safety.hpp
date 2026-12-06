#pragma once
#include <stdint.h>

// Tempo monotono modulo 2^32: funziona anche al rollover di millis().
inline uint32_t elapsed(uint32_t now, uint32_t before) { return now - before; }

struct __attribute__((packed)) Limits {
  uint8_t flags;       // bit 0 polarità bassa, bit 1 uscita Gruppo da 4
  uint8_t mic;         // 0 spento, 1 I2S, 2 ADC1
  uint16_t gap;
  uint16_t fogMax;
  uint32_t pause;
  uint16_t lease;
  bool valid() const {
    return flags <= 3 && mic <= 2 && gap >= 100 && gap <= 10000 &&
           fogMax >= 200 && fogMax <= 5000 && pause >= 5000 && pause <= 180000 &&
           lease >= 800 && lease <= 5000;
  }
};

struct OutputBank {
  bool armed = false;
  uint8_t mask = 0, target = 0, held = 0, releaseMask = 0, allowed = 0;
  bool manualFog = false, fogStoppedOnce = false;
  uint32_t edge[8] = {}, fogStart = 0, lastFogOff = 0, fogDuration = 0;
  Limits cfg{1, 0, 1000, 2000, 30000, 1500};

  void stopFog(uint32_t now) {
    if (mask & 64) { mask &= ~64; lastFogOff = now; fogStoppedOnce = true; }
    fogDuration = 0; manualFog = false;
  }
  void off(uint32_t now) {
    stopFog(now);
    for (unsigned i=0; i<8; ++i) if (mask & (1u<<i)) edge[i] = now;
    armed = false; mask = 0; target = 0; held = 0; releaseMask = 0;
  }
  uint32_t remaining(uint32_t now) const {
    if(!fogStoppedOnce && !lastFogOff) return 0;
    uint32_t age = elapsed(now, lastFogOff);
    return age >= cfg.pause ? 0 : cfg.pause - age;
  }
  uint8_t holdFog(bool on,uint32_t now) {
    if (!on) {stopFog(now);return 0;}
    if (!armed || manualFog || fogDuration) return 4;
    manualFog=true;mask|=64;return 0;
  }
  uint8_t fog(uint16_t ms, bool confirmed, uint32_t now) {
    if (!armed) return 1;
    if (ms < 100 || ms > cfg.fogMax || (ms > 1000 && !confirmed)) return 3;
    if (fogDuration || manualFog || remaining(now)) return 4;
    fogDuration = ms; fogStart = now; mask |= 64;
    return 0;
  }
  void tick(uint32_t now) {
    if (fogDuration && elapsed(now, fogStart) >= fogDuration) stopFog(now);
    if (!armed) return;
    for(unsigned i=0;i<8;++i) {
      if (i==6) continue;  // CH7 is the dedicated fog command.
      uint8_t bit=1u<<i;
      if(releaseMask&bit) {
        releaseMask &= ~bit;mask &= ~bit;edge[i]=now;
      }
    }
    // A held keyboard key has a fast path; releasing is unconditional.
    // Keep a 100 ms minimum re-energising interval for mechanical contacts.
    for (unsigned i=0;i<8;++i) {
      if (i==6) continue;
      uint8_t bit=1u<<i;
      if ((held&bit) && !(mask&bit) && elapsed(now,edge[i])>=100u) {
        mask|=bit;edge[i]=now;
      }
    }
    uint8_t change = (mask ^ (target | held)) & allowed & uint8_t(~(64u|held));
    for (unsigned i=0; i<8; ++i) {
      uint8_t bit = 1u<<i;
      if ((change & bit) && ((mask & bit) || elapsed(now, edge[i]) >= cfg.gap)) {
        mask ^= bit; edge[i] = now;
      }
    }
  }
};
