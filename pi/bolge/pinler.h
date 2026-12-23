// Bölge kartı pinleri (ESP32-S3-MINI-1). Kanal adları kablo-demeti.md → "Bölge kartları" ve "2. tur" tablolarındaki adlardır
// (LED0…3, SRV0…3, FAN0, NTC0/1, LID0/1, BTN0, IRTX0, AIM0, I2C0, PARK0…3, PNL0…4). GPIO numaraları ÖNERİDİR: kartın şeması
// çizilince yalnız bu dosya değişir, çekirdek (src/) pin bilmez. −1: o kartta yok.
// CAN: ESP32-S3'ün kendi denetleyicisi (TWAI) + SN65HVD230 / TJA1051 alıcı-verici (3,3 V).
// LED veri çıkışları 74AHCT125 ile 5 V'a çevrilir, her hatta 330 Ω (zifyr_leds ile aynı).
// Kullanılmayan GPIO'lar: 0, 3, 45, 46 açılış ayar pinleri; 19, 20 USB; 26 yok (MINI-1'de dahili flash).
#pragma once

#define PIN_CAN_TX 1
#define PIN_CAN_RX 2
#define PIN_NTC0 9          // NTC0, ADC1: 10 kΩ B3950 NTC toprağa, 10 kΩ 3,3 V'a (kart / düşürücü sıcaklığı)
#define FAN_PULSES_PER_REV 2
// 2. tur (2026-12-22): emiş fanı + giriş SHT40 ön karttan ORTA karta taşındı (köprü kanalı kontağı X6). Ön kartta fan yok;
// arka kartın FAN0'ı yedek (takılı değil). Çıkış SHT40 arka kartta. FAN_TACH / HAVA_SHT40 kart başına aşağıda.
// PARKn: tek hatlı park dönüştürücüsü (açık kolektör çıkış + zamanlayıcı yakalama girişi aynı pinde, 4,7 kΩ yukarı çekme).
// 3. tur (mimari-tur3.md, elektrik/kartlar.md): panellerde elektrik yok, yaylı pim kontakları kalktı → bütün PNLn = −1 (panel
//       hep "takılı" sayılır).
// Başlangıç sürümü (§ 2b): ZONE_M = ANA KART. ESP32-S3 geliştirme modülü sokette; Pi'ye USB (GPIO 19 / 20), öbür kartlara CAN.
//       GPS, IMU, hall, GÜÇ KARTI I2C, direksiyon ve ESC darbesi buraya bağlı. Pin listesi elektrik/netlist.json → esp_pin ile
//       aynı olmalı (elektrik/denetim.py karşılaştırır). IR alıcı yok.
// Opsiyon pinleri (LIDn, WETn, SRVn, SHT40) karttadır ama Pi o opsiyonu açmadıkça (config.json → opsiyon) okunmaz ve sürülmez.
// Seviye: PARK hatlarının kart tarafı 3,3 V. BTN0, PWR_BTN hattına Schottky ile bağlanır (anot GPIO'da): kapalı kartın koruma
//       diyotu hattı toprağa çekip düğmeyi basılı göstermesin.

#if defined(ZONE_F)          // ön / burun, CAN düğüm 1
  #define ZONE_ID bm::N_F
  #define PIN_LED0 4         // LED0: zincir 0, 70 piksel (V bandı 52 + hava girişi 18), kablo L1
  #define PIN_LED1 -1
  #define PIN_LED2 -1
  #define PIN_SERVO0 11      // SRV0: burun kalkanı (5 V), kablo E1
  #define PIN_SERVO1 -1
  #define PIN_SERVO2 -1
  #define PIN_LASER 12       // AIM0: nişan LED'i (PWM), kablo E5
  #define PIN_IR_TX 13       // IRTX0: IR tabancası (38 kHz), kablo E5
  #define PIN_MASTER 15      // BTN0: ana anahtar düğmesi; PWR_BTN uyandırma hattına paralel okunur (toprağa çeker)
  #define PIN_BTN_LED 16     // BTN0 halka LED'i (yüksek = yanık)
  #define PIN_LID0 17        // LID0: burun kaputu mıknatıs anahtarı (kapalıyken toprağa çeker)
  #define PIN_LID1 -1
  #define PIN_SDA 5          // I2C0: teşhis ekranı (0,91" SSD1306 128 × 32, 0x3C)
  #define PIN_SCL 6
  #define PIN_FAN0_PWM -1    // fan orta karta taşındı
  #define PIN_FAN0_TACH -1
  #define FAN_TACH 0
  #define HAVA_SHT40 0
  #define PIN_PARK0 7        // PARK0…3: F1, F2, F3, F4 (modül içi)
  #define PIN_PARK1 8
  #define PIN_PARK2 10
  #define PIN_PARK3 18
  #define PIN_PNL0 -1
  #define PIN_PNL1 -1
