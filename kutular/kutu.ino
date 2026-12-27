// Zifyr oyun kutuları ve cepteki STOP düğmesi: donanım katmanı (ESP32-S3 mini kart). Kararlar src/kutu.h'de, paket pi/bolge/src/radyo.h'de.
// Derleme: pio run -d kutular -e hedef -t upload   (kapi, isik, stop). Bağlantılar ve parçalar: ../kapisma.md. Gerçek kartta DENENMEDİ.
// Eşleme yalnız USB kablosundan: araç (Ayarlar → Oyun sahası → Kutu ekle) "?" sorar, "ESLE …" yollar. Havadan anahtar gelmez.
#include <Preferences.h>
#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>
#include "ir.h"
#include "src/kutu.h"
using namespace zk;

#define PIN_GIRIS 4      // hedef ve kapı: TSOP38238 / TSSP4038 çıkışı. stop: düğme, normalde KAPALI kontak toprağa (kopan tel basılı sayılır)
#define PIN_LED 5        // WS2812 (hedef, kapı, stop). ışık: 5, 6, 7 = kırmızı, sarı, yeşil LED (her biri 220 Ω ile)
#define PIN_ISIN 6       // kapı: kızılötesi LED (transistörle), 38 kHz
#define PIN_PIL 1        // pil ÷ 2 (2 × 100 kΩ); bağlı değilse PIL_VAR 0
#ifndef PIL_VAR
#define PIL_VAR 1
#endif

#if defined(HEDEF)
HedefKutu kutu;
#elif defined(KAPI)
KapiKutu kutu;
#elif defined(ISIK)
IsikKutu kutu;
#elif defined(STOP)
StopDugme kutu;
#else
#error "Tür seçilmedi: pio run -e hedef | kapi | isik | stop"
#endif

Preferences kayit;
uint32_t acilis = 0;
uint8_t kanal = 1;
bool radyoOk = false;
QueueHandle_t kuyruk = nullptr;
struct Ham { uint8_t d[RD_BOY]; };

void geldi(const esp_now_recv_info_t*, const uint8_t* d, int n) {
  Ham h;
  if (!radyoBizim(d, n)) return;
  memcpy(h.d, d, RD_BOY);
  xQueueSend(kuyruk, &h, 0);
}
uint16_t kimlik() { return (uint16_t)((ESP.getEfuseMac() >> 32) & 0xFFFF); }      // MAC'in son iki baytı

void anahtariOku() {
  uint8_t k[16];
  if (kayit.getBytes("anahtar", k, 16) != 16) return;
  kanal = kayit.getUChar("kanal", 1);
  kutu.kur(kimlik(), acilis, k);
  if (radyoOk) esp_wifi_set_channel(kanal, WIFI_SECOND_CHAN_NONE);
}

#if defined(HEDEF)
volatile uint16_t irSure[128];
volatile uint8_t irBas = 0;
uint8_t irSon = 0;
IrCoz coz;
void IRAM_ATTR kenar() {
  static uint32_t once = 0;
  const uint32_t us = micros(), f = us - once;
  once = us;
  irSure[irBas] = (uint16_t)((f > 0x7FFF ? 0x7FFF : f) | (digitalRead(PIN_GIRIS) ? 0x8000 : 0));
  irBas = (uint8_t)((irBas + 1) & 127);
}
#elif defined(KAPI)
volatile uint32_t kenarMs = 0;
volatile bool kenarVar = false, kenarKesik = false;
void IRAM_ATTR kenar() {                       // TSSP4038: ışın gelirken DÜŞÜK, kesilince YÜKSEK
  const bool kesik = digitalRead(PIN_GIRIS);
  if (!kenarVar || kesik) { kenarMs = millis(); kenarKesik = kesik; kenarVar = true; }
}
#endif

void setup() {
  Serial.begin(115200);
  kayit.begin("kutu", false);
  acilis = kayit.getUInt("acilis", 0) + 1;     // tekrar koruması: her açılışta artar
  kayit.putUInt("acilis", acilis);
  pinMode(PIN_GIRIS, INPUT_PULLUP);
#if defined(HEDEF) || defined(KAPI)
  attachInterrupt(digitalPinToInterrupt(PIN_GIRIS), kenar, CHANGE);
#endif
#if defined(KAPI)
  ledcAttach(PIN_ISIN, 38000, 8);
  ledcWrite(PIN_ISIN, 64);                     // %25 doluluk: LED ortalama akımı düşük kalsın
#endif
#if defined(ISIK)
  for (int i = 0; i < 3; i++) pinMode(PIN_LED + i, OUTPUT);
  kutu.sure(kayit.getUShort("yesil", 60), kayit.getUShort("sari", 20), kayit.getUShort("kirmizi", 80), kayit.getUChar("isaret", 0));
#endif
  kuyruk = xQueueCreate(16, sizeof(Ham));
  WiFi.mode(WIFI_STA);
  esp_now_peer_info_t e = {};
  memset(e.peer_addr, 0xFF, 6);
  radyoOk = kuyruk && esp_now_init() == ESP_OK && esp_now_register_recv_cb(geldi) == ESP_OK && esp_now_add_peer(&e) == ESP_OK;
  anahtariOku();
}

