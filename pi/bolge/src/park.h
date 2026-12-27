// Park sensörleri: kart başına 4 tek hatlı ultrasonik dönüştürücü (park-sensorleri.md, kablo-demeti.md "2. tur").
// Çekirdek donanıma dokunmaz: bolge.ino dilim başında tick()'in verdiği kanalları ateşler, yankı zamanlarını
// (µs) onEcho() ile geri verir; çekirdek mesafeye çevirir, süzer, arızayı izler ve PARK_DIST / PARK_STAT yükünü kurar.
//
// Ateşleme: 3 dilim × 12,5 ms = 37,5 ms çevrim. Dilim numarası Pi saatinden (kalp atışındaki ms) hesaplanır:
// üç kart aynı dilimi aynı anda görür, komşu karttaki sensörle aynı anda ateşlenmez.
//   dilim 0: F1 F4 R1 R4   ·   dilim 1: F3 R2 SFL SRR   ·   dilim 2: F2 R3 SFR SRL
#pragma once
#include "harita.h"

namespace bm {

constexpr int PARK_CH = 4;                 // kartta dolu kanal sayısı
constexpr int PARK_SLOTS = 6;              // PARK_DIST'in taşıdığı kanal (4: düşme sensörü, yoksa "ölçülmedi"; 5 boş)
constexpr uint8_t PARK_SLICES = 3;
constexpr uint16_t PARK_SLICE_DEFAULT = 125;   // 0,1 ms
constexpr uint16_t PARK_RANGE_DEFAULT = 150;   // cm
constexpr uint16_t PARK_NEAR_RANGE = 50;       // cm: "yalnız yakın" kipinde (kısa darbe)
// Dönüşümlü darbede "yankı yok" yalnız o darbenin görebildiği yerdeki engeli siler (2 mm'lik adım):
constexpr uint16_t PARK_LONG_BLIND = 125;      // 25 cm: uzun darbe çınlaması en kötü 24 cm'yi örter (park-sensorleri.md § 6)
constexpr uint16_t PARK_SHORT_SURE = 200;      // 40 cm: kısa darbe buraya kadar güvenle görür (menzili 50 cm)
constexpr uint16_t PARK_NEAR_WATCH = 300;      // 60 cm: bir kanalda bundan yakın yankı varken kısa darbe sıklaşır

// PARK_DIST özel değerleri (10 bit; 0…1000 = 2 mm adımla 0…200 cm)
constexpr uint16_t PD_MAX = 1000, PD_ABSENT = 1019, PD_SKIP = 1020, PD_NEAR = 1021, PD_NONE = 1022, PD_FAULT = 1023;
enum ParkMode : uint8_t { PM_OFF = 0, PM_ON = 1, PM_NEAR = 2 };
constexpr uint8_t PKF_ALTERNATE = 1, PKF_JITTER = 2;      // PARK_CMD bayrağı: kısa darbe araya girer (shortPulse), dilim kaydırma

struct ParkDef {
  uint8_t zone, ch, slice;
  const char* name;
};
// Kaynak: kablo-demeti.md → "Park sensörleri (12)". Pi'deki eşi config.json → sonars (zone + ch) ve PARK_SLICES.
constexpr ParkDef PARKS[] = {
  {N_F, 0, 0, "F1"},  {N_F, 1, 2, "F2"},  {N_F, 2, 1, "F3"},  {N_F, 3, 0, "F4"},
  {N_M, 0, 1, "SFL"}, {N_M, 1, 2, "SRL"}, {N_M, 2, 1, "SRR"}, {N_M, 3, 2, "SFR"},
  {N_R, 0, 0, "R1"},  {N_R, 1, 1, "R2"},  {N_R, 2, 2, "R3"},  {N_R, 3, 0, "R4"},
};
inline uint8_t parkSliceMask(uint8_t zone, uint8_t slice) {
  uint8_t m = 0;
  for (const ParkDef& p : PARKS) if (p.zone == zone && p.slice == slice) m |= (uint8_t)(1u << p.ch);
  return m;
}
// Sensör başına arıza kodu: C-061…064 ön (F1…F4), C-065…068 yan (SFL, SRL, SRR, SFR), C-069…072 arka (R1…R4)
constexpr uint16_t dtcPark(uint8_t zone, uint8_t ch) { return dtc('C', (uint16_t)(61 + 4 * (zone - 1) + ch)); }
// Kirli / ıslak (çınlama sürekli uzun): C-073 tampon sensörleri (ön, arka kart), C-074 yan sensörler (orta kart)
constexpr uint16_t dtcParkDirty(uint8_t zone) { return dtc('C', zone == N_M ? 74 : 73); }

// Pi saatinden (ms) dilim sayacı: n % 3 = dilim, n / 3 = çevrim
inline uint32_t parkSliceNo(uint32_t pi_ms, uint16_t slice_01ms) { return (uint32_t)(((uint64_t)pi_ms * 10u) / (slice_01ms ? slice_01ms : PARK_SLICE_DEFAULT)); }

// Yankı süresi (µs, gidiş-dönüş) → 2 mm'lik adım. Ses hızı sıcaklıkla düzeltilir: c = 331,3 + 0,606 × T (m/sn).
inline uint16_t parkEchoUnits(uint32_t echo_us, int16_t temp_deci_c = 200) {
  int32_t c10 = 3313 + (int32_t)606 * temp_deci_c / 1000;          // 0,1 m/sn
  uint32_t u = (uint32_t)(((uint64_t)echo_us * (uint32_t)c10 + 20000u) / 40000u);
  return (uint16_t)(u > 0xFFFF ? 0xFFFF : u);
}

// 6 × 10 bit mesafe + 4 bit sıra no → 8 bayt (küçük uç, 64 bit tek sayı)
inline void parkPack(const uint16_t d[PARK_SLOTS], uint8_t seq, uint8_t out[8]) {
  uint64_t v = 0;
  for (int i = 0; i < PARK_SLOTS; i++) v |= (uint64_t)(d[i] & 0x3FF) << (10 * i);
  v |= (uint64_t)(seq & 15) << 60;
  for (int i = 0; i < 8; i++) out[i] = (uint8_t)(v >> (8 * i));
}
inline uint8_t parkUnpack(const uint8_t in[8], uint16_t d[PARK_SLOTS]) {
  uint64_t v = 0;
  for (int i = 0; i < 8; i++) v |= (uint64_t)in[i] << (8 * i);
  for (int i = 0; i < PARK_SLOTS; i++) d[i] = (uint16_t)((v >> (10 * i)) & 0x3FF);
  return (uint8_t)(v >> 60);
}

// Araç (ya da engel) hareket ederken iki ölçümün arası bu hıza kadar açılabilir; daha hızlı atlama yankı hatası sayılır.
// Asistanın güvenli hız sınırı 3,5 m/sn'dir (zifyr.py → guvenli_hiz); üstü pay.
constexpr uint16_t PARK_APPROACH_MMPS = 4000;
inline uint16_t parkApproachUnits(uint16_t slice_01ms) {            // bir çevrimde (3 dilim) yaklaşma payı, 2 mm'lik adım
  return (uint16_t)((uint32_t)PARK_APPROACH_MMPS * PARK_SLICES * slice_01ms / 20000u);
}

// Son üç ham ölçümden çıkış. h[0] en yeni; g1, g2: h[0]–h[1] ve h[1]–h[2] arasındaki çevrim sayısı; yak: çevrim başına
// yaklaşma payı. Sırayla:
//   1) en az ikisi ± 3 cm içinde: onların ortancası (duran engel; tek seferlik sahte yankı elenir)
//   2) aradaki fark hareketle açıklanabiliyor: üçü aynı hızla ilerliyorsa en yenisi; değilse en yavaş değişen çiftin yakını
//      (tek sahte yankı gerçek yaklaşmadan hızlı atlar, elenir)
//   3) üç geçerli yankı var ama uyuşmuyor: en yakını. İki geçerli yankı uyuşmuyor, üçüncüsü boş: PD_SKIP ("bilinmiyor")
//   4) en çok bir yankı: yankı yok
// Geçerli iki yankı varken sonuç hiçbir zaman PD_NONE ("yol açık") olmaz.
inline uint16_t parkFilter(const uint16_t h[3], uint8_t g1 = 1, uint8_t g2 = 1, uint16_t yak = 75) {
  const int TOL = 15;                                              // 3 cm = 15 adım
  uint16_t v[3];
  int at[3] = {0, g1, g1 + g2}, t[3];                              // t: geçerli ölçümün yaşı (çevrim)
  int n = 0, near = 0;
  for (int i = 0; i < 3; i++) {
    if (h[i] <= PD_MAX) { v[n] = h[i]; t[n++] = at[i]; }
    else if (h[i] == PD_NEAR) near++;
  }
  if (near >= 2) return PD_NEAR;
  // 1) sıralı kopyada ± 3 cm uyum
  uint16_t s[3] = {0, 0, 0};
  for (int i = 0; i < n; i++) s[i] = v[i];
  for (int i = 0; i < n; i++)
    for (int j = i + 1; j < n; j++) if (s[j] < s[i]) { uint16_t x = s[i]; s[i] = s[j]; s[j] = x; }
  if (n == 3 && s[1] - s[0] <= TOL && s[2] - s[1] <= TOL) return s[1];
  if (n >= 2 && s[1] - s[0] <= TOL) return (uint16_t)((s[0] + s[1]) / 2);
  if (n == 3 && s[2] - s[1] <= TOL) return (uint16_t)((s[1] + s[2]) / 2);
  // 2) hareket: çiftin farkı, aradaki çevrim × yak'ı aşmıyor
  int best = -1, bd = 0, bg = 1;
  for (int i = 0; i < n; i++)
    for (int j = i + 1; j < n; j++) {
      int fark = (int)v[j] - v[i], a = fark < 0 ? -fark : fark, g = t[j] - t[i];
      if (g < 1) g = 1;
      if (a > g * yak) continue;
      if (best < 0 || (long)a * bg < (long)bd * g) { best = v[i] < v[j] ? v[i] : v[j]; bd = a; bg = g; }
    }
  if (n == 3 && g1 && g2) {
    int a = (int)v[1] - v[0], b = (int)v[2] - v[1];                // yaklaşma: ikisi de artı
    if (a > 0 && b > 0 && a <= g1 * yak && b <= g2 * yak) {
      int f = a * g2 - b * g1;
      if ((f < 0 ? -f : f) <= 2 * TOL * g1 * g2) return v[0];
    }
  }
  if (best >= 0) return h[0] == PD_NEAR && best <= yak ? PD_NEAR : (uint16_t)best;   // yakın engel çınlamaya girdi: çok yakın
  if (n >= 1 && near >= 1) return PD_NEAR;                         // yaklaşırken: bir ölçüm yakın mesafe, biri çınlama
  // 3) ve 4)
  return n == 3 ? s[0] : n == 2 ? PD_SKIP : PD_NONE;
}

// Tek hattın kenar yakalaması. Sensör, kart hattı bıraktıktan en çok 20 µs sonra kendisi tutar ve çınlama bitene kadar
// (en az 100 µs) bırakmaz: ilk PARK_TUT_US içindeki yükselme çınlamanın sonu değildir (elektrik/bolge-kartlari-sema.md § 4).
constexpr uint32_t PARK_TUT_US = 80;
struct ParkYaka {
  volatile uint32_t t0, ring, echo;
  volatile uint8_t st;                                                 // 0 boş, 1 çınlıyor, 2 yankı bekliyor, 3 bitti
  __attribute__((always_inline)) inline void kenar(uint32_t t, bool yuksek) {   // kesmede çağrılır
    if (st == 1 && yuksek) { if (t - t0 >= PARK_TUT_US) { ring = t - t0; st = 2; } }
    else if (st == 2 && !yuksek) { echo = t - t0; st = 3; }
  }
  // Dinleme bitti: çınlama süresi. 0 = sensör hattı hiç tutmadı (yok / bozuk); hat hâlâ düşükse çok uzun çınlama (çok yakın / ıslak)
  uint32_t cinlama(bool yuksek, uint32_t dinleme_us) const { return st == 1 ? (yuksek ? 0 : dinleme_us) : ring; }
};

class ParkDriver {
 public:
  static constexpr uint8_t FAULT_AFTER = 8;          // art arda yanıtsız çevrim (≈ 300 ms) → arıza
  static constexpr uint16_t DIRTY_AFTER = 133;       // art arda uzun çınlamalı çevrim (≈ 5 sn) → kirli / ıslak