#elif defined(ZONE_M)        // orta, CAN düğüm 2
  #define ZONE_ID bm::N_M
  #define PIN_LED0 4         // LED0: zincir 1, kaput V yarıkları 56 piksel, kablo L2
  #define PIN_LED1 5         // LED1: zincir 2 baş, sol solungaç + etek 35 piksel, kablo L3L
  #define PIN_LED2 6         // LED2: zincir 2 son, sağ etek + solungaç 35 piksel (rev: aralığın sonundan beslenir), kablo L3R
  #define PIN_SERVO0 -1
  #define PIN_SERVO1 -1
  #define PIN_SERVO2 -1
  #define PIN_LID0 13        // LID0: orta kaput açık (kapak_algi)
  #define PIN_LID1 48        // LID1: güverte açık (kapak_algi)
  #define PIN_NTC1 10        // NTC1: kat üstü hava sıcaklığı (Pi / ESC bölgesi); yoksa −1
  #define PIN_FAN0_PWM 7     // FAN0: emiş fanı (12 V, alçak taraf MOSFET, 25 kHz PWM), fiş X6
  #define PIN_FAN0_TACH 8    //       takometre: açık kolektör, 3,3 V'a 10 kΩ
  #define FAN_TACH 1         // takometre teli bağlı değilse 0 (fan durma kodu üretilmez)
  #define HAVA_SHT40 1       // I2C0'da SHT40 (0x44): giriş havası (opsiyon sht40), fiş X6
  #define PIN_SDA 14         // I2C0: INA226 0x41, ADS1115 0x48, TCA9534 0x20 (GÜÇ KARTI), MPU-6050 0x68, SHT40 0x44
  #define PIN_SCL 15
  #define PIN_PARK0 11       // PARK0…3: SFL, SRL (fiş X3L), SRR, SFR (fiş X3R)
  #define PIN_PARK1 16
  #define PIN_PARK2 21
  #define PIN_PARK3 38
  #define PIN_PNL0 -1
  #define PIN_PNL1 -1
  #define PIN_WET0 35        // WET0/1 (opsiyon su): alt taban su pedi, fiş X8L / X8R. Sayısal: ped ıslanınca toprağa çeker, 1 MΩ
  #define PIN_WET1 36        //         yukarı. 35 / 36 sekizli PSRAM'li modüllerde (N8R8, N16R8) dolu: N8 ya da N8R2 kullan
  #define PIN_KILL 12        // PWR_KILL_N: açık kolektör; düşük = GÜÇ KARTI gücü keser (Pi kapandıktan sonra)
  #define PIN_GNSS_TX 17     // UART1 → GPS RX
  #define PIN_GNSS_RX 18     // UART1 ← GPS TX
  #define PIN_HALL 39        // arka aks hall sensörü, düşen kenar, 3,3 V'a 4,7 kΩ
  #define PIN_STEER 40       // direksiyon darbesi → 74AHCT125 (OE = DRIVE_EN)
  #define PIN_ESC 41         // gaz darbesi → 74AHCT125 (OE = DRIVE_EN); GÜÇ KARTI ucunda 10 kΩ aşağı
  #define PIN_CHG_PRESENT 42 // şarj fişi takılı = düşük (CHG_PRESENT_N; Schottky, dahili yukarı çekme)
  #define PIN_DRIVE_EN 47    // düşük = darbeler açık. Hat 10 kΩ ile yukarı çekili (sıfırlamada kapalı) ve şarj fişi takılıyken
                             // donanımda da kapalı
#elif defined(ZONE_R)        // arka, CAN düğüm 3
  #define ZONE_ID bm::N_R
  #define PIN_LED0 4         // LED0: zincir 3, stop bandı 50 piksel, kablo L4
  #define PIN_LED1 5         // LED1: sol yüzgeç 21 piksel, kablo FL
  #define PIN_LED2 6         // LED2: sağ yüzgeç 21 piksel (rev), kablo FR
  #define PIN_SERVO0 11      // SRV0: hava freni (6 V), kablo E2
  #define PIN_SERVO1 12      // SRV1: sol yüzgeç, kablo E3
  #define PIN_SERVO2 13      // SRV2: sağ yüzgeç, kablo E4
  #define PIN_LID0 15        // LID0: arka servis kapağı açık (kapak_algi)
  #define PIN_LID1 16        // LID1: şarj kapağı açık (kapak_algi)
  #define PIN_SDA 17         // I2C0: SHT40 (çıkış havası)
  #define PIN_SCL 18
  #define PIN_FAN0_PWM 7     // FAN0: yedek (arka çıkış fanı, takılı değil)
  #define PIN_FAN0_TACH 8
  #define FAN_TACH 0
  #define HAVA_SHT40 1
  #define PIN_SERVO3 10      // SRV3: şarj kapağı mikro servosu (6 V)
  #define PIN_LED3 21        // LED3: şarj portu ışık halkası, 8 piksel (288'lik sıranın dışında ayrı zincir)
  #define PIN_PARK0 38       // PARK0…3: R1, R2 (modül içi), R3, R4 (modül içi)
  #define PIN_PARK1 39
  #define PIN_PARK2 40
  #define PIN_PARK3 41
  #define PIN_PNL0 -1
  #define PIN_PNL1 -1
  #define PIN_PNL2 -1
  #define PIN_PNL3 -1
  #define PIN_PNL4 -1
#else
  #error "Bölge seçilmedi: -DZONE_F, -DZONE_M ya da -DZONE_R ile derle (platformio.ini ortamları ya da Arduino IDE'de bolge.ino başındaki satır)"
#endif
#ifndef PIN_NTC1
  #define PIN_NTC1 -1
#endif
#ifndef PIN_SERVO3
  #define PIN_SERVO3 -1
#endif
#ifndef PIN_LED3
  #define PIN_LED3 -1
#endif
#ifndef PIN_PNL2
  #define PIN_PNL2 -1
#endif
#ifndef PIN_PNL3
  #define PIN_PNL3 -1
#endif
#ifndef PIN_PNL4
  #define PIN_PNL4 -1
#endif

#define COLOR_ORDER GRB      // şeridin renk sırası farklıysa burada değiştir (zifyr_leds ile aynı)
