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
constexpr int PARK_SLOTS = 6;              // PARK_DIST'in taşıdığı kanal (4–5 hep "ölçülmedi")
constexpr uint8_t PARK_SLICES = 3;
constexpr uint16_t PARK_SLICE_DEFAULT = 125;   // 0,1 ms
constexpr uint16_t PARK_RANGE_DEFAULT = 150;   // cm
constexpr uint16_t PARK_NEAR_RANGE = 50;       // cm: "yalnız yakın" kipinde (kısa darbe)

// PARK_DIST özel değerleri (10 bit; 0…1000 = 2 mm adımla 0…200 cm)
constexpr uint16_t PD_MAX = 1000, PD_ABSENT = 1019, PD_SKIP = 1020, PD_NEAR = 1021, PD_NONE = 1022, PD_FAULT = 1023;
enum ParkMode : uint8_t { PM_OFF = 0, PM_ON = 1, PM_NEAR = 2 };
constexpr uint8_t PKF_ALTERNATE = 1, PKF_JITTER = 2;      // PARK_CMD bayrağı: uzun / kısa darbe dönüşümlü, dilim kaydırma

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

// Son üç ham ölçümden çıkış: en az ikisi ± 3 cm içinde aynı mesafeyi gösteriyorsa onların ortancası
// (tek seferlik sahte yankı ve karışma elenir); en az ikisi "çok yakın" ise çok yakın; yoksa yankı yok.
inline uint16_t parkFilter(const uint16_t h[3]) {
  const int TOL = 15;                                              // 3 cm = 15 adım
  uint16_t v[3];
  int n = 0, near = 0;
  for (int i = 0; i < 3; i++) {
    if (h[i] <= PD_MAX) v[n++] = h[i];
    else if (h[i] == PD_NEAR) near++;
  }
  if (near >= 2) return PD_NEAR;
  for (int i = 0; i < n; i++)
    for (int j = i + 1; j < n; j++) if (v[j] < v[i]) { uint16_t t = v[i]; v[i] = v[j]; v[j] = t; }
  if (n == 3) {
    if (v[1] - v[0] <= TOL && v[2] - v[1] <= TOL) return v[1];      // üçü de tutarlı: ortanca
    if (v[1] - v[0] <= TOL) return (uint16_t)((v[0] + v[1]) / 2);
    if (v[2] - v[1] <= TOL) return (uint16_t)((v[1] + v[2]) / 2);
    return PD_NONE;
  }
  if (n == 2 && v[1] - v[0] <= TOL) return (uint16_t)((v[0] + v[1]) / 2);
  if (n >= 1 && near >= 1) return PD_NEAR;                         // yaklaşırken: bir ölçüm yakın mesafe, biri çınlama
  return PD_NONE;
}

class ParkDriver {
 public:
  static constexpr uint8_t FAULT_AFTER = 8;          // art arda yanıtsız çevrim (≈ 300 ms) → arıza
  static constexpr uint16_t DIRTY_AFTER = 133;       // art arda uzun çınlamalı çevrim (≈ 5 sn) → kirli / ıslak

  void begin(uint8_t zone) {
    zone_ = zone;
    for (uint8_t s = 0; s < PARK_SLICES; s++) slice_mask_[s] = parkSliceMask(zone, s);
    for (int c = 0; c < PARK_CH; c++) { hist_[c][0] = hist_[c][1] = hist_[c][2] = PD_SKIP; out_[c] = PD_SKIP; }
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
  // Kısa darbe mi (yakın bölge: kör mesafe ≈ 6–8 cm, menzil ≈ 50 cm)
  bool shortPulse() const { return mode_ == PM_NEAR || ((flags_ & PKF_ALTERNATE) && ((slice_no_ / PARK_SLICES) & 1u)); }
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
    put(ch, raw);
  }

  // Çevrim bitti mi: PARK_DIST yükü hazırsa doldurur
  bool popDist(uint8_t out[8]) {
    if (!ready_) return false;
    ready_ = false;
    uint16_t d[PARK_SLOTS];
    for (int c = 0; c < PARK_SLOTS; c++) d[c] = c < PARK_CH ? out_[c] : PD_SKIP;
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
  void put(uint8_t ch, uint16_t raw) { hist_[ch][2] = hist_[ch][1]; hist_[ch][1] = hist_[ch][0]; hist_[ch][0] = raw; fresh_ |= (uint8_t)(1u << ch); }
  void miss(uint8_t ch) { if (miss_[ch] < 255) miss_[ch]++; long_[ch] = 0; put(ch, PD_NONE); }
  void closeSlice() {
    for (uint8_t c = 0; c < PARK_CH; c++)
      if ((fired_ & (1u << c)) && !(got_ & (1u << c))) miss(c);    // donanım sonuç vermedi: yanıt yok say
    fired_ = 0;
  }
  void closeCycle() {
    cycles_++;
    for (uint8_t c = 0; c < PARK_CH; c++) {
      const uint8_t bit = (uint8_t)(1u << c);
      if (!(present_ & bit)) { out_[c] = PD_ABSENT; miss_[c] = 0; long_[c] = 0; continue; }
      if (!(mask_ & bit) || (skip_ & bit)) { out_[c] = PD_SKIP; continue; }
      if (miss_[c] >= FAULT_AFTER) { out_[c] = PD_FAULT; continue; }
      if (!(fresh_ & bit)) continue;                               // bu çevrimde ölçülmedi: eski değer kalır
      uint16_t f = parkFilter(hist_[c]);
      if (f == PD_NONE && hist_[c][0] <= PD_MAX) { rejected_++; noise_++; }   // tek başına kalan yankı: gürültü sayılır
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
  bool started_ = false, ready_ = false;
  uint8_t fired_ = 0, got_ = 0, fresh_ = 0, seq_ = 0;
  uint16_t hist_[PARK_CH][3], out_[PARK_CH];
  uint8_t miss_[PARK_CH] = {};
  uint16_t long_[PARK_CH] = {};
  uint16_t noise_ = 0, rejected_ = 0;
};

}  // namespace bm