  void begin(uint8_t zone) {
    zone_ = zone;
    for (uint8_t s = 0; s < PARK_SLICES; s++) slice_mask_[s] = parkSliceMask(zone, s);
    for (int c = 0; c < PARK_CH; c++) { hist_[c][0] = hist_[c][1] = hist_[c][2] = PD_SKIP; at_[c][0] = at_[c][1] = at_[c][2] = 0; out_[c] = PD_SKIP; }
  }
  // PARK_CMD: [kip, kanal maskesi, menzil cm, dilim 0,1 ms (0 = 125), bayrak]
  void command(uint8_t mode, uint8_t mask, uint8_t range_cm, uint8_t slice_01ms, uint8_t flags) {
    mode_ = mode > PM_NEAR ? PM_ON : mode;
    mask_ = (uint8_t)(mask & ((1u << PARK_CH) - 1));
    range_cm_ = range_cm ? range_cm : PARK_RANGE_DEFAULT;
    slice_ = slice_01ms ? slice_01ms : PARK_SLICE_DEFAULT;
    flags_ = flags;
  }
  void setPresent(uint8_t mask) { present_ = (uint8_t)(mask & ((1u << PARK_CH) - 1)); }   // paneli takılı kanallar
  void setSkip(uint8_t mask) { skip_ = mask; }                                             // kapak açık: bu kanallar ölçülmez
  void setAsagi(uint16_t birim) { asagi_ = birim; }                                         // düşme sensörü: 2 mm adım ya da PD_*
  void setRingLimit(uint16_t us) { if (us >= 200) ring_limit_ = us; }
  void setTemp(int16_t deci_c) { temp_ = deci_c == TEMP_NONE_ ? 200 : deci_c; }

