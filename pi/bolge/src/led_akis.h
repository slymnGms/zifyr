// LED karesi aktarımı: Pi kareyi bölge başına "koşu" listesi olarak yollar (BEGIN + DATA…), bütün bölgeler
// SYNC ile aynı anda gösterir. Koşu: [başlangıç, başlık, veri]; başlık bit 7 = dolgu (tek renk), bit 0–6 = adet − 1.
// Anahtar kare siyahtan, fark karesi gösterilen kareden başlar. Bozuk ya da tabanı tutmayan aktarım atılır ve
// kalp atışında "anahtar kare gerek" bayrağı kalkar.
#pragma once
#include "harita.h"

namespace bm {

constexpr uint8_t LEDF_KEY = 1;
constexpr int LED_MAX_PAYLOAD = 2 * MAX_ZONE_PX + 3 * MAX_ZONE_PX;  // en kötü: her piksel ayrı koşu

// Koşuları px üzerine uygular. Sınır dışı ya da yarım koşu varsa false (px bozulmuş olabilir: çağıran kopyada çalışır).
inline bool applyRuns(uint8_t* px, int n_px, const uint8_t* p, int len) {
  int i = 0;
  while (i < len) {
    if (i + 2 > len) return false;
    int start = p[i], count = (p[i + 1] & 0x7F) + 1;
    bool fill = p[i + 1] & 0x80;
    i += 2;
    if (start + count > n_px) return false;
    if (fill) {
      if (i + 3 > len) return false;
      for (int k = 0; k < count; k++) memcpy(px + 3 * (start + k), p + i, 3);
      i += 3;
    } else {
      if (i + 3 * count > len) return false;
      memcpy(px + 3 * start, p + i, 3 * count);
      i += 3 * count;
    }
  }
  return true;
}

class LedStream {
 public:
  explicit LedStream(int n_px) : n_px_(n_px) { reset(); }
  void reset() {
    memset(shown_, 0, sizeof shown_);
    rx_active_ = staged_ok_ = false;
    shown_no_ = 0;
    need_key_ = true;
    ok_ = bad_ = 0;
    ever_ = false;
  }
  void onBegin(const uint8_t* d, uint8_t len) {
    rx_active_ = false;
    if (len < 7) return fail();
    rx_no_ = d[0];
    rx_key_ = d[1] & LEDF_KEY;
    rx_len_ = rd16(d + 3);
    rx_crc_ = rd16(d + 5);
    if (rx_len_ > LED_MAX_PAYLOAD) return fail();
    if (!rx_key_ && (d[2] != shown_no_ || need_key_)) return fail();   // taban tutmuyor: fark uygulanamaz
    rx_pos_ = 0;
    rx_seq_ = 0;
    rx_active_ = true;
    if (rx_len_ == 0) finish();
  }
  void onData(const uint8_t* d, uint8_t len) {
    if (!rx_active_) return;
    if (len < 2 || d[0] != rx_seq_) { rx_active_ = false; return fail(); }
    int n = len - 1;
    if (rx_pos_ + n > rx_len_) n = rx_len_ - rx_pos_;                  // son parçanın dolgusu yok sayılır
    memcpy(buf_ + rx_pos_, d + 1, n);
    rx_pos_ += n;
    rx_seq_++;
    if (rx_pos_ == rx_len_) finish();
  }
  // true: yeni kare gösterildi
  bool onSync(uint8_t no) {
    if (!staged_ok_) return false;
    staged_ok_ = false;
    if (staged_no_ != no) { fail(); return false; }
    memcpy(shown_, staged_, 3 * n_px_);
    shown_no_ = no;
    if (staged_key_) need_key_ = false;
    ok_++;
    ever_ = true;
    return true;
  }
  void requestKey() { need_key_ = true; staged_ok_ = rx_active_ = false; }
  const uint8_t* shown() const { return shown_; }
  uint8_t shownNo() const { return shown_no_; }
  bool needKey() const { return need_key_; }
  bool everShown() const { return ever_; }
  uint16_t okCount() const { return ok_; }
  uint16_t badCount() const { return bad_; }
  int pixels() const { return n_px_; }

 private:
  void fail() { bad_++; need_key_ = true; }
  void finish() {
    rx_active_ = false;
    if (crc16(buf_, rx_len_) != rx_crc_) return fail();
    if (rx_key_) memset(staged_, 0, 3 * n_px_);
    else memcpy(staged_, shown_, 3 * n_px_);
    if (!applyRuns(staged_, n_px_, buf_, rx_len_)) return fail();
    staged_ok_ = true;
    staged_no_ = rx_no_;
    staged_key_ = rx_key_;
  }
  int n_px_;
  uint8_t shown_[3 * MAX_ZONE_PX], staged_[3 * MAX_ZONE_PX], buf_[LED_MAX_PAYLOAD];
  bool rx_active_, rx_key_, staged_ok_, staged_key_, need_key_, ever_;
  uint8_t rx_no_, rx_seq_, staged_no_, shown_no_;
  uint16_t rx_len_, rx_crc_, rx_pos_, ok_, bad_;
};

}  // namespace bm
