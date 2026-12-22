// Servo kanalı: hedefe hız sınırıyla gider; güvenli duruma geçince güvenli konuma döner ve (isteğe bağlı) sinyali keser.
#pragma once
#include "harita.h"

namespace bm {

constexpr uint8_t SVF_MOVING = 1, SVF_SAFE = 2, SVF_RELAXED = 4;
constexpr uint8_t SCF_RELAX = 1, SCF_INVERT = 2, SCF_HOLD = 4;
constexpr float SAFE_SPEED = 1500.0f;      // güvenli konuma dönüş hızı (‰/sn): ani hareket yok
constexpr uint32_t RELAX_AFTER_MS = 800;

class ServoCh {
 public:
  void init(const ServoDef& d) {
    min_us_ = d.min_us; max_us_ = d.max_us; safe_ = d.safe_pm; max_speed_ = d.max_speed;
    flags_ = (uint8_t)((d.relax ? SCF_RELAX : 0) | (d.hold ? SCF_HOLD : 0));
    pos_ = target_ = (float)safe_;
    speed_ = (float)max_speed_;
    safe_mode_ = true;
    arrived_ms_ = 0;
    relaxed_ = false;
  }
  void configure(uint16_t min_us, uint16_t max_us, uint16_t safe_pm, uint8_t flags) {
    if (min_us >= 500 && max_us <= 2500 && min_us < max_us) { min_us_ = min_us; max_us_ = max_us; }
    safe_ = safe_pm > 1000 ? 1000 : safe_pm;
    flags_ = flags;
  }
  // speed: 0 = kanalın en yüksek hızı, yoksa × 10 ‰/sn
  void command(uint16_t pos_pm, uint8_t speed) {
    target_ = pos_pm > 1000 ? 1000.0f : (float)pos_pm;
    float s = speed ? speed * 10.0f : (float)max_speed_;
    speed_ = s > max_speed_ ? (float)max_speed_ : s;
    relaxed_ = false;
  }
  void setSafe(bool safe) {
    if (safe && !safe_mode_) {
      if (flags_ & SCF_HOLD) target_ = pos_;       // olduğu yerde kalır
      else { target_ = (float)safe_; speed_ = SAFE_SPEED < max_speed_ ? SAFE_SPEED : (float)max_speed_; }
      relaxed_ = false;
    }
    safe_mode_ = safe;
  }
  void step(uint32_t dt_ms, uint32_t now) {
    float d = target_ - pos_, lim = speed_ * dt_ms / 1000.0f;
    if (d > lim) { pos_ += lim; arrived_ms_ = 0; }
    else if (d < -lim) { pos_ -= lim; arrived_ms_ = 0; }
    else {
      pos_ = target_;
      if (!arrived_ms_) arrived_ms_ = now ? now : 1;
    }
    relaxed_ = safe_mode_ && (flags_ & SCF_RELAX) && arrived_ms_ && now - arrived_ms_ >= RELAX_AFTER_MS;
  }
  // 0 = sinyal yok (servo serbest)
  uint16_t pulseUs() const {
    if (relaxed_) return 0;
    float k = pos_ / 1000.0f;
    if (flags_ & SCF_INVERT) k = 1.0f - k;
    return (uint16_t)(min_us_ + (max_us_ - min_us_) * k + 0.5f);
  }
  uint16_t pos() const { return (uint16_t)(pos_ + 0.5f); }
  uint16_t target() const { return (uint16_t)(target_ + 0.5f); }
  uint8_t state() const { return (pos_ != target_ ? SVF_MOVING : 0) | (safe_mode_ ? SVF_SAFE : 0) | (relaxed_ ? SVF_RELAXED : 0); }

 private:
  uint16_t min_us_ = 1000, max_us_ = 2000, safe_ = 0, max_speed_ = 2000;
  uint8_t flags_ = 0;
  float pos_ = 0, target_ = 0, speed_ = 2000;
  bool safe_mode_ = true, relaxed_ = false;
  uint32_t arrived_ms_ = 0;
};

}  // namespace bm