  // Her adımda çağrılır. Yeni dilim başladıysa önceki dilimi kapatır; bu dilimde ateşlenecek kanal maskesini döndürür
  // (aynı dilim içinde ikinci çağrıda 0). live = false: ölçüm durur.
  uint8_t tick(uint32_t pi_ms, bool live) {
    if (!live || mode_ == PM_OFF) { started_ = false; fired_ = 0; return 0; }
    uint32_t n = parkSliceNo(pi_ms, slice_);
    if (started_ && n == slice_no_) return 0;
    if (started_) {
      closeSlice();
      if (n / PARK_SLICES != slice_no_ / PARK_SLICES) closeCycle();
    }
    started_ = true;
    slice_no_ = n;
    lfsr_ = (uint16_t)((lfsr_ >> 1) ^ ((uint16_t)(-(int16_t)(lfsr_ & 1u)) & 0xB400u));
    fired_ = (uint8_t)(slice_mask_[n % PARK_SLICES] & mask_ & present_ & (uint8_t)~skip_);
    got_ = 0;
    return fired_;
  }
  // Kısa darbe mi (yakın bölge: kör mesafe ≈ 6–8 cm, menzil ≈ 50 cm). Dönüşümlü kipte: karttaki bir kanal 60 cm'den
  // yakında yankı görüyorsa iki çevrimde bir, yoksa dört çevrimde bir (menzil seyrelmesin; uzun darbenin kör bölgesi yine yoklansın).
  bool shortPulse() const {
    const uint32_t n = slice_no_ / PARK_SLICES;
    return mode_ == PM_NEAR || ((flags_ & PKF_ALTERNATE) && (n & 1u) && (watch_ || (n & 2u)));
  }
  // Dilim başına rastgele kaydırma (0…1000 µs): sahte yankı çevrimden çevrime yer değiştirir, gerçek hedef değiştirmez
  uint16_t jitterUs() const { return (flags_ & PKF_JITTER) ? (uint16_t)(lfsr_ % 1001u) : 0; }
  uint16_t listenUs() const { return (uint16_t)((uint32_t)rangeCm() * 2u * 10000u / 343u + 750u); }   // gidiş-dönüş + darbe + zarf
  uint16_t rangeCm() const { return shortPulse() && range_cm_ > PARK_NEAR_RANGE ? PARK_NEAR_RANGE : range_cm_; }

