// Bölge çekirdeğinin masaüstü birim testleri (Arduino yok). Çalıştır: masaustu/calistir.sh
#include <cstdio>
#include <vector>
#include "../src/anakart.h"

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
  CHECK_EQ(zonePixels(N_R), 94);
  bool seen[TOTAL_PX] = {};
  int total = 0;
  for (const Segment& s : SEGMENTS)
    for (int k = 0; k < s.n; k++) { CHECK(!seen[s.global + k]); seen[s.global + k] = true; total++; }
  CHECK_EQ(total, TOTAL_PX);
  CHECK_EQ(portPixels(N_F, 0), 70);
  CHECK_EQ(portPixels(N_M, 0), 58);
  CHECK_EQ(portPixels(N_M, 1), 35);
  CHECK_EQ(portPixels(N_M, 2), 35);
  CHECK_EQ(portPixels(N_R, 0), 52);
  CHECK_EQ(portPixels(N_R, 1), 21);
  CHECK_EQ(portPixels(N_R, 2), 21);
  CHECK(mapCrc(N_F) != mapCrc(N_M) && mapCrc(N_M) != mapCrc(N_R));
  // Arka kart: bölge içi sıra stop 0…51, sol yüzgeç 52…72, sağ yüzgeç 73…93 (ters beslenir: çıkışta 93…73)
  uint8_t local[3 * MAX_ZONE_PX], out[3 * MAX_ZONE_PX];
  for (int i = 0; i < 128; i++) { local[3 * i] = (uint8_t)i; local[3 * i + 1] = local[3 * i + 2] = 0; }
  CHECK_EQ(fillPort(N_R, 0, local, out), 52);
  CHECK_EQ(out[0], 0);
  CHECK_EQ(fillPort(N_R, 1, local, out), 21);
  CHECK_EQ(out[0], 52);
  CHECK_EQ(fillPort(N_R, 2, local, out), 21);
  CHECK_EQ(out[0], 93);
  CHECK_EQ(out[3 * 20], 73);
  // Orta kart: sağ etek + solungaç ters beslenir (bölge içi 93…127 → çıkışta 127…93)
  CHECK_EQ(fillPort(N_M, 2, local, out), 35);
  CHECK_EQ(out[0], 127);
  CHECK_EQ(out[3 * 34], 93);
  CHECK_EQ(fillPort(N_M, 1, local, out), 35);
  CHECK_EQ(out[0], 58);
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
  sendLed(z, now, 1, true, 0, {0, 0x80 | 93, 200, 0, 0});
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
  CHECK_EQ(z.pixels()[3 * 52], 0);                        // yüzgeçler sönük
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
  for (int i = 0; i < 3 * 94; i++) CHECK_EQ(px[i], 0);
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
  { uint16_t h[3] = {100, 300, 500}; CHECK_EQ(parkFilter(h), PD_NONE); }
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
  CHECK(z.parkListenUs() >= 3600 && z.parkListenUs() <= 9600);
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
  // Halka 292 piksellik sıranın dışında: bölge piksel sayısı ve harita özeti değişmedi
  CHECK_EQ(r.pixelCount(), 94);
  CHECK_EQ(Zone(N_F).ringState(), CR_OFF);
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
  kos(1900, 1500);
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
  kos(2100, 1500);
  CHECK_EQ(s.durum(), SD_ACIK);
  kos(20, 1800, true, true);                               // şarj fişi
  CHECK(!s.acik());
  kos(2100, 1500);
  kos(20, 1800, false);                                    // bölge RUN değil (Pi sustu, acil durdurma)
  CHECK(!s.acik());
  kos(2100, 1500);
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

int main() {
  testOptions();
  testCerceve();
  testSurus();
  testKopru();
  testProtocol();
  testMap();
  testRuns();
  testLedStream();
  testSafeState();
  testServo();
  testThermal();
  testInputs();
  testDtcDisplay();
  testEffects();
  testPark();
  testPanels();
  testRing();
  printf("%d denetim, %d hata\n", checks, fails);
  return fails ? 1 : 0;
}
