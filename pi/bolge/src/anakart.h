// ANA KART (ZONE_M) birleştirici: bölge çekirdeği + USB köprüsü + sürüş bekçisi + şarj vetosu + kapanış zamanlayıcısı.
// Saf C++: bolge.ino yalnız bayt, pin ve I2C taşır. Masaüstünde masaustu/kopru_sim.cpp ile sınanır.
#pragma once
#include "kopru.h"
#include "surus.h"

namespace bm {

struct ImuHam { bool var; int16_t v[6]; };                         // ax ay az gx gy gz (MPU-6050 ham)
struct HallHam { uint32_t n, aralik_us, yas_us; };
struct GucHam { bool ina, ads; int16_t sont; uint16_t hat; int16_t adc[4]; };

class AnaKart {
 public:
  AnaKart() : zone(N_M), kopru(zone) {}
  Zone zone;
  Kopru kopru;
  Surus surus;

  void begin(uint32_t now, uint8_t neden) { neden_ = neden; zone.begin(now, neden); next_durum_ = now; }
  void usbBayt(uint8_t b, uint32_t now) { if (oku_.feed(b)) paket(oku_.tip(), oku_.yuk(), oku_.boy(), now); }
  void sarjFisi(bool takili) { fis_ = takili; }
  // Güç ölçümü (≈ 10 Hz): şarj vetosu burada güncellenir. ADS1115: B1 ÷2, B2 ÷4, B+ ÷5, pil NTC'si (kartlar.md)
  void guc(const GucHam& g) {
    uint16_t mv[3] = {0, 0, 0};
    int16_t ntc = TEMP_NONE;
    if (g.ads) {
      const int32_t k[3] = {2, 4, 5};
      int32_t alt = 0;
      for (int i = 0; i < 3; i++) {
        int32_t t = (int32_t)g.adc[i] * k[i] / 8;                  // ± 4,096 V aralık: 0,125 mV adım
        mv[i] = (uint16_t)(t > alt ? t - alt : 0);
        alt = t;
      }
      int32_t a = (int32_t)g.adc[3] * 4095 / 26400;                // 3,3 V = 26400 adım
      ntc = ntcDeciC((uint16_t)(a < 0 ? 0 : a > 4095 ? 4095 : a));
    }
    kes_ = veto_.update(fis_, ntc, mv);
    uint8_t d[13];
    d[0] = (uint8_t)((g.ina ? GB_INA : 0) | (g.ads ? GB_ADS : 0) | (fis_ ? GB_SARJ_FIS : 0) | (kes_ ? GB_SARJ_KES : 0));
    wr16(d + 1, (uint16_t)g.sont);
    wr16(d + 3, g.hat);
    for (int i = 0; i < 4; i++) wr16(d + 5 + 2 * i, (uint16_t)g.adc[i]);
    gonder(KP_GUC, d, sizeof d);
  }
  void nav(const ImuHam& i, const HallHam& h) {
    uint8_t d[25];
    d[0] = (uint8_t)((i.var ? NB_IMU : 0) | NB_HALL);
    for (int k = 0; k < 6; k++) wr16(d + 1 + 2 * k, (uint16_t)i.v[k]);
    const uint32_t u[3] = {h.n, h.aralik_us, h.yas_us};
    for (int k = 0; k < 3; k++) { wr16(d + 13 + 4 * k, (uint16_t)(u[k] & 0xFFFF)); wr16(d + 15 + 4 * k, (uint16_t)(u[k] >> 16)); }
    gonder(KP_NAV, d, sizeof d);
  }
  void nmea(const char* s, int n) { if (n > 0 && n <= KP_MAX) gonder(KP_NMEA, (const uint8_t*)s, n); }

  void step(uint32_t now) {
    zone.step(now);
    surus.step(now, zone.live(), fis_);
    zone.setDriveGate(surus.acik());
    CanFrame f;
    while (zone.popTx(f)) kopru.bolgeden(f);
    uint8_t y[KP_MAX];
    while (int n = kopru.yukariYuk(y)) gonder(KP_CAN_UP, y, n);
    if (surus.durum() != son_surus_ || (int32_t)(now - next_durum_) >= 0) durumYolla(now);
  }
  bool sarjKes() const { return kes_; }
  bool gucKes(uint32_t now) const { return kapat_ && (int32_t)(now - kapat_at_) >= 0; }   // PWR_KILL_N çekilsin mi

  // USB'ye gidecek baytlar. Pi okumuyorsa tampon dolar, yeni paket atılır.
  int usbOku(uint8_t* out, int en_cok) {
    int n = 0;
    while (n < en_cok && t_ != h_) { out[n++] = usb_[t_]; t_ = (t_ + 1) % USB_N; }
    return n;
  }

 private:
  static constexpr int USB_N = 4096;
  void paket(uint8_t tip, const uint8_t* y, int n, uint32_t now) {
    if (tip == KP_CAN) {
      CanFrame f;
      while (int k = kareOku(y, n, f)) { kopru.piden(f, now); y += k; n -= k; }
    } else if (tip == KP_SURUS && n >= 8) {
      surus.komut(y[0], y[1], rd16(y + 2), rd16(y + 4), rd16(y + 6), now);
    } else if (tip == KP_KAPAT && n >= 3 && y[0] == 0xB7 && y[1] == 0x4D) {
      kapat_ = true;
      kapat_at_ = now + 1000u * y[2];
    } else if (tip == KP_KIM) {
      durumYolla(now);
    }
  }
  void durumYolla(uint32_t now) {
    next_durum_ = now + 200;
    son_surus_ = surus.durum();
    uint8_t d[12] = {KP_PROTO, FW_MAJOR, FW_MINOR, FW_PATCH, (uint8_t)surus.durum(), surus.sira(), neden_, 0, 0, 0, 0, (uint8_t)(kapat_ ? 1 : 0)};
    wr16(d + 7, kopru.dusen());
    wr16(d + 9, oku_.bozuk());
    gonder(KP_DURUM, d, sizeof d);
  }
  void gonder(uint8_t tip, const uint8_t* y, int n) {
    uint8_t p[KP_KABLO];
    int k = paketYaz(tip, y, n, p);
    if ((h_ - t_ + USB_N) % USB_N + k >= USB_N) return;
    for (int i = 0; i < k; i++) { usb_[h_] = p[i]; h_ = (h_ + 1) % USB_N; }
  }
  PaketOku oku_;
  SarjVeto veto_;
  uint8_t usb_[USB_N];
  int h_ = 0, t_ = 0;
  uint32_t next_durum_ = 0, kapat_at_ = 0;
  uint8_t neden_ = 0;
  SurusDurum son_surus_ = SD_KAPALI;
  bool fis_ = false, kes_ = false, kapat_ = false;
};

}  // namespace bm
