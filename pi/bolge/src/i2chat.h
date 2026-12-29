// I2C hattında susan yongayı dinlendirme (yalnız ANA KART). Saf C++: asıl hattı B taşır (bolge.ino Wire, masaustu/ sahte hat).
//   B: bool yaz(adres, yazmaç, veri, boy), bool oku(adres, yazmaç, veri, boy), uint32_t ms()
// Hat takılınca (SDA ya da SCL aşağıda kaldı) her deneme Wire süresi (10 ms) kadar bekler; altı yonga peş peşe denenirse tur 60 ms uzar.
//   * Süre aşımı: yonga hemen 1 sn dinlenir ve o turda başka deneme yapılmaz (turBasi()). Bir tura en çok bir bekleme düşer.
//   * Çabuk hata (NACK): yonga yok ya da gürültü. Tek hata ölçümü 1 sn kesmesin: dinlenme peş peşe üçüncüde başlar.
//   * Dinlenmesi biten yonga tek hatada yeniden dinlenir.
#pragma once
#include <stdint.h>

namespace bm {

constexpr uint32_t I2C_DINLEN_MS = 1000, I2C_ACELE_MS = 200, I2C_TAKILI_MS = 5;
constexpr uint8_t I2C_HATA_N = 3;

template <class B>
class I2cHat {
 public:
  explicit I2cHat(B& b) : b_(b) {}
  void turBasi() { takili_ = false; }
  bool yaz(uint8_t adr, uint8_t reg, const uint8_t* d, int n) {
    Yonga* y = izin(adr);
    if (!y) return false;
    const uint32_t t = b_.ms();
    return sonuc(*y, b_.yaz(adr, reg, d, n), t);
  }
  bool oku(uint8_t adr, uint8_t reg, uint8_t* d, int n) {
    Yonga* y = izin(adr);
    if (!y) return false;
    const uint32_t t = b_.ms();
    return sonuc(*y, b_.oku(adr, reg, d, n), t);
  }
  // Bekleyen çıkış var (şarjı kes, ESC rölesini bırak): bu yonga 1 sn değil 0,2 sn dinlenir
  void acele(uint8_t adr, bool a) { if (Yonga* y = bul(adr)) y->acele = a; }
  uint16_t hata() const { return hata_; }                               // açılıştan beri, 65535'te durur. Hiç yanıt vermemiş yonganın NACK'i sayılmaz: takılı değildir

 private:
  struct Yonga { uint8_t adr, n; bool dinlen, acele, gorundu; uint32_t at; };
  Yonga* bul(uint8_t adr) {
    for (Yonga& y : y_) { if (!y.adr) y.adr = adr; if (y.adr == adr) return &y; }
    return nullptr;
  }
  Yonga* izin(uint8_t adr) {
    Yonga* y = takili_ ? nullptr : bul(adr);
    return y && (!y->dinlen || b_.ms() - y->at >= (y->acele ? I2C_ACELE_MS : I2C_DINLEN_MS)) ? y : nullptr;
  }
  bool sonuc(Yonga& y, bool ok, uint32_t t) {
    if (ok) { y.n = 0; y.dinlen = false; y.gorundu = true; return true; }
    const uint32_t now = b_.ms();
    if (now - t >= I2C_TAKILI_MS) takili_ = true;
    if ((y.gorundu || takili_) && hata_ < 65535) hata_++;
    if (y.n < I2C_HATA_N) y.n++;
    if (takili_ || y.dinlen || y.n >= I2C_HATA_N) { y.dinlen = true; y.at = now; }
    return false;
  }
  B& b_;
  Yonga y_[8] = {};
  uint16_t hata_ = 0;
  bool takili_ = false;
};

}  // namespace bm
