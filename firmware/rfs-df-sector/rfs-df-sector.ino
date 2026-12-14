/*
 * RFS-DF sector: one antenna of an RF Sentinel antenna array (Locate's direction without turning).
 *
 * Flash one ESP32 board per directional antenna and plug them all into the phone through a powered USB hub. Seeed
 * XIAO ESP32-C3 is the budget pick (native USB, U.FL antenna jack, no LED: BLINK does nothing); XIAO ESP32-S3 works
 * the same and blinks. Each board listens non-stop (WiFi promiscuous + Bluetooth LE scan), says hello every second,
 * reports every packet of the devices the app tells it to follow the moment it hears it, and four times a second
 * (once on boards with a USB-UART chip) every device it heard with its strongest signal, so the boards also work as
 * ordinary scanners. Not told a channel, it sweeps WiFi channels 1-13, 110 ms on each (a beacon interval and a
 * bit): all 13 every 1.4 s.
 *
 * Lines out (USB serial, 115200 baud on boards with a USB-UART chip):
 *   #RFSDF v=1 id=<12 hex digits> chip=<model> fw=<version> mode=<scan|ble|wifi> ch=<channel, 0 hopping> drop=<n>
 *   P,<w|b>,<mac>,<rssi>,<seq>,<channel>,<millis>      one packet (seq: 802.11 sequence number, -1 for Bluetooth)
 *   D,w,<mac>,<rssi>,<channel>,<a|c|s>,<ssid>          a WiFi device since the last report: access point, client asking, other
 *   D,b,<mac>,<rssi>,<company|->,<uuid16|->,<name>     a Bluetooth device since the last report (ids in hex)
 * Commands in, one per line:
 *   TARGET <mac>[,<mac>...]   follow these (up to 8)     TARGET *   every device (calibration)     TARGET -   none
 *   CH <n>                    stay on WiFi channel n (0: hop 1-13)
 *   MODE scan|ble|wifi        both radios / Bluetooth only / WiFi only (one radio gets all the airtime)
 *   BLINK                     flash the LED, to tell the boards apart
 *
 * Arduino-ESP32 core 3.x (Bluedroid BLE library). Board: XIAO_ESP32C3 (its defaults), or XIAO_ESP32S3 with
 * "USB CDC On Boot: Enabled" (the default; in arduino-cli the menu value "cdc" means Disabled) and USB Mode
 * "Hardware CDC and JTAG". Listen-only: it never transmits WiFi frames and only scans Bluetooth passively.
 */

#include <Arduino.h>
#include <WiFi.h>
#include <BLEDevice.h>
#include <BLEScan.h>
#include <BLEAdvertisedDevice.h>
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"

#define FW_VERSION "0.2"
#define MAX_TARGETS 8
#define TABLE_SIZE 160
#define QUEUE_LEN 256
#define HOP_MS 110             // just over one 102.4 ms beacon interval per channel
#define HELLO_MS 1000
#define FORGET_MS 30000
#define P_LINES_PER_S 250      // packets of followed devices
#if ARDUINO_USB_CDC_ON_BOOT
#define FLUSH_MS 250           // every device heard, four times a second (native USB keeps up)
#define D_LINES_PER_S 320      // per-device reports (80 devices, four times a second)
#else
#define FLUSH_MS 1000          // a 115200-baud USB-UART chip can't carry four a second
#define D_LINES_PER_S 80
#endif
#define ALL_PER_DEVICE_MS 200  // TARGET *: at most this often per device

#ifndef LED_BUILTIN
#define LED_BUILTIN -1
#endif
#if defined(ARDUINO_XIAO_ESP32S3)
#define LED_ON LOW
#else
#define LED_ON HIGH
#endif

