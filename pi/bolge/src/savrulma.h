// Jiroskoplu savrulma düzeltmesi (yalnız ANA KART): arka kaymaya başlayınca direksiyona küçük, sınırlı ters düzeltme.
// Saf C++. Aynı hesap pi/savrulma.py → Duzeltme'dedir (benzetim); ikisi tests/test_savrulma.py ile karşılaştırılır.
//   * Pi SAVRULMA paketini 300 ms yinelemezse, sürüş ACIK değilse, araç yavaşsa ya da geri gidiyorsa düzeltme sıfırdır.
//   * Düzeltme tam direksiyonun en çok SAV_TAVAN'ıdır; paket daha büyüğünü isteyemez.
//   * Sensör şüpheliyse (donuk, sınıra dayanmış, sıfırı oturmamış, seyrek okunan) sıfırlanır; 1 sn sağlam veri gelmeden dönmez.
//   * Düzeltme sınırda 1 sn'den çok kalırsa bırakılır: ya sensör yanlıştır ya da sürücü bilerek dönüyordur.
#pragma once
#include <cmath>
#include "protokol.h"

namespace bm {

constexpr float SAV_TAVAN = 0.20f, SAV_KAZANC = 1.5f, SAV_OLU = 0.44f;        // olu: 25 °/sn (rad/sn), altı gürültü ve küçük hata
constexpr float SAV_EN_AZ_MPS = 0.8f, SAV_HIZ = 4.0f, SAV_SUZ_S = 0.015f, SAV_SERVO_S = 0.12f, SAV_UZUN_S = 1.0f;
constexpr uint32_t SAV_TAZE_MS = 300;
constexpr int SAV_PAKET = 11;
enum SavBayrak : uint8_t { SVB_ACIK = 1, SVB_ILERI = 2, SVB_GAZ_KES = 4, SVB_DIR_TERS = 8, SVB_GAZ_TERS = 16 };
enum SavDurum : uint8_t { SVD_KAPALI = 0, SVD_BEKLIYOR = 1, SVD_HAZIR = 2, SVD_DUZELTIYOR = 3, SVD_SUPHELI = 4, SVD_BIRAKTI = 5 };

inline float savKirp(float x, float s) { return x > s ? s : x < -s ? -s : x; }

// Çekirdek: her örnekte bir kez. gz rad/sn (+ sola, sıfırı çıkmış), v m/sn, delta rad (+ sağa: sürücünün istediği). Dönen: + sağa pay
class SavHesap {
 public:
  float adim(float dt, float gz, float v, float delta, float dingil, float maks, float guc) {
    d_ += (delta - d_) * kat(dt, SAV_SERVO_S);
    w_ += (gz - w_) * kat(dt, SAV_SUZ_S);
    float hedef = 0;
    if (guc > 0 && v > SAV_EN_AZ_MPS) {
      float bek = -v * std::tan(d_) / dingil / (1 + (v / 6) * (v / 6));
      bek = savKirp(bek, 1.1f * 9.81f / v);
      float x = w_ - bek;
      if (x * w_ <= 0) x = 0;                                    // önden kayma: araç istenenden az dönüyor, düzeltilmez
      x = x > SAV_OLU ? x - SAV_OLU : x < -SAV_OLU ? x + SAV_OLU : 0;
      if (x == 0) { sakin_ += dt; if (sakin_ > 0.2f) birakti_ = false; } else sakin_ = 0;
      hedef = savKirp(SAV_KAZANC * x * dingil / (v * maks), guc);
      uzun_ = std::fabs(hedef) >= 0.95f * guc ? uzun_ + dt : 0;
      if (uzun_ > SAV_UZUN_S) birakti_ = true;
      if (birakti_) hedef = 0;
    } else { uzun_ = 0; birakti_ = false; }
    ek_ += savKirp(hedef - ek_, SAV_HIZ * dt);
    return ek_;
  }
  void sifirla() { ek_ = d_ = w_ = uzun_ = sakin_ = 0; birakti_ = false; }
  float ek() const { return ek_; }
  bool birakti() const { return birakti_; }

