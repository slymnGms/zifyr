// ANA KART birleştiricisini masaüstünde çalıştırır: tests/test_kopru.py Pi tarafının ürettiği baytları buraya verir.
// Komutlar (cevap "." ile biter):  B <hex> USB baytları · T <ms> saati ilerlet (5 ms) · C <id> <hex> CAN'dan gelen kare
//   F <0|1> şarj fişi · G <ina> <ads> <şönt> <hat> <a0> <a1> <a2> <a3> · N <imu> <6 ham> <n> <aralık> <yaş> · M <satır> NMEA
//   J <imu> <6 ham> <aralık> <yaş> hızlı IMU örneği (savrulma.h), saat T ile ilerler
//   E <okunuyor> <girişler hex> GÜÇ KARTI'nın TCA9534 girişleri; röle basılıysa benzetilen düğme değil, test karar verir
//   I <var> <motor ham> <esc ham> [donuk] : ikinci ADS1115 (isi.h). İlk I'dan sonra güç paketi bolge.ino gibi 0,1 sn'de bir kendiliğinden gider;
//     var 0: yonga susar · donuk 1: yonga cevap verir ama çevrim yapmaz
//   D <var> <akım mA> direksiyon servosu akımı (25 ms'de bir örnek); verilmedikçe kart akımı ölçmez
//   H <0|1> acil durdurma düğmesi (1 basılı)
//   L <0|1> sade ışık çıkışı (zone_m_tek) aç / oku: L <pin> <görev> × 5
//   A : beyin kartı gibi UART bağlantısı · Y : Pi şeridi gibi UART (üç kart, sade ışık yok) · R : kart sıfırlandı (saat sürer)
//   (ANA KART'ın kendi NTC'leri: açılışta 30 °C)
// Çıktı: U <hex> Pi'ye baytlar · W <id> <hex> CAN'a çıkan kare · S <durum> <DRIVE_EN> <dir µs> <gaz µs> <şarj kes> <güç kes> <ESC durumu> <TCA9534 çıkışı>
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <sstream>
#include <string>
#include "../src/anakart.h"

using namespace bm;
static AnaKart* kart = new AnaKart;
#define k (*kart)
static uint32_t now_ms = 0;
static bool uart = false, serit = false;
static int tca_var = 0, tca_g = 0;

static GucHam son_guc = {};
static bool servo_var = false;
static int servo_ma = 0;
static IsiOlcer isi;
static bool isi_acik = false;
struct SahteAds {                                         // ikinci ADS1115: yazılan ayarın kanalını çevirir
  bool var = false, donuk = false;
  int16_t ham[3] = {0, 0, 25398};                          // A2: BEC 7,4 V
  uint16_t ayar = 0x8583, sonuc = 0;                      // açılış değerleri (veri sayfası)
  bool yaz16(uint8_t adr, uint8_t reg, uint16_t v) {
    if (!var || adr != ISI_ADRES || reg != 1) return false;
    ayar = donuk ? (uint16_t)(v & 0x7FFF) : v;
    if (!donuk) sonuc = (uint16_t)ham[(v >> 12) & 3];
    return true;
  }
  bool oku16(uint8_t adr, uint8_t reg, uint16_t& v) {
    if (!var || adr != ISI_ADRES) return false;
    v = reg == 1 ? ayar : sonuc;
    return true;
  }
} ads2;
static void isiAdim() {                                   // bolge.ino gucYolla ile aynı sıra
  static uint32_t son = 0;
  isi.tik(now_ms, ads2);
  if (!isi_acik || now_ms - son < 100) return;
  son = now_ms;
  k.isi(isi.var(now_ms), isi.ham(0, now_ms), isi.ham(1, now_ms), ads2.var ? 1600 : ISI_YOK);      // servo akımı: araçta ölçen parça yok, paketin yeri sınanır
  k.guc(son_guc);
}

static void hex(const uint8_t* p, int n) { for (int i = 0; i < n; i++) printf("%02x", p[i]); }
static uint8_t bayt(const std::string& h, size_t i) { return (uint8_t)strtoul(h.substr(2 * i, 2).c_str(), nullptr, 16); }
static void bosalt() {
  int hak = 19;                                           // 5 ms'de 500 kbit/s'nin taşıyabildiği ≈ 19 kare
  while (const CanFrame* f = k.kopru.canBas()) {
    if (!hak--) break;
    printf("W %03x ", f->id); hex(f->d, f->len); printf("\n");
    k.kopru.canGitti(now_ms);
  }
  uint8_t b[512];
  while (int n = k.usbOku(b, sizeof b)) { printf("U "); hex(b, n); printf("\n"); }
}

