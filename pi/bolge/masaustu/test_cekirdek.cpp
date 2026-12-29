// Bölge çekirdeğinin masaüstü birim testleri (Arduino yok). Çalıştır: masaustu/calistir.sh
#include <cstdio>
#include <algorithm>
#include <vector>
#include "../src/anakart.h"
#include "../src/olcum.h"
#include "../src/ir.h"
#include "../src/vl53.h"
#include "../src/tani.h"

using namespace bm;

static int fails = 0, checks = 0;
#define CHECK(c) do { checks++; if (!(c)) { fails++; printf("  HATA %s:%d  %s\n", __FILE__, __LINE__, #c); } } while (0)
#define CHECK_EQ(a, b) do { checks++; long long _a = (long long)(a), _b = (long long)(b); if (_a != _b) { fails++; printf("  HATA %s:%d  %s = %lld, beklenen %lld\n", __FILE__, __LINE__, #a, _a, _b); } } while (0)

static CanFrame fr(uint16_t id, std::initializer_list<int> d) {
  CanFrame f;
  f.id = id;
  f.len = (uint8_t)d.size();
  memset(f.d, 0, 8);
  int i = 0;
  for (int v : d) f.d[i++] = (uint8_t)v;
  return f;
}
static CanFrame piHb(uint8_t seq, uint8_t state, uint8_t flags, uint8_t session, uint32_t t) {
  return fr(ID_HEARTBEAT, {seq, state, flags, 0, session, (int)(t & 0xFF), (int)((t >> 8) & 0xFF), (int)((t >> 16) & 0xFF)});
}
// Park dönüştürücülerinin taklidi: kanal başına yankı süresi (µs; 0 = yankı yok) ve çınlama (µs; 0 = yanıt yok).
// Varsayılan: dört sensör sağlam, önü boş.
static uint32_t park_echo[PARK_CH] = {0, 0, 0, 0}, park_ring[PARK_CH] = {700, 700, 700, 700};
static uint8_t park_fired_log[64];
static int park_fired_n = 0;
static void parkReset() {
  for (int c = 0; c < PARK_CH; c++) { park_echo[c] = 0; park_ring[c] = 700; }
  park_fired_n = 0;
}
static void feedPark(Zone& z) {
  uint8_t m = z.popParkFire();
  if (!m) return;
  if (park_fired_n < 64) park_fired_log[park_fired_n++] = m;
  for (uint8_t c = 0; c < PARK_CH; c++) if (m & (1u << c)) z.parkEcho(c, park_echo[c], park_ring[c]);
}
// Pi'yi taklit eder: t0'dan t1'e kadar 100 ms'de bir kalp atışı, 5 ms'de bir adım
static void run(Zone& z, uint32_t& now, uint32_t until, bool pi, uint8_t session = 7, uint8_t state = PS_RUN, std::vector<CanFrame>* out = nullptr) {
  while (now < until) {
    now += 5;
    if (pi && now % 100 == 0) z.onCan(piHb((uint8_t)(now / 100), state, PF_ARMED, session, now), now);
    z.step(now);
    feedPark(z);
    CanFrame f;
    while (z.popTx(f)) if (out) out->push_back(f);
  }
}
// Testlerin çoğu bütün opsiyonlar açıkken koşar; başlangıç sürümü (ops 0) testOptions'ta
static void pair(Zone& z, uint32_t now, uint8_t session = 7, uint8_t ops = OPT_HEPSI) { z.onCan(fr(ID_PAIR + z.zone(), {PROTO_MAJOR, PROTO_MINOR, session, 0, ops}), now); }
// Koşu yükünü BEGIN + DATA + SYNC olarak yollar
static void sendLed(Zone& z, uint32_t now, uint8_t no, bool key, uint8_t base, const std::vector<uint8_t>& p, bool sync = true, int corrupt = -1) {
  uint16_t crc = crc16(p.data(), p.size());
  z.onCan(fr(ID_LED_BEGIN + z.zone(), {no, key ? 1 : 0, base, (int)(p.size() & 0xFF), (int)(p.size() >> 8), crc & 0xFF, crc >> 8}), now);
  uint8_t seq = 0;
  for (size_t i = 0; i < p.size(); i += 7) {
    CanFrame f;
    f.id = ID_LED_DATA + z.zone();
    memset(f.d, 0, 8);
    f.d[0] = seq++;
    size_t n = p.size() - i < 7 ? p.size() - i : 7;
    memcpy(f.d + 1, p.data() + i, n);
    f.len = (uint8_t)(1 + n);
    if ((int)(i / 7) == corrupt) f.d[1] ^= 0x55;
    z.onCan(f, now);
  }
  if (sync) z.onCan(fr(ID_LED_SYNC, {no}), now);
}

static void testIlkAtis() {
  printf("eşleşme, sonra ilk kalp atışı\n");
  Zone z(N_F);
  uint32_t now = 0;
  z.begin(0, 1);
  bool u022 = false;
  auto git = [&](uint32_t son, bool pi) {
    std::vector<CanFrame> o;
    run(z, now, son, pi, 7, PS_RUN, &o);
    for (const CanFrame& f : o) if (f.id == ID_DTC_EVT + N_F && (uint16_t)(f.d[0] | f.d[1] << 8) == dtc('U', 22)) u022 = true;
  };
  git(1005, false);
  pair(z, now);
  git(1080, false);                                         // Pi eşleşti, ilk atışı henüz yollamadı
  CHECK(z.state() == ZS_SAFE);                              // arıza yok ama çalışmaya da başlamaz
  CHECK(!u022);
  git(2000, true);
  CHECK(z.state() == ZS_RUN);
  CHECK(!u022);
  Zone y(N_F);                                              // atış hiç gelmezse kod yine yazılır
  std::vector<CanFrame> o;
  uint32_t t = 0;
  y.begin(0, 1);
  run(y, t, 1000, false);
  pair(y, t);
  run(y, t, 1590, false, 7, PS_RUN, &o);
  bool var = false;
  auto bak = [&] { for (const CanFrame& f : o) if (f.id == ID_DTC_EVT + N_F && (uint16_t)(f.d[0] | f.d[1] << 8) == dtc('U', 22)) var = true; };
  bak();
  CHECK(!var);
  run(y, t, 1700, false, 7, PS_RUN, &o);
  bak();
  CHECK(var);
}

static void testProtocol() {
  printf("protokol\n");
  CHECK_EQ(canId(0, 0, 0), 0x000);
  CHECK_EQ(ID_HEARTBEAT + N_R, 0x103);
  CHECK_EQ(idCls(ID_LED_DATA + N_M), 3);
  CHECK_EQ(idFn(ID_LED_DATA + N_M), 1);
  CHECK_EQ(idNode(ID_LED_DATA + N_M), 2);
  CHECK(ID_ESTOP < ID_SERVO_CMD && ID_SERVO_CMD < ID_LED_BEGIN && ID_LED_SYNC < ID_THERMAL && ID_THERMAL < ID_DTC_EVT);   // öncelik sırası
  const uint8_t s[] = "123456789";
  CHECK_EQ(crc16(s, 9), 0x29B1);
  CHECK_EQ(crc16(s, 0), 0xFFFF);
  char t[6];
  dtcText(dtc('U', 22), t);
  CHECK(!strcmp(t, "U-022"));
  dtcText(dtc('P', 61), t);
  CHECK(!strcmp(t, "P-061"));
  dtcText(dtc('B', 60), t);
  CHECK(!strcmp(t, "B-060"));
  CHECK_EQ(dtc('C', 21), (1 << 10) | 21);
}

static void testMap() {
  printf("harita\n");
  CHECK_EQ(zonePixels(N_F), 70);
  CHECK_EQ(zonePixels(N_M), 128);
  CHECK_EQ(zonePixels(N_R), 90);
  bool seen[TOTAL_PX] = {};
  int total = 0;
  for (const Segment& s : SEGMENTS)
    for (int k = 0; k < s.n; k++) { CHECK(!seen[s.global + k]); seen[s.global + k] = true; total++; }
  CHECK_EQ(total, TOTAL_PX);
  CHECK_EQ(portPixels(N_F, 0), 70);
  CHECK_EQ(portPixels(N_M, 0), 56);
  CHECK_EQ(portPixels(N_M, 1), 36);
  CHECK_EQ(portPixels(N_M, 2), 36);
  CHECK_EQ(portPixels(N_R, 0), 50);
  CHECK_EQ(portPixels(N_R, 1), 20);
  CHECK_EQ(portPixels(N_R, 2), 20);
  CHECK(mapCrc(N_F) != mapCrc(N_M) && mapCrc(N_M) != mapCrc(N_R));
  // Arka kart: bölge içi sıra stop 0…49, sol yüzgeç 50…69, sağ yüzgeç 70…89 (ters beslenir: çıkışta 89…70)
  uint8_t local[3 * MAX_ZONE_PX], out[3 * MAX_ZONE_PX];
  for (int i = 0; i < 128; i++) { local[3 * i] = (uint8_t)i; local[3 * i + 1] = local[3 * i + 2] = 0; }
  CHECK_EQ(fillPort(N_R, 0, local, out), 50);
  CHECK_EQ(out[0], 0);
  CHECK_EQ(fillPort(N_R, 1, local, out), 20);
  CHECK_EQ(out[0], 50);
  CHECK_EQ(fillPort(N_R, 2, local, out), 20);
  CHECK_EQ(out[0], 89);
  CHECK_EQ(out[3 * 19], 70);
  // Orta kart: sağ etek + solungaç ters beslenir (bölge içi 92…127 → çıkışta 127…92)
  CHECK_EQ(fillPort(N_M, 2, local, out), 36);
  CHECK_EQ(out[0], 127);
  CHECK_EQ(out[3 * 35], 92);
  CHECK_EQ(fillPort(N_M, 1, local, out), 36);
  CHECK_EQ(out[0], 56);
  // Fan çıkışları ve girişler tabloyla aynı
  CHECK_EQ(zoneFans(N_F), 0);                              // 2. tur: emiş fanı + giriş SHT40 orta kartta
  CHECK_EQ(zoneFans(N_M), 1);
  CHECK_EQ(zoneFans(N_R), 1);
  CHECK(zoneFeatures(N_M) & FT_FAN_TACH);
  CHECK(!(zoneFeatures(N_F) & FT_FAN_TACH));
  CHECK_EQ(AIR_IN_NODE, N_M);
  CHECK_EQ(AIR_OUT_NODE, N_R);
  CHECK_EQ(zoneServos(N_R), 0);
  CHECK_EQ(servoMask(N_R, OPT_YUZGEC_SERVO), 0x06);
  CHECK_EQ(zoneServos(N_R, OPT_HEPSI), 4);                            // hava freni, iki yüzgeç, şarj kapağı (SRV3)
  CHECK_EQ(zonePanelMask(N_F), 0x03);
  CHECK_EQ(zonePanelMask(N_M), 0x0F);
  CHECK_EQ(zonePanelMask(N_R), 0x1F);
  CHECK_EQ(zoneInputs(N_F), 1);                            // başlangıç sürümü: yalnız ana düğme
  CHECK_EQ(zoneInputs(N_M), 0);
  CHECK_EQ(zoneInputs(N_R), 0);
  CHECK_EQ(zoneInputs(N_F, OPT_HEPSI), 2);
  CHECK_EQ(zoneInputs(N_M, OPT_HEPSI), 4);                 // iki kapak + iki su pedi
  CHECK_EQ(zoneInputs(N_R, OPT_HEPSI), 2);
}

static void testRuns() {
  printf("koşular\n");
  uint8_t px[3 * 10] = {};
  const uint8_t p[] = {2, 0x80 | 2, 9, 8, 7, /* dolgu 3 piksel */ 7, 1, 1, 2, 3, 4, 5, 6 /* 2 piksel */};
  CHECK(applyRuns(px, 10, p, sizeof p));
  CHECK_EQ(px[3 * 2], 9);
  CHECK_EQ(px[3 * 4 + 2], 7);
  CHECK_EQ(px[3 * 5], 0);
  CHECK_EQ(px[3 * 7], 1);
  CHECK_EQ(px[3 * 8 + 2], 6);
  const uint8_t over[] = {9, 1, 1, 2, 3, 4, 5, 6};       // 9 + 2 > 10
  CHECK(!applyRuns(px, 10, over, sizeof over));
  const uint8_t cut[] = {0, 1, 1, 2, 3};                 // yarım
  CHECK(!applyRuns(px, 10, cut, sizeof cut));
}

static void testLedStream() {
  printf("LED akışı\n");
  Zone z(N_F);
  uint32_t now = 0;
  z.begin(0);
  run(z, now, 200, true);
  CHECK_EQ(z.state(), ZS_WAIT);
  CHECK_EQ(z.ledMode(), LM_WAIT);
  pair(z, now);
  run(z, now, 300, true);
  CHECK_EQ(z.state(), ZS_RUN);
  CHECK(z.leds().needKey());
  // Fark karesi anahtar kareden önce kabul edilmez
  sendLed(z, now, 1, false, 0, {0, 0, 10, 20, 30});
  CHECK_EQ(z.leds().shownNo(), 0);
  // Anahtar kare: 0. piksel + 10…69 dolgu
  sendLed(z, now, 2, true, 0, {0, 0, 10, 20, 30, 10, 0x80 | 59, 1, 2, 3});
  run(z, now, 310, true);
  CHECK_EQ(z.leds().shownNo(), 2);
  CHECK(!z.leds().needKey());
  CHECK_EQ(z.ledMode(), LM_STREAM);
  CHECK_EQ(z.pixels()[0], 10);
  CHECK_EQ(z.pixels()[3 * 9], 0);
  CHECK_EQ(z.pixels()[3 * 69 + 2], 3);
  // Fark: yalnız 5. piksel değişir, gerisi kalır
  sendLed(z, now, 3, false, 2, {5, 0, 99, 98, 97});
  run(z, now, 320, true);
  CHECK_EQ(z.pixels()[3 * 5], 99);
  CHECK_EQ(z.pixels()[0], 10);
  // SYNC gelmeden gösterilmez
  sendLed(z, now, 4, false, 3, {6, 0, 50, 50, 50}, false);
  run(z, now, 330, true);
  CHECK_EQ(z.pixels()[3 * 6], 0);
  z.onCan(fr(ID_LED_SYNC, {4}), now);
  run(z, now, 340, true);
  CHECK_EQ(z.pixels()[3 * 6], 50);
  // Bozuk veri (CRC): atılır, anahtar kare istenir, görüntü değişmez
  sendLed(z, now, 5, false, 4, {7, 1, 1, 2, 3, 4, 5, 6, 8, 0, 9, 9, 9}, true, 0);
  run(z, now, 350, true);
  CHECK_EQ(z.leds().shownNo(), 4);
  CHECK(z.leds().needKey());
  CHECK_EQ(z.pixels()[3 * 7], 0);
  // Anahtar kare gelene kadar farklar reddedilir
  sendLed(z, now, 6, false, 4, {7, 0, 1, 2, 3});
  CHECK_EQ(z.leds().shownNo(), 4);
  sendLed(z, now, 7, true, 0, {});                        // boş anahtar kare = hepsi siyah
  run(z, now, 360, true);
  CHECK_EQ(z.leds().shownNo(), 7);
  CHECK(!z.leds().needKey());
  CHECK_EQ(z.pixels()[0], 0);
  // Başka bölgenin karesi alınmaz
  CanFrame other = fr(ID_LED_BEGIN + N_M, {8, 1, 0, 0, 0, 0xFF, 0xFF});
  z.onCan(other, now);
  z.onCan(fr(ID_LED_SYNC, {8}), now);
  CHECK_EQ(z.leds().shownNo(), 7);
}

static void testSafeState() {
  printf("güvenli durum\n");
  Zone z(N_R), m(N_M);
  uint32_t now = 0, nm = 0;
  z.begin(0);
  m.begin(0);
  z.setTemp(0, 300);
  run(z, now, 100, true);
  run(m, nm, 100, true);
  pair(z, now);
  pair(m, nm);
  run(z, now, 300, true);
  run(m, nm, 300, true);
  CHECK_EQ(z.state(), ZS_RUN);
  CHECK(m.driveEnable());
  CHECK(!z.driveEnable());                                // yalnız orta bölge sürüş izni verir
  sendLed(z, now, 1, true, 0, {0, 0x80 | 89, 200, 0, 0});
  // Servolar: yüzgeç 800 ‰, hava freni 1000 ‰
  z.onCan(fr(ID_SERVO_CMD + N_R, {2, 800 & 0xFF, 800 >> 8, 0, (int)(now & 0xFF), (int)(now >> 8)}), now);
  z.onCan(fr(ID_SERVO_CMD + N_R, {0, 1000 & 0xFF, 1000 >> 8, 0, (int)(now & 0xFF), (int)(now >> 8)}), now);
  run(z, now, 1000, true);
  CHECK_EQ(z.servo(2).pos(), 800);
  CHECK_EQ(z.servoUs(2), 1800);
  CHECK_EQ(z.servo(0).pos(), 1000);
  CHECK_EQ(z.pixels()[0], 200);
  // Pi susar: 600 ms içinde güvenli durum
  uint32_t silent = now;
  run(z, now, silent + 590, false);
  run(m, nm, silent + 590, false);
  CHECK_EQ(z.state(), ZS_RUN);
  run(z, now, silent + 720, false);
  run(m, nm, silent + 720, false);
  CHECK_EQ(z.state(), ZS_SAFE);
  CHECK_EQ(z.ledMode(), LM_SAFE);
  CHECK(!m.driveEnable());
  CHECK_EQ(z.pixels()[0], 64);                       // stop bandı kırmızı %25
  CHECK_EQ(z.pixels()[3 * 50], 0);                        // yüzgeçler sönük
  CHECK(z.servo(2).pos() < 800);                          // güvenli konuma dönüyor
  run(z, now, silent + 3000, false);
  CHECK_EQ(z.servo(2).pos(), 0);
  CHECK_EQ(z.servo(0).pos(), 0);
  CHECK_EQ(z.servoUs(2), 1000);                           // yüzgeç tutulur
  CHECK_EQ(z.servoUs(0), 0);                              // hava freni vardıktan sonra serbest
  CHECK(z.dtcs().anyActive());
  const DtcEntry* top = z.dtcs().top();
  CHECK(top && top->code == DTC_PI_SILENT);
  // Güvenli durumda servo komutu uygulanmaz
  z.onCan(fr(ID_SERVO_CMD + N_R, {0, 500 & 0xFF, 500 >> 8, 0}), now);
  run(z, now, now + 200, false);
  CHECK_EQ(z.servo(2).target(), 0);
  // Pi döner (aynı oturum): RUN, anahtar kare ister, kod silinir
  run(z, now, now + 300, true);
  CHECK_EQ(z.state(), ZS_RUN);
  CHECK(z.leds().needKey());
  CHECK(!z.dtcs().top());
  CHECK_EQ(z.pixels()[0], 64);                       // anahtar kare gelene kadar eldeki görüntü
  // Pi yeniden başlamış (oturum değişti): yeniden eşleşme beklenir
  run(z, now, now + 300, true, 9);
  CHECK_EQ(z.state(), ZS_WAIT);
  pair(z, now, 9);
  run(z, now, now + 100, true, 9);
  CHECK_EQ(z.state(), ZS_RUN);
  // Düzgün kapanış: karart; kalp atışı kesilince güvenli desene geçmez, kod üretmez
  z.onCan(piHb(0, PS_SHUTDOWN, 0, 9, now), now);
  z.onCan(fr(ID_MODE_CMD, {MC_BLACKOUT, 0}), now);
  run(z, now, now + 2000, false);
  CHECK_EQ(z.state(), ZS_BLACKOUT);
  CHECK_EQ(z.pixels()[0], 0);
  CHECK(!z.dtcs().top());
  // Acil durdurma: Pi silene kadar kilitli
  run(z, now, now + 300, true, 9);
  CHECK_EQ(z.state(), ZS_RUN);
  z.onCan(fr(ID_ESTOP + N_F, {1, 0}), now);
  run(z, now, now + 300, true, 9);
  CHECK_EQ(z.state(), ZS_ESTOP);
  CHECK(z.lockMask() & LK_ESTOP);
  z.onCan(fr(ID_MODE_CMD, {MC_RUN, 0}), now);
  run(z, now, now + 100, true, 9);
  CHECK_EQ(z.state(), ZS_ESTOP);
  z.onCan(fr(ID_MODE_CMD, {MC_RUN, MCF_CLEAR_ESTOP}), now);
  run(z, now, now + 100, true, 9);
  CHECK_EQ(z.state(), ZS_RUN);
  // Sürüm uyuşmazlığı: eşleşmez, U-035
  Zone v(N_F);
  uint32_t nv = 0;
  v.begin(0);
  v.onCan(fr(ID_PAIR + N_F, {PROTO_MAJOR + 1, 0, 3, 1}), 10);
  run(v, nv, 300, true, 3);
  CHECK_EQ(v.state(), ZS_WAIT);
  CHECK(v.dtcs().top() && v.dtcs().top()->code == DTC_PROTO);
}

static void testServo() {
  printf("servo\n");
  Zone z(N_R);
  uint32_t now = 0;
  z.begin(0);
  run(z, now, 100, true);
  pair(z, now);
  run(z, now, 200, true);
  // Hız sınırı: 100 × 10 ‰/sn → 0,5 sn'de 500 ‰
  z.onCan(fr(ID_SERVO_CMD + N_R, {1, 1000 & 0xFF, 1000 >> 8, 100, (int)(now & 0xFF), (int)(now >> 8)}), now);
  run(z, now, 700, true);
  CHECK(z.servo(1).pos() >= 480 && z.servo(1).pos() <= 520);
  CHECK(z.servo(1).state() & SVF_MOVING);
  // Bayat komut (700 ms önce damgalanmış) atılır
  uint16_t old = (uint16_t)(now - 700);
  z.onCan(fr(ID_SERVO_CMD + N_R, {2, 900 & 0xFF, 900 >> 8, 0, old & 0xFF, old >> 8}), now);
  CHECK_EQ(z.staleCount(), 1);
  CHECK_EQ(z.servo(2).target(), 0);
  // Olmayan kanal yok sayılır
  z.onCan(fr(ID_SERVO_CMD + N_R, {7, 1, 0, 0}), now);
  // Ayar: ters yön ve yeni uçlar
  z.onCan(fr(ID_SERVO_CFG + N_R, {2, 1100 & 0xFF, 1100 >> 8, 1900 & 0xFF, 1900 >> 8, 0, 0, SCF_INVERT}), now);
  CHECK_EQ(z.servoUs(2), 1900);
  // Ön bölgede yalnız kalkan var
  CHECK_EQ(zoneServos(N_F, OPT_HEPSI), 1);
  CHECK_EQ(Zone(N_M).servoCount(), 0);
  CHECK_EQ(z.servoCount(), 4);
  // Şarj kapağı (SRV3): Pi susunca olduğu yerde kalır (fiş takılıyken kapanıp fişe çarpmasın); öbür servolar güvenli konuma döner
  z.onCan(fr(ID_SERVO_CMD + N_R, {3, 1000 & 0xFF, 1000 >> 8, 0, (int)(now & 0xFF), (int)(now >> 8)}), now);
  z.onCan(fr(ID_SERVO_CMD + N_R, {0, 1000 & 0xFF, 1000 >> 8, 0, (int)(now & 0xFF), (int)(now >> 8)}), now);
  run(z, now, now + 1500, true);
  CHECK_EQ(z.servo(3).pos(), 1000);
  CHECK_EQ(z.servo(0).pos(), 1000);
  run(z, now, now + 2500, false);                         // Pi sustu
  CHECK_EQ(z.state(), ZS_SAFE);
  CHECK_EQ(z.servo(0).pos(), 0);
  CHECK_EQ(z.servo(3).pos(), 1000);
  CHECK_EQ(z.servo(3).target(), 1000);
}

