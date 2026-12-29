// Bölge kartı pinleri (ESP32-S3-MINI-1). Kanal adları kablo-demeti.md → "Bölge kartları" ve "2. tur" tablolarındaki adlardır
// (LED0…3, SRV0…3, FAN0, NTC0/1, LID0/1, BTN0, IRTX0, AIM0, I2C0, PARK0…3, PNL0…4). GPIO numaraları ÖNERİDİR: kartın şeması
// çizilince yalnız bu dosya değişir, çekirdek (src/) pin bilmez. −1: o kartta yok.
// CAN: ESP32-S3'ün kendi denetleyicisi (TWAI) + SN65HVD230 / TJA1051 alıcı-verici (3,3 V).
// LED veri çıkışları 74AHCT125 ile 5 V'a çevrilir, her hatta 330 Ω (zifyr_leds ile aynı).
// Kullanılmayan GPIO'lar: 0, 3, 45, 46 açılış ayar pinleri; 19, 20 USB. GPIO 26 MINI-1-N8'de boştur ve kullanılabilir (yalnız -N4R2
// modülde gömülü PSRAM'e bağlıdır: veri sayfası v1.7, Tablo 3-1 dipnot b); ilk denemedeki hazır kartta (DevKitC-1) 26, 33, 34 bacağa çıkmaz.
#pragma once

#define PIN_CAN_TX 1
#define PIN_CAN_RX 2
#define PIN_NTC0 9          // NTC0, ADC1: 10 kΩ B3950 NTC toprağa, 10 kΩ 3,3 V'a (kart / düşürücü sıcaklığı)
#define FAN_PULSES_PER_REV 2
// 2. tur (2026-12-22): emiş fanı + giriş SHT40 ön karttan ORTA karta taşındı (köprü kanalı kontağı X6). Ön kartta fan yok;
// arka kartın FAN0'ı yedek (takılı değil). Çıkış SHT40 arka kartta. FAN_TACH / HAVA_SHT40 kart başına aşağıda.
// PARKn: park sensörünün veri teli (açık kolektör çıkış + kesmeli giriş aynı pinde, 4,7 kΩ yukarı çekme). Ön ve arka kartta iki sensör bir telde (PARK_ORTAK).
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
  #define PIN_TANI_VERI 42   // kart üstü tanı ışıkları (src/tani.h): sarı, CAN'den veri geldikçe kırpar
  #define PIN_TANI_ARIZA 47  //       kırmızı, arıza sayısı kadar yanıp söner
  #define PIN_EK_SDA 35      // genişleme fişi F_EK: kendi I2C hattı (I2C1), 3,3 V, 4,7 kΩ yukarı çekme kartta. Modül yokken kullanılmaz
  #define PIN_EK_SCL 36
  #define PIN_EK_TX 37       //       UART: TX = karttan modüle. Dört uç da sıradan GPIO olarak da kullanılabilir
  #define PIN_EK_RX 38
  #define PIN_LID0 17        // LID0: burun kaputu mıknatıs anahtarı (kapalıyken toprağa çeker)
  #define PIN_LID1 -1
  #define PIN_SDA 5          // I2C0: teşhis ekranı (0,91" SSD1306 128 × 32, 0x3C)
  #define PIN_SCL 6
  #define PIN_FAN0_PWM -1    // fan orta karta taşındı
  #define PIN_FAN0_TACH -1
  #define FAN_TACH 0
  #define HAVA_SHT40 0
  #define PARK_ORTAK 1       // iki sensör bir telde: PARK0 = F1 + F2 (F_EK 5. göz), PARK2 = F3 + F4 (6. göz). PARK1 ve PARK3 kullanılmaz
  #define PIN_PARK0 7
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
  #define PIN_SDA 14         // I2C0: INA226 0x41 ve 0x40 (servo), ADS1115 0x48, TCA9534 0x20 (GÜÇ KARTI), MPU-6050 0x68, SHT40 0x44
  #define PIN_SCL 15
  #define PARK_ORTAK 0       // her sensör kendi telinde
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
  #define PIN_HALL 39        // orta diferansiyel hall sensörü, düşen kenar, 3,3 V'a 4,7 kΩ
  #define PIN_STEER 40       // direksiyon darbesi → 74AHCT125 (OE = DRIVE_EN)
  #define PIN_ESC 41         // gaz darbesi → 74AHCT125 (OE = DRIVE_EN); GÜÇ KARTI ucunda 2,2 kΩ aşağı. ESC yalnız bu darbe varken beslenir
  #define PIN_CHG_PRESENT 42 // şarj fişi takılı = düşük (CHG_PRESENT_N; Schottky, dahili yukarı çekme)
  #define PIN_KALP 37        // bekçi yongasının (U5 74LVC1G123, ≈ 0,22 sn) girişi: ana döngü her turda düzeyi çevirir, takılırsa durur. Yonga yalnız yükselen kenarda
                             // yenilenir (iki turda bir): bir turun payı ≈ 0,11 sn
  #define PIN_DRIVE_EN 47    // düşük = darbeler açık. Hat 10 kΩ ile yukarı çekili (sıfırlamada kapalı) ve şarj fişi takılıyken
                             // donanımda da kapalı
  #define PIN_ESTOP 3        // acil durdurma düğmesi (fiş X10): yüksek = basılı ya da fiş çıkık, dahili yukarı çekme. Yalnız bilgi: kesme donanımdadır (U10 kilidi + GÜÇ KARTI darbe algılayıcısı).
                             // Kilit, düğme bırakılmışken PIN_DRIVE_EN yüksekten alçağa inince kurulur. GPIO 3 açılış ayar ucudur ama eFuse yazılmadıkça yalnız okunur
