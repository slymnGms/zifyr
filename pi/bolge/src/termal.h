// Sıcaklık ve fan: NTC çevirisi, histerezisli fan eğrisi, kalkış darbesi, aşırı ısınma eşikleri.
// Fan Pi'den bağımsız çalışır: Pi sussa da kart kendi sıcaklığına ve veri yolunda duyduğu öbür kartlara göre soğutur.
// Kurallar havalandirma.md § 6 ile uyumlu: hava farkı (çıkış − giriş) 4 → 12 °C: %30 → %100, 2 °C histerezis;
// herhangi bir kart ≥ 70 °C ya da bir fan durmuşsa %100; hava sensörü yoksa kartın kendi NTC eğrisi.
#pragma once
#include <math.h>
#include <stdint.h>

namespace bm {

constexpr int16_t TEMP_NONE = 0x7FFF;      // 0,1 °C birimiyle; sensör yok / arızalı
constexpr int16_t HOT_ON = 600, HOT_OFF = 570, CRIT_ON = 750, CRIT_OFF = 700;
constexpr uint8_t THF_STALL = 1, THF_SENSOR = 2, THF_OVERRIDE = 4, THF_HOT = 8, THF_CRIT = 16, THF_STALL1 = 32;
constexpr int16_t FAN_FULL_AT = 700;      // herhangi bir kart bu sıcaklıkta: fan %100
constexpr int16_t DT_ON = 40, DT_OFF = 20, DT_FULL = 120;   // hava farkı eşikleri (0,1 °C)

// 10 kΩ NTC (B 3950) toprağa, 10 kΩ direnç 3,3 V'a; adc: bölücünün orta ucu. Dönen: 0,1 °C ya da TEMP_NONE.
inline int16_t ntcDeciC(uint16_t adc, uint16_t adc_max = 4095, float r_pull = 10000.0f, float r0 = 10000.0f, float beta = 3950.0f) {
  if (adc < 40 || adc > adc_max - 40) return TEMP_NONE;           // kısa devre ya da kopuk
  float r = r_pull * (float)adc / (float)(adc_max - adc);
  float t = 1.0f / (1.0f / 298.15f + logf(r / r0) / beta) - 273.15f;
  return (int16_t)lroundf(t * 10.0f);
}

struct FanCurve {
  int16_t t[3] = {450, 580, 700};          // 0,1 °C: açılma, orta, tam güç
  uint8_t duty[3] = {77, 178, 255};        // 0…255 (%30, %70, %100)
  int16_t hyst = 30;                       // açıldıktan sonra açılma noktasının 3 °C altında kapanır
};

inline uint8_t curveDuty(const FanCurve& c, int16_t t) {
  if (t <= c.t[0]) return c.duty[0];
  for (int i = 1; i < 3; i++)
    if (t <= c.t[i]) return (uint8_t)(c.duty[i - 1] + (int32_t)(c.duty[i] - c.duty[i - 1]) * (t - c.t[i - 1]) / (c.t[i] - c.t[i - 1]));
  return c.duty[2];
}

// Hava farkından (çıkış − giriş) fan isteği: 4 °C'de %30 ile açılır, 12 °C'de %100; 2 °C'nin altında kapanır.
struct DeltaDemand {
  bool on = false;
  uint8_t update(int16_t t_in, int16_t t_out) {
    if (t_in == TEMP_NONE || t_out == TEMP_NONE) { on = false; return 0; }
    int16_t d = (int16_t)(t_out - t_in);
    if (!on && d >= DT_ON) on = true;
    else if (on && d < DT_OFF) on = false;
    if (!on) return 0;
    if (d <= DT_ON) return 77;
    if (d >= DT_FULL) return 255;
    return (uint8_t)(77 + (int32_t)(255 - 77) * (d - DT_ON) / (DT_FULL - DT_ON));
  }
};

class Fan {
 public:
  FanCurve curve;
  // t: kartın kendi sıcaklığı (TEMP_NONE: sensör yok → %60 emniyet). floor: başka kurallardan gelen en düşük görev oranı.
  void step(int16_t t, uint32_t now, uint8_t floor = 0) {
    uint8_t want;
    if (override_) want = override_;
    else {
      if (t == TEMP_NONE) want = 153;
      else if (!on_local_) want = t >= curve.t[0] ? curveDuty(curve, t) : 0;
      else want = t < curve.t[0] - curve.hyst ? 0 : curveDuty(curve, t);
      on_local_ = want != 0 && t != TEMP_NONE;
      if (floor > want) want = floor;
    }
    if (want && !on_) kick_until_ = now + 300;                     // kalkış: 0,3 sn tam güç
    on_ = want != 0;
    duty_ = (on_ && now < kick_until_) ? 255 : want;
  }
  void setOverride(uint8_t duty) { override_ = duty; }
  uint8_t duty() const { return duty_; }
  bool overridden() const { return override_ != 0; }

 private:
  uint8_t duty_ = 0, override_ = 0;
  bool on_ = false, on_local_ = false;
  uint32_t kick_until_ = 0;
};

// 3 telli fanın devri yalnız fan sürekli beslenirken okunur: 25 kHz kesikken fanın eksisi kopar, devir ucu yalan söyler.
// Bu yüzden ara hızda 2 sn'de bir 0,2 sn tam güç verilir; ilk 60 ms atılır, kalanında kenar sayılır. Tam güçte pencereler arka arkaya gelir.
struct TachPencere {
  static constexpr uint32_t ARA = 2000, OTUR = 60, SAY = 140;
  // cagir: her döngüde. sayac: kesmenin durmadan artan sayısı. Dönen: fana yazılacak görev oranı
  uint8_t cagir(uint8_t duty, uint32_t sayac, uint32_t now, uint8_t puls) {
    yeni_ = false;
    if (!duty) { evre_ = 0; t_ = now - ARA; rpm_ = 0; return 0; }
    if (evre_ == 0 && (duty == 255 || now - t_ >= ARA)) { evre_ = 1; t_ = now; }
    if (evre_ == 1 && now - t_ >= OTUR) { evre_ = 2; ilk_ = sayac; say_t_ = now; }
    else if (evre_ == 2 && now - say_t_ >= SAY) {
      rpm_ = (uint16_t)((sayac - ilk_) * 60000UL / puls / (now - say_t_)); yeni_ = true; evre_ = 0;
    }
    return evre_ ? 255 : duty;
  }
  bool yeni() const { return yeni_; }
  uint16_t rpm() const { return rpm_; }

 private:
  uint8_t evre_ = 0;
  bool yeni_ = false;
  uint32_t t_ = 0 - ARA, say_t_ = 0, ilk_ = 0;
  uint16_t rpm_ = 0;
};

// Takometreli fan durdu mu: görev oranı ≥ %30 iken 3 sn devir yok
struct StallWatch {
  uint32_t since = 0;
  bool stalled = false;
  bool update(uint8_t duty, uint16_t rpm, uint32_t now) {
    if (duty >= 77 && rpm == 0) {
      if (!since) since = now ? now : 1;
      stalled = now - since >= 3000;
    } else {
      since = 0;
      stalled = false;
    }
    return stalled;
  }
};

// Histerezisli eşik: aşırı ısınma uyarısı ve kritik
struct Threshold {
  bool on = false;
  bool update(int16_t t, int16_t t_on, int16_t t_off) {
    if (t == TEMP_NONE) return on;
    if (!on && t >= t_on) on = true;
    else if (on && t < t_off) on = false;
    return on;
  }
};

}  // namespace bm
