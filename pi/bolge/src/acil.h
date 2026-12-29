// Acil durdurma düğmesi ve ESC gücünün bağımsız kesilmesi (yalnız ANA KART). Saf C++.
// Kesmeyi DONANIM yapar: düğmenin bir kontağı gaz darbesini, öbürü sürüş iznini keser; darbe bitince GÜÇ KARTI ESC'nin gücünü de keser.
// Bu sınıf onun üstüne üç şey koyar:
//   TUTMA    Düğmeye basıldıysa ya da darbe giderken ESC'nin gücü kesildiyse sürüş kapalı kalır. Düğmeyi bırakmak yetmez:
//            önce Pi "izin yok" demeli, sonra yeniden izin vermeli (sürücünün açık komutu). Donanım kilidi de o kenarda kurulur.
//   BİLDİRİM Pi'ye DURUM paketinin 11. baytında: 16 düğme basılı, 32 yeniden açma komutu bekleniyor.
//   SINAMA   Darbe yokken ESC'nin gücü ve BEC'i 5 sn sürüyorsa bağımsız kesme çalışmıyordur: 64. Teker dönerken bakılmaz (motor geri besler).
#pragma once
#include <stdint.h>

namespace bm {

constexpr uint32_t ACIL_SUZ_MS = 20, ACIL_GUC_MS = 100, ACIL_KESME_MS = 5000;

class Acil {
 public:
  void dugme(bool basili) { ham_ = basili; }
  void izinYok() { if (!basili_ && !ham_) tut_ = false; }              // Pi'nin izinsiz sürüş paketi; düğme basılıyken sayılmaz
  // acik: DRIVE_EN açık (darbe gidiyor). oku: GÜÇ KARTI okunuyor. guc: ESC_P var. bec: ESC açık.
  void step(uint32_t now, bool acik, bool oku, bool guc, bool bec, bool donuyor) {
    if (ham_ != son_ham_) { son_ham_ = ham_; ham_at_ = now; }
    if (now - ham_at_ >= ACIL_SUZ_MS) basili_ = ham_;
    if (basili_) tut_ = true;
    if (!acik) guc_vardi_ = false;
    else if (oku && guc) { guc_vardi_ = true; guc_at_ = now; }
    else if (!oku) guc_at_ = now;
    else if (guc_vardi_ && now - guc_at_ >= ACIL_GUC_MS) tut_ = true;
    if (acik || !oku || !guc || !bec || donuyor) { kesme_at_ = now; if (oku && !guc) kesmiyor_ = false; }      // güç gerçekten kesildi: arıza biter
    else if (now - kesme_at_ >= ACIL_KESME_MS) kesmiyor_ = true;
  }
  bool tutuyor() const { return tut_; }
  uint8_t bayrak() const { return (uint8_t)((basili_ ? 16 : 0) | (tut_ ? 32 : 0) | (kesmiyor_ ? 64 : 0)); }

 private:
  bool ham_ = false, son_ham_ = false, basili_ = false, tut_ = false, guc_vardi_ = false, kesmiyor_ = false;
  uint32_t ham_at_ = 0, guc_at_ = 0, kesme_at_ = 0;
};

}  // namespace bm