static void testThermal() {
  printf("sıcaklık ve fan\n");
  int16_t t25 = ntcDeciC(2048);                           // 10 kΩ ↔ 10 kΩ: 25 °C
  CHECK(t25 >= 248 && t25 <= 252);
  CHECK_EQ(ntcDeciC(0), TEMP_NONE);
  CHECK_EQ(ntcDeciC(4095), TEMP_NONE);
  CHECK(ntcDeciC(1000) > 450);                            // direnç düştükçe sıcak
  FanCurve c;
  CHECK_EQ(curveDuty(c, 300), 77);
  CHECK_EQ(curveDuty(c, 450), 77);
  CHECK_EQ(curveDuty(c, 580), 178);
  CHECK_EQ(curveDuty(c, 640), 216);
  CHECK_EQ(curveDuty(c, 900), 255);
  Fan fan;
  fan.step(300, 1000);
  CHECK_EQ(fan.duty(), 0);
  fan.step(460, 2000);
  CHECK_EQ(fan.duty(), 255);                              // kalkış darbesi
  fan.step(460, 2400);
  CHECK(fan.duty() >= 77 && fan.duty() < 100);
  fan.step(435, 3000);
  CHECK(fan.duty() >= 77);                                // histerezis: 42 °C'nin üstünde açık kalır
  fan.step(415, 4000);
  CHECK_EQ(fan.duty(), 0);
  fan.step(300, 5000, 120);                               // başka kuraldan gelen taban (hava farkı)
  CHECK_EQ(fan.duty(), 255);
  fan.step(300, 5400, 120);
  CHECK_EQ(fan.duty(), 120);
  fan.step(300, 6000, 0);
  CHECK_EQ(fan.duty(), 0);
  fan.step(TEMP_NONE, 7000);
  CHECK_EQ(fan.duty(), 255);                              // sensör yok: kalkış darbesi, sonra %60
  fan.step(TEMP_NONE, 8000);
  CHECK_EQ(fan.duty(), 153);
  // Hava farkı: 4 °C'de %30 ile açılır, 12 °C'de %100, 2 °C'nin altında kapanır
  DeltaDemand dd;
  CHECK_EQ(dd.update(300, 330), 0);
  CHECK_EQ(dd.update(300, 340), 77);
  CHECK_EQ(dd.update(300, 380), 166);
  CHECK_EQ(dd.update(300, 430), 255);
  CHECK_EQ(dd.update(300, 325), 77);                      // histerezis
  CHECK_EQ(dd.update(300, 315), 0);
  CHECK_EQ(dd.update(TEMP_NONE, 500), 0);
  {                                                          // devir penceresi: kesik beslemedeki sahte kenar sayılmaz, duran fan 0 okunur
    TachPencere p; uint32_t n = 0, tam = 0; int okuma = 0; uint8_t g = 0;
    for (uint32_t t = 0; t < 10000; t++) {
      if (g == 255) { if (t % 6 == 0) n++; tam++; } else n += 3;   // tam güçte 5000 d/d (6 ms'de bir), arada gürültü
      g = p.cagir(100, n, t, 2);
      if (p.yeni()) { okuma++; CHECK(p.rpm() > 4600 && p.rpm() < 5400); }
    }
    CHECK(okuma >= 4 && okuma <= 6); CHECK(tam > 800 && tam < 1300);   // sürenin ≈ %10'u
    TachPencere d; g = 0; n = 0; okuma = 0;
    for (uint32_t t = 0; t < 5000; t++) { if (g != 255) n += 3; g = d.cagir(100, n, t, 2); if (d.yeni()) { okuma++; CHECK(d.rpm() == 0); } }
    CHECK(okuma >= 2);
    TachPencere f; okuma = 0;
    for (uint32_t t = 0; t < 2000; t++) { CHECK(f.cagir(255, t / 6, t, 2) == 255); okuma += f.yeni(); }
    CHECK(okuma >= 8); CHECK(f.cagir(0, 0, 2001, 2) == 0); CHECK(f.rpm() == 0);
  }
  StallWatch sw;
  CHECK(!sw.update(100, 0, 1000));
  CHECK(!sw.update(100, 0, 3900));
  CHECK(sw.update(100, 0, 4100));
  CHECK(!sw.update(100, 2000, 4200));
  CHECK(!sw.update(40, 0, 9000));                         // %30'un altında devir aranmaz
  // Bölge: aşırı ısınma kodları, kritikte sürüş kilidi, fan durması
  Zone z(N_M);
  z.setHasTach(true);
  uint32_t now = 0;
  z.begin(0);
  z.setTemp(0, 450);
  z.setFanRpm(0, 3000);
  run(z, now, 300, true);
  pair(z, now);
  std::vector<CanFrame> out;
  run(z, now, 1600, true, 7, PS_RUN, &out);
  CHECK(!z.dtcs().top());
  bool thermal = false;
  for (const CanFrame& f : out)
    if (f.id == ID_THERMAL + N_M) { thermal = true; CHECK_EQ((int16_t)rd16(f.d), 450); CHECK_EQ((int16_t)rd16(f.d + 2), TEMP_NONE); CHECK_EQ(f.d[5], 100); CHECK_EQ(f.d[7], 0); }
  CHECK(thermal);
  z.setTemp(2, 265);                                      // giriş havası (SHT40) artık orta kartta: THERMAL'in hava alanında gider
  out.clear();
  run(z, now, 1700, true, 7, PS_RUN, &out);
  z.setTemp(2, TEMP_NONE);
  z.setTemp(1, 610);                                      // ortada ikinci NTC de kart sıcaklığı sayılır
  run(z, now, 1800, true);
  CHECK(z.dtcs().top() && z.dtcs().top()->code == dtcHot(1));
  CHECK_EQ(z.lockMask(), 0);
  z.setTemp(1, 760);
  run(z, now, 2000, true);
  CHECK(z.dtcs().top() && z.dtcs().top()->code == dtcCrit(1));
  CHECK(z.lockMask() & LK_OVERTEMP);
  CHECK_EQ(z.fanDuty(), 255);
  z.setTemp(1, 720);
  run(z, now, 2200, true);
  CHECK(z.lockMask() & LK_OVERTEMP);                      // 70 °C'nin altına inene kadar kilit kalır
  z.setTemp(1, 500);
  run(z, now, 2400, true);
  CHECK_EQ(z.lockMask(), 0);
  CHECK(!z.dtcs().top());
  z.setFanRpm(0, 0);
  run(z, now, 6000, true);
  CHECK(z.dtcs().top() && z.dtcs().top()->code == dtcFan(1));
  CHECK_EQ(z.stalledFans(), 1);
  CHECK_EQ(z.fanDuty(), 255);                             // duran fan: tam güç dene
  // Orta kart (emiş fanı + giriş SHT40): öbür kartları dinler. Hava farkı (arka çıkış − orta giriş) ve başka kartın
  // sıcaklığı fanı açar; Pi olmasa da.
  Zone ff(N_M);
  ff.setHasTach(true);
  uint32_t nf = 0;
  ff.begin(0);
  ff.setTemp(0, 300);
  ff.setOptions(OPT_HEPSI);
  ff.setTemp(2, 280);                                     // giriş havası 28 °C
  ff.setFanRpm(0, 2500);
  run(ff, nf, 1000, false);
  CHECK_EQ(ff.fanDuty(), 0);
  auto peer = [&](uint8_t node, int board, int air, int flags) {
    ff.onCan(fr(ID_THERMAL + node, {board & 0xFF, (board >> 8) & 0xFF, air & 0xFF, (air >> 8) & 0xFF, 0, 0, 0, flags}), nf);
  };
  peer(N_R, 350, 310, 0);                                 // fark 3 °C: kapalı
  run(ff, nf, 1500, false);
  CHECK_EQ(ff.fanDuty(), 0);
  peer(N_R, 350, 360, 0);                                 // fark 8 °C: %30 ile %100 arası
  run(ff, nf, 2500, false);
  CHECK_EQ(ff.fanDuty(), 166);
  peer(N_R, 350, 420, 0);                                 // fark 14 °C: tam güç
  run(ff, nf, 3000, false);
  CHECK_EQ(ff.fanDuty(), 255);
  peer(N_R, 350, 290, 0);
  run(ff, nf, 3500, false);
  CHECK_EQ(ff.fanDuty(), 0);
  peer(N_F, 710, TEMP_NONE, 0);                           // ön kart 71 °C
  run(ff, nf, 4500, false);
  CHECK_EQ(ff.fanDuty(), 255);
  run(ff, nf, 10000, false);                              // ön karttan 5 sn haber yok: bilgi bayatlar
  CHECK_EQ(ff.fanDuty(), 0);
  peer(N_R, 350, 290, THF_STALL);                         // arka fan durdu: emiş fanı tam güç
  run(ff, nf, 10500, false);
  CHECK_EQ(ff.fanDuty(), 255);
  run(ff, nf, 16000, false);
  ff.setFanRpm(0, 0);                                     // kendi fanı durdu
  ff.setTemp(0, 500);
  run(ff, nf, 21000, false);
  CHECK_EQ(ff.stalledFans(), 1);
  CHECK_EQ(ff.fanDuty(), 255);
  auto fanDtc = [&]() { for (int i = 0; i < DtcStore::N; i++) { const DtcEntry& e = ff.dtcs().entries()[i]; if (e.code == dtcFan(1) && (e.status & DTC_ACTIVE)) return true; } return false; };
  CHECK(fanDtc());
  // Köprü kanalı (K_FAN) takılı değilse fan da yoktur: "fan dönmüyor" üretilmez, yerine "panel takılı değil" bilgisi
  ff.setPanels(0x07, 0x0F);
  run(ff, nf, 22000, false);
  CHECK(!fanDtc());
  CHECK_EQ(ff.stalledFans(), 0);
  CHECK_EQ(ff.panelsMissing(), 0x08);
  // Ön kartta fan yok: takometre bağlanmış gibi görünse de durma kodu üretmez
  Zone fz(N_F);
  fz.setHasTach(true);
  uint32_t nz = 0;
  fz.begin(0);
  fz.setTemp(0, 500);
  run(fz, nz, 6000, false);
  CHECK_EQ(fz.stalledFans(), 0);
  // Sensör hiç bağlanmadıysa
  Zone n(N_M);
  uint32_t nn = 0;
  n.begin(0);
  run(n, nn, 3500, true);
  bool sensor = false;
  for (int i = 0; i < DtcStore::N; i++) if (n.dtcs().entries()[i].code == dtcSensor(1)) sensor = true;
  CHECK(sensor);
  CHECK_EQ(n.fanDuty(), 153);
}

static void testInputs() {
  printf("girişler\n");
  Zone f(N_F);
  uint32_t now = 0;
  f.begin(0);
  f.setTemp(0, 300);
  run(f, now, 100, true);
  pair(f, now);
  std::vector<CanFrame> out;
  run(f, now, 200, true, 7, PS_RUN, &out);
  out.clear();
  // Ana anahtar düğmesi: 10 ms'lik titreşim olay üretmez, kısa basış bırakınca 1, 2 sn basılı tutunca 2
  f.setInput(IN_MASTER, true, now);
  run(f, now, now + 10, true, 7, PS_RUN, &out);
  f.setInput(IN_MASTER, false, now);
  run(f, now, now + 100, true, 7, PS_RUN, &out);
  int ev = 0;
  for (const CanFrame& c : out) if (c.id == ID_INPUT_EVT + N_F) ev++;
  CHECK_EQ(ev, 0);
  f.setInput(IN_MASTER, true, now);
  run(f, now, now + 300, true, 7, PS_RUN, &out);
  f.setInput(IN_MASTER, false, now);
  run(f, now, now + 100, true, 7, PS_RUN, &out);
  f.setInput(IN_MASTER, true, now);
  run(f, now, now + 2200, true, 7, PS_RUN, &out);
  f.setInput(IN_MASTER, false, now);
  run(f, now, now + 100, true, 7, PS_RUN, &out);
  std::vector<int> vals;
  for (const CanFrame& c : out) if (c.id == ID_INPUT_EVT + N_F && c.d[0] == IN_MASTER) vals.push_back(c.d[1]);
  CHECK_EQ(vals.size(), 2);
  if (vals.size() == 2) { CHECK_EQ(vals[0], EV_ON); CHECK_EQ(vals[1], EV_LONG); }
  // Burun kaputu açık: kod + sürüş kilidi, kilit mesajı hemen gider
  out.clear();
  f.setInput(IN_NOSE_HOOD, true, now);
  run(f, now, now + 100, true, 7, PS_RUN, &out);
  CHECK(f.lockMask() & LK_NOSE_HOOD);
  bool lock = false, dtc_evt = false;
  for (const CanFrame& c : out) {
    if (c.id == ID_DRIVE_LOCK + N_F && (c.d[0] & LK_NOSE_HOOD)) lock = true;
    if (c.id == ID_DTC_EVT + N_F && rd16(c.d) == DTC_NOSE_HOOD && (c.d[2] & DTC_ACTIVE) && ((c.d[2] >> 2) & 3) == SEV_WARN) dtc_evt = true;
  }
  CHECK(lock);
  CHECK(dtc_evt);
  f.setInput(IN_NOSE_HOOD, false, now);
  run(f, now, now + 100, true);
  CHECK_EQ(f.lockMask(), 0);
  // Arka: kapak algılayıcıları; şarj kapağı yalnız bilgi kodu üretir, kilitlemez (şarj durumu Pi'de)
  Zone r(N_R);
  uint32_t nr = 0;
  r.begin(0);
  r.setTemp(0, 300);
  run(r, nr, 100, true);
  pair(r, nr);
  run(r, nr, 300, true);
  out.clear();
  r.setInput(IN_CHARGE_DOOR, true, nr);
  r.setInput(IN_REAR_HATCH, true, nr);
  r.setInput(IN_CHG_STAT, true, nr);                      // kartta olmayan giriş: yok sayılır
  run(r, nr, 1500, true, 7, PS_RUN, &out);
  CHECK_EQ(r.lockMask(), 0);
  int door = 0, hatch = 0, other = 0;
  for (const CanFrame& c : out)
    if (c.id == ID_INPUT_EVT + N_R) { if (c.d[0] == IN_CHARGE_DOOR) door++; else if (c.d[0] == IN_REAR_HATCH) hatch++; else other++; }
  CHECK_EQ(door, 1);
  CHECK_EQ(hatch, 1);
  CHECK_EQ(other, 0);
  bool b64 = false, b63 = false;
  for (int i = 0; i < DtcStore::N; i++) {
    const DtcEntry& e = r.dtcs().entries()[i];
    if (e.code == DTC_CHG_DOOR && (e.status & DTC_ACTIVE)) b64 = true;
    if (e.code == DTC_REAR_HATCH && (e.status & DTC_ACTIVE)) b63 = true;
  }
  CHECK(b64 && b63);
}

static void testDtcDisplay() {
  printf("arıza kodları ve ekran\n");
  DtcStore s;
  CHECK(s.set(dtc('P', 61), SEV_WARN, 612, 5000));
  CHECK(!s.set(dtc('P', 61), SEV_WARN, 650, 6000));       // zaten etkin: olay yok, dondurulmuş değer ilk andaki
  CHECK(s.set(DTC_PI_SILENT, SEV_CRIT, 0, 7000));
  CHECK(s.top()->code == DTC_PI_SILENT);                  // en önemli olan
  CHECK(s.clear(dtc('P', 61)));
  CHECK(!s.clear(dtc('P', 61)));
  const DtcEntry* e = s.entries();
  CHECK_EQ(e[0].status, DTC_STORED | (SEV_WARN << 2));
  CHECK_EQ(e[0].value, 612);
  CHECK_EQ(e[0].t_s, 5);
  CHECK(s.set(dtc('P', 61), SEV_WARN, 700, 9000));
  CHECK_EQ(e[0].count, 2);
  s.clear(dtc('P', 61));
  s.eraseStored();
  CHECK_EQ(e[0].code, 0);                                 // kayıtlı silindi
  CHECK(s.top() && s.top()->code == DTC_PI_SILENT);       // etkin olan silinmez
  CanFrame f;
  dtcFrame(*s.top(), N_F, f);
  CHECK_EQ(f.id, 0x501);
  CHECK_EQ(rd16(f.d), DTC_PI_SILENT);
  // Ekran: Pi yokken kartın kendi satırları
  Zone z(N_F);
  uint32_t now = 0;
  z.begin(0);
  z.setTemp(0, 385);
  run(z, now, 6000, false);
  CHECK(!strcmp(z.display().line(1), "Pİ BEKLENİYOR"));
  CHECK(!strcmp(z.display().line(3), "U-022 Pİ YANIT VERMİYOR"));
  CHECK(!strncmp(z.display().line(2), "38,5 °C", 8));
  // Pi satır yollar (iki parça), 3 sn sonra ömrü dolar
  run(z, now, 6100, true);
  pair(z, now);
  const char* txt = "11,4 V  %78  Sokak";
  CanFrame a = fr(ID_DISP_LINE + N_F, {0x00, 0, 0, 0, 0, 0, 0, 0}), b = a, c = a;
  memcpy(a.d + 1, txt, 7);
  b.d[0] = 0x01;
  memcpy(b.d + 1, txt + 7, 7);
  c.d[0] = 0x02;
  memset(c.d + 1, 0, 7);
  memcpy(c.d + 1, txt + 14, strlen(txt) - 14);
  z.onCan(a, now);
  z.onCan(b, now);
  z.onCan(c, now);
  run(z, now, 6500, true);
  CHECK(!strcmp(z.display().line(0), txt));
  CHECK(!strcmp(z.display().line(1), "HAZIR"));
  CHECK(!strcmp(z.display().line(3), "KOD YOK"));
  run(z, now, 10000, true);
  CHECK(!strncmp(z.display().line(0), "ZIFYR", 5));
}

static void testEffects() {
  printf("Pi'siz desenler\n");
  uint8_t px[3 * MAX_ZONE_PX];
  Fx fx;
  renderLocal(N_F, LM_SAFE, 0, fx, px);
  CHECK_EQ(px[0], 38);
  CHECK_EQ(px[3 * 52], 0);                                // hava girişi: ilk yarım saniye sönük
  renderLocal(N_F, LM_SAFE, 500, fx, px);
  CHECK_EQ(px[3 * 52], 255);
  CHECK_EQ(px[3 * 52 + 1], 96);
  renderLocal(N_M, LM_SAFE, 500, fx, px);
  for (int i = 0; i < 3 * 128; i++) CHECK_EQ(px[i], 0);   // kaput ve yanlar sönük
  renderLocal(N_R, LM_SAFE, 0, fx, px);
  CHECK_EQ(px[0], 64);
  renderLocal(N_F, LM_WAIT, 1000, fx, px);
  CHECK(px[3 * 25] > 40 && px[3 * 26] > 40);
  CHECK_EQ(px[3 * 24], 0);
  renderLocal(N_R, LM_BLACKOUT, 123, fx, px);
  for (int i = 0; i < 3 * 90; i++) CHECK_EQ(px[i], 0);
  // Güvenli desenin akımı küçük: bölge başına 1 A'nın altında (kanal başına 20 mA)
  for (uint8_t zn : {N_F, N_M, N_R})
    for (LedMode m : {LM_WAIT, LM_SAFE, LM_SERVICE, LM_ESTOP}) {
      float worst = 0;
      for (uint32_t t = 0; t < 3000; t += 50) {
        renderLocal(zn, m, t, fx, px);
        float a = 0;
        for (int i = 0; i < 3 * zonePixels(zn); i++) a += px[i] / 255.0f * 0.02f;
        if (a > worst) worst = a;
      }
      CHECK(worst < 1.0f);
    }
  fx.type = FX_BLINK; fx.r = 100; fx.speed = 10;
  renderLocal(N_M, LM_FX, 0, fx, px);
  CHECK_EQ(px[0], 100);
  renderLocal(N_M, LM_FX, 600, fx, px);
  CHECK_EQ(px[0], 0);
}

static bool hasDtc(const Zone& z, uint16_t code, bool active = true) {
  for (int i = 0; i < DtcStore::N; i++) {
    const DtcEntry& e = z.dtcs().entries()[i];
    if (e.code == code && (!active || (e.status & DTC_ACTIVE))) return true;
  }
  return false;
}

