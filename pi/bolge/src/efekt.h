// Pi'siz desenler: bölge kartı Pi'den kare almadığında (açılış, güvenli durum, servis, acil durdurma) kendi çizer.
// Renkler pi/esp32/zifyr_leds güvenli deseniyle aynı: V bandı beyaz %15, hava girişi amber 1 Hz, stop kırmızı %25.
// LED_FX: Pi bant genişliği harcamadan bir bölgeye yerel efekt verebilir (sabit, nefes, yanıp sönme, kovalama, şerit denemesi).
#pragma once
#include <math.h>
#include "harita.h"

namespace bm {

enum LedMode : uint8_t { LM_STREAM = 0, LM_WAIT = 1, LM_SAFE = 2, LM_SERVICE = 3, LM_BLACKOUT = 4, LM_ESTOP = 5, LM_FX = 6 };
enum FxType : uint8_t { FX_OFF = 0, FX_SOLID = 1, FX_BREATH = 2, FX_BLINK = 3, FX_CHASE = 4, FX_TEST = 5 };
struct Fx {
  uint8_t type = FX_OFF, r = 0, g = 0, b = 0, speed = 10, arg = 0;   // speed: 0,1 Hz adımı
};

inline void setPx(uint8_t* px, int i, uint8_t r, uint8_t g, uint8_t b) { px[3 * i] = r; px[3 * i + 1] = g; px[3 * i + 2] = b; }
inline float breath01(uint32_t now, uint32_t period_ms) {
  return 0.5f - 0.5f * cosf(6.2831853f * (float)(now % period_ms) / (float)period_ms);
}

// Şarj portu ışık halkası (8 piksel, kartta üretilir): beyaz kapak açık · mavi bağlandı · yeşil nabız şarj ediyor ·
// sabit yeşil doldu · amber hata. px: 3 × RING_PX bayt.
inline void renderRing(uint8_t st, uint32_t now, uint8_t* px) {
  // Her durumun biçimi de ayrıdır, renk seçilmese de okunur: yarım halka, aralıklı, nefes, tam sabit, yanıp sönen (1 Hz)
  uint8_t r = 0, g = 0, b = 0;
  float k = 1.0f;
  switch (st) {
    case CR_DOOR: r = 90; g = 84; b = 76; break;
    case CR_CONNECTED: r = 0; g = 70; b = 255; break;
    case CR_CHARGING: r = 0; g = 220; b = 60; k = 0.15f + 0.85f * breath01(now, 2000); break;
    case CR_FULL: r = 0; g = 200; b = 50; break;
    case CR_FAULT: r = 255; g = 110; b = 0; k = now % 1000 < 500 ? 1.0f : 0.0f; break;
    default: break;
  }
  for (int i = 0; i < RING_PX; i++) {
    bool on = st == CR_DOOR ? i < RING_PX / 2 : st == CR_CONNECTED ? i % 2 == 0 : true;
    setPx(px, i, on ? (uint8_t)(r * k) : 0, on ? (uint8_t)(g * k) : 0, on ? (uint8_t)(b * k) : 0);
  }
}

// px: bölge içi sırada 3 × zonePixels bayt
inline void renderLocal(uint8_t zone, LedMode mode, uint32_t now, const Fx& fx, uint8_t* px) {
  int n = zonePixels(zone);
  memset(px, 0, 3 * n);
  if (mode == LM_BLACKOUT || mode == LM_STREAM) return;
  if (mode == LM_FX) {
    uint32_t period = fx.speed ? 10000u / fx.speed : 1000u;
    if (fx.type == FX_TEST) {            // her veri çıkışı sırayla kırmızı, yeşil, mavi (%25): kablo ve renk sırası denemesi
      int off = 0, step = (int)((now / 600) % (3 * SEGMENT_COUNT));
      int seg_i = 0;
      for (const Segment& s : SEGMENTS) {
        if (s.zone != zone) { seg_i++; continue; }
        if (step / 3 == seg_i)
          for (int k = 0; k < s.n; k++) setPx(px, off + k, step % 3 == 0 ? 64 : 0, step % 3 == 1 ? 64 : 0, step % 3 == 2 ? 64 : 0);
        off += s.n;
        seg_i++;
      }
      return;
    }
    float k = fx.type == FX_SOLID ? 1.0f : fx.type == FX_BREATH ? breath01(now, period) : fx.type == FX_BLINK ? ((now % period) * 2 < period ? 1.0f : 0.0f) : 0.0f;
    for (int i = 0; i < n; i++) {
      float ki = k;
      if (fx.type == FX_CHASE) {
        float ph = (float)(now % period) / (float)period - (float)i / (float)(n > 1 ? n : 1);
        ph -= floorf(ph);
        ki = ph < 0.25f ? 1.0f - ph * 4.0f : 0.0f;
      }
      setPx(px, i, (uint8_t)(fx.r * ki), (uint8_t)(fx.g * ki), (uint8_t)(fx.b * ki));
    }
    return;
  }
  int off = 0;
  for (const Segment& s : SEGMENTS) {
    if (s.zone != zone) continue;
    for (int k = 0; k < s.n; k++) {
      int i = off + k;
      switch (mode) {
        case LM_WAIT: {                  // Pi açılırken: V bandının ortasında nefes alan iki piksel, stop çok kısık
          uint8_t br = (uint8_t)(8 + 56 * breath01(now, 2000));
          if (s.role == R_V && (k == s.n / 2 - 1 || k == s.n / 2)) setPx(px, i, br, br, br);
          else if (s.role == R_TAIL) setPx(px, i, 10, 0, 0);
          break;
        }
        case LM_SAFE:
        case LM_ESTOP: {                 // park lambası; acil durdurmada stop da 2 Hz yanıp söner
          bool on = mode == LM_SAFE ? (now / 500) % 2 : (now / 250) % 2;
          if (s.role == R_V) setPx(px, i, 38, 34, 30);
          else if (s.role == R_INTAKE && on) setPx(px, i, 255, 96, 0);
          else if (s.role == R_TAIL && (mode == LM_SAFE || on)) setPx(px, i, 64, 2, 0);
          break;
        }
        case LM_SERVICE: {               // servis modu: bütün şeritlerde yavaş kehribar nabız
          float b = 0.15f + 0.85f * breath01(now, 2400);
          setPx(px, i, (uint8_t)(48 * b), (uint8_t)(18 * b), 0);
          break;
        }
        default: break;
      }
    }
    off += s.n;
  }
}

}  // namespace bm
