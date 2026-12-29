// Direksiyon servosunun akımından arıza bulma (yalnız ANA KART): yanıt vermiyor ya da sıkıştı. Saf C++; eşikleri Pi yollar (KP_KORUMA).
// Ölçüm: GÜÇ KARTI U11 INA226 (0x40), 10 mΩ, 25 ms'de bir okunur, her değer 34 ms'nin ortalaması. Bütün eşikler TAHMİNDİR, masada ölçülecek.
//   YANITSIZ  "Akım sıfır" ayırt etmez: duran sağlam servo da ≈ 4 mA çeker, yonganın sıfır hatası 1 mA'i (sıcakla 2 mA'i) bulur. Bu yüzden
//             soru sorulur: darbe kısa sürede adim_us kadar değiştiyse servo dönmek zorundadır. Süre boyunca hiç akım görülmezse o adım
//             cevapsızdır; iki cevapsız adım (ya da iki kat büyük tek adım) arızadır. Arada görülen tek akım sayacı sıfırlar.
//   SIKISTI   Araç sürülürken kilitli akıma yakın akım süre boyunca kesilmez. Dururken bakılmaz: duran tekeri çevirmek zaten zordur.
// Arıza kendiliğinden kalkmaz: sil() yalnız araç dururken işler. Akım okunamıyorsa hiçbir karar verilmez (DD_OLCULMUYOR).
#pragma once
#include <stdint.h>

namespace bm {

enum DirDurum : uint8_t { DD_KAPALI = 0, DD_OLCULMUYOR = 1, DD_IZLIYOR = 2, DD_SAGLAM = 3, DD_YANITSIZ = 4, DD_SIKISTI = 5 };      // SAGLAM: bu açılışta servonun akım çektiği görüldü
constexpr uint32_t DIR_ORNEK_MS = 100, DIR_BLOK_MS = 100, DIR_OTUR_MS = 500;      // bu kadar örnek gelmezse ölçülmüyor · adım bu sürede tamamlanır · darbe açıldıktan sonra
constexpr int DIR_EN_AZ_ORNEK = 6;

struct DirAyar { bool acik; int16_t sikisma; uint16_t sikisma_ms; int16_t yanit; uint16_t yanit_ms, adim_us; };      // akımlar ham: 2,5 µV

class DirBekci {
 public:
  static bool gecerli(const DirAyar& a) {
    return a.yanit > 0 && a.sikisma > a.yanit && a.sikisma < 32000 && a.sikisma_ms >= 300 && a.sikisma_ms <= 5000 && a.yanit_ms >= 200 && a.yanit_ms <= 2000 && a.adim_us >= 40 && a.adim_us <= 800;
  }
  void ayar(const DirAyar& a) { if (gecerli(a)) a_ = a; }
  void ornek(bool var, int16_t ham, uint32_t now) {
    if (!var || ham == 0x7FFF) return;                                  // yonga sustu ya da ölçü sınırına dayandı
    ham_ = ham; at_ = now; yeni_ = true; var_ = true;
  }
  // us: pine giden darbe (0: yok). suruluyor: gaz nötrde değil ya da teker dönüyor
  void step(uint32_t now, uint16_t us, bool suruluyor) {
    const uint32_t dt = now - son_;
    son_ = now;
    if (var_ && now - at_ > DIR_ORNEK_MS) var_ = false;
    if (!a_.acik) { durum_ = DD_KAPALI; sifirla(); return; }
    if (ariza()) return;
    if (!var_) { durum_ = DD_OLCULMUYOR; sifirla(); yeni_ = false; return; }
    if (durum_ == DD_KAPALI || durum_ == DD_OLCULMUYOR) durum_ = DD_IZLIYOR;
    const bool yeni = yeni_;
    yeni_ = false;
    // Sıkışma: sayaç akım yüksekken dolar, düşükken iki kat hızlı boşalır (titreşen akım toplanıp eşiğe varmasın)
    if (us && suruluyor && ham_ >= a_.sikisma) dolu_ += dt; else dolu_ = dolu_ > 2 * dt ? dolu_ - 2 * dt : 0;
    if (!us || !suruluyor) dolu_ = 0;
    if (dolu_ >= a_.sikisma_ms) { durum_ = DD_SIKISTI; return; }
    // Yanıt
    if (yeni && ham_ >= a_.yanit) { cevapsiz_ = 0; soru_ = false; taban_ = us; taban_at_ = now; if (us) durum_ = DD_SAGLAM; }
    if (!us) { acildi_ = false; soru_ = false; return; }
    if (!acildi_) { acildi_ = true; acildi_at_ = now; }
    if (now - acildi_at_ < DIR_OTUR_MS) { taban_ = us; taban_at_ = now; return; }
    const uint16_t fark = us > taban_ ? us - taban_ : taban_ - us;
    if (!soru_) {
      if (fark >= a_.adim_us) { soru_ = true; soru_at_ = now; n_ = 0; en_az_ = fark; }
      else if (now - taban_at_ >= DIR_BLOK_MS) { taban_ = us; taban_at_ = now; }
      return;
    }
    if (now - soru_at_ >= 100 && fark < en_az_) en_az_ = fark;          // ilk 0,1 sn'de komut hâlâ büyüyebilir; sonrası en küçük hâliyle sayılır
    if (fark < a_.adim_us) { soru_ = false; taban_ = us; taban_at_ = now; return; }      // komut geri döndü: servo haklı olarak kıpırdamamış olabilir
    if (yeni) n_++;
    if (now - soru_at_ < a_.yanit_ms) return;
    if (n_ >= DIR_EN_AZ_ORNEK) cevapsiz_ = (uint8_t)(cevapsiz_ + (en_az_ >= 2 * a_.adim_us ? 2 : 1));
    soru_ = false; taban_ = us; taban_at_ = now;
    if (cevapsiz_ >= 2) durum_ = DD_YANITSIZ;
  }
  void sil(bool suruluyor) { if (ariza() && !suruluyor) { durum_ = DD_IZLIYOR; sifirla(); } }
  bool ariza() const { return durum_ >= DD_YANITSIZ; }
  DirDurum durum() const { return durum_; }

 private:
  void sifirla() { dolu_ = 0; cevapsiz_ = 0; soru_ = acildi_ = false; }
  DirAyar a_ = {false, 6800, 1000, 160, 300, 120};
  DirDurum durum_ = DD_KAPALI;
  int16_t ham_ = 0;
  bool var_ = false, yeni_ = false, soru_ = false, acildi_ = false;
  uint8_t cevapsiz_ = 0;
  int n_ = 0;
  uint16_t taban_ = 0, en_az_ = 0;
  uint32_t son_ = 0, at_ = 0, dolu_ = 0, taban_at_ = 0, soru_at_ = 0, acildi_at_ = 0;
};

}  // namespace bm
