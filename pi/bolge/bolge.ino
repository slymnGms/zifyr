// Zifyr bölge kartı: ESP32-S3, tek kaynak; ön / orta / arka kart derleme bayrağıyla seçilir.
//   ZONE_F  ön / burun : V bandı + hava girişi (LED0, 70 piksel), IR tabancası + nişan LED'i, teşhis ekranı (0,91" SSD1306),
//                        ana anahtar düğmesi (Başlat / Durdur), park sensörleri F1…F4, USB-C konsol
//   ZONE_M  ANA KART   : kaput yarıkları (LED0, 58), sol solungaç + etek (LED1, 35), sağ etek + solungaç (LED2, 35), emiş fanı,
//                        yan park sensörleri; ayrıca Pi ↔ CAN USB köprüsü, direksiyon + ESC darbesi (bekçili), GPS, IMU, hall,
//                        GÜÇ KARTI ölçümleri, şarj vetosu ve ESC açma rölesi
//   ZONE_R  arka       : stop bandı + sonunda şarj portu ışık halkası (LED0, 50 + 8), sol / sağ yüzgeç (LED1 / LED2, 20 + 20),
//                        park sensörleri R1…R4
//   Opsiyonlar (Pi açınca, PAIR 5. bayt): burun kalkanı, hava freni, yüzgeç, şarj kapağı servoları; kapak algılayıcıları;
//                        su pedleri; SHT40 giriş / çıkış havası.
// Kanal tablosu: pinler.h ve ../../elektrik/fisler.md.
// Her kartta: CAN (500 kbit/s), fan + NTC, öbür kartların sıcaklığını dinleyen fan eğrisi, Pi'den bağımsız kalp atışı izleme ve güvenli durum.
// Mantığın tamamı src/ altındaki saf C++ çekirdekte (masaüstünde test edilir: masaustu/calistir.sh);
// bu dosya yalnız pinleri okur ve çekirdeğin sonuçlarını donanıma yazar. Protokol: ../can_protokol.md
//
// PlatformIO: pio run -e zone_f -t upload.  Arduino IDE: aşağıdaki satırlardan birini aç; kart "ESP32S3 Dev Module",
// "USB CDC On Boot: Enabled"; çekirdek 3.3.x; kütüphaneler FastLED 3.10.3, ön kart için U8g2 2.36.18.
// Durum: üç kart için de gerçek araç zinciriyle derlendi (2026-12-23), kartta DENENMEDİ; çekirdek testlidir. İlk deneme: masa-denemesi.md

// #define ZONE_F
// #define ZONE_M
// #define ZONE_R

#include <FastLED.h>
#include "driver/gpio.h"
#include "driver/twai.h"
#include "src/anakart.h"
#include "src/ir.h"
#include "src/tani.h"
#include "src/vl53.h"
#include "pinler.h"
#if defined(MASA)                              // masa denemesi: sensörler bilgisayardan gelir, motor ve direksiyon çıkışı hiç açılmaz
#include "src/masa.h"
#if defined(HAT_UART) || defined(ILK_DENEME)
#error "MASA yalnız zone_f_masa, zone_m_masa, zone_r_masa ortamlarıyla derlenir (../../simulasyon/masa.md)"
#endif
#endif
#include <Wire.h>
#if defined(RADYO)
#include <Preferences.h>
#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>
#endif
#if defined(ZONE_F)
#include <U8g2lib.h>
U8G2_SSD1306_128X32_UNIVISION_F_HW_I2C oled(U8G2_R0, U8X8_PIN_NONE);
bool oledOk = false;
#endif

using namespace bm;

#if defined(ZONE_M)
#include "esp_log.h"
#include "esp_task_wdt.h"
AnaKart ana;
Zone& zone = ana.zone;
#if defined(HAT_UART)
// Beyin kartı: Pi bağlantısı UART0'da. ROM ve panik yazısı da bu hattan çıkar; paketler COBS + CRC-16 taşır, yazı paket sayılmaz.
// Doğal USB yalnız servis kapısıdır: kimlik sorusuna cevap verir, sürüş paketi kabul etmez.
auto& piHat = Serial0;
const uint32_t HAT_HIZ = 921600;
// Yükleyici (../kart_yukle.py) yazılım dosyasında bu damgayı arar: beyin kartı ile Pi şeritli ANA KART birbirinin yazılımını almaz
#if defined(PI_SERIDI)
extern const char HAT_DAMGA[] __attribute__((used)) = "ZIFYR-SERIT-UART0-921600";      // üç kartlı araç
#else
extern const char HAT_DAMGA[] __attribute__((used)) = "ZIFYR-BEYIN-UART0-921600";
#endif
#else
auto& piHat = Serial;                          // ANA KART: Pi'ye USB
#endif
#else
Zone zone(ZONE_ID);
#endif

#if defined(MASA)
Masa masa(ZONE_ID);
void masaOku(uint32_t now) {                   // UART (kartın "UART" / "COM" girişi): satır komutları
  char o[64];
  for (int n = Serial0.available(); n > 0; n--) {
    const char c = masa.bayt((char)Serial0.read(), now);
    if (c == 'R') ESP.restart();
    if (c == '?') Serial0.write((const uint8_t*)o, (size_t)masa.kimlik(o, sizeof o));
#if defined(ZONE_M)
    if (c == 'H') Serial.printf("MASA %lu\n", (unsigned long)masa.sayi());
#endif
  }
}
#endif

Tani tani;                                    // kart üstü sarı ve kırmızı ışık (ZONE_F, ZONE_R)

// --- LED çıkışları ---------------------------------------------------------
CRGB port0[MAX_ZONE_PX], port1[MAX_ZONE_PX], port2[MAX_ZONE_PX];
CRGB* PORT_BUF[MAX_PORTS] = {port0, port1, port2};
int portLen[MAX_PORTS];