void konsol() {
  static char s[80];
  static int n = 0;
  while (Serial.available()) {
    const char c = (char)Serial.read();
    if (c == '\r') continue;
    if (c != '\n') { if (n < (int)sizeof s - 1) s[n++] = c; continue; }
    s[n] = 0;
    n = 0;
    uint8_t k[16], kn;
    if (!strcmp(s, "?")) Serial.printf("ZIFYR-KUTU %s %u %s\n", turAdi(kutu.tur()), kimlik(), !radyoOk ? "radyo-yok" : kutu.hazir() ? "esli" : "bos");
    else if (esleCoz(s, k, kn)) {
      const bool ok = kayit.putBytes("anahtar", k, 16) == 16 && kayit.putUChar("kanal", kn) == 1;
      if (ok) anahtariOku();
      Serial.println(ok ? "TAMAM" : "OLMADI");
    }
#if defined(ISIK)
    else if (!strncmp(s, "SURE ", 5)) {        // SURE <yeşil> <sarı> <kırmızı> <işaret no>, süreler 0,1 sn
      unsigned y, sa, ki, is;
      if (sscanf(s + 5, "%u %u %u %u", &y, &sa, &ki, &is) == 4) {
        kayit.putUShort("yesil", y); kayit.putUShort("sari", sa); kayit.putUShort("kirmizi", ki); kayit.putUChar("isaret", is);
        kutu.sure(y, sa, ki, is);
        Serial.println("TAMAM");
      } else Serial.println("OLMADI");
    }
#endif
    else Serial.println("OLMADI");
  }
}

void loop() {
  static const uint8_t HEPSI[6] = {255, 255, 255, 255, 255, 255};
  const uint32_t now = millis();
  konsol();
  Ham h;
#if defined(HEDEF)
  while (irSon != irBas) {
    const uint16_t s = irSure[irSon];
    irSon = (uint8_t)((irSon + 1) & 127);
    if (coz.darbe(s & 0x8000, s & 0x7FFF)) kutu.vurus(coz.kod(), now);
  }
  while (xQueueReceive(kuyruk, &h, 0) == pdTRUE) {}
#elif defined(KAPI)
  if (kenarVar) { noInterrupts(); const uint32_t at = kenarMs; const bool kk = kenarKesik; kenarVar = false; interrupts(); kutu.isin(kk, at); }
  kutu.isin(digitalRead(PIN_GIRIS), now);      // kaçan kenar: düzey yine de doğru kalsın
  while (xQueueReceive(kuyruk, &h, 0) == pdTRUE) {}
#elif defined(STOP)
  static uint32_t acikT = 0;                   // basış hemen geçer, bırakış 50 ms süzülür
  if (digitalRead(PIN_GIRIS)) { acikT = now; kutu.bas(true); } else if (now - acikT > 50) kutu.bas(false);
  while (xQueueReceive(kuyruk, &h, 0) == pdTRUE) kutu.hava(h.d, RD_BOY);
#else
  while (xQueueReceive(kuyruk, &h, 0) == pdTRUE) {}
#endif
  kutu.step(now);
  while (kutu.popHava(h.d)) if (radyoOk) esp_now_send(HEPSI, h.d, RD_BOY);
  static uint32_t isikT = 0, pilT = 0;
  if (now - isikT >= 30) {
    isikT = now;
#if defined(ISIK)
    for (int i = 0; i < 3; i++) digitalWrite(PIN_LED + i, kutu.renk() == 1 + i ? HIGH : LOW);
#else
    const Renk r = kutu.isik(now);
    rgbLedWrite(PIN_LED, r.r, r.g, r.b);
#endif
  }
  if (PIL_VAR && now - pilT >= 5000) { pilT = now; kutu.pilDusuk(analogReadMilliVolts(PIN_PIL) * 2 < 3500); }
  delay(1);
}
