// ESP32-WROOM-32. Otto ingressi logici del modulo, CH7 riservato al fumo.
#include <Arduino.h>
#include "nexus_keys.h"
#define NX_ROLE 1
#define NX_NAME "esp-cucina"
#define NX_ROLE_NAME "cucina"
#define NX_MARK "NEXUS/FW/cucina/v5"
static const int OUTPUT_PINS[] = {13, 14, 25, 26, 27, 32, 33, 23};
// Secondo microfono facoltativo, su pin distinti dalle otto uscite.
static const int MIC_BCK = 18, MIC_WS = 19, MIC_DATA = 35;
// Rete iniziale: lascia vuoto per configurare da NEXUS.
// Le credenziali salvate da PC hanno precedenza.
#define NX_WIFI_SSID ""
#define NX_WIFI_PASSWORD ""
#include "../common/node.hpp"
void setup() { nodeSetup(); }
void loop() { nodeLoop(); }
