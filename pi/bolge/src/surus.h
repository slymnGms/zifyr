// Sürüş çıkışı bekçisi (yalnız ANA KART): direksiyon + gaz darbeleri ve DRIVE_EN. Saf C++.
//   KAPALI  DRIVE_EN kapalı, darbe yok: GÜÇ KARTI ESC'nin gücünü de keser (≈ 0,25 sn), motor freni kalmaz. Açılışta, şarj fişi
//           takılıyken, acil durdurmada (düğme: acil.h), bölge RUN / SERVICE değilken ve
//           Pi'nin SURUS paketi 600 ms gelmediğinde.
//   NOTR    DRIVE_EN açık, gaz zorla nötr. ESC'nin gücü bu darbelerle gelir. Pi 3 sn aralıksız nötr gaz istemeden çıkılmaz (kart ya da Pi basılı gazla
//           yeniden başlasa da araç fırlamaz; ESC de bu sürede kurulur).
//   ACIK    Pi'nin istediği gider. Paket 300 ms gecikirse gaz nötre iner, gelirse sürer. ESC kapanırsa NOTR'e dönülür:
//           ESC açıldıktan sonra da 3 sn aralıksız nötr beklenir (escac.h).
// Kart sıfırlanırsa GPIO'lar yüksek empedanstır: DRIVE_EN yukarı çekili (kapalı), darbe hatları 10 kΩ ile aşağı (darbe yok).
#pragma once
#include "protokol.h"
#include "termal.h"

namespace bm {

enum SurusBayrak : uint8_t { SB_IZIN = 1, SB_ESC_AC = 2, SB_ESC_DENE = 4, SB_FREN = 8 };   // SURUS paketinin 2. baytı. FREN: bu gaz değeri frendir (direksiyon arızasında yalnız o geçer)
enum SurusDurum : uint8_t { SD_KAPALI = 0, SD_NOTR = 1, SD_ACIK = 2 };
constexpr uint32_t SURUS_NOTR_MS = 300, SURUS_KES_MS = PI_TIMEOUT_MS, SURUS_KUR_MS = 3000;
constexpr uint16_t SURUS_MIN_US = 800, SURUS_MAX_US = 2200, SURUS_NOTR_PAY_US = 20;

class Surus {
 public:
  void komut(uint8_t sira, uint8_t bayrak, uint16_t dir, uint16_t gaz, uint16_t notr, uint32_t now) {
    if (!gecerli(dir) || !gecerli(gaz) || !gecerli(notr)) return;       // bozuk komut yok sayılır: süre işlemeye devam eder
    sira_ = sira; izin_ = bayrak & SB_IZIN; bayrak_ = bayrak; dir_ = dir; gaz_ = gaz; notr_ = notr;
    son_ = now;
    var_ = true;
  }
  void step(uint32_t now, bool bolge_canli, bool sarj_fisi, bool esc_hazir = true) {
    const uint32_t yas = now - son_;
    if (!var_ || !izin_ || yas > SURUS_KES_MS || !bolge_canli || sarj_fisi) {
      durum_ = SD_KAPALI;
      if (yas > SURUS_KES_MS) var_ = false;                              // saat taşmasında eski komut canlanmasın
      return;
    }
    if (durum_ == SD_KAPALI || !esc_hazir) { durum_ = SD_NOTR; kur_ = now; }
    if (durum_ == SD_NOTR) {
      if (!notrde() || yas > SURUS_NOTR_MS) kur_ = now;
      else if (now - kur_ >= SURUS_KUR_MS) durum_ = SD_ACIK;
    }
    taze_ = yas <= SURUS_NOTR_MS;
  }
  SurusDurum durum() const { return durum_; }
  bool acik() const { return durum_ != SD_KAPALI; }                       // DRIVE_EN
  uint16_t direksiyonUs() const { return acik() ? dir_ : 0; }              // 0: darbe yok
  uint16_t gazUs() const { return !acik() ? 0 : durum_ == SD_ACIK && taze_ ? gaz_ : notr_; }
  bool taze() const { return taze_; }
  uint16_t notrUs() const { return notr_; }
  uint8_t sira() const { return sira_; }
  bool bayrak(SurusBayrak b) const { return var_ && (bayrak_ & b); }

 private:
  static bool gecerli(uint16_t us) { return us >= SURUS_MIN_US && us <= SURUS_MAX_US; }
  bool notrde() const { int d = (int)gaz_ - (int)notr_; return d <= SURUS_NOTR_PAY_US && d >= -(int)SURUS_NOTR_PAY_US; }
  SurusDurum durum_ = SD_KAPALI;
  uint8_t sira_ = 0, bayrak_ = 0;
  bool izin_ = false, var_ = false, taze_ = false;
  uint16_t dir_ = 1500, gaz_ = 1500, notr_ = 1500;
  uint32_t son_ = 0, kur_ = 0;
};

// Şarj vetosu (TCA9534 → Q3). İkinci kademe koruma BQ2947'dir ve bu koddan bağımsızdır.
// Pil sıcaklığı < 0 ya da > 45 °C, okunamıyor ya da bir hücre > 4,25 V: kes. Sıcaklık 2 °C içeri girince bırakır; aşırı
// gerilim fiş çekilene kadar tutulur.
class SarjVeto {
 public:
  bool update(bool fis, int16_t pil_deci_c, const uint16_t hucre_mv[3]) {
    if (!fis) { kes_ = false; hucre_ = false; return false; }
    for (int i = 0; i < 3; i++) if (hucre_mv[i] > 4250) hucre_ = true;
    const int16_t pay = kes_ ? 20 : 0;
    const bool isi = pil_deci_c == TEMP_NONE || pil_deci_c < 0 + pay || pil_deci_c > 450 - pay;
    kes_ = isi || hucre_;
    return kes_;
  }

 private:
  bool kes_ = false, hucre_ = false;
};

}  // namespace bm
