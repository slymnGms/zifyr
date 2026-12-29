// Sürüş kapalıyken motor çekiyor mu (yalnız ANA KART): ESC, sinyali kesildiği hâlde motoru sürerse son çare güç kesilir (PWR_KILL_N). Saf C++.
// Kesmek neyi bozar: DRIVE_EN kapalıyken direksiyon darbesi de zaten yoktur (ikisi aynı tampondan geçer), yani direksiyon ayrıca kaybolmaz.
// Pi düzgün kapanmadan ölür. Bu yüzden karar yalnız AKIM kanıtıyla verilir; teker dönmesi tek başına (yokuş, itilen araç) hiçbir şey kesmez.
//   A  akım ≥ esik (25 A), 0,5 sn kesintisiz
//   B  akım ≥ esik_hiz (20 A), 1 sn kesintisiz ve bu sürede teker en az dörtte bir hızlandı
// İkisi de sürüş çıkışı en az 1 sn'dir kapalıyken. Şarj fişi takılıysa, ölçüm yoksa, eksiyse ya da ölçü sınırına dayandıysa karar verilmez.
// Eşikler TAHMİN ve ikisi de elektroniğin hesaplanan en kötü çekişinin (bütün opsiyonlarla 18,8 A; olağanı ≈ 5,5 A) üstünde: yokuş aşağı
// giden, bütün ışıkları yanan araç kesilmez. Bedeli: motorun ≈ 10 A'den az çektiği kaçak görülmez. Ayar açılmadan çalışmaz (koruma.md § 5).
#pragma once
#include <stdint.h>

namespace bm {

constexpr uint32_t KACAK_KAPALI_MS = 1000, KACAK_A_MS = 500, KACAK_B_MS = 1000, KACAK_ORNEK_MS = 300;

class Kacak {
 public:
  void ayar(bool acik, int16_t esik, int16_t esik_hiz) { acik_ = acik && esik_hiz > 0 && esik >= esik_hiz && esik < 32000; esik_ = esik; esik_hiz_ = esik_hiz; }
  void ornek(bool var, int16_t ham) { yeni_ = true; var_ = var && ham > 0 && ham < 32000; ham_ = ham; }
  // aralik_us: son iki teker darbesinin arası; donuyor: son 1 sn'de darbe geldi mi
  void step(uint32_t now, bool surus_acik, bool sarj_fisi, uint32_t aralik_us, bool donuyor) {
    if (surus_acik || !basladi_) { basladi_ = true; kapali_at_ = now; }
    if (yeni_) at_ = now;
    const bool bak = acik_ && !sarj_fisi && now - kapali_at_ >= KACAK_KAPALI_MS && now - at_ <= KACAK_ORNEK_MS;
    if (!bak) { a_ = b_ = false; yeni_ = false; return; }
    if (!yeni_) return;
    yeni_ = false;
    const bool ya = var_ && ham_ >= esik_, yb = var_ && ham_ >= esik_hiz_;
    if (ya && !a_) a_at_ = now;
    a_ = ya;
    if (a_ && now - a_at_ >= KACAK_A_MS) kesti_ = true;
    if (!yb || !donuyor || !aralik_us) { b_ = false; return; }
    if (!b_) { b_ = true; b_at_ = now; ilk_us_ = aralik_us; return; }
    if (now - b_at_ < KACAK_B_MS) return;
    if (aralik_us <= ilk_us_ / 5 * 4) kesti_ = true;                    // süre 4/5'e indi = hız 5/4'e çıktı
    b_ = false;
  }
  bool kesti() const { return kesti_; }                                 // geri alınmaz: güç gidecek

 private:
  bool acik_ = false, var_ = false, yeni_ = false, basladi_ = false, a_ = false, b_ = false, kesti_ = false;
  int16_t ham_ = 0, esik_ = 0, esik_hiz_ = 0;
  uint32_t kapali_at_ = 0, at_ = 0, a_at_ = 0, b_at_ = 0, ilk_us_ = 0;
};

}  // namespace bm