static void testPark() {
  printf("park sensörleri\n");
  // Kimlikler ve dilim tablosu (kablo-demeti.md): 0: F1 F4 R1 R4 · 1: F3 R2 SFL SRR · 2: F2 R3 SFR SRL
  CHECK_EQ(ID_PARK_CMD, 0x120);
  CHECK_EQ(ID_PARK_DIST + N_F, 0x209);
  CHECK_EQ(ID_PARK_DIST + N_M, 0x20A);
  CHECK_EQ(ID_PARK_DIST + N_R, 0x20B);
  CHECK_EQ(ID_PARK_STAT, 0x428);
  CHECK_EQ(parkSliceMask(N_F, 0), 0x09);
  CHECK_EQ(parkSliceMask(N_F, 1), 0x04);
  CHECK_EQ(parkSliceMask(N_F, 2), 0x02);
  CHECK_EQ(parkSliceMask(N_M, 0), 0x00);
  CHECK_EQ(parkSliceMask(N_M, 1), 0x05);                   // SFL (0) + SRR (2)
  CHECK_EQ(parkSliceMask(N_M, 2), 0x0A);                   // SRL (1) + SFR (3)
  CHECK_EQ(parkSliceMask(N_R, 0), 0x09);
  CHECK_EQ(parkSliceMask(N_R, 1), 0x02);
  CHECK_EQ(parkSliceMask(N_R, 2), 0x04);
  for (uint8_t zn : {N_F, N_M, N_R}) {                     // her kanal tam bir dilimde
    uint8_t all = 0;
    for (uint8_t s = 0; s < PARK_SLICES; s++) { CHECK_EQ(all & parkSliceMask(zn, s), 0); all |= parkSliceMask(zn, s); }
    CHECK_EQ(all, 0x0F);
  }
  // Dilim sayacı Pi saatinden: 12,5 ms'de bir ilerler, üç kartta aynı
  CHECK_EQ(parkSliceNo(0, 125), 0);
  CHECK_EQ(parkSliceNo(12, 125), 0);
  CHECK_EQ(parkSliceNo(13, 125), 1);
  CHECK_EQ(parkSliceNo(25, 125), 2);
  CHECK_EQ(parkSliceNo(37, 125), 2);
  CHECK_EQ(parkSliceNo(38, 125), 3);
  CHECK_EQ(parkSliceNo(1000, 125), 80);
  CHECK_EQ(parkSliceNo(1000, 0), 80);                      // 0 = varsayılan
  // Yankı süresi → mesafe (2 mm adım): 20 °C'de 343,4 m/sn
  CHECK_EQ(parkEchoUnits(8736, 200), 750);                 // 150 cm
  CHECK_EQ(parkEchoUnits(1166, 200), 100);                 // 20 cm
  CHECK_EQ(parkEchoUnits(5824, 200), 500);                 // 100 cm
  CHECK(parkEchoUnits(5831, 0) < parkEchoUnits(5831, 400));   // soğukta ses yavaş: aynı süre daha kısa mesafe
  CHECK_EQ(parkEchoUnits(5831, 0), 483);
  // Paketleme: 6 × 10 bit + 4 bit sıra
  uint16_t d[PARK_SLOTS] = {0, 1000, 1023, 513, 1020, 1020}, e[PARK_SLOTS];
  uint8_t raw[8];
  parkPack(d, 11, raw);
  CHECK_EQ(parkUnpack(raw, e), 11);
  for (int i = 0; i < PARK_SLOTS; i++) CHECK_EQ(e[i], d[i]);
  CHECK_EQ(raw[0], 0x00);                                  // kanal 0 = 0, kanal 1 = 1000 (bit 10…19)
  CHECK_EQ(raw[1], (1000 << 2) & 0xFF);
  CHECK_EQ(raw[7] >> 4, 11);
  // Süzgeç: 3 ölçümün en az 2'si ± 3 cm içinde
  { uint16_t h[3] = {300, 302, 298}; CHECK_EQ(parkFilter(h), 300); }
  { uint16_t h[3] = {300, 90, 304}; CHECK_EQ(parkFilter(h), 302); }            // tek sahte yankı elenir
  { uint16_t h[3] = {300, PD_NONE, 310}; CHECK_EQ(parkFilter(h), 305); }
  { uint16_t h[3] = {300, PD_NONE, PD_NONE}; CHECK_EQ(parkFilter(h), PD_NONE); }   // tek ölçüm yetmez
  { uint16_t h[3] = {100, 300, 500}; CHECK_EQ(parkFilter(h), 100); }           // üç geçerli yankı uyuşmuyor: en yakını, "yol açık" değil
  { uint16_t h[3] = {90, PD_NONE, 500}; CHECK_EQ(parkFilter(h), PD_SKIP); }    // iki geçerli yankı uyuşmuyor: bilinmiyor
  // Hareket: 1,2 m/sn'de çevrim başına 22 adım
  { uint16_t h[3] = {256, 278, 300}; CHECK_EQ(parkFilter(h), 256); }           // yaklaşma: en yenisi
  { uint16_t h[3] = {300, 278, 256}; CHECK_EQ(parkFilter(h), 278); }           // uzaklaşma: son ikisinin yakını
  { uint16_t h[3] = {256, PD_NONE, 300}; CHECK_EQ(parkFilter(h), 256); }
  { uint16_t h[3] = {90, 278, 300}; CHECK_EQ(parkFilter(h), 278); }            // yaklaşırken tek sahte yankı: üç konumda da elenir
  { uint16_t h[3] = {256, 90, 300}; CHECK_EQ(parkFilter(h), 256); }
  { uint16_t h[3] = {256, 278, 90}; CHECK_EQ(parkFilter(h), 256); }
  { uint16_t h[3] = {160, 222, 244}; CHECK_EQ(parkFilter(h), 222); }           // sahte yankı yaklaşma payının içinde: yavaş çift kazanır
  { uint16_t h[3] = {150, 260, PD_NONE}; CHECK_EQ(parkFilter(h), PD_SKIP); }   // tek çevrimde 22 cm: hareketle açıklanmaz
  { uint16_t h[3] = {150, 260, PD_NONE}; CHECK_EQ(parkFilter(h, 2, 1), 150); } // arada bir çevrim atlandıysa açıklanır
  { uint16_t h[3] = {PD_NEAR, 40, 62}; CHECK_EQ(parkFilter(h), PD_NEAR); }
  { uint16_t h[3] = {PD_NEAR, 300, 322}; CHECK_EQ(parkFilter(h), 300); }       // tek uzun çınlama uzak engeli "çok yakın" yapmaz
  CHECK_EQ(parkApproachUnits(125), 75);                    // 4 m/sn × 37,5 ms = 15 cm
  // İki geçerli yankı varken hiçbir birleşim "yol açık" vermez; tek yankı ise engel saymaz
  for (int a = 0; a <= 1000; a += 25) for (int b = 0; b <= 1000; b += 25) for (int g = 1; g <= 3; g++) {
    uint16_t x = (uint16_t)a, y = (uint16_t)b;
    uint16_t p[3][3] = {{x, y, PD_NONE}, {x, PD_NONE, y}, {PD_NONE, x, y}};
    for (int k = 0; k < 3; k++) if (parkFilter(p[k], (uint8_t)g, 1) == PD_NONE) CHECK(false);
    if (b == 0) { uint16_t q[3][3] = {{x, PD_NONE, PD_NONE}, {PD_NONE, x, PD_NONE}, {PD_NONE, PD_NONE, x}};
      for (int k = 0; k < 3; k++) CHECK_EQ(parkFilter(q[k], (uint8_t)g, 1), PD_NONE); }
  }
  { uint16_t h[3] = {PD_NEAR, PD_NEAR, 40}; CHECK_EQ(parkFilter(h), PD_NEAR); }
  { uint16_t h[3] = {PD_NEAR, 40, PD_NONE}; CHECK_EQ(parkFilter(h), PD_NEAR); }
  { uint16_t h[3] = {PD_NONE, PD_NONE, PD_NONE}; CHECK_EQ(parkFilter(h), PD_NONE); }

  // Kart: Pi ile eşleşince ölçer, her çevrimde (37,5 ms) PARK_DIST yollar
  parkReset();
  Zone z(N_F);
  uint32_t now = 0;
  z.begin(0);
  z.setTemp(0, 300);
  run(z, now, 100, true);
  CHECK_EQ(park_fired_n, 0);                               // eşleşmeden ölçüm yok
  pair(z, now);
  park_echo[1] = 2915;                                     // F2'nin önünde 50 cm'de engel
  park_echo[3] = 8736;                                     // F4: 150 cm (menzil sınırı)
  std::vector<CanFrame> out;
  park_fired_n = 0;
  run(z, now, 1100, true, 7, PS_RUN, &out);
  // Ateşleme sırası: dilim 0 → F1 + F4, dilim 1 → F3, dilim 2 → F2; aynı anda en çok iki kanal
  CHECK(park_fired_n >= 60);
  int seen[3] = {0, 0, 0};
  for (int i = 0; i < park_fired_n; i++) {
    uint8_t m = park_fired_log[i];
    CHECK(m == 0x09 || m == 0x04 || m == 0x02);
    seen[m == 0x09 ? 0 : m == 0x04 ? 1 : 2]++;
    if (i) CHECK(m != park_fired_log[i - 1]);              // ardışık dilimler farklı kanalları ateşler
  }
  CHECK(seen[0] > 15 && seen[1] > 15 && seen[2] > 15);
  int dist_n = 0, stat_n = 0;
  uint16_t last[PARK_SLOTS] = {};
  uint8_t prev_seq = 255;
  for (const CanFrame& f : out) {
    if (f.id == ID_PARK_DIST + N_F) {
      uint8_t seq = parkUnpack(f.d, last);
      if (prev_seq != 255) CHECK_EQ(seq, (prev_seq + 1) & 15);
      prev_seq = seq;
      dist_n++;
    }
    if (f.id == ID_PARK_STAT + N_F) { stat_n++; CHECK_EQ(f.d[0], 0x0F); CHECK_EQ(f.d[1], 0); CHECK_EQ(f.d[3], 70); CHECK_EQ(f.d[7], 0x0F); }
  }
  CHECK(dist_n >= 24 && dist_n <= 28);                     // ≈ 26,7 Hz
  CHECK(stat_n >= 1);
  CHECK_EQ(last[0], PD_NONE);
  CHECK_EQ(last[1], 250);                                  // 50 cm
  CHECK_EQ(last[2], PD_NONE);
  CHECK_EQ(last[3], 750);
  CHECK_EQ(last[4], PD_SKIP);                              // kanal 4–5 bu kartlarda yok
  CHECK_EQ(last[5], PD_SKIP);
  CHECK(!z.dtcs().top());
  // Tek seferlik sahte yankı çıkışı değiştirmez
  park_echo[1] = 600;
  run(z, now, now + 40, true, 7, PS_RUN, &out);
  park_echo[1] = 2915;
  out.clear();
  run(z, now, now + 80, true, 7, PS_RUN, &out);
  for (const CanFrame& f : out) if (f.id == ID_PARK_DIST + N_F) { parkUnpack(f.d, last); CHECK_EQ(last[1], 250); }
  // Menzil dışı yankı "yankı yok"; çınlama uzarsa "çok yakın"
  park_echo[3] = 9500;
  park_ring[0] = 2600;
  run(z, now, now + 200, true);
  CHECK_EQ(z.park().dist(3), PD_NONE);
  CHECK_EQ(z.park().dist(0), PD_NEAR);
  CHECK(!hasDtc(z, dtcParkDirty(N_F)));
  run(z, now, now + 5500, true);                           // 5 sn boyunca uzun çınlama: kirli / ıslak (bilgi)
  CHECK(hasDtc(z, dtcParkDirty(N_F)));
  CHECK_EQ(z.park().dirtyMask(), 0x01);
  park_ring[0] = 700;
  run(z, now, now + 300, true);
  CHECK(!hasDtc(z, dtcParkDirty(N_F)));
  // Dönüştürücü yanıt vermiyor (çınlama bile yok): 8 çevrim sonra arıza + C-063 (F3)
  park_ring[2] = 0;
  run(z, now, now + 200, true);
  CHECK(!hasDtc(z, dtcPark(N_F, 2)));
  run(z, now, now + 200, true);
  CHECK(hasDtc(z, dtcPark(N_F, 2)));
  CHECK_EQ(dtcPark(N_F, 2), dtc('C', 63));
  CHECK_EQ(dtcPark(N_M, 0), dtc('C', 65));
  CHECK_EQ(dtcPark(N_R, 3), dtc('C', 72));
  CHECK_EQ(z.park().dist(2), PD_FAULT);
  CHECK_EQ(z.park().faultMask(), 0x04);
  park_ring[2] = 700;
  run(z, now, now + 200, true);
  CHECK(!hasDtc(z, dtcPark(N_F, 2)));
  CHECK_EQ(z.park().dist(2), PD_NONE);
  // PARK_CMD: kanal maskesi dışındaki kanal ölçülmez (1020); kapalı kipte kare gitmez
  z.onCan(fr(ID_PARK_CMD, {PM_ON, 0x0B, 150, 0, 0}), now);
  park_fired_n = 0;
  run(z, now, now + 200, true);
  CHECK_EQ(z.park().dist(2), PD_SKIP);
  for (int i = 0; i < park_fired_n; i++) CHECK(!(park_fired_log[i] & 0x04));
  z.onCan(fr(ID_PARK_CMD, {PM_OFF, 0x0F, 150, 0, 0}), now);
  out.clear();
  park_fired_n = 0;
  run(z, now, now + 300, true, 7, PS_RUN, &out);
  CHECK_EQ(park_fired_n, 0);
  for (const CanFrame& f : out) CHECK(f.id != ID_PARK_DIST + N_F);
  // Yakın kip: kısa darbe, menzil 50 cm
  z.onCan(fr(ID_PARK_CMD, {PM_NEAR, 0x0F, 150, 0, 0}), now);
  run(z, now, now + 200, true);
  CHECK(z.parkShortPulse());
  CHECK_EQ(z.park().dist(1), 250);                         // 50 cm tam sınırda: geçerli
  CHECK_EQ(z.park().rangeCm(), 50);
  z.onCan(fr(ID_PARK_CMD, {PM_ON, 0x0F, 150, 0, PKF_ALTERNATE | PKF_JITTER}), now);
  run(z, now, now + 200, true);
  CHECK(z.parkJitterUs() <= 1000);
  // Pi susunca ölçüm durur (güvenli durum), dönünce sürer
  park_fired_n = 0;
  run(z, now, now + 1500, false);
  CHECK_EQ(z.state(), ZS_SAFE);
  CHECK(park_fired_n <= 50);                               // yalnız ilk 600 ms
  int before = park_fired_n;
  run(z, now, now + 300, false);
  CHECK_EQ(park_fired_n, before);

  // Arka kart: servis kapağı açıkken R2 / R3 (kanal 1, 2) ölçülmez
  parkReset();
  Zone r(N_R);
  uint32_t nr = 0;
  r.begin(0);
  r.setTemp(0, 300);
  run(r, nr, 100, true);
  pair(r, nr);
  run(r, nr, 400, true);
  CHECK_EQ(r.park().dist(1), PD_NONE);
  r.setInput(IN_REAR_HATCH, true, nr);
  run(r, nr, 700, true);
  CHECK_EQ(r.park().dist(1), PD_SKIP);
  CHECK_EQ(r.park().dist(2), PD_SKIP);
  CHECK_EQ(r.park().dist(0), PD_NONE);
}

// F1'in önünde sabit hızla yaklaşan duvar. Darbe modeli: kısa 0–50 cm, uzun 24–150 cm görür (24 cm: en kötü çınlama).
// sahte ≥ 0: o çevrimde yankı sahte_u adım okunur. Çıkış: yakin…uzak (adım) arasında "yol açık" ve "bilinmiyor" denen
// çevrim, gerçek mesafeden en büyük eksik ve fazla okuma.
struct Yaklasma { int n, acik, bilinmiyor, eksik, fazla; };
static Yaklasma yaklas(double mps, uint8_t bayrak, int yakin, int uzak, int sahte = -1, int sahte_u = 0, bool duvar = true) {
  ParkDriver p;
  p.begin(N_F);
  p.command(PM_ON, 0x0F, 150, 0, bayrak);
  Yaklasma y = {0, 0, 0, 0, 0};
  double u = 850;                                          // 170 cm
  uint8_t yuk[8];
  int cevrim = 0;
  for (uint32_t ms = 1; ms < 60000 && u > yakin && cevrim < 4000; ms++) {
    u -= mps / 2.0;                                        // 1 m/sn = ms başına 0,5 adım
    const uint8_t m = p.tick(ms, true);
    for (uint8_t c = 0; c < PARK_CH; c++) if (m & (1u << c)) {
      const bool gorur = duvar && (p.shortPulse() ? u <= 250 : u >= 120 && u <= 750);
      double e = gorur ? u : 0;
      if (c == 0 && cevrim == sahte) e = sahte_u;
      p.onEcho(c, e > 0 ? (uint32_t)(e * 40000 / 3434 + 0.5) : 0, 700);
    }
    if (!p.popDist(yuk)) continue;
    cevrim++;
    if (u < yakin || u > uzak) continue;
    const uint16_t d = p.dist(0);
    y.n++;
    if (d == PD_NONE) y.acik++;
    else if (d == PD_SKIP) y.bilinmiyor++;
    else if (d <= PD_MAX) {
      if (u - d > y.eksik) y.eksik = (int)(u - d);
      if (d - u > y.fazla) y.fazla = (int)(d - u);
    }
  }
  return y;
}

static void testParkYaklasma() {
  printf("park sensörü: yaklaşma\n");
  const uint8_t VARSAYILAN = PKF_ALTERNATE | PKF_JITTER;
  const double HIZ[] = {0.1, 0.2, 0.3, 0.5, 0.8, 1.0, 1.2, 2.0, 3.0, 3.5};
  for (double v : HIZ) for (int k = 0; k < 2; k++) {
    // Yalnız uzun darbe 24 cm'den yakını göremez (bu yüzden dönüşümlü kip var). İlk iki geçerli ölçümün yolu düşülür: menzile girince en geç 5 çevrimde görülür
    const Yaklasma y = yaklas(v, k ? VARSAYILAN : PKF_JITTER, k ? 50 : 125, 750 - (int)(v * 19 * 5));
    CHECK(y.n >= 4);
    CHECK_EQ(y.acik, 0);
    CHECK_EQ(y.bilinmiyor, 0);
    CHECK(y.fazla <= (int)(v * 19 * 4) + 16);              // gecikme en çok 4 çevrim
  }
  // Yaklaşırken tek sahte yankı: her çevrimde, her mesafede. Duvarı sildirmez, "bilinmiyor" da dedirtmez;
  // yaklaşma payının içine düşerse en çok 10 cm eksik okutur
  const double SAHTE_HIZ[] = {0.3, 0.8, 1.2};
  for (double v : SAHTE_HIZ) for (int k = 0; k < 2; k++) {
    const int son = (int)(650 / (v * 18.75));              // 170 cm'den 40 cm'ye kadarki çevrimler
    int acik = 0, bilinmiyor = 0, eksik = 0;
    for (int c = 0; c < son; c++) for (int s = 30; s <= 740; s += 71) {
      const Yaklasma y = yaklas(v, k ? VARSAYILAN : PKF_JITTER, 200, 750 - (int)(v * 19 * 6), c, s);
      acik += y.acik;
      if (y.bilinmiyor > bilinmiyor) bilinmiyor = y.bilinmiyor;
      if (y.eksik > eksik) eksik = y.eksik;
    }
    printf("  %.1f m/sn %s: sahte yankıyla en çok %d mm eksik, %d çevrim bilinmiyor\n", v, k ? "dönüşümlü" : "uzun", eksik * 2, bilinmiyor);
    CHECK_EQ(acik, 0);
    CHECK_EQ(bilinmiyor, 0);
    CHECK(eksik <= 50);
  }
  // Boş yolda tek sahte yankı (yakın ya da uzak): çıkış hep "yol açık"
  for (int s = 30; s <= 740; s += 71) for (int c = 6; c < 14; c++) for (int k = 0; k < 2; k++) {
    const Yaklasma y = yaklas(0.5, k ? VARSAYILAN : PKF_JITTER, 0, 750, c, s, false);
    CHECK_EQ(y.acik, y.n);
  }
  // Duran engel, dönüşümlü kip: 8 cm (yalnız kısa darbe görür), 30 cm (ikisi de), 45 cm ve 1,2 m; kalkınca silinir
  const int YER[] = {40, 150, 225, 600};
  for (int yer : YER) {
    ParkDriver p;
    p.begin(N_F);
    p.command(PM_ON, 0x0F, 150, 0, VARSAYILAN);
    uint8_t yuk[8];
    int kisa = 0, atim = 0;
    for (uint32_t ms = 1; ms < 2000; ms++) {
      const uint8_t m = p.tick(ms, true);
      const bool var = ms < 1200, k = p.shortPulse();
      if (m & 1) { atim++; kisa += k; }
      for (uint8_t c = 0; c < PARK_CH; c++) if (m & (1u << c))
        p.onEcho(c, c == 0 && var && (k ? yer <= 250 : yer >= 120) ? (uint32_t)(yer * 40000 / 3434.0 + 0.5) : 0, 700);
      if (!p.popDist(yuk)) continue;
      if (ms > 500 && ms < 1200) CHECK(p.dist(0) >= yer - 1 && p.dist(0) <= yer + 1);
      if (ms > 1700) CHECK_EQ(p.dist(0), PD_NONE);
    }
    CHECK(yer > PARK_NEAR_WATCH ? kisa * 4 <= atim + 4 : kisa * 4 > atim + 4);   // uzakta engel: dört çevrimde bir kısa darbe
  }
}

static void testPanels() {
  printf("panel kontakları\n");
  // Arka tampon sol paneli (K_RL: R1, R2) takılı değil: arıza değil. Kanallar 1019, C kodu yok, bilgi kodu B-067
  parkReset();
  Zone r(N_R);
  uint32_t now = 0;
  r.begin(0);
  r.setTemp(0, 300);
  run(r, now, 100, true);
  pair(r, now);
  CHECK_EQ(panelParkMask(N_R, 0x1F), 0x0F);
  CHECK_EQ(panelParkMask(N_R, 0x1F & ~0x08), 0x0C);
  CHECK_EQ(panelParkMask(N_M, 0x0F & ~0x04), 0x03);
  r.setPanels(0x1F & ~0x08, 0x18);                         // varlık pini yalnız K_RL / K_RR'de
  park_ring[0] = park_ring[1] = 0;                         // sökülü paneldeki sensörler doğal olarak yanıt vermez
  std::vector<CanFrame> out;
  run(r, now, 1500, true, 7, PS_RUN, &out);
  CHECK_EQ(r.park().dist(0), PD_ABSENT);
  CHECK_EQ(r.park().dist(1), PD_ABSENT);
  CHECK_EQ(r.park().dist(2), PD_NONE);
  CHECK(!hasDtc(r, dtcPark(N_R, 0)));
  CHECK(!hasDtc(r, dtcPark(N_R, 1)));
  CHECK(hasDtc(r, dtcPanel(2)));
  CHECK_EQ(dtcPanel(2), dtc('B', 67));
  bool stat = false;
  for (const CanFrame& f : out) {
    if (f.id == ID_PANEL_STAT + N_R) { stat = true; CHECK_EQ(f.d[0], 0x17); CHECK_EQ(f.d[1], 0x18); }
    if (f.id == ID_PARK_STAT + N_R) CHECK_EQ(f.d[7], 0x0C);
    if (f.id == ID_DTC_EVT + N_R && rd16(f.d) == dtcPanel(2)) CHECK_EQ((f.d[2] >> 2) & 3, SEV_INFO);
  }
  CHECK(stat);
  CHECK_EQ(r.lockMask(), 0);                               // sürüşü kilitlemez
  // Panel takılınca kod kalkar, sensörler ölçmeye döner
  park_ring[0] = park_ring[1] = 700;
  r.setPanels(0x1F, 0x18);
  run(r, now, 2000, true);
  CHECK(!hasDtc(r, dtcPanel(2)));
  CHECK_EQ(r.park().dist(0), PD_NONE);
  // Varlık pini olmayan kontak "takılı" sayılır (eski davranış: yanıt yoksa arıza)
  r.setPanels(0x00, 0x00);
  CHECK_EQ(r.panelsMissing(), 0);
  park_ring[3] = 0;
  run(r, now, 2500, true);
  CHECK(hasDtc(r, dtcPark(N_R, 3)));
}