// --- Servo, fan (LEDC) -------------------------------------------------------
const int SERVO_PIN[MAX_SERVOS] = {PIN_SERVO0, PIN_SERVO1, PIN_SERVO2, PIN_SERVO3};
const int SERVO_BITS = 14, SERVO_HZ = 50, FAN_HZ = 25000, FAN_BITS = 8;
// Arduino-ESP32 çekirdeği 3.x pin, 2.x kanal ile çalışır
#if ESP_ARDUINO_VERSION_MAJOR >= 3
// Kanal açıkça verilir: ledcAttach boş kanalı kendi seçer ve ön kartta nişan LED'ini (1 kHz) servonun zamanlayıcısına (50 Hz) düşürür
void pwmAttach(int pin, int ch, int hz, int bits) { ledcAttachChannel(pin, hz, bits, ch); }
void pwmYaz(int pin, int, uint32_t duty) { ledcWrite(pin, duty); }
#else
void pwmAttach(int pin, int ch, int hz, int bits) { ledcSetup(ch, hz, bits); ledcAttachPin(pin, ch); }
void pwmYaz(int, int ch, uint32_t duty) { ledcWrite(ch, duty); }
#endif
// Yalnız değişince yazar: döngü saniyede binlerce kez döner, darbe donanımda kendiliğinden sürer
void pwmWrite(int pin, int ch, uint32_t duty) {
  static uint32_t son[8] = {~0u, ~0u, ~0u, ~0u, ~0u, ~0u, ~0u, ~0u};
  if (son[ch] == duty) return;
  son[ch] = duty;
  pwmYaz(pin, ch, duty);
}
enum { CH_STEER = 0, CH_ESC = 1, CH_SERVO0 = 0, CH_FAN = 4, CH_LASER = 6 };   // 2.x'te kanal çiftleri (0-1, 2-3, 4-5, 6-7) aynı zamanlayıcıyı paylaşır: frekansı farklı olanlar ayrı çiftte

// Kesme işlevleri static: PlatformIO static olmayanlara ön bildirim üretir, IRAM_ATTR iki kez yazılınca derleyici uyarır.
volatile uint32_t tachPulses = 0;             // FAN0 (orta kart: emiş fanı)
static void IRAM_ATTR onTach0() { tachPulses = tachPulses + 1; }

// --- Park sensörleri (4 tek hatlı dönüştürücü) --------------------------------
// YAPILACAK / DENENMEDİ: dönüştürücünün parça numarası ve hat protokolü tezgâhta doğrulanmadı (park-sensorleri.md § 12).
// Varsayılan protokol: kart hattı kısa süre düşüğe çeker (tetik), bırakır; dönüştürücü çınlama boyunca hattı düşük tutar,
// sonra her yankıda yeniden düşüğe çeker. Kenar zamanları kesmede micros() ile alınır; mesafe hesabı çekirdekte (src/park.h).
const int PARK_PIN[PARK_CH] = {PIN_PARK0, PIN_PARK1, PIN_PARK2, PIN_PARK3};
ParkYaka parkCap[PARK_CH];
uint8_t parkBusy = 0;
uint32_t parkT0 = 0, parkListen = 0, parkTrig = 0;
static void IRAM_ATTR parkEdge(int ch) {
  uint32_t t = micros();
  parkCap[ch].kenar(t, digitalRead(PARK_PIN[ch]));
}
static void IRAM_ATTR onPark0() { parkEdge(0); }
static void IRAM_ATTR onPark1() { parkEdge(1); }
static void IRAM_ATTR onPark2() { parkEdge(2); }
static void IRAM_ATTR onPark3() { parkEdge(3); }
void parkFire(uint8_t mask, bool shortPulse, uint16_t jitterUs, uint16_t listenUs) {
  if (jitterUs) delayMicroseconds(jitterUs);
  parkTrig = shortPulse ? 50 : 200;            // 2 periyot / 8 periyot (40 kHz)
  for (int c = 0; c < PARK_CH; c++) {
    if (!(mask & (1 << c)) || PARK_PIN[c] < 0) continue;
    parkCap[c].st = 0; parkCap[c].ring = 0; parkCap[c].echo = 0;
    digitalWrite(PARK_PIN[c], LOW);
  }
  delayMicroseconds(parkTrig);
  parkT0 = micros();
  for (int c = 0; c < PARK_CH; c++) {
    if (!(mask & (1 << c)) || PARK_PIN[c] < 0) continue;
    parkCap[c].t0 = parkT0;
    parkCap[c].st = 1;
    digitalWrite(PARK_PIN[c], HIGH);           // açık kolektör: bırak
  }
  parkBusy = mask;
  parkListen = listenUs;
}
void parkPoll() {
  if (!parkBusy || micros() - parkT0 < parkListen) return;
  for (int c = 0; c < PARK_CH; c++) {
    if (!(parkBusy & (1 << c))) continue;
    noInterrupts();
    uint32_t ring = PARK_PIN[c] < 0 ? 0 : parkCap[c].cinlama(digitalRead(PARK_PIN[c]), parkListen), echo = parkCap[c].echo;
    parkCap[c].st = 0;
    interrupts();
    zone.parkEcho((uint8_t)c, echo, ring);
  }
  parkBusy = 0;
}

// --- Panel kontakları: varlık pimleri (takılı = pim toprakta) ---------------------
const int PANEL_PIN[] = {PIN_PNL0, PIN_PNL1, PIN_PNL2, PIN_PNL3, PIN_PNL4};

// --- Girişler ----------------------------------------------------------------
struct Giris { int pin; uint8_t id; };        // ("Pin" adı FastLED'in) hepsi toprağa çeken anahtar / açık kolektör, dahili yukarı çekme
const Giris BUTTONS[] = {                       // etkin = pin düşük
#if defined(ZONE_F)
  {PIN_MASTER, IN_MASTER},
#endif
  {-1, 0}};
const Giris COVERS[] = {                        // mıknatıs anahtarı kapak kapalıyken toprağa çeker: etkin (AÇIK) = pin yüksek
#if defined(ZONE_F)
  {PIN_LID0, IN_NOSE_HOOD},
#elif defined(ZONE_M)
  {PIN_LID0, IN_BODY_HOOD}, {PIN_LID1, IN_DECK},
#elif defined(ZONE_R)
  {PIN_LID0, IN_REAR_HATCH}, {PIN_LID1, IN_CHARGE_DOOR},
#endif
  {-1, 0}};

// --- CAN ---------------------------------------------------------------------
void canBegin() {
  twai_general_config_t g = TWAI_GENERAL_CONFIG_DEFAULT((gpio_num_t)PIN_CAN_TX, (gpio_num_t)PIN_CAN_RX, TWAI_MODE_NORMAL);
  g.rx_queue_len = 128;                        // LED aktarımı sırasında FastLED.show() ≈ 4 ms sürer: ≈ 16 kare birikir
  g.tx_queue_len = 32;
  twai_timing_config_t t = TWAI_TIMING_CONFIG_500KBITS();
  twai_filter_config_t f = TWAI_FILTER_CONFIG_ACCEPT_ALL();
  twai_driver_install(&g, &t, &f);
  twai_start();
}

