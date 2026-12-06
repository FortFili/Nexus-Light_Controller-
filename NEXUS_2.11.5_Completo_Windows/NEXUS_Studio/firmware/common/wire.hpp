#pragma once
#include <WiFiUdp.h>
#include <mbedtls/md.h>

enum Op : uint8_t { DISC=1, HELLO, OPEN, PING, STATE, SET, ARM, OFF, FOG, FOGSTOP,
                    CONFIG, STREAM, AUDIO, ACK, RESETCREDS, OTAWINDOW, CALIBRATE, KEYS, FOGHOLD };
struct __attribute__((packed)) Header {
  char magic[4];
  uint8_t version, role, op, reserved;
  uint64_t epoch, session;
  uint32_t seq;
};
struct __attribute__((packed)) State {
  uint32_t echo;
  uint8_t mask, flags;
  int8_t rssi;
  uint8_t mic;
  uint16_t gap, fogMax;
  uint32_t pause;
  uint16_t lease;
  uint32_t remaining, lostBlocks;
  uint16_t noise;
};
static_assert(sizeof(Header)==28 && sizeof(State)==28 && sizeof(Limits)==12, "Layout protocollo");
static WiFiUDP udp;
static uint64_t epoch, session;
static IPAddress owner;
static uint16_t ownerPort;
static uint32_t stateSeq;
static const size_t TAG = 16;

static uint64_t nonce() {
  uint64_t n; esp_fill_random(&n, sizeof(n)); return n ? n : 1;
}
static bool mac(const uint8_t* src, size_t n, uint8_t* dest) {
  return mbedtls_md_hmac(mbedtls_md_info_from_type(MBEDTLS_MD_SHA256),
                         NX_UDP_KEY, 32, src, n, dest) == 0;
}
static bool authentic(const uint8_t* p, size_t len) {
  if (len < sizeof(Header) + TAG) return false;
  uint8_t result[32], diff=0;
  if (!mac(p, len-TAG, result)) return false;
  for (size_t i=0; i<TAG; ++i) diff |= result[i] ^ p[len-TAG+i];
  return diff == 0;
}
static void sendTo(IPAddress ip, uint16_t port, Op op, uint64_t sid, uint32_t seq,
                   const void* payload=nullptr, size_t len=0) {
  uint8_t data[512], tag[32];
  if (len + sizeof(Header) + TAG > sizeof(data)) return;
  Header h{{'N','X','L','2'}, 2, NX_ROLE, op, 0, epoch, sid, seq};
  memcpy(data, &h, sizeof(h));
  if (len) memcpy(data+sizeof(h), payload, len);
  size_t sum = sizeof(h)+len;
  if (!mac(data, sum, tag)) return;
  memcpy(data+sum, tag, TAG);
  if (udp.beginPacket(ip, port)) { udp.write(data, sum+TAG); udp.endPacket(); }
}
