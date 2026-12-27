// Üç bölge kartının çekirdeğini masaüstünde çalıştırır: Pi tarafındaki Python testleri (tests/test_can_cekirdek.py)
// gerçek CAN karelerini buraya yollar ve aygıt yazılımının kurduğu pikselleri, durumları, cevap karelerini geri okur.
// Satır komutları (her cevabın sonunda tek başına "."):
//   C <id hex> <veri hex>      kareyi üç bölgeye ver          T <ms>            saati ms'ye kadar ilerlet (5 ms adım)
//   P                          pikseller + veri çıkışları     Q                 durumlar
//   I <bölge> <giriş> <0|1>    giriş                          S <bölge> <i> <0,1 °C>   sıcaklık
//   R <bölge> <fan> <d/dk>     fan devri (takometre var)      D                 ekran satırları      X   arıza kodları
//   K <bölge> <kanal> <yankı µs> <çınlama µs>   park dönüştürücüsü (yankı 0 = önü boş, çınlama 0 = yanıt yok)
//   N <bölge> <takılı> <izlenen>   panel kontak maskeleri (hex)   G   şarj halkası + park çıkışları
//   Y <açılış>                 ön kartta radyo, ön ve arka kartta kızılötesi alıcı var      H <paket hex>   havadan paket
//   V <bölge> <kod> [gürültü]  alıcıya bir atış (irKare'nin süreleri IrCoz'dan geçer)
//   (havaya çıkan her paket "A <ms> <hex>" satırıdır)
//   E <bölge> <uçlar>          kit tanıma pedleri: bit 0 = A, bit 1 = B kapalı; -1 = bu kartta ped yok
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <sstream>
#include <string>
#include "../src/bolge.h"
#include "../src/ir.h"

using namespace bm;

static Zone zones[3] = {Zone(N_F), Zone(N_M), Zone(N_R)};
static uint32_t now_ms = 0;
static int kit_bits[3] = {-1, -1, -1};
static uint32_t park_echo[3][PARK_CH], park_ring[3][PARK_CH];

// Dönüştürücülerin taklidi: dilim başında ateşlenen kanallara ayarlanmış yankıyı verir
static void feedPark() {
  for (int z = 0; z < 3; z++) {
    uint8_t m = zones[z].popParkFire();
    for (uint8_t c = 0; c < PARK_CH; c++) if (m & (1u << c)) zones[z].parkEcho(c, park_echo[z][c], park_ring[z][c]);
  }
}

static void hex(const uint8_t* p, int n) {
  for (int i = 0; i < n; i++) printf("%02x", p[i]);
}

static void drain() {
  uint8_t hava[RD_BOY];
  while (zones[0].radyo().popHava(hava)) { printf("A %u ", now_ms); hex(hava, RD_BOY); printf("\n"); }
  for (int z = 0; z < 3; z++) {
    CanFrame f;
    while (zones[z].popTx(f)) {
      printf("F %u %03x ", now_ms, f.id);
      hex(f.d, f.len);
      printf("\n");
      for (int o = 0; o < 3; o++) if (o != z) zones[o].onCan(f, now_ms);
    }
  }
}