void canPoll(uint32_t now) {
  twai_message_t m;
  while (twai_receive(&m, 0) == ESP_OK) {
    if (m.extd || m.rtr) continue;
    CanFrame f;
    f.id = (uint16_t)m.identifier;
    f.len = m.data_length_code > 8 ? 8 : m.data_length_code;
    memset(f.d, 0, 8);
    memcpy(f.d, m.data, f.len);
    tani.kare();
#if defined(ZONE_M)
    ana.kopru.candan(f, now);
#else
    zone.onCan(f, now);
#endif
  }
  static uint32_t lastStatus = 0;
  if (now - lastStatus >= 200) {
    lastStatus = now;
    twai_status_info_t s;
    if (twai_get_status_info(&s) == ESP_OK) {
      bool off = s.state == TWAI_STATE_BUS_OFF;
      uint32_t err = s.tx_error_counter > s.rx_error_counter ? s.tx_error_counter : s.rx_error_counter;
      zone.setCanErrors(off, err > 255 ? 255 : (uint8_t)err);
      if (off) twai_initiate_recovery();
      else if (s.state == TWAI_STATE_STOPPED) twai_start();
    }
  }
}

bool canSend(const CanFrame& f) {
  twai_message_t m = {};
  m.identifier = f.id;
  m.data_length_code = f.len;
  memcpy(m.data, f.d, f.len);
  return twai_transmit(&m, 0) == ESP_OK;
}
void canFlush(uint32_t now) {
#if defined(ZONE_M)
  while (const CanFrame* f = ana.kopru.canBas()) {
    if (!canSend(*f)) break;                   // sürücü kuyruğu dolu: kare köprü kuyruğunda bekler
    ana.kopru.canGitti(now);
  }
#else
  (void)now;
  CanFrame f;
  while (zone.popTx(f)) canSend(f);            // kuyruk doluysa kare atılır: hepsi periyodik ya da yeniden istenebilir
#endif
}

// --- Ölçümler ----------------------------------------------------------------
int16_t readNtc(int pin) {
  if (pin < 0) return TEMP_NONE;
  uint32_t sum = 0;
  for (int i = 0; i < 8; i++) sum += analogRead(pin);
  return ntcDeciC((uint16_t)(sum / 8));
}

#if (defined(ZONE_F) || defined(ZONE_R)) && !defined(MASA)
// Aşağı bakan mesafe sensörü (vl53.h): yalnız "dusme" opsiyonu açıkken okunur. Susarsa setDusme çağrılmaz, Pi "arıza" görür.
// Genişleme fişinde (F_EK / R_EK, 3 SDA ve 4 SCL), ikinci I2C denetleyicisinde: bozuk ya da kopuk sensör ekranı ve SHT40'ı durduramaz.
struct DusmeYol {
  bool yaz8(uint8_t adr, uint8_t reg, uint8_t v) {
    Wire1.beginTransmission(adr);
    Wire1.write(reg);
    Wire1.write(v);
    return Wire1.endTransmission() == 0;
  }
  static bool oku(uint8_t adr, uint8_t reg, uint8_t* d, int n) {
    Wire1.beginTransmission(adr);
    Wire1.write(reg);
    if (Wire1.endTransmission(false) != 0 || Wire1.requestFrom((int)adr, n) != n) return false;
    for (int i = 0; i < n; i++) d[i] = (uint8_t)Wire1.read();
    return true;
  }
  bool oku8(uint8_t adr, uint8_t reg, uint8_t& v) { return oku(adr, reg, &v, 1); }
  bool oku16(uint8_t adr, uint8_t reg, uint16_t& v) { uint8_t d[2]; if (!oku(adr, reg, d, 2)) return false; v = (uint16_t)((d[0] << 8) | d[1]); return true; }
};
Vl53 dusmeOlcer;
void dusmePoll(uint32_t now) {
  static uint32_t son = 0;
  static bool acik = false;
  if (!zone.dusmeOn() || now - son < 5) return;
  son = now;
  if (!acik) {                                 // hat ancak opsiyon açılınca kurulur; kapalıyken uçlar boşta kalır
    acik = true;
    Wire1.begin(PIN_EK_SDA, PIN_EK_SCL);
    Wire1.setClock(400000);
    Wire1.setTimeOut(10);                      // kopuk hat döngüyü tutmasın
  }
  DusmeYol yol;
  int32_t mm = 0;
  if (dusmeOlcer.tik(now, yol, mm)) zone.setDusme(mm, now);
}
#endif
#if HAVA_SHT40
// SHT40 (0x44): 0xFD = yüksek doğruluklu ölçüm, 10 ms sonra 6 bayt; sıcaklık = −45 + 175 × ham / 65535
// Yalnız sht40 opsiyonu açıkken okunur.
bool shtPending = false;
uint32_t shtAt = 0;
void shtPoll(uint32_t now) {
  if (!shtPending) {
    Wire.beginTransmission(0x44);
    Wire.write(0xFD);
    if (Wire.endTransmission() == 0) { shtPending = true; shtAt = now; }
    else zone.setTemp(2, TEMP_NONE);
  } else if (now - shtAt >= 10) {
    shtPending = false;
    if (Wire.requestFrom(0x44, 6) == 6) {
      uint16_t raw = (uint16_t)(Wire.read() << 8);
      raw |= (uint16_t)Wire.read();
      while (Wire.available()) Wire.read();
      zone.setTemp(2, (int16_t)(-450 + (int32_t)1750 * raw / 65535));
    } else zone.setTemp(2, TEMP_NONE);
  }
}
#endif

#if defined(ZONE_F)
// --- IR tabancası: 38 kHz taşıyıcı ve kare RMT donanımında üretilir, döngü beklemez ---------
bool irOk = false;
void irKur() {
  pinMode(PIN_IR_TX, OUTPUT);
  digitalWrite(PIN_IR_TX, LOW);                // LED boşta sönük
  irOk = rmtInit(PIN_IR_TX, RMT_TX_MODE, RMT_MEM_NUM_BLOCKS_1, 1000000) && rmtSetCarrier(PIN_IR_TX, true, false, 38000, 0.33f);
}
void irAt(uint8_t kod, uint32_t now) {
  static uint32_t son = 0;
  static rmt_data_t veri[IR_DARBE];            // gönderim bitene kadar yerinde kalmalı
  if (!irOk || (son && now - son < IR_ARA_MS) || !rmtTransmitCompleted(PIN_IR_TX)) return;
  son = now;
  IrDarbe d[IR_DARBE];
  irKare(kod, d);
  for (int i = 0; i < IR_DARBE; i++) {
    veri[i].level0 = 1; veri[i].duration0 = d[i].acik_us;
    veri[i].level1 = 0; veri[i].duration1 = d[i].kapali_us;
  }
  rmtWriteAsync(PIN_IR_TX, veri, IR_DARBE);
}
#endif