static void testKit() {
  printf("kit tanıma pedleri\n");
  Zone r(N_R);
  uint32_t now = 0;
  r.begin(0);
  r.setTemp(0, 300);
  run(r, now, 100, true);
  pair(r, now);
  // Verilen uç okumasıyla süre kadar yürütür (çizim 50 ms'de bir okur); son PANEL_STAT'ın 3. baytını döndürür (yoksa -1)
  auto oku = [&](uint8_t bits, bool known, uint32_t ms) {
    int son = -1;
    for (uint32_t bitis = now + ms; now < bitis;) {
      r.setKit(bits, known);
      std::vector<CanFrame> out;
      run(r, now, now + 50, true, 7, PS_RUN, &out);
      for (const CanFrame& f : out) if (f.id == ID_PANEL_STAT + N_R) { CHECK_EQ(f.len, 3); son = f.d[2]; }
    }
    return son;
  };
  // Ped yok (hazır kart): kit bildirilmez
  CHECK_EQ(oku(0, false, 1500), 0);
  CHECK(!r.kitKnown());
  // Pedler var, anahtar açık: karar süresi dolmadan "okundu" denmez, dolunca "kit yok"
  r.setKit(0, true);
  run(r, now, now + 200, true);
  CHECK(!r.kitKnown());
  CHECK_EQ(oku(0, true, 1500), KITF_OKUNDU | KIT_YOK);
  // Panel takılırken anahtarlar sırayla kapanır: ara durum (yalnız A) karar süresinden kısa sürerse kabul edilmez
  oku(1, true, 200);
  CHECK_EQ(r.kit(), KIT_YOK);
  CHECK_EQ(oku(3, true, 1500), KITF_OKUNDU | KIT_GIZLILIK);
  // Titreyen kontak (her okumada değişir) eski değeri bozmaz
  for (int i = 0; i < 40; i++) oku(i & 1 ? 3 : 2, true, 50);
  CHECK_EQ(r.kit(), KIT_GIZLILIK);
  // Tek anahtar: A = Güç, B = Hız. Gizlilikte bir tel koparsa kit küçülür (sensörler paneli engel görür: güvenli taraf)
  CHECK_EQ(oku(1, true, 1500), KITF_OKUNDU | KIT_GUC);
  CHECK_EQ(oku(2, true, 1500), KITF_OKUNDU | KIT_HIZ);
  // Değişiklik saniyelik yayını beklemez: karar anından sonraki ilk adımda bildirilir
  uint32_t t0 = now;
  int son = -1;
  while (son != (KITF_OKUNDU | KIT_YOK) && now < t0 + 2000) son = oku(0, true, 50);
  CHECK(now - t0 <= KIT_KARAR_MS + 150);
  CHECK_EQ(r.lockMask(), 0);                               // kit sürüşü kilitlemez, arıza kodu da üretmez
  CHECK(!hasDtc(r, dtcPanel(2)));
  // Öbür kartlar 3. baytı hep 0 yollar
  Zone f(N_F);
  uint32_t nf = 0;
  f.begin(0);
  std::vector<CanFrame> out;
  run(f, nf, 1500, true, 7, PS_RUN, &out);
  bool stat = false;
  for (const CanFrame& c : out) if (c.id == ID_PANEL_STAT + N_F) { stat = true; CHECK_EQ(c.d[2], 0); }
  CHECK(stat);
}

static void testRing() {
  printf("şarj portu halkası\n");
  uint8_t px[3 * RING_PX];
  renderRing(CR_OFF, 0, px);
  for (int i = 0; i < 3 * RING_PX; i++) CHECK_EQ(px[i], 0);
  renderRing(CR_DOOR, 0, px);                              // beyaz: kapak açık, fiş yok
  CHECK(px[0] > 60 && px[1] > 60 && px[2] > 60);
  renderRing(CR_CONNECTED, 0, px);                         // mavi
  CHECK(px[2] > 200 && px[0] == 0 && px[1] < px[2]);
  renderRing(CR_FULL, 0, px);                              // sabit yeşil
  CHECK(px[1] > 150 && px[0] == 0 && px[2] < px[1]);
  uint8_t a[3 * RING_PX], b[3 * RING_PX];
  renderRing(CR_FULL, 700, a);
  CHECK(!memcmp(px, a, sizeof a));
  renderRing(CR_CHARGING, 0, a);                           // yeşil nabız: 2 sn periyot
  renderRing(CR_CHARGING, 1000, b);
  CHECK(a[1] < 50 && b[1] > 200 && a[0] == 0 && b[0] == 0);
  renderRing(CR_FAULT, 0, px);                             // amber
  CHECK(px[0] == 255 && px[1] > 60 && px[1] < 160 && px[2] == 0);
  for (int i = 1; i < RING_PX; i++) CHECK(!memcmp(px, px + 3 * i, 3));
  // Durumlar renge bakmadan da ayrılır: yanan piksel sayısı ve zamanla değişmesi her durumda başkadır
  auto yanan = [](uint8_t st, uint32_t t) { uint8_t q[3 * RING_PX]; int n = 0; renderRing(st, t, q); for (int i = 0; i < RING_PX; i++) n += q[3 * i] + q[3 * i + 1] + q[3 * i + 2] > 60; return n; };
  CHECK_EQ(yanan(CR_DOOR, 0), RING_PX / 2);
  renderRing(CR_DOOR, 0, px);
  CHECK(px[3] > 0 && px[3 * (RING_PX - 1)] == 0);          // yan yana yarım halka
  CHECK_EQ(yanan(CR_CONNECTED, 0), RING_PX / 2);
  renderRing(CR_CONNECTED, 0, px);
  CHECK(px[2] > 0 && px[5] == 0 && px[8] > 0);             // bir yanık bir sönük
  CHECK_EQ(yanan(CR_FULL, 0), RING_PX);
  CHECK_EQ(yanan(CR_FULL, 700), RING_PX);
  CHECK_EQ(yanan(CR_FAULT, 0), RING_PX);
  CHECK_EQ(yanan(CR_FAULT, 700), 0);
  // Kart: Pi'nin yazdığı durum 3 sn ömürlü; Pi yazmazsa kapak açıkken beyaz
  parkReset();
  Zone r(N_R);
  uint32_t now = 0;
  r.begin(0);
  r.setTemp(0, 300);
  run(r, now, 100, true);
  pair(r, now);
  run(r, now, 300, true);
  CHECK_EQ(r.ringState(), CR_OFF);
  r.setInput(IN_CHARGE_DOOR, true, now);
  run(r, now, 500, true);
  CHECK_EQ(r.ringState(), CR_DOOR);
  CHECK(r.ringDirty());
  CHECK(r.ringPixels()[0] > 60);
  r.onCan(fr(ID_OUTPUT_CMD + N_R, {OUT_CHG_RING, CR_CHARGING, 3000 & 0xFF, 3000 >> 8}), now);
  run(r, now, 1500, true);
  CHECK_EQ(r.ringState(), CR_CHARGING);
  CHECK(r.ringPixels()[1] > 0 && r.ringPixels()[0] == 0);
  run(r, now, 4000, true);                                 // yenilenmedi: kartın kendi kararına döner
  CHECK_EQ(r.ringState(), CR_DOOR);
  r.onCan(fr(ID_OUTPUT_CMD + N_R, {OUT_CHG_RING, CR_FULL, 3000 & 0xFF, 3000 >> 8}), now);
  run(r, now, 4200, true);
  CHECK_EQ(r.ringState(), CR_FULL);
  // Halka 288 piksellik sıranın dışında: bölge piksel sayısı ve harita özeti değişmedi
  CHECK_EQ(r.pixelCount(), 90);
  CHECK_EQ(Zone(N_F).ringState(), CR_OFF);
  // Halka stop bandı zincirinin sonunda (50…57): Pi'nin 238…287 aralığı ve öbür çıkışlar aynı kalır
  int toplam = 0;
  for (uint8_t z = N_F; z <= N_R; z++)
    for (uint8_t p = 0; p < MAX_PORTS; p++) {
      CHECK_EQ(chainPixels(z, p), portPixels(z, p) + (z == N_R && p == 0 ? RING_PX : 0));
      toplam += chainPixels(z, p);
    }
  CHECK_EQ(toplam, TOTAL_PX + RING_PX);
  uint8_t bolge[3 * MAX_ZONE_PX], halka[3 * RING_PX], duz[3 * MAX_ZONE_PX], zincir[3 * MAX_ZONE_PX];
  for (int i = 0; i < 3 * MAX_ZONE_PX; i++) bolge[i] = (uint8_t)(i * 7 + 1);
  for (uint8_t p = 0; p < MAX_PORTS; p++) {
    memset(zincir, 0xEE, sizeof zincir);
    memset(halka, 0x5A, sizeof halka);
    int n = fillPort(N_R, p, bolge, duz);
    CHECK_EQ(fillChain(N_R, p, bolge, halka, zincir), chainPixels(N_R, p));
    CHECK(!memcmp(duz, zincir, 3 * n));                    // stop ve yüzgeç pikselleri bayt bayt aynı yerde
    for (int i = 3 * n; i < 3 * MAX_ZONE_PX; i++) CHECK_EQ(zincir[i], i < 3 * chainPixels(N_R, p) ? 0x5A : 0xEE);      // taşma yok
  }
  // Halkanın içeriği stop piksellerini hiçbir durumda değiştirmez; stop kapalıyken halka yanar
  uint8_t kapali[3 * MAX_ZONE_PX] = {0};
  for (uint8_t st = 0; st < CR_COUNT; st++) {
    renderRing(st, 700, halka);
    CHECK_EQ(fillChain(N_R, 0, bolge, halka, zincir), 58);
    CHECK(!memcmp(zincir, bolge, 3 * 50));
    CHECK(!memcmp(zincir + 3 * 50, halka, sizeof halka));
    CHECK_EQ(fillChain(N_R, 0, kapali, halka, zincir), 58);
    for (int i = 0; i < 3 * 50; i++) CHECK_EQ(zincir[i], 0);
    CHECK(!memcmp(zincir + 3 * 50, halka, sizeof halka));
    int ak = 0;                                            // kanal başına 20 mA: en parlak halka durumu PTC'nin (0,5 A) yarısının altında
    for (int i = 0; i < 3 * RING_PX; i++) ak += halka[i];
    CHECK(ak * 20 / 255 < 250);
  }
  CHECK(chainPixels(N_R, 0) < chainPixels(N_F, 0));        // en uzun zincir hâlâ ön kart (70): FastLED.show() süresi değişmedi
}

static bool aktif(const Zone& z, uint16_t kod) {
  for (int i = 0; i < DtcStore::N; i++) if (z.dtcs().entries()[i].code == kod && (z.dtcs().entries()[i].status & DTC_ACTIVE)) return true;
  return false;
}

// Başlangıç sürümü: kapak pimleri boş (yukarı çekili → "açık" okunur), SHT40 yok, bölge kartlarında servo yok
static void testOptions() {
  printf("opsiyonlar\n");
  for (uint8_t node = N_F; node <= N_R; node++) {
    Zone z(node);
    uint32_t now = 0;
    z.begin(0);
    z.setTemp(0, 300);
    for (uint8_t id = 1; id < IN_COUNT; id++) z.setInput(id, true, 0);
    z.setTemp(2, 600);
    std::vector<CanFrame> out;
    run(z, now, 100, true, 7, PS_RUN, &out);
    pair(z, now, 7, 0);
    for (int c = 0; c < MAX_SERVOS; c++) z.onCan(fr(ID_SERVO_CMD + node, {c, 1000 & 0xFF, 1000 >> 8, 0}), now);
    run(z, now, 2500, true, 7, PS_RUN, &out);
    for (int c = 0; c < MAX_SERVOS; c++) z.onCan(fr(ID_SERVO_CMD + node, {c, 1000 & 0xFF, 1000 >> 8, 0}), now);
    run(z, now, now + 100, true, 7, PS_RUN, &out);
    CHECK_EQ(z.state(), ZS_RUN);
    CHECK_EQ(z.lockMask(), 0);
    CHECK(!z.dtcs().anyActive());
    CHECK_EQ(z.servoCount(), 0);
    for (uint8_t c = 0; c < MAX_SERVOS; c++) { CHECK_EQ(z.servoUs(c), 0); CHECK_EQ(z.servo(c).target(), 0); }
    CHECK_EQ(z.ringState(), CR_OFF);
    for (const CanFrame& f : out) {
      CHECK(idBase(f.id) != ID_INPUT_EVT && idBase(f.id) != ID_SERVO_STATE);
      if (idBase(f.id) == ID_THERMAL) CHECK_EQ((int16_t)rd16(f.d + 2), TEMP_NONE);
    }
    // Aynı kart, opsiyonlar açılınca girişleri görür; kapanınca kilit ve etkin kod gider
    pair(z, now, 7, OPT_HEPSI);
    z.setTemp(2, 300);
    for (uint8_t id = 1; id < IN_COUNT; id++) z.setInput(id, true, now);   // kart pimleri 2 ms'de bir okur
    run(z, now, now + 300, true);
    CHECK_EQ(z.lockMask(), node == N_F ? LK_NOSE_HOOD : node == N_M ? LK_BODY_HOOD : 0);
    CHECK(z.dtcs().anyActive());
    CHECK_EQ(z.servoCount(), node == N_F ? 1 : node == N_M ? 0 : 4);
    if (node == N_M) CHECK(aktif(z, DTC_WET_L) && aktif(z, DTC_WET_R));
    pair(z, now, 7, 0);
    run(z, now, now + 300, true);
    CHECK_EQ(z.lockMask(), 0);
    CHECK(!z.dtcs().anyActive());
  }
  // Tek opsiyon: yalnız onun kanalı çalışır
  Zone r(N_R);
  uint32_t t = 0;
  r.begin(0);
  r.setTemp(0, 300);
  run(r, t, 100, true);
  pair(r, t, 7, OPT_HAVA_FRENI);
  run(r, t, 300, true);
  for (int c = 0; c < MAX_SERVOS; c++) r.onCan(fr(ID_SERVO_CMD + N_R, {c, 1000 & 0xFF, 1000 >> 8, 0}), t);
  std::vector<CanFrame> out;
  run(r, t, 2000, true, 7, PS_RUN, &out);
  CHECK_EQ(r.servo(0).pos(), 1000);
  CHECK_EQ(r.servoUs(1), 0);
  int bildirim = 0;
  for (const CanFrame& f : out) if (idBase(f.id) == ID_SERVO_STATE) { bildirim++; CHECK_EQ(f.d[0], 0); }
  CHECK(bildirim >= 2);
}

// Düşme sensörü: PARK_DIST'in 5. yuvası. Opsiyon kapalı: ölçülmedi; açık ama sensör susuyor: arıza; yankı yok: boşluk
static void testDusme() {
  printf("düşme sensörü\n");
  for (uint8_t node = N_F; node <= N_R; node++) {
    Zone z(node);
    uint32_t now = 0;
    z.begin(0);
    z.setTemp(0, 300);
    run(z, now, 100, true);
    auto yuva = [&](uint32_t sure, int32_t mm, bool olc) {
      std::vector<CanFrame> out;
      for (uint32_t son = now + sure; now < son;) { if (olc) z.setDusme(mm, now); run(z, now, now + 20, true, 7, PS_RUN, &out); }
      uint16_t d[PARK_SLOTS] = {0, 0, 0, 0, 9999, 9999};
      for (const CanFrame& f : out) if (f.id == ID_PARK_DIST + node) parkUnpack(f.d, d);
      CHECK_EQ(d[5], PD_SKIP);
      return d[4];
    };
    pair(z, now, 7, 0);
    CHECK_EQ(yuva(200, 70, true), PD_SKIP);                  // opsiyon kapalı
    z.onCan(fr(ID_PAIR + node, {PROTO_MAJOR, PROTO_MINOR, 7, 0, 0, OPT2_DUSME}), now);
    const bool var = node != N_M;
    CHECK_EQ(z.dusmeOn(), var);
    CHECK_EQ(yuva(200, 70, true), var ? 35 : PD_SKIP);
    CHECK_EQ(yuva(200, 170, true), var ? 85 : PD_SKIP);
    CHECK_EQ(yuva(200, -1, true), var ? PD_NONE : PD_SKIP);
    CHECK_EQ(yuva(400, 0, false), var ? PD_FAULT : PD_SKIP);  // sensör sustu: eski değer yaşamaz
    pair(z, now, 7, 0);                                       // 5 baytlık PAIR: opsiyon kapanır
    CHECK(!z.dusmeOn());
  }
}

// Aşağı bakan sensörün sürücüsü (vl53.h), sahte yongayla: yalnız sıra ve hata yolları sınanır, gerçek yonga değil
struct Vl53Yonga {
  uint8_t r[256] = {};
  bool var = true, donuk = false;
  uint8_t durum = 11;
  uint16_t mm = 70;
  uint32_t t = 0, bas = 0, kurulus = 0;
  bool olcuyor = false, banka = false;
  Vl53Yonga() { r[0xC0] = 0xEE; r[0x91] = 0x3C; r[0x84] = 0x11; }
  bool yaz8(uint8_t a, uint8_t reg, uint8_t v) {
    if (!var || a != 0x29) return false;
    if (reg == 0xFF) banka = v == 1;
    if (reg == 0x91) { CHECK(banka); CHECK_EQ(v, 0x3C); }             // okunan değer olduğu gibi geri yazılır
    if (reg == 0x88) kurulus++;
    if (reg == 0x00 && v == 1 && !banka) { olcuyor = true; bas = t; }
    if (reg == 0x0B) r[0x13] = 0;
    r[reg] = v;
    return true;
  }
  bool oku8(uint8_t a, uint8_t reg, uint8_t& v) {
    if (!var || a != 0x29) return false;
    if (reg == 0x13 && olcuyor && !donuk && t - bas >= 33) { olcuyor = false; r[0x13] = 4; r[0x14] = (uint8_t)(durum << 3); r[0x1E] = (uint8_t)(mm >> 8); r[0x1F] = (uint8_t)mm; }
    v = r[reg];
    return true;
  }
  bool oku16(uint8_t a, uint8_t reg, uint16_t& v) { if (!var || a != 0x29) return false; v = (uint16_t)((r[reg] << 8) | r[reg + 1]); return true; }
};
static void testVl53() {
  printf("aşağı bakan sensörün sürücüsü\n");
  Vl53 s;
  Vl53Yonga y;
  int32_t son = -99;
  auto yuru = [&](uint32_t ms) { int n = 0; for (uint32_t b = y.t + ms; y.t < b; y.t += 5) { int32_t mm = 0; if (s.tik(y.t, y, mm)) { n++; son = mm; } } return n; };
  int n = yuru(1000);
  CHECK(n >= 20 && n <= 32);                                          // ≈ 40 ms'de bir: kartın 150 ms'lik eskime sınırının çok altında
  CHECK_EQ(son, 70);
  CHECK_EQ(y.kurulus, 1u);
  y.mm = 340; yuru(100); CHECK_EQ(son, 340);
  y.durum = 4; yuru(100); CHECK_EQ(son, -1);                          // zayıf yankı: boşluk sayılır
  y.durum = 11; y.mm = 8191; yuru(100); CHECK_EQ(son, -1);            // menzil dışı
  y.mm = 0; yuru(100); CHECK_EQ(son, -1);
  y.mm = 70; yuru(100); CHECK_EQ(son, 70);
  y.var = false; CHECK_EQ(yuru(2000), 0); CHECK(!s.calisiyor());      // hat koptu: değer verilmez
  y.var = true; CHECK(yuru(1000) > 5); CHECK_EQ(son, 70); CHECK(y.kurulus >= 2);
  y.donuk = true; yuru(50); CHECK_EQ(yuru(400), 0); y.donuk = false;  // cevap verip ölçmeyen yonga: baştan kurulur
  CHECK(yuru(1500) > 5);
  Vl53 b; Vl53Yonga z; z.r[0xC0] = 0x12; int32_t mm = 0;              // o adreste başka bir yonga
  for (z.t = 0; z.t < 2000; z.t += 5) CHECK(!b.tik(z.t, z, mm));
  CHECK_EQ(z.kurulus, 0u);
}

static void testCerceve() {
  printf("köprü çerçevesi\n");
  uint8_t in[KP_MAX], out[KP_KABLO];
  uint32_t rnd = 1;
  PaketOku o;
  int ok = 0, tur = 0;
  for (int n = 0; n <= KP_MAX; n += n < 8 ? 1 : 29)
    for (int tip = 0; tip < 3; tip++) {                    // hep sıfır, sıfırsız, karışık
      for (int i = 0; i < n; i++) { rnd = rnd * 1103515245u + 12345u; in[i] = tip == 0 ? 0 : tip == 1 ? 0x55 : (uint8_t)((rnd >> 16) & 3 ? rnd >> 20 : 0); }
      int k = paketYaz(KP_NAV, in, n, out);
      CHECK(k > 0 && k <= KP_KABLO);
      for (int i = 0; i < k - 1; i++) CHECK(out[i] != 0);
      CHECK_EQ(out[k - 1], 0);
      for (int i = 0; i < k; i++) if (o.feed(out[i])) { ok++; CHECK_EQ(o.tip(), KP_NAV); CHECK_EQ(o.boy(), n); CHECK(!memcmp(o.yuk(), in, (size_t)n)); }
      tur++;
    }
  CHECK_EQ(ok, tur);
  CHECK_EQ(o.bozuk(), 0);
  // Tek bit bozulması yakalanır, ardından gelen sağlam paket okunur; taşan ve yarım paket akışı kilitlemez
  for (int i = 0; i < 40; i++) in[i] = (uint8_t)(i * 7);
  int k = paketYaz(KP_CAN, in, 40, out);
  for (int i = 0; i < k - 1; i++) {
    uint8_t b[KP_KABLO];
    memcpy(b, out, sizeof b);
    b[i] ^= 0x10;
    bool gecti = false;
    for (int j = 0; j < k; j++) gecti |= o.feed(b[j]);
    CHECK(!gecti);
    int iyi = 0;
    for (int j = 0; j < k; j++) iyi += o.feed(out[j]);
    CHECK_EQ(iyi, 1);
  }
  for (int i = 0; i < 1000; i++) CHECK(!o.feed(7));
  CHECK(!o.feed(0));
  int iyi = 0;
  for (int j = 0; j < k; j++) iyi += o.feed(out[j]);
  CHECK_EQ(iyi, 1);
}

