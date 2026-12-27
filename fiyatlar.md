# Zifyr parça fiyatları

## Sipariş bütçesi (23 Aralık 2026)

Satır satır fiyat ve kaynak: [`alisveris-listesi.md`](alisveris-listesi.md). 1 USD = 51,47 TL. (T) = tahmin. Pi 5 elinde; oyun kolu ve aletler hariç.

### İlk deneme aracı

| | Hobao yolu, düşük | Hobao yolu, yüksek | Remo 8085 yolu |
|---|---|---|---|
| Sepet 1 + Sepet A (elektronik, pil, servo, şarj, güvenlik; 24 Aralık fiyatıyla ≈ 15.060 TL, [ayrıntı](alisveris-listesi.md)) | 14.260 TL | 14.680 TL | 14.260–14.680 TL |
| Şasi | 16.470 TL (320 USD)¹ | 16.470 TL | 24.189 TL |
| Motor + ESC | 7.720 TL (150 USD)¹ | 7.720 TL | içinde |
| 13 dişli pinyon | 875 TL | 875 TL | gerekmez |
| **Parça toplamı** | **≈ 39.300 TL (764 USD)** | **≈ 39.700 TL (772 USD)** | **≈ 38.400–38.900 TL (747–755 USD)** |
| Yurt dışı kargo (T) | 3.100 TL (60 USD) | 7.700 TL (150 USD) | 0 |
| Gümrük vergisi + KDV (T): kıymetin %20 / %60’ı | 5.500 TL (106 USD) | 19.100 TL (372 USD) | 0 |
| Beyanname hizmeti: en az tarife + KDV, 1 / 2 koli | 4.000 TL (77 USD) | 8.000 TL (155 USD) | 0 |
| **Kapıda toplam** | **≈ 52.000 TL (1.010 USD)** | **≈ 74.600 TL (1.450 USD)** | **≈ 38.400–38.900 TL** + yurt içi kargo |

¹ Referans fiyat: bu fiyatlarla Türkiye’ye gönderen satıcı henüz **yok**. Elinde şarj cihazı varsa her sütundan 2.835 TL düş. Küçük malzeme ve alet için ayrıca 1.500–6.000 TL (T).

Remo yolu ucuz görünür ama tam araca yalnız Sepet A’yı taşır; Hobao sonradan yine alınır. Kendi servosu ve pili olduğu için bu yolda 5.626 TL’ye kadar düşebilir (fişleri uyarsa).

### Tam araç (Hobao)

| | Düşük | Yüksek |
|---|---|---|
| Parçalar, aşağıdaki `parts.js` toplamı | 1.146 USD | 1.330 USD (T): kartlarda hazır dizgi ve Pololu düşürücüler |
| Şarj cihazı | 0 | 55 USD |
| Yurt dışı kargo (T) | 100 USD | 250 USD |
| Vergi (T): yurt dışı kalemlerin (≈ 700–850 USD) %20 / %60’ı | 140 USD | 510 USD |
| Beyanname hizmeti, 2 / 5 koli | 155 USD | 390 USD |
| **Toplam** | **≈ 1.540 USD (79.000 TL)** | **≈ 2.540 USD (131.000 TL)** |

İlk deneme parçalarının çoğu tam araçta da kullanılır; iki tablo toplanmaz. Düşük ucu tutmanın yolu, yurt dışı kalemleri iki koliye sığdırmak.

## 23 Aralık 2026 taraması: `parts.js` toplamı

Model, satıcı ve sipariş sırası: [`alisveris-listesi.md`](alisveris-listesi.md). `parts.js` ile aynı kalemler, USD; kargo ve gümrük yok. Burada olmayan kalemler önceki tahminiyle duruyor.

| Kalem | Önce | Şimdi | Neden |
|---|---|---|---|
| `sonar` | 30 | 147 | 12 × (9,04 + 3,22); MCU ve kart hariç |
| `battery` | 50 | 81 | 4.176,90 TL |
| `motor` | 65 | 74 | 13 dişli pinyon eklendi; motor + ESC seti 150 |
| `servo` | 20 | 28 | 1.449 TL |
| `pca` | 34 | 41 | ESP32-S3 N8R2 6 değil ≈ 13 |
| `nav` | 14 | 20 | GPS, IMU ve hall toplam 1.049,54 TL |
| `cam` + `rearcam` | 12 + 12 | 18 + 18 | OV4689, denenecek |
| `leds` | 12 | 14 | 2 × 1 m |
| **Araç toplamı** (Pi 5 ve oyun kolu hariç) | 954 | **1.146** | **+192** |
| Pi 5 4 GB + soğutucu ile | ≈ 1.070 | ≈ 1.262 | |
| Şarj istasyonu (elinde yoksa) | 32 | 55 | iMAX B6AC 2.835 TL |