#if defined(IR_ALICI)
// --- Kızılötesi alıcı: her kenarın süresi kesmede kuyruğa girer, döngüde çözülür. Çıkış karede DÜŞÜK --------------------
volatile uint16_t irSure[128];
volatile uint8_t irBas = 0;
uint8_t irSon = 0;
IrCoz irCoz;
void IRAM_ATTR irKenar() {
  static uint32_t once = 0;
  const uint32_t us = micros(), fark = us - once;
  once = us;
  const uint16_t sure = fark > 0x7FFF ? 0x7FFF : (uint16_t)fark;
  irSure[irBas] = (uint16_t)(sure | (digitalRead(PIN_IR_ALICI) ? 0x8000 : 0));    // şimdi yüksekse biten düzey "ışık vardı"
  irBas = (uint8_t)((irBas + 1) & 127);
}
void irAliciKur() { pinMode(PIN_IR_ALICI, INPUT_PULLUP); attachInterrupt(digitalPinToInterrupt(PIN_IR_ALICI), irKenar, CHANGE); zone.enableIrAlici(); }
void irAliciOku(uint32_t now) {
  while (irSon != irBas) {
    const uint16_t s = irSure[irSon];
    irSon = (uint8_t)((irSon + 1) & 127);
    if (irCoz.darbe(s & 0x8000, s & 0x7FFF)) zone.irVurus(irCoz.kod(), now);
  }
}
#endif

#if defined(RADYO)
// --- ESP-NOW: yalnız bayt taşır, kural src/radyo.h'de. Gelen paket Wi-Fi görevinden kuyruğa, oradan ana döngüye geçer ---------
QueueHandle_t radyoKuyruk = nullptr;
struct RadyoHam { uint8_t d[RD_BOY]; };
void radyoGeldi(const esp_now_recv_info_t*, const uint8_t* d, int n) {
  RadyoHam h;
  if (!radyoBizim(d, n)) return;
  memcpy(h.d, d, RD_BOY);
  xQueueSend(radyoKuyruk, &h, 0);
}
void radyoKur() {
  Preferences p;                               // açılış sayısı: tekrar koruması bununla geri gitmez
  p.begin("radyo", false);
  const uint32_t n = p.getUInt("acilis", 0) + 1;
  const bool yazildi = p.putUInt("acilis", n) == 4;
  p.end();
  radyoKuyruk = xQueueCreate(16, sizeof(RadyoHam));
  WiFi.mode(WIFI_STA);
  if (!yazildi || !radyoKuyruk || esp_now_init() != ESP_OK) return;      // radyo "yok" bildirilir; Pi düğme eşliyse sürüşü kilitler
  esp_now_register_recv_cb(radyoGeldi);
  esp_now_peer_info_t e = {};
  memset(e.peer_addr, 0xFF, 6);
  if (esp_now_add_peer(&e) != ESP_OK) return;
  zone.radyo().basla(n);
}
void radyoTasi() {
  static const uint8_t HEPSI[6] = {255, 255, 255, 255, 255, 255};
  static uint8_t kanal = 0;
  if (!zone.radyo().var()) return;
  if (zone.radyo().kanal() && zone.radyo().kanal() != kanal && esp_wifi_set_channel(zone.radyo().kanal(), WIFI_SECOND_CHAN_NONE) == ESP_OK) kanal = zone.radyo().kanal();
  RadyoHam h;
  while (xQueueReceive(radyoKuyruk, &h, 0) == pdTRUE) zone.radyo().hava(h.d, RD_BOY);
  while (zone.radyo().popHava(h.d)) esp_now_send(HEPSI, h.d, RD_BOY);
}
#endif

