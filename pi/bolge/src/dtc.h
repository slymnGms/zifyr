// Arıza kodu belleği: etkin / kayıtlı, sayaç, oluştuğu andaki değer (dondurulmuş kare) ve zaman.
#pragma once
#include "protokol.h"

namespace bm {

struct DtcEntry {
  uint16_t code = 0;
  uint8_t status = 0;     // bit0 etkin, bit1 kayıtlı, bit2–3 önem
  uint8_t count = 0;
  int16_t value = 0;
  uint16_t t_s = 0;
};

class DtcStore {
 public:
  static constexpr int N = 16;
  // true: durum değişti (olay gönderilmeli)
  bool set(uint16_t code, Severity sev, int16_t value, uint32_t now_ms) {
    DtcEntry* e = find(code);
    if (e && (e->status & DTC_ACTIVE)) return false;
    if (!e) e = alloc();
    if (!e) return false;
    e->code = code;
    e->status = (uint8_t)(DTC_ACTIVE | DTC_STORED | (sev << 2));
    if (e->count < 255) e->count++;
    e->value = value;
    e->t_s = (uint16_t)(now_ms / 1000);
    return true;
  }
  bool clear(uint16_t code) {
    DtcEntry* e = find(code);
    if (!e || !(e->status & DTC_ACTIVE)) return false;
    e->status &= (uint8_t)~DTC_ACTIVE;
    return true;
  }
  void update(bool cond, uint16_t code, Severity sev, int16_t value, uint32_t now_ms) {
    if (cond ? set(code, sev, value, now_ms) : clear(code)) markPending(code);
  }
  // Kayıtlı ama etkin olmayanları siler (etkin kod silinmez: neden sürüyor)
  void eraseStored(uint16_t code = 0) {
    for (DtcEntry& e : e_)
      if (e.code && !(e.status & DTC_ACTIVE) && (!code || e.code == code)) e = DtcEntry();
  }
  const DtcEntry& at(int i) const { return e_[i]; }
  bool anyActive() const {
    for (const DtcEntry& e : e_) if (e.code && (e.status & DTC_ACTIVE)) return true;
    return false;
  }
  // En önemli etkin kod (ekran için); yoksa nullptr
  const DtcEntry* top() const {
    const DtcEntry* best = nullptr;
    for (const DtcEntry& e : e_)
      if (e.code && (e.status & DTC_ACTIVE) && (!best || (e.status >> 2) > (best->status >> 2))) best = &e;
    return best;
  }
  // Gönderilecek olay var mı: önce değişenler, sonra (report_all ise) hepsi sırayla
  bool popPending(DtcEntry& out) {
    for (int i = 0; i < N; i++)
      if (pending_ & (1u << i)) { pending_ &= ~(1u << i); if (e_[i].code) { out = e_[i]; return true; } }
    return false;
  }
  void reportAll() {
    for (int i = 0; i < N; i++) if (e_[i].code) pending_ |= 1u << i;
  }
  // Etkin kodları sırayla yeniden bildirir (Pi yeniden başladıysa liste kendiliğinden dolar)
  bool nextActive(DtcEntry& out) {
    for (int k = 0; k < N; k++) {
      rr_ = (rr_ + 1) % N;
      if (e_[rr_].code && (e_[rr_].status & DTC_ACTIVE)) { out = e_[rr_]; return true; }
    }
    return false;
  }
  const DtcEntry* entries() const { return e_; }

 private:
  DtcEntry* find(uint16_t code) {
    for (DtcEntry& e : e_) if (e.code == code) return &e;
    return nullptr;
  }
  DtcEntry* alloc() {
    for (DtcEntry& e : e_) if (!e.code) return &e;
    for (DtcEntry& e : e_) if (!(e.status & DTC_ACTIVE)) return &e;   // bellek dolu: eski kayıt gider
    return nullptr;
  }
  void markPending(uint16_t code) {
    for (int i = 0; i < N; i++) if (e_[i].code == code) pending_ |= 1u << i;
  }
  DtcEntry e_[N];
  uint16_t pending_ = 0;
  int rr_ = 0;
};

inline void dtcFrame(const DtcEntry& e, uint8_t zone, CanFrame& f) {
  f.id = ID_DTC_EVT + zone;
  f.len = 8;
  wr16(f.d, e.code);
  f.d[2] = e.status;
  f.d[3] = e.count;
  wr16(f.d + 4, (uint16_t)e.value);
  wr16(f.d + 6, e.t_s);
}

}  // namespace bm