// One thing heard, handed from the radio callbacks to loop() (which does the printing).
struct Obs {
  char kind;          // 'w' WiFi, 'b' Bluetooth
  char flag;          // WiFi: 'a' access point, 'c' client asking for networks, 's' other sender
  uint8_t mac[6];
  int8_t rssi;
  uint8_t ch;
  int16_t seq;        // 802.11 sequence number, -1 for Bluetooth
  uint16_t company;   // Bluetooth company id, 0xFFFF none
  uint16_t uuid16;    // first 16-bit service UUID, 0xFFFF none
  uint8_t nameLen;
  char name[32];      // SSID (asked for, by a client) or Bluetooth name
  uint32_t ms;
};

struct Dev {
  bool used;
  bool seen;          // heard since the last flush
  char kind, flag;
  uint8_t mac[6];
  int8_t best;
  uint8_t ch;
  uint16_t company, uuid16;
  char name[33];
  uint32_t last, lastP;
};

enum Mode { MODE_SCAN, MODE_BLE, MODE_WIFI };

static QueueHandle_t queue;
static volatile uint32_t dropped = 0;
static Dev table[TABLE_SIZE];
static uint8_t targets[MAX_TARGETS][6];
static int targetCount = 0;
static bool targetAll = false;
static Mode mode = MODE_SCAN;
static int fixedChannel = 0;   // 0: hop
static int channel = 1;
static bool wifiOn = false, bleOn = false;
static BLEScan *scan = nullptr;
static uint8_t myMac[6];
static uint32_t helloAt = 0, flushAt = 0, hopAt = 0, budgetAt = 0, blinkUntil = 0;
static int pBudget = P_LINES_PER_S, dBudget = D_LINES_PER_S;
static char cmd[256];
static int cmdLen = 0;

// ---------------------------------------------------------------- radio callbacks (other tasks: queue only)

static void onWifi(void *buf, wifi_promiscuous_pkt_type_t type) {
  if (type != WIFI_PKT_MGMT && type != WIFI_PKT_DATA) return;
  const wifi_promiscuous_pkt_t *p = (const wifi_promiscuous_pkt_t *)buf;
  int len = p->rx_ctrl.sig_len;
  const uint8_t *f = p->payload;
  if (len < 24) return;
  uint8_t fc0 = f[0], fc1 = f[1];
  int ftype = (fc0 >> 2) & 3, sub = (fc0 >> 4) & 0xF;
  Obs o;
  o.kind = 'w';
  memcpy(o.mac, f + 10, 6);                     // transmitter
  if (o.mac[0] & 0x01) return;                  // group address: not a sender
  o.rssi = (int8_t)p->rx_ctrl.rssi;
  o.ch = (uint8_t)p->rx_ctrl.channel;
  o.seq = (int16_t)(((f[22] | (f[23] << 8)) >> 4) & 0x0FFF);
  o.company = 0xFFFF; o.uuid16 = 0xFFFF;
  o.nameLen = 0;
  o.ms = millis();
  int body = -1;
  if (ftype == 0 && (sub == 8 || sub == 5)) { o.flag = 'a'; body = 36; }   // beacon, probe response
  else if (ftype == 0 && sub == 4) { o.flag = 'c'; body = 24; }           // probe request
  else if (ftype == 2 && (fc1 & 0x03) == 0x02) o.flag = 'a';              // data from an access point
  else o.flag = 's';
  // The SSID element (tag 0) leads the body of these frames.
  if (body > 0 && len >= body + 2 && f[body] == 0) {
    int n = f[body + 1];
    if (n > 32) n = 32;
    if (len >= body + 2 + n) { memcpy(o.name, f + body + 2, n); o.nameLen = n; }
  }
  if (xQueueSend(queue, &o, 0) != pdTRUE) dropped++;
}

static uint8_t hexNibble(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  return 0xFF;
}

static bool parseMac(const char *s, uint8_t out[6]) {
  for (int i = 0; i < 6; i++) {
    uint8_t hi = hexNibble(s[i * 3]), lo = hexNibble(s[i * 3 + 1]);
    if (hi == 0xFF || lo == 0xFF) return false;
    if (i < 5 && s[i * 3 + 2] != ':') return false;
    out[i] = (hi << 4) | lo;
  }
  return true;
}

