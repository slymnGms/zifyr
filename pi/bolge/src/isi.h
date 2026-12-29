// Motor ve ESC sıcaklığı: motor bölge kartındaki ADS1115 (0x49, elektrik/motor-karti-sema.md), A0 motor, A1 ESC; her kanalda 10 kΩ B3950 NTC toprağa, 10 kΩ 3,3 V'a (koruma.md § 3).
// A2: ESC'nin BEC gerilimi, 100 kΩ / 75 kΩ (7,4 V → 3,17 V): "ESC açık mı" buradan okunur (escac.h).
// Kart °C hesaplamaz, sınır da uygulamaz: ham değeri yollar, kararı pi/koruma.py verir. Buradaki tek iş, güvenilmeyen ölçümü göndermemek:
// yonga susarsa, çevrimi bitmemişse ya da ayarı bizim yazdığımız değilse (beslemesi gidip geldiyse) eski değer yinelenmez, ISI_YOK gider.
// Saf C++: I2C dışarıdan verilir (bolge.ino Wire, masaustu/ sahte yonga).
#pragma once
#include <stdint.h>

namespace bm {

constexpr uint8_t ISI_ADRES = 0x49;                    // ADDR ucu VDD'ye
constexpr int16_t ISI_YOK = 0x7FFF;                    // 3,3 V'un (26400) çok üstü: Pi bunu ölçüm saymaz
constexpr uint32_t ISI_ADIM_MS = 50, ISI_ESKI_MS = 500, ISI_DENE_MS = 1000;

class IsiOlcer {
 public:
  static constexpr uint8_t KANAL = 3;
  static uint16_t ayar(uint8_t kanal) { return (uint16_t)(0xC383 | (kanal << 12)); }     // AINk–GND, ± 4,096 V, tek çevrim, 128 örnek/sn
  // B: bool yaz16(adres, yazmaç, değer), bool oku16(adres, yazmaç, &değer). Hiç beklemez; yonga yoksa saniyede bir yoklar.
  template <class B>
  void tik(uint32_t now, B& b) {
    if (basladi_ && now - son_ < (yok_ ? ISI_DENE_MS : ISI_ADIM_MS)) return;
    basladi_ = true;
    son_ = now;
    if (istendi_) {
      uint16_t c = 0, v = 0;
      // Okunan ayarda 15. bit "çevrim bitti" demektir; kalan bitler yazdığımızla aynı olmalı (kanal karışmasın)
      if (b.oku16(ISI_ADRES, 0x01, c) && c == ayar(kanal_) && b.oku16(ISI_ADRES, 0x00, v)) {
        ham_[kanal_] = (int16_t)v;
        at_[kanal_] = now;
        var_[kanal_] = true;
      }
      kanal_ = (uint8_t)((kanal_ + 1) % KANAL);
    }
    istendi_ = b.yaz16(ISI_ADRES, 0x01, ayar(kanal_));
    yok_ = !istendi_;
  }
  // kanal 0 motor, 1 ESC, 2 BEC. Bayatlayan ölçüm bir daha geçerli olmaz (saat taşınca eski değer canlanmasın).
  int16_t ham(uint8_t kanal, uint32_t now) {
    if (var_[kanal] && now - at_[kanal] > ISI_ESKI_MS) var_[kanal] = false;
    return var_[kanal] ? ham_[kanal] : ISI_YOK;
  }
  bool var(uint32_t now) {
    const bool m = ham(0, now) != ISI_YOK, e = ham(1, now) != ISI_YOK;
    return m || e;
  }

  // ESC açık mı: 1 açık, 0 kapalı, -1 okunamıyor (kart ya da K_MOTOR yok). 4,5 V üstünde açılır, 3,5 V altında kapanır.
  int8_t bec(uint32_t now) {
    const int16_t h = ham(2, now);
    if (h == ISI_YOK) return -1;
    if (h >= BEC_AC) bec_ = true;
    else if (h < BEC_KAPA) bec_ = false;
    return bec_ ? 1 : 0;
  }
  static constexpr int16_t BEC_AC = 15428, BEC_KAPA = 12000;      // V × 75 / 175 × 8000

 private:
  bool bec_ = false;
  int16_t ham_[KANAL] = {ISI_YOK, ISI_YOK, ISI_YOK};
  uint32_t at_[KANAL] = {0, 0, 0}, son_ = 0;
  bool var_[KANAL] = {false, false, false}, basladi_ = false, istendi_ = false, yok_ = false;
  uint8_t kanal_ = 0;
};

}  // namespace bm
