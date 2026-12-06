#include "../firmware/common/wifi_profiles.hpp"
#include <cassert>
#include <cstdio>
int main(){
  WifiProfiles p;Credentials a{"rete1","pass1"},b{"rete2","pass2"},c{"rete1","passnew"};
  assert(p.valid());p.remember(a);p.remember(b);assert(p.count==2&&!strcmp(p.entries[1].ssid,"rete1"));
  p.remember(c);assert(p.count==2&&!strcmp(p.entries[0].pass,"passnew"));
  for(int i=0;i<15;++i){Credentials x{};snprintf(x.ssid,sizeof(x.ssid),"rete%d",i+10);p.remember(x);}
  assert(p.valid()&&p.count==10&&!strcmp(p.entries[0].ssid,"rete24"));
  assert(!strcmp(p.entries[9].ssid,"rete15"));
  p.count=11;assert(!p.valid());puts("OK: migrazione, aggiornamento SSID, ordine e limite 10 reti.");
}