  // Donanım: ateşlenen kanalın sonucu. ring_us: çınlama süresi (0 = dönüştürücü hiç yanıt vermedi),
  // echo_us: ateşlemeden ilk yankıya süre (0 = dinleme penceresinde yankı yok).
  void onEcho(uint8_t ch, uint32_t echo_us, uint32_t ring_us) {
    if (ch >= PARK_CH || !(fired_ & (1u << ch)) || (got_ & (1u << ch))) return;
    got_ |= (uint8_t)(1u << ch);
    if (!ring_us) { miss(ch); return; }
    miss_[ch] = 0;
    ring_sum_ += ring_us / 10;
    ring_n_++;
    uint16_t raw;
    if (ring_us > ring_limit_) raw = PD_NEAR;
    else if (!echo_us) raw = PD_NONE;
    else {
      uint16_t u = parkEchoUnits(echo_us, temp_);
      raw = u > rangeCm() * 5u ? PD_NONE : u;
    }
    if (raw == PD_NEAR) { if (long_[ch] < 0xFFFF) long_[ch]++; } else long_[ch] = 0;
    if (raw == PD_NONE) none(ch); else put(ch, raw);
  }

  // Çevrim bitti mi: PARK_DIST yükü hazırsa doldurur
  bool popDist(uint8_t out[8]) {
    if (!ready_) return false;
    ready_ = false;
    uint16_t d[PARK_SLOTS];
    for (int c = 0; c < PARK_SLOTS; c++) d[c] = c < PARK_CH ? out_[c] : c == PARK_CH ? asagi_ : PD_SKIP;
    parkPack(d, seq_, out);
    seq_ = (uint8_t)((seq_ + 1) & 15);
    return true;
  }
  // PARK_STAT: [sağlam maskesi, kirli maskesi, gürültü, ortalama çınlama (10 µs), çevrim u16, atılan ölçüm, takılı maskesi]
  void stat(uint8_t out[8]) {
    out[0] = (uint8_t)(present_ & (uint8_t)~faultMask());
    out[1] = dirtyMask();
    out[2] = noise_ > 255 ? 255 : (uint8_t)noise_;
    uint32_t avg = ring_n_ ? ring_sum_ / ring_n_ : 0;
    out[3] = avg > 255 ? 255 : (uint8_t)avg;
    wr16(out + 4, (uint16_t)cycles_);
    out[6] = rejected_ > 255 ? 255 : (uint8_t)rejected_;
    out[7] = present_;
    noise_ = rejected_ = 0;
    ring_sum_ = ring_n_ = 0;
  }
  uint8_t faultMask() const {
    uint8_t m = 0;
    for (int c = 0; c < PARK_CH; c++) if (miss_[c] >= FAULT_AFTER && (present_ & (1u << c))) m |= (uint8_t)(1u << c);
    return m;
  }
  uint8_t dirtyMask() const {
    uint8_t m = 0;
    for (int c = 0; c < PARK_CH; c++) if (long_[c] >= DIRTY_AFTER) m |= (uint8_t)(1u << c);
    return m;
  }
  uint16_t dist(uint8_t ch) const { return ch < PARK_CH ? out_[ch] : PD_SKIP; }
  uint8_t mode() const { return mode_; }
  uint8_t slice() const { return (uint8_t)(slice_no_ % PARK_SLICES); }
  uint32_t cycles() const { return cycles_; }
  uint8_t present() const { return present_; }