#elif defined(ZONE_R)        // arka, CAN düğüm 3
  #define ZONE_ID bm::N_R
  #define PIN_LED0 4         // LED0: zincir 3, stop bandı 50 piksel + sonunda şarj halkası 8 piksel, kablo L4
  #define PIN_LED1 5         // LED1: sol yüzgeç 21 piksel, kablo FL
  #define PIN_LED2 6         // LED2: sağ yüzgeç 21 piksel (rev), kablo FR
  #define PIN_SERVO0 11      // SRV0: hava freni (6 V), kablo E2
  #define PIN_SERVO1 12      // SRV1: sol yüzgeç, kablo E3
  #define PIN_SERVO2 13      // SRV2: sağ yüzgeç, kablo E4
  #define PIN_TANI_VERI 42   // kart üstü tanı ışıkları: ön kartla aynı
  #define PIN_TANI_ARIZA 47
  #define PIN_EK_SDA 35      // genişleme fişi R_EK: kendi I2C hattı (I2C1), 3,3 V, 4,7 kΩ yukarı çekme kartta. Modül yokken kullanılmaz
  #define PIN_EK_SCL 36
  #define PIN_EK_TX 37       //       UART: TX = karttan modüle. Dört uç da sıradan GPIO olarak da kullanılabilir
  #define PIN_EK_RX 14      // analog da okur
  #define PIN_KIT0 33        // kit tanıma pedleri R_KIT (üç lehim pedi: GND, A, B; araç tarafında sabit duran iki manyetik anahtar toprağa çeker, dahili yukarı çekme, 1 kΩ seri).
  #define PIN_KIT1 34        //       Anahtar açıkken uç 1 okunur: yazılım tersini alır, böylece 00 = kit yok, kalanı Güç / Hız / Gizlilik. A kapalı = Güç, B kapalı = Hız, ikisi = Gizlilik (protokol.h Kit). Pi yalnız ayarda kit "oto" ise kullanır. 33 ve 34 hazır kartta (DevKitC-1) bacağa çıkmaz
  #define PIN_LID0 15        // LID0: arka servis kapağı açık (kapak_algi)
  #define PIN_LID1 16        // LID1: şarj kapağı açık (kapak_algi)
  #define PIN_SDA 17         // I2C0: SHT40 (çıkış havası)
  #define PIN_SCL 18
  #define PIN_FAN0_PWM 7     // FAN0: yedek (arka çıkış fanı, takılı değil)
  #define PIN_FAN0_TACH 8
  #define FAN_TACH 0
  #define HAVA_SHT40 1
  #define PIN_SERVO3 10      // SRV3: şarj kapağı mikro servosu (6 V)
                             // GPIO21 BOŞ (yedek): eskiden şarj halkasının ayrı LED çıkışıydı (LED3). Karttaki 74AHCT125'in 4. kapısı da boş
  #define PARK_ORTAK 1       // PARK0 = R1 + R2 (R_EK 5. göz), PARK2 = R3 + R4 (6. göz). PARK1 ve PARK3 kullanılmaz
  #define PIN_PARK0 38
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
// İlk deneme (ortamlar: zone_f_ilk, zone_m_ilk, zone_r_ilk): baskılı devre yok, hazır ESP32-S3 geliştirme kartları. Bağlı olmayan
// ölçüm pinleri boşta gürültü okur (ör. "kart çok sıcak" kilidi): NTC, park, kapak, su ve fan "takılı değil" sayılır.
// Kalanlar: CAN, LED, USB; ZONE_M'de direksiyon (40), gaz (41), DRIVE_EN (47), hall (39), I2C ve GPS. Şarj fişi pimi (42) dahili
// dirençle yukarıda kalır: takılı değil okunur.
#if defined(ILK_DENEME)
  #undef PIN_NTC0
  #undef PIN_NTC1
  #undef PIN_LID0
  #undef PIN_LID1
  #undef PIN_PARK0
  #undef PIN_PARK1
  #undef PIN_PARK2
  #undef PIN_PARK3
  #undef PIN_WET0
  #undef PIN_WET1
  #undef PIN_KIT0
  #undef PIN_KIT1
  #undef PIN_ESTOP
  #undef PIN_FAN0_PWM
  #undef PIN_FAN0_TACH
  #undef FAN_TACH
  #define PIN_NTC0 -1
  #define PIN_NTC1 -1
  #define PIN_LID0 -1
  #define PIN_LID1 -1
  #define PIN_PARK0 -1
  #define PIN_PARK1 -1
  #define PIN_PARK2 -1
  #define PIN_PARK3 -1
  #define PIN_WET0 -1
  #define PIN_WET1 -1
  #define PIN_ESTOP -1       // düğme yok: “basılı” okunmasın
  #define PIN_FAN0_PWM -1
  #define PIN_FAN0_TACH -1
  #define FAN_TACH 0
