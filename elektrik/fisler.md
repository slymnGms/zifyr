# Fişler (3. tur, başlangıç sürümü)

Kaynak [`netlist.json`](netlist.json); tablolar `python3 denetim.py --tablo` ile üretilir (tablolarda opsiyonlar da var, “ops.” diye işaretli).
**Gövde ölçülerinin hepsi (T):** aile adımından hesaplandı, üreticinin çiziminden okunmadı. Kart siparişinden önce üreticinin çizimiyle doğrulanır.

## Modelin bilmesi gerekenler (2b sonrası, eskisinin yerine)

| Konu | Yeni |
|---|---|
| **ANA KART** | **120 × 90 × 1,6 mm** (eski 150 × 105), 4 kat. Üstte 18 mm, altta X0 için 15,5 mm. Pencere yok, sol kılavuz pim için bir Ø 8 delik. 6 × M3, ikisi X0’ın iki yanında, 22–25 mm uzağında; söküm kolunun yataklarını da onlar tutar |
| Üstünde ne var | Sokette hazır ESP32-S3 modülü (≈ 70 × 28 mm (T), üst yüzü karttan 15 mm), iki hazır 5,2 V modülü (63 × 27 × 12 mm (T)), IMU modülü (21 × 16 mm), 6 bıçak sigorta, X1–X7 fişleri. X0 **altta**, ESP32 modülünün altına denk gelebilir |
| ESP32 USB soketi | Kartın kenarına bakar; önünde fiş için **≥ 35 mm** boşluk |
| **Pi 5** | ANA KART’tan ayrı, kat levhasında **yan yana**, bileşen yüzü yukarı, 4 × M2,5 × 6 mm ayak. Yığın yok: Active Cooler’ın üstü açık. USB soketleri kat kenarına |
| Pi ↔ ANA KART | **`K_BEYIN`**: ANA KART → Pi’nin 40 pinli başlığındaki [Pi şeridi](pi-seridi-sema.md); 12 V, GND, seri hat, sıfırlama, BOOT. **Seri veri için** ESP32 modülünden R7 sökülür ve Pi yazılımı tamamlanır; o güne kadar veri `K_USB`’den gidebilir (USB-A → USB-C/mikro, VBUS teli kesik). Eski kurulum: `denetim.py --yapi eski` |
| Pi 5 V | Pi şeridinden, 40 pinli başlıktan. `K_USBC` şeritle birlikte takılmaz |
| Pi 5 V, eski kurulum | `K_PI` (ANA KART’ta JST VH 2 pim, düşürücüde **vidalı klemens**) → katta duran üçüncü 5,2 V modülü (63 × 27 × 12 mm (T), 2 × M2,5) → `K_USBC` → Pi’nin USB-C güç soketi |
| GPS | Antenli hazır modül (≈ 26 × 35 × 9 mm (T)), kat levhasının üst kenarında, göğe bakar, üstünde metal ya da karbon yok; `K_GPS` 14 cm |
| **`K_USBC` sökülebilir** (eski kurulum) | 0,9 cm’lik lehimli saplama takılamaz: soketten ≈ 7 mm (T) düz çekiş ister, iki ucu da vidalı parçaya bağlı. Yerine **8 cm, 18 AWG, 90° USB-C fişli kablo**; düşürücü ucu vidalı klemens. Soketin önünde ≥ 20 mm (T) boşluk. Pi değişince fiş çekilir. `P5_OUT` modelde lehim yerine klemens olmalı |
| `K_USB`, `K_GPS` | Boylar modelden: 6,4 ve 1,3 cm. `K_GPS`’in 1,3 cm’si ancak GPS modülü **vidalanmadan önce** takılırsa olur; ≥ 4 cm’lik ilmek önerilir. `K_USB` bu boyda hazır satılmaz: VBUS teli zaten kesileceği için uçlu kablodan kısaltılır |
| `U2` | Kanalda değil (USB fişi sığmaz); amortisör kulesinin arkasından |
| Kat içi kablo | 2 (`K_BEYIN`, `K_GPS`); eski kurulumda 4 (`K_USB`, `K_PI`, `K_USBC`, `K_GPS`); sesle + `K_SES`, `K_SPK`; ısı modülüyle + `X6_ISI` |
| **ZONE_R iki yüzlü dizilir** | Ön yüz: R_L4, R_P1 (tezgâhta takılır). Arka yüz: X2, X4L/R, R_P2…R_P4 (arka servis ağzından görünür). İki yüzde de 17 mm fiş yüksekliği |
| **Port kartı** | X5 **alt yüzde**; altta 17 mm |
| Ses | Hazır MAX98357A modülü (≈ 19 × 18 mm (T)) Pi’nin sağında; hoparlör **30 × 40 mm**, [yedek modül yerinin](kartlar.md) arkasında. `K_SES`’in Pi ucu lehimlidir: Pi şeridinin üstüne 2 mm çıkan pimler. ANA KART’ta değil: ses Pi’den çıkıyor, ESP32 üzerinden geçirmek hem pin hem yazılım isterdi |
| X3 | 8 pim kaldı, 7. pim VPARK_M (park beslemesi) |
| X6 | 7 pimli gövde kaldı. Fanın kendi teli doğrudan buraya gelir: kırmızı 1, siyah 2, sarı 4. SHT40 ya da ısı modülü (`isi`) istenirse 4 tel daha (3, 5, 6, 7) aynı fişe takılır; ısı modülününkiler fişin arkasında fan telinden ayrılır |
| X7 | Öbür ucu LED şeridine lehimli: 1 + 2 artı, 3 + 4 eksi, 5 veri (330 Ω üzerinden). 220 µF ve 100 nF şeridin ucunda |
| **Yüzgeç: ara kart yok** | X4L/R (10,8 cm) ZONE_R’den doğrudan yüzgecin **kuyruk fişine** gider: 5 V, 2 × GND, LED verisi. Kuyruk fişi yüzgeç çekirdeğinin altında, kalça panelinin ağzında; dik Nano-Fit başlığın pinlerine tel lehimlenir, baskı yuvaya oturur. Sıra: panel takılır → X4 ağızdan uzatılıp takılır → yüzgeç dıştan oturur, 2 × M3. Ağızda fiş için ≥ 12 × 11 mm (T) |
| Yüzgecin direnci ve kondansatörü | **330 Ω** veri direnci: ZONE_R’de, 74AHCT125 çıkışında, X4 pim 6’nın yanında. **220 µF**: ZONE_R’de, `F_X4L/R` sigortasından sonra, pim 4–5 arası. Yüzgeçte yalnız **22 µF 10 V seramik** (0805/1206), kuyruk fişinin 4–5. pinlerine lehimli |
| Yüzgeç, hava freni, kalkan servoları | başlangıçta **yok**: `ZL_SRV`, `ZR_SRV`, `R_E2`, `F_E1` fişleri dizilmez. X4L/R 6 pim kalır; 1 (`V6_R`) ve 3 (`FIN_PWM`) pimleri boş, 4 tel. Servo açılınca bu iki tel eklenir, servo kuyruk fişinin 1–3. pinlerine bağlanır. Hava freni paneli `carrier_rear`’a vidayla sabit. ZONE_R’de 6 V düşürücünün yeri (≈ 25 × 20 mm (T)) boş durur, kart ölçüsü değişmez. `F6` sigortası başlangıçta 5 A, bu servolardan biri açılınca 10 A |
| X8L/R, `F_LID`, `R_LID0/1`, `R_TC`, `R_E8` | başlangıçta **yok**; kartta yerleri boş |
| **Genişleme: `F_EK`, `R_EK`** | Kartta dizili. 6 uçlu PH: 5 V (0,5 A), GND, SDA, SCL, TX, RX; sinyaller 3,3 V ([ayrıntı](bolge-kartlari-sema.md), § 10). Zemin sensörü 1–4, kızılötesi alıcı 1, 2 ve 6. uçları kullanır |
| **Kit tanıma: `R_KIT`** | ZONE_R’nin alt kenarında üç lehim pedi (GND, A, B), fiş yok. Gövdedeki iki manyetik anahtarın telleri lehimlenir; bugün boş ([ayrıntı](bolge-kartlari-sema.md), § 10) |

