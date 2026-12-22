// ANA KART birleştiricisini masaüstünde çalıştırır: tests/test_kopru.py Pi tarafının ürettiği baytları buraya verir.
// Komutlar (cevap "." ile biter):  B <hex> USB baytları · T <ms> saati ilerlet (5 ms) · C <id> <hex> CAN'dan gelen kare
//   F <0|1> şarj fişi · G <ina> <ads> <şönt> <hat> <a0> <a1> <a2> <a3> · N <imu> <6 ham> <n> <aralık> <yaş> · M <satır> NMEA
//   (ANA KART'ın kendi NTC'leri: açılışta 30 °C)
// Çıktı: U <hex> Pi'ye baytlar · W <id> <hex> CAN'a çıkan kare · S <durum> <DRIVE_EN> <dir µs> <gaz µs> <şarj kes> <güç kes>
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <sstream>
#include <string>
#include "../src/anakart.h"

using namespace bm;
static AnaKart k;
static uint32_t now_ms = 0;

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
      while (now_ms < son) { now_ms += son - now_ms < 5 ? son - now_ms : 5; k.step(now_ms); bosalt(); }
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
    } else if (c == "G") {
      int i = 0, a = 0, s = 0, v = 0, d[4] = {};
      in >> i >> a >> s >> v >> d[0] >> d[1] >> d[2] >> d[3];
      GucHam g = {i != 0, a != 0, (int16_t)s, (uint16_t)v, {(int16_t)d[0], (int16_t)d[1], (int16_t)d[2], (int16_t)d[3]}};
      k.guc(g);
    } else if (c == "N") {
      int var = 0, v[6] = {};
      HallHam hh = {0, 0, 0};
      in >> var;
      for (int& x : v) in >> x;
      in >> hh.n >> hh.aralik_us >> hh.yas_us;
      ImuHam m = {var != 0, {(int16_t)v[0], (int16_t)v[1], (int16_t)v[2], (int16_t)v[3], (int16_t)v[4], (int16_t)v[5]}};
      k.nav(m, hh);
    } else if (c == "M") {
      in >> h;
      k.nmea(h.c_str(), (int)h.size());
    }
    printf("S %d %d %d %d %d %d\n.\n", k.surus.durum(), k.surus.acik(), k.surus.direksiyonUs(), k.surus.gazUs(), k.sarjKes(), k.gucKes(now_ms));
    fflush(stdout);
  }
}