 private:
  static constexpr int16_t TEMP_NONE_ = 0x7FFF;
  void put(uint8_t ch, uint16_t raw) {
    for (int i = 2; i > 0; i--) { hist_[ch][i] = hist_[ch][i - 1]; at_[ch][i] = at_[ch][i - 1]; }
    hist_[ch][0] = raw;
    at_[ch][0] = cycles_;
    fresh_ |= (uint8_t)(1u << ch);
  }
  // Darbe attı, yankı dönmedi. Dönüşümlü kipte bu yalnız o darbenin görebildiği yankıyı çürütür: kısa darbe uzağı, uzun darbe
  // çınlamanın örttüğü yakını göremez. Göremediği bir engel varsa "yankı yok" geçmişe girip onu silmez.
  void none(uint8_t ch) {
    fresh_ |= (uint8_t)(1u << ch);
    const bool kisa = shortPulse();
    if (mode_ == PM_NEAR || !(flags_ & PKF_ALTERNATE) || range_cm_ <= PARK_NEAR_RANGE) { put(ch, PD_NONE); return; }
    int yeni = -1, gorulen = 0, gorulmeyen = 0;
    for (int i = 0; i < 3; i++) {
      const uint16_t e = hist_[ch][i];
      if (e > PD_MAX) continue;
      const bool g = kisa ? e <= PARK_SHORT_SURE : e > PARK_LONG_BLIND;
      if (yeni < 0) yeni = g ? i : 3;
      if (g) gorulen++; else gorulmeyen++;
    }
    if (!gorulmeyen) { if (!kisa || gorulen) put(ch, PD_NONE); return; }
    if (yeni > 2) return;                                             // en yeni yankıyı bu darbe göremezdi
    for (int i = yeni; i < 2; i++) { hist_[ch][i] = hist_[ch][i + 1]; at_[ch][i] = at_[ch][i + 1]; }   // yalnız çürütülen yankı çıkar
    hist_[ch][2] = PD_SKIP;
  }
  // Kanalın geçmişindeki en yeni geçerli yankı; yoksa PD_NONE
  uint16_t lastEcho(uint8_t ch) const {
    for (int i = 0; i < 3; i++) if (hist_[ch][i] <= PD_MAX) return hist_[ch][i];
    return PD_NONE;
  }
  uint8_t gap(uint8_t ch, int i) const {                             // iki ölçümün arası (çevrim); çok eskiyse pay büyümez
    const uint32_t g = at_[ch][i] - at_[ch][i + 1];
    return (uint8_t)(g < 1 ? 1 : g > 3 ? 3 : g);
  }
  void miss(uint8_t ch) { if (miss_[ch] < 255) miss_[ch]++; long_[ch] = 0; put(ch, PD_NONE); }
  void closeSlice() {
    for (uint8_t c = 0; c < PARK_CH; c++)
      if ((fired_ & (1u << c)) && !(got_ & (1u << c))) miss(c);    // donanım sonuç vermedi: yanıt yok say
    fired_ = 0;
  }
  void closeCycle() {
    cycles_++;
    watch_ = false;
    for (uint8_t c = 0; c < PARK_CH; c++) {
      const uint8_t bit = (uint8_t)(1u << c);
      if (!(present_ & bit)) { out_[c] = PD_ABSENT; miss_[c] = 0; long_[c] = 0; continue; }
      if (!(mask_ & bit) || (skip_ & bit)) { out_[c] = PD_SKIP; continue; }
      if (miss_[c] >= FAULT_AFTER) { out_[c] = PD_FAULT; continue; }
      if (hist_[c][0] == PD_NEAR || lastEcho(c) <= PARK_NEAR_WATCH) watch_ = true;
      if (!(fresh_ & bit)) continue;                               // bu çevrimde ölçülmedi: eski değer kalır
      uint16_t f = parkFilter(hist_[c], gap(c, 0), gap(c, 1), parkApproachUnits(slice_));
      if ((f == PD_NONE || f == PD_SKIP) && hist_[c][0] <= PD_MAX) { rejected_++; noise_++; }   // tek başına kalan yankı: gürültü sayılır
      out_[c] = f;
    }
    fresh_ = 0;
    ready_ = true;
  }

  uint8_t zone_ = 0, mode_ = PM_ON, mask_ = 0x0F, present_ = 0x0F, skip_ = 0, flags_ = PKF_JITTER;
  uint16_t range_cm_ = PARK_RANGE_DEFAULT, slice_ = PARK_SLICE_DEFAULT, ring_limit_ = 1800, lfsr_ = 0xACE1u;
  int16_t temp_ = 200;
  uint8_t slice_mask_[PARK_SLICES] = {};
  uint32_t slice_no_ = 0, cycles_ = 0, ring_sum_ = 0, ring_n_ = 0;
  bool started_ = false, ready_ = false, watch_ = false;
  uint8_t fired_ = 0, got_ = 0, fresh_ = 0, seq_ = 0;
  uint16_t asagi_ = PD_SKIP;
  uint16_t hist_[PARK_CH][3], out_[PARK_CH];
  uint32_t at_[PARK_CH][3];                          // hist_ ölçümlerinin çevrim numarası
  uint8_t miss_[PARK_CH] = {};
  uint16_t long_[PARK_CH] = {};
  uint16_t noise_ = 0, rejected_ = 0;
};

}  // namespace bm
