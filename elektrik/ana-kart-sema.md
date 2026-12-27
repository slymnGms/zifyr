# ANA KART: çizime hazır şema ve ilk deneme bağlantısı

23 Aralık 2026. ESP32-S3 taşıyıcısı, 120 × 90 mm, 4 kat (dış 1 oz, iç 0,5 oz). Devrenin aslı [`ana/ana_devre.py`](ana/ana_devre.py): bacaklar orada, burada gerekçeler var. Kart çizildi ([7. bölüm](#7-kart-çizimi)), üretilmedi, hiçbir şey ölçülmedi.

**İşaretler:** (T) = varsayım ya da hesap. **[?]** = doğrulanamadı, siparişten önce bakılacak. K1… kaynaklar sonda.

```bash
python3 -B elektrik/ana/ana_devre.py            # denetim + güvenli durum gerilimleri
python3 -B elektrik/ana/ana_devre.py --yaz      # ana_devre.csv (parçalar), ana_devre.net.json (ağlar)
python3 -B elektrik/ana/ana_yer.py              # karta sığıyor mu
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
| `VBAT_PI` | F8 5 A → K_PI ya da `K_BEYIN` | Pi düşürücüsü kart dışında; yalnız biri takılır ([Pi şeridi](pi-seridi-sema.md)) |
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
| U1 ESP32-S3-DevKitC-1 N8R2 | sokette. GPIO 3, 45, 46 (açılış) boş; 43, 44, 0 ve RST 1 kΩ üzerinden yalnız `K_BEYIN`’e. Hat ancak modülün R7’si sökülünce çalışır ([neden](pi-seridi-sema.md#1-önce-çözülmesi-gereken-gpio-44)); 19 / 20 yalnız modülün USB soketine | K1, K2 |
| U4 SN65HVD230 | D’de 10 kΩ yukarı, RS’te 10 kΩ (≈ 15 V/µs), Vref boş, PESD1CAN. **120 Ω dizilmez**: ANA hattın ortasında | K3 |
| U2 74AHCT125, `V5_M` | üç LED verisi. OE GND’de, girişler 10 kΩ aşağı, çıkışta 33 Ω. 4. kanal kapalı | K4 |
| U3 74AHCT125, `V5_M` | direksiyon ve gaz. OE = `OE_N`, girişler 10 kΩ aşağı, çıkışlar burada 100 kΩ, GÜÇ KARTI’nda 10 kΩ aşağı | K4 |
| U5 SN74LVC1G123 | A̅ GND, B = `KALP`, CLR̅ 3,3 V, 47 kΩ × 4,7 µF ≈ 0,22 sn (T) | K5 |
| U6 GY-521 | 3,3 V, AD0 GND (0x68). SDA / SCL 2,2 kΩ. Modülün kendi dirençleriyle toplam < 1,5 kΩ olursa modüldekiler sökülür | |
| X6’dan ayrılan ısı modülü (`isi`, `X6_ISI`) | Kartta ayrı fiş yok, kart değişmedi. Dört tel X6’nın 3 (GND), 5 (3,3 V), 6 (SDA, GPIO 14) ve 7. (SCL, GPIO 15) gözünden çıkar. ADS1115 0x49 | |
| Q5 AO3400A | fan alt taraf anahtarı, kapıda 100 kΩ aşağı, SS14 | |
| LD1–LD10 | tanı ışıkları, aşağıda | |
| Sensörler | PARK 4,7 kΩ yukarı + 100 Ω; HALL 4,7 kΩ + 1 kΩ + 10 nF; NTC 10 kΩ + 100 nF; su 1 MΩ; GPS 100 Ω seri | |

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

Gaz ve direksiyon tamponu ancak **üç koşul birlikte** varsa açılır. MOSFET’ler seri; biri eksikse 10 kΩ tamponu kapatır.

`OE_N` ← Q1 (`KALP` sürüyor) ← Q2 (şarj fişi yok) ← GPIO 47 düşük

| Durum | `OE_N` | Gaz hattı | `DRIVE_EN` |
|---|---|---|---|
| Sürüş açık | 0,02 V | darbe geçer | 0,33 V |
| ESP32 sıfırlanıyor, soket boş | 3,30 V | 0 V | 3,30 V |
| ESP32 takıldı, pinler son hâlinde | 3,30 V | 0 V | 3,30 V |
| Şarj fişi takılı, yazılım yine de “sür” diyor | 3,30 V | 0 V | 3,30 V |
| GÜÇ KARTI bağlı değil | 3,30 V | 0 V | 3,30 V |
| X1 / X2 kablosunda `DRIVE_EN` toprağa kısa | 3,30 V | 0 V | 0 V |

Değerler `ana_devre.py` hesabıdır (durgun hâl, MOSFET eşiği 1,5 V); geçişler ve ölçüm yok.

- **`CHG_PRESENT_N`** yalnız MOSFET kapısına gider. GÜÇ KARTI hattı 1 MΩ ile çeker; Schottky diyotun sıcak sızıntısı onu düşürebilirdi. 10 MΩ aşağı: tel koparsa “fiş takılı” sayılır.
- **`PWR_KILL_N`**: ESP32-S3’ün GPIO 12’si açılışta 60 µs düşük darbe verir [K1], LTC2954 30 µs’de tetiklenir [K6] [?]. 1 kΩ + 1 µF darbeyi yutar; gerçek kesmede hat 0,31 V’a iner (eşik 0,6 V).

## 5. Sığıyor mu, parçalar

Fiş, vida, ESP32 ve X0 yerleri 3D modelden alındı; kalan parçaları kaba bir betik yerleştirdi. Gerçek kılıflarla son yerleşim [7. bölümde](#7-kart-çizimi); bu tablo yalnız “modül sığıyor mu” sorusunun cevabı.

| Düşürücü | Parça alanı | Sonuç |
|---|---|---|
| Pololu 2866, 40,6 × 20,3 mm | kartın %44’ü (ESP32 hariç) | **sığıyor**, parça arası en çok 1 mm (X0 söküm kolundan önce 1,5 mm idi). Çizilen karttaki gerçek aralıklar: [7. bölüm](#parça-araları) |
| 63 × 27 mm sınıfı | %61 | fişler modeldeki yerindeyken **tek düşürücüye bile boş yer yok** |

| Yükseklik | Hesap | Sınır |
|---|---|---|
| ESP32 modülü, 8,5 mm sokette | 15,7 mm (T) | 18 |
| Düşürücü / 470 µF | 11 / 12 mm (T) | 18 |
| Bıçak sigorta + Keystone 3568 | yuva 7,37 mm [K9] + yuvanın üstünde kalan sigorta gövdesi en çok 8,8 mm [K10] = **≈ 16,2 mm** | 18 |
| X0 söküm kolunun altı | sağ kolun ve tutamağın altında parça ≤ 11,5 mm, sol kolun altında ≤ 5 mm, parmak dilinin altında ≤ 9 mm. Yatak ayaklarının altında ve iki Ø 5,6 mm itici deliğinde parça ve yol yok | – |
| Kabloların altı | X7, X6, X5 ve K_GPS kabloları kartın 1–2 mm üstünden geçiyor; altlarına yalnız alçak parça konur (`ana_yer.py` → `KABLO_ALTI`) | – |
| Alt yüz, X0 dışında | 15,5 − GÜÇ KARTI parçası 12 = 3,5 mm | lehim ucu ≤ 2 mm |

Parça listesi [`ana/ana_devre.csv`](ana/ana_devre.csv). Fiyatı bilinenler **≈ 101 USD**, bunun 74’ü iki Pololu. Kargo, vergi, PCB ve fiyatsız satırlar hariç. Fiyatlar 23 Aralık arama kopyalarıdır. Direnç ve küçük kapasitörlere üretici numarası verilmedi (%1 0603, X7R).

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
| KiCad 10.0.9 kural denetimi | 0 hata, 0 bağlanmamış, 16 uyarı (kenardan taşan fiş gövdelerinin baskı çizgisi) |
| Netlist | 156 parçanın her bacağı `ana_devre.net.json` ile aynı ağda |
| X0 | 24 bacağın hepsi GÜÇ KARTI’ndaki eşinin tam üstünde, ağları aynı |

**4 kat, 1,6 mm, dış 1 oz, iç 0,5 oz.** Önceki plan 2 kat 2 oz’du. Değişme nedeni: ESP32’nin iki sırası, X0 ve söküm kolu ayakları arasında 2 katta hem yollar hem kesintisiz toprak sığmaz. 0,65 mm aralıklı yongalar 1 oz’da sıradan 0,2 mm yol ve aralıkla üretilir. Akım için 1 oz yetiyor (aşağıda). Fiyat farkı sorulmadı; `fiyatlar.md` hâlâ 2 kata göre.

| Kat | İş |
|---|---|
| Üst | parçalar, sinyaller, CAN çifti |
| İç 1 | kesintisiz GND; hiçbir yol geçmez |
| İç 2 | `VBAT` (sol, orta), `V3_ANA` (sağ, ön) |
| Alt | güç alanları, sinyaller; yalnız X0 burada |

### Yol genişlikleri ve akım

Akımlar netlist bütçesi. Direnç, karttaki gerçek bakırdan 0,2 mm ızgarada çözüldü (`akim.json`, 25 °C). Isı benzetimi değildir.

| Ağ | Akım | Yol | En çok düşüm | Kayıp |
|---|---|---|---|---|
| `VBAT` | 14 A | iç 2 ve altta alan | 45 mV | 0,55 W |
| `V5_M` | 4,8 A | altta ve F_X3L / R’nin altında geniş alan | 19 mV | 0,09 W |
| `VBAT_R` | 3,7 A | altta 2,4 mm ve daha geniş alan | 50 mV | 0,19 W |
| `V5_K` / `V5_X7` | 3,4 A | altta 2,6 mm alan / 1,6 mm | 16 / 30 mV | 0,06 / 0,10 W |
| `CHG_P` / `CHG_N` | 3 A | 1,6 mm; `CHG_N` J3 bacaklarının arasında alan | 38 / 15 mV | 0,11 / 0,05 W |
| `M5_IN`, `VBAT_F`, `VBAT_PI`, `V5_X3L/R`, `M5K_IN` | 2,1–2,9 A | 1,6 mm ya da alan | 25 mV | ≤ 0,07 W |
| Denge telleri, `V3_ANA` dalları | ≤ 0,5 A | 0,5 mm | 16 mV | < 0,01 W |

- 1,6 mm dış yol 3,4 A’de ≈ 10 °C, 4,8 A’de ≈ 22 °C ısınır (IPC-2221, T).
- **Dar yer:** `VBAT` iç katta, ESP32’nin J3 bacakları arasında 5,0 A/mm. Çizici oraya başka ağın yolunu ve deliğini sokamaz (`IC2_BOS`); sokunca 9,1 A/mm çıkmıştı. Boğaz kısa, çevresinden ≈ 1–2 °C sıcak kalır (elle hesap, T). İlk kartta ölçülecek. `CHG_N`’nin 0,5 mm’lik boğazı kalktı (6 → 2,8 A/mm).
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
