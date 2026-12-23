# Kartlar (başlangıç sürümü, `mimari-tur3.md` § 2b)

Şema öncesi tanım. Fiş pimleri [`fisler.md`](fisler.md), güç ve şarj gerekçesi [`guc-ve-sarj.md`](guc-ve-sarj.md). Yonga adları üretici belgelerindeki sınıflardır; **referans devreler veri sayfasından çizilecek**, buradaki değerler başlangıç noktasıdır. (T) = tahmin.

| Kart | Ölçü (mm) | Katman / bakır | Isı (en kötü, T) |
|---|---|---|---|
| ANA KART | 120 × 90 | **2 kat, 2 oz** | ≈ 6 W, çoğu iki hazır düşürücü modülünde |
| GÜÇ KARTI | 99 × 60 | **4 kat, 2 oz** (iki yüzlü dizgi; [yerleşim denemesi](guc-karti-sema.md)) | ≈ 7 W: kart bakırı 3,8 (40 A, köprü teliyle), şönt 0,8 (40 A), 6 V düşürücü 1,5, MOSFET’ler 1 |
| ZONE_F | 70 × 45 | 4 kat, 1 oz | ≈ 3 W |
| ZONE_R (iki yüzlü) | 80 × 50 | 4 kat, 2 oz dış | ≈ 4 W (6 V düşürücü dizilince ≈ 6,5) |

## Pi ↔ ESP32: A mı, B mi?

| | **A. ESP32-S3 = USB–CAN köprüsü (seçilen)** | B. Pi’de MCP2515 + PCA9685 |
|---|---|---|
| Ek parça | USB kablosu ≈ 2 USD (T) | MCP2515 + alıcı-verici 4, PCA9685 4, 40 pin kablo / başlık 3 = ≈ 11 USD (T); IMU, GPS, hall Pi’ye ayrıca bağlanır |
| Gecikme (gaz) | USB 1 ms sınıfı + kart çevrimi; hedef < 5 ms (**ölçülmedi**) | I2C ≈ 0,5 ms; benzer |
| LED bandı | Orta bölgenin 128 pikseli USB’de kalır. Benzetimde CAN yükü: turbo %44 → **%16**, bekleme %22 → %10; en kötü sahne 14,5 → **26 kare/sn** | 288 pikselin hepsi 500 kbit/s CAN’dan; MCP2515’in 3 arabelleği ≈ 1 650 kare/sn’yi kaldırmayabilir |
| Pi çökerse | ESP32 300 ms’de gazı nötre alır, 600 ms’de `DRIVE_EN`’i kapatır; IMU, pil ve sıcaklık bilgisi kartta yaşar | PCA9685 son gazı üretmeyi sürdürür; yalnız dışarıdan `OE` keser |
| ESP32 çökerse | **Tek arıza noktası:** CAN, sürüş, ölçüm birlikte gider. Araç güvenli durur: 500 ms bekçi zamanlayıcı kartı sıfırlar, hatlar dirençle kapalıdır | CAN yaşar, orta bölge gider |
| Yazılım | Köprü yazıldı ve masaüstünde sınandı | hazır; kodda kaldı (`can.interface: "socketcan"`, `install.sh --kart-b`) |

A tutuyor ve uygulandı. Tek arıza noktası kabul edildi, çünkü sonucu “araç durur”dur, “araç kaçar” değil.

## ANA KART (M-KAT)