#if defined(ZONE_M)
// --- ANA KART: sürüş darbesi, hall, IMU, GPS, GÜÇ KARTI -------------------------
void surusYaz() {
  // Önce darbe, sonra izin; kapatırken ters sıra: tampon hiçbir zaman eski darbeyle açılmaz
  const bool acik = ana.surus.acik();
  if (!acik) digitalWrite(PIN_DRIVE_EN, HIGH);
  pwmWrite(PIN_STEER, CH_STEER, (uint32_t)ana.direksiyonUs() * (1UL << SERVO_BITS) / 20000UL);
  pwmWrite(PIN_ESC, CH_ESC, (uint32_t)ana.gazUs() * (1UL << SERVO_BITS) / 20000UL);
  if (acik) digitalWrite(PIN_DRIVE_EN, LOW);
}
volatile uint32_t hallN = 0, hallSon = 0, hallAra = 0;
static void IRAM_ATTR onHall() {
  uint32_t t = micros();
  if (hallN && t - hallSon < 1500) return;     // titreşim
  if (hallN) hallAra = t - hallSon;
  hallSon = t;
  hallN = hallN + 1;
}
bool i2cYaz(uint8_t adr, uint8_t reg, const uint8_t* d, int n) {
  Wire.beginTransmission(adr);
  Wire.write(reg);
  for (int i = 0; i < n; i++) Wire.write(d[i]);
  return Wire.endTransmission() == 0;
}
bool i2cOku(uint8_t adr, uint8_t reg, uint8_t* d, int n) {
  Wire.beginTransmission(adr);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0 || Wire.requestFrom((int)adr, n) != n) return false;
  for (int i = 0; i < n; i++) d[i] = (uint8_t)Wire.read();
  return true;
}
struct WireYol {                               // isi.h için: 16 bitlik yazmaç, büyük uç
  bool yaz16(uint8_t adr, uint8_t reg, uint16_t v) { const uint8_t d[2] = {(uint8_t)(v >> 8), (uint8_t)v}; return i2cYaz(adr, reg, d, 2); }
  bool oku16(uint8_t adr, uint8_t reg, uint16_t& v) { uint8_t d[2]; if (!i2cOku(adr, reg, d, 2)) return false; v = (uint16_t)((d[0] << 8) | d[1]); return true; }
};
int16_t be16(const uint8_t* p) { return (int16_t)((p[0] << 8) | p[1]); }
bool imuVar = false;
bool imuKur() {                                // MPU-6050: uyan, 44 Hz süzgeç, ± 500 °/sn, ± 4 g
  const uint8_t a = 0x00, b = 0x03, c = 0x08;
  return i2cYaz(0x68, 0x6B, &a, 1) && i2cYaz(0x68, 0x1A, &b, 1) && i2cYaz(0x68, 0x1B, &c, 1) && i2cYaz(0x68, 0x1C, &c, 1);
}
void navYolla(uint32_t now) {                  // IMU 250 Hz okunur (savrulma.h), Pi'ye her 10 ms'de son örnek gider
  static uint32_t son = 0, dene = 0, oku = 0;
  static ImuHam h = {false, {0, 0, 0, 0, 0, 0}};
  if (now - oku < 4) return;
  oku = now;
  if (!imuVar && now - dene >= 1000) { dene = now; imuVar = imuKur(); }
  h.var = false;
  uint8_t b[14];
  if (imuVar) {
    if (i2cOku(0x68, 0x3B, b, 14)) {
      h.var = true;
      for (int i = 0; i < 3; i++) { h.v[i] = be16(b + 2 * i); h.v[3 + i] = be16(b + 8 + 2 * i); }
    } else imuVar = false;
  }
  noInterrupts();
  HallHam hh = {hallN, hallAra, hallN ? micros() - hallSon : 0xFFFFFFFFu};
  interrupts();
  ana.imuHizli(h, hh, now, micros());
  if (now - son < 10) return;
  son = now;
  ana.nav(h, hh);
}
// INA226 (0x41) + ADS1115 (0x48, tek çevrim, kanal başına 25 ms) + TCA9534 (0x20: P0 = şarjı kes, P1 = ölçüm bölücülerini aç,
// P5 = ESC düğme rölesi çıkış; P2 6 V hazır, P3 ESC_P, P4 CHG_P, P6 ESC açık giriş). Her yonga kendi başına kurulur:
// birinin susması öbürlerini durdurmaz. Hiçbiri yoksa (GÜÇ KARTI'sız ilk deneme) Pi'ye güç paketi gitmez: "ölçülmüyor" görünür.
void gucYolla(uint32_t now) {
  static uint32_t son = 0;
  static uint8_t kanal = 0, tca = 0;
  static bool inaKur = false, tcaKur = false, ads = true;
  static GucHam g = {};
  static IsiOlcer isi;                                                     // motor ve ESC sıcaklığı: ikinci ADS1115, 0x49 (isi.h)
  if (now - son < 25) return;
  son = now;
  WireYol yol;
  isi.tik(now, yol);
  uint8_t b[2];
  if (!inaKur) {
    const uint8_t ina[2] = {0x45, 0x27};                                  // 16 örnek ortalama, 1,1 ms
    inaKur = i2cYaz(0x41, 0x00, ina, 2);
  }
  // Önce çıkış yazmacı, sonra yön: kart sıfırlandıysa basılı kalmış röle de burada bırakılır
  const uint8_t cikis = ana.tcaCikis();
  if (!tcaKur) {
    const uint8_t yon = 0xDC;                                              // P0, P1, P5 çıkış
    tcaKur = i2cYaz(0x20, 0x01, &cikis, 1) && i2cYaz(0x20, 0x03, &yon, 1);
    tca = cikis;
  } else if (cikis != tca) {
    if (i2cYaz(0x20, 0x01, &cikis, 1)) tca = cikis; else tcaKur = false;   // yazılamadı: sonraki turda baştan
  }
  uint8_t giris = 0;
  const bool tcaVar = tcaKur && i2cOku(0x20, 0x00, &giris, 1);
  if (!tcaVar) tcaKur = false;
  ana.gucGiris(tcaVar, giris, now);

  if (i2cOku(0x48, 0x00, b, 2)) g.adc[kanal] = be16(b); else ads = false;
  kanal = (uint8_t)((kanal + 1) & 3);
  if (kanal == 0) {
    g.ads = ads;
    ads = true;
    uint8_t s[2], v[2];
    g.ina = inaKur && i2cOku(0x41, 0x01, s, 2) && i2cOku(0x41, 0x02, v, 2);
    if (g.ina) { g.sont = be16(s); g.hat = (uint16_t)be16(v); } else inaKur = false;
    const bool isiVar = isi.var(now);
    ana.isi(isiVar, isi.ham(0, now), isi.ham(1, now), isi.ham(2, now));
    if (g.ina || g.ads || tcaVar || isiVar) ana.guc(g);
  }
  const uint8_t c[2] = {(uint8_t)(0xC3 | (kanal << 4)), 0x83};             // AINk–GND, ± 4,096 V, tek çevrim, 128 örnek/sn
  if (!i2cYaz(0x48, 0x01, c, 2)) ads = false;
}
void gpsYolla(uint32_t now) {
  static const uint32_t HIZ[] = {9600, 38400, 115200};
  static int hiz = -1, n = 0;
  static uint32_t iyi = 0;
  static char s[100];
  if (hiz < 0 || now - iyi > 4000) {           // 4 sn anlamlı satır yok: öbür hızı dene
    hiz = (hiz + 1) % 3;
    iyi = now;
    n = 0;
    Serial1.end();
    Serial1.begin(HIZ[hiz], SERIAL_8N1, PIN_GNSS_RX, PIN_GNSS_TX);
  }
  while (Serial1.available()) {
    char c = (char)Serial1.read();
    if (c == '$') n = 0;
    if (c == '\r' || c == '\n') {
      if (n > 6 && s[0] == '$' && s[1] == 'G') {
        iyi = now;
        if (!strncmp(s + 3, "GGA", 3) || !strncmp(s + 3, "RMC", 3)) ana.nmea(s, n);
      }
      n = 0;
    } else if (n < (int)sizeof s) s[n++] = c;
  }
}
void anaKur() {
  // İlk iş: gaz kapalı. Sıfırlamadan buraya kadar hat zaten 10 kΩ ile yukarıda (kapalı).
  // Düzey pinMode'dan ÖNCE yazılmalı. Çekirdek 3.x'te digitalWrite, pinMode görmemiş pini yok sayar: hatlar bir an düşük
  // çıkardı (DRIVE_EN açık, PWR_KILL_N çekili). gpio_set_level her sürümde yazar.
  gpio_set_level((gpio_num_t)PIN_DRIVE_EN, 1);
  pinMode(PIN_DRIVE_EN, OUTPUT);
  gpio_set_level((gpio_num_t)PIN_KILL, 1);
  pinMode(PIN_KILL, OUTPUT_OPEN_DRAIN);
  pinMode(PIN_KALP, OUTPUT);
  esp_log_level_set("*", ESP_LOG_NONE);        // ESP-IDF günlüğü de bu USB'ye yazılır (ör. her I2C NACK'inde) ve paketleri bozar
  pinMode(PIN_CHG_PRESENT, INPUT_PULLUP);
  pinMode(PIN_HALL, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(PIN_HALL), onHall, FALLING);
  if (PIN_WET0 >= 0) pinMode(PIN_WET0, INPUT);  // 1 MΩ kartta
  if (PIN_WET1 >= 0) pinMode(PIN_WET1, INPUT);
#if !defined(MASA)
  pwmAttach(PIN_STEER, CH_STEER, SERVO_HZ, SERVO_BITS);
  pwmAttach(PIN_ESC, CH_ESC, SERVO_HZ, SERVO_BITS);
#endif
  Wire.begin(PIN_SDA, PIN_SCL);
  Wire.setClock(400000);
  Wire.setTimeOut(10);                         // kopuk hat döngüyü tutmasın
}
// Döngü takılırsa darbe donanımda sürmeye devam eder: bekçi zamanlayıcı kartı sıfırlar, DRIVE_EN dirençle kapanır.
void bekciKur() {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  esp_task_wdt_config_t c = {};
  c.timeout_ms = 500;
  c.trigger_panic = true;
  if (esp_task_wdt_reconfigure(&c) != ESP_OK) esp_task_wdt_init(&c);
#else
  esp_task_wdt_init(1, true);                  // 2.x en az 1 sn verir: ANA KART için çekirdek 3.x önerilir
#endif
  esp_task_wdt_add(NULL);
}
#endif