- **X0:** erkek yarı ANA KART’ın altında, dişi yarı GÜÇ KARTI’nda (dik, yukarı bakar). Takılı iki kart arası **15,5 mm** (Molex çizimi: 15,24 +1,27 / −0; [ayrıntı](guc-karti-sema.md)).
- X0’ı fişin kendisi hizalamaz: brakette iki konik pim (Ø 5 mm, fişten **≥ 8 mm önce** girer, kalan yanal pay ≤ ± 0,5 mm). Kuvvet ≈ 100 N (T): takarken söküm kolunun iki yatağına elle bastırılır, sökerken kolun tutamağı yukarı çekilir (≈ 21 N). İskelet vidaları fişi ne oturtur ne kaldırır: kat levhası kırılır.
- Dik fişin üstünde kablo dönüşü için **takılı yükseklik + 1 × bükülme yarıçapı** boş kalmalı.
- L / R fişler Nano-Fit anahtar A (siyah) / B (doğal renk): sol siyah, sağ doğal.
- `YL_LED`, `YR_LED`: fiş değil, modül kartına **lehimli** kuyruk.

## Sözleşmeden (`mimari-tur3.md`) sapmalar

| # | Sözleşme | Elektrikte seçilen | Neden |
|---|---|---|---|
| 1 | X0: VBAT × 3, GND × 3, direksiyon 6 V | **2×12:** VBAT × 4, GND × 4, SGND, şarj ±, denge × 4, 3V3, SDA, SCL, hall, 2 PWM, `PWR_BTN`, `CHG_PRESENT_N`, `PWR_KILL_N`. 6 V geçmez | 3 pim en kötüde 5,6 A/pim ister (sınır 4,8) |
| 2 | X5’te NTC, GND | Tek sıra 1×8: şarj +, B+, B2, B1, B−, şarj −, boş, `CHG_PRESENT_N` | Denge soketi B+ ve B− ölçüm ucu da ister; komşu pimler arası en çok 1 hücre |
| 3 | Ters gerilim ANA KART’ta | GÜÇ KARTI’nda (Q1), X0’dan önce | Tek yonga: ters gerilim + yumuşak açma + ana anahtar |
| 4 | Saha kablosu ≤ 12 / ≤ 230 cm | Başlangıçta **12 / 225 cm** (modelden; X6 ve X7 eski `H_FAN` ve `KP_LED`’in yolunu da kapsıyor, sınır bu yüzden 220’den 230’a çıktı); su sensörüyle 14 / ≈ 254 cm | Eski 195 cm, X4’ün yüzgeç kartına giden 3,1 cm’lik hâliydi; şimdi yüzgece kadar 10,8 cm |
| 5 | Şasi kablosu ≤ 8 | **10 kablo / 127 cm**, üç motor fazı ayrı ayrı sayılınca; **8 / 97 cm**, fazlar tek demet sayılınca. Montajda üç ayrı mermi fiş takılır | Sözleşmedeki 8, demet sayımıyla tutar; denge kuyruğu ve pil NTC’si pil güvenliği için |
| 6 | § 2b “ses: kartta boş yer” | Yer katta, Pi’nin yanında | Yukarıdaki tablo |
| 7 | Orta kaput / güverte algılayıcısının fişi yok | ANA KART’ta iki boş Hall yeri (`kapak_algi`); mıknatıs ≤ 12 mm | Kablo eklemez |

## X0 seçimi