Hâlâ tahmin: PCB’ler, 5 V düşürücüler (seçilmedi), konnektör seti, manyetik port, gövde baskısı, kablolar. Gerçek tutar bunlarla ve gümrükle artar.

## Pi şeridi ve kalkan iki kart (25 Aralık 2026)

`parts.js` ile aynı; ikisi de tahmin (T).

| Kalem | Önce | Şimdi | Neden |
|---|---|---|---|
| `buck` Pi beslemesi | 6 | 16 | hazır modül yerine [Pi şeridi](elektrik/pi-seridi-sema.md); araştırmadaki ≈ +10 tahmini. Fiyatı bilinen parçaları 14,3, soketler, PCB ve dizgi görülmedi |
| `pogo` küçük kartlar | 12 | 8 | fan ve kaput kartı kalktı (6 → 4) |
| **Araç toplamı** (Pi 5 ve oyun kolu hariç) | 1.146 | **1.152** | **+6** |

## Başlangıç sürümü (22 Aralık 2026 kararı, `mimari-tur3.md` § 2b): önceki toplam

`parts.js` ile aynı kalemler, araç başına USD. Şasi, motor / ESC ve Pi 5 kaynaklı (aşağıdaki v3 bölümü); **buradaki yeni rakamların hepsi tahmin (T)**. PCB payı en az 5 adetlik siparişten, elle dizgi varsayıldı (hazır dizgi ≈ +50–100 (T)). Kargo ve gümrük yok.

| | Önce (3. tur) | Başlangıç | Fark |
|---|---|---|---|
| **Araç toplamı** (Pi 5 ve oyun kolu hariç) | 1 045 | **954** | **−91** |
| Pi 5 4 GB + soğutucu ile | ≈ 1 161 | ≈ 1 070 | −91 |
| Şarj istasyonu (elinde yoksa) | 32 | 32 | 0 |