#if defined(SADE_ISIK)
// Sade ışık çıkışı: kanal takılana kadar pin yüksek dirençli kalır (sürücü katındaki 100 kΩ lambayı sönük tutar). Direksiyon ve gaz
// 50 Hz ile zamanlayıcı 0'dadır (kanal 0, 1); ışıklar kanal 2–6'yı kullanır, onların zamanlayıcısına düşmez.
const int CH_SADE0 = 2, SADE_HZ = 1000;
void sadeYaz() {
  static int pin[SK_N] = {-1, -1, -1, -1, -1};
  static int son[SK_N] = {-1, -1, -1, -1, -1};
  for (uint8_t k = 0; k < SK_N; k++)            // önce bırakılanlar: bir pin bir kanaldan öbürüne geçebilir
    if (pin[k] >= 0 && pin[k] != zone.sade().pin(k)) {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
      ledcDetach(pin[k]);
#else
      ledcDetachPin(pin[k]);
#endif
      pinMode(pin[k], INPUT);
      pin[k] = -1;
    }
  for (uint8_t k = 0; k < SK_N; k++) {
    if (zone.sade().pin(k) < 0) continue;
    if (pin[k] < 0) { pin[k] = zone.sade().pin(k); son[k] = -1; pwmAttach(pin[k], CH_SADE0 + k, SADE_HZ, 8); }
    if (son[k] == zone.sade().gorev(k)) continue;
    son[k] = zone.sade().gorev(k);
    pwmYaz(pin[k], CH_SADE0 + k, son[k] == 255 ? 256 : son[k]);      // 256: kesintisiz açık
  }
}
#endif

void setup() {
#if defined(ZONE_M)
  anaKur();
  piHat.setRxBufferSize(4096);
  piHat.setTxBufferSize(4096);
#endif
#if defined(HAT_UART)
  piHat.begin(HAT_HIZ, SERIAL_8N1, PIN_HAT_RX, PIN_HAT_TX);
  piHat.setRxFIFOFull(64);                       // 128 baytlık donanım kuyruğu yarıdayken kesme: 0,69 ms pay (varsayılan 120'de 87 µs)
  piHat.write((uint8_t)0);                       // açılış yazısı ilk paketle birleşmesin
#endif
  Serial.begin(115200);
#if defined(MASA)
  Serial0.setRxBufferSize(2048);
  Serial0.setTxBufferSize(1024);
  Serial0.begin(MASA_HIZ);
#endif
#if defined(ZONE_M)
  Serial.setTxTimeoutMs(0);                    // Pi okumuyorsa bekleme
#endif
  analogReadResolution(12);
  for (int p = 0; p < MAX_PORTS; p++) portLen[p] = chainPixels(ZONE_ID, p);
  // FastLED pin numarası derleme zamanı sabiti ister
  if (portLen[0]) FastLED.addLeds<WS2812B, PIN_LED0, COLOR_ORDER>(port0, portLen[0]);
#if PIN_LED1 >= 0
  if (portLen[1]) FastLED.addLeds<WS2812B, PIN_LED1, COLOR_ORDER>(port1, portLen[1]);
#endif
#if PIN_LED2 >= 0
  if (portLen[2]) FastLED.addLeds<WS2812B, PIN_LED2, COLOR_ORDER>(port2, portLen[2]);
#endif
  // Son emniyet: hat başına sınırı Pi uygular (encode); burada kartın bütün pikselleri tam beyaz varsayılır
  FastLED.setMaxPowerInVoltsAndMilliamps(5, 60UL * (zonePixels(ZONE_ID) + (ZONE_ID == N_R ? RING_PX : 0)));
  FastLED.clear(true);

  for (int c = 0; c < MAX_SERVOS; c++)
    if (SERVO_PIN[c] >= 0) pwmAttach(SERVO_PIN[c], CH_SERVO0 + c, SERVO_HZ, SERVO_BITS);
  if (PIN_FAN0_PWM >= 0) {
    pwmAttach(PIN_FAN0_PWM, CH_FAN, FAN_HZ, FAN_BITS);
    if (FAN_TACH && PIN_FAN0_TACH >= 0) {
      pinMode(PIN_FAN0_TACH, INPUT_PULLUP);
      attachInterrupt(digitalPinToInterrupt(PIN_FAN0_TACH), onTach0, FALLING);
    }
  }
  zone.setHasTach(FAN_TACH);
#if defined(ILK_DENEME)
  zone.setParkVar(false);
#endif
#if defined(SADE_ISIK)
  zone.enableSade();
#endif
  void (*const parkIsr[PARK_CH])() = {onPark0, onPark1, onPark2, onPark3};
  for (int c = 0; c < PARK_CH; c++) {
    if (PARK_PIN[c] < 0) continue;
    // Çıkış + giriş aynı pinde; hat 4,7 kΩ ile yukarı çekili. Dahili direnç boş kanalı yukarıda tutar (sahte kenar üretmesin)
    pinMode(PARK_PIN[c], OUTPUT_OPEN_DRAIN | PULLUP);
    digitalWrite(PARK_PIN[c], HIGH);
    attachInterrupt(digitalPinToInterrupt(PARK_PIN[c]), parkIsr[c], CHANGE);
  }
  for (int pin : PANEL_PIN) if (pin >= 0) pinMode(pin, INPUT_PULLUP);
  if (PIN_KIT0 >= 0 && PIN_KIT1 >= 0) { pinMode(PIN_KIT0, INPUT_PULLUP); pinMode(PIN_KIT1, INPUT_PULLUP); }
  for (const Giris& b : BUTTONS) if (b.pin >= 0) pinMode(b.pin, INPUT_PULLUP);
  for (const Giris& c : COVERS) if (c.pin >= 0) pinMode(c.pin, INPUT_PULLUP);
#if defined(ZONE_F)
  pwmAttach(PIN_LASER, CH_LASER, 1000, 8);
  irKur();
  pinMode(PIN_BTN_LED, OUTPUT);
  Wire.begin(PIN_SDA, PIN_SCL);
  Wire.setClock(400000);
  Wire.setTimeOut(10);                         // takılan hat döngüyü tutmasın
  Wire.beginTransmission(0x3C);
  oledOk = Wire.endTransmission() == 0;
  if (oledOk) { oled.begin(); oled.enableUTF8Print(); }
#endif
#if defined(ZONE_R)
  Wire.begin(PIN_SDA, PIN_SCL);
  Wire.setTimeOut(10);
#endif
  canBegin();
#if defined(ZONE_M)
#if defined(HAT_UART)
  ana.uartHat();
#endif
  ana.begin(millis(), (uint8_t)esp_reset_reason());
  bekciKur();
#else
  zone.begin(millis(), (uint8_t)esp_reset_reason());
#if defined(IR_ALICI)
  irAliciKur();
#endif
#if defined(RADYO)
  radyoKur();
#endif
  tani.begin(millis());
  if (PIN_TANI_VERI >= 0) { pinMode(PIN_TANI_VERI, OUTPUT); pinMode(PIN_TANI_ARIZA, OUTPUT); }
#endif
}