- Sokette hazır ESP32-S3 modülü (DevKitC-1 düzeni) = `ZONE_M`, CAN düğüm 2. **GPIO 35 / 36 su sensörüne ayrıldı:** sekizli PSRAM’li modülde (N8R8, N16R8) doludur; su sensörü eklenecekse N8 ya da N8R2 al ([Espressif](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html)).
- 2 × hazır 9–36 V → 5,2 V 6 A düşürücü modülü (biri kaput, biri yanlar + mantık), GY-521 (MPU-6050), SN65HVD230 modülü ya da yongası, 2 × 74AHCT125 (biri LED, biri direksiyon + ESC), 6 bıçak sigorta yuvası, X fişleri. **Üçüncü düşürücü modülü kartta değil, katta Pi’nin yanında.**
- `DRIVE_EN`: 10 kΩ ile **yukarı = kapalı**. Direksiyon ve ESC tamponunun `OE`’si bu hattadır; ESP32 açılırken, sıfırlanırken, çökünce ve soketi boşken darbe çıkmaz. `CHG_PRESENT_N` hattı da donanımdan kapatır. GÜÇ KARTI ucunda iki PWM hattında 10 kΩ aşağı.
- `PWR_KILL_N`: ESP32 açık kolektör sürer. Pi kapanırken `--guc-kes 15` yollar; kart 15 sn sonra gücü keser.
- `K_USB` kablosunda VBUS kesik: Pi ile kart birbirini beslemez. Kart programlanırken araçtan sökülmeli ya da araç açık olmalı.
- CAN bu kartta hattın **ortasıdır**: 120 Ω yok, dal ≤ 20 mm. Hazır SN65HVD230 modülünün üstündeki 120 Ω sökülmeli.
- I2C: INA226 0x41, ADS1115 0x48, TCA9534 0x20 (GÜÇ KARTI), MPU-6050 0x68, SHT40 0x44 (opsiyon). Yukarı çekme yalnız bu kartta, 2,2 kΩ; GY-521’inkiler paralel gelir, toplam ≥ 1,5 kΩ kalmalı.
- IMU: vidadan ≥ 8 mm, X ekseni burna. GPS katın üst kenarında ayrı modül (`K_GPS`).
- Boş yerler: 2 Hall anahtarı (`kapak_algi`), X8L / X8R + 1 MΩ (`su`). SHT40 X6’nın ucunda, ses katta Pi’nin yanında.

GPIO listesi `pi/bolge/pinler.h`; denetim netlist ile karşılaştırır. Pi’nin 40 pini başlangıçta **boştur** (ses açılınca 18–21).

## GÜÇ KARTI (M-ŞASİ)

```mermaid
flowchart TB
  J_BAT --> F0 --> RS1 --> P
  P --> Q2 --> J_ESC
  P --> F1 --> Q1 --> VBAT --> X0
  VBAT --> F4 --> U6S[LM62460 6 V] --> J_STEER
  X0 -->|CHG_P| Q3 --> F3 --> P
  J_BAL -->|4 × 1 A sigorta| X0
  J_BAL --> OV[BQ2947] -->|kes| Q3
  NTC[Pil NTC] --> CMP[LM393 pencere 0–45 °C] -->|kes| Q3
  BTN[LTC2954] -->|EN| Q1
  BTN -->|EN, CHG_PRESENT yoksa| Q2
  I2C[I2C: INA226, ADS1115, TCA9534] --- X0
```

- **Şarjı kesen üç bağımsız yol:** BQ2947 (hücre aşırı gerilimi), LM393 pencere karşılaştırıcı (pil 0–45 °C dışı ya da NTC kopuk; `CHG_P`’den beslenir, **araç kapalıyken de çalışır**), ESP32 (TCA9534 P0: aynı sınırlar + hücre > 4,25 V, yalnız araç açıkken). Karşılaştırıcı bu turda eklendi: ≈ 0,5 USD (T).
- ADS1115 kanalları: B1 ÷ 2, B2 ÷ 4, B+ ÷ 5, NTC (3,3 V’a 10 kΩ); ± 4,096 V aralık. Bölücüler TCA9534 P1’in arkasında: kapalıyken pili boşaltmaz. Direnç toleransı %0,1 ya da ilk açılışta multimetreyle kalibre.
- Uykuda pilden çekilen: LTC2954 + BQ2947, hedef < 50 µA.
- 74AHCT125 tamponları ANA KART’a taşındı.
- **2 katın koşulu:** 20 A’de 10 dk sonra bakır ısı artışı ≤ 30 °C. Olmazsa P ve ESC yollarına 2,5 mm² bakır şerit lehimle; katman artırma.

## ZONE_F (M-ÖN) ve ZONE_R (M-ARKA)

| | ZONE_F | ZONE_R |
|---|---|---|
| Çekirdek | ESP32-S3-MINI-1, SN65HVD230 + 120 Ω | aynı |
| Güç | LM61480: 5 V 8 A | LM61495: 5 V 10 A. LM62460 6 V 6 A: **boş yer** |
| Çıkışlar | LED 70, IR verici, nişan | LED 50 + 8, yüzgeç LED’leri 20 + 20 |
| Girişler | F1–F4, X9 | R1–R4 |
| Boş yer | kalkan servosu, burun kaputu algılayıcısı | 4 servo fişi, 6 V düşürücü + 470 µF, 2 kapak algılayıcısı, SHT40 |

