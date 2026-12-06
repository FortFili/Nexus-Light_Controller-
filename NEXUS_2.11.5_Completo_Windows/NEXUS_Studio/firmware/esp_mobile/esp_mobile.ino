// ESP32-WROOM-32: CH1 gruppo mobile (GPIO23), CH2 uscita extra (GPIO22).
#include <Arduino.h>
#include "nexus_keys.h"
#define NX_ROLE 2
#define NX_NAME "esp-mobile"
#define NX_ROLE_NAME "mobile"
#define NX_MARK "NEXUS/FW/mobile/v6"
static const int OUTPUT_PINS[] = {23, 22};
static const int MIC_BCK = 26, MIC_WS = 25, MIC_DATA = 33;
// Rete iniziale: lascia vuoto per configurare da NEXUS.
// Le credenziali salvate da PC hanno precedenza.
#define NX_WIFI_SSID ""
#define NX_WIFI_PASSWORD ""
#include "../common/node.hpp"
void setup() { nodeSetup(); }
void loop() { nodeLoop(); }