static void testSurus() {
  printf("sürüş bekçisi\n");
  Surus s;
  uint32_t t = 0;
  auto kos = [&](uint32_t ms, int gaz, bool canli = true, bool fis = false) {   // gaz < 0: Pi susuyor
    for (uint32_t son = t + ms; t < son;) { t += 20; if (gaz >= 0) s.komut(1, 1, 1600, (uint16_t)gaz, 1500, t); s.step(t, canli, fis); }
  };
  s.step(0, true, false);
  CHECK(!s.acik());
  CHECK_EQ(s.gazUs(), 0);
  kos(3000, 1800);                                         // kart basılı gazla açıldı: nötr görülmeden gaz yok
  CHECK_EQ(s.durum(), SD_NOTR);
  CHECK_EQ(s.gazUs(), 1500);
  CHECK_EQ(s.direksiyonUs(), 1600);
  kos(2900, 1500);
  CHECK_EQ(s.durum(), SD_NOTR);
  kos(200, 1500);
  CHECK_EQ(s.durum(), SD_ACIK);
  kos(100, 1800);
  CHECK_EQ(s.gazUs(), 1800);
  kos(280, -1);
  CHECK_EQ(s.gazUs(), 1800);
  kos(40, -1);                                             // 300 ms: nötr
  CHECK_EQ(s.gazUs(), 1500);
  CHECK(s.acik());
  kos(20, 1700);                                           // kısa kesinti: sürer
  CHECK_EQ(s.gazUs(), 1700);
  kos(620, -1);                                            // 600 ms: DRIVE_EN kapalı, darbe yok
  CHECK(!s.acik());
  CHECK_EQ(s.gazUs(), 0);
  kos(500, 1800);                                          // Pi döndü: yeniden nötr ister
  CHECK_EQ(s.gazUs(), 1500);
  kos(3100, 1500);
  CHECK_EQ(s.durum(), SD_ACIK);
  kos(20, 1800, true, true);                               // şarj fişi
  CHECK(!s.acik());
  kos(3100, 1500);
  kos(20, 1800, false);                                    // bölge RUN değil (Pi sustu, acil durdurma)
  CHECK(!s.acik());
  kos(3100, 1500);
  s.komut(9, 1, 1500, 9000, 1500, t);                       // sınır dışı komut yok sayılır
  CHECK_EQ(s.gazUs(), 1500);
  s.komut(9, 0, 1500, 1500, 1500, t);                       // izin biti yok
  s.step(t, true, false);
  CHECK(!s.acik());
  // Şarj vetosu
  SarjVeto v;
  const uint16_t iyi[3] = {4000, 4000, 4000}, kotu[3] = {4000, 4260, 4000};
  CHECK(!v.update(true, 250, iyi));
  CHECK(v.update(true, 451, iyi));
  CHECK(v.update(true, 440, iyi));
  CHECK(!v.update(true, 425, iyi));
  CHECK(v.update(true, -5, iyi));
  CHECK(v.update(true, 10, iyi));
  CHECK(!v.update(true, 25, iyi));
  CHECK(v.update(true, TEMP_NONE, iyi));
  CHECK(v.update(true, 250, kotu));
  CHECK(v.update(true, 250, iyi));                          // aşırı gerilim fiş çekilene kadar tutulur
  CHECK(!v.update(false, 250, iyi));
  CHECK(!v.update(true, 250, iyi));
}

static void testKopru() {
  printf("köprü yönlendirmesi\n");
  Zone z(N_M);
  z.begin(0);
  Kopru k(z);
  k.piden(fr(ID_LED_DATA + N_M, {0, 1, 2}), 1);             // orta bölgenin LED yükü CAN'a çıkmaz
  CHECK(!k.canBas());
  k.piden(fr(ID_LED_DATA + N_F, {0, 1, 2}), 1);
  k.piden(fr(ID_LED_SYNC, {1}), 1);
  k.piden(fr(ID_SERVO_CMD + N_R, {0, 1, 2, 3}), 1);
  std::vector<uint16_t> sira;
  while (k.canBas()) { sira.push_back(k.canBas()->id); k.canGitti(2); }
  CHECK_EQ(sira.size(), 3);
  if (sira.size() == 3) { CHECK_EQ(sira[0], ID_SERVO_CMD + N_R); CHECK_EQ(sira[1], ID_LED_DATA + N_F); CHECK_EQ(sira[2], ID_LED_SYNC); }
  k.piden(fr(ID_ESTOP, {0, 0}), 3);                         // acil durdurma hem burada hem CAN'da
  z.step(5);
  CHECK_EQ(z.state(), ZS_ESTOP);
  CHECK(k.canBas() && k.canBas()->id == ID_ESTOP);
  for (int i = 0; i < 400; i++) k.piden(fr(ID_LED_DATA + N_R, {i, 0}), 6);
  CHECK_EQ(k.dusen(), 400 - 319);                           // dolunca yeni kare düşer; LED özeti (CRC) tutmaz, anahtar kare istenir
}

// ESC açma: ortam benzetimi. Düğmeye en az 200 ms basılırsa ESC 400 ms sonra açılır (tepki = false: hiç açılmaz).
struct EscMasa {
  EscAc e;
  uint32_t t = 0, bas_ms = 0, acilis = 0, en_uzun = 0;
  int basis = 0;
  bool tepki = true, acik = false, esc_p = true, var = true, izin = true, darbe = true, fis = false, onceki = false;
  void yurut(uint32_t ms) {
    for (uint32_t son = t + ms; t < son;) {
      t += 5;
      if (t % 25 == 0) e.giris(var, (uint8_t)((esc_p ? TG_ESC_P : 0) | (acik ? TG_ESC_ACIK : 0) | TG_6V), t);
      e.step(t, izin, darbe, fis, false);
      if (e.bas()) { if (!onceki) { basis++; bas_ms = 0; } bas_ms += 5; if (bas_ms > en_uzun) en_uzun = bas_ms; }
      if (onceki && !e.bas() && bas_ms >= 200 && tepki) acilis = t + 400;
      onceki = e.bas();
      if (acilis && t >= acilis) { acik = true; acilis = 0; }
      if (!esc_p) { acik = false; acilis = 0; }
    }
  }
};
static void testEscAc() {
  {  // GÜÇ KARTI yok: basılmaz, gaz engellenmez
    EscMasa m; m.var = false; m.yurut(5000);
    CHECK_EQ(m.e.durum(), ED_OKUNMUYOR); CHECK(m.e.hazir()); CHECK_EQ(m.basis, 0);
  }
  {  // olağan yol: 1 sn otur, 0,3 sn bas, açıldı
    EscMasa m; m.yurut(900);
    CHECK_EQ(m.basis, 0); CHECK(!m.e.hazir());
    m.yurut(2500);
    CHECK_EQ(m.basis, 1); CHECK_EQ(m.e.durum(), ED_ACIK); CHECK(m.e.hazir()); CHECK(m.en_uzun <= 305); CHECK(m.en_uzun >= 290);
    m.yurut(20000); CHECK_EQ(m.basis, 1);                    // açıkken bir daha basılmaz
    m.acik = false; m.yurut(20000);                          // kendi kapandı: kendiliğinden açılmaz
    CHECK_EQ(m.e.durum(), ED_KAPANDI); CHECK(!m.e.hazir()); CHECK_EQ(m.basis, 1);
    m.e.step(m.t, true, true, false, true); m.yurut(3000);   // Pi "yeniden dene"
    CHECK_EQ(m.basis, 2); CHECK_EQ(m.e.durum(), ED_ACIK);
    m.esc_p = false; m.yurut(100); CHECK_EQ(m.e.durum(), ED_ELEKTRIK_YOK);
    m.esc_p = true; m.yurut(3000); CHECK_EQ(m.basis, 3); CHECK_EQ(m.e.durum(), ED_ACIK);
  }
  {  // elektrik gelince kendiliğinden açılan ESC: hiç basılmaz
    EscMasa m; m.acik = true; m.yurut(8000);
    CHECK_EQ(m.basis, 0); CHECK_EQ(m.e.durum(), ED_ACIK);
  }
  {  // açılmıyor: 3 deneme, sonra durur; yeniden dene 3 hak daha verir
    EscMasa m; m.tepki = false; m.yurut(60000);
    CHECK_EQ(m.basis, ESC_DENEME); CHECK_EQ(m.e.durum(), ED_HATA); CHECK_EQ(m.e.deneme(), ESC_DENEME); CHECK(!m.e.hazir());
    m.e.step(m.t, true, true, false, true); m.yurut(60000);
    CHECK_EQ(m.basis, 2 * ESC_DENEME);
  }
  {  // koşul yokken basılmaz; basarken bozulursa röle hemen bırakılır
    EscMasa m; m.izin = false; m.yurut(5000); CHECK_EQ(m.basis, 0);
    m.izin = true; m.darbe = false; m.yurut(5000); CHECK_EQ(m.basis, 0);
    m.darbe = true; m.fis = true; m.yurut(5000); CHECK_EQ(m.basis, 0);
    m.fis = false; m.yurut(100); CHECK(m.e.bas());
    m.fis = true; m.yurut(5); CHECK(!m.e.bas()); CHECK_EQ(m.e.deneme(), 0);
  }
  {  // I2C kısa süre susarsa durum korunur, uzun susarsa röle bırakılır
    EscMasa m; m.yurut(3500); CHECK_EQ(m.e.durum(), ED_ACIK);
    m.var = false; m.yurut(400); CHECK_EQ(m.e.durum(), ED_ACIK);
    m.yurut(300); CHECK_EQ(m.e.durum(), ED_OKUNMUYOR); CHECK(!m.e.bas());
  }
  {  // bekçi: ESC hazır değilken gaz nötr, açılınca 3 sn daha nötr ister
    Surus s;
    uint32_t t = 0;
    auto y = [&](uint32_t ms, uint16_t gaz, bool hazir) {
      for (uint32_t son = t + ms; t < son;) { t += 5; if (t % 20 == 0) s.komut(1, SB_IZIN | SB_ESC_AC, 1500, gaz, 1500, t); s.step(t, true, false, hazir); }
    };
    y(5000, 1500, false); CHECK_EQ(s.durum(), SD_NOTR);
    y(2500, 1500, true); CHECK_EQ(s.durum(), SD_NOTR);
    y(700, 1500, true); CHECK_EQ(s.durum(), SD_ACIK);
    y(100, 1700, true); CHECK_EQ(s.gazUs(), 1700);
    y(5, 1700, false); CHECK_EQ(s.gazUs(), 1500);            // ESC kapandı
    y(5000, 1700, true); CHECK_EQ(s.durum(), SD_NOTR);       // basılı gazla yeniden açılmaz
    CHECK(s.bayrak(SB_ESC_AC)); CHECK(!s.bayrak(SB_ESC_DENE));
  }
  {  // çıkış yazmacı: P1 hep açık, P5 yalnız basarken, P0 yalnız veto varken
    AnaKart k;
    k.begin(0, 1);
    CHECK_EQ(k.tcaCikis(), 0x02);
  }
}

// Teldeki sensörün taklidi: yanıtını teldeki kenarlara çevirir. saat: sensörün iç saati (1000 = tam)
static void parkSoyle(std::vector<uint32_t>& k, uint32_t t0, const ParkYanit& y, uint32_t saat = 1000, uint32_t boz = 0) {
  const uint32_t v = parkYanitKur(y) ^ boz;
  uint32_t t = (uint32_t)parkYanitUs(y.kisa) * 1000;
  k.push_back(t0 + t / saat);
  for (int i = PARK_BIT - 1; i >= 0; i--) { t += ((v >> i) & 1 ? PARK_BIT1_US : PARK_BIT0_US) * 1000u; k.push_back(t0 + t / saat); }
}
static ParkSonuc parkDinle(std::vector<uint32_t> k, bool kisa, uint8_t adres, uint8_t& sayac, ParkYanit& y, uint32_t t0 = 1000, bool yuksek = true) {
  std::sort(k.begin(), k.end());
  ParkHat h;
  h.cagrildi(t0, kisa);
  uint32_t onceki = 0;
  for (uint32_t t : k) { if (t - onceki >= 4 || !onceki) h.kenar(t); onceki = t; }      // 4 µs'den yakın iki düşüş telde tek görünür
  return h.coz(yuksek, adres, sayac, y);
}
static void testParkTel() {
  printf("park sensörü: ortak tel\n");
  ParkYanit y;
  // Bir teldeki iki kanal hiçbir dilimde birlikte çağrılmaz; adresleri ayrıdır
  for (uint8_t zn : {(uint8_t)N_F, (uint8_t)N_R}) for (uint8_t s = 0; s < PARK_SLICES; s++) {
    const uint8_t m = parkSliceMask(zn, s);
    CHECK((m & 0x03) != 0x03); CHECK((m & 0x0C) != 0x0C);
  }
  // Çağrı + en geç yanıt bir dilime sığar (dilim kaydırması ortalamadayken)
  CHECK(500u + PARK_CAGRI_US[0][1] + parkSonUs(false) < 12500u);
  // Geçerli yanıt: iki adres, iki darbe, sensör saati ± %2
  for (uint8_t adres = 0; adres < 2; adres++) for (int kisa = 0; kisa < 2; kisa++) for (uint32_t saat : {980u, 1000u, 1020u})
    for (uint32_t yanki : {0u, 400u, 2910u}) {
      std::vector<uint32_t> k;
      uint8_t sayac = 0xFF;
      parkSoyle(k, 1000, {adres, kisa == 1, 2, 700, yanki * saat / 1000}, saat);
      CHECK_EQ(parkDinle(k, kisa == 1, adres, sayac, y), PS_TAMAM);
      CHECK_EQ(y.cinlama_us, 700); CHECK_EQ(sayac, 2);
      const int f = (int)y.yanki_us - (int)yanki;
      CHECK(yanki ? f >= -12 && f <= 12 : y.yanki_us == 0);
    }
  { std::vector<uint32_t> k; uint8_t s = 0xFF;                                        // sınırlar: uzun çınlama, en uzak yankı, çınlamayan zar
    parkSoyle(k, 1000, {0, false, 0, 9000, 9400}); CHECK_EQ(parkDinle(k, false, 0, s, y), PS_TAMAM); CHECK_EQ(y.cinlama_us, 2540); CHECK_EQ(y.yanki_us, 9400);
    k.clear(); parkSoyle(k, 1000, {0, false, 1, 0, 0}); CHECK_EQ(parkDinle(k, false, 0, s, y), PS_TAMAM); CHECK_EQ(y.cinlama_us, 0); }
  // Yanıt yok; tel düşükte kalmış
  { uint8_t s = 0xFF; CHECK_EQ(parkDinle({}, false, 0, s, y), PS_YOK); CHECK_EQ(parkDinle({}, false, 0, s, y, 1000, false), PS_BOZUK); }
  // Yanlış sensör, yanlış darbe türü, geç yanıt, yarım yanıt, fazla kenar, yanıt bitince bırakılmayan tel
  { std::vector<uint32_t> k; uint8_t s = 0xFF; parkSoyle(k, 1000, {1, false, 0, 700, 2900});
    CHECK_EQ(parkDinle(k, false, 0, s, y), PS_BOZUK); CHECK_EQ(s, 0xFF);
    CHECK_EQ(parkDinle(k, false, 1, s, y, 1000, false), PS_BOZUK);
    std::vector<uint32_t> yarim(k.begin(), k.end() - 3); CHECK_EQ(parkDinle(yarim, false, 1, s, y), PS_BOZUK);
    std::vector<uint32_t> fazla = k; fazla.push_back(k.back() + 30); CHECK_EQ(parkDinle(fazla, false, 1, s, y), PS_BOZUK);
    std::vector<uint32_t> gec; parkSoyle(gec, 1400, {1, false, 0, 700, 2900}); CHECK_EQ(parkDinle(gec, false, 1, s, y), PS_BOZUK);
    std::vector<uint32_t> tur; parkSoyle(tur, 1000, {1, true, 0, 700, 2900}); CHECK(parkDinle(tur, false, 1, s, y) != PS_TAMAM);
    CHECK_EQ(parkDinle(k, false, 1, s, y), PS_TAMAM); CHECK_EQ(s, 0);
    CHECK_EQ(parkDinle(k, false, 1, s, y), PS_BOZUK); }                               // aynı ölçümü yineleyen sensör
  // Dinleme sırasındaki parazit yanıtı bozmaz
  { std::vector<uint32_t> k = {1300, 4000, 7000}; uint8_t s = 0xFF; parkSoyle(k, 1000, {0, false, 3, 700, 2900}); CHECK_EQ(parkDinle(k, false, 0, s, y), PS_TAMAM); }
  // Her tek ve çift bit hatası yakalanır
  for (int i = 0; i < PARK_BIT; i++) for (int j = i; j < PARK_BIT; j++) {
    std::vector<uint32_t> k; uint8_t s = 0xFF;
    parkSoyle(k, 1000, {0, false, 1, 700, 2900}, 1000, 1u << i | 1u << j);
    CHECK_EQ(parkDinle(k, false, 0, s, y), PS_BOZUK);
  }
  // İki sensör birden konuşur: hangi ölçümlerle, hangi kaymayla olursa olsun yanlış mesafe çıkmaz
  int cakisma = 0;
  for (uint32_t kay = 0; kay <= 120; kay += 3) for (uint32_t e = 500; e < 9400; e += 470) {
    std::vector<uint32_t> k; uint8_t s = 0xFF;
    parkSoyle(k, 1000, {0, false, 1, 700, 2900}); parkSoyle(k, 1000 + kay, {1, false, 2, 900, e});
    if (parkDinle(k, false, 0, s, y) == PS_TAMAM && (y.yanki_us < 2888 || y.yanki_us > 2912)) CHECK(false);
    cakisma++;
  }
  CHECK(cakisma > 500);
  // Kayıp yanıt: o çevrim "bilinmiyor", eski mesafe yaşatılmaz; dönünce tek yankıyla "yol açık" denmez
  { ParkDriver p; p.begin(N_F); p.command(PM_ON, 0x0F, 150, 0, 0);
    uint8_t yuk[8]; int cevrim = 0; std::vector<uint16_t> f1, f2;
    for (uint32_t ms = 1; ms < 900; ms++) {
      const uint8_t m = p.tick(ms, true);
      for (uint8_t c = 0; c < PARK_CH; c++) if (m & (1u << c)) {
        const bool kayip = c == 0 && (cevrim == 8 || cevrim == 12 || cevrim == 13);
        if (kayip) p.onYok(c, cevrim == 12); else p.onEcho(c, c < 2 ? 2915 : 0, 700);
      }
      if (p.popDist(yuk)) { f1.push_back(p.dist(0)); f2.push_back(p.dist(1)); cevrim++; }
    }
    CHECK(f1.size() > 20);
    CHECK_EQ(f1[8], 250); CHECK_EQ(f1[9], PD_SKIP); CHECK_EQ(f1[10], 250);      // çevrim bitince aynı tur yeni dilimi de çağırır: kayıp bir sonraki çevrimde görünür
    CHECK_EQ(f1[13], PD_SKIP); CHECK_EQ(f1[14], PD_SKIP); CHECK_EQ(f1[15], PD_SKIP); CHECK_EQ(f1[16], 250);
    for (size_t i = 2; i < f2.size(); i++) CHECK_EQ(f2[i], 250);                      // aynı teldeki öbür sensör etkilenmez
    for (uint16_t d : f1) CHECK(d != PD_NONE && d != PD_YOK);
    p.stat(yuk); CHECK_EQ(yuk[6], 4);                                                   // bozuk yanıt 1 + tek başına kalan yankı 3 (iki kanalın ilki, kayıptan sonraki ilk)
     CHECK_EQ(p.faultMask(), 0);
    // Durup yeniden başlayan ölçüm, durmadan önceki engeli hatırlamaz
    p.tick(900, false); CHECK_EQ(p.dist(1), PD_SKIP);
    for (uint32_t ms = 5000; ms < 5120; ms++) { const uint8_t m = p.tick(ms, true); for (uint8_t c = 0; c < PARK_CH; c++) if (m & (1u << c)) p.onEcho(c, 0, 700); if (p.popDist(yuk)) CHECK(p.dist(1) != 250); }
    // Telde yanıt beklenirken yeni çağrı yok
    p.setMesgul(true); for (uint32_t ms = 5120; ms < 5200; ms++) CHECK_EQ(p.tick(ms, true), 0);
    p.setMesgul(false); p.tick(5200, true); p.popDist(yuk);
    for (uint8_t c = 0; c < PARK_CH; c++) CHECK(p.dist(c) > PD_MAX); }
  // Kart gecikir, sensörler hiç çağrılmaz: değer bir çevrim kalır, ikincide "bilinmiyor" olur. Uzun gecikmede ya da çağrılıp susan sensörde hiç kalmaz
  { ParkDriver p; p.begin(N_F); p.command(PM_ON, 0x0F, 150, 0, 0); uint8_t yuk[8];
    auto cagir = [&](uint32_t dilim, bool yanit) { const uint8_t m = p.tick((dilim * 125 + 9) / 10 + 1, true);
      for (uint8_t c = 0; c < PARK_CH; c++) if (m & (1u << c)) { if (yanit) p.onEcho(c, 2915, 700); else p.onYok(c, false); } p.popDist(yuk); };
    uint32_t n = 0; for (; n < 18; n++) cagir(n, true);
    cagir(n, true); for (uint8_t c = 0; c < PARK_CH; c++) CHECK_EQ(p.dist(c), 250);
    cagir(21, true); for (uint8_t c = 0; c < PARK_CH; c++) CHECK_EQ(p.dist(c), 250);                 // 19 ve 20 atlandı: bir çevrim kalır
    cagir(24, true); CHECK_EQ(p.dist(0), 250); CHECK_EQ(p.dist(3), 250); CHECK_EQ(p.dist(1), PD_SKIP); CHECK_EQ(p.dist(2), PD_SKIP);      // 22 ve 23 de atlandı
    for (n = 25; n < 40; n++) cagir(n, true); for (uint8_t c = 0; c < PARK_CH; c++) CHECK_EQ(p.dist(c), 250);
    cagir(39 + 15, true); for (uint8_t c = 1; c < 3; c++) CHECK_EQ(p.dist(c), PD_SKIP);              // beş çevrimlik gecikme
    for (n = 55; n < 72; n++) cagir(n, true); for (n = 72; n < 76; n++) cagir(n, false);
    for (uint8_t c = 0; c < PARK_CH; c++) CHECK_EQ(p.dist(c), PD_SKIP); }                              // çağrıldı, yanıt gelmedi: hemen
  // LED yazma pencereleri: yanıtla ve sonraki çağrıyla çakışmaz
  CHECK(parkIsikUygun(true, 100, false)); CHECK(!parkIsikUygun(true, 5000, false)); CHECK(!parkIsikUygun(true, 100, true));
  CHECK(parkIsikUygun(false, 5000, true)); CHECK(!parkIsikUygun(false, 11000, false)); CHECK(parkIsikUygun(false, 15000, false)); CHECK(!parkIsikUygun(false, 22000, false));
  CHECK(parkIsikUygun(false, 40000, false));
}