Hava freni, yüzgeç ya da şarj kapağı servosu açılınca: 6 V düşürücüyü diz, `F6`’yı 5 A → 10 A yap, servoyu tak, `config.json → opsiyon`’da anahtarı `true` yap. Kart yazılımı yeniden yüklenmez: anahtar eşleşmede karta gider.

Modül içi küçük kartlar **6 adet** (yan × 2, hava, burun, port, kaput): 2 kat, 1 oz; yalnız fiş, 220 µF, 330 Ω seri veri direnci. Port kartında X5 alt yüzdedir. Hepsi tek panelde sipariş edilir. Yüzgeç kartı yok: direnç ve kondansatörü ZONE_R’dedir ([`fisler.md`](fisler.md)).

**ZONE_R iki yüzlü dizilir:** ön yüzde X2, stop bandı fişi ve devre; arka yüzde yalnız delikli fişler (X4L/R, R_P1–R_P4, R_RING). Fişler elle lehimlenirse hazır dizgi tek yüzde kalır.

## Ucuzlatma seçenekleri: GÜÇ KARTI, ZONE_F, ZONE_R

Tasarruf araç başına, (T).

| Seçenek | Artı | Eksi | Karar |
|---|---|---|---|
| GÜÇ KARTI 4 → 2 kat | ≈ 5 USD | bakır yolu daralır | **uygulandı**, ısı koşuluyla |
| Tamponları ANA KART’a al | ≈ 1 USD, `DRIVE_EN` tek kartta | X0’dan 5 V PWM geçer | **uygulandı** |
| ZONE_R 6 V ve servo fişleri dizilmez | ≈ 5 USD | sonradan elle lehim | **uygulandı** |
| Hazır anti-spark anahtar + hazır INA226 | kart işi azalır | şarjda motor kilidi, ters gerilim ve soğuk açılış sırası dağılır | **ret: pil güvenliği** |
| Q2’de 4 → 2 MOSFET | ≈ 2 USD | motor tepesinde ısı iki kat | ret; akım ölçülmeden yapılmaz |
| BQ2947 ya da denge sigortalarını kaldır | ≈ 3 USD | tek arızada koruma kalmaz | **ret: pil güvenliği** |
| F ve R için **ortak PCB** (80 × 50, iki dizgi) | ≈ 8 USD, tek yedek | ZONE_F yeri 70 × 45’ten büyür | **öneri**: model ajanı önde 10 × 5 mm yer bulursa |
| F / R’de hazır ESP32-S3 modülü sokette | dizgi kolay, ≈ 2 USD | + 12 mm yükseklik, 70 × 28 mm alan: ZONE_F’ye sığmaz | öneri, yalnız prototipte |
| ZONE_F’de hazır 5,2 V modülü | ≈ 3 USD | başlangıçta 4,75 A < 5,4 A tutar, kalkan açılınca ≈ 5,55 A aşar; 63 × 27 mm yer yok | ret |
| F / R 4 → 2 kat | ≈ 6 USD | düşürücü döngüsü ve ısı kötüleşir, CAN’a gürültü | öneri: ilk kart ölçüldükten sonra |

## PCB’ye geçmek için eksikler

1. Şema; ZONE_F / ZONE_R ve 6 V düşürücülerinin bobin / kapasitör hesabı.
2. Fiş çizimleri: X0’ın gerçek takılı yüksekliği ve eşleşen 42440 parça numarası; bütün gövde ölçüleri (T).
3. Direksiyon servosu ve park sensörünün **ölçülmüş** akımları; hazır düşürücü modüllerinin 5,5 A’de 10 dk ısısı ve 9,9 V girişte çıkışı.
4. Park sensörü sürücüsünün gerçek hat protokolü (`bolge.ino`’da varsayım).
5. MOSFET, sigorta yuvası, TVS ve kondansatörlerin tam parça numaraları; stok.
6. `bolge.ino` gerçek kartta derlenmedi; ANA KART siparişinden **önce** hazır ESP32-S3 + SN65HVD230 ile köprüyü masada dene.
7. LM74800 ve LTC2954’ün açılış sırası, `PWR_KILL_N` bekleme süresi (deneme kartında).
8. Kart dış hattı ve direk delikleri: modeldeki son yerleşimden.

Sipariş sırası: önce GÜÇ KARTI (akım sınırlı kaynakla sınanır), sonra ZONE_R, en son ANA KART (o zamana kadar delikli kartta hazır modüllerle).
