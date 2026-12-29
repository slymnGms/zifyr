// ANA KART (ZONE_M) birleştirici: bölge çekirdeği + USB köprüsü + sürüş bekçisi + şarj vetosu + kapanış zamanlayıcısı.
// Saf C++: bolge.ino yalnız bayt, pin ve I2C taşır. Masaüstünde masaustu/kopru_sim.cpp ile sınanır.
#pragma once
#include "acil.h"
#include "direksiyon.h"
#include "escac.h"
#include "isi.h"
#include "kacak.h"
#include "kopru.h"
#include "savrulma.h"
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
  EscAc esc;
  Savrulma sav;
  DirBekci dir;
  Kacak kacak;
  Acil acil;

  void begin(uint32_t now, uint8_t neden) { neden_ = neden; acilis_ = now; zone.begin(now, neden); next_durum_ = now; }
  // Beyin kartı: bağlantı USB değil UART. USB'de kart sıfırlanınca kapı kaybolur, Pi kopmayı görür; UART'ta kapı hep durur.
  // Bu yüzden açılışın ilk saniyesinde DURUM "yeni açıldım" der (11. bayt, 1. bit). USB'li kartlarda bayrak hiç çıkmaz.
  void uartHat() { uart_ = true; }
  void usbBayt(uint8_t b, uint32_t now) { if (oku_.feed(b)) paket(oku_.tip(), oku_.yuk(), oku_.boy(), now); }
  void sarjFisi(bool takili) { fis_ = takili; }
  void acilDugme(bool basili) { acil.dugme(basili); }
  // Motor ve ESC sıcaklığı (isi.h), ham. Yalnız sıradaki güç paketine girer: yeniden verilmezse eski değer yinelenmez.
  void isi(bool var, int16_t motor, int16_t esc_ham, int16_t servo = ISI_YOK) { isi_var_ = var; isi_[0] = motor; isi_[1] = esc_ham; isi_[2] = servo; }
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
    kacak.ornek(g.ina, g.sont);
    uint8_t d[19];
    d[0] = (uint8_t)((g.ina ? GB_INA : 0) | (g.ads ? GB_ADS : 0) | (fis_ ? GB_SARJ_FIS : 0) | (kes_ ? GB_SARJ_KES : 0) | (isi_var_ ? GB_ISI : 0));
    wr16(d + 1, (uint16_t)g.sont);
    wr16(d + 3, g.hat);
    for (int i = 0; i < 4; i++) wr16(d + 5 + 2 * i, (uint16_t)g.adc[i]);
    for (int i = 0; i < 3; i++) wr16(d + 13 + 2 * i, (uint16_t)isi_[i]);
    gonder(KP_GUC, d, !isi_var_ ? 13 : isi_[2] == ISI_YOK ? 17 : 19);
    isi_var_ = false;
  }
  // GÜÇ KARTI'nın TCA9534 girişleri (≈ 40 Hz): P2 6 V hazır, P3 ESC_P, P4 CHG_P, P6 ESC açık mı
  void gucGiris(bool var, uint8_t giris, uint32_t now) { esc.giris(var, giris, now); }
  void gucGiris(bool var, uint8_t giris, uint32_t now, int8_t bec) { esc.giris(var, giris, now, bec); }      // bec: isi.h
  // TCA9534 çıkış yazmacı: P0 şarjı kes, P1 ölçüm bölücülerini aç, P5 ESC düğme rölesi
  uint8_t tcaCikis() const { return (uint8_t)(0x02 | (kes_ ? 0x01 : 0) | (esc.bas() ? 0x20 : 0)); }
  // Direksiyon servosunun akımı (25 ms'de bir, ham). var false: yonga yok ya da okunamadı
  void servoAkim(bool var, int16_t ham, uint32_t now) { dir.ornek(var, ham, now); }
  void i2cHata(uint16_t n) { i2c_hata_ = n; }
  void nav(const ImuHam& i, const HallHam& h) {
    teker(h);
    uint8_t d[25];
    d[0] = (uint8_t)((i.var ? NB_IMU : 0) | NB_HALL);
    for (int k = 0; k < 6; k++) wr16(d + 1 + 2 * k, (uint16_t)i.v[k]);
    const uint32_t u[3] = {h.n, h.aralik_us, h.yas_us};
    for (int k = 0; k < 3; k++) { wr16(d + 13 + 4 * k, (uint16_t)(u[k] & 0xFFFF)); wr16(d + 15 + 4 * k, (uint16_t)(u[k] >> 16)); }
    gonder(KP_NAV, d, sizeof d);
  }
  // Jiroskop hızlı okunur (≥ 200 Hz), NAV yine 100 Hz gider: savrulma düzeltmesi Pi'yi beklemez
  void imuHizli(const ImuHam& i, const HallHam& h, uint32_t now, uint32_t us) {
    teker(h);
    sav.step(i.var, i.v, h.aralik_us, h.yas_us, surus.durum() == SD_ACIK && surus.taze(), surus.direksiyonUs(), now, us);
  }
  // Pinlere giden darbeler: bekçinin kararı + savrulma düzeltmesi. Bekçi kapalıysa (0) ikisi de 0
  uint16_t direksiyonUs() const { return surus.durum() == SD_ACIK && surus.taze() ? sav.direksiyon(surus.direksiyonUs()) : surus.direksiyonUs(); }
  // Direksiyon arızalıyken yalnız fren geçer: gaz nötrdedir. DRIVE_EN açık kalır, yoksa STOP'un freni de giderdi.
  uint16_t gazUs() const {
    if (dir.ariza() && surus.acik() && !surus.bayrak(SB_FREN)) return surus.notrUs();
    return surusGazi();
  }
  uint16_t surusGazi() const { return surus.durum() == SD_ACIK && surus.taze() ? sav.gaz(surus.gazUs(), surus.notrUs()) : surus.gazUs(); }
  void nmea(const char* s, int n) { if (n > 0 && n <= KP_MAX) gonder(KP_NMEA, (const uint8_t*)s, n); }

  void step(uint32_t now) {
    now_ = now;
    zone.step(now);
    const uint8_t gg = esc.girisler();
    acil.step(now, surus.acik(), esc.okunuyor(), gg & TG_ESC_P, gg & TG_ESC_ACIK, donuyor());
    surus.step(now, zone.live() && !acil.tutuyor(), fis_, esc.hazir());
    const bool dene = surus.bayrak(SB_ESC_DENE);
    esc.step(now, surus.bayrak(SB_ESC_AC), surus.acik(), fis_, dene && !dene_);   // "yeniden dene" kenarda işler
    dene_ = dene;
    zone.setDriveGate(surus.acik());
    dir.step(now, direksiyonUs(), suruluyor());
    kacak.step(now, surus.acik(), fis_, hall_ara_, donuyor());
    if (kapat_ && surus.acik()) { kapat_ = false; red_ = true; }     // Pi kapanmadı, sürüş yeniden açıldı: güç kesilmez
    CanFrame f;
    while (zone.popTx(f)) kopru.bolgeden(f);
    uint8_t y[KP_MAX];
    while (int n = kopru.yukariYuk(y)) gonder(KP_CAN_UP, y, n);
    if (surus.durum() != son_surus_ || esc.durum() != son_esc_ || dir.durum() != son_dir_ || kacak.kesti() != son_kacak_ || acil.bayrak() != son_acil_ || (int32_t)(now - next_durum_) >= 0) durumYolla(now);
    if (sav.ayarli() && now - sav_at_ >= 100) {
      sav_at_ = now;
      const uint8_t d[3] = {(uint8_t)sav.durum(), (uint8_t)(int8_t)(sav.ek() * 100), sav.say()};
      gonder(KP_SAV_DURUM, d, sizeof d);
    }
  }
  // En uzun ana döngü turu (ms). Dış bekçi (0,22 sn) yalnız yükselen kenarda yenilenir, kenar iki turda bir gelir: bir turun payı ≈ 0,11 sn.
  // Rapor DURUM paketinde, her gönderimde sıfırlanır.
  void tur(uint32_t ms) { if (ms > tur_en_) tur_en_ = ms > 255 ? 255 : (uint8_t)ms; }
  bool sarjKes() const { return kes_; }
  bool gucKes(uint32_t now) const { return kacak.kesti() || (kapat_ && (int32_t)(now - kapat_at_) >= 0); }   // PWR_KILL_N çekilsin mi

  // USB'ye gidecek baytlar. Pi okumuyorsa tampon dolar, yeni paket atılır.
  int usbOku(uint8_t* out, int en_cok) {
    int n = 0;
    while (n < en_cok && t_ != h_) { out[n++] = usb_[t_]; t_ = (t_ + 1) % USB_N; }
    return n;
  }

 private:
  // Teker darbesi: son 1 sn'de sayaç değiştiyse dönüyor. Sensör yoksa hiç değişmez: "dönmüyor" sayılır, kapanışı engellemez.
  void teker(const HallHam& h) {
    if (hall_var_ && h.n != hall_n_) { dondu_ = true; hall_at_ = now_; }
    hall_var_ = true; hall_n_ = h.n; hall_ara_ = h.aralik_us;
  }
  bool donuyor() { if (dondu_ && now_ - hall_at_ >= 1000) dondu_ = false; return dondu_; }
  bool suruluyor() { const int d = (int)gazUs() - (int)surus.notrUs(); return surus.acik() && (d > SURUS_NOTR_PAY_US || d < -(int)SURUS_NOTR_PAY_US || donuyor()); }
  static constexpr int USB_N = 4096;
  void paket(uint8_t tip, const uint8_t* y, int n, uint32_t now) {
    if (tip == KP_CAN) {
      CanFrame f;
      while (int k = kareOku(y, n, f)) { kopru.piden(f, now); y += k; n -= k; }
    } else if (tip == KP_SURUS && n >= 8) {
      if (!(y[1] & SB_IZIN)) acil.izinYok();
      surus.komut(y[0], y[1], rd16(y + 2), rd16(y + 4), rd16(y + 6), now);
    } else if (tip == KP_KAPAT && n >= 3 && y[0] == 0xB7 && y[1] == 0x4D) {
      now_ = now;
      if (surus.acik() || donuyor()) {                                // sürerken güç kesilmez: Pi yanılmış ya da paket yanlış yerden gelmiştir
        red_ = true;
      } else {
        kapat_ = true;
        red_ = false;
        kapat_at_ = now + 1000u * y[2];
      }
      durumYolla(now);                                                // kapanan Pi cevabı bekler (zifyr.py --guc-kes)
    } else if (tip == KP_KORUMA && n >= 15) {
      const DirAyar a = {(y[0] & 1) != 0, (int16_t)rd16(y + 1), rd16(y + 3), (int16_t)rd16(y + 5), rd16(y + 7), rd16(y + 9)};
      dir.ayar(a);
      const int d = (int)surus.gazUs() - (int)surus.notrUs();          // basılı gazla silinirse araç fırlar
      if (y[0] & 2) dir.sil(donuyor() || (surus.acik() && (d > SURUS_NOTR_PAY_US || d < -(int)SURUS_NOTR_PAY_US)));
      kacak.ayar(y[0] & 4, (int16_t)rd16(y + 11), (int16_t)rd16(y + 13));
    } else if (tip == KP_SAVRULMA && n >= SAV_PAKET) {
      sav.ayar(y, now);
    } else if (tip == KP_KIM) {
      durumYolla(now);
    }
  }
  void durumYolla(uint32_t now) {
    next_durum_ = now + 200;
    son_surus_ = surus.durum();
    son_esc_ = esc.durum();
    son_dir_ = dir.durum();
    son_kacak_ = kacak.kesti();
    son_acil_ = acil.bayrak();
    uint8_t d[18] = {KP_PROTO, FW_MAJOR, FW_MINOR, FW_PATCH, (uint8_t)surus.durum(), surus.sira(), neden_, 0, 0, 0, 0, (uint8_t)((kapat_ ? 1 : 0) | (uart_ && now - acilis_ < KP_YENI_MS ? 2 : 0) | (red_ ? 4 : 0) | (son_kacak_ ? 8 : 0) | son_acil_),
                     (uint8_t)(esc.durum() | (esc.deneme() << 4)), (uint8_t)(esc.girisler() | (esc.okunuyor() ? 0x80 : 0)), tur_en_, (uint8_t)son_dir_, 0, 0};
    tur_en_ = 0;
    wr16(d + 7, kopru.dusen());
    wr16(d + 9, oku_.bozuk());
    wr16(d + 16, i2c_hata_);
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
  bool isi_var_ = false;
  int16_t isi_[3] = {ISI_YOK, ISI_YOK, ISI_YOK};
  uint8_t usb_[USB_N];
  int h_ = 0, t_ = 0;
  uint32_t next_durum_ = 0, kapat_at_ = 0, acilis_ = 0, sav_at_ = 0;
  uint8_t neden_ = 0, tur_en_ = 0, son_acil_ = 0;
  SurusDurum son_surus_ = SD_KAPALI;
  EscDurum son_esc_ = ED_OKUNMUYOR;
  DirDurum son_dir_ = DD_KAPALI;
  uint32_t now_ = 0, hall_n_ = 0, hall_ara_ = 0, hall_at_ = 0;
  uint16_t i2c_hata_ = 0;
  bool hall_var_ = false, dondu_ = false, red_ = false, son_kacak_ = false;
  bool dene_ = false, fis_ = false, kes_ = false, kapat_ = false, uart_ = false;
};

}  // namespace bm
