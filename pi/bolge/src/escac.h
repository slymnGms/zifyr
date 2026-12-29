// ESC'yi açma (yalnız ANA KART). QuicRun WP 8BL150 G2 elektronik düğmelidir: elektrik gelince kendiliğinden açılmaz sayılır.
// GÜÇ KARTI'ndaki yalıtımlı röle (TCA9534 P5) düğmeye 0,3 sn basar; "açıldı mı" BEC geriliminden okunur: motor bölge kartındaki ADS1115 (isi.h bec). Saf C++.
//   Basma koşulu (hepsi): ESC'ye elektrik geliyor (P3) ve 1 sn oturdu, BEC kapalı diyor, bekçi nötr darbe veriyor, şarj fişi yok,
//   Pi izin veriyor. Koşul basma sırasında bozulursa röle o adımda bırakılır; hiçbir yol 0,3 sn'den uzun basmaz.
//   3 basışta açılmazsa HATA: Pi "yeniden dene" demeden bir daha basılmaz.
//   Açıkken kendi kapanırsa KAPANDI: biri düğmeye basmış olabilir; kendiliğinden yeniden açılmaz, yine Pi'nin isteği gerekir.
#pragma once
#include <stdint.h>

namespace bm {

enum EscDurum : uint8_t {
  ED_OKUNMUYOR = 0,    // GÜÇ KARTI ya da motor bölge kartı yok, I2C yanıt vermiyor: ESC elle açılır, durumu bilinmez
  ED_ELEKTRIK_YOK = 1, // Q2 kapalı: ESC'ye pil gelmiyor
  ED_KAPALI = 2,       // kapalı; koşulları ya da izni bekliyor
  ED_BASIYOR = 3,
  ED_BEKLIYOR = 4,     // basıldı, açılması bekleniyor
  ED_ACIK = 5,
  ED_HATA = 6,         // ESC_DENEME basışta açılmadı
  ED_KAPANDI = 7       // açıktı, kendi kapandı
};
constexpr uint32_t ESC_OTUR_MS = 1000, ESC_BAS_MS = 300, ESC_BEKLE_MS = 3000, ESC_SUZ_MS = 100, ESC_I2C_MS = 500;
constexpr uint8_t ESC_DENEME = 3;
constexpr uint8_t TG_6V = 0x04, TG_ESC_P = 0x08, TG_SARJ_P = 0x10, TG_ESC_ACIK = 0x40;   // TCA9534 girişleri P2, P3, P4; ESC_ACIK yongadan değil BEC ölçümünden yazılır (P6 boştur)

class EscAc {
 public:
  // GÜÇ KARTI girişleri her okunduğunda. var = false: okunamadı (tek tük hata son değeri değiştirmez).
  // bec: 1 açık, 0 kapalı, -1 okunamıyor (o zaman düğmeye basılmaz: açık ESC'yi kapatabilirdi).
  void giris(bool var, uint8_t g, uint32_t now, int8_t bec) {
    bec_yok_ = bec < 0;
    giris(var, (uint8_t)((g & ~TG_ESC_ACIK) | (bec > 0 ? TG_ESC_ACIK : 0)), now);
  }
  void giris(bool var, uint8_t g, uint32_t now) {
    if (var) { g_ = g; son_ = now; var_ = true; }
    else if (var_ && now - son_ > ESC_I2C_MS) var_ = false;
  }
  // izin: Pi açılmasını istiyor. darbe: bekçi DRIVE_EN'i açtı (ESC nötr sinyal görüyor). dene: hatayı sil, baştan başla.
  void step(uint32_t now, bool izin, bool darbe, bool sarj_fisi, bool dene) {
    if (!var_) { gec(ED_OKUNMUYOR, now); n_ = 0; return; }
    const bool ham = (g_ & TG_ESC_ACIK) != 0;
    if (ham != ham_) { ham_ = ham; ham_at_ = now; }
    if (now - ham_at_ >= ESC_SUZ_MS) acik_ = ham;
    if (!(g_ & TG_ESC_P)) { gec(ED_ELEKTRIK_YOK, now); n_ = 0; acik_ = false; return; }
    if (bec_yok_) { gec(ED_OKUNMUYOR, now); n_ = 0; acik_ = false; return; }
    if (d_ == ED_OKUNMUYOR || d_ == ED_ELEKTRIK_YOK) gec(ED_KAPALI, now);
    if (acik_) { gec(ED_ACIK, now); n_ = 0; return; }
    const bool kosul = izin && darbe && !sarj_fisi;
    switch (d_) {
      case ED_ACIK: gec(ED_KAPANDI, now); break;
      case ED_KAPALI:
        if (kosul && !ham && now - at_ >= ESC_OTUR_MS) { n_++; gec(ED_BASIYOR, now); }
        break;
      case ED_BASIYOR:
        if (!kosul) { gec(ED_KAPALI, now); if (n_) n_--; }              // yarım kalan basış denemeden sayılmaz
        else if (ham || now - at_ >= ESC_BAS_MS) gec(ED_BEKLIYOR, now);
        break;
      case ED_BEKLIYOR:
        if (!ham && now - at_ >= ESC_BEKLE_MS) gec(n_ >= ESC_DENEME ? ED_HATA : ED_KAPALI, now);
        break;
      default: break;
    }
    if (dene && (d_ == ED_HATA || d_ == ED_KAPANDI)) { n_ = 0; gec(ED_KAPALI, now); }
  }
  bool bas() const { return d_ == ED_BASIYOR; }                         // röle (P5)
  bool hazir() const { return d_ == ED_ACIK || d_ == ED_OKUNMUYOR; }    // gaz verilebilir mi
  EscDurum durum() const { return d_; }
  uint8_t deneme() const { return n_; }
  uint8_t girisler() const { return var_ ? g_ : 0; }
  bool okunuyor() const { return var_; }

 private:
  void gec(EscDurum d, uint32_t now) { if (d != d_) { d_ = d; at_ = now; } }
  EscDurum d_ = ED_OKUNMUYOR;
  uint32_t at_ = 0, son_ = 0, ham_at_ = 0;
  uint8_t g_ = 0, n_ = 0;
  bool bec_yok_ = false;
  bool var_ = false, ham_ = false, acik_ = false;
};

}  // namespace bm