static void testIr() {
  IrDarbe d[IR_DARBE];
  irKare(0x31, d);
  uint32_t v = 0, sure = 0;
  for (int i = 0; i < 32; i++) if (d[1 + i].kapali_us > 1000) v |= 1u << i;
  for (const IrDarbe& x : d) sure += x.acik_us + x.kapali_us;
  CHECK_EQ(v & 0xFF, IR_ADRES); CHECK_EQ((v >> 8) & 0xFF, 0xFF ^ IR_ADRES);
  CHECK_EQ((v >> 16) & 0xFF, 0x31); CHECK_EQ(v >> 24, 0xFF ^ 0x31);
  CHECK_EQ(d[0].acik_us, 9000); CHECK_EQ(d[33].kapali_us, 0);
  CHECK(sure < IR_ARA_MS * 1000);
}

static void testTani() {
  CHECK_EQ(taniSayi(DTC_CAN_ERR), 1); CHECK_EQ(taniSayi(DTC_PROTO), 2); CHECK_EQ(taniSayi(DTC_PI_SILENT), 3);
  CHECK_EQ(taniSayi(dtcCrit(2)), 4); CHECK_EQ(taniSayi(dtcFan(0)), 4); CHECK_EQ(taniSayi(dtcSensor(0)), 5);
  CHECK_EQ(taniSayi(dtcPark(N_R, 3)), 5); CHECK_EQ(taniSayi(dtcPark(N_F, 0)), 5);
  CHECK_EQ(taniSayi(DTC_NOSE_HOOD), 0); CHECK_EQ(taniSayi(DTC_REAR_HATCH), 0);
  DtcStore s;
  s.set(DTC_NOSE_HOOD, SEV_WARN, 0, 0); CHECK_EQ(taniSayi(s), 0);
  s.set(dtcSensor(0), SEV_WARN, 0, 0); s.set(DTC_PI_SILENT, SEV_CRIT, 0, 0); CHECK_EQ(taniSayi(s), 3);     // en küçük sayı
  s.clear(DTC_PI_SILENT); CHECK_EQ(taniSayi(s), 5);                                                        // yalnız etkinler
  // Açılış denemesi, sonra bir turda tam sayı kadar yanma
  for (uint8_t n = 0; n <= 5; n++) {
    Tani t;
    t.begin(1000); t.step(1000, n, false); CHECK(t.ariza()); t.step(1499, n, false); CHECK(t.ariza());
    int kenar = 0; bool son = true;
    const uint32_t tur = n * Tani::ADIM_MS + Tani::ARA_MS;
    for (uint32_t k = 1500; k < 1500 + tur; k++) { t.step(k, n, false); if (t.ariza() && (!son || k == 1500)) kenar++; son = t.ariza(); }
    CHECK_EQ(kenar, n);
  }
  // Tur ortasında değişen sayı o turu bozmaz
  { Tani t; t.begin(0); t.step(0, 3, false); int kenar = 0; bool son = false;
    for (uint32_t k = 500; k < 3200; k++) { t.step(k, k < 700 ? 3 : 1, false); if (t.ariza() && !son) kenar++; son = t.ariza(); }
    CHECK_EQ(kenar, 3); }
  // Veri: tek çerçeve 40 ms; sürekli trafikte kırpar; susunca söner; karartmada ikisi de sönük
  { Tani t; t.begin(0); t.kare(); t.step(1000, 0, false); CHECK(t.veri()); t.step(1039, 0, false); CHECK(t.veri()); t.step(1040, 0, false); CHECK(!t.veri());
    t.step(5000, 0, false); CHECK(!t.veri());
    int yanik = 0; for (uint32_t k = 6000; k < 6800; k++) { t.kare(); t.step(k, 0, false); yanik += t.veri(); }
    CHECK_EQ(yanik, 400);
    t.kare(); t.step(7000, 2, true); CHECK(!t.veri() && !t.ariza()); }
}

// Sade ışık çıkışı: tek kartlı araç
struct SadeMasa {
  Zone z;
  uint32_t t = 0, hb = 0;
  uint8_t durum = PS_RUN;
  bool pi = true, komut = true;
  CanFrame stat = {};
  uint16_t ozellik = 0;
  int d[5] = {0, 0, 0, 0, 0};
  explicit SadeMasa(bool ac = true) : z(N_M) { if (ac) z.enableSade(); z.setParkVar(false); z.setTemp(0, 300); z.begin(0); }
  void ayar(int takili, int pwm, int a = 0, int b = 0, int c = 0, int e = 0, int g = 0) { z.onCan(fr(ID_ISIK_CFG | N_M, {takili, pwm, a, b, c, e, g}), t); }
  void esle() { z.onCan(piHb(0, durum, 0, 9, t), t); z.onCan(fr(ID_PAIR | N_M, {PROTO_MAJOR, PROTO_MINOR, 9, 0, 0}), t); }
  void yurut(uint32_t ms) {
    for (uint32_t son = t + ms; t < son; t += 5) {
      if (pi && t - hb >= 100) { hb = t; z.onCan(piHb(1, durum, 0, 9, t), t); if (komut) z.onCan(fr(ID_ISIK_CMD | N_M, {d[0], d[1], d[2], d[3], d[4]}), t); }
      z.step(t);
      CanFrame f;
      while (z.popTx(f)) { if (idBase(f.id) == ID_ISIK_STAT) stat = f; if (idBase(f.id) == ID_CAPS) ozellik = rd16(f.d + 6); }
    }
  }
  int g(int k) const { return z.sade().gorev((uint8_t)k); }
  int pin(int k) const { return z.sade().pin((uint8_t)k); }
};
static void testSade() {
  // Pin listesi: açılış, USB, konsol, CAN ve sürüş uçları kapalı; varsayılanlar listede ve birbirinden farklı
  for (int p : {0, 3, 45, 46, 19, 20, 43, 44, 1, 2, 4, 5, 6, 12, 14, 15, 17, 18, 26, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 47, 48}) CHECK(!sadePin((uint8_t)p));
  for (int k = 0; k < SK_N; k++) { CHECK(sadePin(SADE_VARSAYILAN[k])); for (int j = 0; j < k; j++) CHECK(SADE_VARSAYILAN[k] != SADE_VARSAYILAN[j]); }
  { // Bizim araç: açılmayan kart ayarı ve komutu duymaz, özelliği bildirmez
    SadeMasa m(false); m.ayar(31, 31); m.yurut(600); m.esle(); m.d[0] = 255; m.yurut(2000);
    for (int k = 0; k < SK_N; k++) { CHECK_EQ(m.pin(k), -1); CHECK_EQ(m.g(k), 0); }
    CHECK_EQ(m.stat.len, 0); CHECK(m.ozellik); CHECK(!(m.ozellik & FT_SADE_ISIK)); }
  { // Ayar gelmeden çıkış yok; ayarla yalnız istenen kanallar takılır
    SadeMasa m; m.yurut(1200); CHECK(m.ozellik & FT_SADE_ISIK); CHECK_EQ(m.stat.d[0], 0); CHECK_EQ(rd16(m.stat.d + 3), 0);
    m.esle(); m.yurut(500); for (int k = 0; k < SK_N; k++) CHECK_EQ(m.pin(k), -1);
    m.ayar(0x03, 0x01); m.yurut(20); CHECK_EQ(m.stat.d[0], 3); CHECK_EQ(m.stat.d[1], 3); CHECK_EQ(m.stat.d[2], SH_YOK); CHECK(rd16(m.stat.d + 3) != 0);
    CHECK_EQ(m.pin(SK_FAR), 7); CHECK_EQ(m.pin(SK_FREN), 8); CHECK_EQ(m.pin(SK_SOL), -1);
    m.d[0] = 100; m.d[1] = 63; m.d[2] = 255; m.yurut(200);
    CHECK_EQ(m.g(SK_FAR), 100); CHECK_EQ(m.g(SK_FREN), 0); CHECK_EQ(m.g(SK_SOL), 0);       // kısılan aynen; aç-kapa eşiğin altında sönük; takılı olmayan hep 0
    m.d[1] = 64; m.yurut(200); CHECK_EQ(m.g(SK_FREN), 255); }
  { // Yasak ve çift pin: o kanal takılmaz, ötekiler çalışır
    SadeMasa m; m.esle(); m.ayar(31, 31, 47, 9, 9, 21, 0); m.yurut(20);
    CHECK_EQ(m.stat.d[0], 0x1A); CHECK_EQ(m.stat.d[1], 31); CHECK_EQ(m.stat.d[2], SH_CIFT);
    CHECK_EQ(m.pin(SK_FAR), -1); CHECK_EQ(m.pin(SK_FREN), 9); CHECK_EQ(m.pin(SK_SOL), -1); CHECK_EQ(m.pin(SK_SAG), 21); CHECK_EQ(m.pin(SK_GERI), 16);
    m.ayar(1, 1, 19); m.yurut(20); CHECK_EQ(m.stat.d[0], 0); CHECK_EQ(m.stat.d[2], SH_PIN);
    m.ayar(1, 1, 0); m.yurut(20); CHECK_EQ(m.stat.d[0], 1); CHECK_EQ(m.pin(SK_FREN), -1); }
  { // Pi susar: 600 ms sonra park deseni; dönünce komut
    SadeMasa m; m.esle(); m.ayar(31, 0x03); m.d[0] = 200; m.yurut(1000); CHECK_EQ(m.z.state(), ZS_RUN); CHECK_EQ(m.g(SK_FAR), 200); CHECK_EQ(m.g(SK_SOL), 0);
    m.pi = false; m.yurut(500); CHECK_EQ(m.g(SK_FAR), 200); m.yurut(200); CHECK_EQ(m.z.state(), ZS_SAFE);
    int sol = 0, fark = 0;
    for (int i = 0; i < 400; i++) { m.yurut(5); CHECK_EQ(m.g(SK_FAR), 38); CHECK_EQ(m.g(SK_FREN), 64); CHECK_EQ(m.g(SK_GERI), 0); sol += m.g(SK_SOL) == 255; fark += m.g(SK_SOL) != m.g(SK_SAG); }
    CHECK_EQ(sol, 200); CHECK_EQ(fark, 0);
    m.pi = true; m.yurut(300); CHECK_EQ(m.g(SK_FAR), 200); CHECK_EQ(m.g(SK_FREN), 0); }
  { // Kalp atışı sürüyor ama ışık komutu kesildi: aynı güvenli desen. Çalışmaya girişte ilk komut için 600 ms tanınır
    SadeMasa m; m.komut = false; m.ayar(31, 31); m.esle(); m.yurut(500); CHECK_EQ(m.z.state(), ZS_RUN); CHECK_EQ(m.g(SK_FREN), 0); m.yurut(200); CHECK_EQ(m.g(SK_FREN), 64);
    m.komut = true; m.d[1] = 25; m.yurut(200); CHECK_EQ(m.g(SK_FREN), 25); m.komut = false; m.yurut(800); CHECK_EQ(m.z.state(), ZS_RUN); CHECK_EQ(m.g(SK_FREN), 64); }
  { // Aç-kapa stop: güvenli desende tam yanar, far (38) sönük kalır
    SadeMasa m; m.ayar(31, 0); m.esle(); m.yurut(200); m.pi = false; m.yurut(900); CHECK_EQ(m.g(SK_FREN), 255); CHECK_EQ(m.g(SK_FAR), 0); }
  { // Acil durdurma: stop ve dörtlüler 2 Hz; karartma: hepsi sönük; eşleşmeden önce aç-kapa kanallar sönük
    SadeMasa m; m.ayar(31, 1); m.yurut(1000); CHECK_EQ(m.z.state(), ZS_WAIT); CHECK(m.g(SK_FAR) > 0 && m.g(SK_FAR) <= 16); CHECK_EQ(m.g(SK_FREN), 0); CHECK_EQ(m.g(SK_SOL), 0);
    m.esle(); m.yurut(100); m.z.onCan(fr(ID_ESTOP, {1}), m.t); int kenar = 0, son = -1;
    for (int i = 0; i < 400; i++) { m.yurut(5); if (son == 0 && m.g(SK_FREN) == 255) kenar++; son = m.g(SK_FREN); CHECK_EQ(m.g(SK_FREN), m.g(SK_SOL)); }
    CHECK_EQ(kenar, 4);
    SadeMasa k; k.ayar(31, 31); k.esle(); k.d[0] = 255; k.yurut(300); CHECK_EQ(k.g(0), 255);
    k.z.onCan(fr(ID_MODE_CMD, {MC_BLACKOUT, 0}), k.t); k.pi = false; k.yurut(20); for (int i = 0; i < SK_N; i++) CHECK_EQ(k.g(i), 0); }
  { // Servis: sinyaller nabız; deneme takılı kanalları sırayla, birer birer yakar
    SadeMasa m; m.durum = PS_SERVICE; m.ayar(0x15, 0); m.esle(); m.yurut(100); CHECK_EQ(m.z.state(), ZS_SERVICE);
    m.z.onCan(fr(ID_LED_FX | N_M, {FX_TEST, 0, 0, 0, 10, 0}), m.t);
    bool gordu[SK_N] = {};
    for (int i = 0; i < 380; i++) { m.yurut(5); int yanan = 0; for (int k = 0; k < SK_N; k++) if (m.g(k)) { yanan++; gordu[k] = true; } CHECK_EQ(yanan, 1); }
    CHECK(gordu[0] && gordu[2] && gordu[4] && !gordu[1] && !gordu[3]);
    m.z.onCan(fr(ID_LED_FX | N_M, {FX_OFF, 0, 0, 0, 10, 0}), m.t); m.yurut(20); CHECK_EQ(m.g(SK_FAR), 0); }
  { // Hiç kanalsız deneme bölme hatası vermez
    SadeMasa m; m.durum = PS_SERVICE; m.esle(); m.z.onCan(fr(ID_LED_FX | N_M, {FX_TEST, 0, 0, 0, 10, 0}), m.t); m.yurut(100); CHECK_EQ(m.g(0), 0); }
}

// Beyin kartı (UART): açılış yazısı ve gürültü paket sayılmaz, hat susarsa gaz nötr, kart sıfırlanınca "yeni açıldım" der
struct HatMasa {
  AnaKart k;
  PaketOku oku;
  uint32_t t;
  uint8_t bayrak = 0, seq = 0, dd = 0, sb = SB_IZIN;
  uint16_t dir = 1500;
  int durum_n = 0;
  explicit HatMasa(bool uart, uint32_t t0 = 0) : t(t0) { if (uart) { k.uartHat(); k.zone.enableSade(); } k.zone.setTemp(0, 300); k.begin(t0, 1); }
  void ver(const uint8_t* p, int n) { for (int i = 0; i < n; i++) k.usbBayt(p[i], t); }
  void yaz(const char* s) { ver((const uint8_t*)s, (int)strlen(s)); }
  void paket(uint8_t tip, const uint8_t* y, int n, int parca = 0) {
    uint8_t p[KP_KABLO];
    int b = paketYaz(tip, y, n, p);
    if (parca) { ver(p, parca); t += 5; adim(); ver(p + parca, b - parca); } else ver(p, b);
  }
  void surus(uint16_t gaz, int parca = 0) { uint8_t y[8] = {seq++, sb, 0, 0, 0, 0, 0, 0}; wr16(y + 2, dir); wr16(y + 4, gaz); wr16(y + 6, 1500); paket(KP_SURUS, y, 8, parca); }
  void kalp() {
    uint8_t y[20];
    int n = kareYaz(piHb(seq, PS_RUN, PF_ARMED, 7, t), y);
    paket(KP_CAN, y, n + kareYaz(fr(ID_PAIR | N_M, {PROTO_MAJOR, PROTO_MINOR, 7, 0, 0}), y + n));
  }
  void adim() {
    k.step(t);
    uint8_t b[256];
    while (int n = k.usbOku(b, sizeof b)) for (int i = 0; i < n; i++) if (oku.feed(b[i]) && oku.tip() == KP_DURUM) { bayrak = oku.yuk()[11]; dd = oku.yuk()[15]; durum_n++; }
    while (k.kopru.canBas()) k.kopru.canGitti(t);
  }
  void yurut(uint32_t ms, uint16_t gaz, bool pi = true, const char* gurultu = nullptr, int parca = 0) {
    for (uint32_t son = t + ms; t < son; t += 5) {
      if (gurultu && t % 50 == 0) { yaz(gurultu); uint8_t z = 0; ver(&z, 1); }
      if (pi && t % 100 == 0) kalp();
      if (pi && t % 20 == 0) surus(gaz, parca);
      adim();
    }
  }
};
static void testBeyinHat() {
  const char* ROM = "ESP-ROM:esp32s3-20210327\r\nBuild:Mar 27 2021\r\nrst:0x1 (POWERON),boot:0x8 (SPI_FAST_FLASH_BOOT)\r\nentry 0x403c98d0\r\n";
  { // Açılış yazısı ilk paketle birleşirse yalnız o paket gider; sonra sürüş her zamanki gibi 3 sn nötr ister
    HatMasa m(true); m.yaz(ROM); m.kalp(); CHECK_EQ(m.k.surus.durum(), SD_KAPALI);
    m.yurut(3600, 1500); CHECK_EQ(m.k.surus.durum(), SD_ACIK); m.yurut(100, 1700); CHECK_EQ(m.k.surus.gazUs(), 1700);
    // Hat koptu: 300 ms sonra nötr, 600 ms sonra çıkış kapalı, lambalar güvenli duruma
    m.yurut(280, 1700, false); CHECK_EQ(m.k.surus.gazUs(), 1700); m.yurut(40, 1700, false); CHECK_EQ(m.k.surus.gazUs(), 1500); CHECK(m.k.surus.acik());
    m.yurut(320, 1700, false); CHECK(!m.k.surus.acik()); m.yurut(100, 1700, false); CHECK_EQ(m.k.zone.state(), ZS_SAFE);
    // Hat geri geldi ama gaz basılı: açılmaz
    m.yurut(4000, 1700); CHECK_EQ(m.k.surus.durum(), SD_NOTR); CHECK_EQ(m.k.surus.gazUs(), 1500);
    m.yurut(3600, 1500); CHECK_EQ(m.k.surus.durum(), SD_ACIK); }
  { // Paketler arasındaki gürültü ve ikiye bölünen paketler sürüşü bozmaz, bozuk sayacı artar
    HatMasa m(true); m.yurut(3700, 1500, true, "\x7f~brownout\xff"); CHECK_EQ(m.k.surus.durum(), SD_ACIK);
    for (int parca = 1; parca < 13; parca++) { m.yurut(200, (uint16_t)(1500 + 10 * parca), true, nullptr, parca); CHECK_EQ(m.k.surus.gazUs(), 1500 + 10 * parca); } }
  { // Yalnız gürültü: 200.000 bayt rastgele veri hiçbir zaman sürüşü açmaz (CRC'yi rastlantıyla geçen de sürüş paketi biçiminde olmalı)
    HatMasa m(true); uint32_t x = 12345;
    for (int i = 0; i < 200000; i++) { x = x * 1103515245u + 12345u; uint8_t b = (uint8_t)(x >> 16); m.ver(&b, 1); if (i % 460 == 0) { m.t += 5; m.adim(); } }
    CHECK_EQ(m.k.surus.durum(), SD_KAPALI); CHECK(!m.k.surus.acik()); }
  { // "Yeni açıldım": ilk saniyede 5 paket, sonra yok; kapanış bayrağıyla karışmaz; USB'li kartta hiç yok
    HatMasa m(true, 70000); m.yurut(900, 1500); CHECK_EQ(m.bayrak, 2); CHECK(m.durum_n >= 4); m.yurut(400, 1500); CHECK_EQ(m.bayrak, 0);
    // Kapanış isteği: sürüş çıkışı açıkken reddedilir (4), Pi susup çıkış kapanınca kabul edilir (1)
    uint8_t y[3] = {0xB7, 0x4D, 30}; m.paket(KP_KAPAT, y, 3); m.yurut(300, 1500); CHECK_EQ(m.bayrak, 4);
    m.yurut(700, 1500, false); m.paket(KP_KAPAT, y, 3); m.yurut(300, 1500, false); CHECK_EQ(m.bayrak, 1);
    HatMasa u(false); for (int i = 0; i < 20; i++) { u.yurut(100, 1500); CHECK_EQ(u.bayrak, 0); } }
}

