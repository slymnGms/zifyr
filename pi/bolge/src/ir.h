// IR tabancası: tek atış = bir NEC karesi (38 kHz taşıyıcı, 32 bit, ≈ 68 ms). Hazır alıcı (TSOP38238 sınıfı) ve hazır
// kütüphaneler çözer. Saf C++: yalnız süreleri üretir; taşıyıcıyı ve gönderimi bolge.ino (RMT) yapar.
#pragma once
#include <stdint.h>

namespace bm {

constexpr uint8_t IR_ADRES = 0x5A;
constexpr int IR_DARBE = 34;                    // başlık + 32 bit + bitiş
constexpr uint32_t IR_ARA_MS = 200;             // iki atış arası en az (kare 68 ms; LED'in ortalama akımı da böyle sınırlanır)
struct IrDarbe { uint16_t acik_us, kapali_us; };

inline void irKare(uint8_t kod, IrDarbe out[IR_DARBE]) {
  const uint32_t v = (uint32_t)IR_ADRES | (uint32_t)(uint8_t)~IR_ADRES << 8 | (uint32_t)kod << 16 | (uint32_t)(uint8_t)~kod << 24;
  out[0].acik_us = 9000; out[0].kapali_us = 4500;
  for (int i = 0; i < 32; i++) { out[1 + i].acik_us = 562; out[1 + i].kapali_us = (v >> i) & 1 ? 1687 : 562; }
  out[33].acik_us = 562; out[33].kapali_us = 0;
}

// Alıcı (TSOP38238: karede çıkış düşük). Kesme her kenarda darbe() çağırır: isik = az önce BİTEN düzey taşıyıcılı mıydı, us = süresi.
// Yalnız bizim adresimiz ve tersiyle tutan kod geçer: televizyon kumandası, güneş ışığı ve floresan vuruş sayılmaz.
class IrCoz {
 public:
  // true: kod() hazır
  bool darbe(bool isik, uint32_t us) {
    if (isik) {
      if (yakin(us, 9000)) { n_ = 0; v_ = 0; return false; }
      if (n_ >= 0 && !yakin(us, 562)) n_ = -1;
      return false;
    }
    if (n_ < 0) return false;
    if (n_ == 0) { n_ = yakin(us, 4500) ? 1 : -1; return false; }
    const bool bir = yakin(us, 1687);
    if (!bir && !yakin(us, 562)) { n_ = -1; return false; }
    if (bir) v_ |= 1ul << (n_ - 1);
    if (++n_ <= 32) return false;
    n_ = -1;
    const uint8_t a = v_ & 0xFF, at = (v_ >> 8) & 0xFF, k = (v_ >> 16) & 0xFF, kt = (v_ >> 24) & 0xFF;
    if (a != IR_ADRES || (uint8_t)~a != at || (uint8_t)~k != kt || !k) return false;
    kod_ = k;
    return true;
  }
  uint8_t kod() const { return kod_; }

 private:
  static bool yakin(uint32_t us, uint32_t hedef) { const uint32_t pay = hedef / 4 + 100; return us + pay >= hedef && us <= hedef + pay; }   // alıcı darbeyi uzatır ya da kısaltır
  int n_ = -1;
  uint32_t v_ = 0;
  uint8_t kod_ = 0;
};

}  // namespace bm
