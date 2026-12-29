// Pi ↔ ANA KART (ZONE_M) USB köprüsü: paketleme ve kare yönlendirme. Saf C++; bolge.ino yalnız baytları taşır.
// Paket: COBS( tip | yük | crc16 LE ) + 0x00. Bozuk paket atılır; 0x00 her zaman yeni paketin başıdır, akış kendini toparlar.
// Tipler ve yükler ../can_protokol.md § "USB köprüsü" ile, Pi tarafı zifyr.py → KP_* / EspBridge ile aynıdır.
#pragma once
#include "bolge.h"

namespace bm {

constexpr uint8_t KP_PROTO = 1;
constexpr uint32_t KP_YENI_MS = 1000;          // beyin kartı: açılıştan sonra DURUM'un "yeni açıldım" dediği süre (5 paket)
enum KopruTip : uint8_t {
  KP_CAN = 0x01,      // Pi → kart: art arda [u16 kimlik | uzunluk << 12][veri]
  KP_SURUS = 0x02,    // [sıra][bayrak: 1 izin, 2 ESC'yi aç, 4 yeniden dene, 8 bu gaz frendir][u16 direksiyon µs][u16 gaz µs][u16 nötr µs]   ≈ 50 Hz
  KP_KAPAT = 0x03,    // [B7][4D][gecikme sn]: PWR_KILL_N bu süre sonunda çekilir (Pi kapanırken). Sürüş çıkışı açıkken ya da teker dönerken reddedilir
  KP_KIM = 0x04,      // boş: DURUM iste
  KP_SAVRULMA = 0x05, // [bayrak][güç %][u16 darbe başına yol 0,01 mm][u16 dingil mm][en büyük açı °][u16 direksiyon orta µs][u16 tam sapma µs]   10 Hz (savrulma.h)
  KP_KORUMA = 0x06,   // [bayrak: 1 servo akımını izle, 2 direksiyon arızasını sil, 4 motor kaçağında gücü kes][i16 sıkışma][u16 ms][i16 yanıt][u16 ms][u16 adım µs]
                      // [i16 kaçak][i16 kaçak + hızlanma]   akımlar ham şönt, 2,5 µV; 1 Hz ve değişince (direksiyon.h, kacak.h)
  KP_CAN_UP = 0x81,   // kart → Pi: KP_CAN ile aynı biçim
  KP_NAV = 0x82,      // [bayrak][6 × i16 ax ay az gx gy gz ham][u32 hall sayacı][u32 son aralık µs][u32 son darbeden beri µs]
  KP_NMEA = 0x83,     // GGA / RMC satırı (metin)
  KP_GUC = 0x84,      // [bayrak][i16 şönt ham][u16 hat ham][4 × i16 ADS1115 ham]   bayrak 16 varsa + [i16 motor ham][i16 ESC ham] (isi.h; 0x7FFF: ölçüm yok), ölçülüyorsa + [i16 servo şöntü ham, 2,5 µV]
  KP_SAV_DURUM = 0x86, // [SavDurum][i8 düzeltme %][düzeltme sayısı]   yalnız SAVRULMA paketi gelirken, 10 Hz
  KP_DURUM = 0x85     // [köprü sürümü][yazılım × 3][sürüş durumu][son sıra][açılış nedeni][u16 düşen CAN][u16 bozuk paket][köprü bayrakları]
                      // [ESC durumu | basış sayısı << 4][TCA9534 girişleri | 0x80 okunuyor]   [en uzun döngü turu ms]   (üçü yazılım 0.3.0'dan beri)
                      // [DirDurum][u16 I2C hata sayısı]   (0.5.0'dan beri)   köprü bayrakları: 1 kapanış bekliyor, 2 yeni açıldım, 4 kapanış isteği reddedildi, 8 motor kaçağı: güç kesiliyor
                      // (0.6.0'dan beri, acil.h) 16 acil durdurma düğmesi basılı, 32 yeniden açma komutu bekleniyor, 64 darbe yokken ESC gücü kesilmiyor
};
enum NavBayrak : uint8_t { NB_IMU = 1, NB_HALL = 2 };
enum GucBayrak : uint8_t { GB_INA = 1, GB_ADS = 2, GB_SARJ_FIS = 4, GB_SARJ_KES = 8, GB_ISI = 16 };
constexpr int KP_MAX = 240;                       // en uzun yük
constexpr int KP_HAM = KP_MAX + 3;                // tip + yük + crc
constexpr int KP_KABLO = KP_HAM + KP_HAM / 254 + 2;

// out en az n + n / 254 + 2 bayt. Dönen: ayraç dahil uzunluk.
inline int cobsKodla(const uint8_t* in, int n, uint8_t* out) {
  int w = 1, code = 0;
  uint8_t run = 1;
  for (int i = 0; i < n; i++) {
    if (in[i]) { out[w++] = in[i]; run++; }
    if (!in[i] || run == 0xFF) { out[code] = run; code = w++; run = 1; }
  }
  out[code] = run;
  out[w++] = 0;
  return w;
}
// Yerinde çözer (ayraç hariç n bayt). Dönen: çözülmüş uzunluk, bozuksa −1.
inline int cobsCoz(uint8_t* p, int n) {
  int r = 0, w = 0;
  while (r < n) {
    uint8_t run = p[r++];
    if (!run || r + run - 1 > n) return -1;
    for (int i = 1; i < run; i++) p[w++] = p[r++];
    if (run < 0xFF && r < n) p[w++] = 0;
  }
  return w;
}
// Dönen: kabloya yazılacak bayt sayısı (out ≥ KP_KABLO), yük uzunsa 0
inline int paketYaz(uint8_t tip, const uint8_t* yuk, int n, uint8_t* out) {
  if (n < 0 || n > KP_MAX) return 0;
  uint8_t ham[KP_HAM];
  ham[0] = tip;
  if (n) memcpy(ham + 1, yuk, (size_t)n);
  wr16(ham + 1 + n, crc16(ham, (size_t)(n + 1)));
  return cobsKodla(ham, n + 3, out);
}

class PaketOku {
 public:
  // Bayt bayt beslenir; true: tip() / yuk() / boy() hazır (sonraki feed'e kadar)
  bool feed(uint8_t b) {
    if (b) {
      if (n_ < (int)sizeof buf_) buf_[n_++] = b; else tasti_ = true;
      return false;
    }
    int n = tasti_ ? -1 : cobsCoz(buf_, n_);
    bool bos = n_ == 0 && !tasti_;
    n_ = 0;
    tasti_ = false;
    if (bos) return false;
    if (n < 3 || crc16(buf_, (size_t)(n - 2)) != rd16(buf_ + n - 2)) { bozuk_++; return false; }
    boy_ = n - 3;
    return true;
  }
  uint8_t tip() const { return buf_[0]; }
  const uint8_t* yuk() const { return buf_ + 1; }
  int boy() const { return boy_; }
  uint16_t bozuk() const { return bozuk_; }

