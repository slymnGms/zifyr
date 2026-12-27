// Aşağı bakan mesafe sensörü: VL53L0X (0x29), tek ölçüm kipi (../../dusme-algilama.md). DONANIMDA DENENMEDİ, yalnız sahte yongayla.
// Üreticinin fabrika ayarıyla çalışır: ST'nin uzun ince ayar tablosu ve SPAD düzeltmesi yazılmaz. 7 cm'de yetmesi beklenir,
// takmadan önce cetvelle ölçülecek. Kart karar vermez: okunan mm'yi ya da "yankı yok"u verir, boşluk kararı pi/dusme.py'dedir.
// Yonga susarsa hiçbir değer verilmez; zone.setDusme çağrılmayınca kart 150 ms sonra "arıza" yollar.
// Saf C++: I2C dışarıdan verilir (bolge.ino Wire, masaustu/ sahte yonga). Hiç beklemez.
#pragma once
#include <stdint.h>

namespace bm {

class Vl53 {
 public:
  static constexpr uint8_t ADRES = 0x29, KIMLIK = 0xEE;
  static constexpr uint32_t DENE_MS = 500, OLCUM_MS = 80;       // tek ölçüm ≈ 33 ms; bu sürede bitmezse yonga baştan kurulur
  static constexpr int32_t YANKI_YOK = -1;

  // B: bool yaz8(adres, yazmaç, değer), bool oku8(adres, yazmaç, &değer), bool oku16(adres, yazmaç, &değer).
  // Dönüş: yeni ölçüm var mı (mm: uzaklık ya da YANKI_YOK).
  template <class B>
  bool tik(uint32_t now, B& b, int32_t& mm) {
    if (durum_ == KAPALI) {
      if (denendi_ && now - at_ < DENE_MS) return false;
      denendi_ = true;
      at_ = now;
      if (!kur(b) || !baslat(b)) return false;
      durum_ = OLCUYOR;
      return false;
    }
    uint8_t s = 0;
    if (!b.oku8(ADRES, 0x13, s)) return dus(now);
    if (!(s & 0x07)) return now - at_ > OLCUM_MS ? dus(now) : false;
    uint8_t d = 0;
    uint16_t v = 0;
    if (!b.oku8(ADRES, 0x14, d) || !b.oku16(ADRES, 0x1E, v) || !b.yaz8(ADRES, 0x0B, 0x01)) return dus(now);
    // Durum 11: ölçüm geçerli. Öbürleri (zayıf yankı, faz hatası, menzil dışı) güvenli yana, "yankı yok" sayılır
    mm = ((d >> 3) & 0x1F) == 11 && v > 0 && v < 8190 ? (int32_t)v : YANKI_YOK;
    at_ = now;
    if (!baslat(b)) dus(now);
    return true;
  }
  bool calisiyor() const { return durum_ == OLCUYOR; }

 private:
  enum Durum : uint8_t { KAPALI, OLCUYOR };
  bool dus(uint32_t now) { durum_ = KAPALI; denendi_ = true; at_ = now; return false; }

  template <class B>
  bool kur(B& b) {
    uint8_t k = 0, g = 0;
    return b.oku8(ADRES, 0xC0, k) && k == KIMLIK
        && b.oku8(ADRES, 0x89, g) && b.yaz8(ADRES, 0x89, (uint8_t)(g | 0x01))       // giriş çıkışlar 2,8 V düzeninde
        && b.yaz8(ADRES, 0x88, 0x00) && ozel(b) && b.oku8(ADRES, 0x91, dur_) && olagan(b)
        && b.yaz8(ADRES, 0x0A, 0x04)                                                // "yeni ölçüm hazır" kesmesi
        && b.oku8(ADRES, 0x84, g) && b.yaz8(ADRES, 0x84, (uint8_t)(g & ~0x10)) && b.yaz8(ADRES, 0x0B, 0x01);
  }
  template <class B>
  bool baslat(B& b) { return ozel(b) && b.yaz8(ADRES, 0x91, dur_) && olagan(b) && b.yaz8(ADRES, 0x00, 0x01); }
  // ST'nin yazmaç bankası: 0x91 yalnız bu aralıkta okunur ve yazılır
  template <class B>
  bool ozel(B& b) { return b.yaz8(ADRES, 0x80, 0x01) && b.yaz8(ADRES, 0xFF, 0x01) && b.yaz8(ADRES, 0x00, 0x00); }
  template <class B>
  bool olagan(B& b) { return b.yaz8(ADRES, 0x00, 0x01) && b.yaz8(ADRES, 0xFF, 0x00) && b.yaz8(ADRES, 0x80, 0x00); }

  Durum durum_ = KAPALI;
  bool denendi_ = false;
  uint8_t dur_ = 0;
  uint32_t at_ = 0;
};

}  // namespace bm
