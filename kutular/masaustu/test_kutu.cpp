// Kutu çekirdeğinin masaüstü testleri; STOP düğmesi araç kartının gerçek çekirdeğiyle (bolge.h) birlikte koşar. Çalıştır: calistir.sh
#include "../../pi/bolge/src/bolge.h"
#include "../../pi/bolge/src/ir.h"
#include "../src/kutu.h"
#include <vector>
using namespace zk;

static int fails = 0, checks = 0;
#define CHECK(c) do { checks++; if (!(c)) { fails++; printf("  HATA %s:%d  %s\n", __FILE__, __LINE__, #c); } } while (0)
#define CHECK_EQ(a, b) do { checks++; long long _a = (long long)(a), _b = (long long)(b); if (_a != _b) { fails++; printf("  HATA %s:%d  %s = %lld, beklenen %lld\n", __FILE__, __LINE__, #a, _a, _b); } } while (0)
static const uint8_t SAHA[16] = {5, 5}, ARAC[16] = {6, 6}, BASKA[16] = {8};

template <class K> static std::vector<RadyoPaket> topla(K& k, const uint8_t* a) {
  std::vector<RadyoPaket> o;
  uint8_t p[RD_BOY];
  RadyoPaket q;
  while (k.popHava(p)) { CHECK(radyoCoz(a, p, RD_BOY, q)); o.push_back(q); }
  return o;
}
template <class K> static std::vector<RadyoPaket> kos(K& k, uint32_t& now, uint32_t son, const uint8_t* a, uint8_t tip) {
  std::vector<RadyoPaket> o;
  for (; now < son; now += 5) { k.step(now); for (const RadyoPaket& q : topla(k, a)) if (q.tip == tip) o.push_back(q); }
  return o;
}