class OnAdvert : public BLEAdvertisedDeviceCallbacks {
  void onResult(BLEAdvertisedDevice d) override {
    Obs o;
    o.kind = 'b'; o.flag = 's';
    if (!parseMac(d.getAddress().toString().c_str(), o.mac)) return;
    o.rssi = (int8_t)d.getRSSI();
    o.ch = 0; o.seq = -1;
    o.company = 0xFFFF; o.uuid16 = 0xFFFF;
    o.nameLen = 0;
    o.ms = millis();
    // The advertising data's AD structures: name, manufacturer (company id), 16-bit service UUIDs / data.
    const uint8_t *a = d.getPayload();
    size_t n = d.getPayloadLength();
    for (size_t i = 0; a != nullptr && i + 1 < n;) {
      uint8_t l = a[i];
      if (l == 0 || i + 1 + l > n) break;
      uint8_t t = a[i + 1];
      const uint8_t *v = a + i + 2;
      int vl = l - 1;
      if ((t == 0x08 || t == 0x09) && (o.nameLen == 0 || t == 0x09)) {
        int k = vl > 32 ? 32 : vl;
        memcpy(o.name, v, k); o.nameLen = k;
      } else if (t == 0xFF && vl >= 2 && o.company == 0xFFFF) {
        o.company = v[0] | (v[1] << 8);
      } else if ((t == 0x02 || t == 0x03 || t == 0x16) && vl >= 2 && o.uuid16 == 0xFFFF) {
        o.uuid16 = v[0] | (v[1] << 8);
      }
      i += 1 + l;
    }
    if (xQueueSend(queue, &o, 0) != pdTRUE) dropped++;
  }
};

// ---------------------------------------------------------------- radios on and off

static void wifiStart() {
  if (wifiOn) return;
  WiFi.mode(WIFI_STA);  // the radio on, not connecting to anything
  WiFi.disconnect();
  wifi_promiscuous_filter_t filter = {};
  filter.filter_mask = WIFI_PROMIS_FILTER_MASK_MGMT | WIFI_PROMIS_FILTER_MASK_DATA;
  esp_wifi_set_promiscuous_filter(&filter);
  esp_wifi_set_promiscuous_rx_cb(&onWifi);
  esp_wifi_set_promiscuous(true);
  esp_wifi_set_channel(channel, WIFI_SECOND_CHAN_NONE);
  wifiOn = true;
}

static void wifiStop() {
  if (!wifiOn) return;
  esp_wifi_set_promiscuous(false);
  WiFi.mode(WIFI_OFF);  // all the airtime to Bluetooth
  wifiOn = false;
}

static void bleStart() {
  if (bleOn) return;
  scan->start(0, nullptr, false);   // 0: until stopped
  bleOn = true;
}

static void bleStop() {
  if (!bleOn) return;
  scan->stop();
  bleOn = false;
}

static void applyMode() {
  if (mode == MODE_BLE) { wifiStop(); bleStart(); }
  else if (mode == MODE_WIFI) { bleStop(); wifiStart(); }
  else { wifiStart(); bleStart(); }
}

static void tune(int ch) {
  channel = ch;
  if (wifiOn && esp_wifi_set_channel(channel, WIFI_SECOND_CHAN_NONE) != ESP_OK) Serial.printf("ERR CH %d\n", ch);
}

// ---------------------------------------------------------------- output

static void macText(const uint8_t m[6], char out[18]) {
  snprintf(out, 18, "%02X:%02X:%02X:%02X:%02X:%02X", m[0], m[1], m[2], m[3], m[4], m[5]);
}

