#include "../firmware/common/safety.hpp"
#include <cassert>
#include <cstdio>
int main() {
  OutputBank b; b.allowed=0xbf;
  assert(b.cfg.valid() && !b.armed && b.mask==0);
  b.target=255;b.tick(5000);assert(b.mask==0);
  assert(b.fog(500,false,6000)==1);
  b.armed=true;b.target=63;b.tick(7000);assert((b.mask&63)==63);
  b.target=0;b.tick(7001);assert(!(b.mask&63));
  // Startup can emit immediately; only an actual previous burst starts the cooldown.
  assert(b.remaining(10000)==0);
  assert(b.fog(1500,false,10000)==3);
  assert(!b.fog(1500,true,10000));assert(b.mask&64);
  assert(b.fog(200,false,10001)==4);
  b.tick(11500);assert(!(b.mask&64));assert(b.remaining(11501)==29999);
  assert(b.fog(200,false,11501)==4);
  assert(!b.holdFog(true,11502));assert(b.mask&64 && b.manualFog);
  b.tick(200000);assert(b.mask&64);  // manual stays ON until explicit OFF
  b.holdFog(false,200001);assert(!(b.mask&64) && !b.manualFog);
  assert(b.remaining(200002)==29999);
  b.off(200003);assert(!b.armed && b.mask==0);
  // Momentary: ON, immediate OFF, fast re-press bypasses old 1000ms effect gap.
  OutputBank keyboard;keyboard.allowed=63;keyboard.armed=true;
  keyboard.held=1;keyboard.tick(2500);assert(keyboard.mask&1);
  keyboard.held=0;keyboard.releaseMask=1;keyboard.tick(2505);assert(!(keyboard.mask&1));
  keyboard.held=1;keyboard.tick(2570);assert(!(keyboard.mask&1));
  keyboard.tick(2605);assert(keyboard.mask&1);
  keyboard.held=0;keyboard.releaseMask=1;keyboard.tick(2606);assert(!(keyboard.mask&1));
  keyboard.off(2607);assert(!keyboard.held && !keyboard.releaseMask);
  // Direct momentary all + extra on CH8. CH7 fog remains separate.
  OutputBank all;all.allowed=0xbf;all.armed=true;
  all.held=0xbf;all.tick(5000);assert((all.mask & 0xbf)==0xbf);
  assert(!(all.mask & 0x40));
  all.held=0;all.releaseMask=0xbf;all.tick(5001);assert(!(all.mask&0xbf));
  // ESP-MOBILE uses exactly the same rapid release path for its one output.
  OutputBank mobile;mobile.allowed=1;mobile.armed=true;
  mobile.held=1;mobile.tick(5000);assert(mobile.mask&1);
  mobile.held=0;mobile.releaseMask=1;mobile.tick(5001);assert(!(mobile.mask&1));
  mobile.held=1;mobile.tick(5050);assert(!(mobile.mask&1));
  mobile.tick(5101);assert(mobile.mask&1);
  // millis() rollover and timings.
  OutputBank roll;roll.allowed=63;roll.armed=true;roll.fogStoppedOnce=true;
  roll.lastFogOff=0xffffff00u;
  assert(roll.remaining(0x20)==30000-288);
  roll.cfg.gap=99;assert(!roll.cfg.valid());roll.cfg.gap=10000;assert(roll.cfg.valid());
  puts("OK: output, relay/extra/mobile direct keys, manual hold, automatic cooldown and rollover.");
}
