# ANA KART: çizime hazır şema ve ilk deneme bağlantısı

23 Aralık 2026. ESP32-S3 taşıyıcısı, 120 × 90 mm, 4 kat (dış 1 oz, iç 0,5 oz). Devrenin aslı [`ana/ana_devre.py`](ana/ana_devre.py): bacaklar orada, burada gerekçeler var. Kart çizildi ([7. bölüm](#7-kart-çizimi)), üretilmedi, hiçbir şey ölçülmedi.

**İşaretler:** (T) = varsayım ya da hesap. **[?]** = doğrulanamadı, siparişten önce bakılacak. K1… kaynaklar sonda.

```bash
python3 -B elektrik/ana/ana_devre.py            # denetim + güvenli durum gerilimleri
python3 -B elektrik/ana/ana_devre.py --yaz      # ana_devre.csv (parçalar), ana_devre.net.json (ağlar)
python3 -B elektrik/ana/ana_yer.py              # karta sığıyor mu
python3 -B elektrik/kesme_hesap.py              # acil durdurma ve ESC gücü kesme hesabı
```

## 1. Önce bilinecekler

1. **İlk sürüş bu kartı beklemez.** Bağlantı tablosu [6. bölümde](#6-hazır-modüllerle-ilk-deneme).
2. **Susan ESP32 “nötr darbe” değil, “darbe yok” demektir.** Motorun durması ESC’nin sinyal kaybı korumasına bağlı. Hobbywing kılavuzu bu korumayı sayar, süresini yazmaz [K8] [?]. Tekerler havada denenmeden sürülmez.
3. **Bekçi yongası yeni bir pin ister: GPIO 37 (`KALP`).** Yazılıma eklendi (`pinler.h`, `bolge.ino`), gerçek kartta denenmedi. Atış gelmezse kart sürüşe izin vermez; JP1 köprüsü bekçiyi yalnız masada atlar.
4. **5 V düşürücü ölçüsü yerleşimi belirler.** 40,6 × 20,3 mm modülle kart sığıyor, belgelerdeki 63 × 27 mm ile, fişler 3D modeldeki yerindeyken, sığmıyor.

## 2. Beslemeler

| Hat | Yol | Not |
|---|---|---|
| `VBAT_F` / `VBAT_R` | F5 / F6 5 A bıçak → X1 / X2 | servo opsiyonunda F6 = 10 A |
| `VBAT_PI` | F8 5 A → `K_BEYIN` (Pi, 2,35 A) ve `K_PI` (kamera kartı, 1,3 A) | ikisi birlikte takılı, en çok 3,65 A = sigortanın %73’ü. Kamera kartının 12 V’unda tam kısa devre F8’i attırır, Pi de kapanır |
| `V5_K` | F7 5 A → U_5K → F_X7 5 A → X7 | kaput LED’leri |
| `V5_M` | F10 5 A → U_5M → F_X3L / F_X3R 3 A → X3L / X3R | yan LED’ler, ESP32, tamponlar |
| `V3_ANA` | ESP32 modülünün kendi 3,3 V’u | bütçe 0,50 A / 0,8 A |
| `VBAT_FAN` | F9 PTC 0,5 A 30 V → X6 | 1812L050**PR** 15 V’luktur, alınmaz |

- Her düşürücü: girişte 10 µF 50 V, çıkışta 470 µF + 10 µF + SMBJ5.0A. Modül kısa devre olursa diyot sigortayı attırır (T).
- `SGND` (X0-4) kartta `GND`’ye **10 Ω** ile bağlanır; yıldız GÜÇ KARTI’ndadır.
- Araçta USB kablosunun **VBUS teli kesiktir**: ESP32’yi yalnız `V5_M` besler.

## 3. Bloklar

| Blok | Bağlantı | Kaynak |
|---|---|---|
| U1 ESP32-S3-DevKitC-1 N8R2 | sokette. GPIO 45, 46 (açılış) boş, GPIO 3 düğmeyi okur (X10); 43, 44, 0 ve RST 1 kΩ üzerinden yalnız `K_BEYIN`’e. Hat ancak modülün R7’si sökülünce çalışır ([neden](pi-seridi-sema.md#1-önce-çözülmesi-gereken-gpio-44)); 19 / 20 yalnız modülün USB soketine | K1, K2 |
| U4 SN65HVD230 | D’de 10 kΩ yukarı, RS’te 10 kΩ (≈ 15 V/µs), Vref boş, PESD1CAN. **120 Ω dizilmez**: ANA hattın ortasında | K3 |
| U2 74AHCT125, `V5_M` | üç LED verisi. OE GND’de, girişler 10 kΩ aşağı, çıkışta 33 Ω. 4. kanal kapalı | K4 |
| U3 74AHCT125, `V5_M` | direksiyon ve gaz. OE = `OE_N`, girişler 10 kΩ aşağı, çıkışlar burada 100 kΩ aşağı; GÜÇ KARTI’nda direksiyon 10 kΩ, gaz 2,2 kΩ aşağı. Gaz çıkışı 100 Ω ile X10’a, düğmeden geçip X0-7’ye | K4 |
| U5 SN74LVC1G123 | A̅ GND, B = `KALP`, CLR̅ 3,3 V, 47 kΩ × 4,7 µF ≈ 0,22 sn (T) | K5 |
| U6 GY-521 | 3,3 V, AD0 GND (0x68). SDA / SCL 2,2 kΩ. Modülün kendi dirençleriyle toplam < 1,5 kΩ olursa modüldekiler sökülür | |
| X6’nın ortak I2C uçları | 3 (GND), 5 (`V3_X6`), 6 (SDA, GPIO 14) ve 7 (SCL, GPIO 15) yalnız SHT40 içindir. SDA ve SCL 100 Ω seri + D9, D10 PESD5V0S1BB. Motor ve ESC sıcaklığı [motor bölge kartında](motor-karti-sema.md) (ADS1115 0x49), X0 üzerinden aynı I2C hattında | |
| Q5 AO3400A | fan alt taraf anahtarı, kapıda 100 kΩ aşağı, SS14 | |
| D6 BAT54 | fanın devir ucunu ayırır | Q5 kesikken fanın eksisi 12 V’a çıkar; diyot olmasa 12 V, GPIO 8’e giderdi. Devir yalnız kısa tam güç pencerelerinde sayılır (`pi/bolge/src/termal.h`) |
| LD1–LD10 | tanı ışıkları, aşağıda | |
| Sensörler | PARK 4,7 kΩ yukarı + 100 Ω; HALL 4,7 kΩ + 1 kΩ + 10 nF; NTC 10 kΩ + 100 nF; su 1 MΩ; GPS 100 Ω seri | |

### Acil durdurma: X10 ve kilit

28 Aralık 2026’da eklendi. **Hesap ve çizim; bir uzman bakmadı, masada denenmedi.** Kullanımı ve arıza çizelgesi [`fiziki-ekler.md` § 1](../fiziki-ekler.md#1-acil-durdurma).

| X10 (JST PH-5, dik, `B5B-PH-K`) | Ağ | Yol |
|---|---|---|
| 1 → NC-A → 2 | `ESC_PWM_HAM` → `ESC_PWM` | U3-6 → R169 100 Ω → düğme → X0-7. Kontak akımı 2,3 mA |
| 3 → NC-B → 4 | `V3_ESTOP` → `ESTOP_OK` | 3,3 V → R170 220 Ω → düğme → R171 1 kΩ GND’ye. Kontak akımı 2,6 mA, 4. uçta ≥ 2,57 V |
| 5 | `GND` | kablonun boş teli |

- `ESTOP_OK` → 10 kΩ + 100 nF (1 ms) → U9 SN74LVC3G14 (Schmitt, yukarı eşik en çok 2,2 V) → U10 SN74LVC1G74’ün `CLR̅` ve `D` ucu. U10’un girişi yavaş kenar kabul etmez, Schmitt bu yüzden var.
- U10’un saati, `DRV_IO`’nun (GPIO 47) tersidir: kilit yalnız düğme bırakılmışken **ve** ESP32 sürüş iznini kapatıp yeniden verirken kurulur.
- Q6 izin zincirinin en altındadır: `OE_N` ← Q1 ← Q2 ← Q6 ← GPIO 47. Biri eksikse 10 kΩ tamponu kapatır.
- GPIO 3’e 1 kΩ ile yalnız bilgi gider (yüksek = basılı). ESP32 bu ucu yanlış sürse de kilidi bozamaz.
- PH ailesinin kilidi yoktur, sürtünmeyle tutar. Çıkarsa araç durur; yine de fişe bir damla silikon ya da kablo bağı koy.
- Fişsiz sürüş için köprü fişi: 1–2 ve 3–4.

### Karttan çıkan 3,3 V

K_GPS-1 (`V3_GPS`, U11) ve X6-5 (`V3_X6`, U12) birer TPS22945’in ardındadır: 100–200 mA’de sınırlar, 5–20 ms sonra keser, 40–160 ms’de bir yeniden dener. O kabloda kısa devre artık 3,3 V’u çökertip aracı kapatmaz. Düşüm 10 mA’de ≈ 5 mV.

**Zayıf yerler:** hiçbir eski parça taşınmadığı için yeniler boş yerlere dağıldı. X6’nın ESD diyotları fişten uzak (SCL 9 mm, SDA 26 mm); 100 Ω dirençler ESP32’ye giden akımı yine sınırlar. U12’nin çıkış kapasitörü (C130) yongadan 36, giriş kapasitörü (C129) 24 mm uzakta; TI ikisini de yongaya yakın ister. Kart bir daha açılırsa ilk düzeltilecekler bunlar.

### Tanı ışıkları

Bu kartta boş pin yok (43 ve 44 konsolun). Işıkların hepsini donanım sürer; yazılım çökse de doğru gösterirler.

| Işık | Renk | Yanıyorsa | Nasıl |
|---|---|---|---|
| LD1, LD2, LD3 | yeşil | 12 V, 5 V, 3,3 V var | hattan dirençle GND’ye |
| LD4 | sarı | CAN hattında veri var | V3_ANA → 270 Ω → `CAN_RX`: her baskın bitte yanar. Parlaklığı hattın yüküne bağlı, aşağıda |
| LD5 | kırmızı | ESP32 durmuş ya da açılıyor | V3_ANA → 2,2 kΩ → `KALP_Q`: bekçi atış almayınca düşük kalır |
| LD6–LD10 | kırmızı | F5, F6, F7, F8, F10 atmış | sigortaya paralel, 22 kΩ |

- Sigorta ışığı atmış hatta ≈ 0,5 mA sızdırır. Yük bağlı değilse yanmaz.
- F9 ve küçük PTC’lerin ışığı yok: onlar soğuyunca kendiliğinden kapanır.
- Yeşil LED ≈ 2 V’luk (sarı-yeşil) tiptir; 3 V’luk tip 3,3 V’ta sönük kalır.

**Seçilen LED’ler (25 Aralık 2026).** Üçü de 1,6 × 0,8 mm, kart kılıfıyla aynı boy; en çok 1,1 mm yüksek, 60° görüş. Yükseklik yerleşim kuralından geçiyor. Üç karta da aynı üç parça konur.

| Renk | Parça (Kingbright, 0603, hepsi 2 mA’lik tip) | Vf | Işık, 2 mA’de | Kaynak |
|---|---|---|---|---|
| yeşil, 570 nm | APTD1608LCGCK | 1,9 V | 8 mcd (en az 6) | [LCSC](https://lcsc.com/product-detail/LED-Indication-Discrete_Kingbright-APTD1608LCGCK_C5342733.html), [veri sayfası kopyası](https://www.omo-ic.com/pdf/558063/APTD1608LCGCK/P1-P3.html) |
| sarı, 590 nm | APTD1608LSYCK/J3-PF | 1,85 V | 55 mcd | [DigiKey](https://www.digikey.ca/en/products/detail/kingbright/APTD1608LSYCK-J3-PF/5177506) |
| kırmızı, 630 nm | APTD1608LSURCK | 1,75 V | 110 mcd | [DigiKey](https://www.digikey.com/en/products/detail/kingbright/APTD1608LSURCK/7043092) |

Dirençler buna göre seçildi. Işık akımla doğru orantılı alındı (T); hat 12,6 / 5,2 / 3,3 V.

| Işık | Direnç | Akım | Işık (T) | Önce |
|---|---|---|---|---|
| LD1, LD2, LD3 yeşil | 10 k / 2,2 k / 1 k | 1,1 / 1,5 / 1,4 mA | 4 / 6 / 6 mcd | aynı |
| LD5 kırmızı | 2,2 kΩ | 0,7 mA | 39 mcd | 1 kΩ: 85 mcd, yeşilin 15 katı |
| LD6–LD10 kırmızı | 22 kΩ | 0,5 mA | 27 mcd | 10 kΩ: 60 mcd |
| LD4 sarı, yanarken | 270 Ω | 4,6 mA; en çok 6,7 mA | aşağıda | 470 Ω: 2,7 mA |

- Kırmızı bilerek yeşilden parlak: arıza ilk göze çarpan olsun.
- **Sarı ışık yalnız baskın bitte yanar.** Hat yükünün yarısı baskın sayılırsa (T): turbo (%45) 29, bekleme (%21) 13, seyir (%6,5) 4, park (%0,5) ≈ 0,3 mcd. Orta LED’ler hatta çıkmazsa (köprü) seyirde de %0,7’ye iner, ≈ 0,4 mcd. Yani trafik azken çok sönüktür. 270 Ω’un altına inilmez: alıcı çıkışının değeri 8 mA’de veriliyor [K3], 220 Ω’da en kötü akım 8,2 mA olur.
- **Masada bakılacak:** (1) sarı ışık park ve bekleme hâlinde, gölgede ve gün ışığında seçiliyor mu; (2) yeşiller kırmızının yanında kaybolmuyor mu; (3) dizgiden önce tek LED’le eksi uç işareti. Üreticinin önerdiği ped çizimi okunmadı [?]; KiCad’in standart 0603 LED kılıfı kullanıldı.

## 4. Güvenli durum

Gaz ve direksiyon tamponu ancak **dört koşul birlikte** varsa açılır. MOSFET’ler seri; biri eksikse 10 kΩ tamponu kapatır.

`OE_N` ← Q1 (`KALP` sürüyor) ← Q2 (şarj fişi yok) ← Q6 (acil durdurma kilidi kurulu) ← GPIO 47 düşük

| Durum | `OE_N` | Gaz hattı | `DRIVE_EN` |
|---|---|---|---|
| Sürüş açık | 0,03 V | darbe geçer | 0,33 V |
| ESP32 sıfırlanıyor, soket boş | 3,30 V | 0 V | 3,30 V |
| ESP32 takıldı, pinler son hâlinde | 3,30 V | 0 V | 3,30 V |
| Şarj fişi takılı, yazılım yine de “sür” diyor | 3,30 V | 0 V | 3,30 V |
| GÜÇ KARTI bağlı değil | 3,30 V | 0 V | 3,30 V |
| X1 / X2 kablosunda `DRIVE_EN` toprağa kısa | 3,30 V | 0 V | 0 V |
| Acil durdurma basılı ya da X10 çıkık | 3,30 V | 0 V | 3,30 V |
| Basılı, NC-A yapışık | 3,30 V | 0 V | 3,30 V |
| Basılı, NC-B yapışık | değişmez | 0 V (düğme koparır) | değişmez |
| Düğme bırakıldı, ESP32 izni yenilemedi | 3,30 V | 0 V | 3,30 V |

Değerler `ana_devre.py` hesabıdır (durgun hâl, MOSFET eşiği 1,5 V); geçişler ve ölçüm yok.

- **`CHG_PRESENT_N`** yalnız MOSFET kapısına, 10 kΩ üzerinden gider; port tarafında D8 PESD15VL1BA (çift yönlü, 15 V, ≤ 50 nA) durur. GÜÇ KARTI hattı 1 MΩ ile çeker; Schottky diyotun sıcak sızıntısı onu düşürebilirdi. 10 MΩ aşağı: tel koparsa “fiş takılı” sayılır.
- **`PWR_KILL_N`**: ESP32-S3’ün GPIO 12’si açılışta 60 µs düşük darbe verir [K1], LTC2954 30 µs’de tetiklenir [K6] [?]. 1 kΩ + 1 µF darbeyi yutar; gerçek kesmede hat 0,31 V’a iner (eşik 0,6 V).

## 5. Sığıyor mu, parçalar

Fiş, vida, ESP32 ve X0 yerleri 3D modelden alındı; kalan parçaları kaba bir betik yerleştirdi. Gerçek kılıflarla son yerleşim [7. bölümde](#7-kart-çizimi); bu tablo yalnız “modül sığıyor mu” sorusunun cevabı.

| Düşürücü | Parça alanı | Sonuç |
|---|---|---|
| Pololu 2866, 40,6 × 20,3 mm | kartın %48’i (ESP32 hariç) | **sığıyor**, parça arası en çok 1 mm (X0 söküm kolundan önce 1,5 mm idi). Çizilen karttaki gerçek aralıklar: [7. bölüm](#parça-araları) |
| 63 × 27 mm sınıfı | %61 | fişler modeldeki yerindeyken **tek düşürücüye bile boş yer yok** |

| Yükseklik | Hesap | Sınır |
|---|---|---|
| ESP32 modülü, 8,5 mm sokette | 15,7 mm (T) | 18 |
| Düşürücü / 470 µF | 11 / 12 mm (T) | 18 |
| Bıçak sigorta + Keystone 3568 | yuva 7,37 mm [K9] + yuvanın üstünde kalan sigorta gövdesi en çok 8,8 mm [K10] = **≈ 16,2 mm** | 18 |
| X0 söküm kolunun altı | sağ kolun ve tutamağın altında parça ≤ 11,5 mm, sol kolun altında ≤ 5 mm, parmak dilinin altında ≤ 9 mm. Yatak ayaklarının altında ve iki Ø 5,6 mm itici deliğinde parça ve yol yok | – |
| Kabloların altı | X7, X6, X5 ve K_GPS kabloları kartın 1–2 mm üstünden geçiyor; altlarına yalnız alçak parça konur (`ana_yer.py` → `KABLO_ALTI`) | – |
| Alt yüz, X0 dışında | 15,5 − GÜÇ KARTI parçası 12 = 3,5 mm | lehim ucu ≤ 2 mm |

Parça listesi [`ana/ana_devre.csv`](ana/ana_devre.csv). Fiyatı bilinenler **≈ 106 USD**, bunun 74’ü iki Pololu. Kargo, vergi, PCB ve fiyatsız satırlar hariç. Fiyatlar 23 Aralık arama kopyalarıdır. Direnç ve küçük kapasitörlere üretici numarası verilmedi (%1 0603, X7R).

**Siparişten önce kapanacaklar**

- [ ] Düşürücü: 5 V modülün yük ve ısı denemesi. Pololu ürünleri sınırlı stokta.
- [ ] `KALP` gerçek kartta denensin (yazılımda var): döngü durunca izin ≈ 0,22 sn’de düşmeli.
- [x] Yatık Nano-Fit numaraları doğrulandı (25 Aralık): [fisler.md](fisler.md#nano-fit-numaraları). S2P-VH de: JST çizimi delik Ø 1,65 (+0,1), ara 3,96 mm ister; kartta 1,7 ve 3,96 [K11].
- [x] Keystone 3568: karttan 7,37 mm, sigortayla ≈ 16,2 mm, sınır 18 (25 Aralık). Delikler çizimle aynı (9,9 × 3,4 mm).
- [x] C105 ve C108: Panasonic `EEU-FR1C471`, 470 µF 16 V, Ø 8 × 11,5, ara 3,5 mm, 56 mΩ, 950 mA [K12]. Kılıf aynı; asıl dalgalanmayı düşürücü modülün kendi kapasitörleri taşır.
- [x] Telli NTC: TDK `B57861S0103F040`, GÜÇ KARTI’ndakiyle aynı; teli Ø 0,25, boyu 50 mm [K13]. B değeri 3988, yazılım 3950 kullanıyor: 80 °C’de ≈ 0,6 °C fazla okur, önemsiz. ESC’ye yetişmezse teli uzatılır.
- [ ] ESC sinyal kaybı denemesi: kalırsa karta bağımsız nötr darbe üreteci gerekir.
- [x] PCB yolları çizildi: [7. bölüm](#7-kart-çizimi). Isı ölçülmedi, üretici denetimi yapılmadı; kalanlar orada.

## 6. Hazır modüllerle ilk deneme

Delikli kartta ANA KART yerine. Alışveriş ve sürüş sırası [`ilk-deneme.md`](../ilk-deneme.md), öbür iki kart [`masa-denemesi.md`](../pi/bolge/masa-denemesi.md). Yazılım: `pio run -e zone_m_ilk`.

Malzeme: ESP32-S3-DevKitC-1 (N8 / N8R2), SN65HVD230 modülü, 74HCT125 ya da 74AHCT125 (DIP-14), 5 × 10 kΩ, 100 nF (tamponun 14–7 arasına).

| DevKitC-1 | Nereye | Not |
|---|---|---|
| `USB` (soket) | Pi 5’in USB-A girişi | kartın “USB” yazılı soketi; kartı da besler |
| `5V` (J1-21) | tampon VCC (14); 9, 10, 12, 13 de sabit | 10 ve 13 5V’a, 9 ve 12 GND’ye. Çıkıştır: düşürücü bağlama |
| `G` (J1-22, J3-1) | ortak toprak: tampon 7, CAN modülü, servo ve ESC eksisi | en az iki tel |
| `3V3` (J1-1) | CAN modülü 3V3 |  |
| `GPIO 1` (J3-4) | CAN modülü CTX (TX, D) |  |
| `GPIO 2` (J3-5) | CAN modülü CRX (RX, R) |  |
| `GPIO 47` (J3-17) | tampon 1OE̅ (1) ve 2OE̅ (4) | **10 kΩ ile 3V3’e: şart** |
| `GPIO 40` (J3-8) | tampon 1A (2) → 1Y (3) → servo sinyali | 2’de ve 3’te 10 kΩ GND’ye |
| `GPIO 41` (J3-7) | tampon 2A (5) → 2Y (6) → ESC sinyali | **5’te ve 6’da 10 kΩ GND’ye: şart** |
| `GPIO 14` (J1-20) | GY-521 SDA | modül yoksa 4,7 kΩ ile 3V3’e |
| `GPIO 15` (J1-8) | GY-521 SCL | modül yoksa 4,7 kΩ ile 3V3’e |
| `GPIO 39` (J3-9) | hall çıkışı | 4,7 kΩ ile 3V3’e; ilk sürüşte boş kalabilir |
| `GPIO 18` (J1-11) | GPS TX | ilk sürüşte boş kalabilir |
| `GPIO 17` (J1-10) | GPS RX | ilk sürüşte boş kalabilir |
| `GPIO 42` (J3-6) | boş | şarj fişi; iç direnç yukarı çeker |
| `GPIO 12` (J1-18) | boş | GÜÇ KARTI yok |
| `GPIO 3` (J1-13) | boş | acil durdurma düğmesi yalnız baskılı kartta; `zone_m_ilk` okumaz |
| `GPIO 9` (J1-15) | boş | `zone_m_ilk` okumaz |
| `GPIO 10` (J1-16) | boş | `zone_m_ilk` okumaz |

- Parantezdeki yer DevKitC-1 v1.1’indir. Kopya kartta **yazıya bak**, sıraya güvenme.
- `5V` pininde USB takılıyken 4,5–5,2 V ölç. Bazı kopyalarda pin USB’den beslenmez. 5 V düşürücü yalnız Pi’yi besler; bu pine bağlanmaz.
- CAN modülündeki 120 Ω bu kartta **sökülür**; ön ve arka kartta kalır. Güç yokken `CANH`–`CANL` ≈ 60 Ω olmalı.
- Servo ESC’nin BEC’inden (6,0 V) beslenir. BEC’in kırmızı teli bu karta değmez.
- Burada bekçi yongası yok. Takılan yazılımı yalnız ESP32’nin iç bekçisi (500 ms) sıfırlar; sıfırlamada 10 kΩ’lar tamponu kapatır.

### GÜÇ KARTI da yokken şart olanlar

| Donanım | Neden |
|---|---|
| 60 A MIDI sigorta, pilin artısından ≤ 10 cm | kısa devrede tel yanmasın |
| XT90-S, tek elle çekilir | tek gerçek acil kapatma |
| Pi düşürücüsüne ayrı 5 A bıçak sigorta | ince kol 60 A ile korunmaz |
| Hücre alarmı | pil gerilimini ölçen kart yok |
| GPIO 47 ve gaz hattındaki 10 kΩ’lar | ESP32 susunca tampon kapalı, hat 0 V |
| Pil araçta **şarj edilmez** | şarj koruması GÜÇ KARTI’ndadır |

### Tekerler havada, her biri geçmeden sürme

1. ESC bağlı değil: `RST` basılıyken ESC sinyal hattı 0 V, `GPIO 47` ≈ 3,3 V.
2. Motor düşük gazda dönerken ayrı ayrı: `RST`’yi basılı tut, USB’yi çek, sinyal telini çek. Motor her seferinde durmalı; süreyi yaz.
3. Biri bile durdurmazsa **sürüş yok**: önce ESC ayarı, olmazsa bağımsız nötr üreteci.

## 7. Kart çizimi

Dosyalar [`ana/kicad/`](ana/kicad/README.md). **Sipariş izni değildir**: kart üretilmedi, ölçülmedi, uzman bakmadı.

![ANA KART](ana/kicad/kart.png)

| Denetim | Sonuç |
|---|---|
| KiCad 10.0.9 kural denetimi | 0 hata, 0 bağlanmamış, 17 uyarı (13’ü kenardan taşan fiş gövdelerinin baskı çizgisi, kalanı kısa yol artığı) |
| Netlist | 185 parçanın her bacağı `ana_devre.net.json` ile aynı ağda |
| X0 | 24 bacağın hepsi GÜÇ KARTI’ndaki eşinin tam üstünde, ağları aynı |

**4 kat, 1,6 mm, dış 1 oz, iç 0,5 oz.** Önceki plan 2 kat 2 oz’du. Değişme nedeni: ESP32’nin iki sırası, X0 ve söküm kolu ayakları arasında 2 katta hem yollar hem kesintisiz toprak sığmaz. 0,65 mm aralıklı yongalar 1 oz’da sıradan 0,2 mm yol ve aralıkla üretilir. Akım için 1 oz yetiyor (aşağıda). Fiyat farkı sorulmadı; `fiyatlar.md` hâlâ 2 kata göre.

| Kat | İş |
|---|---|
| Üst | parçalar, sinyaller, CAN çifti |
| İç 1 | kesintisiz GND; hiçbir yol geçmez |
| İç 2 | `VBAT` (sol, orta), `V3_ANA` (sağ, ön) |
| Alt | güç alanları, sinyaller; yalnız X0 burada |

### Acil durdurma için eklenenler (28 Aralık 2026)

Eski parçaların **hiçbiri kıpırdamadı**; dış hat, vidalar, fişler ve X0 aynı. Yeni 27 parça boş yerlere kondu, dört ince ağ (`ESC_3V`, `PARK_SFR_IO`, `PARK_SRR_IO`, `SU_R_IO`) yeniden çizildi. Betikler: `../../kicad/ek_yer.py`, `ek_yol.py`.

- **X10:** 1. bacak (31,25; 30,0), 5. bacak (31,25; 38,0); gövde x 28,4–33,0, y 28–40, yükseklik 6 mm, fiş takılı 8 mm. Ø 8 kılavuz deliği ile söküm kolunun ayağı arasında, üstten takılır.
- En yüksek yeni parça X10’dur; ötekilerin hepsi ≤ 1,3 mm.
- `VBAT` ve `CHG_N` bakırına yeni yol girmedi: ağların düşümü eskisinden en çok 1,2 mV farklı, en yüksek akım yoğunluğu aynı (iç katta 5,1 A/mm).

### Yol genişlikleri ve akım

Akımlar netlist bütçesi. Direnç, karttaki gerçek bakırdan 0,2 mm ızgarada çözüldü (`akim.json`, 25 °C). Isı benzetimi değildir.

| Ağ | Akım | Yol | En çok düşüm | Kayıp |
|---|---|---|---|---|
| `VBAT` | 15,3 A | iç 2 ve altta alan | 40 mV | 0,53 W |
| `V5_M` | 4,8 A | altta ve F_X3L / R’nin altında geniş alan | 19 mV | 0,09 W |
| `VBAT_R` | 3,7 A | altta 2,4 mm ve daha geniş alan | 53 mV | 0,19 W |
| `VBAT_PI` | 3,65 A | altta geniş alan (Pi ve kamera kartı birlikte) | 5 mV | 0,02 W |
| `V5_K` / `V5_X7` | 3,4 A | altta 2,6 mm alan / 1,6 mm | 16 / 30 mV | 0,06 / 0,10 W |
| `CHG_P` / `CHG_N` | 3 A | 1,6 mm; `CHG_N` J3 bacaklarının arasında alan | 38 / 15 mV | 0,11 / 0,05 W |
| `M5_IN`, `VBAT_F`, `V5_X3L/R`, `M5K_IN` | 2,1–2,9 A | 1,6 mm ya da alan | 25 mV | ≤ 0,07 W |
| Denge telleri, `V3_ANA` dalları | ≤ 0,5 A | 0,5 mm | 16 mV | < 0,01 W |

- 1,6 mm dış yol 3,4 A’de ≈ 10 °C, 4,8 A’de ≈ 22 °C ısınır (IPC-2221, T).
- **Dar yer:** `VBAT` iç katta, ESP32’nin J3 bacakları arasında 5,1 A/mm (sınır 5,5). Çizici oraya başka ağın yolunu ve deliğini sokamaz (`IC2_BOS`); sokunca 9,1 A/mm çıkmıştı. Pi ve kamera kartının akımı birlikte sayılınca eski bakır 6,2 A/mm’ye çıktı; geçiş bir bacak aralığı genişletildi. Boğaz kısa, çevresinden ≈ 1–2 °C sıcak kalır (elle hesap, T). İlk kartta ölçülecek. `CHG_N`’nin 0,5 mm’lik boğazı kalktı (6 → 2,8 A/mm).
- En yüklü geçiş deliği 1,4 A (`V5_K`).
- İkinci çizimde az büyüyenler: `V5_X3L` 15 → 25 mV (sigortası X3L’den uzaklaştı), `V5_X7` 29 → 30 mV. Kalanı aynı ya da daha iyi.

### Elle yönetilen yollar

- **CAN:** 0,2 mm yol, 0,2 mm ara, altında kesintisiz GND. Hat X1’den X2’ye geçer; U4 ve D4’e dal ≤ 20 mm. İki tel arası boy farkı ≈ 6 mm, 500 kbit/s’de önemsiz. Empedans hesaplanmadı.
- **İzin zinciri:** `KALP` → U5 → Q1 → `OE_N` → U3. `OE_N`, `KALP_Q`, `KILL_IO` ve `PWR_KILL_N` yalnız üst katta ve deliksiz; yolları elle sabit, test sınar. `DRIVE_EN` X1–X2 arasında 0,2 mm, 146 mm, 9 delik.
- **LED verisi:** 33 Ω dirençler U2’nin 7 mm yakınında; fişe giden yol 47–74 mm.
- **USB:** bu kartta USB yolu yok; J3-19 / 20 boş bırakıldı.
- **Anten:** ESP32 anteninin altında ve önünde hiçbir katta bakır yok.

### Modelden sapan üç yer

Gerçek kılıflar modeldeki kutulardan büyük çıktı. Üçü de 3D modele işlendi (24 Aralık 2026); **üçü de sığıyor.** Model kart yerini artık `yerles.json`’dan okur. Hiçbiri gerçek parçayla denenmedi.

| Parça | Kayma | Neden |
|---|---|---|
| X7 | 4,8 mm arkaya | X1 ve X7’nin lehim uçları üst üste geliyordu |
| K_PI | 6,2 mm sağa (u 5,5 → 11,7) | uçları (4, 104) vidasının başına biniyordu |
| U1 | 3,6 mm öne | sağ başlık X2’nin gövdesine giriyordu; X2 gerçekte 16,2 mm geniş |

- Dış hat, 6 vida, X0, X1, X2, X3L / R, X5, X6, K_GPS ve üç delik modeldeki yerinde.
- Bıçak sigortaların, X8L / R’nin ve boş duran U7 / U8’in yeri `ana_yer.py`’deki kaba yerleşimden farklı.
- X2’nin gerçek gövdesi kanal tabanına giriyordu. Kanaldaki ikinci çentik 14 mm uzatıldı (s 32,2–34,95); aralık 0,7 mm.

Modelde ölçülen aralıklar (mm; önce = eski yerler):

| Yer | Önce | Sonra |
|---|---|---|
| X7 kablosu, en küçük yarıçap (sınır 44) | 45,3 | 44,2 |
| X7 kablosu – söküm kolu (yatık) | 0,05 | 0,17 |
| X7 fişi – söküm kolu / kanal | 1,35 / 1,00 | 1,28 / 1,00 |
| Söküm kolu – kart ve parçaları, 0–64° | 0,80 | 0,60 |
| K_PI fişi – acil durdurma düğmesi | 3,88 | 1,05 |
| K_USB fişi – U1 kablosu | 0,16 | 1,35 |
| Kart – kablo kanalı tabanı / kapağı | 0,30 / 4,11 | 0,74 / 3,04 |
| Kart – yan panel / kaput / güverte kapağı | 16,8 / 18,6 / 24,5 | 16,4 / 17,1 / 24,4 |

- X7 kablosu artık düz + yay değil, tek eğri. Söküm kolunun tutamağı F6’dan kaçmak için 1,5 mm öne alındı, sol kolun ön ucu X7 fişinin üstünde inceltildi.
- Kol kalkarken X7’nin esnek kablosunu yukarı iter; eski yerde de öyleydi.
- K_PI fişi tezgâhta, kat araçtan ayrıyken takılır. Araçta düğme, fişi 10 mm geriden sonra durdurur.

### Fiş altı kuralı

X5, X6, X7 ve K_GPS’in ağzı kartın içinde: fiş kartın üstünde ilerler. İlk çizimde X6 fişinin altında F_X3L, D5 ve Q5, K_GPS kablosunun altında F9 ve F_PKM vardı; X6 takılamazdı. Kart yeniden çizildi (24 Aralık 2026).

İzin verilen en çok yükseklik (mm). Ölçüler 3D modelin fişlerinden (T); pay: gövdede 0,25, kabloda 0,2, yanlarda 0,5–1.

| Fiş | Gövdenin altı | Takma yolu | Lastik uç | Düz kablo |
|---|---|---|---|---|
| X5, X6, X7 | 0,5: yalnız test noktası | 0,6: 0603 direnç | X6 0,79; X5 0,38; X7 hiç | X6 1,35; X5 1,05; X7 0,70 |
| K_GPS | 0,35: yalnız test noktası | 0,35 | 0,34 | 0,75: 0603 direnç |

- K_PI, K_BEYIN, X1, X2, X3L / R ve X8L / R’nin ağzı kart kenarında; fişleri karta binmez.
- Kural `ana_yerlestir.py` → `fis_alti`; `test_fis_alti_bos` hem kart dosyasını hem ölçülerin modelle aynı olduğunu sınar.

| Taşınan | Yeni yer (u; v) |
|---|---|
| F_X3R, F_X3L | (28,9; 17,8), (32,6; 17,8): F5 ile X6 arası |
| Q5, D5 | (31; 23,3), (30,8; 27): F7 ile X6 arası |
| F9, F_PKM | (12,2; 80,8), (12,2; 74,3): F10’un yanı |
| F_X7 | 1,3 mm arkaya |
| U7 (boş) | 2,4 mm öne |
| C103, C118, LD6, LD8 ve 13 direnç | yer açmak için |

### Parça araları

Karttaki gövde ve ped ölçülerinden (`ana.kicad_pcb`, 25 Aralık 2026). JLCPCB’nin küçük parça tablosu ([kaynak](https://jlcpcb.com/help/article/minimum-spacing-for-smd-components)): 0603–0603 0,18, 1206–1206 0,35, SOT 0,2–0,4, SOIC 0,4–0,5 mm. PCBWay direnç ve kondansatör için en az 0,25, tercihen 0,76 mm diyor ([kaynak](https://www.pcbway.com/blog/PCB_Assembly/PCB_Design_Tips_for_Assembly_d4f75a4b.html)). İkisinde de delikli parça ve fiş için sayı bulunamadı; oradaki yargılar (T).

**Sonuç: hiçbir parça taşınmadı.** Küçük parçaların hepsi JLCPCB tablosundan geçiyor; en dar pay 0,26 mm.

| Çift | Ara (mm) | Yargı |
|---|---|---|
| F_X3L – F_X3R | 0,61 (sınır 0,35) | yeter |
| U4 – D4 | 0,67 (sınır 0,4) | yeter |
| F_X3L / R – X3R’nin bacakları | 0,64 | yeter: sigorta üstte, X3R alttan lehimlenir |
| X0’ın bacakları – R122, U2, C101 ve 16 küçük parça | 0,8–1,15 | dar: X0 üstten, bu parçaların arasında elle lehimlenir. Küçük parçalar ve X0, U1’in başlıklarından **önce** takılır; ince uç, komşulara ısı bandı |
| F5 – F7 | 0,61 | sigortalar yukarı çekilir, merkez arası 7,35 mm: parmak girmez, sigorta pensesi gerekir |
| U_5K – U_5M / F7 / K_GPS / X6 | 0,65 / 0,73 / 0,60 / 0,67 | yeter: modül telle bağlı, sökülürken yukarı çıkar |
| C105, C108 – U_5M ve birbirleri | 0,8–0,9 | yeter; kondansatör 0,5 mm kalın çıkabilir |
| X7 – U6 | 0,78 | yeter: fiş yuvasından geniş değil |
| X1 – X3L | 0,96 | yeter |
| U1 – (76,6; 91,6) itici deliği | 0,10 | bilinen dar yer, aşağıdaki listede |

**U_5K’nin köşesi ESP32 modülünün altına giriyor:** 2,9 × 2,1 mm. Modülün altı karttan 11 mm, düşürücünün üstü de 11 mm (7,6 mm modül + 3,4 mm ayak, T): **boşluk sıfır.** Kart değişmedi; U_5K kaydırılamıyor (solunda K_GPS ve C104, önünde X6 ve F7 var). Çözüm montajda: U_5K’nin ayağı en çok 2 mm olur, arada 1,4 mm kalır, köşeye yalıtkan bant konur. Köşe ESP32’nin anteninin de 0,4 mm yanında; kart yazılımı bugün kablosuz bağlantı kullanmıyor, açılırsa menzil ölçülür (T).

### Pololu 2866’nın telleri

Modülün her kısa ucunda iki güç deliği var: Ø 2,18 mm, kenardan 2,54 mm içeride, araları 5,0 mm. **Biri VIN ya da VOUT, öteki GND.** Kartımızdaki delikler modülünkilerin tam altında değil:

- VIN ve VOUT teli neredeyse düz iner (0,6 mm yana). GND teli ≈ 5 mm yana eğilir.
- Kartın GND delikleri modülün **vida deliklerinin** altına yakındır. O delikler toprak değildir, tel oraya lehimlenmez.
- 18 AWG tel yalnız Ø 2,18 deliğe girer; yanındaki dört Ø 1,02 deliğe girmez.
- Lehimden sonra, güç vermeden önce ölç: kartta VIN–GND ve VOUT–GND kısa devre değil.
- Üretici sürekli akım için 4–8 A yazıyor, giriş gerilimine ve soğutmaya bağlı: ısı denemesi yine gerekli.

### Siparişten önce

- [ ] U_5K en çok 2 mm ayakla oturtulacak; ESP32 modülüyle arası eldeki parçayla ölçülecek.
- [x] Yukarıdaki üç kayma ve X2–kanal payı 3D modelde.
- [x] X6 ve K_GPS ağzındaki parçalar taşındı, kart yeniden çizildi ve denetlendi.
- [ ] Fiş altı yükseklikleri eldeki Nano-Fit ve PH fişiyle ölçülecek (T).
- [ ] Kart 1:1 kâğıda basılıp eldeki fişler, ESP32 ve sigorta yuvaları üstüne konacak.
- [x] X0’ın 1. bacağı: 24 bacağın hepsi GÜÇ KARTI’ndaki aynı numaralı bacağın tam üstünde ve aynı ağda (`test_ana_kart_pcb.py`). Ara 4,20 / 5,50 mm, delik Ø 1,40 eşinin katalog çizimiyle aynı.
- [x] **X0’ın iki naylon kilit pimi kesilecek; kart değişmiyor.** 15-24-6242’nin iki ucunda karta geçen birer pim var [K14], kartta delikleri yok.
  - **Pimsiz eş aranıp bulunamadı.** 42440’ın açılabilen bütün sayfalarında pim var. 44068 metal pim ya da lehimlenen kıskaç ister, yani yine delik [K17]. 43879-0032’de konum pimi yok ama sıkı geçme: ucu 6,35 mm, pres takımı ister [K18]. 43810 yatık. Pimin delik yeri de açılabilen bir kaynakta yok (KiCad kitaplığında 42440 yok; Molex çizimi açılmadı). Tahminle delik açılmadı.
  - **Kesmenin bedeli küçük (T):** pim, başlığı lehime kadar tutar; Molex’in istediği tutma en az 10 N’dur [K19]. Lehimden sonra yükü 24 bacak taşır. Akım, bacak boyu ve kart arası değişmez.
  - **Adımlar:**
    1. Kesmeden önce iki pimin çapını ve 1. bacağa uzaklığını kumpasla ölç, not et; kart yeniden çizilirse delik buradan açılır.
    2. Pimleri yan keskiyle dipten kes, kalanını gövdenin karta bakan yüzüyle bir hizaya eğele. Bacaklara dokunma, tozu fırçala.
    3. Başlığı ANA KART’ın **alt** yüzüne tak. Gövde karta tam otursun, sallanmasın; sallanıyorsa eğelemeye dön.
    4. Kartı lehimlemeden, başlıkla birlikte GÜÇ KARTI’ndaki sokete sonuna kadar oturt. Yön ve hiza soketten gelir; ters takılamaz. İki kart da akımsız olsun.
    5. Başlığı ANA KART’a bastırarak üstten yalnız iki çapraz bacağı lehimle: 1 ve 24.
    6. Kart arasını dört köşeden ölç (15,24–16,5 mm) ve gövdenin karta değdiğine bak. Eğriyse iki lehimi ısıtıp düzelt.
    7. Soğuyunca kartları ayır, kalan 22 bacağı lehimle, sonra 1 ve 24’ü tazele. Bacakta uzun bekleme: gövde naylon.
    8. Yeniden tak. Akım vermeden önce komşu bacaklar arasında kısa devre, iki kart arasında 24 bacağın iletimini ölç.
- [ ] X0 elde iken: pim ucu karttan kaç mm çıkıyor (beklenen ≈ 2,0), iki kart arası 15,24–16,5 mm mi.
- [x] Pololu 2866 çizimi okundu [K15]: 40,6 × 20,3 mm, en yüksek 7,67 mm. Kart değişmedi, modül telle bağlanır; aşağıdaki kurala uy.
- [ ] GY-521’in bacak payı ve X ekseninin burna bakması (T).
- [ ] İtici deliği (76,6; 91,6) ESP32 başlığına 0,1 mm; itici Ø 5 ile gerçek pay 0,4 mm.
- [ ] (86, 104) vidası pulsuz, başı ≤ Ø 6 mm: X2’nin uçları hemen yanında.
- [x] Üretici kuralı: 0,2 mm yol ve aralık, 0,6 / 0,3 mm delik JLCPCB ve PCBWay’in sınırlarının içinde [K16].
- [ ] İkinci göz ya da kart uzmanı; 4 kat fiyatı.

## 8. Kaynaklar

| | |
|---|---|
| K1 | Espressif, ESP32-S3 veri sayfası v2.2, tablo 2-2 ve açılış pinleri |
| K2 | Espressif, ESP32-S3-DevKitC-1 v1.1 kullanıcı kılavuzu ve şeması (J1, J3, USB diyotları) |
| K3 | TI SN65HVD230, SLOS346O |
| K4 | TI SN74AHCT125, SCLS264R |
| K5 | TI SN74LVC1G123, SCES586E |
| K6 | ADI LTC2954: sayfa açılamadı, değerler arama alıntısından [?] |
| K7 | Pololu 2866 ürün sayfası (ölçü, giriş aralığı, akım) |
| K8 | Hobbywing 8BL150 G2 kılavuzu |
| K9 | Keystone K75 kataloğu, s. 48 (3568): https://www.keyelco.com/userAssets/file/K75p48.pdf |
| K10 | Littelfuse 297 MINI, ölçü çizimi (RS kopyası): https://docs.rs-online.com/fc43/0900766b8002e90e.pdf |
| K11 | JST VH, s. 1 (kopya): https://static.chipdip.ru/lib/977/DOC011977884.pdf |
| K12 | Panasonic EEU-FR1C471: Future Electronics ve datasheets.com, **arama alıntısı**; veri sayfası açılmadı |
| K13 | EPCOS B57861S, s. 2 (kopya): https://static.chipdip.ru/lib/919/DOC012919500.pdf |
| K14 | Molex 15-24-6242 ürün sayfası, 28 Ağustos 2024 (kopya): https://store.comet.bg/download-file.php?id=8966 ; pimin resmi katalog s. E-73 (guc-karti-sema.md, K21) |
| K15 | Pololu D24VxF5 ölçü çizimi: https://www.pololu.com/file/0J1581/step-down-voltage-regulator-d24vxf5-dimensions.pdf |
| K16 | https://jlcpcb.com/capabilities/pcb-capabilities , https://www.pcbway.com/capabilities.html |
| K17 | Molex 44068-0276 (metal pimli, 6,35 mm kart): https://docs.rs-online.com/1742/A700000014857528.pdf ; 1,6 mm kart için 44068-0110 “solderable retention clip”: Mouser, **arama alıntısı** |
| K18 | Molex 43879-0032 ürün sayfası, 2014 (kopya): https://docs.rs-online.com/54dc/0900766b813c3c18.pdf |
| K19 | Molex PS-5556-002, madde 8.2.8 “PCB Peg” (kopya): https://datasheet.octopart.com/39000047-Molex-datasheet-141446428.pdf |

## 9. İlk açılış planı

GÜÇ KARTI’nınkiyle aynı biçimde ([orası § 7](guc-karti-sema.md#7-i̇lk-açılış-planı)). **ANA KART önce tek başına**, GÜÇ KARTI’na takılmadan denenir; GÜÇ KARTI kendi planını bitirmiş olmalı.

Gerekenler: 0–15 V akım sınırlı kaynak, multimetre, iki kanallı osiloskop, 2,2 kΩ, 1 kΩ ve 120 Ω direnç, küçük servo, PH-5 dişi fişe takılı düğme (yoksa iki anahtar). **LiPo, ESC ve motor hiçbir adımda bağlı değil**; ESC sinyali en sonda ve yalnız osiloskopla ölçülür. Bir satır tutmazsa dur.

Kaynak X0’ın lehim uçlarından verilir: artı `VBAT` (1, 2, 13, 14), eksi `GND` (3, 9, 15, 21). `CHG_PRESENT_N` (X0-20) 3,3 V’a **1 MΩ** ile çekilir (GÜÇ KARTI’nın yaptığı); çekilmezse kart “şarj fişi takılı” der. X0-7 ile GND arasına 2,2 kΩ koy: GÜÇ KARTI’ndaki direncin yerine.

| # | Kaynak | Yap | Ped | Geçme sınırı | Tutmazsa |
|---|---|---|---|---|---|
| 0 | yok | Büyüteçle bak: U3, U5, U9, U10 köprüsüz, diyotların yönü doğru, ESP32 sokete takılı **değil**, sigortalar çıkık | – | gözle temiz | lehimi düzelt |
| 1 | yok | Direnç: `VBAT`, `V5_K`, `V5_M`, `V3_ANA` – GND; X0-8, X0-7 – GND | TP1–TP4, TP8, TP11, TP9 | hiçbiri kısa değil (> 100 Ω, dolum bitince) (T). X0-7: ≈ 2,1 kΩ (2,2 kΩ ∥ 100 kΩ) | o hattın kapasitör ve TVS yönüne bak |
| 2 | 12 V, 50 mA | F10 ve F7 çıkık; yalnız `VBAT` | TP1 | 12 V, LD1 yanar. Akım: sınır yok, ölç ve yaz (LD1 ≈ 1 mA (T)) | kaynağı kapat, 1. adıma dön |
| 3 | 12 V, 0,3 A | F10’u tak (`V5_M`), ESP32 hâlâ yok | TP3 | 4,8–5,2 V (modül ± %4 (T)); LD2 yanar. Yüksüz akım: ölç ve yaz | > 5,4 V ise **hemen kapat**: ESP32 takma, U_5M’yi değiştir |
| 4 | 12 V, 0,3 A | F7’yi tak (`V5_K`) | TP2 | 4,8–5,2 V (T) | U_5K |
| 5 | 12 V, 0,5 A | Kapat, ESP32’yi **boş** (hiç yazılım yüklenmemiş, flash silinmiş) tak, aç | TP4 | 3,2–3,4 V (T); LD3 yanar, LD5 yanar (bekçi atış almıyor) | 3,3 V düşükse ESP32’yi çıkar, `V3_ANA`–GND ölç |
| 6 | aynı | **Yazılımsız ESP32:** X10’a düğme takılı ve bırakılmış | TP5, TP11 | `OE_N` ≥ 3,0 V, `ESC_PWM` ve X0-18 < 0,1 V | U3 ve R105 / R106; sürüş çıkışına bir şey bağlama |
| 7 | aynı | `RST`’ye 10 kez bas; kaynağı 10 kez kapat aç. Osiloskop tek atım, tetik 0,5 V, X0-7 ve X0-18 | TP11 | **hiç darbe yok** (> 0,5 V olan her şey kalır) | U3 besleme sırası; geçmeden devam yok |
| 8 | aynı | `zone_m` yazılımını yükle | TP6, TP8 | LD5 söner, `KALP_OK` yüksek; `PWR_KILL_N` ≈ 3,0 V, açılışta 0,6 V’un altına **hiç** inmez | U5; R / C `KILL_IO` |
| 9 | aynı | `VBAT`’ı kesmeden ESP32’yi `RST`’de tut | TP6, TP5 | ≈ 0,22 sn sonra (0,15–0,30 (T)) `KALP_OK` düşer, LD5 yanar | C114 / R108 değeri |
| 10 | aynı | Karttan çıkan 3,3 V: K_GPS-1 ve X6-5’i ölç, sonra birer kez GND’ye değdir | TP4 | değdirmeden ≥ 3,2 V; değdirince TP4 3,1 V’un altına inmez (T), ESP32 sıfırlanmaz; ayırınca 1 sn’de geri gelir | U11 / U12 |
| 11 | aynı | I2C tara | – | 0x68 (GY-521); SHT40 takılıysa 0x44. GÜÇ KARTI adresleri henüz yok | SDA / SCL 2,2 kΩ, X6’daki 100 Ω |
| 12 | aynı | CAN tek başına: X1 3–7 arasına 60 Ω (iki 120 Ω paralel) | – | beklerken `CANH` ≈ `CANL` ≈ 2,3 V (T); gönderirken fark ≥ 1,5 V | U4, yön ve RS direnci |
| 13 | aynı | CAN ağı: ön ve arka kart (ya da masa kartları) X1 / X2’de, 60 Ω’u çıkar | – | güç yokken 3–7 arası 54–66 Ω; panel üç kartı da görür, 10 dk’da CAN hatası 0 | ≈ 40 Ω: fazladan sonlandırma var; ≈ 120 Ω: biri eksik |
| 14 | aynı | Sensörler: park, hall, su, NTC, GPS birer birer tak | – | [masa denemesindeki](../pi/bolge/masa-denemesi.md) değerler; takılı olmayan “yok” okunur | o girişin direncine bak |
| 15 | aynı | Şarj algısı: X0-20’yi GND’ye al | TP7 | `CHG_TAKILI` ≥ 3,0 V, panel “şarj fişi takılı” der, sürüş açılmaz. Hattı boş bırak: yine “takılı” | Q3, R174 |
| 16 | aynı | Düğme zinciri, düğme bırakılmış | TP10 | X10-3 ≈ X10-4 = 2,55–2,80 V. `KILIT` < 0,3 V: sürüş hiç açılmadı | R170 / R171 |
| 17 | aynı | X0-20 yine 1 MΩ’da. Panelden **Sür** de | TP10, TP5 | `KILIT` ≥ 3,0 V, `OE_N` < 0,1 V | 6. ve 15. adım |
| 18 | aynı | Sürüş açıkken düğmeye bas | TP10, TP5, TP11 | `KILIT` düşer, `OE_N` yükselir, `ESC_PWM` 0 V: en geç 10 ms’de (hesap ≈ 1–2 ms). Panel “acil durdurma düğmesi basılı” der | **geçmeden devam yok** |
| 19 | aynı | Düğmeyi bırak, 10 sn bekle | TP10, TP11 | hiçbir şey açılmaz; ancak panelde **Sür** açar | yazılım 0.6.0 mı; U10 |
| 20 | aynı | 18’i dört kez yinele: yalnız 1–2’yi aç; yalnız 3–4’ü aç; X10’u çek; X10-4’ü GND’ye al | TP11 | dördünde de `ESC_PWM` 0 V | o yolun kontağı ya da parçası |
| 21 | 12 V, 1 A | Direksiyon hattı, servo **yokken**: sürüş açık, tam sol ve tam sağ | – | X0-18: 50 Hz, 1,0–2,0 ms, tepe ≥ 4,5 V; X0-18 GND’ye değince kart sıfırlanmaz | U3-3, yazılım ayarı |
| 22 | aynı | Servoyu ayrı 5,4 V kaynağa bağla (eksiler ortak), sinyali X0-18’den | – | yön doğru, ortada titremez | servo ayarı |
| 23 | aynı | **ESC sinyali, en son. ESC ve motor bağlı değil.** Sürüşü aç, gazı bırak, sonra yavaşça ver | TP11 | önce 3 sn 1,50 ms nötr; sonra 1,0–2,0 ms, 50 Hz, tepe ≥ 4,2 V (2,2 kΩ yükte; hesap 4,3–4,8 V) | R169, X10 kontakları |
| 24 | aynı | Gaz verirken: USB’yi çek; `RST`’ye bas; X0-20’yi GND’ye al | TP11 | USB: en geç 0,3 sn’de nötr, 0,6 sn’de 0 V. `RST` ve şarj fişi: hemen 0 V | **geçmeden kartı araca takma** |
| 25 | – | ESP32 modülü ve iki düşürücü 30 dk, ışıklar yarıda | – | 60 °C’yi aşan parça yok (T); değerleri yaz | hava ve yük |

Sonra kartı GÜÇ KARTI’na oturt ve oranın 12. adımından sürdür. **Tekerler havada** sınamaları ([6. bölüm](#tekerler-havada-her-biri-geçmeden-sürme)) baskılı kartla da yinelenir; 1 ve 2 numarada artık ESC’nin pili de kesilir, süreyi yeniden yaz.