/** A name for the line's last field: no line breaks or other control characters (commas are fine there). */
static void cleanName(const char *in, int n, char out[33]) {
  int k = 0;
  for (int i = 0; i < n && k < 32; i++) {
    uint8_t c = (uint8_t)in[i];
    out[k++] = (c < 0x20 || c == 0x7F) ? '?' : (char)c;
  }
  out[k] = 0;
}

static bool followed(const uint8_t m[6]) {
  if (targetAll) return true;
  for (int i = 0; i < targetCount; i++) if (memcmp(targets[i], m, 6) == 0) return true;
  return false;
}

static void hello() {
  const char *m = mode == MODE_BLE ? "ble" : mode == MODE_WIFI ? "wifi" : "scan";
  Serial.printf("#RFSDF v=1 id=%02X%02X%02X%02X%02X%02X chip=%s fw=%s mode=%s ch=%d drop=%lu\n",
                myMac[0], myMac[1], myMac[2], myMac[3], myMac[4], myMac[5], ESP.getChipModel(), FW_VERSION, m,
                fixedChannel, (unsigned long)dropped);
}

static Dev *entry(const Obs &o) {
  Dev *empty = nullptr, *oldest = nullptr;
  for (int i = 0; i < TABLE_SIZE; i++) {
    Dev &d = table[i];
    if (!d.used) { if (!empty) empty = &d; continue; }
    if (d.kind == o.kind && memcmp(d.mac, o.mac, 6) == 0) return &d;
    if (!oldest || d.last < oldest->last) oldest = &d;
  }
  Dev *d = empty ? empty : oldest;
  memset(d, 0, sizeof(Dev));
  d->used = true; d->kind = o.kind; memcpy(d->mac, o.mac, 6);
  d->best = -127; d->company = 0xFFFF; d->uuid16 = 0xFFFF;
  return d;
}

static void handle(const Obs &o, uint32_t now) {
  Dev *d = entry(o);
  if (!d->seen || o.rssi > d->best) d->best = o.rssi;
  d->seen = true; d->last = now; d->ch = o.ch;
  if (o.kind == 'w' && (o.flag == 'a' || d->flag == 0 || d->flag == 's')) d->flag = o.flag;
  if (o.nameLen > 0) cleanName(o.name, o.nameLen, d->name);
  if (o.company != 0xFFFF) d->company = o.company;
  if (o.uuid16 != 0xFFFF) d->uuid16 = o.uuid16;
  if (!followed(o.mac) || pBudget <= 0) return;
  if (targetAll) {
    if (now - d->lastP < ALL_PER_DEVICE_MS) return;
    d->lastP = now;
  }
  pBudget--;
  char mac[18];
  macText(o.mac, mac);
  Serial.printf("P,%c,%s,%d,%d,%u,%lu\n", o.kind, mac, o.rssi, o.seq, o.ch, (unsigned long)o.ms);
}

static void flush(uint32_t now) {
  char mac[18];
  for (int i = 0; i < TABLE_SIZE; i++) {
    Dev &d = table[i];
    if (!d.used) continue;
    if (now - d.last > FORGET_MS) { d.used = false; continue; }
    if (!d.seen || dBudget <= 0) continue;
    d.seen = false;
    dBudget--;
    macText(d.mac, mac);
    if (d.kind == 'w') {
      Serial.printf("D,w,%s,%d,%u,%c,%s\n", mac, d.best, d.ch, d.flag ? d.flag : 's', d.name);
    } else {
      char co[5] = "-", uu[5] = "-";
      if (d.company != 0xFFFF) snprintf(co, sizeof co, "%04X", d.company);
      if (d.uuid16 != 0xFFFF) snprintf(uu, sizeof uu, "%04X", d.uuid16);
      Serial.printf("D,b,%s,%d,%s,%s,%s\n", mac, d.best, co, uu, d.name);
    }
  }
}

// ---------------------------------------------------------------- commands

