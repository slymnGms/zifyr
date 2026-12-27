// Zifyr bölge veri yolu: CAN 2.0B, 500 kbit/s, 11 bit kimlik. Ayrıntı ve gerekçe: pi/can_protokol.md
// Saf C++ (Arduino yok): aygıt yazılımı ve masaüstü testleri aynı başlığı kullanır. Pi tarafındaki eşi
// pi/zifyr.py içindeki CAN_* sabitleridir; tests/test_can_protokol.py ikisini bu dosyayı okuyarak karşılaştırır.
#pragma once
#include <stddef.h>
#include <stdint.h>
#include <string.h>

namespace bm {

constexpr uint8_t PROTO_MAJOR = 1, PROTO_MINOR = 1;
constexpr uint8_t FW_MAJOR = 0, FW_MINOR = 4, FW_PATCH = 0;   // paket eklenince artır; pi/surum.json → kart_en_az, tests/test_koruma.py denetler

// Düğümler: kimliğin son 3 biti. Pi → bölge mesajlarında hedef (0 = hepsi), bölge → Pi mesajlarında kaynak.
enum Node : uint8_t { N_PI = 0, N_F = 1, N_M = 2, N_R = 3, N_TOOL = 7 };

// Kimlik = sınıf (3 bit, küçük = öncelikli) | işlev (5 bit) | düğüm (3 bit)
constexpr uint16_t canId(uint8_t cls, uint8_t fn, uint8_t node) { return (uint16_t)((cls << 8) | (fn << 3) | node); }
constexpr uint8_t idCls(uint16_t id) { return (id >> 8) & 7; }
constexpr uint8_t idFn(uint16_t id) { return (id >> 3) & 31; }
constexpr uint8_t idNode(uint16_t id) { return id & 7; }
constexpr uint16_t idBase(uint16_t id) { return id & 0x7F8; }

// Taban kimlikler (düğüm eklenir)
constexpr uint16_t ID_ESTOP       = 0x000;  // herkes → herkes   [neden, ayrıntı]
constexpr uint16_t ID_MODE_CMD    = 0x008;  // Pi → bölge         [mod, bayrak]
constexpr uint16_t ID_DRIVE_LOCK  = 0x010;  // bölge → Pi         [maske, ayrıntı]
constexpr uint16_t ID_HEARTBEAT   = 0x100;  // iki yön
constexpr uint16_t ID_SERVO_CMD   = 0x108;  // Pi → bölge         [kanal, konum ‰ u16, hız, zaman u16]
constexpr uint16_t ID_SERVO_CFG   = 0x110;  // Pi → bölge         [kanal, min µs u16, max µs u16, güvenli ‰ u16, bayrak]
constexpr uint16_t ID_OUTPUT_CMD  = 0x118;  // Pi → bölge         [çıkış, değer, süre ms u16]
constexpr uint16_t ID_PARK_CMD    = 0x120;  // Pi → bölge         [kip, kanal maskesi, menzil cm, dilim 0,1 ms, bayrak]
constexpr uint16_t ID_RADYO_YAY   = 0x128;  // Pi → ön            [radyo tipi, 5 bayt yük]  (radyo.h)
constexpr uint16_t ID_INPUT_EVT   = 0x200;  // bölge → Pi         [giriş, değer, zaman ms u16, ek u16]
constexpr uint16_t ID_PARK_DIST   = 0x208;  // bölge → Pi         [6 × 10 bit mesafe (2 mm), 4 bit sıra no]  (park.h)
constexpr uint16_t ID_RADYO       = 0x210;  // ön → Pi            [radyo tipi, gönderen u16, 5 bayt yük]: kimliği doğrulanmış paket
constexpr uint16_t ID_IR_VURUS    = 0x218;  // bölge → Pi         [vuranın kodu, sayaç, zaman ms u16]: kızılötesi alıcı (ir.h)
constexpr uint16_t ID_LED_BEGIN   = 0x300;  // Pi → bölge         [kare no, bayrak, taban no, uzunluk u16, crc16]
constexpr uint16_t ID_LED_DATA    = 0x308;  // Pi → bölge         [sıra, 7 bayt]
constexpr uint16_t ID_LED_SYNC    = 0x310;  // Pi → hepsi         [kare no]
constexpr uint16_t ID_LED_FX      = 0x318;  // Pi → bölge         [efekt, r, g, b, hız, ek]
constexpr uint16_t ID_ISIK_CMD    = 0x320;  // Pi → tek kart      [5 × düzey: far, stop, sol, sağ, geri]  (sade.h)
constexpr uint16_t ID_ISIK_CFG    = 0x328;  // Pi → tek kart      [takılı maske, kısılabilen maske, 5 × pin (0 = varsayılan)]
constexpr uint16_t ID_THERMAL     = 0x400;  // bölge → Pi         [kart i16, hava i16 (0,1 °C), fan, devir0 / 30, devir1 / 30, bayrak]
constexpr uint16_t ID_CHARGE      = 0x408;  // ayrıldı: şarj durumu şasi tarafında (Pi: GPIO 22 fiş pimi + INA226)
constexpr uint16_t ID_SERVO_STATE = 0x410;  // bölge → Pi         [kanal, konum ‰ u16, hedef ‰ u16, bayrak]
constexpr uint16_t ID_INPUT_STATE = 0x418;  // bölge → Pi         [bitler u16, kilit maskesi]
constexpr uint16_t ID_LED_STAT    = 0x420;  // bölge → Pi         [gösterilen no, mod, iyi u16, bozuk u16]
constexpr uint16_t ID_PARK_STAT   = 0x428;  // bölge → Pi         [sağlam, kirli, gürültü, çınlama (10 µs), çevrim u16, atılan, takılı]
constexpr uint16_t ID_PANEL_STAT  = 0x430;  // bölge → Pi         [takılı panel maskesi, izlenen panel maskesi, kit (yalnız arka kart)]
constexpr uint16_t ID_ISIK_STAT   = 0x438;  // tek kart → Pi      [takılan maske, istenen maske, hata, ayar özeti crc16]
constexpr uint16_t ID_RADYO_DURUM = 0x440;  // ön → Pi            [bayrak, STOP kipi, düğmeden beri 10 ms, ayar özeti crc16, alınan, geri çevrilen]
constexpr uint16_t ID_DTC_EVT     = 0x500;  // bölge → Pi         [kod u16, durum, sayı, değer i16, zaman sn u16]
constexpr uint16_t ID_DTC_CMD     = 0x508;  // Pi → bölge         [komut, kod u16]
constexpr uint16_t ID_DISP_LINE   = 0x510;  // Pi → ön            [satır << 4 | parça, 7 bayt UTF-8]
constexpr uint16_t ID_HELLO       = 0x600;  // bölge → Pi         [proto büyük, küçük, yazılım 3 bayt, donanım, bölge, sıfırlama nedeni]
constexpr uint16_t ID_CAPS        = 0x608;  // bölge → Pi         [piksel, segment, servo, giriş, harita crc16, özellik u16]
constexpr uint16_t ID_PAIR        = 0x610;  // Pi → bölge         [proto büyük, küçük, oturum, sonuç, opsiyonlar]
constexpr uint16_t ID_PARAM_SET   = 0x618;  // Pi → bölge         [anahtar, sıra, değer i16]
constexpr uint16_t ID_RESET       = 0x620;  // Pi → bölge         [0xB7, 0x4D]
constexpr uint16_t ID_RADYO_CFG   = 0x628;  // Pi → ön            [parça, 7 bayt]: radyo ayarı ve anahtarları (radyo.h RadyoKart::ayar)
constexpr uint16_t ID_DIAG_REQ    = 0x700;  // ayrıldı (servis aracı)
constexpr uint16_t ID_DIAG_RESP   = 0x708;  // ayrıldı

// Bölge durumu (kalp atışında)
enum ZoneState : uint8_t { ZS_BOOT = 0, ZS_WAIT = 1, ZS_RUN = 2, ZS_SAFE = 3, ZS_SERVICE = 4, ZS_BLACKOUT = 5, ZS_ESTOP = 6 };
enum PiState : uint8_t { PS_BOOT = 0, PS_RUN = 1, PS_SERVICE = 2, PS_SHUTDOWN = 3 };
enum PiFlag : uint8_t { PF_ARMED = 1, PF_LOCKED = 2, PF_PARK = 4, PF_ESTOP = 8 };
enum ZoneFlag : uint8_t { ZF_NEED_KEY = 1, ZF_DTC = 2, ZF_PAIRED = 4, ZF_ESTOP = 8, ZF_DRIVE_EN = 16, ZF_LED_LOCAL = 32 };
enum ModeCmd : uint8_t { MC_RUN = 0, MC_SAFE = 1, MC_BLACKOUT = 2, MC_SERVICE = 3 };
constexpr uint8_t MCF_CLEAR_ESTOP = 1;
enum PairResult : uint8_t { PAIR_OK = 0, PAIR_VERSION = 1, PAIR_FORGET = 2 };   // PAIR'in 4. baytı

// Sürüş kilidi nedenleri (DRIVE_LOCK maskesi)
enum Lock : uint8_t { LK_NOSE_HOOD = 2, LK_BODY_HOOD = 4, LK_OVERTEMP = 32, LK_ESTOP = 128 };   // bit 0 ayrıldı (şarj: Pi'de)

// Opsiyonlar: PAIR'in 5. baytı (Pi: config.json → opsiyon). Kart 0 ile açılır; kapalı opsiyonun girişi, servosu, ölçümü,
// arıza kodu yoktur (boş bırakılmış, yukarı çekili kapak pimi "kapak açık" sayılmaz).
enum Opsiyon : uint8_t {
  OPT_SHT40 = 1, OPT_SU = 2, OPT_KAPAK_ALGI = 4, OPT_SARJ_KAPAK_SERVO = 8, OPT_YUZGEC_SERVO = 16, OPT_HAVA_FRENI = 32, OPT_KALKAN = 64,
  OPT_SES = 128, OPT_HEPSI = 255
};
// PAIR'in 6. baytı (yoksa 0): ilk bayt doldu
enum OpsiyonEk : uint8_t { OPT2_DUSME = 1 };     // aşağı bakan mesafe sensörü (ön ve arka kart), PARK_DIST 5. yuva

// Girişler. Kartlarda olanlar harita.h INPUTS tablosunda; 1, 7, 8 ileride eklenecek donanım için ayrıldı.
enum Input : uint8_t {
  IN_MASTER = 0, IN_SERVICE = 1, IN_NOSE_HOOD = 2, IN_BODY_HOOD = 3, IN_DECK = 4, IN_REAR_HATCH = 5, IN_CHARGE_DOOR = 6,
  IN_CHG_STAT = 7, IN_CHG_FULL = 8, IN_WET_L = 9, IN_WET_R = 10, IN_COUNT = 11
};
enum InputKind : uint8_t { IK_BUTTON = 0, IK_SENSOR = 1 };
enum EvtValue : uint8_t { EV_OFF = 0, EV_ON = 1, EV_LONG = 2 };  // düğme: 1 kısa basış, 2 uzun (2 sn); algılayıcı: 1 etkin (kapak AÇIK), 0 değil

// Çıkışlar (OUTPUT_CMD)
enum Output : uint8_t { OUT_LASER = 0, OUT_IR_GUN = 1, OUT_FAN = 2, OUT_CHG_RING = 3, OUT_COUNT = 4 };
// Şarj portu ışık halkası (ZONE_R LED0 zincirinin son 8 pikseli; OUT_CHG_RING değeri). Pi yazmazsa kart kendi karar verir: kapak açıksa beyaz.
enum ChargeRing : uint8_t { CR_OFF = 0, CR_DOOR = 1, CR_CONNECTED = 2, CR_CHARGING = 3, CR_FULL = 4, CR_FAULT = 5, CR_COUNT = 6 };
constexpr int RING_PX = 8;

// Takılı kit (PANEL_STAT 3. bayt, yalnız arka kart): alt 2 bit kit, bit 7 "pedler okunuyor ve okuma oturdu".
// Uçlar: bit 0 = R_KIT A ucu (PIN_KIT0), bit 1 = B ucu (PIN_KIT1); kapalı anahtar = 1. En çok yönü kapatan kit iki anahtarı
// birden ister: kopan tel ya da kayan mıknatıs kiti olduğundan küçük gösterir, sensörler paneli engel sayar (güvenli taraf).
enum Kit : uint8_t { KIT_YOK = 0, KIT_GUC = 1, KIT_HIZ = 2, KIT_GIZLILIK = 3 };
constexpr uint8_t KITF_OKUNDU = 0x80;
constexpr uint32_t KIT_KARAR_MS = 500;         // okuma bu süre aynı kalmadan kabul edilmez (panel takılırken anahtarlar sırayla kapanır)

// Zaman aşımları (ms)
constexpr uint32_t PI_HB_MS = 100, ZONE_HB_MS = 200, PI_TIMEOUT_MS = 600, ZONE_TIMEOUT_MS = 1000;
constexpr uint32_t HELLO_MS = 500, SERVO_STALE_MS = 500, DISP_TTL_MS = 3000;
constexpr uint32_t PARK_TIMEOUT_MS = 200;      // Pi bu süre PARK_DIST almazsa o kartın sensörleri "bilinmiyor"

struct CanFrame {
  uint16_t id;
  uint8_t len;
  uint8_t d[8];
};

inline uint16_t rd16(const uint8_t* p) { return (uint16_t)(p[0] | (p[1] << 8)); }
inline void wr16(uint8_t* p, uint16_t v) { p[0] = v & 0xFF; p[1] = v >> 8; }

// CRC-16/CCITT-FALSE (çokterimli 0x1021, başlangıç 0xFFFF)
inline uint16_t crc16(const uint8_t* p, size_t n, uint16_t crc = 0xFFFF) {
  for (size_t i = 0; i < n; i++) {
    crc ^= (uint16_t)p[i] << 8;
    for (int b = 0; b < 8; b++) crc = (crc & 0x8000) ? (uint16_t)((crc << 1) ^ 0x1021) : (uint16_t)(crc << 1);
  }
  return crc;
}

// Arıza kodu H-NNN → 16 bit: üst 2 bit harf (P 0, C 1, B 2, U 3), alt 10 bit sayı (SAE J2012 düzeni gibi)
constexpr uint16_t dtc(char letter, uint16_t no) {
  return (uint16_t)(((letter == 'P' ? 0 : letter == 'C' ? 1 : letter == 'B' ? 2 : 3) << 10) | (no & 0x3FF));
}
inline void dtcText(uint16_t code, char out[6]) {
  uint16_t n = code & 0x3FF;
  out[0] = "PCBU"[(code >> 10) & 3];
  out[1] = '-';
  out[2] = (char)('0' + (n / 100) % 10);
  out[3] = (char)('0' + (n / 10) % 10);
  out[4] = (char)('0' + n % 10);
  out[5] = 0;
}
enum Severity : uint8_t { SEV_INFO = 0, SEV_WARN = 1, SEV_CRIT = 2 };       // B bilgi, U uyarı, K kritik
constexpr uint8_t DTC_ACTIVE = 1, DTC_STORED = 2;                            // durum baytı: bit 0–1, önem bit 2–3
enum DtcCmd : uint8_t { DC_REPORT = 1, DC_CLEAR_ONE = 2, DC_CLEAR_ALL = 3 };

// Bölge kartının kendi ürettiği kodlar (k = bölge − 1: ön 0, orta 1, arka 2). Tam tablo: can_protokol.md
constexpr uint16_t DTC_PI_SILENT = dtc('U', 22);
constexpr uint16_t DTC_CAN_ERR = dtc('U', 34);
constexpr uint16_t DTC_PROTO = dtc('U', 35);
constexpr uint16_t dtcHot(uint8_t k) { return dtc('P', 61 + k); }
constexpr uint16_t dtcCrit(uint8_t k) { return dtc('P', 64 + k); }
constexpr uint16_t dtcFan(uint8_t k) { return dtc('P', 67 + k); }
constexpr uint16_t dtcSensor(uint8_t k) { return dtc('P', 80 + k); }
constexpr uint16_t DTC_BODY_HOOD = dtc('B', 60);
constexpr uint16_t DTC_DECK = dtc('B', 61);
constexpr uint16_t DTC_NOSE_HOOD = dtc('B', 62);
constexpr uint16_t DTC_REAR_HATCH = dtc('B', 63);
constexpr uint16_t DTC_CHG_DOOR = dtc('B', 64);
constexpr uint16_t DTC_WET_L = dtc('B', 70);
constexpr uint16_t DTC_WET_R = dtc('B', 71);
constexpr uint16_t dtcPanel(uint8_t k) { return dtc('B', 65 + k); }          // panel takılı değil (bilgi; değer: eksik panel maskesi)

}  // namespace bm