| | A. Mini-Fit BMI 2×12 (**seçilen**) | B. Micro-Fit BMI 2×12 | C. 2 × Hirose FX23L | D. Yaylı pim bloğu |
|---|---|---|---|---|
| Pim akımı | 13 A en yüksek; 24 devrede standart uçla 6 A | doğrulanmadı; Micro-Fit satıcı listelerinde 5 A | güç 4 × 3 A, sinyal 0,5 A | ≈ 2 A (eski turdaki sınıf) |
| 16,9 A VBAT için | 4 pim, %71 | 5–6 pim, 2×14 gerekir | iki fişte 8 güç pimi: VBAT + GND’ye yetmez | ≈ 11 + 11 pim |
| Yüzer pay | Molex: 2,54 mm’ye kadar “float” (hangi eksen, hangi montaj: doğrulanmadı) | benzer aile, doğrulanmadı | ± 0,6 mm X ve Y | ± 1 mm |
| Takma kuvveti | ≈ 100 N (T) | ≈ 70 N (T) | düşük (doğrulanmadı) | sürekli bası ≈ 1 N/pim (T) |
| Kart arası | 15,5 mm | ≈ 18 mm (T) | 8 / 10 / 12 mm | 5–8 mm |
| Ömür | kart–kart kalay 75, altın 100 takma (Molex PS-5556-002); ürün sayfaları ikisine de 30 yazar, 30 alındı | doğrulanmadı | 100 sınıfı (doğrulanmadı) | binlerce |
| Tuzak | yüksek kuvvet, az takma ömrü. Altın ömür için gerekmez; iki yarı **aynı kaplama** olmalı ([ayrıntı](guc-karti-sema.md)) | akım payı yok | hizalama ince, pahalı | titreşimde anlık kopma |

A seçildi: tek fişte akım payı bırakan tek seçenek. 30 takmayı geçince uçlar değil iki kart fişi değişir; geliştirme sırasında gövdeyi gereksiz indirip kaldırma.

## Öbür aileler

| | Nano-Fit 2,50 (**X3–X7**) | JST PUD / PHD | JST XH / PH |
|---|---|---|---|
| Kilit | mandal + TPA | mandal | yalnız sürtünme |
| Anahtar | mekanik anahtar + renk (L/R bununla ayrılır) | yok | yok |
| Akım | 6,5 A listede, 5 A alındı | 3 A sınıfı (T) | 3 A / 2 A |
| Eksi | krimp pensesi pahalı: **hazır krimpli tel** al | L/R karışır | titreşimde çıkar; yalnız modül içinde kullanıldı |

X1 / X2 Micro-Fit 2×4 (aynı pin düzeni; ANA KART’taki Nano-Fit’lere fiziksel olarak girmez).

<!-- TABLO:BAS (denetim.py --tablo üretir, elle değiştirme) -->
### Fişler