static void command(char *c) {
  while (*c == ' ') c++;
  if (strncmp(c, "TARGET", 6) == 0) {
    char *a = c + 6;
    while (*a == ' ') a++;
    targetAll = false; targetCount = 0;
    if (*a == '*') targetAll = true;
    else if (*a != '-') {
      while (*a && targetCount < MAX_TARGETS) {
        if (strlen(a) >= 17 && parseMac(a, targets[targetCount])) targetCount++;
        char *comma = strchr(a, ',');
        if (!comma) break;
        a = comma + 1;
      }
    }
    Serial.printf("OK TARGET %d%s\n", targetCount, targetAll ? " all" : "");
  } else if (strncmp(c, "CH", 2) == 0) {
    int ch = atoi(c + 2);
    fixedChannel = ch > 0 ? ch : 0;
    if (fixedChannel) tune(fixedChannel);
    Serial.printf("OK CH %d\n", fixedChannel);
  } else if (strncmp(c, "MODE", 4) == 0) {
    const char *m = c + 4;
    while (*m == ' ') m++;
    mode = strncmp(m, "ble", 3) == 0 ? MODE_BLE : strncmp(m, "wifi", 4) == 0 ? MODE_WIFI : MODE_SCAN;
    applyMode();
    Serial.printf("OK MODE %s\n", m);
  } else if (strncmp(c, "BLINK", 5) == 0) {
    blinkUntil = millis() + 3000;
    Serial.println("OK BLINK");
  }
}

static void readCommands() {
  while (Serial.available() > 0) {
    int ch = Serial.read();
    if (ch < 0) break;
    if (ch == '\n' || ch == '\r') {
      if (cmdLen > 0) { cmd[cmdLen] = 0; command(cmd); cmdLen = 0; }
    } else if (cmdLen < (int)sizeof(cmd) - 1) {
      cmd[cmdLen++] = (char)ch;
    }
  }
}

// ---------------------------------------------------------------- setup / loop

void setup() {
  Serial.begin(115200);
#if ARDUINO_USB_CDC_ON_BOOT
  Serial.setTxTimeoutMs(0);  // nobody reading (the app closed): drop lines rather than stall the radios
#endif
  if (LED_BUILTIN >= 0) { pinMode(LED_BUILTIN, OUTPUT); digitalWrite(LED_BUILTIN, !LED_ON); }
  uint64_t efuse = ESP.getEfuseMac();  // the factory MAC, lowest byte first: also the USB serial number
  for (int i = 0; i < 6; i++) myMac[i] = (efuse >> (8 * i)) & 0xFF;
  queue = xQueueCreate(QUEUE_LEN, sizeof(Obs));
  BLEDevice::init("");
  scan = BLEDevice::getScan();
  scan->setAdvertisedDeviceCallbacks(new OnAdvert(), true);  // every advert, not just the first per device
  scan->setActiveScan(false);                               // passive: nothing sent
  scan->setInterval(100);
  scan->setWindow(99);
  applyMode();
  hello();
}

void loop() {
  uint32_t now = millis();
  readCommands();
  Obs o;
  int n = 0;
  while (n < 64 && xQueueReceive(queue, &o, 0) == pdTRUE) { handle(o, millis()); n++; }
  if (now - budgetAt >= 1000) { budgetAt = now; pBudget = P_LINES_PER_S; dBudget = D_LINES_PER_S; }
  if (now - flushAt >= FLUSH_MS) { flushAt = now; flush(now); }
  if (now - helloAt >= HELLO_MS) { helloAt = now; hello(); }
  if (wifiOn && fixedChannel == 0 && now - hopAt >= HOP_MS) { hopAt = now; tune(channel % 13 + 1); }
  if (LED_BUILTIN >= 0) {
    bool on = now < blinkUntil && ((now / 150) & 1);
    digitalWrite(LED_BUILTIN, on ? LED_ON : !LED_ON);
  }
  if (n == 0) delay(2);
}