void loop() {
  uint32_t now = millis();
#if defined(ZONE_M)
  esp_task_wdt_reset();
  // Dış bekçinin nabzı: yalnız burada, tur başına bir kez. Kesmeye ya da ayrı göreve taşınmaz: döngü takılınca durmalı.
  static bool kalp = false;
  static uint32_t turBas = now;
  digitalWrite(PIN_KALP, (kalp = !kalp) ? HIGH : LOW);
  ana.tur(now - turBas);
  turBas = now;
  for (int n = piHat.available(); n > 0; n--) ana.usbBayt((uint8_t)piHat.read(), now);
#endif
  canPoll(now);
#if defined(IR_ALICI)
  irAliciOku(now);
#endif
#if defined(RADYO)
  radyoTasi();
#endif
#if defined(MASA)
  // Pinler okunmaz ve sürülmez: ölçümler satırdan gelir, çıkışlar satırla döner. DRIVE_EN açılıştaki gibi kapalı kalır
  static uint32_t masaTur = now;
  const uint32_t masaMs = now - masaTur;
  masaTur = now;
  masaOku(now);
  masa.bolge(zone, now);
#if defined(ZONE_M)
  masa.ana(ana, now);
  ana.step(now);
  uint8_t usb[256];
  while (int yer = min((int)sizeof usb, (int)piHat.availableForWrite())) {
    int n = ana.usbOku(usb, yer);
    if (!n) break;
    piHat.write(usb, (size_t)n);
  }
#else
  zone.step(now);
#endif
  masa.park(zone, now);
  char satir[512];
#if defined(ZONE_M)
  const AnaKart* anaKart = &ana;
#else
  const AnaKart* anaKart = nullptr;
#endif
  if (Serial0.availableForWrite() >= (int)sizeof satir)
    if (int n = masa.rapor(satir, sizeof satir, zone, anaKart, masaMs, now)) Serial0.write((const uint8_t*)satir, (size_t)n);
#else
  parkPoll();

  // Girişler: 2 ms'de bir (titreşim süzgeci çekirdekte)
  static uint32_t lastIn = 0;
  if (now - lastIn >= 2) {
    lastIn = now;
    for (const Giris& b : BUTTONS) if (b.pin >= 0) zone.setInput(b.id, digitalRead(b.pin) == LOW, now);
    for (const Giris& c : COVERS) if (c.pin >= 0) zone.setInput(c.id, digitalRead(c.pin) == HIGH, now);
#if defined(ZONE_M)
    if (PIN_WET0 >= 0) zone.setInput(IN_WET_L, digitalRead(PIN_WET0) == LOW, now);
    if (PIN_WET1 >= 0) zone.setInput(IN_WET_R, digitalRead(PIN_WET1) == LOW, now);
    ana.sarjFisi(digitalRead(PIN_CHG_PRESENT) == LOW);
#endif
  }
  // Panel kontakları: 50 ms'de bir. Varlık pimi olmayan kontak "izlenmiyor" bildirilir (çekirdek takılı sayar).
  static uint32_t lastPanel = 0;
  if (now - lastPanel >= 50) {
    lastPanel = now;
    uint8_t present = 0, known = 0;
    for (int i = 0; i < (int)(sizeof(PANEL_PIN) / sizeof(PANEL_PIN[0])); i++) {
      if (PANEL_PIN[i] < 0) continue;
      known |= (uint8_t)(1 << i);
      if (digitalRead(PANEL_PIN[i]) == LOW) present |= (uint8_t)(1 << i);
    }
    zone.setPanels(present, known);
    // Kit tanıma pedleri (R_KIT): araç tarafındaki manyetik anahtar ucu toprağa çeker, kapalı anahtar = düşük
    if (PIN_KIT0 >= 0 && PIN_KIT1 >= 0)
      zone.setKit((uint8_t)((digitalRead(PIN_KIT0) == LOW ? 1 : 0) | (digitalRead(PIN_KIT1) == LOW ? 2 : 0)), true);
  }
  // Sıcaklık: saniyede 4 kez; fan devri: saniyede bir
  static uint32_t lastSlow = 0, lastTach = 0;
  if (now - lastSlow >= 250) {
    lastSlow = now;
    zone.setTemp(0, readNtc(PIN_NTC0));
    zone.setTemp(1, readNtc(PIN_NTC1));        // ikinci NTC (ortada kat üstü hava); yoksa TEMP_NONE
  }
#if defined(ZONE_F) || defined(ZONE_R)
  dusmePoll(now);
#endif
#if HAVA_SHT40
  static uint32_t lastSht = 0;
  if ((zone.options() & OPT_SHT40) && (shtPending || now - lastSht >= 1000)) { if (!shtPending) lastSht = now; shtPoll(now); }
#endif
  if (FAN_TACH && PIN_FAN0_TACH >= 0 && now - lastTach >= 1000) {
    noInterrupts();
    uint32_t n = tachPulses;
    tachPulses = 0;
    interrupts();
    zone.setFanRpm(0, (uint16_t)(n * 60000UL / FAN_PULSES_PER_REV / (now - lastTach)));
    lastTach = now;
  }

#if defined(ZONE_M)
  navYolla(now);
  gucYolla(now);
  gpsYolla(now);
  ana.step(now);
  surusYaz();
  if (ana.gucKes(now)) digitalWrite(PIN_KILL, LOW);
  uint8_t usb[256];
  while (int yer = min((int)sizeof usb, (int)piHat.availableForWrite())) {
    int n = ana.usbOku(usb, yer);
    if (!n) break;
    piHat.write(usb, (size_t)n);                 // yer kadar yazılır: beklemez
  }
#if !defined(HAT_UART)                         // UART Pi olsa da olmasa da boşalır: temizleme gerekmez
  // Pi yokken USB tamponu dolar ve Serial.write hiç çağrılmaz; HWCDC bağlantıyı yalnız write içinde yeniden kurar.
  // 250 ms yer açılmazsa eski baytları at: Pi sonradan takılınca akış başlar, bayat paket gitmez.
  static uint32_t usbYer = 0;
  if (Serial.availableForWrite() > 0) usbYer = now;
  else if (now - usbYer >= 250) { usbYer = now; Serial.flush(); }
#endif
#else
  zone.step(now);
#endif
#endif                                         // MASA
  canFlush(now);
  if (PIN_TANI_VERI >= 0) {
    tani.step(now, taniSayi(zone.dtcs()), zone.state() == ZS_BLACKOUT);
    digitalWrite(PIN_TANI_VERI, tani.veri() ? HIGH : LOW);
    digitalWrite(PIN_TANI_ARIZA, tani.ariza() ? HIGH : LOW);
  }
  // Park: çekirdek yeni dilimde ateşlenecek kanalları verir (dilim Pi saatinden: üç kart eşzamanlı)
#if !defined(MASA)
  if (uint8_t fire = zone.popParkFire()) parkFire(fire, zone.parkShortPulse(), zone.parkJitterUs(), zone.parkListenUs());
#endif

  const bool halkaDirty = zone.ringDirty();      // halka stop bandı zincirinin sonunda: ikisinden biri değişince zincir baştan yazılır
  const bool ledDirty = zone.pixelsDirty() || halkaDirty;
  if (ledDirty) {
    uint8_t rgb[3 * MAX_ZONE_PX];
    for (int p = 0; p < MAX_PORTS; p++) {
      int n = fillChain(ZONE_ID, p, zone.pixels(), zone.ringPixels(), rgb);
      for (int k = 0; k < n; k++) PORT_BUF[p][k] = CRGB(rgb[3 * k], rgb[3 * k + 1], rgb[3 * k + 2]);
    }
  }
  // FastLED.show() ≈ 4 ms sürer: yankı dinlenirken beklet (RMT kesmeleri kenar zamanını kaydırmasın)
  static bool ledPending = false;
  ledPending = ledPending || ledDirty;
  if (ledPending && !parkBusy) { FastLED.show(); ledPending = false; }
#if !defined(MASA)
  for (int c = 0; c < MAX_SERVOS; c++) {
    if (SERVO_PIN[c] < 0) continue;
    uint32_t us = zone.servoUs(c);             // 0: sinyal yok (servo serbest)
    pwmWrite(SERVO_PIN[c], CH_SERVO0 + c, us * (1UL << SERVO_BITS) / 20000UL);
  }
  if (PIN_FAN0_PWM >= 0) pwmWrite(PIN_FAN0_PWM, CH_FAN, zone.fanDuty());
#endif
#if defined(SADE_ISIK)
  sadeYaz();
#endif
#if defined(ZONE_F)
#if !defined(MASA)
  pwmWrite(PIN_LASER, CH_LASER, zone.output(OUT_LASER));
  if (uint16_t shot = zone.popIrShot()) irAt((uint8_t)shot, now);
#endif
  // Halka LED'i: çalışırken sürekli, güvenli durum / acil durdurmada 2 Hz, eşleşmeden önce yavaş nabız
  ZoneState zs = zone.state();
  digitalWrite(PIN_BTN_LED, zs == ZS_RUN || zs == ZS_SERVICE ? HIGH : zs == ZS_BLACKOUT ? LOW
                            : (zs == ZS_SAFE || zs == ZS_ESTOP) ? ((now / 250) & 1) : ((now / 1000) & 1));
  // Ekran 128 × 32: iki satır sığar; dört satır iki sayfa hâlinde 3 sn'de bir dönüşümlü gösterilir
  static int lastPage = -1;
  int page = Display::page(now);
  bool dirty = zone.displayDirty();
  if (oledOk && (dirty || page != lastPage)) {
    lastPage = page;
    oled.clearBuffer();
    oled.setFont(u8g2_font_6x13_te);           // Türkçe harfler (Latin Extended-A) bu yazı tipinde var; 6 piksel × 21 harf
    for (int i = 0; i < 2; i++) oled.drawUTF8(0, 13 + 16 * i, zone.display().line(2 * page + i));
    oled.sendBuffer();
  }
#endif

#if !defined(ZONE_M) || defined(HAT_UART)
  // USB-C konsol: '?' kimlik sorusu, başka söz dinlemez. ANA KART'ta USB, Pi köprüsünündür (ikili paketler); beyin kartında servis kapısıdır.
  while (Serial.available()) {
    int ch = Serial.read();
    if (ch == '?') Serial.printf("BATBOLGE %c proto %d.%d fw %d.%d.%d durum %d kilit %d\n", zoneLetter(ZONE_ID), PROTO_MAJOR, PROTO_MINOR,
                                 FW_MAJOR, FW_MINOR, FW_PATCH, zone.state(), zone.lockMask());
#if defined(HAT_UART)
    if (ch == '?') Serial.println(HAT_DAMGA);
#endif
  }
#endif
  if (zone.resetRequested()) ESP.restart();
}