| Ad | a → b | Aile, diziliş, anahtar | Gövde G × D × takılı Y (mm) | Kuvvet (N) | Kablo demeti Ø (mm) | Bükülme (mm) | Boy (cm) | En yüksek pim akımı |
|---|---|---|---|---|---|---|---|---|
| **X0** | GUC → ANA | minifit_bmi 2x12 | 59.4 × 15 × 15.5 | 100 | – | – | – | 4.35 A / 6 A (%72) |
| **X1** | ANA → ZONE_F | microfit_2x4 2x4 | 14 × 10.5 × 17 | 35 | 4.1 | 20.5 | 18.2 | 1.65 A / 5 A (%33) |
| **X2** | ANA → ZONE_R | microfit_2x4 2x4 | 14 × 10.5 × 17 | 35 | 4.6 | 23.0 | 19.2 | 3.40 A / 5 A (%68) |
| **X3L** | ANA → YAN_L | nanofit_2 2x4 A | 11.5 × 8.6 × 15 | 30 | 3.5 | 17.5 | 13.2 | 1.11 A / 5 A (%22) |
| **X3R** | ANA → YAN_R | nanofit_2 2x4 B | 11.5 × 8.6 × 15 | 30 | 3.5 | 17.5 | 20 | 1.11 A / 5 A (%22) |
| **X4L** | ZONE_R → YUZGEC_L | nanofit_2 2x3 A | 9 × 8.6 × 15 | 30 | 3.3 | 16.5 | 11.4 | 1.20 A / 5 A (%24) |
| **X4R** | ZONE_R → YUZGEC_R | nanofit_2 2x3 B | 9 × 8.6 × 15 | 30 | 3.3 | 16.5 | 9.5 | 1.20 A / 5 A (%24) |
| **X5** | ANA → PORT | nanofit_1 1x8 | 21.5 × 6.2 × 15 | 30 | 3.7 | 18.5 | 23.6 | 3.00 A / 5 A (%60) |
| **X6** | ANA → FAN | nanofit_1 1x7 | 19 × 6.2 × 15 | 30 | 2.0 | 10.0 | 13.5 | 0.25 A / 5 A (%5) |
| **X7** | ANA → LED_KAPUT | nanofit_1 1x5 | 14 × 6.2 × 15 | 30 | 4.4 | 44.0 | 23.3 | 1.68 A / 5 A (%34) |
| **X8L** (ops. `su`) | ANA → SU_L | nanofit_1 1x2 A | 6.5 × 6.2 × 15 | 30 | 1.6 | 8.0 | 22 (T) | 0.00 A / 5 A (%0) |
| **X8R** (ops. `su`) | ANA → SU_R | nanofit_1 1x2 A | 6.5 × 6.2 × 15 | 30 | 1.6 | 8.0 | 22 (T) | 0.00 A / 5 A (%0) |
| **X9** | ZONE_F → BURUN | baslik 2x6 | 15.8 × 5.2 × 11.05 | 20 | – | – | – | 0.06 A / 3 A (%2) |
| **U1** | PI → KAM_ON | usb_a 1x4 | 14 × 18 × 7 | 20 | 2.3 | 11.5 | 49.4 | 0.50 A / 1.5 A (%33) |
| **U2** | PI → KAM_ARKA | usb_a 1x4 | 14 × 18 × 7 | 20 | 2.3 | 11.5 | 13.9 | 0.50 A / 1.5 A (%33) |
| **J_ISIM** (ops. `isi`) | ISI → NTC_MOTOR | ph 1x2 | 5.9 × 4.5 × 8 | 10 | 1.8 | 9.0 | 20.4 | 0.00 A / 2 A (%0) |
| **J_ISIE** (ops. `isi`) | ISI → NTC_ESC | ph 1x3 | 7.9 × 4.5 × 8 | 10 | 1.8 | 9.0 | 14.4 | 0.00 A / 2 A (%0) |
| **J_BAT** | PIL → GUC | xt60 1x2 | 18.2 × 16 × 8.4 | 60 | 7.3 | 22.5 | 7.1 | 29.00 A / 45 A (%64) |
| **J_BAL** | PIL → GUC | xh 1x4 | 12.4 × 5.8 × 9.8 | 20 | 2.9 | 14.5 | 7.9 | 0.50 A / 3 A (%17) |
| **J_ESC** | GUC → ESC | xt60 1x2 | 18.2 × 16 × 8.4 | 60 | 7.3 | 22.5 | 13.4 | 20.00 A / 45 A (%44) |
| **M_A** | ESC → MOTOR | mermi4 1x1 | 6 × 6 × 20 | 30 | 4.5 | 22.5 | 15.7 | 20.00 A / 70 A (%29) |
| **M_B** | ESC → MOTOR | mermi4 1x1 | 6 × 6 × 20 | 30 | 4.5 | 22.5 | 15.4 | 20.00 A / 70 A (%29) |
| **M_C** | ESC → MOTOR | mermi4 1x1 | 6 × 6 × 20 | 30 | 4.5 | 22.5 | 15.5 | 20.00 A / 70 A (%29) |
| **J_STEER** | GUC → SRV_DIREKSIYON | servo 1x3 | 7.6 × 2.6 × 14 | 8 | 2.5 | 12.5 | 10.5 | 2.35 A / 3 A (%78) |
| **J_ESCS** | GUC → ESC | ph 1x3 | 7.9 × 4.5 × 8 | 10 | 2.0 | 10.0 | 7 | 0.01 A / 2 A (%0) |
| **J_HALL** | GUC → HALL_SENS | ph 1x4 | 9.9 × 7.6 × 4.8 | 10 | 2.0 | 10.0 | 18.8 | 0.01 A / 2 A (%0) |
| **J_NTC** | GUC → PIL_NTC | ph 1x2 | 5.9 × 4.5 × 8 | 10 | 1.6 | 8.0 | 7.1 | 0.00 A / 2 A (%0) |
| **PORT_FIS** | PORT → SARJ_CIHAZI | manyetik 1x8 | 36 × 8 × 8 | 5 | – | – | – | 3.00 A / 5 A (%60) |
| **F_L1** | ZONE_F → LED_ON | nanofit_1 1x5 | 14 × 6.2 × 15 | 30 | 3.2 | 16.0 | 7.5 | 2.10 A / 5 A (%42) |
| **R_L4** | ZONE_R → LED_ARKA | nanofit_1 1x5 | 14 × 6.2 × 15 | 30 | 3.2 | 16.0 | 11 | 1.74 A / 5 A (%35) |
| **F_E1** (ops. `kalkan`) | ZONE_F → SRV_KALKAN | servo 1x3 | 7.6 × 2.6 × 14 | 8 | 2.5 | 12.5 | 8 (T) | 0.80 A / 3 A (%27) |
| **R_E2** (ops. `hava_freni`) | ZONE_R → SRV_FREN | servo 1x3 | 7.6 × 2.6 × 14 | 8 | 2.5 | 12.5 | 8 (T) | 2.00 A / 3 A (%67) |
| **R_E8** (ops. `sarj_kapak_servo`) | ZONE_R → SRV_KAPAK | servo 1x3 | 7.6 × 2.6 × 14 | 8 | 2.5 | 12.5 | 8 (T) | 0.70 A / 3 A (%23) |
| **F_P1** | ZONE_F → PARK_F1 | xh 1x3 | 9.9 × 5.8 × 9.8 | 20 | 2.0 | 10.0 | 10 | 0.03 A / 3 A (%1) |
| **R_P1** | ZONE_R → PARK_R1 | xh 1x3 | 9.9 × 5.8 × 9.8 | 20 | 2.0 | 10.0 | 8.4 | 0.03 A / 3 A (%1) |
| **F_P2** | ZONE_F → PARK_F2 | xh 1x3 | 9.9 × 5.8 × 9.8 | 20 | 2.0 | 10.0 | 8.5 | 0.03 A / 3 A (%1) |
| **R_P2** | ZONE_R → PARK_R2 | xh 1x3 | 9.9 × 5.8 × 9.8 | 20 | 2.0 | 10.0 | 4.7 | 0.03 A / 3 A (%1) |
| **F_P3** | ZONE_F → PARK_F3 | xh 1x3 | 9.9 × 5.8 × 9.8 | 20 | 2.0 | 10.0 | 8.1 | 0.03 A / 3 A (%1) |
| **R_P3** | ZONE_R → PARK_R3 | xh 1x3 | 9.9 × 5.8 × 9.8 | 20 | 2.0 | 10.0 | 4.7 | 0.03 A / 3 A (%1) |
| **F_P4** | ZONE_F → PARK_F4 | xh 1x3 | 9.9 × 5.8 × 9.8 | 20 | 2.0 | 10.0 | 10 | 0.03 A / 3 A (%1) |
| **R_P4** | ZONE_R → PARK_R4 | xh 1x3 | 9.9 × 5.8 × 9.8 | 20 | 2.0 | 10.0 | 9.7 | 0.03 A / 3 A (%1) |
| **R_HALKA** | LED_ARKA → PORT_HALKA | lehim 1x3 | 8 × 4 × 3 | 0 | 1.7 | 8.5 | 4.9 | 0.48 A / 5 A (%10) |
| **F_E5** | ZONE_F → IR_TABANCA | xh 1x4 | 12.4 × 5.8 × 9.8 | 20 | 2.3 | 11.5 | 10.1 | 0.15 A / 3 A (%5) |
| **F_LID** (ops. `kapak_algi`) | ZONE_F → REED_BURUN | ph 1x2 | 5.9 × 4.5 × 8 | 10 | 1.6 | 8.0 | 8 (T) | 0.01 A / 2 A (%0) |
| **R_LID0** (ops. `kapak_algi`) | ZONE_R → REED_SERVIS | ph 1x2 | 5.9 × 4.5 × 8 | 10 | 1.6 | 8.0 | 8 (T) | 0.01 A / 2 A (%0) |
| **R_LID1** (ops. `kapak_algi`) | ZONE_R → REED_SARJ | ph 1x2 | 5.9 × 4.5 × 8 | 10 | 1.6 | 8.0 | 8 (T) | 0.01 A / 2 A (%0) |
| **R_TC** (ops. `sht40`) | ZONE_R → SHT_CIKIS | ph 1x4 | 9.9 × 4.5 × 8 | 10 | 2.3 | 11.5 | 8 (T) | 0.01 A / 2 A (%0) |
| **YL_P1** | YAN_L → PARK_SFL | xh 1x3 | 9.9 × 5.8 × 9.8 | 20 | 2.2 | 11.0 | 4.7 | 0.03 A / 3 A (%1) |
| **YL_P2** | YAN_L → PARK_SRL | xh 1x3 | 9.9 × 5.8 × 9.8 | 20 | 2.2 | 11.0 | 5.2 | 0.03 A / 3 A (%1) |
| **YL_LED** | YAN_L → LED_YAN_L | lehim 1x3 | 8 × 4 × 3 | 0 | 2.5 | 12.5 | 3.6 | 2.16 A / 5 A (%43) |
| **ZL_SRV** (ops. `yuzgec_servo`) | YUZGEC_L → SRV_YUZGEC_L | servo 1x3 | 7.6 × 2.6 × 14 | 8 | 2.5 | 12.5 | 6 (T) | 0.80 A / 3 A (%27) |
| **YR_P1** | YAN_R → PARK_SRR | xh 1x3 | 9.9 × 5.8 × 9.8 | 20 | 2.2 | 11.0 | 5.2 | 0.03 A / 3 A (%1) |
| **YR_P2** | YAN_R → PARK_SFR | xh 1x3 | 9.9 × 5.8 × 9.8 | 20 | 2.2 | 11.0 | 4.7 | 0.03 A / 3 A (%1) |
| **YR_LED** | YAN_R → LED_YAN_R | lehim 1x3 | 8 × 4 × 3 | 0 | 2.5 | 12.5 | 3.6 | 2.16 A / 5 A (%43) |
| **ZR_SRV** (ops. `yuzgec_servo`) | YUZGEC_R → SRV_YUZGEC_R | servo 1x3 | 7.6 × 2.6 × 14 | 8 | 2.5 | 12.5 | 6 (T) | 0.80 A / 3 A (%27) |
| **K_GPS** | ANA → GPS | ph 1x4 | 9.9 × 4.5 × 8 | 10 | 2.3 | 11.5 | 4 | 0.06 A / 2 A (%3) |
| **K_SES** (ops. `ses`) | PI → SES | xh 1x6 | 17.4 × 5.8 × 9.8 | 20 | 2.9 | 14.5 | 7.8 | 0.80 A / 3 A (%27) |
| **K_SPK** (ops. `ses`) | SES → HOPARLOR | ph 1x2 | 5.9 × 4.5 × 8 | 10 | 1.8 | 9.0 | 4.6 | 0.90 A / 2 A (%45) |
| **F_EK** (ops. `dusme`, `ir_alici`) | ZONE_F → TOF_ON | ph 1x6 | 15.9 × 4.5 × 8 | 10 | 2.6 | 13.0 | 12.9 | 0.05 A / 2 A (%2) |
| **R_EK** (ops. `dusme`, `ir_alici`) | ZONE_R → TOF_ARKA | ph 1x6 | 15.9 × 4.5 × 8 | 10 | 2.6 | 13.0 | 11.6 | 0.05 A / 2 A (%2) |
| **X6_ISI** (ops. `isi`) | ANA → ISI | lehim 1x4 | 10 × 3 × 2 | 0 | 2.3 | 11.5 | 8.4 | 0.01 A / 5 A (%0) |
| **K_BEYIN** | ANA → PI_SERIT | nanofit_2 2x3 A | 9 × 8.6 × 15 | 30 | 4.0 | 12.0 | 9.4 | 2.35 A / 5 A (%47) |
| **J_PI** | PI_SERIT → PI | gpio40 2x20 | 51 × 5.1 × 8.5 | 40 | – | – | – | 2.00 A / 3 A (%67) |