// --- Direksiyon akımı, kapanış, kaçak, I2C --------------------------------------
static const DirAyar DIR_AYAR = {true, 6800, 1000, 160, 300, 120};
static void koruma(HatMasa& m, uint8_t b) {
  uint8_t y[15] = {b};
  wr16(y + 1, 6800); wr16(y + 3, 1000); wr16(y + 5, 160); wr16(y + 7, 300); wr16(y + 9, 120); wr16(y + 11, 5000); wr16(y + 13, 4000);
  m.paket(KP_KORUMA, y, 15);
}
// ms boyunca yürür: servo akımı 25 ms'de bir, teker (aralik > 0 ise) aralik ms'de bir darbe
// Acil durdurma düğmesi: tutma, yeniden açma komutu, ESC gücünün gerçekten kesildiğinin sınanması (acil.h)
static void testAcil() {
  printf("acil durdurma düğmesi\n");
  auto guc = [](HatMasa& m, uint32_t ms, uint8_t g, int8_t bec, uint16_t gaz = 1500) { for (uint32_t son = m.t + ms; m.t < son;) { m.k.gucGiris(true, g, m.t, bec); m.yurut(5, gaz); } };
  { // Basınca 25 ms içinde kapanır; bırakmak açmaz, Pi izin vermeyi sürdürse de; önce izinsiz paket, sonra yeni izin ister
    HatMasa m(false); m.yurut(3700, 1500); m.yurut(100, 1700); CHECK_EQ(m.k.surus.gazUs(), 1700);
    m.k.acilDugme(true); m.yurut(30, 1700); CHECK(!m.k.surus.acik()); CHECK_EQ(m.k.gazUs(), 0); CHECK_EQ(m.bayrak & 112, 48);
    m.sb = 0; m.yurut(200, 1500); m.sb = SB_IZIN; m.yurut(200, 1500); CHECK(!m.k.surus.acik());                   // basılıyken komut sayılmaz
    m.k.acilDugme(false); m.yurut(5000, 1500); CHECK(!m.k.surus.acik()); CHECK_EQ(m.bayrak & 112, 32);
    m.sb = 0; m.yurut(100, 1500); CHECK_EQ(m.bayrak & 112, 0); CHECK(!m.k.surus.acik());
    m.sb = SB_IZIN; m.yurut(2900, 1500); CHECK_EQ(m.k.surus.durum(), SD_NOTR); m.yurut(300, 1500); CHECK_EQ(m.k.surus.durum(), SD_ACIK); }
  { // 15 ms'lik sıçrama tutmaz (donanım da kendi süzgecinden geçirir); açılışta basılı düğme hiç açtırmaz
    HatMasa m(false); m.yurut(3700, 1500); m.k.acilDugme(true); m.yurut(15, 1500); m.k.acilDugme(false); m.yurut(300, 1500); CHECK_EQ(m.k.surus.durum(), SD_ACIK);
    HatMasa n(false); n.k.acilDugme(true); n.yurut(9000, 1500); CHECK(!n.k.surus.acik()); }
  { // Darbe giderken ESC gücü kesildi (düğmenin bir kontağı yapışmış ya da GÜÇ KARTI kesti): geri gelse de kendiliğinden açılmaz
    HatMasa m(false); guc(m, 5000, TG_ESC_P, 1); CHECK_EQ(m.k.surus.durum(), SD_ACIK);
    guc(m, 80, 0, 0); guc(m, 50, TG_ESC_P, 1); CHECK(m.k.surus.acik());
    guc(m, 130, 0, 0); CHECK(!m.k.surus.acik()); guc(m, 4000, TG_ESC_P, 1); CHECK(!m.k.surus.acik()); CHECK_EQ(m.bayrak & 112, 32);
    m.sb = 0; guc(m, 100, 0, 0); m.sb = SB_IZIN; guc(m, 5000, TG_ESC_P, 1); CHECK_EQ(m.k.surus.durum(), SD_ACIK); }
  { // Sürüş kapalıyken gücün düşmesi olağandır; GÜÇ KARTI okunamıyorsa karar verilmez
    HatMasa m(false); guc(m, 5000, TG_ESC_P, 1); m.sb = 0; guc(m, 500, 0, 0); CHECK_EQ(m.bayrak & 112, 0);
    m.sb = SB_IZIN; guc(m, 5000, TG_ESC_P, 1); m.yurut(5000, 1500); CHECK(m.k.surus.acik()); }
  { // Darbe yokken ESC 5 sn daha güçlüyse kesme çalışmıyor; güç gerçekten gidince arıza biter. ESC kapalıysa (yalnız kapasitör dolu) uyarmaz
    HatMasa m(false); guc(m, 5000, TG_ESC_P, 1); m.sb = 0; guc(m, 4800, TG_ESC_P, 1); CHECK_EQ(m.bayrak & 64, 0); guc(m, 500, TG_ESC_P, 1); CHECK_EQ(m.bayrak & 64, 64);
    guc(m, 300, 0, 0); CHECK_EQ(m.bayrak & 64, 0); guc(m, 20000, TG_ESC_P, 0); CHECK_EQ(m.bayrak & 64, 0); }
}

struct DirMasa : HatMasa {
  bool var = true;
  int ma = 4;
  uint32_t aralik = 0, hall = 0, son = 0;
  DirMasa() : HatMasa(false) {}
  void git(uint32_t ms, uint16_t gaz, bool pi = true) {
    for (uint32_t bit = t + ms; t < bit;) {
      if (t % 25 == 0) k.servoAkim(var, (int16_t)(ma * 4), t);
      if (aralik && t - son >= aralik) { son = t; hall++; }
      const HallHam h = {hall, aralik * 1000u, (t - son) * 1000u};
      const ImuHam i = {false, {0, 0, 0, 0, 0, 0}};
      if (t % 10 == 0) k.nav(i, h);
      yurut(5, gaz, pi);
    }
  }
};
static void testDireksiyon() {
  printf("direksiyon servosu akımı\n");
  { // Duran sağlam servo 2-4 mA çeker (yonganın sıfır hatası ± 2 mA): saatlerce dursa da arıza değil
    DirMasa m; koruma(m, 1); m.git(3700, 1500); CHECK_EQ(m.dd, DD_IZLIYOR);
    for (int ma = -2; ma <= 6; ma++) { m.ma = ma; m.git(5000, 1600); }
    CHECK_EQ(m.dd, DD_IZLIYOR); CHECK_EQ(m.k.gazUs(), 1600); }
  { // Fiş çıkık: iki orta boy adım, ya da tek büyük adım; akım hep 4 mA
    DirMasa m; koruma(m, 1); m.git(3700, 1500); m.dir = 1640; m.git(400, 1600); CHECK_EQ(m.dd, DD_IZLIYOR);
    m.dir = 1500; m.git(400, 1600); CHECK_EQ(m.dd, DD_YANITSIZ); CHECK(m.k.surus.acik()); CHECK_EQ(m.k.gazUs(), 1500);
    // Yalnız fren geçer; direksiyon darbesi sürer (servo yarım arızalıysa işe yarar)
    m.sb = SB_IZIN | SB_FREN; m.git(100, 1300); CHECK_EQ(m.k.gazUs(), 1300); m.sb = SB_IZIN; m.git(100, 1300); CHECK_EQ(m.k.gazUs(), 1500);
    // Teker dönerken ya da gaz basılıyken silinmez; dururken silinir
    m.aralik = 50; m.git(300, 1500); koruma(m, 3); m.git(100, 1500); CHECK_EQ(m.dd, DD_YANITSIZ);
    m.aralik = 0; m.git(1200, 1700); koruma(m, 3); m.git(100, 1700); CHECK_EQ(m.dd, DD_YANITSIZ);
    m.git(100, 1500); koruma(m, 3); m.git(100, 1500); CHECK_EQ(m.dd, DD_IZLIYOR);
    m.git(600, 1500); m.dir = 1780; m.git(500, 1500); CHECK_EQ(m.dd, DD_YANITSIZ); }
  { // Sağlam servo: her adımda akım görülür; araya giren tek cevapsız adım birikmez
    DirMasa m; koruma(m, 1); m.git(3700, 1500);
    for (int i = 0; i < 40; i++) {
      m.dir = m.dir == 1500 ? 1640 : 1500;
      m.ma = i % 2 ? 4 : 350; m.git(60, 1600); m.ma = 4; m.git(500, 1600);
      CHECK(!m.k.dir.ariza());
    }
    CHECK_EQ(m.dd, DD_SAGLAM); }
  { // Komut geri dönerse ya da küçük kalırsa soru sayılmaz; yavaş dönüş adım değildir
    DirMasa m; koruma(m, 1); m.git(3700, 1500);
    for (int i = 0; i < 20; i++) { m.dir = 1640; m.git(80, 1600); m.dir = 1500; m.git(600, 1600); }
    for (int i = 0; i < 20; i++) { m.dir = i % 2 ? 1500 : 1600; m.git(400, 1600); }
    for (uint16_t d = 1500; d < 1900; d = (uint16_t)(d + 10)) { m.dir = d; m.git(20, 1600); }
    CHECK_EQ(m.dd, DD_IZLIYOR); }
  { // Sıkışma: sürerken kesintisiz 1 sn. Dururken, kısa süre ya da darbeli akımda arıza yok
    DirMasa m; koruma(m, 1); m.git(3700, 1500); m.ma = 2100; m.git(3700, 1500); CHECK(!m.k.dir.ariza());
    m.ma = 4; m.git(100, 1600); m.ma = 2100; m.git(900, 1600); m.ma = 4; m.git(600, 1600); CHECK(!m.k.dir.ariza());
    for (int i = 0; i < 30; i++) { m.ma = i % 2 ? 2100 : 300; m.git(100, 1600); }
    CHECK(!m.k.dir.ariza()); m.ma = 2100; m.git(1100, 1600); CHECK_EQ(m.dd, DD_SIKISTI); CHECK_EQ(m.k.gazUs(), 1500); }
  { // Gaz nötrde ama araç yuvarlanıyor: yine bakılır
    DirMasa m; koruma(m, 1); m.git(3700, 1500); m.aralik = 60; m.ma = 2100; m.git(1200, 1500); CHECK_EQ(m.dd, DD_SIKISTI); }
  { // Ölçülmüyorsa karar yok: ayar kapalı, yonga yok, yonga sürüşte sustu
    DirMasa m; m.git(3600, 1500); m.dir = 1900; m.ma = 2300; m.git(2000, 1600); CHECK_EQ(m.dd, DD_KAPALI); CHECK_EQ(m.k.gazUs(), 1600);
    m.var = false; koruma(m, 1); m.git(500, 1600); CHECK_EQ(m.dd, DD_OLCULMUYOR);
    m.dir = 1500; m.git(600, 1600); m.dir = 1900; m.git(600, 1600); CHECK_EQ(m.dd, DD_OLCULMUYOR);
    m.var = true; m.ma = 4; m.git(200, 1600); m.dir = 1500; m.git(150, 1600); m.var = false; m.git(1000, 1600); CHECK(!m.k.dir.ariza()); }
  { // Pi susarsa arıza kalır; bozuk ayar eskisini değiştirmez
    DirMasa m; koruma(m, 1); m.git(3700, 1500); m.dir = 1900; m.git(400, 1600); CHECK_EQ(m.dd, DD_YANITSIZ); m.git(3000, 1600, false); CHECK_EQ(m.dd, DD_YANITSIZ);
    CHECK(!DirBekci::gecerli({true, 100, 1000, 160, 300, 120})); CHECK(!DirBekci::gecerli({true, 6800, 0, 160, 300, 120})); CHECK(DirBekci::gecerli(DIR_AYAR)); }
}
static void testKapanis() {
  printf("kapanış isteği\n");
  uint8_t y[3] = {0xB7, 0x4D, 2};
  { // Pi sustu ama araç yuvarlanıyor: durana kadar red; durunca kabul, 2 sn sonra keser
    DirMasa m; m.aralik = 40; m.git(3000, 1600); m.paket(KP_KAPAT, y, 3); m.git(300, 1600); CHECK_EQ(m.bayrak & 5, 4); m.git(3000, 1600, false);
    m.paket(KP_KAPAT, y, 3); m.git(3000, 1600, false); CHECK(!m.k.gucKes(m.t)); CHECK_EQ(m.bayrak & 5, 4);
    m.aralik = 0; m.git(1200, 1600, false); m.paket(KP_KAPAT, y, 3); m.git(1500, 1600, false); CHECK_EQ(m.bayrak & 5, 1); CHECK(!m.k.gucKes(m.t)); m.git(700, 1600, false); CHECK(m.k.gucKes(m.t)); }
  { // Teker sensörü yok (sayaç hiç oynamaz): sürüş kapalıysa kabul
    DirMasa m; m.git(3700, 1500); m.git(700, 1500, false); m.paket(KP_KAPAT, y, 3); m.git(2100, 1500, false); CHECK(m.k.gucKes(m.t)); }
  { // Geri sayarken sürüş yeniden açıldı: vazgeçilir
    DirMasa m; m.git(100, 1500, false); m.paket(KP_KAPAT, y, 3); m.git(100, 1500, false); CHECK_EQ(m.bayrak & 5, 1); m.git(4000, 1500); CHECK(!m.k.gucKes(m.t)); CHECK_EQ(m.bayrak & 5, 4); }
}
static void kacakGit(Kacak& k, uint32_t& t, uint32_t ms, int amper, bool acik = false, bool fis = false, uint32_t ara = 0, bool var = true) {
  for (uint32_t s = t + ms; t < s; t += 5) { if (t % 100 == 0) k.ornek(var, (int16_t)(amper * 200)); k.step(t, acik, fis, ara, ara != 0); }     // 0,5 mΩ: 1 A = 200 adım
}
static void testKacak() {
  printf("motor kaçağı\n");
  { Kacak k; uint32_t t = 0; k.ayar(true, 5000, 4000); kacakGit(k, t, 3000, 60, true); CHECK(!k.kesti());       // sürerken 60 A olağan
    kacakGit(k, t, 300, 60); kacakGit(k, t, 3000, 6); CHECK(!k.kesti());                                          // STOP: akım düşer
    kacakGit(k, t, 5000, 6, false, false, 20000); CHECK(!k.kesti());                                               // yokuş ya da itilen araç
    for (int i = 0; i < 20; i++) kacakGit(k, t, 200, 19, false, false, (uint32_t)(40000 - 1500 * i));              // hızlanıyor ama akım elektroniğin en kötüsü
    CHECK(!k.kesti()); kacakGit(k, t, 5000, 60, false, true); CHECK(!k.kesti());                                  // şarj fişi
    kacakGit(k, t, 5000, 60, false, false, 0, false); kacakGit(k, t, 5000, -30); CHECK(!k.kesti());               // ölçüm yok, eksi
    kacakGit(k, t, 5000, 163, false, false, 0); CHECK(!k.kesti()); }                                               // ölçü sınırında: 32600
  { Kacak k; uint32_t t = 0; k.ayar(true, 5000, 4000); kacakGit(k, t, 2000, 30, true); kacakGit(k, t, 1400, 30); CHECK(!k.kesti()); kacakGit(k, t, 300, 30); CHECK(k.kesti());
    kacakGit(k, t, 3000, 0); CHECK(k.kesti()); }                                                                    // A; geri alınmaz
  { Kacak k; uint32_t t = 0; k.ayar(true, 5000, 4000); kacakGit(k, t, 5000, 22, false, false, 20000); CHECK(!k.kesti());      // B: hız sabitse kesmez
    kacakGit(k, t, 500, 22, false, false, 18000); kacakGit(k, t, 1500, 22, false, false, 12000); CHECK(k.kesti()); }
  { Kacak k; uint32_t t = 0; k.ayar(false, 5000, 4000); kacakGit(k, t, 9000, 60); CHECK(!k.kesti()); k.ayar(true, 3000, 4000); kacakGit(k, t, 9000, 60); CHECK(!k.kesti()); }
  { // Kartta: DRIVE_EN kapalı, INA 30 A → PWR_KILL_N ve DURUM bayrağı 8
    DirMasa m; koruma(m, 4); m.git(3700, 1500); GucHam g = {}; g.ina = true; g.sont = 6000;
    for (int i = 0; i < 20; i++) { m.k.guc(g); m.git(100, 1600); }
    CHECK(!m.k.gucKes(m.t));
    for (int i = 0; i < 25; i++) { m.k.guc(g); m.git(100, 1600, false); }
    CHECK(m.k.gucKes(m.t)); m.git(300, 1600, false); CHECK_EQ(m.bayrak & 8, 8); }
}
// Sahte I2C hattı ve saati: yanıt veren yonga 0,2 ms, takılı hat süre aşımı kadar (10 ms) sürer
struct SahteHat {
  uint32_t us = 0;
  bool takili = false;
  uint16_t yok = 0;                                         // bit: aşağıdaki sıradaki yonga
  int deneme[6] = {0, 0, 0, 0, 0, 0};
  uint8_t tca[4] = {0, 0, 0, 0};
  static int sira(uint8_t a) { const uint8_t A[6] = {0x68, 0x49, 0x41, 0x40, 0x20, 0x48}; for (int i = 0; i < 6; i++) if (A[i] == a) return i; return 0; }
  uint32_t ms() { return us / 1000; }
  bool is(uint8_t a) { const int i = sira(a); deneme[i]++; us += takili ? 10000 : 200; return !takili && !(yok & (1u << i)); }
  bool yaz(uint8_t a, uint8_t reg, const uint8_t* d, int n) { if (!is(a)) return false; if (a == 0x20 && n == 1) tca[reg & 3] = d[0]; return true; }
  bool oku(uint8_t a, uint8_t reg, uint8_t* d, int n) { if (!is(a)) return false; for (int i = 0; i < n; i++) d[i] = (uint8_t)(a == 0x20 ? 0x08 : reg); return true; }
};
struct HatDongu {                                            // bolge.ino loop() sırası
  SahteHat s;
  I2cHat<SahteHat> hat;
  ImuOku imu;
  GucOku guc;
  AnaKart k;
  uint32_t en = 0;
  int imu_n = 0;
  HatDongu() : hat(s) { k.begin(0, 1); }
  void git(uint32_t ms) {
    ImuHam h = {false, {0, 0, 0, 0, 0, 0}};
    for (const uint32_t bit = s.us + ms * 1000; s.us < bit;) {
      const uint32_t bas = s.us, now = s.ms();
      s.us += 1000;                                           // döngünün geri kalanı
      hat.turBasi();
      if (imu.tik(now, hat, h) && h.var) imu_n++;
      guc.tik(now, hat, k);
      k.step(now);
      uint8_t b[256];
      while (k.usbOku(b, sizeof b)) {}
      if (s.us - bas > en) en = s.us - bas;
    }
  }
};
static void testI2c() {
  printf("I2C hattı\n");
  { HatDongu d; d.git(1000); CHECK(d.en < 10000); CHECK_EQ(d.hat.hata(), 0); CHECK(d.imu_n > 150); CHECK(d.s.deneme[3] >= 38);     // servo akımı 25 ms'de bir
    // Hat takıldı: hiçbir tur 40 ms'yi geçmez, her yonga saniyede en çok bir kez yoklanır
    d.en = 0; d.s.takili = true; for (int& x : d.s.deneme) x = 0;
    d.git(5000); CHECK(d.en < 40000); CHECK(d.en >= 10000); for (int x : d.s.deneme) CHECK(x <= 6);
    const int hata = d.hat.hata(); CHECK(hata >= 20 && hata <= 40);
    // Hat açıldı: en geç 1 sn'de (IMU 2 sn'de) hepsi geri gelir
    d.s.takili = false; d.git(2100); d.imu_n = 0; for (int& x : d.s.deneme) x = 0; d.en = 0; d.git(1000); CHECK(d.imu_n > 150); CHECK(d.en < 10000); CHECK_EQ(d.hat.hata(), hata);
    for (int x : d.s.deneme) CHECK(x >= 15); }
  { // Açılıştan beri takılı hat da sayılır; hiç takılmamış yonga (NACK) sayılmaz ama öbürlerini de etkilemez
    HatDongu d; d.s.takili = true; d.git(2000); CHECK(d.en < 40000); CHECK(d.hat.hata() > 0);
    HatDongu e; e.s.yok = 0x3E; e.git(3000); CHECK_EQ(e.hat.hata(), 0); CHECK(e.imu_n > 500); CHECK(e.s.deneme[2] <= 8); CHECK(e.en < 10000); }
  { // Çalışırken susan yonga: üç hatadan sonra dinlenir; tek hata ölçümü kesmez
    HatDongu d; d.git(500); d.s.yok = 1 << 3; d.git(20); d.s.yok = 0; d.s.deneme[3] = 0; d.git(500); CHECK(d.s.deneme[3] >= 18);
    d.s.yok = 1 << 3; d.s.deneme[3] = 0; d.git(3000); CHECK(d.s.deneme[3] <= 8); CHECK(d.hat.hata() >= 3); }
  { // Bekleyen çıkış (şarjı kes) 1 sn beklemez
    HatDongu d; d.git(500); d.s.yok = 1 << 4; d.git(500); d.k.sarjFisi(true); d.git(500); CHECK(d.k.sarjKes()); d.s.yok = 0; d.git(260); CHECK_EQ(d.s.tca[1] & 1, 1); }
}

// İkinci ADS1115'in taklidi (motor A0, ESC A1, BEC A2). Gerçek yonga gibi: yazılan ayar geri okunur, çevrim bitince 15. bit 1'dir.
struct IsiYonga {
  bool var = true, donuk = false;
  int16_t ham[3] = {13200, 13200, 1600};
  uint16_t ayar = 0x8583, sonuc = 0;
  int yazma = 0;
  bool yaz16(uint8_t adr, uint8_t reg, uint16_t v) {
    yazma++;
    if (!var || adr != 0x49 || reg != 1) return false;
    ayar = donuk ? (uint16_t)(v & 0x7FFF) : v;
    if (!donuk) sonuc = (uint16_t)ham[(v >> 12) & 3];
    return true;
  }
  bool oku16(uint8_t adr, uint8_t reg, uint16_t& v) {
    if (!var || adr != 0x49) return false;
    v = reg == 1 ? ayar : sonuc;
    return true;
  }
};
static void isiYuru(IsiOlcer& i, IsiYonga& y, uint32_t& now, uint32_t ms) { for (uint32_t s = now + ms; now != s; now += 5) i.tik(now, y); }

