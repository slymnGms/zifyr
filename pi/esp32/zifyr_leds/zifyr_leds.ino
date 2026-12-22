// Zifyr ışık denetleyicisi: ESP32-S3 SuperMini
//   4 zincir adreslenebilir 5 V COB şerit (WS2812B uyumlu, her piksel ayrı IC), toplam 292 piksel (Blender v3 ile aynı)
//     zincir 0 ön    : GPIO 4 → V bandı 2 × 26 (sağ uçtan ortaya, ortadan sol uca) + hava girişi 18 (70)
//     zincir 1 kaput : GPIO 5 → 5 V yarığı, kolları 7-6-6-5-5 piksel (58)
//     zincir 2 yanlar: GPIO 6 → sol solungaç 3 × 5 → eşik 20 → yüzgeç sabit kısım 6 → bıçak 15,
//                      sağda bıçak uçtan köke 15 → sabit 6 → eşik → solungaç (112)
//     zincir 3 arka  : GPIO 7 → sol köşe 3 + pah 3, stop 2 × 21, sağ pah 3 + köşe 1 (52)
//   Veri hatları 74AHCT125 (5 V ile beslenir) üzerinden 3,3 V → 5 V çevrilir, her hatta 330 Ω seri direnç.
//   Şeritler ayrı 5 V 5 A UBEC'ten beslenir; ESP32, UBEC ve Pi'nin toprağı ortak.
//
// Pi'den USB ile kare gelir (pi/zifyr.py LedStrip):
//   'B' 'M' 0x01 n  len0..len(n-1) (uint16 LE)  RGB baytları  toplam (mod 256)
//   'B' 'M' 0x02    karart ve bekle (Pi düzgün kapandı)
//   "?\n"           cevap: "ZFRLEDS 1"
// 600 ms kare gelmezse (Pi çöktü, kablo çıktı) güvenli desen: V bandı ve stop kısık, hava girişi amber yanıp söner.
//
// Arduino IDE: Kart "ESP32S3 Dev Module", "USB CDC On Boot: Enabled". Kütüphane: FastLED (3.7 ve üstü).

#include <FastLED.h>

#define COLOR_ORDER GRB                    // şeridin renk sırası farklıysa (RGB, BRG…) burada değiştir
const int NCH = 4;
const int MAXPX[NCH] = {80, 64, 128, 60}; // şeritlerden biraz uzun: fazlası boşa yazılır
const int V_PX = 52, INTAKE_PX = 18;      // güvenli desen için ön zincirin bölümleri
const uint32_t MAX_MA = 20000;            // iki hattın toplamı (A 8 A + B 12 A); hat başına sınırı Pi uygular, bu yalnız son emniyet

CRGB px0[80], px1[64], px2[128], px3[60];
CRGB *chains[NCH] = {px0, px1, px2, px3};
uint16_t lens[NCH] = {70, 58, 112, 52};

uint32_t lastFrame = 0, lastHello = 0;
bool blackout = false, everFrame = false;

void setup() {
  Serial.setRxBufferSize(4096);
  Serial.begin(115200);
  FastLED.addLeds<WS2812B, 4, COLOR_ORDER>(px0, MAXPX[0]);
  FastLED.addLeds<WS2812B, 5, COLOR_ORDER>(px1, MAXPX[1]);
  FastLED.addLeds<WS2812B, 6, COLOR_ORDER>(px2, MAXPX[2]);
  FastLED.addLeds<WS2812B, 7, COLOR_ORDER>(px3, MAXPX[3]);
  FastLED.setMaxPowerInVoltsAndMilliamps(5, MAX_MA);
  FastLED.clear(true);
}

// --- Kare çözücü ---------------------------------------------------------
enum { S_B, S_M, S_CMD, S_N, S_LEN, S_DATA, S_SUM } st = S_B;
uint8_t nIn = 0, lenBuf[2 * NCH], lenPos = 0, sum = 0;
uint16_t inLens[NCH];
uint32_t dataLen = 0, dataPos = 0;
static uint8_t buf[3 * (80 + 64 + 128 + 60)];
char line[8]; uint8_t linePos = 0;