| Kalem (`parts.js`) | Önce | Şimdi | Neden |
|---|---|---|---|
| `pca` ANA KART | 62 | 34 | **Kart 4 kat çizildi (dış 1 oz, iç 0,5 oz): kart fiyatı yeniden istenmeli.** Buradaki sayı eski 2 kat, 2 oz plana göre: küçük kart 8, hazır ESP32-S3 modülü 6, CAN + tampon 2, 2 hazır düşürücü 10, sigorta yuvası ve küçük parça 8; MCP2515, PCA9685, eFuse kalktı |
| `buck` Pi beslemesi | 0 | 6 | hazır 5,2 V 6 A modülü (vidalı klemensli) + 90° USB-C fişli kablo ([aynı sınıf modül ≈ 8](https://www.tindie.com/products/mmm999/dc-dc-30w-9-36v-to-5v-6a-step-down-buck-converter/)) |
| `switch` GÜÇ KARTI | 48 | 42 | 4 → 2 kat, tamponlar taşındı; sıcaklık kesicisi eklendi. Pil koruması aynen |
| `nav` | 24 | 14 | NEO-M8N sınıfı 9, GY-521 3, hall 2 |
| `ledctl` ZONE_F + ZONE_R | 52 | 47 | ZONE_R’de 6 V düşürücü ve servo fişleri dizilmez |
| `pogo` küçük kartlar | 18 | 12 | su ve yüzgeç kartları yok (10 → 6) |
| `connectors` | 42 | 38 | servo, su, kapak kabloları yok; `K_USB` eklendi |
| `pdcharge` | 17 | 14 | kapak servosu yok |
| `airbrake`, `finservo`, `shield`, `audio` | 10 + 8 + 6 + 5 | 0 | opsiyonel, aşağıda |
| `irrx` IR alıcı | 6 | 0 | kaldırıldı |

**Adet 0 olan anahtarlar** (silinmedi; `3d.html` kullanıyor ve adet 0 olanı listeden çıkarıyor): `ina`, `canbus` (kart üstünde), `audio`, `finservo`, `airbrake`, `shield` (`opsiyon` alanı var), `irrx` (`kaldirildi`).

### Opsiyonlar: ne zaman, ne kadar

Toplama **dahil değil**. `parts.js → OPSIYON` ile aynı; hepsi (T).

| Opsiyon | Ek maliyet | Ne zaman |
|---|---|---|
| `ses` hoparlör + amfi modülü | 5 | İlk sürüşlerden sonra; en kolay ekleme |
| `kapak_algi` 5 algılayıcı + mıknatıs | 5 | Gövde bitince: açık kaputla sürüşü yazılım engeller |
| `sht40` × 2 | 8 | Yazın uzun sürüşten önce |
| `su` pedleri × 2 | 3 | Islak zeminde sürmeden önce |
| `yuzgec_servo` × 2 | 8 | Araç sorunsuz sürüldükten sonra |
| `hava_freni` servosu | 10 | Yüzgeçlerle birlikte |
| `sarj_kapak_servo` | 3 | Yüzgeçlerle birlikte |
| `kalkan` servo + kızak | 6 | En son: ön modül sökülür |
| ZONE_R 6 V düşürücü + fişler + 10 A sigorta | 5 | İlk arka servoyla **bir kez** |
| **Hepsi** | **53** | toplam ≈ 1 007 |

Daha fazla ucuzlatma (uygulanmadı): F / R ortak PCB ≈ −8, F / R 2 kat ≈ −6; gerekçe `elektrik/kartlar.md`. Pil korumasından kısılmadı.

---

## 1:8 v3 fiyatları (21 Aralık 2026, web araştırması; toplamları geçmiş kayıt)

`parts.js` içindeki v3 listesi esas alındı (1:8 GT şasi, fırçasız güç sistemi, 3S, 288 piksel, eklentiler). Rakamlar kalem toplamı, USD. **(T)** = bu turda doğrulanmadı, `parts.js` değeri korundu. Kargo, vergi ve oyun kolu hariç. Türkiye fiyatları bu turda yeniden aranmadı; eski 1:10 bölümündeki TL rakamları yalnız referans.

### Sayfadan farklı çıkanlar (asıl bulgu)

| Kalem | `parts.js` | Önerilen | Neden / kaynak |
|---|---|---|---|
| **chassis** (Hobao Hyper GTS-e roller) | 300 | **320** | [Nitro Hobbies $319,99](https://nitrohobbies.com/hb-gtse) (şeffaf gövde dahil), [eBay $329,99](https://www.ebay.com/itm/132823319600), UK [£244,74–274,99](https://sussex-model-centre.co.uk/products/hyper-gts-on-road-1-8-electric-roller-short-chassis-80). %80 kit: motor, ESC, servo, elektronik yok. |
| **motor + esc** (4074 ≈ 2000 kV + 150 A) | 40 + 45 = 85 | **150** (motor 65 + ESC 85) | Fırçasız 1:8 güç sistemleri kombo olarak [HobbyKing X-Car Beast 150 A + 4074 2150 kV ≈ $150](https://hobbyking.com/en_us/hobbyking-x-car-brushless-power-system-2150kv-150a.html) (sayfa kalabalık, fiyat belirsiz), [Hobbywing Max8 4274 kombo $170–212](https://amainhobbies.com/hobbywing-ezrun-max8-waterproof-brushless-esc-motor-combo-2200kv-hwa38010400/p713299) (çoğu stokta yok). ZTW Beast G2 SL 4074 + 150 A: [≈ 200 (AU sitesi, para birimi belirsiz)](https://hobbiesdirect.com.au/products/ztw-beast-g2-sl-150a-esc-amp-4074-1950kv-brushless-motor-combo-1115081-49207). Ayrı ayrı 85 gerçekçi değil. |
| **pi** (Pi 5 4 GB + Active Cooler) | null | **116** | Bellek krizi: 4 GB Pi 5 resmi liste [$110](https://www.phoronix.com/news/Raspberry-Pi-5-2GB-Price-77.50) (Ekim 2026; $60 → 70 → 85 → 110). Soğutucu ≈ $6 (T). Aralık fiyatı doğrulanmadı. |

Diğer kalemlerde fark çıkaracak bir veri bulunamadı; büyük sapma yok:

| Kalem | `parts.js` | Bulgu |
|---|---|---|
| servo (20–25 kg·cm metal dişli) | 20 | Uyumlu: DS3225 sınıfı [$17–25](https://rcdrone.top/products/dsservo-ds3225-update-servo), marka olursa 38+. |
| battery (3S 5000 mAh) | 50 | Ucuz/soft paket için uyumlu. XT60'lı sert kasa bulunamadı; marka sert kasa [Spektrum $75–88](https://www.ebay.com/itm/256459119008) (IC5 fişli, XT60'a çevirmek gerekir). Sert kasa istiyorsan **70–80** hesapla. |
| ubec (A 10 A + B 15 A) | 30 | Uyumlu: 15 A 6–12S [£11,90](https://www.flyingtech.co.uk/product/voltage-regulator-6-12s-5v-15a). **Uyarı:** bulunan 10 A [HTIRC](https://ebay.com/itm/175172000653) yalnız 6 A sürekli; UBEC-A 7,7 A çekecek, gerçek ≥ 10 A sürekli modül al. |
| leds (COB 2 m) | 12 | Uyumlu: [Waveshare 5 m $29,99](https://www.waveshare.com/product/rgb-27-5v-160d.htm), Amazon 160 LED/m ≈ $14, [eBay $6,13 + kargo](https://www.ebay.de/itm/267409731144). 288 piksel ≈ 1,80 m, 2 m yeter. |
| ledctl (ESP32-S3 SuperMini + 74AHCT125) | 7 | Uyumlu: S3 ≈ [£3,22 + kargo](https://www.pricerunner.com/pl/10012-3455482570/Single-Board-Computers/ESP32-S3-SuperMini-Development-Board-Compare-Prices). |
| diğer (wheels, switch, deck, power, buck, servobec, ina, nav, rearcam, sd, pca, cam, sonar, audio, eklenti servoları, IR, body, connectors, wires) | — | (T), `parts.js` değeri korundu. |
| charger | 23 | [iMAX B6 $22–23](https://www.seeedstudio.com/LiPro-Balance-Charger-IMAX-B6-p-1536.html), elindeyse 0. |

### Toplam

| | USD |
|---|---|
| `parts.js` şimdiki (Pi ve şarj cihazı hariç) | ≈ 759 |
| Önerilen (Pi ve şarj cihazı hariç) | ≈ **844** (+20 şasi, +65 motor/ESC) |
| Önerilen **Pi 5 dahil** | ≈ **960** |
| + şarj cihazı (yoksa) | ≈ **983** |
| Sert kasa marka batarya seçersen | + 20–30 |

Oyun kolu hariç (elinde yoksa + $20–30 (T)). Pi 5 artık tek başına en pahalı ikinci kalem; 4 GB yeter, 2 GB ≈ [$77,50](https://www.phoronix.com/news/Raspberry-Pi-5-2GB-Price-77.50) ama bellek sınırlı.

Güven: şasi, Pi 5 ve motor+ESC rakamları kaynaklı, yine de kombo için aralık geniş (150–210). Geri kalan kalemlerin çoğu (T).

### Kargo notu (v3)

- Şasi kiti 330 USD'ye yaklaşıyor: yurt dışı alımda gümrük/KDV en çok bu kalemde yer; Türkiye'de stoklu satıcı bulunamadı (bu turda aranmadı).
- LiPo (3S) hava kargosu kısıtlı: yerelden al. 15 A ve 10 A UBEC'leri yurt dışından alırken gerçek sürekli akım değerine bak.

### Alt taban ve havalandırma (22 Aralık 2026, tahmin)

`havalandirma.md` tasarımının parçaları. `parts.js` listesinde yok; hepsi **(T)**: fiyat aranmadı, alışılmış küçük parça aralıkları. Baskı parçalarında yalnız malzeme sayıldı.

| Kalem | Adet | Aralık (USD) | Not |
|---|---|---|---|
| Alt panel baskısı (PETG, 4 parça ≈ 113 g + destek) | ≈ 150 g | 3–5 | Elde makara varsa 0. Siyah PETG, 2 mm. |
| Conta ve rakor baskısı (TPU 95A) | ≈ 30 g | 1–2 | Makara yoksa 0,5 kg ≈ 15–25. |
| Emiş ünitesi, köprü kanalı, ön perde, labirentler, panjur (PETG) | ≈ 60 g | 1–2 | |
| M3 havşa başlı vida 8–12 mm + pirinç gömme somun | 22 + 22 | 3–5 | 10 tanesi iskelet eşik kirişine. |
| Fan 50 × 50 × 15 mm, 12 V, 3 telli (Sunon MF50151V1 sınıfı) | 1 | 7–12 | 3S pil hattından; 5 V fan yetmiyor. |
| Fan sürücü (alçak taraf MOSFET, diyot, 1 A sigorta; ZONE_F üzerinde) | 1 | 1–2 | Bölge kartında yoksa. |
| Filtre süngeri 30 PPI 5 mm + naylon elek | 1 tabaka | 3–6 | 10 × 10 cm yeter; yedek kesilir. |
| SHT40 sıcaklık + nem kartı | 2 | 6–12 | Giriş ve çıkış havası. |
| NTC 10 k B3950 (yapıştırma) | 3 | 1–3 | Güç kartı, şarj modülü, ESC. |
| Su sensörü pedi (iki uçlu bakır) | 2 | 0–1 | Delikli karttan kesilir. |
| EPDM kapalı gözenek şerit 3 × 6 mm | 2 m | 3–5 | Kat çevresi. |
| M12 ePTFE nefes tapası | 1 | 2–5 | Şarj modülü kutusu. |
| Akrilik koruyucu kaplama (sprey) | 1 | 8–15 | Kartlar; elde varsa 0. |
| JST-XH 3'lü, SH 4'lü kablolar | 1 takım | 1–2 | Fan ve sensör kuyrukları. |
| **Toplam** | | **≈ 40–77** | Makara ve sprey eldeyse ≈ 27–53. |

---

## Eski 1:10 tablo (geçmiş kayıt)

Aşağıdaki tablo 1:10 TT-02 yapısı içindi; yalnız kaynak bağlantıları ve TR fiyat karşılaştırması için tutuluyor.

Kaynak: `index.html` içindeki `PARTS` + yeni ışık sistemi kararı. Sayfaya dokunulmadı. Birim fiyat değil **kalem toplamı** (USD), sayfadaki `price` ile aynı mantık.

## Önemli varsayımlar

- **Kur: 1 USD ≈ 43 TL varsayıldı** (kaynaklardan doğrulanamadı; TR sütunundaki USD buna göre). Kur farklıysa yalnız TR USD değişir, TL fiyatlar sabit.
- Arama aracı bazı sayfalarda ürün fiyatını göstermedi. Doğrulanamayanlar **(T)** = tahmin. Tahmin dışı olanlar bir sayfada görülen fiyattır; sepete koymadan tarihli fiyatı yeniden kontrol et.
- TL fiyatlar KDV dahil. Sayfa tarihi görünmediği için bazıları eski olabilir.
- Pi 5 için **4 GB** varsayıldı (sayfada RAM belirtilmemiş, `price: null`).
- Oyun kolu (`gamepad`) toplamlara girmedi; elinde varsa 0, yoksa 8BitDo/klon ≈ $20–30 (T).

## Tablo

| Kalem | Adet | Ucuz kaynak (USD) | TR (TL → USD) | Kaynak | Not |
|---|---|---|---|---|---|
| Şasi, TT-02 sınıfı kit | 1 | 150 | 7.500 TL → 174 (T) | [Horizon TAM47326 TT-02R $152,60](https://horizonhobby.com/TAM47326.html) | Temel TT-02 (58472) fiyatı bulunamadı; TT-02R 257 mm aks aralığı, ESC hariç. Tamiya ABD liste $218. TR fiyatı bulunamadı, tahmin. |
| 540 motor | 1 | 0 | 0 | — | Kitte (TT-02R'de motor var, ESC yok). |
| Lastik + jant | 4 | 18 (T) | 900 TL → 21 (T) | — | Fiyat bulunamadı, sayfadaki değer korundu. |
| Direksiyon servosu, metal dişli | 1 | 12 (T) | 650 TL → 15 (T) | [MG996R Waveshare $4,99](https://waveshare.com/MG996R-Servo.htm) | MG996R ucuz (≈ $5) ama 9–11 kg·cm ve yavaş; 1:10 dijital servo için $12 tut. |
| Fırçalı ESC 1060 | 1 | 22 | 1.300 TL → 30 (T) | [Amain $21,99](https://amainhobbies.com/hobbywing-quicrun-1060-1-10-brushed-esc-hwa30120203/p1533864), [Go Fast $19,99](https://www.gofasthobbies.com/products/hwi-30120203) | TR fiyatı bulunamadı. |
| 2S LiPo 5000 mAh sert kasa | 1 | 45 | 2.288 TL → 53 | [Redox 50C €38,75 (stokta yok)](https://www.eurorc.com/product/25744/redox-5000-mah-74v-50c-hardcase---xt60), [Robotistan 60C](https://www.robotistan.com/76v-2s-lipo-kutulu-pil-5000mah-60c) | LiPo yurt dışından kargo kısıtlı; yerelden al. |
| XT60 Y kablo + anahtar | 1 | 5 (T) | 300 TL → 7 (T) | — | |
| Elektronik katı | 1 | 6 (T) | 350 TL → 8 (T) | — | |
| 5 V 5 A USB-C düşürücü (Pi) | 1 | 9 (T) | 421 TL → 10 | [Motorobit 5 V 5 A](https://www.motorobit.com/dc-dc-5v-constant-output-voltage-stepper-8-36v-regulator) | **Uyarı:** bu TR modülün girişi 8–36 V; 2S boşalınca 6,4 V'a iner, kesilir. 6 V altı girişi destekleyen modül seç. |
| INA226, 20 A şöntlü | 1 | 4 (T) | 250 TL → 6 (T) | [Direnç.net 74–94 TL (şöntsüz genel modül)](https://www.direnc.net/ina226-iki-yonlu-akim-guc-izleme-sensor-modulu) | R002 şöntlü sürüm fiyatı bulunamadı. |
| Sensör kutusu (ESP32-C3, GPS, MPU, hall) | 1 | 13 (T) | 1.050 TL → 24 (T) | — | Sayfa kendi parça tahminlerinin toplamı ($3+7+2+1). |
| Park kamerası USB | 1 | 12 (T) | 600 TL → 14 (T) | — | |
| Raspberry Pi 5 4 GB + Active Cooler | 1 | 80 (T) | 3.616 TL → 84 | [Motorobit 4 GB 3.326 TL](https://www.motorobit.com/raspberry-pi-5-4-gb), [Robotistan Active Cooler 289,53 TL](https://www.robotistan.com/raspberry-pi-active-cooler-en) | Sayfada fiyat yoktu. Ucuz kaynak USD fiyatı doğrulanamadı. |
| microSD 32 GB A2 | 1 | 8 (T) | 749 TL → 17 | [Teknosa SanDisk Ultra 32 GB (A1)](https://www.teknosa.com/sandisk-micro-sd-kart-bc-1070902) | TR fiyatı A1 kart için; A2 kart TR'de daha pahalı. |
| PCA9685 | 1 | 4 (T) | 152 TL → 3,5 | [Robotistan klon 152,47 TL](https://www.robotistan.com/pca9685-16-channel-i2c-pwm-servo-driver-board-solderless-clone-en) | Artık yalnız servo + ESC. |
| USB web kamerası | 1 | 12 (T) | 500 TL → 12 (T) | — | |
| HC-SR04P sonar | 4 | 8 (T) | 240 TL → 6 (T) | [Abra HC-SR04P $4,50](https://abra-electronics.com/sensors/sensors-proximity-en/hc-sr04p.html) | TR'de HC-SR04P bulunamadı; HC-SR04+ (3,3–5,5 V) ≈ 39 TL. |
| MAX98357A + hoparlör | 1 | 7 | 284 TL → 7 (T) | [DFRobot $4,90](https://www.dfrobot.com/product-2614.html), [Samm 204 TL (stokta yok)](https://market.samm.com/sparkfun-i2s-audio-breakout-max98357a-en) | Hoparlör fiyatı tahmin. |
| **YENİ** COB adreslenebilir şerit 2 m | 1 | 10 (T) | 500 TL → 12 (T) | [eBay 160 LED/m COB $6,13 + kargo](https://www.ebay.de/itm/267409731144), [Waveshare 5 m $29,99](https://www.waveshare.com/product/rgb-27-5v-160d.htm) | Seçili 2 m fiyatı doğrulanamadı. |
| **YENİ** ESP32-S3 SuperMini | 1 | 5 | 350 TL → 8 (T) | [PriceRunner £3,22 + kargo](https://www.pricerunner.com/pl/10012-3455482570/Single-Board-Computers/ESP32-S3-SuperMini-Development-Board-Compare-Prices) | |
| **YENİ** 74AHCT125 | 1 | 1,5 (T) | 80 TL → 2 (T) | — | |
| **YENİ** 4 × 330 Ω + 1000 µF/10 V | 1 | 1 (T) | 60 TL → 1,4 (T) | — | |
| **YENİ** 5 V 5 A UBEC (LED) | 1 | 8 (T) | 400 TL → 9 (T) | [HobbyKing 5 V 5 A UBEC](https://hobbyking.com/5v-5a-ubec-2-5s-lipoly-7-2-21v.html) | Sayfada fiyat görünmedi. |
| **YENİ** 5 A bıçak sigorta + yuva | 1 | 2 (T) | 100 TL → 2 (T) | — | |
| EVA gövde seti + cam | 1 | 22 (T) | 950 TL → 22 (T) | — | Sayfa değeri; boya ve film dahil mi, kontrol et. |
| Kablo, konnektör, bant | 1 | 8 (T) | 350 TL → 8 (T) | — | |
| LiPo şarj cihazı (iMAX B6 sınıfı) | 1 | 23 | 1.364 TL → 32 | [Seeed B6 $23](https://www.seeedstudio.com/LiPro-Balance-Charger-IMAX-B6-p-1536.html), [Robotistan B6 1.364 TL](https://www.robotistan.com/imax-b6-80w-lipo-balance-charger-without-adapter-en) | Adaptörsüz; 12–18 V güç kaynağı gerekir. Elindeyse 0. |
| ~~LED seti + 2 × ULN2803A~~ | — | çıkarıldı | | | Yerine yukarıdaki YENİ ışık kalemleri. |

## Toplamlar

| Senaryo | Şarj cihazı dahil | Şarj cihazı hariç |
|---|---|---|
| **En ucuz** (AliExpress/yurt dışı, çoğu (T)) | ≈ **$496** | ≈ **$473** |
| **Türkiye'den hızlı** (≈ 25.300 TL) | ≈ **$588** | ≈ **$557** (≈ 23.900 TL) |

Eski sayfa toplamı ≈ $360 (Pi 5 ve oyun kolu fiyatsız, eski ışık seti dahil). Fark başlıca şasi (+30), Pi 5 (+80), batarya (+15), yeni ışık sistemi (+16) kalemlerinden.

Güven: kalemlerin yarısından fazlası (T). Sağlam rakamlar: şasi, ESC, batarya, Pi 5, SD, PCA9685, şarj cihazı, ESP32-S3, MAX98357A.

## Kargo ve gümrük notu

- Yurt dışı sepetinde ayrı kargo + olası gümrük/KDV eklenir; toplama dahil **değil**. Ücretsiz kargo eşikleri satıcıya göre değişir (Robotistan TR içi 1.500 TL üzeri ücretsiz).
- TR'ye gelen küçük paketlerde gümrük muafiyeti ve vergi oranlarını güncel kurallardan doğrula; bu taramada kontrol edilemedi.
- **LiPo yurt dışından taşınması sorunlu** (hava kargo kısıtı); Türkiye'den al. Şasi kiti (≈ $150) yurt dışından gelirse vergiye en çok takılan kalem.
- Parça başına tek tek yurt dışı sipariş yerine: şasi + ESC + servo + şarj cihazı Türkiye'den, elektronik küçük parçalar (S3, COB, 74AHCT125, sonar, INA226) AliExpress'ten daha ucuz ama 2–4 hafta.

## Sayfadaki `price` ile farklı çıkanlar (eski → önerilen)

| Kalem | Eski | Önerilen |
|---|---|---|
| chassis | 120 | 150 |
| esc | 20 | 22 |
| battery | 30 | 45 |
| nav | 16 | 13 |
| pi | null | 80 (4 GB + cooler) |
| pca | 5 | 4 |
| leds (ışık sistemi) | 11 | 27,5 (COB 10 + S3 5 + 74AHCT125 1,5 + direnç/kondansatör 1 + UBEC 8 + sigorta 2) |
| charger | 25 | 23 |
| gamepad | null | 0 veya 25 (sahip olmaya bağlı) |

Diğerleri değişmedi (doğrulama bulunamadı): wheels, servo, switch, deck, buck, ina (6→4 önerilebilir, T), rearcam, sd, cam, sonar, audio, body, wires.

## İç iskelet, bölge kartları, kapaklar ve araçta şarj (2026-12-21 kararı)

Hepsi **tahmin (T)**; satıcı sayfasından doğrulanmadı. `parts.js` ile aynı kalemler.

| Kalem (`parts.js`) | Adet | Tahmin (USD) | Not |
|---|---|---|---|
| `frame` iç iskelet: Ø6 × 4 mm karbon boru 2 × 40 cm, PETG ≈ 110 g, M3 pirinç insert × 30, M3 vida | 1 | 14 (T) | Boru 2 × 3, insert + vida 5, filament 3 |
| `ledctl` bölge kartı: ESP32-S3-MINI-1 + SN65HVD230 + 74AHCT125 + 5 V düşürücü (arka kartta ayrıca 6 V) | 3 | 36 (T) | Özel kart ≈ 12/adet; hazır modüllerle delikli kartta ≈ 9/adet |
| `canbus` MCP2515 + SN65HVD230 (Pi tarafı, 3,3 V) | 1 | 4 (T) | 5 V’luk TJA1050 modülü alınırsa alıcı-verici değiştirilmeli |
| `diag` burun paneli: 0,91" SSD1306 OLED + 12 mm ışıklı düğme + USB-C panel soketi | 1 | 8 (T) | |
| `pdcharge` USB-C PD 3S şarj modülü (IP2368 sınıfı) + dengeleme kartı + 5 A sigorta + 10 k NTC | 1 | 12 (T) | Entegre ve modül seçimi veri sayfasıyla doğrulanacak |
| `hinges` menteşe pimi × 5, Ø6 × 2 mıknatıs × 24, yay çeliği destek × 2 | 1 | 6 (T) | |
| `switch` MOSFET ana anahtar (eski XT60 anahtarın yerine) | 1 | 8 (T) | eskisi 6 |
| Omurga fişleri: Mini-Fit BMI 2×4 çifti, Micro-Fit 2×3 çifti | 1 | 5 (T) | `connectors` kalemine eklenir |
| **Çıkanlar:** `ubec` (30), `servobec` (14), eski `ledctl` (7) | | −51 | yukarıdaki v3 tablosundaki UBEC notları artık geçersiz |
| **Net fark** | | **≈ +36 (T)** | eklenen 80 + anahtar farkı 2 + fiş 5 − çıkan 51 |

## Kablo 2. tur, park sensörleri, manyetik şarj (2026-12-22 kararı)

Hepsi **tahmin (T)**; satıcı sayfasından doğrulanmadı. `parts.js` ile aynı kalemler. `ZONE_C` kartı eklenmedi (gerek kalmadı).

| Kalem (`parts.js`) | Adet | Tahmin (USD) | Not |
|---|---|---|---|
| `sonar` park sensörü: Ø14 mm kapalı 40 kHz dönüştürücü + sürücü kartı (TUSS4470 sınıfı + MCU) | 12 | 30 (T) | ≈ 2,5 / adet; eski 4 × HC-SR04P (8) çıktı |
| `pogo` panel kontağı: yaylı pim (Mill-Max 0906 sınıfı) 64 adet + 11 blok + 11 ped kartı | 11 | 22 (T) | pim ≈ 0,25, kart ≈ 0,5 |
| `kanal` kablo kanalı + geçmeli kapak (PETG ≈ 25 g) + ray kartı ≈ 100 cm + 2 × (2×10) kart-kart başlık | 1 | 9 (T) | ray kartı 6, başlık 2, filament 1 |
| `pdcharge` manyetik şarj portu: 6 pinli manyetik konnektör çifti + 8 piksel halka + 3,7 g servo + pil ara kartı | 1 | 14 (T) | eski USB-C PD modülü (12) çıktı |
| `charger` şarj istasyonu: 3S denge şarj cihazı (ISDT / ToolkitRC sınıfı) + manyetik fişli kablo | 1 | 32 (T) | eski satır 23; elinde cihaz varsa yalnız kablo ≈ 4 |
| **Çıkanlar:** 4 × HC-SR04P (8), USB-C PD modülü (12), 11 panel kablosu + fiş (≈ 6) | | −26 | |
| **Net fark** | | **≈ +58 (T)** | 30 + 22 + 9 + 14 + (32 − 23) − 26 |

## 3. tur: ANA KART + GÜÇ KARTI, tek ayrılma fişi (2026-12-22 kararı)

Hepsi **tahmin (T)**; satıcı sayfasından doğrulanmadı. PCB fiyatı en az 5 adetlik siparişin araç başına düşen payıdır; montajı elle yapıldığı varsayıldı (hazır dizgi ≈ +60–120 (T)). Kargo ve gümrük yok.

| Kalem (`parts.js`) | Eski | Yeni (USD) | Not |
|---|---|---|---|
| `switch` → GÜÇ KARTI | 8 | 48 (T) | PCB 12, yongalar 18, MOSFET + şönt 10, kondansatör ve küçük parça 8 |
| `pca` → ANA KART (ZONE_M dahil) | 14 | 62 (T) | PCB 18, ESP32-S3 + CAN + PCA9685 12, düşürücüler 16, küçük parça 16 |
| `ledctl` → ZONE_F + ZONE_R | 36 (3 kart) | 52 (T) | 26 / kart |
| `pogo` → küçük modül kartları | 22 | 18 (T) | yaylı pim ve ped kartı kalktı |
| `connectors` | 10 | 42 (T) | X0 çifti 12, Micro-Fit 6, Nano-Fit + hazır krimpli tel 20, JST 4 |
| `nav` | 13 | 24 (T) | MAX-M10S 14, IMU 5, anten 3, hall 2; USB sensör kutusu kalktı |
| `pdcharge` | 14 | 17 (T) | 8 pinli manyetik çift |
| `power` | 8 | 6 (T) | yalnız sigortalar |
| `kanal` | 9 | 2 (T) | ray kartı kalktı |
| `audio` | 8 | 5 (T) | amfi yongası ANA KART’ta |
| `buck`, `ina`, `canbus` | 9 + 6 + 4 | 0 | kart üstünde; adet 0 |
| **Net fark** | | **≈ +115 (T)** | araç toplamı 930 → 1 045 (Pi 5 ve oyun kolu hariç) |