### Yapı `pi_seridi` (olağan kurulum)

Pi şeridi (pi-seridi-sema.md): K_PI, K_USBC, K_USB ve hazır 5 V modülünün yerine tek kablo. 2026-12-25’ten beri olağan kurulum; eski üç kablolu kurulum da durur (python3 denetim.py --yapi eski), ANA KART aynıdır. Seri VERİ hattı için ESP32 modülünde R7 sökülmeli ve Pi yazılımı hazır olmalı; o güne kadar veri için K_USB geçici takılabilir (K_USBC şeritle birlikte asla). Düşenler: `K_PI`, `K_USBC`, `K_USB`, `U_5PI`, `Pi 5 (USB ≤ 1,6 A dahil)`. Gelenler:

| Fiş | a → b | Aile, diziliş, anahtar | Boy (cm) | Pimler |
|---|---|---|---|---|
| **K_BEYIN** | ANA → PI_SERIT | nanofit_2 2x3 A | 9.4 (T) | 1 `VBAT_PI` (2.35 A) · 2 `KB_TX` · 3 `KB_RX` · 4 `GND` (2.35 A) · 5 `KB_RST` · 6 `KB_BOOT` |
| **J_PI** | PI_SERIT → PI | gpio40 2x20  | – | 2 `V5_PI` (2 A) · 4 `V5_PI` (2 A) · 6 `GND` (0.5 A) · 8 `PI_TXD` · 9 `GND` (0.5 A) · 10 `PI_RXD` · 14 `GND` (0.5 A) · 16 `PI_RESET` · 18 `PI_BOOT` · 20 `GND` (0.5 A) · 25 `GND` (0.5 A) · 30 `GND` (0.5 A) · 34 `GND` (0.5 A) · 39 `GND` (0.5 A) |

### Etiketler (özdeş fişler)

Aynı kartta birbirine takılabilen fişler. Metin kablonun **iki ucuna** ve kart başlığının yanına aynen yazılır; yanlış takılırsa bir şey yanmaz, kanal karışır.

