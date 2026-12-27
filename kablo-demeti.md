# Zifyr kablo demeti (eski düzen)

> **Kablolamada kullanma.** Bu belge önceki kablo düzenlerinin kaydıdır. Geçerli düzen: [`mimari-tur3.md`](mimari-tur3.md) ve [`elektrik/fisler.md`](elektrik/fisler.md). Ucuz ek parçaların kabloları (`F_EK`, `R_EK`, `J_ISIM`, `J_ISIE`, `X6_ISI`, `K_SES`, `K_SPK`): [eksik-donanim.md](eksik-donanim.md#ucuz-parçalar-yeri-hazır).

Amaç: her modül birkaç fişle sökülsün, her kablo tek başına değiştirilebilsin, güç ve sinyal ayrı yollardan geçsin.

## Sorunlar (v2 modelindeki ilk kablolama)

1. Her kablo noktadan noktaya, kendi yolundan çekilmiş: elektronik katının üstü örümcek ağı.
2. I2C, I2S ve 4 sonar (16 tel) Pi’nin GPIO başlığına Dupont uçlarla takılı: titreşimde gevşer, hangi telin nereye gittiği görünmez.
3. Güç INA226 çıkışında üçe ayrılıyor: ek yeri açıkta, sigorta sırası belirsiz.
4. Gövdedeki LED şeritleri doğrudan elektronik katına bağlı: gövdeyi çıkarmak için kabloları kesmek ya da kat içinde fiş aramak gerekir.
5. Güç, motor ve sinyal kabloları aynı yerden geçip birbirini kesiyor (parazit ve karışıklık).

## İlke: üç sınır, her sınırda fiş

| Sınır | Neyi ayırır | Fişler |
|---|---|---|
| **Batarya** | Bataryayı değiştir | 1 × XT60 |
| **Kat arayüzü** | Elektronik katını şasiden kaldır | 1 × XT30 (güç), 2 × servo fişi (direksiyon, ESC), 1 × JST-XH 3p (hall), 1 × JST-SH 4p (INA226 I2C), 2 × USB (kameralar, Pi tarafında) |
| **Gövde arayüzü** | Gövdeyi kaldır | 4 × JST-SM 3p (LED zincirleri L1–L4), kat kenarında tek sırada |

Gövde parçaları kendi aralarında da JST-SM 3p ile ayrılır: bir paneli değiştirmek için yalnız o panelin iki fişi çıkar.

## Güç

```
LiPo ─XT60─ anahtar ─ INA226 şöntü ─ dağıtım kartı ─┬─ XT30 → ESC → motor            (şasi, sol yol)
                                                     └─ XT30 → kat arayüzü
                                                           ├─ 5 A sigorta → 5 V düşürücü → Pi (USB-C)
                                                           └─ 5 A sigorta → UBEC → 1000 µF → ışık portları L1–L4 (+5 V, GND)
```

- INA226 ve küçük dağıtım kartı şasi tavasında, bataryanın yanında. INA226 I2C’si tek 4 pinli kabloyla kata çıkar.
- LED gücü veriyle aynı 3 pinli fişten gider. 130 piksellik yan zincire kuyrukta ikinci besleme (güç enjeksiyonu) yapılır.

## Sinyal: Pi üstünde bağlantı kartı

Pi’nin üstüne GPIO uzatma başlıklı bir delikli HAT (bağlantı kartı). Active Cooler’ın üstünden geçer. Dupont yerine kilitli, tek yönde takılan fişler:

| Fiş | Tür | Gider |
|---|---|---|
| Q1 | JST-SH 4p (Qwiic) | PCA9685 → zincirle INA226’ya |
| S1–S4 | JST-XH 4p (5 V, trig, echo, GND) | sonar FL, FC, FR, R |
| A1 | JST-XH 5p | MAX98357A |

USB’ler doğrudan Pi’ye, kısa açılı (90°) fişlerle: U1 ön kamera, U2 park kamerası, U3 sensör kutusu, U4 ışık denetleyicisi.

## Yollar

- **Sol kenar:** güç ve motor (kırmızı/siyah, turuncu). Spiral sargı.
- **Sağ kenar:** sinyal (I2C yeşil, sonar mavi, servo sarı, LED verisi camgöbeği).
- **Orta:** USB (mor), kat altından öne ve arkaya.
- Yollar yalnız bir geçitte ve dik açıyla kesişir. Kat kenarında her ~5 cm’de kablo bağı tabanı ya da P klips.
- Her fişin önünde 2–3 cm servis payı, fişin arkasında daralan makaron (gerilim tutucu).

## Etiket

Her kablonun iki ucunda makaron etiketi: P (güç), M (motor), S (sonar), Q (I2C), A (ses), U (USB), L (LED). Örnek: `L3-A` = arka zincir, kat tarafı; `L3-B` = arka zincir, gövde tarafı.

## Söküm ve montaj sırası (v3)

Adım adım, çizimli hâli: [`montaj.html`](montaj.html) (kaynağı `tools/montaj_kilavuz.py`), parça parça animasyonu `3d.html` → Montaj.
2026-12-21’den beri gövde, şasiye vidalı bir **iç iskelete** panel panel takılır (aşağıdaki “Bölgesel mimari”).

**Söküm (4 adım)**

1. **Gücü kes, kapakları aç:** burun kaputundaki düğmeye 2 s bas; orta kaput + güverte V biçiminde açılır (alet yok).
2. **Tek panel:** yalnız o panelin kısa kablosunu bölge kartından çek, vidalarını sök. Öbür paneller yerinde kalır.
3. **Bütün gövde:** dört direk vidasını sök, gövdeyi iskeletiyle düz kaldır. Gövde ile şasi arasında kablo yoktur; omurga fişi (B0) kendiliğinden ayrılır.
4. **Elektronik katı:** sağ kenarın altındaki 7 fişi (K7 → K1) aşağı çek, 5 vidayı sök, katı düz kaldır. Güç kulesindeki XT30 ve INA226 fişi kendiliğinden ayrılır. Pil en son: XT60 + bant.

**Montaj (16 adım):** şasi → direksiyon, motor, tekerler → güç hattı ve güç kulesi → sensör braketleri + şarj kulesi → kat ayakları ve şasi sinyal demeti → (tezgâhta) kat: kartlar → kat içi 11 kablo → katı indir, 5 vida → K1–K7, pil → (tezgâhta) iskelet + üç bölge kartı + omurga → iskeleti indir, 4 vida (B0 kendiliğinden oturur) → ön paneller → yan paneller ve omuzlar → kuyruk ve arka tampon → beş kapak → dene.

**Montajı kolaylaştıran arayüzler**

| Arayüz | Eski hâli | Şimdi |
|---|---|---|
| Gövde ↔ şasi | 14 fiş gövde kartına, servis kapağından üstten | **B0 kör geçme** (Mini-Fit BMI 2×4, iki konik pim): iskelet inerken kendiliğinden oturur, kablosu yok |
| Panel ↔ bölge kartı | bütün gövde tek demetti | her panelin 1–2 kısa kablosu en yakın karta; ZONE_F’de dik, ZONE_M/R’de yandan giren soketler, hepsi kapak ağzından görünür |
| Şasi ↔ taşıyıcı kart (7 fiş) | soketler katın 4,5 cm içinde | **Kenar sütunu:** katın sağ kenarında K1–K7, sağ yandan görerek |
| Şasi ↔ güç kartı (XT30 + INA226) | ön tekerlerin arasında | **Güç kulesi:** kılavuzlu kör geçme |

Erişim denetimi her build'de çalışır (`anchors.json → kablolar.montaj`). Son durum: gövde 18 fiş: 15 kolay + 3 ön montaj (burun paneli kablosunun iki ucu ve omurganın ön ucu iskelet tezgâhtayken takılır, sonra sökülmez); kat altı 7 kolay + 2 kılavuzlu; kat içi 15 kolay + 2 kör (Pi USB ve sağ ray: kat tezgâhtayken takılır); şasi 5 kolay.

## Eklenecek parçalar

| Parça | Yaklaşık |
|---|---|
| Pi GPIO delikli HAT + uzatma başlığı | 5 $ |
| JST-XH / JST-SM / JST-SH fiş seti, krimp ucu | 8 $ |
| XT30 dağıtım kartı + 2 XT30 çift | 4 $ |
| Spiral sargı, P klips, kablo bağı tabanı, etiket makaronu | 4 $ |

## Bölgesel mimari: bölge kartları + tek omurga (2026-12-21)

Gövdeye giden 14 ayrı fişin yerini **iskelete bağlı üç bölge kartı** ve **tek omurga** aldı (gerçek araçlardaki bölgesel
E/E mimarisi). Bir bölgedeki her ekipman kısa bir kabloyla yalnız kendi bölge kartına bağlanır; kartlar birbirine ve
şasiye omurga ile bağlanır. **Gövde ↔ şasi arasında tek fiş** vardır (B0); panel sökülünce yalnız o panelin kendi kısa
fişi çıkar. Model: `blender/v3/src/iskelet.py` (kartlar, soketler), `kablolar.py` (`kb_govde_*`).

### Omurga

| | |
|---|---|
| Veri yolu | **CAN 2.0B, 500 kbit/s**, bükümlü çift (26 AWG), hat topolojisi: `ZONE_F` — `ZONE_M` — `ZONE_R`; Pi tarafı `ZONE_M`’de kısa saplama (≤ 25 cm). **120 Ω sonlandırma iki uçta: `ZONE_F` ve `ZONE_R`** (lehim köprüsü) |
| Pi tarafı | MCP2515 SPI CAN (8 MHz ya da 16 MHz kristal; `can0`, SocketCAN) + SN65HVD230 sınıfı alıcı-verici **taşıyıcı kartta** (Pi’nin SPI0’ı GPIO şeridinden zaten orada); CANH/CANL/GND/`PWR_BTN` 4 damarlı kabloyla (C0, JST-PH 4p) kattaki **omurga kulesine** (`backbone_board`) gider |
| Bölge tarafı | MCU’nun kendi CAN denetleyicisi (ESP32-S3 TWAI) + SN65HVD230 / TJA1051 sınıfı alıcı-verici |
| Güç | **3S batarya gerilimi (9,9–12,6 V)** omurgada taşınır, her bölge kartı kendi 5 V düşürücüsünü taşır. Kat güç kartında tek sigorta: **F2 = 15 A** (omurga). 5 V’u gövdeye taşımak 17,5 A için iki kalın hat + servo hattı isterdi; 12 V omurga aynı gücü en çok ~11 A ile tek çiftte taşır |
| Uyandırma | `PWR_BTN`: burun kaputundaki açma düğmesi → omurga → şasideki elektronik ana anahtar (kartlar kapalıyken de çalışsın diye CAN’dan bağımsız tek tel + GND) |
| Fişler | B0 (kat ↔ `ZONE_M`, **gövde–şasi tek fişi**): Molex Mini-Fit **BMI** 2×4 (kör geçme: iskelet şasiye inerken kendiliğinden oturur, iki konik pim kılavuzlar; kablosu yok) — 1-2 `VBAT`, 3-4 `GND`, 5 `CANH`, 6 `CANL`, 7 `PWR_BTN`, 8 `DRIVE_EN` (sürüş izni, aşağıda). B1 (`ZONE_M` ↔ `ZONE_F`): Molex Micro-Fit 3.0 2×3 — `VBAT`, `GND`, `CANH`, `CANL`, `PWR_BTN`, yedek. B2 (`ZONE_M` ↔ `ZONE_R`): iki kartın bitişik kenarında kartlar arası köprü fişi (2×3), kablosu yok |
| Kablo | Omurganın tek kablosu B1: 2 × 20 AWG + 3 × 26 AWG, örgü kılıfta gevşek demet (sol boyuna kirişin altında) |

### Bölge kartları (yazılım bu tabloyu esas alır)

> 2026-12-22: fiş / soket sütunları 2. turda değişti (kartta kablo fişi yok, yükler ray kartı + panel kontağından). Kanal atamaları aynı; farklar: fan + giriş SHT40 `ZONE_M`’de, park sensörleri eklendi, şarj halkası `ZONE_R LED0` zincirinin ucunda. Güncel bağlantı için aşağıdaki “2. tur” bölümüne bakın.

MCU üçünde de aynı: **ESP32-S3-MINI-1** (TWAI = CAN 2.0B, 4 RMT çıkışı = 4 LED hattı, LEDC = servo/fan PWM, yerleşik USB =
teşhis konsolu; projedeki öbür kartlarla aynı araç zinciri). Piksel sayısı 2026-12-23’te gerçek şeride göre değişti: 288 piksel, zincir 0–3,
`chain` / `chain_index` / `idx` öznitelikleri ve sözleşme aynı; bölgeler bu sıranın alt aralıklarını sürer.
Düz indeks = zincir başlangıcı + `chain_index` (zincir başlangıçları 0, 70, 126, 238).

| Kart | CAN düğüm no | Yer (iskelet) | 5 V düşürücü | En kötü LED akımı |
|---|---|---|---|---|
| `ZONE_F` | 1 | burun, ön kaputun altı | 5 V / 6 A | 70 px × 60 mA = 4,2 A (% 70) |
| `ZONE_M` | 2 | orta, güverte kapağının altı | 5 V / 10 A | 128 px = 7,68 A (% 77) |
| `ZONE_R` | 3 | arka, güverte kapağının arka ucu | 5 V / 8 A + servo 6 V / 5 A | 90 px = 5,40 A (% 68) |

LED çıkışları (`rev` = 1: şerit fiziksel olarak aralığın **sonundan** beslenir, kart indeksi ters çevirir):

| Kart | Çıkış | Zincir | `chain_index` | Düz indeks | Piksel | `rev` | Bölüm | Kablo |
|---|---|---|---|---|---|---|---|---|
| `ZONE_F` | `LED0` | 0 | 0–69 | 0–69 | 70 | 0 | V bandı 0–51 (sağ uçtan sola), hava girişi 52–69 | L1 |
| `ZONE_M` | `LED0` | 1 | 0–55 | 70–125 | 56 | 0 | kaput V yarıkları (orta kaputta; kablo menteşe ekseninden geçer) | L2 |
| `ZONE_M` | `LED1` | 2 | 0–35 | 126–161 | 36 | 0 | sol solungaç 0–17, sol etek 18–35 | L3L |
| `ZONE_M` | `LED2` | 2 | 76–111 | 202–237 | 36 | 1 | sağ etek 76–93, sağ solungaç 94–111 | L3R |
| `ZONE_R` | `LED0` | 3 | 0–49 | 238–287 | 50 | 0 | stop bandı (sol köşeden sağa) | L4 |
| `ZONE_R` | `LED1` | 2 | 36–55 | 162–181 | 20 | 0 | sol yüzgeç: sabit ön 36–41, bıçak 42–55 | FL |
| `ZONE_R` | `LED2` | 2 | 56–75 | 182–201 | 20 | 1 | sağ yüzgeç: bıçak 56–69, sabit ön 70–75 | FR |

Servo, giriş ve öbür kanallar:

| Kart | Kanal | Tür | Bağlı ekipman | Kablo |
|---|---|---|---|---|
| `ZONE_F` | `SRV0` | servo PWM (5 V) | burun kalkanı (`shield` 0..1) | E1 |
| `ZONE_F` | `IRTX0` + `AIM0` | 38 kHz IR sürücü + nişan LED’i | IR tabancası | E5 |
| `ZONE_F` | `IRRX0` (+ vuruş LED’i) | TSOP girişi | ön IR alıcı | E6 |
| `ZONE_F` | `I2C0` | I2C 400 kHz | teşhis ekranı (0,91" OLED, SSD1306, 128 × 32, 0x3C) | NP |
| `ZONE_F` | `BTN0` | giriş (uyandırma hattına paralel okunur) | ana anahtar düğmesi + halka LED’i | NP |
| `ZONE_F` | `USB` | USB-C (S3 yerleşik CDC) | teşhis / seri konsol portu | NP |
| `ZONE_F` | `FAN0` | **12 V fan:** sigortalı pil gerilimi (1 A PTC), alçak taraf MOSFET 25 kHz PWM, takometre girişi; JST-XH 3p (V+, GND/PWM, TACH) | emiş fanı 50 × 50 × 15 mm, ön aks tünelinde (`havalandirma.soketler.fan_emis`) | FAN |
| `ZONE_F` | `I2C0` (ekranla aynı yol) | I2C | `sens_T_giris`: SHT40 giriş havası sıcaklık / nem (0x44) | — |
| `ZONE_F` | `WET0`, `WET1` | ADC (iki elektrotlu su algılayıcı, 1 M çekme) | `sens_su_L`, `sens_su_R`: alt tabanda su | — |
| `ZONE_F` | `NTC0`, `LID0` | ADC, reed | kart sıcaklığı, burun kaputu açık | — |
| `ZONE_M` | `UART0` | UART + 5 V | LiDAR yeri (D2, yedek başlık; kablo takılı değil) | — |
| `ZONE_M` | `FAN0` | PWM + takometre | yedek fan çıkışı | — |
| `ZONE_M` | `NTC0`, `LID0`, `LID1` | ADC, reed | düşürücü sıcaklığı, orta kaput açık, güverte açık | — |
| `ZONE_M` | `NTC1` | ADC (10 k NTC) | kat üstü hava sıcaklığı (Pi / ESC bölgesi; havalandırma modülü) | — |
| `ZONE_R` | `SRV0` | servo PWM (6 V) | hava freni (`airbrake`) | E2 |
| `ZONE_R` | `SRV1`, `SRV2` | servo PWM (6 V) | sol / sağ yüzgeç (`fin`) | E3, E4 |
| `ZONE_R` | `IRRX0` (+ vuruş LED’i) | TSOP girişi | arka IR alıcı | E7 |
| `ZONE_R` | `I2C0` | I2C | `sens_T_cikis`: SHT40 çıkış havası sıcaklık / nem (0x44) | — |
| `ZONE_R` | `NTC1` | ADC (10 k NTC) | motor / ESC bölgesi hava sıcaklığı (havalandırma modülü) | — |
| `ZONE_R` | `FAN0` | 12 V PWM + takometre (ZONE_F ile aynı devre) | yedek: arka çıkış fanı (takılı değil) | — |
| `ZONE_R` | `NTC0`, `LID0`, `LID1` | ADC, reed | düşürücü sıcaklığı, arka servis kapağı açık, şarj kapağı açık | — |

Şarj modülü ve durum hattı (`CHG_PRESENT`, `CHG_DONE`, pil NTC’si) **şasi tarafındadır** (arka braketteki şarj kulesi →
taşıyıcı kart → Pi GPIO): böylece gövde–şasi arasında ikinci bir fiş gerekmez. Sürüş kilidi Pi’de ve ana anahtarda uygulanır.

Eski gövde kartının (ESP32-S3, 4 zincir + eklenti portları) yerini kattaki **omurga kulesi** aldı (yalnız B0 kör geçme fişi,
15 A sonrası batarya klemensi ve CAN saplaması); ESP32-S3 LED denetleyicisi kalktı, işi üç bölge kartına dağıldı. UBEC-A, UBEC-B ve servo BEC kattan kalktı
(bölge kartlarındaki düşürücüler). 500 kbit/s’de 288 pikselin ham karesi sığmaz (864 bayt ≈ 124 CAN çerçevesi): **Pi tek kaynak
olarak kalır** (`encode()` + hat başına akım sınırı), bölgelere yalnız değişen pikselleri koşu-uzunluğu ile yollar, `LED_SYNC` ile
üç kartta aynı anda gösterilir; bant bütçesi % 50’yi aşarsa kare atlanır. Kart yalnız Pi 600 ms sustuğunda yerel güvenli desen
üretir. Ayrıntı: [`pi/can_protokol.md`](pi/can_protokol.md).

### Önce / sonra

| | Önce (gövde kartı) | Sonra (bölge kartları) |
|---|---|---|
| Gövde ↔ şasi arasındaki kablo / fiş | 14 kablo, 14 fiş + 1 yedek (hepsi servis kapağından) | **0 kablo, 1 kör geçme fiş (B0)** |
| Gövde içi kablo | 16 (en uzunu ≈ 45 cm, iki merdivende) | 19 kısa kablo (2’si yüzgeç içi esnek demet, 1’i kaput menteşe köprüsü), merdiven yok |
| Kat içi kablo | 16 | 11 |
| Kattaki dönüştürücü | 3 (UBEC-A, UBEC-B, servo BEC) + ESP32-S3 LED kartı | 0; omurga kulesi + taşıyıcı kartta MCP2515 |
| Güç kartı sigortası | 4 | 2 (Pi 5 A, omurga 15 A) |
| Toplam kablo boyu (model) | ≈ 802 cm | ≈ 622 cm |
| Kablo denetimi | 0 hata | 0 hata (45 kablo; büküm ≥ 5 × çap, fiş kuyruğu ≥ 1,5 cm) |

### CAN protokolü ve yazılım

Protokolün kesin hâli: [`pi/can_protokol.md`](pi/can_protokol.md) (kimlik planı, LED akışı, kalp atışı, arıza kodları, teşhis ekranı); bölge kartı yazılımı `pi/bolge/`. Piksel sırası, zincirler ve efekt tanımları aynıdır.

### Şasi tarafındaki Pi pinleri (şarj durumu, sürüş izni)

Şarj kulesi şasidedir; durum uçları taşıyıcı karttan Pi GPIO’suna gelir (`araclar/zifyr.json → can.charge`). Pinler Pi 5’te boş olanlardan seçildi: I2C (2, 3), SPI0 + MCP2515 (8–11, kesme 25), UART (14, 15), I2S (18, 19, 21), sonarlar (5, 6, 16, 17, 23, 24, 26, 27) ve GPIO 12 ile çakışmaz.

| Hat | BCM | Başlık pini | Yön | Düzey | Kaynak / anlam |
|---|---|---|---|---|---|
| `CHG_PRESENT` | **22** | 15 | giriş, 3,3 V’a 10 k çekme | etkin düşük | manyetik şarj fişinin “takılı” pimi (ID direnci). `can.charge.present_pin` |
| ~~`CHG_DONE`~~ | ~~20~~ | 38 | – | – | 2026-12-22’de kalktı: harici şarj cihazı; durum INA226’dan |
| ~~`CHG_FAULT`~~ | ~~13~~ | 33 | – | – | 2026-12-22’de kalktı (aynı) |
| `DRIVE_EN` izleme | **4** | 7 | giriş | yüksek = sürüş izni var | PCA9685 `OE` hattının tersi (teşhis için) |

**Sürüş izni (`DRIVE_EN`):** B0 omurga fişinin 8. pini: `ZONE_M` çıkışı → taşıyıcı kartta PCA9685 `OE` (etkin düşük; 10 k ile 3,3 V’a çekili = varsayılan kapalı). `ZONE_M` hattı yalnız Pi kalp atışı sürerken etkin tutar; Pi 600 ms susarsa direksiyon ve ESC sinyali de kesilir. `CHG_PRESENT` aynı hatta donanımdan bağlıdır: şarj fişi takılıyken `OE` yazılımdan bağımsız kapalı kalır, ana MOSFET anahtarın sürüş kolu da açılmaz. IR tabancası `ZONE_F`’ye taşındığı için GPIO 12 boşalır (yedek).

### 2. tur: iskelet içi kanal, ray kartı, panel kontakları (2026-12-22, modele işlendi)

Bölge kartları kablo sayısını düşürmüştü ama görüntü değişmemişti: `ZONE_M` / `ZONE_R` kartının üç kenarında 11 fiş vardı, kablolar
kirişlerin üstünden ve katın üzerinden geçiyordu. İkinci turda **kablo kalmaması gereken yerde kabloyu kaldırdık**:

- **Panel ışıkları ve park sensörleri kablosuz.** Her panelin içinde küçük bir ped kartı var; panel iskelete oturunca iskeletteki
  yaylı pim (pogo) bloğu pede basar. Fiş takılmaz, panel sökülünce kablo sarkmaz.
- **Kartta kablo fişi yok.** `ZONE_M` ön kenarındaki iki dik açılı 2×10 başlıkla enine ray kartındaki soketlere kenetlenir; `ZONE_R`
  kısa B2 köprüsüyle `ZONE_M`’e bağlı kalır. B0 kör geçme fişi (şasiye) yerinde.
- **Omurga iskeletin içinde.** Boyuna boruların altında U kesitli kanal + geçmeli kapak; içinde kablo yerine **ray kartı** (FR4 şerit,
  6 × 1 mm, 2 oz bakır) gider. Enine kanal iki boyuna kanalı `ZONE_M` önünde birleştirir.

**Kanal:** basılı PETG U profil, dış 10 × 8 mm, eksen |x| = 7,5 cm, z 9,15–9,95 cm (borunun hemen altı); U’nun ağzı araç eksenine bakar ve
opak geçmeli kapakla (3 tırnak) kapanır. Sol kanal s 16,6 → 51,2 cm, sağ kanal s 26,6 → 49,5 cm (sağ ön, Pi şerit kablosu yüzünden; sağ
arka, hava freni servosu yüzünden kısa). Enine kanal s 33,5–34,4 cm, kapağı üstte. Dallar: T1 kirişi altı (kaput + fan kontağı), T3
arkası (arka IR başlığı), iki kuyruk ayağı (arka tampon kontağı). Ray kartı toplamı **99,6 cm** (kablo sayılmadı, ayrı yazıldı).
Kanal içinde kablo: **0**. Kuyruk payandası kanalın üstünden geçecek biçimde yükseltildi.

**Yaylı pim kontağı:** Mill‑Max 0906 sınıfı yaylı pim (2 A sürekli, 2,54 mm adım, 1,0 mm ön yük, toplam strok 2,3 mm), altın kaplı hedef
ped (1,6 × 3 mm). Güç pimleri paralel (akım tablosu aşağıda; pim başına ≤ 1,75 A). Her blokta iki konik hizalama pimi (Ø2 mm) ped kartındaki
deliğe girer: panel ± 1 mm kaçık otursa da pimler pede denk gelir. Kule boyu panelin iç yüzüne göre modelde ışın atılarak bulunur
(`anchors.json → iskelet.kontaklar`).

| Kontak | Taşıdığı hatlar | Pim | Kart / kanal | En yüksek akım | Panel |
|---|---|---|---|---|---|
| `K_L2` | LED kaput zinciri (56 px): 2 x 5 V, 2 x GND, veri | 5 | ZONE_M LED0 | 3,4 A | `body_hood` |
| `K_L3L` | yan panel L: LED yan zinciri (36 px) 5 V, 2 x GND, veri + iki yan park sensoru IO x 2 | 6 | ZONE_M LED1 + PARK0..1 | 2,2 A | `body_side_L` |
| `K_FL` | yuzgec L (20 px): 5 V, 2 x GND, veri, veri donusu | 5 | ZONE_R LED1 | 1,3 A | `body_haunch_L` |
| `K_PFL` | on tampon takimi sol: LED on zinciri (70 px) 3 x 5 V, 3 x GND, veri | 7 | ZONE_F LED0 | 4,2 A | `body_bumper_F` |
| `K_RL` | arka tampon L: park sensorleri 5 V, GND, IO x 2, yedek | 5 | ZONE_R PARK0..1 | 0,1 A | `body_bumper_RL` |
| `K_L3R` | yan panel R: LED yan zinciri (36 px) 5 V, 2 x GND, veri + iki yan park sensoru IO x 2 | 6 | ZONE_M LED2 + PARK2..3 | 2,2 A | `body_side_R` |
| `K_FR` | yuzgec R (20 px): 5 V, 2 x GND, veri, veri donusu | 5 | ZONE_R LED2 | 1,3 A | `body_haunch_R` |
| `K_PFR` | on tampon takimi sag: park sensorleri 5 V, GND, IO x 4 (F1..F4), yedek | 7 | ZONE_F PARK0..3 | 0,3 A | `body_bumper_F` |
| `K_RR` | arka tampon R: park sensorleri 5 V, GND, IO x 2, yedek | 5 | ZONE_R PARK2..3 | 0,1 A | `body_bumper_RR` |
| `K_L4` | LED arka zinciri (50 px) 2 x 5 V, 2 x GND, veri; ucunda sarj portu halkasi (8 px) | 5 | ZONE_R LED0 | 3,5 A | `carrier_rear` |
| `K_FAN` | emis fani (12 V, PWM, takometre) + giris SHT40 (3V3, GND, SDA, SCL) | 7 | ZONE_M FAN0 + I2C0 | 0,3 A | `kopru_kanali` |

Toplam 11 kontak, 64 pim. `K_FAN` emiş fanı + giriş SHT40’ı köprü kanalındaki ara karttan alır (fan başlığı `ZONE_F`’ten
`ZONE_M FAN0`’a taşındı: yazılımda fan ve giriş sıcaklığı düğüm 2’ye geçer). Şarj portu ışık halkası arka stop bandının ucundan beslenir
(`ZONE_R LED0`, 50.–57. piksel, 2026-12-25: ayrı kablosu kalktı; 288 piksellik mantıksal sıra **değişmedi**).

**Gövdede kalan 12 kablo** (hepsi cihazın kendi kuyruğu ya da hareketli parça demeti):

| Kablo | Boy |
|---|---|
| `E1` | 7,6 cm |
| `E6` | 10,5 cm |
| `E5` | 3,9 cm |
| `NP` | 4,1 cm |
| `B1` | 16,4 cm |
| `E3` | 6,0 cm |
| `E4` | 6,3 cm |
| `E2` | 6,8 cm |
| `E7` | 9,8 cm |
| `TC` | 6,4 cm |
| `DL` | 7,5 cm |
| `DR` | 7,5 cm |

`B1` artık yalnız `ZONE_F` → sol kanal ağzı (Micro‑Fit 2×3); gerisi ray kartı. `E3` / `E4` / `E2` kuyruk servoları ve `E7` arka IR ray üstü
başlıklara, `TC` (çıkış havası SHT40) sol kuyruk ayağındaki başlığa takılır. `DL` / `DR` yüzgeç içi esnek demet.

#### Önce / sonra (model ölçümü)

| | 6e63f28 (gövde kartı) | 1. tur (bölge kartları) | 2. tur | Hedef |
|---|---|---|---|---|
| Toplam kablo | 47 | 45 | **37** | – |
| Toplam kablo boyu | ≈ 802 cm | ≈ 623 cm | **≈ 378 cm** (şarj kablosu `CH` 33,5 cm dahil; onsuz ≈ 345 cm) | ≤ 350 cm |
| Gövde içi kablo | 16 | 19 | **12** (4 demet: B1, NP, DL, DR + 8 cihaz kuyruğu) | ≤ 6 |
| Kat içi kablo | 16 | 11 | 11 | – |
| Şasi kablosu | 15 | 15 | 14 (iki sonar demeti gitti, şarj kablosu geldi) | – |
| `ZONE_M` / `ZONE_R` kartındaki kablo fişi | – | 11 (üç kenarda) | **0** (ön kenarda 2 kart‑kart başlık) | 2–3, tek kenar |
| Kanal dışında görünen kablo | 47 | 45 | 37 (kanalda kablo yok; kat üstünde 9, gövdede 12, şaside 14, kat altında 2) | ≤ 10 |
| En uzun cihaz kuyruğu (gövde) | – | 31,9 cm | 10,5 cm (`E6`), `E7` 9,8 cm; ötekiler ≤ 8 cm | ≤ 8 cm |
| Kablo denetimi | 0 hata | 0 hata | 0 hata (büküm ≥ 5 × çap, kuyruk ≥ 1,5 cm) | 0 |

**Tutmayan hedefler ve nedeni.** (1) *Toplam ≤ 350 cm:* şarj kablosu olmadan 345 cm; Tesla tarzı port kuyrukta, pil ortada olduğu için
33,5 cm’lik tek kablo şart. (2) *Gövde içi ≤ 6:* kalan 8 kablo servo / IR / sensörün fabrika kuyruğu; daha aşağısı her cihaza ayrı
kontak kartı ister (servo kuyruğunu kesip lehimlemek). (3) *Görünen ≤ 10:* şasi tarafı (pil, ESC, motor fazları, direksiyon servosu,
iki kamera, hall) tek başına 14 kablo ve bu turda dokunulmadı; kat üstündeki `P7`, `YL`, `CL`, `Q2`, `C0` da kanala alınmadı. (4) `E6` 10,5 cm ve `E7` 9,8 cm
8 cm sınırının üstünde (IR alıcıların yeri karta uzak). (5) Su sensörleri (`sens_su_L/R`) hâlâ kablosuz modelde: labirent içinden
yol çizilmedi.

**`ZONE_C` kararı: eklenmedi.** Park sensörleri gövdede olduğu için `ZONE_F` / `ZONE_M` / `ZONE_R`’ye panel kontaklarından bağlanır;
şaside onlara kart gerekmez. Hall sensörü taşıyıcı kartta kaldı (`H1`). Eski dört HC‑SR04, braket kanatları ve iki sonar demeti
(`S123`, `S4`) modelden çıkarıldı; taşıyıcı kart alt soketleri K1–K5 oldu. Pi’de boşalan pinler: GPIO 5, 6, 16, 17, 23, 24, 26, 27.

#### Park sensörleri (12): bağlantı ve `araclar/zifyr.json`

Ayrıntı: [`park-sensorleri.md`](park-sensorleri.md). Sensör başına 3 hat (5 V, GND, IO); panelin içinde kısa lehimli kuyrukla panelin
ped kartına gider, oradan kontakla iskelete. Yan sensörler yan panelin düz yüzünde, iki tekerin arasında (omuz panelinde ve arka tampon
yanında Ø17 mm halkanın sığacağı düz yüzey yok); açılı çerçeveyle (kama) öne / arkaya çevrilir.

| Sensör | Panel | Bakış (0 = ileri, + sağ) | Kama | Kart / kanal | Kontak |
|---|---|---|---|---|---|
| `F1` | `body_bumper_FL` | -35,0° | 6,5° | `ZONE_F` / 0 | `K_PFR` |
| `F2` | `body_bumper_F` | -15,0° | 12,4° | `ZONE_F` / 1 | `K_PFR` |
| `F3` | `body_bumper_F` | 15,0° | 12,4° | `ZONE_F` / 2 | `K_PFR` |
| `F4` | `body_bumper_FR` | 35,0° | 6,5° | `ZONE_F` / 3 | `K_PFR` |
| `SFL` | `body_side_L` | -82,0° | 7,9° | `ZONE_M` / 0 | `K_L3L` |
| `SRL` | `body_side_L` | -105,0° | 14,6° | `ZONE_M` / 1 | `K_L3L` |
| `SRR` | `body_side_R` | 105,0° | 14,6° | `ZONE_M` / 2 | `K_L3R` |
| `SFR` | `body_side_R` | 82,0° | 7,9° | `ZONE_M` / 3 | `K_L3R` |
| `R1` | `body_bumper_RL` | -152,3° | 0,0° | `ZONE_R` / 0 | `K_RL` |
| `R2` | `body_bumper_RL` | -170,0° | 10,0° | `ZONE_R` / 1 | `K_RL` |
| `R3` | `body_bumper_RR` | 170,0° | 10,0° | `ZONE_R` / 2 | `K_RR` |
| `R4` | `body_bumper_RR` | 152,3° | 0,0° | `ZONE_R` / 3 | `K_RR` |

Ateşleme: 3 dilim × 12,5 ms = 37,5 ms çevrim (**26,7 Hz**); dilim 0: F1 F4 R1 R4 · dilim 1: F3 R2 SFL SRR · dilim 2: F2 R3 SFR SRL
(aynı dilimdekilerin konileri kesişmez). Menzil 2–150 cm istenir; gerçek kör bölge için `park-sensorleri.md` §6.

Kapsama (plan görünüşü, 1 cm ızgara, ±35° / 150 cm; `anchors.json → park.kapsama`): öndeki dikdörtgen (araç genişliği × 15–150 cm)
4590 cm²’nin **34 cm²**’si görülmüyor (yalnız iki uzak köşe, ≥ 149 cm; ilk 100 cm’de 0), arkada aynı
(34 cm², ilk 100 cm’de 0). Yan şeritlerde (araç boyu × 15–150 cm) 190 cm² / 7290 cm²
(ilk 100 cm’de 17 cm²: burun ucunun yanındaki küçük üçgen). İki ve daha çok sensörün gördüğü pay: ön %90, arka %95, yan %76.
Görüş konisi denetimi (135 ışın / sensör; kapalı, kapaklar açık + tam kırma iki yön): kesilen ışın 0; yalnız arka servis kapağı açıkken
R2 / R3’te birkaç ışın kapağa çarpar.

```json
"sonars": [
  {"id": "F1", "zone": "F", "ch": 0, "f":  0.408, "r": -0.126, "a":  -35.0, "z": 0.033, "tilt":  3.1},
  {"id": "F2", "zone": "F", "ch": 1, "f":  0.449, "r": -0.049, "a":  -15.0, "z": 0.031, "tilt":  3.1},
  {"id": "F3", "zone": "F", "ch": 2, "f":  0.449, "r":  0.049, "a":   15.0, "z": 0.031, "tilt":  3.1},
  {"id": "F4", "zone": "F", "ch": 3, "f":  0.408, "r":  0.126, "a":   35.0, "z": 0.033, "tilt":  3.1},
  {"id": "SFL", "zone": "M", "ch": 0, "f":  0.233, "r": -0.134, "a":  -82.0, "z": 0.065, "tilt": -6.7},
  {"id": "SRL", "zone": "M", "ch": 1, "f":  0.120, "r": -0.133, "a": -105.0, "z": 0.065, "tilt": -5.1},
  {"id": "SRR", "zone": "M", "ch": 2, "f":  0.120, "r":  0.133, "a":  105.0, "z": 0.065, "tilt": -5.1},
  {"id": "SFR", "zone": "M", "ch": 3, "f":  0.233, "r":  0.134, "a":   82.0, "z": 0.065, "tilt": -6.7},
  {"id": "R1", "zone": "R", "ch": 0, "f": -0.072, "r": -0.132, "a": -152.3, "z": 0.057, "tilt":  0.8},
  {"id": "R2", "zone": "R", "ch": 1, "f": -0.077, "r": -0.070, "a": -170.0, "z": 0.057, "tilt":  0.9},
  {"id": "R3", "zone": "R", "ch": 2, "f": -0.077, "r":  0.070, "a":  170.0, "z": 0.057, "tilt":  0.9},
  {"id": "R4", "zone": "R", "ch": 3, "f": -0.072, "r":  0.132, "a":  152.3, "z": 0.057, "tilt":  0.8}
]
```

`f` = arka aksa göre ileri [m], `r` = sağa [m], `a` = açı [°]; `zone` + `ch` eski `trig` / `echo` yerine. Pi kodu **değiştirilmedi**.

#### Şarj: manyetik port (Tesla tarzı), araçta şarj devresi yok

USB‑C PD + IP2368 modülü kaldırıldı. Şarj kapağının altında yukarı bakan **manyetik, kendiliğinden hizalanan 6 pinli yaylı pim
konnektörü** var (Ø16 mm; 2 güç pimi B+ / B−, 5 A sınıfı + 4 denge ucu B−, B1, B2, B+; mıknatıs kutuplu, ters takılmaz). Sınıf:
“magnetic pogo connector 6P, 5 A güç pimi, 2,54 mm” (CFE / Magconn tipi); güç pimi 5 A olduğundan 2–4 A şarjda pay iki kat. Araçta
dengeleme yok: **harici akıllı denge şarj cihazı** (ISDT / ToolkitRC sınıfı, 3S, 2–4 A) aynı manyetik fişli “şarj istasyonu” kablosuyla
bağlanır; hücre gerilimini, sıcaklığı ve süreyi o izler. Araç içinde porttan pilin arkasındaki ara karta tek kılıfta 6 damarlı `CH`
kablosu iner (2 × 18 AWG + 4 × 24 AWG); pilin XT60’ı ve XH‑4 denge fişi ara karta takılır.

- **Fiş algılama:** fişteki 7. kısa pim (ID direnci 10 k → GND) `CHG_PRESENT`’i çeker. Bu hat şasi tarafında kaldığı için **Pi GPIO 22’de
  kalır** (`ZONE_R` CAN mesajına taşınmadı: port şasi braketinde, kart gövdede; araya fiş eklemek istemedik). `DRIVE_EN` mantığı aynı:
  fiş takılıyken sürüş kilitli.
- **`CHG_DONE` (GPIO 20) ve `CHG_FAULT` (GPIO 13) kalktı:** şarj durumu INA226’dan okunur (akım > 0,1 A = şarj ediyor; akım < 0,1 A ve
  gerilim ≥ 12,5 V = dolu; gerilim > 12,65 V ya da pil NTC’si 0–45 °C dışı = hata).
- **Port ışık halkası:** 8 piksel, `ZONE_R LED0` zincirinin son 8 pikseli (stop bandından sonra). Yarım halka beyaz = kapak açık, fiş yok · aralıklı mavi = bağlandı / hazırlanıyor ·
  yeşil nabız = şarj ediyor · tam halka sabit yeşil = dolu · yanıp sönen amber = hata / sıcaklık. Biçimler renk seçemeyen göz içindir.
- **Kapak:** mikro servo (3,7 g sınıfı) `ZONE_R SRV3`; telefon / 3B sayfadaki “Şarj kapağını aç” ve fiş yaklaşınca (Hall anahtarı
  mıknatısı görür) açılır. `charge_flap` rig özelliği aynı. **Servo ve Hall anahtarı henüz modellenmedi** (yalnız belge).

## v2'de uygulanan hâli (2026-12-21)

Model `blender/v2/src/demet.py` + `kablolar.py`; denetim: 33 kablo, 35 fiş, 26 lehim/klemens ucu, geçiş/çakışma yok, fiş eksen hatası 0°. Yukarıdaki tasarımdan farkları:

- **Yollar ters:** şaside batarya solda, ESC sağda; **sağ kenar** güç sırası (XT30 girişi → sigortalar → düşürücü → Pi USB-C) + sonar/sürüş sinyali, **sol kenar** USB + ışık portları ve gövde kuyrukları.
- **Işık portları:** L1–L4 ışık denetleyicisinin dış kenarında JST-XH 3p; ikinci besleme LP ayrı JST-XH 2p. JST-SM yalnız gövde parça sınırlarında (6 çift ara fiş).
- **I2C yıldız:** HAT Q1 → arayüz kartı → PCA9685 ve INA226.
- **PCA9685 ve UBEC katın altında;** servo/ESC fişleri kat sökülürken alttan çekilir.
- **İki geçit:** şaside bataryanın arkası (güç ve motor), katın altı (UBEC beslemesi + hall).
- **Kat sökümü:** arayüz fişlerine ek olarak S1–S4 ve U1/U2 de çekilir (sonar ve kameralar şasiye bağlı).
- **Bilinen eksik:** bükülme yarıçapı 5 × çap çoğu kabloda tutmuyor (en kötü 0,6 ×), fiş arkası düz kuyruk 0,5–1 cm. 1:10 hacmin sınırı; v3'te tutturulacak.

## v3 (1:8) uygulanan hâli (2026-12-21)

Model `blender/v3/src/demet.py` + `kablolar.py`, ayrıntı `blender/v3/README.md` → Kablo demeti. 47 kablo, üç söküm grubu; denetimde hata 0.

**Kurallar (denetimde hata sayılır):** her uç bir sokete eksenel takılan gerçek ölçülü fiş; bükülme yarıçapı ≥ 5 × çap; fiş arkası düz kuyruk ≥ 1,5 cm; kablo–parça, kablo–kablo ve kablo–yabancı fiş geçişi yok.

**Düzen:** kablolar yalnız araç eksenlerine paralel raylarda ve kısa dik inişlerde gider. Eksenden ≥ 15° sapan (çapraz) uzunluk **136,7 cm'den 25,6 cm'ye** indi; kat ve gövde grubunda 0. Kalan çapraz parça yalnız şasideki kalın güç/motor uçlarının ve sensör demetinin tek S-geçişleri (yükseklik farkı 2 × bükülme yarıçapından küçük, dik adım atılamıyor).

| Grup | Kablolar | Nereye takılır | Sökerken |
|---|---|---|---|
| Gövde | L1–L4 LED zinciri, FL/FR yüzgeç beslemesi (5 V + GND + veri), LiDAR, E1–E7 eklenti, yüzgeç içi esnek demet DL/DR | gövde kartına **üstten dik 14 fiş + 1 yedek**, servis kapağından | kapak kalkar, 14 fiş yukarı çekilir, sonra gövde kalkar |
| Kat | sigorta → UBEC-A / UBEC-B / servo BEC → gövde kartı, Pi USB-C, USB'ler, I2C, hoparlör, yan raylar | kat üstündeki kartlar arasında | katla birlikte kalkar, hiçbiri sökülmez |
| Şasi | pil → XT60 → anahtar → dağıtım → ESC, 3 motor fazı, ön/arka sensör braketi, servo, ESC sinyali, hall | taşıyıcı kartın 7 fişi katın **sağ kenarında alttan** (K1–K7); XT30 + INA fişi **güç kulesinde** | 7 fiş sağ yandan aşağı çekilir; kule fişleri kat kalkarken kendiliğinden ayrılır |

v2'deki **kuyruk besleme kartı ve ikinci besleme (LP) kalktı**: her LED hattı kendi düşürücüsünden tek uçtan beslenir.

**Güç (en kötü 60 mA/piksel, her hat ≤ % 80):**

| Hat | Düşürücü | Yük | Sigorta (pil tarafı, 9,9 V giriş akımına göre) |
|---|---|---|---|
| Ön + kaput zinciri, 126 piksel | UBEC-A 5 V / 10 A | 7,56 A (% 76) | 7,5 A (giriş 4,4 A) |
| Yan + arka zinciri, 162 piksel | UBEC-B 5 V / 15 A, soğutuculu | 9,72 A (% 65) | 10 A (giriş 5,6 A) |
| Pi 5 | 5 V / 5 A düşürücü | — | 5 A (giriş 2,9 A) |
| Eklenti servoları | servo BEC 6 V / 8 A | — | 7,5 A (giriş 5,5 A) |

Yazılım akım sınırı (parlaklık tavanı) ayrıca.

**Yollar:** şaside sol yan koruma üstü güç + motor, sağ yan koruma üstü sinyal. Katta üç güç hattı baştan sona tek doğru (sigorta, düşürücü ve gövde kartı klemensi aynı x'te). Gövde kabloları: fişin üstünde dik kuyruk → kartın üstünde enine köprü → iniş → tavana askılı **iki kablo merdiveni** (sol / sağ, |x| 6,7–9,3 cm) → hedefte dik iniş. Kartta her sırada bir yana en çok bir kablo var, dış şerit öne yakın sıranın; hiçbir kablo başkasının enine kolunu kesmez.

**Yüzgeç LED'leri** (zincir 2: sol solungaç → etek → sabit ön kısım 6 piksel → bıçak 14 piksel → sağ bıçak uçtan köke → sabit → etek → solungaç): FL / FR gövde kartından merdivenle kuyruk boşluğuna iner, yüzgeç kaidesinin altındaki delikten **kaide kanalına** girer ve bıçak burnunun içindeki kök pedine lehimlenir (2 × 22 AWG besleme + 26 AWG veri, gevşek bükümlü). Pedden çıkan esnek demet (DL / DR, 4 × 28 AWG) bıçakla döner; menteşe eksenine 2,4 mm uzakta geçtiği için 7° dönüşte kök ucu yalnız 0,4 mm oynar. Sol bıçağın ucundan dönen veri teli FL ile gövde kartına gelir, tamponlanıp FR ile sağ bıçağın ucuna gider. Şerit parçaları arasındaki kısa köprü telleri kabuk içine yapışık şerit montajının parçasıdır, demete dahil değildir.

## 3. tur (2026-12-22): güncel sayılar

Bu dosyanın üst bölümleri 2. turu anlatır. Güncel topoloji `mimari-tur3.md` § 4–5 ve sonundaki "Uygulama kararları" tablosunda; sayılar `blender/v3/out/anchors.json → kablolar.ozet` içinde.

| Sınıf | Adet | Toplam | Not |
|---|---|---|---|
| Saha (modüller arası) | 11 | 214 cm | X1, X2, X5, U1 kanalda; U2, X3L, X3R, X4L, X4R, X6, X7 kanal dışı |
| Modül içi | 23 | 191 cm | 8 cm'den uzunların en uzunu F_P1 / F_P4 13,4 cm; yüzgeç kartı ve LED ara kablosu kalktı (X4 doğrudan yüzgeç fişine) |
| Şasi | 10 | 127 cm | Üç motor fazı ayrı sayıldı; en uzun J_HALL 19,8 cm |

Denetim: 62 hata (geçiş 22, kablo-kablo 4, fiş 1, yarıçap 28, kuyruk 7). Yol bulunamayan kablo yok.