int main() {
  k.begin(0, 1);
  k.zone.setTemp(0, 300);
  k.zone.setFanRpm(0, 2400);
  std::string line;
  while (std::getline(std::cin, line)) {
    std::istringstream in(line);
    std::string c, h;
    in >> c;
    if (c == "B") {
      in >> h;
      for (size_t i = 0; i < h.size() / 2; i++) k.usbBayt(bayt(h, i), now_ms);
    } else if (c == "T") {
      uint32_t son = 0;
      in >> son;
      while (now_ms < son) { now_ms += son - now_ms < 5 ? son - now_ms : 5; k.gucGiris(tca_var != 0, (uint8_t)tca_g, now_ms); if (now_ms % 25 == 0) k.servoAkim(servo_var, (int16_t)(servo_ma * 4), now_ms); if (isi_acik) isiAdim(); k.step(now_ms); bosalt(); }
    } else if (c == "C") {
      std::string id;
      in >> id >> h;
      CanFrame f;
      f.id = (uint16_t)strtoul(id.c_str(), nullptr, 16);
      f.len = (uint8_t)(h.size() / 2 > 8 ? 8 : h.size() / 2);
      memset(f.d, 0, 8);
      for (size_t i = 0; i < f.len; i++) f.d[i] = bayt(h, i);
      k.kopru.candan(f, now_ms);
    } else if (c == "F") {
      int v = 0;
      in >> v;
      k.sarjFisi(v != 0);
    } else if (c == "H") {
      int v = 0;
      in >> v;
      k.acilDugme(v != 0);
    } else if (c == "G") {
      int i = 0, a = 0, s = 0, v = 0, d[4] = {};
      in >> i >> a >> s >> v >> d[0] >> d[1] >> d[2] >> d[3];
      GucHam g = {i != 0, a != 0, (int16_t)s, (uint16_t)v, {(int16_t)d[0], (int16_t)d[1], (int16_t)d[2], (int16_t)d[3]}};
      son_guc = g;
      k.guc(g);
    } else if (c == "I") {
      int var = 0, m = 0, e = 0, donuk = 0;
      in >> var >> m >> e >> donuk;
      ads2.var = var != 0;
      ads2.donuk = donuk != 0;
      ads2.ham[0] = (int16_t)m;
      ads2.ham[1] = (int16_t)e;
      isi_acik = true;
    } else if (c == "N") {
      int var = 0, v[6] = {};
      HallHam hh = {0, 0, 0};
      in >> var;
      for (int& x : v) in >> x;
      in >> hh.n >> hh.aralik_us >> hh.yas_us;
      ImuHam m = {var != 0, {(int16_t)v[0], (int16_t)v[1], (int16_t)v[2], (int16_t)v[3], (int16_t)v[4], (int16_t)v[5]}};
      k.nav(m, hh);
    } else if (c == "J") {
      int var = 0, v[6] = {};
      HallHam hh = {1, 0, 0};
      in >> var;
      for (int& x : v) in >> x;
      in >> hh.aralik_us >> hh.yas_us;
      ImuHam m = {var != 0, {(int16_t)v[0], (int16_t)v[1], (int16_t)v[2], (int16_t)v[3], (int16_t)v[4], (int16_t)v[5]}};
      k.imuHizli(m, hh, now_ms, now_ms * 1000u);
    } else if (c == "E") {
      in >> tca_var >> std::hex >> tca_g >> std::dec;
    } else if (c == "D") {
      int v = 0;
      in >> v >> servo_ma;
      servo_var = v != 0;
    } else if (c == "L") {                                 // sade ışık çıkışı: "L 1" kartı zone_m_tek gibi açar; cevap beş kez pin görev
      int ac = 0;
      in >> ac;
      if (ac) k.zone.enableSade();
      printf("L");
      for (uint8_t i = 0; i < SK_N; i++) printf(" %d %d", k.zone.sade().pin(i), k.zone.sade().gorev(i));
      printf("\n");
    } else if (c == "Y") {
      uart = serit = true;
      k.uartHat();
    } else if (c == "A") {
      uart = true;
      k.uartHat();
      k.zone.enableSade();
    } else if (c == "R") {
      delete kart;
      kart = new AnaKart;
      if (uart) { k.uartHat(); if (!serit) k.zone.enableSade(); }
      k.begin(now_ms, 1);
      k.zone.setTemp(0, 300);
    } else if (c == "M") {
      in >> h;
      k.nmea(h.c_str(), (int)h.size());
    }
    printf("S %d %d %d %d %d %d %d %d\n.\n", k.surus.durum(), k.surus.acik(), k.direksiyonUs(), k.gazUs(), k.sarjKes(), k.gucKes(now_ms),
           k.esc.durum(), k.tcaCikis());
    fflush(stdout);
  }
}