| Kart | Etiket metni | Gider |
|---|---|---|
| ZONE_R | `R_E2 hava freni` (ops. `hava_freni`) | SRV_FREN |
| ZONE_R | `R_E8 şarj kapağı` (ops. `sarj_kapak_servo`) | SRV_KAPAK |
| ZONE_F | `F_P1 ön sol dış` | PARK_F1 |
| ZONE_R | `R_P1 arka sol dış` | PARK_R1 |
| ZONE_F | `F_P2 ön sol iç` | PARK_F2 |
| ZONE_R | `R_P2 arka sol iç` | PARK_R2 |
| ZONE_F | `F_P3 ön sağ iç` | PARK_F3 |
| ZONE_R | `R_P3 arka sağ iç` | PARK_R3 |
| ZONE_F | `F_P4 ön sağ dış` | PARK_F4 |
| ZONE_R | `R_P4 arka sağ dış` | PARK_R4 |
| LED_ARKA | `R_HALKA şarj halkası` | PORT_HALKA |
| ZONE_R | `R_LID0 arka servis` (ops. `kapak_algi`) | REED_SERVIS |
| ZONE_R | `R_LID1 şarj kapağı` (ops. `kapak_algi`) | REED_SARJ |
| YAN_L | `YL_P1 sol yan, ön` | PARK_SFL |
| YAN_L | `YL_P2 sol yan, arka` | PARK_SRL |
| YAN_R | `YR_P1 sağ yan, arka` | PARK_SRR |
| YAN_R | `YR_P2 sağ yan, ön` | PARK_SFR |

### Pim düzenleri (saha ve şasi fişleri)

Çift sıralı fişte ilk yarı üst sıradır (1…n/2), ikinci yarı alt sıra. Parantez: AWG, en yüksek akım.

| Fiş | Pimler |
|---|---|
| X0 | 1 `VBAT` · 2 `VBAT` · 3 `GND` · 4 `SGND` · 5 `SDA` · 6 `HALL` · 7 `ESC_PWM` · 8 `PWR_KILL_N` · 9 `GND` · 10 `BAL_BN` · 11 `BAL_B1` · 12 `CHG_P` · 13 `VBAT` · 14 `VBAT` · 15 `GND` · 16 `V3_ANA` · 17 `SCL` · 18 `STEER_PWM` · 19 `PWR_BTN` · 20 `CHG_PRESENT_N` · 21 `GND` · 22 `CHG_N` · 23 `BAL_B2` · 24 `BAL_BP` |
| X1 | 1 `VBAT_F` (20, 1.65 A) · 2 `GND` (20, 1.6 A) · 3 `CANH` · 4 `PWR_BTN` · 5 `VBAT_F` (20, 1.65 A) · 6 `GND` (20, 1.6 A) · 7 `CANL` · 8 `DRIVE_EN` |
| X2 | 1 `VBAT_R` (18, 3.4 A) · 2 `GND` (18, 3.4 A) · 3 `CANH` · 4 `PWR_BTN` · 5 `VBAT_R` (18, 3.4 A) · 6 `GND` (18, 3.4 A) · 7 `CANL` · 8 `DRIVE_EN` |
| X3L | 1 `V5_X3L` (22, 1.11 A) · 2 `GND` (22, 1.11 A) · 3 `LED_YL` · 4 `PARK_SFL` · 5 `V5_X3L` (22, 1.11 A) · 6 `GND` (22, 1.11 A) · 7 `VPARK_M` · 8 `PARK_SRL` |
| X3R | 1 `V5_X3R` (22, 1.11 A) · 2 `GND` (22, 1.11 A) · 3 `LED_YR` · 4 `PARK_SRR` · 5 `V5_X3R` (22, 1.11 A) · 6 `GND` (22, 1.11 A) · 7 `VPARK_M` · 8 `PARK_SFR` |
| X4L | 1 `V6_R` (22, 0.8 A) · 2 `GND` (22, 1.05 A) · 3 `FIN_PWM_L` · 4 `V5_X4L` (22, 1.2 A) · 5 `GND` (22, 1.05 A) · 6 `LED_FL` |
| X4R | 1 `V6_R` (22, 0.8 A) · 2 `GND` (22, 1.05 A) · 3 `FIN_PWM_R` · 4 `V5_X4R` (22, 1.2 A) · 5 `GND` (22, 1.05 A) · 6 `LED_FR` |
| X5 | 1 `CHG_P` (20, 3 A) · 2 `BAL_BP` (24, 0.5 A) · 3 `BAL_B2` (24, 0.5 A) · 4 `BAL_B1` (24, 0.5 A) · 5 `BAL_BN` (24, 0.5 A) · 6 `CHG_N` (20, 3 A) · 7 `BOS` · 8 `CHG_PRESENT_N` |
| X6 | 1 `VBAT_FAN` (26, 0.25 A) · 2 `FAN_DRN` (26, 0.25 A) · 3 `GND` · 4 `FAN_TACH` · 5 `V3_ANA` · 6 `SDA` · 7 `SCL` |
| X7 | 1 `V5_X7` (22, 1.68 A) · 2 `V5_X7` (22, 1.68 A) · 3 `GND` (22, 1.68 A) · 4 `GND` (22, 1.68 A) · 5 `LED_K` |
| X8L | 1 `SU_L` · 2 `GND` |
| X8R | 1 `SU_R` · 2 `GND` |
| X9 | 1 `V3_F` · 2 `GND` · 3 `F_SDA` · 4 `F_SCL` · 5 `GND` · 6 `PWR_BTN` · 7 `BTN_LED` · 8 `GND` · 9 `USB_DP` · 10 `USB_DN` · 11 `GND` · 12 `BOS` |
| U1 | 1 `USB5_U1` (24, 0.5 A) · 2 `U1_DN` · 3 `U1_DP` · 4 `GND` (24, 0.5 A) |
| U2 | 1 `USB5_U2` (24, 0.5 A) · 2 `U2_DN` · 3 `U2_DP` · 4 `GND` (24, 0.5 A) |
| J_ISIM | 1 `NTC_M` · 2 `GND` |
| J_ISIE | 1 `NTC_E` · 2 `BOS` · 3 `GND` |
| J_BAT | 1 `BAT_P` (12, 29 A) · 2 `BAT_N` (12, 29 A) |
| J_BAL | 1 `CELL_BN` (22, 0.5 A) · 2 `CELL_B1` (22, 0.5 A) · 3 `CELL_B2` (22, 0.5 A) · 4 `CELL_BP` (22, 0.5 A) |
| J_ESC | 1 `ESC_P` (12, 20 A) · 2 `ESC_N` (12, 20 A) |
| M_A | 1 `FAZ_A` (12, 20 A) |
| M_B | 1 `FAZ_B` (12, 20 A) |
| M_C | 1 `FAZ_C` (12, 20 A) |
| J_STEER | 1 `GND` (22, 2.35 A) · 2 `V6_S` (22, 2.35 A) · 3 `STEER_PWM` |
| J_ESCS | 1 `ESC_SG` · 2 `ESC_BEC` · 3 `ESC_PWM` |
| J_HALL | 1 `V3_ANA` · 2 `GND` · 3 `HALL` · 4 `BOS` |
| J_NTC | 1 `NTC_PIL` · 2 `GND` |
| PORT_FIS | 1 `CHG_P` · 2 `BAL_BP` · 3 `BAL_B2` · 4 `BAL_B1` · 5 `BAL_BN` · 6 `CHG_N` · 7 `BOS` · 8 `CHG_PRESENT_N` |