 private:
  uint8_t buf_[KP_KABLO];
  int n_ = 0, boy_ = 0;
  bool tasti_ = false;
  uint16_t bozuk_ = 0;
};

// CAN kareleri ↔ yük
inline int kareYaz(const CanFrame& f, uint8_t* out) {
  wr16(out, (uint16_t)((f.id & 0x7FF) | (f.len << 12)));
  memcpy(out + 2, f.d, f.len);
  return 2 + f.len;
}
inline int kareOku(const uint8_t* p, int n, CanFrame& f) {     // dönen: tüketilen bayt, bozuksa 0
  if (n < 2) return 0;
  uint16_t h = rd16(p);
  f.id = h & 0x7FF;
  f.len = (uint8_t)(h >> 12);
  if (f.len > 8 || n < 2 + f.len) return 0;
  memset(f.d, 0, 8);
  memcpy(f.d, p + 2, f.len);
  return 2 + f.len;
}

template <int N>
class KareKuyruk {
 public:
  bool push(const CanFrame& f) {
    int s = (h_ + 1) % N;
    if (s == t_) return false;
    q_[h_] = f;
    h_ = s;
    return true;
  }
  const CanFrame* bas() const { return h_ == t_ ? nullptr : &q_[t_]; }
  void at() { if (h_ != t_) t_ = (t_ + 1) % N; }

 private:
  CanFrame q_[N];
  int h_ = 0, t_ = 0;
};

// Yönlendirme. Pi'nin ZONE_M'e özel kareleri (128 piksellik LED akışı dahil) CAN'a hiç çıkmaz.
// USB (12 Mbit/s) CAN'dan (500 kbit/s) hızlı: kareler iki kuyrukta bekler; komutlar (sınıf 0–2) LED yükünün önüne geçer.
// LED_SYNC ancak CAN'a çıkarken ZONE_M'e verilir: üç bölge aynı anda gösterir.
class Kopru {
 public:
  explicit Kopru(Zone& z) : z_(z) {}
  void piden(const CanFrame& f, uint32_t now) {
    const uint8_t node = idNode(f.id);
    const bool hepsi = node == 0;
    if (node == z_.zone()) { z_.onCan(f, now); return; }
    if (hepsi && idBase(f.id) != ID_LED_SYNC) z_.onCan(f, now);
    bool ok = (f.id >> 8) <= 2 ? acil_.push(f) : led_.push(f);
    if (!ok) { dusen_++; if (hepsi && idBase(f.id) == ID_LED_SYNC) z_.onCan(f, now); }
  }
  void candan(const CanFrame& f, uint32_t now) { z_.onCan(f, now); yukari(f); }
  // Bölge çekirdeğinin ürettikleri hem Pi'ye hem CAN'a (öbür kartlar sıcaklığı ve acil durdurmayı dinler)
  void bolgeden(const CanFrame& f) {
    yukari(f);
    const uint16_t b = idBase(f.id);
    if (b == ID_THERMAL || b == ID_ESTOP) { if (!acil_.push(f)) dusen_++; }
  }
  // CAN gönderimi: canBas() ile bak, sürücü kabul edince canGitti()
  const CanFrame* canBas() const { return acil_.bas() ? acil_.bas() : led_.bas(); }
  void canGitti(uint32_t now) {
    const bool a = acil_.bas() != nullptr;
    const CanFrame* f = canBas();
    if (!f) return;
    if (idBase(f->id) == ID_LED_SYNC) z_.onCan(*f, now);
    if (a) acil_.at(); else led_.at();
  }
  // Pi'ye gidecek KP_CAN_UP yükü (0: boş)
  int yukariYuk(uint8_t* out) {
    int n = 0;
    while (const CanFrame* f = up_.bas()) {
      if (n + 10 > KP_MAX) break;
      n += kareYaz(*f, out + n);
      up_.at();
    }
    return n;
  }
  uint16_t dusen() const { return dusen_; }

 private:
  void yukari(const CanFrame& f) { if (!up_.push(f)) dusen_++; }
  Zone& z_;
  KareKuyruk<64> acil_;
  KareKuyruk<320> led_;                           // Pi'nin jeton kovası en çok ≈ 280 kareyi bir arada bırakır
  KareKuyruk<128> up_;
  uint16_t dusen_ = 0;
};

}  // namespace bm