static void testIsi() {
  printf("motor ve ESC sıcaklığı\n");
  { IsiOlcer i; IsiYonga y; uint32_t t = 0;               // ısınma: iki kanal karışmadan izlenir
    CHECK_EQ(i.ham(0, 0), ISI_YOK);
    CHECK(!i.var(0));
    y.ham[0] = 13200; y.ham[1] = 5000;
    isiYuru(i, y, t, 300);
    CHECK_EQ(i.ham(0, t), 13200); CHECK_EQ(i.ham(1, t), 5000);
    y.ham[0] = 2976;                                       // ≈ 80 °C
    isiYuru(i, y, t, 300);
    CHECK_EQ(i.ham(0, t), 2976); CHECK_EQ(i.ham(1, t), 5000); CHECK_EQ(i.ham(2, t), 1600); }
  { IsiOlcer i; IsiYonga y; uint32_t t = 0;               // kopuk ve kısa: ham değer olduğu gibi gider, öbür kanal etkilenmez
    y.ham[0] = 26400; y.ham[1] = 0;
    isiYuru(i, y, t, 300);
    CHECK_EQ(i.ham(0, t), 26400); CHECK_EQ(i.ham(1, t), 0); }
  { IsiOlcer i; IsiYonga y; uint32_t t = 0;               // yonga susar: 0,5 sn sonra değer kalkar, saniyede bir yoklanır, dönünce ölçer
    isiYuru(i, y, t, 300);
    y.var = false;
    isiYuru(i, y, t, 700);
    CHECK_EQ(i.ham(0, t), ISI_YOK); CHECK_EQ(i.ham(1, t), ISI_YOK); CHECK(!i.var(t));
    int n = y.yazma;
    isiYuru(i, y, t, 5000);
    CHECK(y.yazma - n <= 6);
    y.var = true;
    isiYuru(i, y, t, 1500);
    CHECK_EQ(i.ham(0, t), 13200); CHECK_EQ(i.ham(1, t), 13200); }
  { IsiOlcer i; IsiYonga y; uint32_t t = 0;               // donmuş: cevap verir ama çevrim bitmez, eski sonuç yeni sayılmaz
    isiYuru(i, y, t, 300);
    y.donuk = true;
    isiYuru(i, y, t, 700);
    CHECK(!i.var(t)); }
  { IsiOlcer i; IsiYonga y; uint32_t t = 0;               // BEC: açık, kapalı, aradaki gerilimde eski hâl, kart çıkınca bilinmiyor
    CHECK_EQ(i.bec(0), -1);
    isiYuru(i, y, t, 300); CHECK_EQ(i.bec(t), 0);          // 0,47 V
    y.ham[2] = 25398; isiYuru(i, y, t, 300); CHECK_EQ(i.bec(t), 1);
    y.ham[2] = 13700; isiYuru(i, y, t, 300); CHECK_EQ(i.bec(t), 1);
    y.ham[2] = 0; isiYuru(i, y, t, 300); CHECK_EQ(i.bec(t), 0);
    y.ham[2] = 13700; isiYuru(i, y, t, 300); CHECK_EQ(i.bec(t), 0);
    y.var = false; isiYuru(i, y, t, 700); CHECK_EQ(i.bec(t), -1); }
  { EscAc e; uint32_t t = 0;                               // motor kartı okunmuyorsa röle hiç basmaz; TCA'nın 6. biti sayılmaz
    for (; t < 4000; t += 5) { e.giris(true, TG_ESC_P | TG_6V | TG_ESC_ACIK, t, -1); e.step(t, true, true, false, false); CHECK(!e.bas()); }
    CHECK_EQ(e.durum(), ED_OKUNMUYOR); CHECK_EQ(e.girisler() & TG_ESC_P, TG_ESC_P); CHECK(e.okunuyor());
    int bas = 0;
    for (; t < 6000; t += 5) { e.giris(true, TG_ESC_P | TG_6V | TG_ESC_ACIK, t, 0); e.step(t, true, true, false, false); bas += e.bas(); }
    CHECK(bas > 0);
    for (; t < 7000; t += 5) { e.giris(true, TG_ESC_P | TG_6V, t, 1); e.step(t, true, true, false, false); }
    CHECK_EQ(e.durum(), ED_ACIK);
    e.giris(true, TG_6V, t, -1); e.step(t, true, true, false, false); CHECK_EQ(e.durum(), ED_ELEKTRIK_YOK); }
  { IsiOlcer i; IsiYonga y; uint32_t t = 0;               // beslemesi gidip geldi: ayarı açılış değerinde, sonucu kabul edilmez
    i.tik(t, y);
    y.ayar = 0x8583; y.sonuc = 9999;
    i.tik(t + 60, y);
    CHECK_EQ(i.ham(0, t + 60), ISI_YOK); }
  { IsiOlcer i; IsiYonga y; uint32_t t = 0xFFFFFF00u;     // saat taşması
    isiYuru(i, y, t, 600);
    CHECK_EQ(i.ham(0, t), 13200);
    y.var = false;
    isiYuru(i, y, t, 700);
    CHECK_EQ(i.ham(0, t), ISI_YOK); }
  // Güç paketi: sensör yokken eskisi gibi 13 bayt; varken bayrak 16 ve 17 bayt; yenilenmeyen değer ikinci pakete girmez
  AnaKart* a = new AnaKart;
  a->begin(0, 1);
  GucHam g = {true, true, 0, 9000, {0, 0, 0, 13200}};
  auto paket = [&](int& boy, int& bayrak, int& m, int& e) {
    uint8_t b[600];
    PaketOku o;
    boy = 0;
    int n = a->usbOku(b, sizeof b);
    for (int i = 0; i < n; i++) if (o.feed(b[i]) && o.tip() == KP_GUC) {
      boy = o.boy(); bayrak = o.yuk()[0];
      m = boy >= 17 ? (int16_t)rd16(o.yuk() + 13) : -1; e = boy >= 17 ? (int16_t)rd16(o.yuk() + 15) : -1;
    }
  };
  int boy, bayrak, m, e;
  a->guc(g); paket(boy, bayrak, m, e);
  CHECK_EQ(boy, 13); CHECK_EQ(bayrak & GB_ISI, 0);
  a->isi(true, 2976, ISI_YOK);
  a->guc(g); paket(boy, bayrak, m, e);
  CHECK_EQ(boy, 17); CHECK_EQ(bayrak & GB_ISI, GB_ISI); CHECK_EQ(m, 2976); CHECK_EQ(e, ISI_YOK);
  a->isi(true, 2976, 5000, 1600);                          // servo akımı da ölçülüyor: 19 bayt, eski Pi ilk 17'yi okur
  a->guc(g); paket(boy, bayrak, m, e);
  CHECK_EQ(boy, 19); CHECK_EQ(m, 2976); CHECK_EQ(e, 5000);
  a->guc(g); paket(boy, bayrak, m, e);
  CHECK_EQ(boy, 13); CHECK_EQ(bayrak & GB_ISI, 0);
  delete a;
}

// Savrulma düzeltmesi (savrulma.h): kapalı çevrim. Araç: bisiklet modeli + servo gecikmesi + 20 ms'lik darbe tutması; "kay" arkanın kattığı dönüş
struct SavArac {
  Savrulma s;
  uint32_t us = 0, son_paket = 0;
  float v = 2.5f, servo = 0, aci = 0, kay = 0, sapma = 0, r = 0;
  uint16_t dir = 1500, cikan = 1500;
  uint8_t guc = 12, bayrak = SVB_ACIK | SVB_ILERI;
  bool paket = true, surus = true, imu = true, donuk = false;
  int gurultu = 0, isaret_degis = 0;
  float en_ek = 0, son_isaret = 0;
  void adim(uint32_t dt_us = 4000) {
    us += dt_us;
    const uint32_t ms = us / 1000;
    const float dt = dt_us * 1e-6f;
    if (paket && ms - son_paket >= 100) {
      son_paket = ms;
      uint8_t y[SAV_PAKET] = {bayrak, guc, 0, 0, 0, 0, 24, 0, 0, 0, 0};
      wr16(y + 2, 4746); wr16(y + 4, 329); wr16(y + 7, 1500); wr16(y + 9, 400);
      s.ayar(y, ms);
    }
    if (us % 20000 < dt_us) cikan = s.direksiyon(dir);
    servo += ((cikan - 1500) / 400.0f * 0.418879f - servo) * dt / 0.08f;
    r = -v * std::tan(servo) / 0.329f / (1 + (v / 6) * (v / 6)) + kay;
    if (!donuk) aci += r * dt;
    gurultu = (gurultu * 1103 + 12345) & 0x7FFF;
    const int16_t g = (int16_t)savKirp((r * 57.29578f + sapma) * 65.5f + (gurultu % 120) - 60, 32767);
    static int16_t sabit = 0;
    if (!donuk) sabit = g;
    const int16_t w[6] = {(int16_t)(donuk ? 7 : gurultu % 40), 0, 8192, 0, 0, sabit};
    const uint32_t ara = v > 0.05f ? (uint32_t)(0.04746f / v * 1e6f) : 900000u;
    s.step(imu, w, ara, v > 0.05f ? ara / 2 : 2000000u, surus, dir, ms, us);
    const float e = s.ek();
    if (std::fabs(e) > std::fabs(en_ek)) en_ek = e;
    if (std::fabs(e) > 0.02f) { if (son_isaret * e < 0) isaret_degis++; son_isaret = e; }
  }
  void yurut(float sn) { for (int i = 0; i < (int)(sn / 0.004f); i++) adim(); }
  void otur() { const float h = v; v = 0; yurut(4); v = h; yurut(1); en_ek = 0; isaret_degis = 0; son_isaret = 0; aci = 0; }
};

static void testSavrulma() {
  puts("savrulma düzeltmesi");
  auto olc = [](uint8_t guc, float v, uint16_t dir, float kay) {
    SavArac a; a.guc = guc; a.v = v; a.otur(); a.dir = dir; a.yurut(1.0f); a.aci = 0;
    SavArac* b = &a; b->kay = kay; b->yurut(0.5f); b->kay = 0; const float x = b->aci; b->yurut(1.0f);
    struct S { float aci, ek, son; int isaret; } r = {x, a.en_ek, a.s.ek(), a.isaret_degis}; return r; };
  for (float v : {1.5f, 2.5f, 4.0f, 7.0f}) for (uint16_t dir : {1500, 1650, 1350}) {       // düz ve viraj
    const float kay = dir < 1500 ? 2.5f : dir > 1500 ? -2.5f : 2.5f;                       // arka, viraj yönünde fazla dönüyor
    const auto yok = olc(0, v, dir, kay), var = olc(12, v, dir, kay);
    CHECK(std::fabs(var.aci) < std::fabs(yok.aci) - 0.05f);                               // açı küçüldü
    CHECK(var.ek * kay > 0 && std::fabs(var.ek) <= 0.121f);                              // ters yöne, sınırın içinde
    CHECK(std::fabs(var.son) < 0.01f && var.isaret == 0);                                 // bitince söndü, salınmadı
  }
  { SavArac a; a.guc = 100; a.otur(); a.kay = 6; a.yurut(0.5f); CHECK(a.en_ek > 0.15f && a.en_ek <= SAV_TAVAN + 0.001f); }     // tavan paketle aşılamaz
  { SavArac a; a.otur(); a.dir = 1800; a.yurut(1); const float e = a.en_ek; a.kay = 2.0f; a.yurut(0.5f); CHECK(std::fabs(e) < 0.01f && std::fabs(a.en_ek) < 0.01f); }      // önden kayma: dokunmaz
  { SavArac a; a.otur(); a.yurut(3); CHECK(std::fabs(a.en_ek) < 0.005f); }                   // düz giderken gürültüye tepki yok
  { SavArac a; a.sapma = 3; a.otur(); a.yurut(3); CHECK(std::fabs(a.en_ek) < 0.005f); }      // jiroskop sıfırı dururken öğrenildi
  { SavArac a; a.yurut(2); a.kay = 3; a.yurut(0.3f); CHECK(a.s.durum() == SVD_BEKLIYOR && a.s.ek() == 0); }                    // hiç durmadı: sıfırı bilinmiyor
  struct Durum { const char* ad; void (*f)(SavArac&); SavDurum d; };
  const Durum D[] = {{"stop", [](SavArac& a) { a.bayrak = 0; }, SVD_KAPALI}, {"kopma", [](SavArac& a) { a.paket = false; }, SVD_KAPALI}, {"bekci", [](SavArac& a) { a.surus = false; }, SVD_KAPALI},
                     {"imu yok", [](SavArac& a) { a.imu = false; }, SVD_SUPHELI}, {"donuk", [](SavArac& a) { a.donuk = true; }, SVD_SUPHELI}, {"dolu", [](SavArac& a) { a.kay = 12; }, SVD_SUPHELI}};
  for (const Durum& d : D) {
    SavArac a; a.otur(); a.kay = 3; a.yurut(0.3f);
    CHECK(a.s.durum() == SVD_DUZELTIYOR);
    d.f(a); a.yurut(0.5f);
    CHECK(a.s.ek() == 0 && a.s.durum() == d.d && a.s.direksiyon(1500) == 1500);
  }
  { SavArac a; a.otur(); a.kay = 3; a.yurut(0.2f); a.bayrak = SVB_ACIK; a.yurut(0.4f); CHECK(std::fabs(a.s.ek()) < 0.001f); }      // geri giderken yok
  { SavArac a; a.v = 0.6f; a.otur(); a.kay = 3; a.yurut(0.5f); CHECK(a.en_ek == 0); }        // yavaşken yok
  { SavArac a; a.otur(); a.kay = 6; a.yurut(1.6f); CHECK(a.s.durum() == SVD_BIRAKTI && std::fabs(a.s.ek()) < 0.001f); }          // sınırda uzun kaldı: bıraktı
  { SavArac a; a.bayrak |= SVB_GAZ_KES; a.otur(); CHECK_EQ(a.s.gaz(1700, 1500), 1700); a.kay = 4; a.yurut(0.3f);
    CHECK_EQ(a.s.gaz(1700, 1500), 1620); CHECK_EQ(a.s.gaz(1500, 1500), 1500); CHECK_EQ(a.s.gaz(1300, 1500), 1300); CHECK_EQ(a.s.gaz(0, 1500), 0); }              // fren ve kapalı çıkış aynen
  { SavArac a; a.bayrak |= SVB_DIR_TERS; a.otur(); a.kay = 0; CHECK_EQ(a.s.direksiyon(0), 0); }
  { Savrulma s; uint8_t y[SAV_PAKET] = {1, 12, 0, 0, 0, 0, 24, 0, 0, 0, 0}; s.ayar(y, 0); CHECK(!s.ayarli()); }                 // bozuk ayar kabul edilmez
  { // Bütün kart: SAVRULMA paketi hiç gelmezse ya da çıkış kapalıysa darbeler eskisiyle aynı
    HatMasa m(false); m.yurut(3700, 1500); CHECK_EQ(m.k.surus.durum(), SD_ACIK);
    const int16_t w[6] = {1, 2, 8192, 0, 0, 20000}; const ImuHam i = {true, {w[0], w[1], w[2], w[3], w[4], w[5]}}; const HallHam h = {9, 19000, 9000};
    for (int q = 0; q < 100; q++) m.k.imuHizli(i, h, m.t, 1000000u + 4000u * q);
    CHECK_EQ(m.k.direksiyonUs(), 1500); CHECK_EQ(m.k.gazUs(), 1500);
    m.yurut(700, 1500, false); CHECK_EQ(m.k.direksiyonUs(), 0); CHECK_EQ(m.k.gazUs(), 0); }
}

// Radyo: STOP düğmesi, tekrar koruması, kızılötesi alıcı (radyo.h, ir.h; kapisma.md)
static const uint8_t K_ARAC[16] = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16}, K_SAHA[16] = {9, 9, 9}, K_BASKA[16] = {7, 7, 7};
static void radyoAyar(Zone& z, uint32_t now, uint8_t kip) {
  uint8_t h[36] = {0x34, 0x12, 6, kip};
  memcpy(h + 4, K_ARAC, 16); memcpy(h + 20, K_SAHA, 16);
  z.onCan(fr(ID_RADYO_CFG + N_F, {0, h[0], h[1], h[2], h[3]}), now);
  for (int p = 0; p < 5; p++) {
    CanFrame f = fr(ID_RADYO_CFG + N_F, {p + 1, 0, 0, 0, 0, 0, 0, 0});
    for (int i = 0; i < 7 && p * 7 + i < 32; i++) f.d[1 + i] = h[4 + p * 7 + i];
    z.onCan(f, now);
  }
  const uint16_t c = crc16(h, 36);
  z.onCan(fr(ID_RADYO_CFG + N_F, {15, c & 0xFF, c >> 8}), now);
}
static uint32_t sonDavet(Zone& z) {
  uint8_t p[RD_BOY];
  RadyoPaket q;
  uint32_t n = 0;
  while (z.radyo().popHava(p)) if (radyoCoz(K_ARAC, p, RD_BOY, q) && q.tip == RT_DAVET) n = rd32(q.yuk);
  return n;
}
static void dugme(Zone& z, Verici& v, const uint8_t* k, uint32_t taze, uint8_t bayrak) {
  uint8_t y[5], p[RD_BOY];
  wr32(y, taze); y[4] = bayrak;
  v.yaz(k, RT_STOP, y, p);
  z.radyo().hava(p, RD_BOY);
}
static int say(const std::vector<CanFrame>& v, uint16_t id) { int n = 0; for (const CanFrame& f : v) if (f.id == id) n++; return n; }
static void testRadyo() {
  printf("radyo ve STOP düğmesi\n");
  // SipHash-2-4 yayımlanmış sınama değeri: anahtar 00…0f, ileti 00…0e
  uint8_t k[16], m[15];
  for (int i = 0; i < 16; i++) k[i] = (uint8_t)i;
  for (int i = 0; i < 15; i++) m[i] = (uint8_t)i;
  CHECK(sipHash(k, m, 15) == 0xa129ca6149be45e5ULL);
  Zone z(N_F);
  uint32_t now = 0;
  std::vector<CanFrame> out;
  z.begin(0);
  z.radyo().basla(1);
  pair(z, now);
  run(z, now, 500, true);
  CHECK_EQ(z.state(), ZS_RUN);
  radyoAyar(z, now, SK_DUGME);
  CHECK(z.radyo().ayarli());
  CHECK_EQ(z.radyo().kanal(), 6);
  run(z, now, 5000, true);
  CHECK_EQ(z.state(), ZS_RUN);                       // kip 1: düğme hiç duyulmasa da araç durmaz
  Verici v, w;
  v.kur(77, 1); w.kur(78, 1);
  dugme(z, w, K_BASKA, sonDavet(z), 1);              // başkasının düğmesi
  dugme(z, w, K_SAHA, sonDavet(z), 1);               // oyun kutusu ya da öbür araç, saha anahtarıyla
  run(z, now, 5100, true, 7, PS_RUN, &out);
  CHECK_EQ(z.state(), ZS_RUN);
  CHECK_EQ(say(out, ID_ESTOP + N_F), 0);
  dugme(z, v, K_ARAC, sonDavet(z), 1);
  run(z, now, 5105, true, 7, PS_RUN, &out);
  CHECK_EQ(z.state(), ZS_ESTOP);                     // bir döngü turunda
  CHECK_EQ(say(out, ID_ESTOP + N_F), 1);
  run(z, now, 7000, false, 7, PS_RUN, &out);         // Pi sustu, düğme bırakıldı: durma sürer
  CHECK_EQ(z.state(), ZS_ESTOP);
  z.onCan(fr(ID_MODE_CMD, {MC_RUN, MCF_CLEAR_ESTOP}), now);
  run(z, now, 7500, true);
  CHECK_EQ(z.state(), ZS_RUN);                       // yalnız panelden kalkar
  dugme(z, v, K_ARAC, 0, 1);                         // düğme daveti duymuyor (tek yönlü bağlantı): basış yine durdurur
  z.onCan(fr(ID_MODE_CMD, {MC_RUN, MCF_CLEAR_ESTOP}), now);
  run(z, now, 7600, true);
  CHECK_EQ(z.state(), ZS_ESTOP);                     // basılıyken kaldırılamaz
  run(z, now, 8200, true);
  z.onCan(fr(ID_MODE_CMD, {MC_RUN, MCF_CLEAR_ESTOP}), now);
  run(z, now, 8300, true);
  CHECK_EQ(z.state(), ZS_RUN);
  // Kip 2: sinyal kesilince durur, sinyal dönmeden kaldırılamaz
  radyoAyar(z, now, SK_SINYAL);
  const uint32_t bas = now;
  while (now < bas + 3000) { dugme(z, v, K_ARAC, sonDavet(z), 0); run(z, now, now + 100, true); }
  CHECK_EQ(z.state(), ZS_RUN);
  // Kaydedilmiş "buradayım" paketi yeniden çalınırsa sinyal sayılmaz
  uint8_t kayit[RD_BOY], y[5];
  wr32(y, sonDavet(z)); y[4] = 0;
  v.yaz(K_ARAC, RT_STOP, y, kayit);
  z.radyo().hava(kayit, RD_BOY);
  for (int i = 0; i < 15; i++) { run(z, now, now + 100, true); z.radyo().hava(kayit, RD_BOY); }
  CHECK_EQ(z.state(), ZS_ESTOP);
  for (int i = 0; i < 5; i++) { dugme(z, v, K_ARAC, 12345, 0); run(z, now, now + 20, true); }      // bayat davete yanıt da sayılmaz
  z.onCan(fr(ID_MODE_CMD, {MC_RUN, MCF_CLEAR_ESTOP}), now);
  run(z, now, now + 50, true);
  CHECK_EQ(z.state(), ZS_ESTOP);
  for (int i = 0; i < 3; i++) { dugme(z, v, K_ARAC, sonDavet(z), 0); run(z, now, now + 250, true); }
  z.onCan(fr(ID_MODE_CMD, {MC_RUN, MCF_CLEAR_ESTOP}), now);
  run(z, now, now + 50, true);
  CHECK_EQ(z.state(), ZS_RUN);
  // Yarım ayar uygulanmaz
  Zone b(N_F);
  b.radyo().basla(1);
  b.onCan(fr(ID_RADYO_CFG + N_F, {0, 1, 0, 6, 1}), 0);
  b.onCan(fr(ID_RADYO_CFG + N_F, {15, 1, 2}), 0);
  CHECK(!b.radyo().ayarli());
  // Radyosuz kart ayarı yok sayar ve hiçbir şey bildirmez
  Zone c(N_F);
  radyoAyar(c, 0, SK_SINYAL);
  uint32_t t = 0;
  out.clear();
  pair(c, t);
  run(c, t, 3000, true, 7, PS_RUN, &out);
  CHECK_EQ(c.state(), ZS_RUN);
  CHECK_EQ(say(out, ID_RADYO_DURUM + N_F), 0);
}
static void testIrAlici() {
  printf("kızılötesi alıcı\n");
  for (int kod = 1; kod < 256; kod++) {
    for (int sapma = -120; sapma <= 120; sapma += 60) {
      IrDarbe d[IR_DARBE];
      IrCoz c;
      int n = 0;
      irKare((uint8_t)kod, d);
      for (const IrDarbe& a : d) { c.darbe(true, (uint32_t)(a.acik_us + sapma)); if (c.darbe(false, (uint32_t)((int)a.kapali_us - sapma < 0 ? 0 : (int)a.kapali_us - sapma))) n++; }
      CHECK_EQ(n, 1);
      CHECK_EQ(c.kod(), kod);
    }
  }
  IrCoz c;                                           // gürültü ve başka kumanda
  uint32_t r = 1;
  int n = 0;
  for (int i = 0; i < 200000; i++) { r = r * 1664525u + 1013904223u; if (c.darbe(i & 1, (r >> 16) % 10000)) n++; }
  CHECK_EQ(n, 0);
}

int main() {
  testRadyo();
  testIrAlici();
  testBeyinHat();
  testDireksiyon();
  testKapanis();
  testKacak();
  testI2c();
  testSade();
  testTani();
  testEscAc();
  testAcil();
  testIr();
  testParkTel();
  testOptions();
  testDusme();
  testVl53();
  testCerceve();
  testSurus();
  testKopru();
  testSavrulma();
  testProtocol();
  testIlkAtis();
  testMap();
  testRuns();
  testLedStream();
  testSafeState();
  testServo();
  testThermal();
  testIsi();
  testInputs();
  testDtcDisplay();
  testEffects();
  testPark();
  testParkYaklasma();
  testPanels();
  testKit();
  testRing();
  printf("%d denetim, %d hata\n", checks, fails);
  return fails ? 1 : 0;
}