### Aileler

| Aile | Parça | Pim sınırı (denetimde) | Kaynak notu | Doğrulandı |
|---|---|---|---|---|
| `minifit_bmi` Molex Mini-Fit BMI 2×12, dik, kart–kart, 4,20 mm | 15-24-7240 (seri 42385, dişi, GÜÇ KARTI) ↔ 15-24-6242 (seri 42440, dik erkek, ANA KART) | 6 A × 0,8 | 13 A en yüksek (Molex); 12–24 devrede standart uçla 6 A (Farnell kopyası veri sayfası) | kısmi |
| `microfit_2x4` Molex Micro-Fit 3.0 2×4 | 43045-0812 (dik başlık) ↔ 43025-0800 + 43030 serisi dişi uç | 5 A × 0,8 | satıcı listelerinde 5 A, Molex kaynaklı listede 8,5 A; 5 A alındı | kısmi |
| `nanofit_2` Molex Nano-Fit 2,50 mm, çift sıra | 105310 serisi (anahtar A: 105310-1208 siyah; B: 105310-2208 doğal; yatık: 105314-1208 / -2208) ↔ 105308 serisi (A: 105308-1208 siyah; B: 105308-2208 doğal) + 105300 altın uç: -1200 (24–26 AWG), -2200 (20–22 AWG); -1100 / -2100 kalaydır, alınmaz | 5 A × 0,8 | parça listesinde 6,5 A (105300 uçta 6,0 A); 8 devre düşümü bulunamadı, 5 A alındı | kısmi |
| `nanofit_1` Molex Nano-Fit 2,50 mm, tek sıra | 105309 serisi (dik: 105309-1205, -1207, -1208; yatık: 105313-1202, -1205, -1207, -1208) ↔ 105307 serisi (ör. 105307-1208) + 105300 altın uç (çift sıradakiyle aynı) | 5 A × 0,8 | çift sıra ile aynı kabul | kısmi |
| `xh` JST XH 2,5 mm | BnB-XH-A ↔ XHP-n + SXH-001T-P0.6 | 3 A × 0,8 | 3 A, 22 AWG (JST XH; bu turda yeniden bakılmadı) | hayır |
| `servo` Servo başlığı 2,54 mm 3 pim (kilit klipsiyle) | 1×3 altın kaplı erkek başlık ↔ servonun kendi fişi | 3 A × 0,8 | tipik 3 A (T) | hayır |
| `ph` JST PH 2,0 mm | BnB-PH-K ↔ PHR-n + SPH-002T-P0.5S | 2 A × 0,8 | 2 A (JST PH; bu turda yeniden bakılmadı) | hayır |
| `xt60` Amass XT60PW (kart, yatık) | XT60PW-M (pil girişi) / XT60PW-F (ESC çıkışı) ↔ XT60H | 45 A × 0,8 | Amass veri sayfası 45 A; LCSC listesi 30 A. 45 A alındı, 30 A’e göre de ayrıca bakıldı | kısmi |
| `gpio40` 2×20 yüksek dişi başlık, 2,54 mm (16 mm aralık) | 16 mm yığma başlığı (marka seçilmedi) ↔ Pi 5 J8 | 3 A × 0,8 | tipik 3 A (T) | hayır |
| `manyetik` Manyetik yaylı pim 2 güç + 5 sinyal (8 pinli 2+6 sınıfı) | ör. Probots PRO6250 sınıfı (8 pin, 2+6) ↔ aynı setin kablo ucu | 5 A × 0,8 | 5 A yalnız güç pimi için; satıcı listesi, ölçülmeli | hayır |
| `lehim` Modül kartına lehimli kuyruk | kart pedi ↔ LED şeridin ucu | 5 A × 0,8 | lehim; makaron + sıcak yapıştırıcı ile gerilim alınır | – |
| `ufl` U.FL koaksiyel | Hirose U.FL-R-SMT-1 ↔ anten kuyruğu | 0.5 A × 0,8 | yalnız RF + anten beslemesi | hayır |
| `usb_a` USB-A (Pi 5 soketi), kilit braketli | Pi 5 USB 2.0 ↔ kamera kablosu | 1.5 A × 0,8 | USB-A | hayır |
| `vh` JST VH 3,96 mm, kilitli | BnP-VH ↔ VHR-nN + SVH-21T-P1.1 | 7 A × 0,8 | 10 A sınıfı (16 AWG); 7 A alındı, bu turda yeniden bakılmadı | hayır |
| `usb_c` USB-C fişi (Pi 5 güç girişi) | modülün vidalı klemensi, yüksüklü tel ↔ Pi 5 USB-C, 90° fiş | 5 A × 0,8 | 5 A fiş ve kablo; E-işaretli olması gerekmez (PD yok) | hayır |
| `mermi4` 4 mm mermi fiş | ESC faz ucu ↔ motor faz ucu | 70 A × 0,8 | (T) | hayır |
| `baslik` 2,54 mm kart–kart soket + başlık | Samtec SSW-106-01-G-D (dişi, ZONE_F; 12. deliğe PK-06-N tıpa) ↔ Samtec TSW-106-07-G-D (erkek, BURUN’un altında; 12. pim kesik) | 3 A × 0,8 | Samtec tek pimde daha yüksek verir; 3 A ihtiyatlı (T) | kısmi |