#endif
// Sade ışık çıkışı (ortam: zone_m_tek): tek kartlı araçta far 7, stop 8, sol sinyal 11, sağ sinyal 13, geri 16. Araç profili başka pin
// seçebilir (7, 8, 9, 10, 11, 13, 16, 21); liste ve varsayılanlar src/sade.h içindedir. Bu uçlar ilk denemede boştur, baskılı ANA KART'ta
// doludur: bu yüzden yalnız ILK_DENEME ile derlenir.
#if defined(SADE_ISIK) && !(defined(ZONE_M) && defined(ILK_DENEME))
  #error "SADE_ISIK yalnız hazır kartta, ZONE_M ve ILK_DENEME ile derlenir (platformio.ini: zone_m_tek)"
#endif
// Beyin kartı (ortam: zone_m_beyin): ESP32, Pi'nin 40'lı ucuna oturur; bağlantı UART0. Bu iki uç ve yükleme hattı başka işe verilmez.
#if defined(HAT_UART)
  #if defined(PI_SERIDI)      // üç kartlı araç (ortam: zone_m_serit): baskılı ANA KART, K_BEYIN fişi (elektrik/pi-seridi-sema.md)
    #if !defined(ZONE_M) || defined(ILK_DENEME)
      #error "PI_SERIDI yalnız baskılı ANA KART'ta, ZONE_M ile derlenir (platformio.ini: zone_m_serit)"
    #endif
  #elif !defined(SADE_ISIK)
    #error "HAT_UART yalnız tek kartlı araçta, SADE_ISIK ile (zone_m_beyin) ya da Pi şeridiyle (zone_m_serit) derlenir"
  #endif
  #define PIN_HAT_RX 44       // Pi GPIO14 (pin 8)
  #define PIN_HAT_TX 43       // Pi GPIO15 (pin 10)
#endif
#ifndef PIN_KIT0              // yalnız arka kartın baskılı devresinde; hazır kartta 33 ve 34 bacağa çıkmaz
  #define PIN_KIT0 -1
  #define PIN_KIT1 -1
#endif
// Kızılötesi alıcı (derleme bayrağı IR_ALICI; ../../kapisma.md): TSOP38238 çıkışı genişleme fişinin RX ucuna, ön kart 38, arka kart 14
#if defined(IR_ALICI)
  #if defined(ZONE_M) || defined(MASA)
    #error "IR_ALICI yalnız ön ve arka kartta derlenir (zone_f_oyun, zone_r_oyun)"
  #endif
  #define PIN_IR_ALICI PIN_EK_RX
#endif
#if defined(RADYO) && (!defined(ZONE_F) || defined(MASA))
  #error "RADYO yalnız ön kartta derlenir (zone_f_oyun)"
#endif
#ifndef PIN_NTC1
  #define PIN_NTC1 -1
#endif
#ifndef PIN_SERVO3
  #define PIN_SERVO3 -1
#endif
#ifndef PIN_TANI_VERI         // ANA KART: boş pin yok, ışıkları donanım sürer
  #define PIN_TANI_VERI -1
  #define PIN_TANI_ARIZA -1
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
