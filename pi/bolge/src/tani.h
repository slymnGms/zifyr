// Kart üstü tanı ışıkları (ZONE_F ve ZONE_R): sarı "veri", kırmızı "arıza". Yalnız kaput açıkken görünür.
// ANA KART'ta aynı ışıklar yazılımsızdır (CAN_RX ve bekçi yongası sürer): elektrik/ana-kart-sema.md → "Tanı ışıkları".
#pragma once
#include "dtc.h"
#include "park.h"

namespace bm {

// Etkin kodların en küçük tanı sayısı; 0: ışık sönük. Kapak kodları sayılmaz: ışığa bakan kişi kapağı zaten açmıştır.
//   1 CAN hattı   2 yazılım sürümü uyuşmuyor   3 Pi susuyor   4 ısı ya da fan   5 sensör yanıt vermiyor
inline uint8_t taniSayi(uint16_t kod) {
  if (kod == DTC_CAN_ERR) return 1;
  if (kod == DTC_PROTO) return 2;
  if (kod == DTC_PI_SILENT) return 3;
  for (uint8_t k = 0; k < 3; k++) {
    if (kod == dtcHot(k) || kod == dtcCrit(k) || kod == dtcFan(k)) return 4;
    if (kod == dtcSensor(k)) return 5;
    for (uint8_t c = 0; c < PARK_CH; c++) if (kod == dtcPark((uint8_t)(k + 1), c)) return 5;
  }
  return 0;
}
inline uint8_t taniSayi(const DtcStore& s) {
  uint8_t en = 0;
  for (int i = 0; i < DtcStore::N; i++) {
    const DtcEntry& e = s.at(i);
    if (!e.code || !(e.status & DTC_ACTIVE)) continue;
    const uint8_t n = taniSayi(e.code);
    if (n && (!en || n < en)) en = n;
  }
  return en;
}

class Tani {
 public:
  static constexpr uint32_t DENEME_MS = 500, VERI_MS = 40, YAN_MS = 200, ADIM_MS = 500, ARA_MS = 1200;
  void begin(uint32_t now) { bas_ = now; }
  void kare() { kare_ = true; }                  // CAN'den bir çerçeve geldi
  // sayi: taniSayi(); karart: ışıklar sönük kalsın (Pi düzgün kapandı)
  void step(uint32_t now, uint8_t sayi, bool karart) {
    // Veri: çerçeve geldikçe 40 ms yanar, 40 ms söner. Yoğun trafikte de sürekli yanık kalmaz, kırptığı görülür.
    if (now - veri_at_ >= VERI_MS) {
      if (veri_) { veri_ = false; veri_at_ = now; }
      else if (kare_) { veri_ = true; veri_at_ = now; kare_ = false; }
    }
    // Arıza: sayı kadar yanıp söner, ara verir. Sayı ancak tur bitince değişir ki yarım tur yanlış okunmasın.
    if (now - tur_at_ >= tur_n_ * ADIM_MS + (tur_n_ ? ARA_MS : 0)) { tur_n_ = sayi; tur_at_ = now; }
    const uint32_t t = now - tur_at_;
    ariza_ = tur_n_ && t < tur_n_ * ADIM_MS && t % ADIM_MS < YAN_MS;
    if (now - bas_ < DENEME_MS) { ariza_ = true; tur_n_ = 0; }          // açılışta bir kez yanar: ışık sağlam mı
    karart_ = karart;
  }
  bool veri() const { return veri_ && !karart_; }
  bool ariza() const { return ariza_ && !karart_; }

 private:
  uint32_t bas_ = 0, veri_at_ = 0, tur_at_ = 0;
  uint8_t tur_n_ = 0;
  bool kare_ = false, veri_ = false, ariza_ = false, karart_ = false;
};

}  // namespace bm