### Kart ölçüleri

| Kart | Ölçü (mm) | Üst / alt boşluk (mm) | Katman, bakır (oz) | Vida |
|---|---|---|---|---|
| `GUC` GÜÇ KARTI | 99 × 60 × 1.6 | 12 / 3 | 4, 2 | 4 × M3, köşelerden 4 mm + X0 yanında 2 × M3 |
| `ANA` ANA KART (ESP32-S3 taşıyıcısı, ZONE_M) | 120 × 90 × 1.6 | 18 / 15.5 | 4, 1 dış + 0,5 iç | 6 × M3 (ikisi X0’ın iki yanında, 22–25 mm uzağında; söküm kolunun yataklarını da onlar tutar) |
| `ZONE_F` ZONE_F | 70 × 45 × 1.6 | 11 / 11 | 4, 1 | 4 × M2,5 |
| `ZONE_R` ZONE_R (iki yüzlü dizgi) | 80 × 47 × 1.6 | 17 / 17 | 4, 2 dış + 1 iç | 4 × M2,5 |
| `BURUN` Burun paneli kartı | 60 × 24.5 × 1.6 | 9 / 11 | 2, 1 | 3 × M2,5, 11 mm dikme |
| `PORT` Şarj portu kartı (X5 altta) | 52 × 23.4 × 1.6 | 9 / 17 | 2, 1 | 2 × M2 |
| `YAN_L` Yan modül kartı L | 45 × 18 × 1.6 | 15 / 2 | 2, 1 | 2 × M2 |
| `YAN_R` Yan modül kartı R | 45 × 18 × 1.6 | 15 / 2 | 2, 1 | 2 × M2 |
| `SU_L` Su algılama pedi L | 25 × 12 × 1.6 | 3 / 0 | 1, 1 | 1 × M2 |
| `SU_R` Su algılama pedi R | 25 × 12 × 1.6 | 3 / 0 | 1, 1 | 1 × M2 |
| `PI_SERIT` Pi şeridi (5 V ve seri hat) | 65 × 30 × 1.6 | 8.6 / 1 | 4, 2 dış + 1 iç | 2 × M2,5, Pi’nin arka iki deliğinde 16 mm ara parça |
<!-- TABLO:SON -->

## Nano-Fit numaraları

25 Aralık 2026’da satıcı sayfalarından bakıldı. Molex’in kendi sayfası açılamadı, üretici çizimi okunmadı.

| Yer | Numara | Ne | Kaynak |
|---|---|---|---|
| X3L (ANA) | **105314-1208** | yatık, 2×4, siyah (A) | [DigiKey](https://www.digikey.ca/en/products/detail/molex/1053141208/6131620) |
| X3R (ANA) | 105314-2208 | yatık, 2×4, doğal (B) | [Heilind](https://heilind.com/mol105314-2208.html), arama alıntısı |
| X4L / X4R (ZONE_R) | 105314-1206 / -2206 | yatık, 2×3, siyah / doğal | [DigiKey](https://www.digikey.ca/en/products/detail/molex/1053141206/6131619), [Heilind](https://heilind.com/mol105314-2206.html), arama alıntısı |
| X7 (ANA), F_L1 (ZONE_F), R_L4 (ZONE_R) | 105313-1205 | yatık, 1×5, siyah | [DigiKey](https://www.digikey.com/en/products/detail/molex/1053131205/6164227) |
| X6 (ANA) | 105313-1207 | yatık, 1×7, siyah. DigiKey’de stok yok, üretici süresi 16 hafta: **erken bakılmalı** | [DigiKey](https://www.digikey.com/en/products/detail/molex/1053131207/6164228) |

- **X3L doğru parça:** var, yatık, delikli, iki sıra, 8 uçlu. KiCad kılıfının (`105314-xx08`) dayandığı çizim bu numaranındır. Karşısına kablo gövdesi **105308-1208** girer ([satıcı belgesindeki eş listesi](https://zoro.com/static/cms/enhanced_pdf/Waldom%20Electronics_MOLExxSxxA0015182184xx1xx5ff601.pdf), arama alıntısı).
- **Kaplama:** başlıkların temas yeri 0,38 µm altın, lehim ucu kalay. Kablo ucu da altın olmalı: 24–26 AWG için **105300-1200**, 20–22 AWG için **105300-2200** ([DigiKey](https://www.digikey.com/en/products/detail/molex/1053002200/6131599)). 105300-1100 ve -2100 kalaydır, karıştırılmaz. Kalay başlık (-1108) da vardır, alınmaz.
- **X9 kablosuz** (25 Aralık 2026): ZONE_F’de Samtec `SSW-106-01-G-D` (dişi, 8,51 mm), BURUN’da `TSW-106-07-G-D` (erkek). 12. delik tıpalı, 12. pim kesik. Ayrıntı [burun-istif.md](burun-istif.md).

## Kaynaklar

[Mini-Fit BMI tanıtım (float, 13 A)](https://www.digikey.com.au/en/product-highlight/m/molex-connector/mini-fit-blind-mate-interface-connectors) · [Mini-Fit BMI 24 devre veri sayfası (Farnell kopyası, 30 takma)](https://www.farnell.com/datasheets/2789112.pdf) · [Mini-Fit devre sayısına göre akım](https://www.farnell.com/datasheets/22448.pdf) · [42385 dişi başlık 15-24-7240](https://docs.rs-online.com/2827/A700000014520689.pdf) · [42440 serisi](https://www.molex.com/en-us/products/series-chart/42440) · [Hirose FX23L](https://www.mouser.com/datasheet/2/185/FX23L_catalog-1077735.pdf) · [Micro-Fit 43045-0812](https://uk.rs-online.com/p/pcb-headers/1707042) · [Nano-Fit 105310-1208](https://heilind.com/mol105310-1208.html) · [105308-1208](https://heilind.com/mol105308-1208.html) · [105308-2208](https://www.heilind.com/mol105308-2208.html) · [XT60PW-F](https://www.lcsc.com/product-detail/C428722.html)

Bağlantılar arama sonucundan; veri sayfalarının tamamı açılıp okunmadı.
