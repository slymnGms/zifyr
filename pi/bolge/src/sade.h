// Sade ışık çıkışı: tek kartlı araçta (hazır RC şasi) şerit yerine en çok beş kanal: far, stop, sol ve sağ sinyal, geri.
// Her kanal bir sürücü katını (MOSFET) açar; lamba pine DOĞRUDAN bağlanmaz (pi/bolge/sade-isik.md). Hangi kanalın takılı olduğu,
// pini ve kısılıp kısılamadığı Pi'den gelir (araç profili → ISIK_CFG). Kart ayar almadan hiçbir pini çıkışa çevirmez.
// Yalnız -DSADE_ISIK ile derlenen kart (zone_m_tek) begin() çağırır; öbür kartlarda bu sınıf hiçbir şey yapmaz.
#pragma once
#include "efekt.h"

namespace bm {

enum SadeKanal : uint8_t { SK_FAR = 0, SK_FREN = 1, SK_SOL = 2, SK_SAG = 3, SK_GERI = 4, SK_N = 5 };
enum SadeHata : uint8_t { SH_YOK = 0, SH_PIN = 1, SH_CIFT = 2 };              // pin listede yok / iki kanal aynı pinde
constexpr uint8_t SADE_ESIK = 64;                                             // aç-kapa kanal bu düzeyden sonra tam yanar
// Hazır ESP32-S3 kartında bacağa çıkan ve zone_m_ilk'in kullanmadığı uçlar. Dışarıda kalanlar: 0, 3, 45, 46 açılış ayarı; 19, 20 USB;
// 35–37 bazı modüllerde bellek; 38, 48 kart üstü RGB LED; 43, 44 konsol; ötekiler CAN, sürüş, I2C, GPS.
constexpr uint8_t SADE_PINLER[] = {7, 8, 9, 10, 11, 13, 16, 21};
constexpr uint8_t SADE_VARSAYILAN[SK_N] = {7, 8, 11, 13, 16};

inline bool sadePin(uint8_t pin) {
  for (uint8_t p : SADE_PINLER) if (p == pin) return true;
  return false;
}

class SadeIsik {
 public:
  void begin() { var_ = true; }
  bool var() const { return var_; }

  // ISIK_CFG: [takılı kanal maskesi, kısılabilen kanal maskesi, 5 × pin (0 = varsayılan)]. Geçersiz kanal takılmaz, ötekiler çalışır.
  void ayar(const uint8_t* d, uint8_t len) {
    if (!var_ || len < 2 + SK_N) return;
    const uint16_t ozet = crc16(d, 2 + SK_N);
    if (ayarli_ && ozet == ozet_) return;
    ozet_ = ozet;
    ayarli_ = true;
    istenen_ = d[0] & ((1u << SK_N) - 1);
    pwm_ = d[1];
    takili_ = 0;
    hata_ = SH_YOK;
    for (uint8_t k = 0; k < SK_N; k++) {
      pin_[k] = -1;
      if (!(istenen_ & (1u << k))) continue;
      const uint8_t p = d[2 + k] ? d[2 + k] : SADE_VARSAYILAN[k];
      if (!sadePin(p)) { hata_ = SH_PIN; continue; }
      bool cift = false;
      for (uint8_t j = 0; j < k; j++) if (pin_[j] == (int8_t)p) cift = true;
      if (cift) { hata_ = SH_CIFT; continue; }
      pin_[k] = (int8_t)p;
      takili_ |= (uint8_t)(1u << k);
    }
    bildir_ = true;
  }
  // ISIK_CMD: [5 × düzey]. Pi yenilemezse PI_TIMEOUT_MS sonra güvenli desene dönülür.
  void komut(const uint8_t* d, uint8_t len, uint32_t now) {
    if (!var_ || len < SK_N) return;
    memcpy(istek_, d, SK_N);
    istek_at_ = now;
  }
  // Çalışmaya her girişte: eski komut unutulur, ilk komut için PI_TIMEOUT_MS tanınır
  void basla(uint32_t now) { memset(istek_, 0, sizeof istek_); istek_at_ = now; }

  void step(LedMode m, const Fx& fx, uint32_t now) {
    if (!var_) return;
    uint8_t d[SK_N] = {};
    if (m == LM_STREAM && now - istek_at_ > PI_TIMEOUT_MS) m = LM_SAFE;        // Pi yaşıyor ama ışık komutu kesildi
    const bool bir = (now / 500) % 2, iki = (now / 250) % 2;
    switch (m) {
      case LM_STREAM: memcpy(d, istek_, SK_N); break;
      case LM_SAFE: d[SK_FAR] = 38; d[SK_FREN] = 64; d[SK_SOL] = d[SK_SAG] = bir ? 255 : 0; break;      // şeritteki park deseni
      case LM_ESTOP: d[SK_FAR] = 38; d[SK_FREN] = iki ? 255 : 0; d[SK_SOL] = d[SK_SAG] = iki ? 255 : 0; break;
      case LM_WAIT: d[SK_FAR] = (uint8_t)(2 + 14 * breath01(now, 2000)); d[SK_FREN] = 10; break;
      case LM_SERVICE: d[SK_SOL] = d[SK_SAG] = (uint8_t)(255 * (0.15f + 0.85f * breath01(now, 2400))); break;
      case LM_FX:
        if (fx.type == FX_TEST) {                                              // takılı kanallar sırayla: kablo denemesi
          int n = 0, sira;
          for (uint8_t k = 0; k < SK_N; k++) n += (takili_ >> k) & 1;
          if (!n) break;
          sira = (int)((now / 600) % n);
          for (uint8_t k = 0; k < SK_N; k++) if (((takili_ >> k) & 1) && sira-- == 0) d[k] = 255;
        } else {
          memcpy(d, istek_, SK_N);                                             // şerit efektlerinin karşılığı yok
        }
        break;
      default: break;                                                          // karartma: sönük
    }
    for (uint8_t k = 0; k < SK_N; k++)
      gorev_[k] = !(takili_ & (1u << k)) ? 0 : (pwm_ & (1u << k)) ? d[k] : d[k] >= SADE_ESIK ? 255 : 0;
  }

  int8_t pin(uint8_t k) const { return k < SK_N ? pin_[k] : (int8_t)-1; }      // −1: kanal takılı değil
  uint8_t gorev(uint8_t k) const { return k < SK_N ? gorev_[k] : 0; }          // 0…255
  uint8_t takili() const { return takili_; }
  // ISIK_STAT: [takılan maske, istenen maske, hata, ayar özeti u16]; ayar gelmeden özet 0
  void stat(uint8_t* d) const { d[0] = takili_; d[1] = istenen_; d[2] = hata_; wr16(d + 3, ayarli_ ? ozet_ : 0); }
  bool popBildir() { bool b = bildir_; bildir_ = false; return b; }

 private:
  bool var_ = false, ayarli_ = false, bildir_ = false;
  uint8_t takili_ = 0, istenen_ = 0, pwm_ = 0, hata_ = SH_YOK;
  uint8_t istek_[SK_N] = {}, gorev_[SK_N] = {};
  int8_t pin_[SK_N] = {-1, -1, -1, -1, -1};
  uint16_t ozet_ = 0;
  uint32_t istek_at_ = 0;
};

}  // namespace bm
