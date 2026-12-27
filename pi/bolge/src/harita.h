// Bölge haritası: mantıksal 288 piksel sırasının (pi/zifyr.py led_layout) hangi bölge kartının hangi veri
// çıkışından sürüldüğü, bölge başına servo ve giriş tabloları. Pi'deki eşi CAN_SEGMENTS (zifyr.py);
// tests/test_can_protokol.py bu dosyayı okuyup satır satır karşılaştırır. Modeldeki tablo değişirse ikisi birlikte değişir.
#pragma once
#include "protokol.h"

namespace bm {

enum Role : uint8_t { R_V = 0, R_INTAKE = 1, R_HOOD = 2, R_SIDE = 3, R_FIN = 4, R_TAIL = 5 };

struct Segment {
  uint8_t zone;       // N_F / N_M / N_R
  uint8_t port;       // kartın LED veri çıkışı (0…)
  uint16_t port_off;  // çıkıştaki ilk pikselin sırası
  uint16_t global;    // mantıksal sıradaki ilk piksel (0…287)
  uint16_t n;         // piksel sayısı
  bool rev;           // true: şerit mantıksal sıranın tersinden besleniyor
  Role role;          // Pi'siz desenler için
};

// Kaynak: kablo-demeti.md → Bölge kartları → LED çıkışları (LED0…LED2 = port 0…2, rev aynı).
// Şarj portu halkası (8 piksel) bu sıranın DIŞINDADIR: harita özetine girmez, kart onu stop bandı zincirinin sonuna kendisi ekler (fillChain).
// Bölge içi piksel sırası = bu tablodaki sıra (bölgeye göre süzülmüş).
constexpr Segment SEGMENTS[] = {
  {N_F, 0, 0, 0, 52, false, R_V},         // V bandı: sağ uçtan ortaya, ortadan sol uca
  {N_F, 0, 52, 52, 18, false, R_INTAKE},  // hava girişi (aynı şeridin devamı)
  {N_M, 0, 0, 70, 56, false, R_HOOD},     // kaput yarıkları
  {N_M, 1, 0, 126, 36, false, R_SIDE},    // sol solungaç 3 × 6 + eşik 18
  {N_M, 2, 0, 202, 36, true, R_SIDE},     // sağ eşik 18 + solungaç 3 × 6: şerit aralığın sonundan (solungaçtan) beslenir
  {N_R, 0, 0, 238, 50, false, R_TAIL},    // stop bandı (sol köşeden sağa)
  {N_R, 1, 0, 162, 20, false, R_FIN},     // sol yüzgeç: sabit ön 6 + bıçak 14
  {N_R, 2, 0, 182, 20, true, R_FIN},      // sağ yüzgeç: bıçak 14 + sabit ön 6, şerit aralığın sonundan beslenir
};
constexpr int SEGMENT_COUNT = sizeof(SEGMENTS) / sizeof(SEGMENTS[0]);
constexpr int TOTAL_PX = 288;
constexpr int MAX_ZONE_PX = 128;
constexpr int MAX_PORTS = 3;

inline int zonePixels(uint8_t zone) {
  int n = 0;
  for (const Segment& s : SEGMENTS) if (s.zone == zone) n += s.n;
  return n;
}
inline int zoneSegments(uint8_t zone) {
  int n = 0;
  for (const Segment& s : SEGMENTS) if (s.zone == zone) n++;
  return n;
}
inline int portPixels(uint8_t zone, uint8_t port) {
  int n = 0;
  for (const Segment& s : SEGMENTS)
    if (s.zone == zone && s.port == port && s.port_off + s.n > n) n = s.port_off + s.n;
  return n;
}
// Harita özeti: eşleşmede Pi kendi tablosuyla karşılaştırır (uyuşmazsa o bölgeye kare göndermez).
inline uint16_t mapCrc(uint8_t zone) {
  uint16_t crc = 0xFFFF;
  for (const Segment& s : SEGMENTS) {
    if (s.zone != zone) continue;
    uint8_t b[8] = {s.port, (uint8_t)(s.port_off & 0xFF), (uint8_t)(s.port_off >> 8), (uint8_t)(s.global & 0xFF),
                    (uint8_t)(s.global >> 8), (uint8_t)(s.n & 0xFF), (uint8_t)(s.n >> 8), (uint8_t)(s.rev ? 1 : 0)};
    crc = crc16(b, 8, crc);
  }
  return crc;
}
// Bölge içi RGB tamponunu (3 × zonePixels) bir veri çıkışının şerit sırasına kopyalar. Dönen: yazılan piksel sayısı.
inline int fillPort(uint8_t zone, uint8_t port, const uint8_t* local, uint8_t* out) {
  int off = 0, n = portPixels(zone, port);
  for (const Segment& s : SEGMENTS) {
    if (s.zone != zone) continue;
    if (s.port == port)
      for (int k = 0; k < s.n; k++) {
        int dst = s.port_off + (s.rev ? s.n - 1 - k : k);
        memcpy(out + 3 * dst, local + 3 * (off + k), 3);
      }
    off += s.n;
  }
  return n;
}

// Şarj portu halkası, stop bandı zincirinin (ZONE_R LED0) SONUNDA: 50 stop pikselinden sonra 50…57. Zincirde bozulan piksel yalnız
// kendinden sonrakileri susturur; halka sonda olduğu için ondaki arıza stop lambasına uzanmaz (bolge-kartlari-sema.md § 9).
constexpr uint8_t RING_PORT = 0;
// Çıkışta gerçekten sürülen piksel sayısı: haritadaki pikseller + varsa sondaki halka
inline int chainPixels(uint8_t zone, uint8_t port) {
  return portPixels(zone, port) + (zone == N_R && port == RING_PORT ? RING_PX : 0);
}
// fillPort + halka (ring: 3 × RING_PX bayt). Dönen: yazılan piksel sayısı.
inline int fillChain(uint8_t zone, uint8_t port, const uint8_t* local, const uint8_t* ring, uint8_t* out) {
  int n = fillPort(zone, port, local, out);
  if (chainPixels(zone, port) > n) { memcpy(out + 3 * n, ring, 3 * RING_PX); n += RING_PX; }
  return n;
}

// Servolar: konum 0…1000 ‰. Güvenli konum = Pi sustuğunda ya da acil durdurmada gidilen yer.
struct ServoDef {
  uint8_t zone, ch;
  uint16_t min_us, max_us, safe_pm, max_speed;  // max_speed: ‰/sn
  bool relax;                                    // güvenli konuma varınca sinyali kes (servo ısınmasın)
  bool hold;                                     // güvenli durumda olduğu yerde kalır (şarj kapağı: fiş takılıyken kapanmasın)
  uint8_t ops;                                   // bu opsiyon kapalıyken kanal yok: darbe, komut, bildirim üretilmez
  const char* name;
};
constexpr ServoDef SERVOS[] = {
  {N_F, 0, 1000, 2000, 0, 2200, true, false, OPT_KALKAN, "shield"},       // SRV0 burun kalkanı: 0 yukarıda (kamera açık)
  {N_R, 0, 1000, 2000, 0, 2800, true, false, OPT_HAVA_FRENI, "airbrake"},     // SRV0 hava freni: 0 kapalı
  {N_R, 1, 1000, 2000, 0, 3300, false, false, OPT_YUZGEC_SERVO, "fin_l"},       // SRV1 sol yüzgeç arka kesimi: 0 = 7° (park)
  {N_R, 2, 1000, 2000, 0, 3300, false, false, OPT_YUZGEC_SERVO, "fin_r"},       // SRV2 sağ yüzgeç
  {N_R, 3, 1000, 2000, 0, 1200, true, true, OPT_SARJ_KAPAK_SERVO, "charge_flap"},   // SRV3 şarj kapağı (mikro servo): 0 kapalı, 1000 = 105° açık
};
constexpr int MAX_SERVOS = 4;

struct InputDef {
  uint8_t zone, id;
  InputKind kind;
  uint8_t ops;                                   // 0: her zaman; değilse yalnız bu opsiyon açıkken
};
constexpr InputDef INPUTS[] = {
  {N_F, IN_MASTER, IK_BUTTON, 0},                                                                       // BTN0
  {N_F, IN_NOSE_HOOD, IK_SENSOR, OPT_KAPAK_ALGI},                                                       // LID0
  {N_M, IN_BODY_HOOD, IK_SENSOR, OPT_KAPAK_ALGI},  {N_M, IN_DECK, IK_SENSOR, OPT_KAPAK_ALGI},           // LID0, LID1
  {N_M, IN_WET_L, IK_SENSOR, OPT_SU},              {N_M, IN_WET_R, IK_SENSOR, OPT_SU},                  // WET0, WET1
  {N_R, IN_REAR_HATCH, IK_SENSOR, OPT_KAPAK_ALGI}, {N_R, IN_CHARGE_DOOR, IK_SENSOR, OPT_KAPAK_ALGI},    // LID0, LID1
};
// Fan çıkışı (FAN0): 2. turda emiş fanı + giriş SHT40 ön karttan ORTA karta taşındı (kontak K_FAN).
// Ön kartta fan yok; arka karttaki FAN0 yedektir (arka çıkış fanı, takılı değil).
inline int zoneFans(uint8_t zone) { return zone == N_F ? 0 : 1; }
// Hava sensörü (SHT40, setTemp idx 2): ortada giriş havası, arkada çıkış havası
constexpr uint8_t AIR_IN_NODE = N_M, AIR_OUT_NODE = N_R;

// Panel kontakları (yaylı pim blokları, kablo-demeti.md "2. tur"). Varlık pini: ped kartı bloğun bir pimini toprağa
// köprüler, kart o pimi yukarı çekmeyle okur (PNLx). ÖNERİ: K_RL / K_RR / K_PFR'de yedek pim var, ötekilere + 1 pim gerekir
// (can_protokol.md § 12). park: o panelden gelen park kanalları, port: o panelden beslenen LED çıkışı (−1 yok).
struct PanelDef {
  uint8_t zone, bit, park;
  int8_t port;
  const char* name;
};
constexpr PanelDef PANELS[] = {
  {N_F, 0, 0x00, 0, "K_PFL"}, {N_F, 1, 0x0F, -1, "K_PFR"},
  {N_M, 0, 0x00, 0, "K_L2"},  {N_M, 1, 0x03, 1, "K_L3L"}, {N_M, 2, 0x0C, 2, "K_L3R"}, {N_M, 3, 0x00, -1, "K_FAN"},
  {N_R, 0, 0x00, 0, "K_L4"},  {N_R, 1, 0x00, 1, "K_FL"},  {N_R, 2, 0x00, 2, "K_FR"},   {N_R, 3, 0x03, -1, "K_RL"}, {N_R, 4, 0x0C, -1, "K_RR"},
};
constexpr uint8_t PNL_FAN_BIT = 3;                 // orta kart: K_FAN (emiş fanı + giriş SHT40)
inline uint8_t zonePanelMask(uint8_t zone) {
  uint8_t m = 0;
  for (const PanelDef& p : PANELS) if (p.zone == zone) m |= (uint8_t)(1u << p.bit);
  return m;
}
// Takılı panel maskesinden takılı park kanalları
inline uint8_t panelParkMask(uint8_t zone, uint8_t present) {
  uint8_t m = 0x0F;
  for (const PanelDef& p : PANELS) if (p.zone == zone && !(present & (1u << p.bit))) m &= (uint8_t)~p.park;
  return m;
}

// Özellik bitleri (CAPS)
enum Feature : uint16_t { FT_DISPLAY = 1, FT_PARK = 2, FT_DRIVE_EN = 4, FT_IR_GUN = 8, FT_FAN_TACH = 16, FT_CHG_RING = 32, FT_PANEL_SENSE = 64,
                          FT_SADE_ISIK = 128,
                          FT_RADYO = 256, FT_IR_ALICI = 512 };   // sade ışık çıkışı (yalnız zone_m_tek; sade.h)
inline uint16_t zoneFeatures(uint8_t zone) {
  return (uint16_t)(FT_PARK | (zone == N_F ? (FT_DISPLAY | FT_IR_GUN) : zone == N_M ? (FT_DRIVE_EN | FT_FAN_TACH) : (FT_FAN_TACH | FT_CHG_RING)));
}
// Eklenti servolarının hepsi opsiyoneldir: başlangıç sürümünde bölge kartlarında servo yoktur (direksiyon: surus.h)
inline uint8_t servoMask(uint8_t zone, uint8_t ops) {
  uint8_t m = 0;
  for (const ServoDef& s : SERVOS) if (s.zone == zone && (s.ops & ops)) m |= (uint8_t)(1u << s.ch);
  return m;
}
inline int zoneServos(uint8_t zone, uint8_t ops = 0) {
  int n = 0;
  for (const ServoDef& s : SERVOS) if (s.zone == zone && (s.ops & ops)) n++;
  return n;
}
inline int zoneInputs(uint8_t zone, uint8_t ops = 0) {
  int n = 0;
  for (const InputDef& s : INPUTS) if (s.zone == zone && (!s.ops || (s.ops & ops))) n++;
  return n;
}
inline char zoneLetter(uint8_t zone) { return zone == N_F ? 'F' : zone == N_M ? 'M' : zone == N_R ? 'R' : '?'; }

}  // namespace bm