 private:
  static float kat(float dt, float t) { return dt >= t ? 1 : dt / t; }
  float ek_ = 0, d_ = 0, w_ = 0, uzun_ = 0, sakin_ = 0;
  bool birakti_ = false;
};

class Savrulma {
 public:
  // [bayrak][güç %][u16 darbe başına yol 0,01 mm][u16 dingil mm][en büyük açı °][u16 direksiyon orta µs][u16 tam sapma µs]
  void ayar(const uint8_t* y, uint32_t now) {
    const uint16_t yol = rd16(y + 2), din = rd16(y + 4), orta = rd16(y + 7), alan = rd16(y + 9);
    if (y[1] > 100 || yol < 100 || din < 50 || y[6] < 5 || y[6] > 45 || orta < 1000 || orta > 2000 || alan < 100 || alan > 700) return;      // bozuk ayar: süre işler
    bayrak_ = y[0];
    guc_ = y[1] / 100.0f;
    if (guc_ > SAV_TAVAN) guc_ = SAV_TAVAN;
    yol_ = yol * 1e-5f;
    din_ = din * 1e-3f;
    maks_ = y[6] * 0.01745329f;
    orta_ = orta;
    alan_ = alan;
    son_ = now;
    var_ = true;
  }
  // imu: ham MPU-6050 (± 500 °/sn). surus_acik: bekçi gazı geçiriyor. dir_us: Pi'nin istediği direksiyon darbesi
  void step(bool imu_var, const int16_t v[6], uint32_t aralik_us, uint32_t yas_us, bool surus_acik, uint16_t dir_us, uint32_t now, uint32_t us) {
    const float dt = (us - us_) * 1e-6f;
    us_ = us;
    if (var_ && now - son_ > SAV_TAZE_MS) var_ = false;
    if (!imu_var || !(dt > 0 && dt < 0.03f)) { saglam_ = 0; kapat(SVD_SUPHELI); return; }
    bool ayni = true;
    for (int i = 0; i < 6; i++) { if (v[i] != onceki_[i]) ayni = false; onceki_[i] = v[i]; }
    donuk_ = ayni ? donuk_ + dt : 0;
    dolu_ = v[5] > 32000 || v[5] < -32000 ? dolu_ + dt : 0;
    const float gz = v[5] / 65.5f * 0.01745329f;
    const bool duruyor = yas_us > 1000000u;
    if (duruyor) {                                               // teker dönmüyor: jiroskobun sıfırı burada oturur
      yav_ += (gz - yav_) * (dt / 0.3f);
      if (std::fabs(gz - yav_) < 0.05f && std::fabs(yav_) < 0.14f) { duran_ += dt; sifir_ += (gz - sifir_) * (dt / 0.5f); } else duran_ = 0;
      if (duran_ > 2.0f) sifirli_ = true;
    } else duran_ = 0;
    saglam_ = donuk_ > 0.1f || dolu_ > 0.05f ? 0 : saglam_ + dt;
    if (saglam_ < 1.0f) { kapat(SVD_SUPHELI); return; }
    if (!var_ || !(bayrak_ & SVB_ACIK) || !surus_acik) { kapat(SVD_KAPALI); return; }
    if (!sifirli_) { kapat(SVD_BEKLIYOR); return; }
    const uint32_t p = aralik_us > yas_us ? aralik_us : yas_us;
    const float hiz = !aralik_us || yas_us > 400000u ? 0 : yol_ / (p * 1e-6f);
    float s = ((float)dir_us - orta_) / alan_;
    if (bayrak_ & SVB_DIR_TERS) s = -s;
    const float ek = h_.adim(dt, gz - sifir_, (bayrak_ & SVB_ILERI) ? hiz : 0, savKirp(s, 1) * maks_, din_, maks_, guc_);
    const SavDurum yeni = h_.birakti() ? SVD_BIRAKTI : std::fabs(ek) > 0.01f ? SVD_DUZELTIYOR : SVD_HAZIR;
    if (yeni == SVD_DUZELTIYOR && durum_ != SVD_DUZELTIYOR) say_++;
    durum_ = yeni;
  }
  // Bekçinin verdiği darbeye eklenir; 0 (darbe yok) 0 kalır, sonuç direksiyonun kendi aralığından çıkmaz
  uint16_t direksiyon(uint16_t us) const {
    const float e = h_.ek();
    if (!us || !var_ || e == 0) return us;
    const float x = us + ((bayrak_ & SVB_DIR_TERS) ? -e : e) * alan_;
    const float a = us < orta_ - alan_ ? us : orta_ - alan_, b = us > orta_ + alan_ ? us : orta_ + alan_;      // Pi'nin istediği aralığın dışındaysa onu daraltma
    return (uint16_t)(x < a ? a : x > b ? b : x);
  }
  // İstenirse düzeltme sürerken ileri gaz %40 kısılır; nötr, fren ve geri aynen geçer
  uint16_t gaz(uint16_t us, uint16_t notr) const {
    if (!us || !var_ || !(bayrak_ & SVB_GAZ_KES) || std::fabs(h_.ek()) < 0.5f * guc_ || guc_ <= 0) return us;
    const bool ileri = (bayrak_ & SVB_GAZ_TERS) ? us < notr : us > notr;
    return ileri ? (uint16_t)(notr + ((int)us - (int)notr) * 6 / 10) : us;
  }
  float ek() const { return h_.ek(); }
  SavDurum durum() const { return durum_; }
  uint8_t say() const { return say_; }
  bool ayarli() const { return var_; }

 private:
  void kapat(SavDurum d) { h_.sifirla(); durum_ = d; }
  SavHesap h_;
  SavDurum durum_ = SVD_KAPALI;
  bool var_ = false, sifirli_ = false;
  uint8_t bayrak_ = 0, say_ = 0;
  float guc_ = 0, yol_ = 0.0475f, din_ = 0.329f, maks_ = 0.42f, orta_ = 1500, alan_ = 400;
  uint32_t son_ = 0, us_ = 0;
  int16_t onceki_[6] = {};
  float donuk_ = 0, dolu_ = 0, saglam_ = 0, duran_ = 0, yav_ = 0, sifir_ = 0;
};

}  // namespace bm
