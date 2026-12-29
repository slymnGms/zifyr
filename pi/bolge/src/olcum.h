// ANA KART'ın I2C işleri: IMU (0x68) ve GÜÇ KARTI yongaları. Saf C++: H, i2chat.h'deki I2cHat. bolge.ino ile masaüstü testi aynı kodu çalıştırır.
#pragma once
#include "anakart.h"
#include "i2chat.h"

namespace bm {

inline int16_t be16(const uint8_t* p) { return (int16_t)((p[0] << 8) | p[1]); }

template <class H>
struct Yol16 {                                 // isi.h için: 16 bitlik yazmaç, büyük uç
  H& h;
  bool yaz16(uint8_t adr, uint8_t reg, uint16_t v) { const uint8_t d[2] = {(uint8_t)(v >> 8), (uint8_t)v}; return h.yaz(adr, reg, d, 2); }
  bool oku16(uint8_t adr, uint8_t reg, uint16_t& v) { uint8_t d[2]; if (!h.oku(adr, reg, d, 2)) return false; v = (uint16_t)((d[0] << 8) | d[1]); return true; }
};

class ImuOku {                                 // MPU-6050: uyan, 44 Hz süzgeç, ± 500 °/sn, ± 4 g
 public:
  // true: h yenilendi (4 ms'de bir). Okunamadıysa h.var false
  template <class H>
  bool tik(uint32_t now, H& hat, ImuHam& h) {
    if (now - oku_ < 4) return false;
    oku_ = now;
    if (!var_ && (!denendi_ || now - dene_ >= 1000)) { denendi_ = true; dene_ = now; var_ = kur(hat); }
    h.var = false;
    uint8_t b[14];
    if (var_ && (var_ = hat.oku(0x68, 0x3B, b, 14))) {
      h.var = true;
      for (int i = 0; i < 3; i++) { h.v[i] = be16(b + 2 * i); h.v[3 + i] = be16(b + 8 + 2 * i); }
    }
    return true;
  }

 private:
  template <class H>
  static bool kur(H& hat) {
    const uint8_t a = 0x00, b = 0x03, c = 0x08;
    return hat.yaz(0x68, 0x6B, &a, 1) && hat.yaz(0x68, 0x1A, &b, 1) && hat.yaz(0x68, 0x1B, &c, 1) && hat.yaz(0x68, 0x1C, &c, 1);
  }
  bool var_ = false, denendi_ = false;
  uint32_t oku_ = 0, dene_ = 0;
};

// INA226 (0x41 pil, 0x40 direksiyon servosu) + ADS1115 (0x48, tek çevrim, kanal başına 25 ms) + TCA9534 (0x20: P0 = şarjı kes, P1 = ölçüm bölücülerini aç,
// P5 = ESC düğme rölesi çıkış; P2 6 V hazır, P3 ESC_P, P4 CHG_P giriş; P6 boş). Her yonga kendi başına kurulur:
// birinin susması öbürlerini durdurmaz. Hiçbiri yoksa (GÜÇ KARTI'sız ilk deneme) Pi'ye güç paketi gitmez: "ölçülmüyor" görünür.
class GucOku {
 public:
  template <class H>
  void tik(uint32_t now, H& hat, AnaKart& ana) {
    if (now - son_ < 25) return;
    son_ = now;
    Yol16<H> yol{hat};
    isi_.tik(now, yol);                        // motor ve ESC sıcaklığı, BEC: motor bölge kartı, ADS1115 0x49 (isi.h)
    uint8_t b[2];
    if (!ina_kur_) {
      const uint8_t ina[2] = {0x45, 0x27};                                 // 16 örnek ortalama, 1,1 ms
      ina_kur_ = hat.yaz(0x41, 0x00, ina, 2);
    }
    if (!servo_kur_) {
      const uint8_t ina[2] = {0x45, 0x2D};                                 // yalnız şönt, 16 × 2,116 ms = 34 ms: 25 ms'de bir okunur, hiçbir ölçüm kaçmaz (direksiyon.h)
      servo_kur_ = hat.yaz(0x40, 0x00, ina, 2);
    }
    uint8_t a[2];
    servo_kur_ = servo_kur_ && hat.oku(0x40, 0x01, a, 2);                  // eski GÜÇ KARTI'nda yonga yok: ISI_YOK gider
    ana.servoAkim(servo_kur_, servo_kur_ ? be16(a) : ISI_YOK, now);
    // Önce çıkış yazmacı, sonra yön: kart sıfırlandıysa basılı kalmış röle de burada bırakılır
    const uint8_t cikis = ana.tcaCikis();
    hat.acele(0x20, cikis != tca_);
    if (!tca_kur_) {
      const uint8_t yon = 0xDC;                                             // P0, P1, P5 çıkış
      tca_kur_ = hat.yaz(0x20, 0x01, &cikis, 1) && hat.yaz(0x20, 0x03, &yon, 1);
      if (tca_kur_) tca_ = cikis;
    } else if (cikis != tca_) {
      if (hat.yaz(0x20, 0x01, &cikis, 1)) tca_ = cikis; else tca_kur_ = false;   // yazılamadı: sonraki turda baştan
    }
    uint8_t giris = 0;
    const bool tcaVar = tca_kur_ && hat.oku(0x20, 0x00, &giris, 1);
    if (!tcaVar) tca_kur_ = false;
    ana.gucGiris(tcaVar, giris, now, isi_.bec(now));

    if (hat.oku(0x48, 0x00, b, 2)) g_.adc[kanal_] = be16(b); else ads_ = false;
    kanal_ = (uint8_t)((kanal_ + 1) & 3);
    if (kanal_ == 0) {
      g_.ads = ads_;
      ads_ = true;
      uint8_t s[2], v[2];
      g_.ina = ina_kur_ && hat.oku(0x41, 0x01, s, 2) && hat.oku(0x41, 0x02, v, 2);
      if (g_.ina) { g_.sont = be16(s); g_.hat = (uint16_t)be16(v); } else ina_kur_ = false;
      const bool isiVar = isi_.var(now) || servo_kur_;
      ana.isi(isiVar, isi_.ham(0, now), isi_.ham(1, now), servo_kur_ ? be16(a) : ISI_YOK);
      if (g_.ina || g_.ads || tcaVar || isiVar) ana.guc(g_);
    }
    const uint8_t c[2] = {(uint8_t)(0xC3 | (kanal_ << 4)), 0x83};           // AINk–GND, ± 4,096 V, tek çevrim, 128 örnek/sn
    if (!hat.yaz(0x48, 0x01, c, 2)) ads_ = false;
    ana.i2cHata(hat.hata());
  }

 private:
  uint32_t son_ = 0;
  uint8_t kanal_ = 0, tca_ = 0;
  bool ina_kur_ = false, servo_kur_ = false, tca_kur_ = false, ads_ = true;
  GucHam g_ = {};
  IsiOlcer isi_;
};

}  // namespace bm