static void hedef() {
  printf("hedef kutusu\n");
  HedefKutu h;
  uint32_t now = 0;
  h.vurus(7, now);                                   // eşlenmemiş kutu saymaz
  CHECK_EQ(kos(h, now, 500, SAHA, RT_HEDEF).size(), 0);
  h.kur(100, 1, SAHA);
  h.vurus(7, now);
  CHECK(h.yanik(now));
  h.vurus(8, now + 10);                              // yanarken ikinci vuruş sayılmaz
  auto v = kos(h, now, 1500, SAHA, RT_HEDEF);
  CHECK_EQ(v.size(), 6);
  for (auto& q : v) { CHECK_EQ(q.yuk[0], 1); CHECK_EQ(q.yuk[1], 7); CHECK_EQ(q.kimlik, 100); }
  kos(h, now, 3600, SAHA, RT_HEDEF);
  CHECK(!h.yanik(now));
  h.vurus(8, now);
  v = kos(h, now, 4000, SAHA, RT_HEDEF);
  CHECK_EQ(v[0].yuk[0], 2);
}
static void kapi() {
  printf("bitiş kapısı\n");
  KapiKutu k;
  k.kur(200, 1, SAHA);
  uint32_t now = 0;
  kos(k, now, 1000, SAHA, RT_KAPI);
  k.isin(true, 1003); k.isin(false, 1040); k.isin(true, 1100); k.isin(false, 1130);      // gövde, sonra arka kanat
  auto v = kos(k, now, 3000, SAHA, RT_KAPI);
  CHECK_EQ(v.size(), 8);
  CHECK_EQ(rd32(v[7].yuk + 1), 1003);                // döngünün değil kenarın anı; son yineleme de aynı damga
  k.isin(true, 9341); k.isin(false, 9380);
  now = 9400;
  v = kos(k, now, 9800, SAHA, RT_KAPI);
  CHECK_EQ(v[0].yuk[0], 2);
  CHECK_EQ(rd32(v[0].yuk + 1) - 1003, 8338);         // tur süresi
  k.isin(true, 20000);
  now = 20000;
  auto b = kos(k, now, 23000, SAHA, RT_KUTU);
  CHECK_EQ(b.back().yuk[0], KT_KAPI | KB_ENGEL << 4);
}
static void isik() {
  printf("trafik ışığı\n");
  IsikKutu i;
  i.kur(300, 1, SAHA);
  i.sure(60, 20, 80, 55);
  uint32_t now = 1000;
  auto v = kos(i, now, 1000 + 32000, SAHA, RT_ISIK);
  int deg = 0;
  for (size_t j = 1; j < v.size(); j++) {
    CHECK(v[j].yuk[1] >= 1);
    if (v[j].yuk[0] != v[j - 1].yuk[0]) { deg++; CHECK_EQ(v[j].yuk[0], v[j - 1].yuk[2]); }
    else CHECK(v[j].yuk[1] <= v[j - 1].yuk[1]);
  }
  CHECK_EQ(deg, 5);
  CHECK_EQ(v[0].yuk[0], IR_KIRMIZI);
  CHECK_EQ(v[0].yuk[3], 55);
}
static CanFrame fr(uint16_t id, std::initializer_list<int> d) { CanFrame f; f.id = id; f.len = 0; memset(f.d, 0, 8); for (int v : d) f.d[f.len++] = (uint8_t)v; return f; }
struct Masa {      // düğme ile araç kartı arasında hava
  StopDugme d;
  Zone z{N_F};
  uint32_t now = 0;
  bool gidis = true, donus = true;
  explicit Masa(uint8_t kip, const uint8_t* dugme_anahtari) {
    d.kur(400, 1, dugme_anahtari);
    z.begin(0); z.radyo().basla(1);
    z.onCan(fr(ID_PAIR + N_F, {PROTO_MAJOR, PROTO_MINOR, 7, 0, 0}), 0);
    uint8_t h[36] = {1, 0, 6, kip};
    memcpy(h + 4, ARAC, 16); memcpy(h + 20, SAHA, 16);
    z.onCan(fr(ID_RADYO_CFG + N_F, {0, h[0], h[1], h[2], h[3]}), 0);
    for (int p = 0; p < 5; p++) { CanFrame f = fr(ID_RADYO_CFG + N_F, {p + 1, 0, 0, 0, 0, 0, 0, 0}); for (int i = 0; i < 7 && p * 7 + i < 32; i++) f.d[1 + i] = h[4 + p * 7 + i]; z.onCan(f, 0); }
    const uint16_t c = crc16(h, 36);
    z.onCan(fr(ID_RADYO_CFG + N_F, {15, c & 0xFF, c >> 8}), 0);
  }
  void kos(uint32_t ms) {
    for (const uint32_t son = now + ms; now < son; now += 5) {
      if (now % 100 == 0) z.onCan(fr(ID_HEARTBEAT, {0, PS_RUN, PF_ARMED, 0, 7, 0, 0, 0}), now);
      uint8_t p[RD_BOY];
      z.step(now); d.step(now);
      while (z.radyo().popHava(p)) if (donus) d.hava(p, RD_BOY);
      while (d.popHava(p)) if (gidis) z.radyo().hava(p, RD_BOY);
      CanFrame f;
      while (z.popTx(f)) {}
    }
  }
  void kaldir() { z.onCan(fr(ID_MODE_CMD, {MC_RUN, MCF_CLEAR_ESTOP}), now); kos(20); }
};
static void stop() {
  printf("STOP düğmesi\n");
  { Masa m(SK_DUGME, ARAC);
    m.kos(1000);
    CHECK(m.d.bagli(m.now));
    CHECK_EQ(m.z.state(), ZS_RUN);
    m.d.bas(true);
    m.kos(10);
    CHECK_EQ(m.z.state(), ZS_ESTOP);                 // basıştan en çok iki döngü turu sonra
    m.d.bas(false); m.kos(1000);
    CHECK_EQ(m.z.state(), ZS_ESTOP);                 // bırakmak sürdürmez
    m.kaldir();
    CHECK_EQ(m.z.state(), ZS_RUN);
    m.gidis = false; m.kos(5000);
    CHECK_EQ(m.z.state(), ZS_RUN);                   // kip 1: kopunca durmaz, bayrakla bildirir
    uint8_t d[7];
    m.z.radyo().durum(d);
    CHECK(!(d[0] & RB_DUGME)); }
  { Masa m(SK_SINYAL, ARAC);
    m.kos(3000);
    CHECK_EQ(m.z.state(), ZS_RUN);
    m.donus = false; m.kos(4000);                    // düğme aracı duymuyor: taze yanıt veremez
    CHECK(!m.d.bagli(m.now));
    CHECK_EQ(m.z.state(), ZS_ESTOP);
    m.kaldir();
    CHECK_EQ(m.z.state(), ZS_ESTOP);
    m.donus = true; m.kos(1000); m.kaldir();
    CHECK_EQ(m.z.state(), ZS_RUN);
    m.gidis = false;
    const uint32_t bas = m.now;
    while (m.z.state() == ZS_RUN && m.now - bas < 5000) m.kos(5);
    CHECK(m.now - bas <= 1200);                      // kopuştan sonra en geç 1,2 sn
  }
  { Masa m(SK_DUGME, BASKA);                         // başkasının düğmesi
    m.d.bas(true); m.kos(5000);
    CHECK_EQ(m.z.state(), ZS_RUN);
    CHECK(!m.d.bagli(m.now)); }
}
static void esle() {
  printf("eşleme satırı\n");
  uint8_t a[16], k = 0;
  CHECK(esleCoz("ESLE 000102030405060708090a0b0c0d0eff 6\n", a, k));
  CHECK_EQ(a[15], 255); CHECK_EQ(k, 6);
  for (const char* b : {"ESLE 0001 6", "ESLE 000102030405060708090a0b0c0d0eff", "ESLE 000102030405060708090a0b0c0d0eff 0", "ESLE 000102030405060708090a0b0c0d0eff 14", "ESLE 00000000000000000000000000000000 6", "esle", ""}) CHECK(!esleCoz(b, a, k));
}
int main() { hedef(); kapi(); isik(); stop(); esle(); printf("%d denetim, %d hata\n", checks, fails); return fails ? 1 : 0; }