int main() {
  for (Zone& z : zones) z.begin(0);
  for (int z = 0; z < 3; z++) for (int c = 0; c < PARK_CH; c++) { park_echo[z][c] = 0; park_ring[z][c] = 700; }
  std::string line;
  while (std::getline(std::cin, line)) {
    std::istringstream in(line);
    std::string cmd;
    in >> cmd;
    if (cmd == "C") {
      std::string id, data;
      in >> id >> data;
      CanFrame f;
      f.id = (uint16_t)strtoul(id.c_str(), nullptr, 16);
      f.len = (uint8_t)(data.size() / 2);
      memset(f.d, 0, 8);
      for (int i = 0; i < f.len && i < 8; i++) f.d[i] = (uint8_t)strtoul(data.substr(2 * i, 2).c_str(), nullptr, 16);
      for (Zone& z : zones) z.onCan(f, now_ms);
      drain();
    } else if (cmd == "T") {
      uint32_t until;
      in >> until;
      while (now_ms < until) {
        now_ms += until - now_ms < 5 ? until - now_ms : 5;
        for (int i = 0; i < 3; i++) if (kit_bits[i] >= 0) zones[i].setKit((uint8_t)kit_bits[i], true);
        for (Zone& z : zones) z.step(now_ms);
        feedPark();
        drain();
      }
    } else if (cmd == "Y") {
      unsigned long n;
      in >> n;
      zones[0].radyo().basla((uint32_t)n);
      zones[0].enableIrAlici(); zones[2].enableIrAlici();
    } else if (cmd == "H") {
      std::string h;
      in >> h;
      uint8_t p[64];
      int n = 0;
      for (; n < 64 && 2 * n + 1 < (int)h.size(); n++) p[n] = (uint8_t)strtoul(h.substr(2 * n, 2).c_str(), nullptr, 16);
      zones[0].radyo().hava(p, n);
    } else if (cmd == "V") {
      int z, kod, gurultu = 0;
      in >> z >> kod >> gurultu;
      IrDarbe d[IR_DARBE];
      IrCoz c;
      irKare((uint8_t)kod, d);
      if (gurultu) d[10].kapali_us = 1100;
      for (const IrDarbe& a : d) { c.darbe(true, a.acik_us + 80u); if (c.darbe(false, a.kapali_us - 80u) && z >= 1 && z <= 3) zones[z - 1].irVurus(c.kod(), now_ms); }
      drain();
    } else if (cmd == "P") {
      for (Zone& z : zones) {
        printf("PIX %c ", zoneLetter(z.zone()));
        hex(z.pixels(), 3 * z.pixelCount());
        printf("\n");
        for (uint8_t port = 0; port < MAX_PORTS; port++) {
          uint8_t out[3 * MAX_ZONE_PX];
          int n = fillPort(z.zone(), port, z.pixels(), out);
          if (!n) continue;
          printf("PORT %c %d ", zoneLetter(z.zone()), port);
          hex(out, 3 * n);
          printf("\n");
        }
      }
    } else if (cmd == "Q") {
      for (Zone& z : zones) {
        printf("ST %c %d %d %d %d %d %d %d", zoneLetter(z.zone()), z.state(), z.flags(), z.lockMask(), z.leds().shownNo(), z.ledMode(),
               z.driveEnable() ? 1 : 0, z.fanDuty());
        for (uint8_t c = 0; c < MAX_SERVOS && c < zoneServos(z.zone(), OPT_HEPSI); c++) printf(" %d:%d", z.servoUs(c), z.servo(c).pos());
        printf("\n");
      }
    } else if (cmd == "I") {
      int z, id, v;
      in >> z >> id >> v;
      if (z >= 1 && z <= 3) zones[z - 1].setInput((uint8_t)id, v != 0, now_ms);
    } else if (cmd == "S") {
      int z, i, t;
      in >> z >> i >> t;
      if (z >= 1 && z <= 3) zones[z - 1].setTemp((uint8_t)i, (int16_t)t);
    } else if (cmd == "R") {
      int z, i, rpm;
      in >> z >> i >> rpm;
      if (z >= 1 && z <= 3) { zones[z - 1].setHasTach(true); zones[z - 1].setFanRpm((uint8_t)i, (uint16_t)rpm); }
    } else if (cmd == "K") {
      int z, ch;
      unsigned long echo, ring;
      in >> z >> ch >> echo >> ring;
      if (z >= 1 && z <= 3 && ch >= 0 && ch < PARK_CH) { park_echo[z - 1][ch] = (uint32_t)echo; park_ring[z - 1][ch] = (uint32_t)ring; }
    } else if (cmd == "N") {
      int z;
      std::string present, known;
      in >> z >> present >> known;
      if (z >= 1 && z <= 3) zones[z - 1].setPanels((uint8_t)strtoul(present.c_str(), nullptr, 16), (uint8_t)strtoul(known.c_str(), nullptr, 16));
    } else if (cmd == "E") {
      int z, bits;
      in >> z >> bits;
      if (z >= 1 && z <= 3) { kit_bits[z - 1] = bits; if (bits < 0) zones[z - 1].setKit(0, false); }
    } else if (cmd == "G") {
      printf("RING %d ", zones[2].ringState());
      hex(zones[2].ringPixels(), 3 * RING_PX);
      printf("\n");
      for (Zone& z : zones) {
        printf("PARK %c %d", zoneLetter(z.zone()), z.park().slice());
        for (uint8_t c = 0; c < PARK_CH; c++) printf(" %d", z.park().dist(c));
        printf("\n");
      }
    } else if (cmd == "D") {
      for (int i = 0; i < DISP_LINES; i++) printf("DL %d %s\n", i, zones[0].display().line(i));
    } else if (cmd == "X") {
      for (Zone& z : zones)
        for (int i = 0; i < DtcStore::N; i++) {
          const DtcEntry& e = z.dtcs().entries()[i];
          if (!e.code) continue;
          char t[6];
          dtcText(e.code, t);
          printf("DTC %c %s %d %d\n", zoneLetter(z.zone()), t, e.status, e.count);
        }
    }
    printf(".\n");
    fflush(stdout);
  }
  return 0;
}
