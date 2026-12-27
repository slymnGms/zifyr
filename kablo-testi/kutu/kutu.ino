// Zifyr kablo test kutusu, ESP32-S3-DevKitC-1. Şema: ../sema.svg, kullanım: ../../kablo-testi.md
// UYARI: bu yazılım yüklü modülü araca takma; araçta bu pinler direksiyon, gaz ve CAN'dır. Önce bölge yazılımını geri yükle.
#include "src/oturum.h"

// A yanı modülün sol başlığında yan yana 8 pin, B yanı sağ başlıkta. Kullanılmayanlar: 0, 3, 45, 46 açılış ayarı; 19, 20 USB;
// 35–37 bazı modüllerde PSRAM; 38 ve 48 kart üstü RGB LED (sürüme göre).
static const uint8_t PIN[kt::HAT] = {4, 5, 6, 7, 15, 16, 17, 18, 1, 2, 42, 41, 40, 39, 21, 47};

struct Esp : kt::Donanim {
  void bosta(int h, int cek) override { pinMode(PIN[h], cek > 0 ? INPUT_PULLUP : INPUT_PULLDOWN); }
  void sur(int h, int s) override { digitalWrite(PIN[h], s); pinMode(PIN[h], OUTPUT); digitalWrite(PIN[h], s); }
  int oku(int h) override { return digitalRead(PIN[h]); }
  void bekle_us(int us) override { delayMicroseconds(us); }
};

static Esp esp;
static void yaz(const char* s) { Serial.println(s); }
static kt::Oturum oturum(esp, yaz);
static char satir[48];
static uint8_t n = 0;

void setup() {
  for (int i = 0; i < kt::HAT; i++) esp.bosta(i, -1);
  Serial.begin(115200);
}

void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      satir[n] = 0;
      if (n) oturum.komut(satir, millis());
      n = 0;
    } else if (n < sizeof satir - 1) {
      satir[n++] = c;
    }
  }
  oturum.adim(millis());
  if (!oturum.sallaniyor()) delay(120);          // sallama sınamasında beklemeden tarar
}