void applyFrame() {
  uint32_t off = 0;
  for (int c = 0; c < NCH; c++) {
    uint16_t n = c < nIn ? min<uint16_t>(inLens[c], MAXPX[c]) : 0;
    for (int k = 0; k < MAXPX[c]; k++) {
      if (k < n) chains[c][k] = CRGB(buf[off + 3 * k], buf[off + 3 * k + 1], buf[off + 3 * k + 2]);
      else chains[c][k] = CRGB::Black;
    }
    if (c < nIn) { off += 3UL * inLens[c]; lens[c] = n; }
  }
  FastLED.show();
  lastFrame = millis();
  blackout = false;
  everFrame = true;
}

void feed(uint8_t b) {
  switch (st) {
    case S_B:
      if (b == 'B') st = S_M;
      else if (b == '?') { Serial.println("ZFRLEDS 1"); }
      break;
    case S_M: st = b == 'M' ? S_CMD : S_B; break;
    case S_CMD:
      if (b == 0x01) st = S_N;
      else { if (b == 0x02) { blackout = true; FastLED.clear(true); } st = S_B; }
      break;
    case S_N:
      nIn = b; lenPos = 0;
      st = (nIn >= 1 && nIn <= NCH) ? S_LEN : S_B;
      break;
    case S_LEN:
      lenBuf[lenPos++] = b;
      if (lenPos == 2 * nIn) {
        dataLen = 0;
        for (int c = 0; c < nIn; c++) { inLens[c] = lenBuf[2 * c] | (lenBuf[2 * c + 1] << 8); dataLen += 3UL * inLens[c]; }
        dataPos = 0; sum = 0;
        st = (dataLen > 0 && dataLen <= sizeof(buf)) ? S_DATA : S_B;
      }
      break;
    case S_DATA:
      buf[dataPos++] = b; sum += b;
      if (dataPos == dataLen) st = S_SUM;
      break;
    case S_SUM:
      if (b == sum) applyFrame();          // bozuk kare sessizce atılır, bir sonraki gelir
      st = S_B;
      break;
  }
}

// --- Pi yokken ------------------------------------------------------------
void safePattern(uint32_t now) {
  // V bandı beyaz %15, stop kırmızı %25, hava girişi amber 1 Hz: araç park lambası gibi görünür
  bool on = (now / 500) % 2;
  for (int k = 0; k < MAXPX[0]; k++)
    px0[k] = k < V_PX ? CRGB(38, 34, 30) : (k < V_PX + INTAKE_PX && on ? CRGB(255, 96, 0) : CRGB::Black);
  fill_solid(px1, MAXPX[1], CRGB::Black);
  fill_solid(px2, MAXPX[2], CRGB::Black);
  fill_solid(px3, MAXPX[3], CRGB(64, 2, 0));
  FastLED.show();
}

void waitingPattern(uint32_t now) {
  // Pi açılırken: V bandının ortasında nefes alan iki piksel, stop çok kısık
  uint8_t br = 8 + (sin8(now / 8) >> 2);
  FastLED.clear();
  px0[V_PX / 2 - 1] = px0[V_PX / 2] = CRGB(br, br, br);
  fill_solid(px3, MAXPX[3], CRGB(10, 0, 0));
  FastLED.show();
}

void loop() {
  while (Serial.available()) feed(Serial.read());
  uint32_t now = millis();
  if (!blackout) {
    static uint32_t lastIdle = 0;
    if (now - lastIdle > 30) {             // ≈ 33 Hz, yalnız Pi kare yollamıyorsa
      if (!everFrame) { waitingPattern(now); lastIdle = now; }
      else if (now - lastFrame > 600) { safePattern(now); lastIdle = now; }
    }
  }
  if (now - lastFrame > 2000 && now - lastHello > 1000) {   // sensör kutusundan ayırt edilsin diye
    Serial.println("ZFRLEDS 1");
    lastHello = now;
  }
}
