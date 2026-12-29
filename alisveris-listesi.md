# Alışveriş listesi

Bakıldı: **23 Aralık 2026**; Sepet 1 ve Sepet A **24 Aralık 2026**’da yeniden. TL fiyatlar KDV dahil, kargo hariç; USD / EUR / GBP fiyatlarda kargo, gümrük ve Türkiye KDV’si yok. 1 USD = 51,47 TL (22 Aralık TCMB satış). Hiçbir parça alınmadı. (T) = tahmin, [?] = doğrulanamadı.

**Durum:** **AL** = fiyat ve stok görüldü · **ÖNCE BAK** = fiyat görüldü, stok sayfada net değil; sepete eklenebiliyorsa al · **ÖNCE SOR** = satıcı cevabı gerekli · **BEKLE** = başka karara bağlı.

## Önce bilinecekler

1. **Önce yalnız Sepet 1 verilir** (aletleriyle ≈ 4.320 TL, kargo hariç). Masa denemesi pil, motor ve güç parçası istemez. Sepet A, masa denemesi geçince verilir (servo ve pil şasi kararını da bekler).
2. **Şasi hâlâ engel.** Türkiye’de Hobao HB-GTSE satıcısı bulunamadı. Listedeki Nitro Hobbies [yalnız ABD içine gönderiyor](https://nitrohobbies.com/shipping-delivery/): çıkarıldı.
3. **2026’da gümrük değişti.** Yurt dışından küçük parça siparişi artık ayrı ayrı mantıklı değil ([aşağıda](#gümrük-2026)).

İlk denemenin sırası ve ölçümleri: [`ilk-deneme.md`](ilk-deneme.md).

## Sepet 1: masa denemesi, şimdi

24 Aralık 2026’da ürün sayfalarından okundu; aletlere ve Trendyol dışındaki parçaların çoğuna 28 Aralık’ta yeniden bakıldı, fiyatlar aynı (direnç ve kondansatörde KDV eksikti, düzeltildi). Fiyatlar KDV dahil. Yalnız [masa denemesinin](pi/bolge/masa-denemesi.md) istediği parçalar.

| Satıcı | Parça | Adet | Birim | Toplam | Stok |
|---|---|---|---|---|---|
| Direnc.net | [ESP32-S3 N8R2, iki USB-C](https://www.direnc.net/esp32-s3-n8r2-wifi-bluetooth-board) | 3 | 652,05 | 1.956,15 | 345 |
| | [Breadboard, 830 nokta](https://www.direnc.net/tekli-breadboard) | 2 | 60,86 | 121,72 | 161 |
| | Atlama teli, 40’lı: [erkek-erkek](https://www.direnc.net/40-adet-erkek-erkek-jumper-20cm), [dişi-erkek](https://www.direnc.net/40-adet-disi-erkek-jumper-20cm-1) | 1 + 1 | 52,16 | 104,32 | 1000+ |
| | Direnç 1/4 W: [330 Ω](https://www.direnc.net/330r-14w-direnc), [1 kΩ](https://www.direnc.net/1k-14w-direnc), [10 kΩ](https://www.direnc.net/10k-14w-direnc), [120 Ω](https://www.direnc.net/120r-14w-direnc) | 10’ar | 0,28 | 11,20 | sayı yazmıyor |
| | [4,7 kΩ direnç 1/4 W](https://www.direnc.net/47k-14w-direnc-1) | 10 | 0,28 | 2,80 | var |
| | [1000 µF 16 V kondansatör](https://www.direnc.net/1000uf-16v-kondansator-10x13mm) | 2 | 4,96 | 9,91 | sayı yazmıyor |
| Trendyol, RobizStore | [SN65HVD230 CAN modülü](https://www.trendyol.com/robiz/sn65hvd230-can-ag-haberlesme-modulu-network-transceiver-otomasyon-p-263290289) | 3 | 250,24 | 750,72 | 100+ |
| Motorobit | [NeoPixel 12’li halka](https://www.motorobit.com/neopixel-12li-halka) (8’li çubuk tükendi) | 1 | 94,50 | 94,50 | 310 |
| | [USB-A → USB-C **veri** kablosu, 1 m](https://www.motorobit.com/type-c-to-usb-hizli-sarj-ve-data-kablosu-siyah-1-metre) | 3 | 50,40 | 151,20 | 125 |
| | [Erkek pin sırası, 40’lı](https://www.motorobit.com/1x40-erkek-header-40-pin-254mm-180-derece) (halkanın telleri için) | 1 | 3,78 | 3,78 | 3524 |
| | **Parça toplamı** | | | **3.206,30** | |

**Aletler (28 Aralık: elde hiç alet yok, hepsi sepete girdi)**

| Satıcı | Alet | Ne için | Fiyat | Stok |
|---|---|---|---|---|
| Direnc.net | [Multimetre ANENG XL830L](https://www.direnc.net/aneng-xl830l-dijital-kademeli-multimetre) | gerilim, direnç, süreklilik | 294,97 | var |
| Motorobit | [60 W ısı ayarlı havya](https://www.motorobit.com/analog-isi-ayarli-60w-kalem-havya) | CAN modülünün pinleri, halkanın telleri | 252,00 | 139 |
| | [Tüp lehim teli, 1,2 mm, 20 g](https://www.motorobit.com/tassol-12-mm-tup-lehim-teli-20gr) | bu denemeye yeter | 214,84 | 50 |
| | [Havya standı](https://www.motorobit.com/havya-standi) | sıcak havya masaya konmaz | 110,26 | 1035 |
| | [Yan keski](https://www.motorobit.com/plato-yan-keski-model-170) | tel ve pin kesmek | 157,50 | 246 |
| | [Lehim pompası](https://www.motorobit.com/lehim-sokme-pompasi-zd190) | yanlış lehimi ve CAN modülünün 120 Ω’unu sökmek | 85,06 | 865 |
| | **Alet toplamı** | | **1.114,63** | |
| | **Parça + alet** | | **4.320,93** | |

Koruyucu gözlük de al (yapı marketten; fiyatına bakılmadı). Lehimi pencere açıkken yap, sonra ellerini yıka.

Elde olanlar (28 Aralık): Pi 5, adaptörü, hafıza kartı (≥ 32 GB olmalı) ve iki telefon adaptörü (5 V, ≥ 1 A olmalı). Bunlar alınmaz.

- **Kargo:** Direnc.net 1.500 TL, RobizStore 350 TL üstünde ücretsiz. Motorobit’te sınır 2.500 TL: kargo eklenir, tutarına bakılmadı.
- **4,7 kΩ direnç** (2 adet kullanılır): hareket sensörü takılı değilken `GPIO 14` ve `GPIO 15` ister ([ana kart § 6](elektrik/ana-kart-sema.md#6-hazır-modüllerle-ilk-deneme)).
- **Lehim gerekir:** CAN modülünün pinleri ayrı gelir, halkanın teli yoktur.
- **CAN modülünde 120 Ω** olup olmadığı hiçbir sayfada yazmıyor. Gelince ölçülür; direnç listede olduğu için iki durumda da olur.
- **CAN modülünün ucuzu:** [Aletler.com.tr](https://www.aletler.com.tr/urun/sn65hvd230-can-modulu-smd) 121,84 TL + 109 TL kargo, üçü ≈ 475 TL. Sepete eklenebiliyor, stok adedi yazmıyor. Kartal Otomasyon, F1Depo ve Çiçeksepeti’nde tükenmiş.
- **ESP32’nin ucuzu:** [Robolink](https://www.robolinkmarket.com/esp32-s3-n8r2-wifi-ve-bluetooth-gelistirme-karti) 514,50 TL, stok 56. Sayfada tek USB-C yazıyor; bize iki girişli kart gerekir, doğrulanmadan alma.
- 12’li halkayla renk denemesi `--piksel 12` ile yapılır.

## Sepet A: masa denemesi geçince

ESP32, CAN modülü ve LED Sepet 1’dedir; burada yalnız güç, pil ve ilk sürüş parçaları kalır.

| Durum | Parça | Adet | Birim | Toplam | Stok |
|---|---|---|---|---|---|
| | **Motorobit** | | | **10.820,25 TL** | |
| ÖNCE SOR | [Profuse 3S 5400 mAh 60C, XT60](https://www.motorobit.com/111v-3s-5400mah-60c-lipo-batarya-kutulu) | 1 | 4.176,90 | 4.176,90 | 9 |
| AL¹ | [iMAX B6AC, 80 W, adaptörlü](https://www.motorobit.com/imax-b6ac-dahili-adaptorlu-lixx-nixx-pb-sarj-aleti) | 1 | 2.835,00 | 2.835,00 | 10+ |
| AL | [DS3225 servo, 180°](https://www.motorobit.com/ds3225-25kg-waterproof-digital-servo-motor) | 1 | 1.449,00 | 1.449,00 | 100+ |
| AL | [LiPo koruma çantası 23 × 30 cm](https://www.motorobit.com/lipo-battery-fireproof-protection-bag-23x30cm) | 1 | 491,40 | 491,40 | 100+ |
| AL | [HCW-P715 düşürücü, 9–36 V → 5 V, en çok 5 A](https://www.motorobit.com/hcw-p715-9-36vtan-5va-5a-voltaj-dusurucu-regulator-karti) | 2 | 173,25 | 346,50 | 7 |
| TÜKENDİ | [MIDI sigorta kutusu, 60 A sigortalı](https://www.motorobit.com/ans-single-midi-fuse-box-60a-fuse) | 1 | 135,45 | 135,45 | 0 |
| AL | [4’lü bıçak sigorta kutusu (5, 10, 15, 20 A dahil)](https://www.motorobit.com/4-channel-auto-blade-fuse-box) | 1 | 239,40 | 239,40 | var |
| AL | [XT90-S kıvılcımsız fiş çifti](https://www.motorobit.com/xt90-s-anti-spark-male-female-connector-set) (hızlı ayırma) | 1 | 264,60 | 264,60 | var |
| AL | [Hücre göstergesi ve alarmı](https://www.motorobit.com/lipo-level-meter-and-alarm-module) | 1 | 126,00 | 126,00 | var |
| AL | [Servo / ESC test cihazı](https://www.motorobit.com/hj-servo-tester) | 1 | 756,00 | 756,00 | var |
| | **Robolink** | | | **802,50 TL** | |
| AL | 12 AWG silikon tel, 1 m: [kırmızı](https://www.robolinkmarket.com/12-awg-silikon-kablo-1-metre-kirmizi), [siyah](https://www.robolinkmarket.com/12-awg-silikon-kablo-1-metre-siyah) | 1 + 1 | 157,50 | 315,00 | 10+ / 50+ |
| TÜKENDİ | [M3 vida, somun, pul seti, 415 parça](https://www.robolinkmarket.com/m3-yhb-vida-somun-ve-pul-seti-415-parca) | 1 | 487,50 | 487,50 | 0 |
| | **Öbür satıcılar** | | | **241,02 TL** | |
| AL | [XT60 erkek + dişi (TRHobi)](https://www.trhobi.com/urun/xt60-connector-1xmale-1xfemale) | 2 çift | 95,21 | 190,42 | 210 |
| TÜKENDİ | [74HCT125 DIP-14 (Robotsepeti)](https://www.robotsepeti.com/74hct125-quad-buffer-line-driver-dip-14) | 2 | 25,30 | 50,60 | 0 |
| | **Sepet A toplamı** | | | **≈ 11.863,77 TL** | |

**Tükenenlerin karşılığı (24 Aralık):** sigortasız [tekli MIDI kutusu](https://www.motorobit.com/ans-tekli-midi-sigorta-kutusu) 108,36 TL, stok 54; 60 A MIDI sigorta ayrıca bulunmalı (80 A’lik kutuyu alma). Vida: [632 parça M3 seti](https://www.robolinkmarket.com/m3-ysb-vida-somun-ve-pul-seti-632-parca) 603 TL, stok 4. 74HCT125’in breadboard’a takılan (DIP) kılıfı bulunamadı; Direnc.net’te yalnız SMD var. İlk sürüş için şart, sipariş günü yeniden aranır.

¹ Elinde 3S denge şarj cihazı varsa alma.

- **ESP32 ve CAN neden 3?** Pi, üç bölge kartından biri yoksa sürüşü kilitler. Üçüncü hazır modül, kilidi kapatmaktan ucuz ve güvenlidir. N8R8 / N16R8 alma: GPIO 35 / 36 dolu. İlk iş pin yazılarını DevKitC-1 ile karşılaştırmak.
- **Pil neden “önce sor”?** Sayfada denge fişinin türü ve kasanın sertliği yazmıyor.
- **Düşürücü:** hiçbir yerli modülde yayımlanmış yük testi bulunamadı. HCW-P715 yalnız **ilk deneme için** seçildi: sayfa 5 A “en çok” diyor, olağan yükümüz ≈ 2,6 A. [WG-1224S0510P](https://www.motorobit.com/wg-1224s0510p-dc-dc-12-24vden-5v-10a-voltaj-dusurucu-modul) (648,90 TL, stok 10+) alınmadı: aynı sayfada hem 10 A hem 25 W yazıyor. Yük eğrisi yayımlanan aday [Pololu 5572](https://www.pololu.com/product/5572): 5,3 V, 47,95 USD, sınırlı stok; 12 V girişteki akımı grafikten okunamadı.
- Hızlı ayırma için manyetik ya da küçük düğme kullanma. 60 A’lik [elle kurulan oto devre kesici](https://www.motorobit.com/60a-oto-anfi-sigorta-kutusu-devre-kesici) (535,50 TL, 10+) MIDI kutusu bulunmazsa yedektir.

## Sepet A2: küçük malzeme ve alet

Elinde olabilir; olanı çiz. “Görülmedi” = fiyatına bakılmadı ya da stoklu ürün bulunmadı.

| Elimde? | Parça | Ne kadar | Fiyat (23 Aralık) |
|---|---|---|---|
| ☐ | Multimetre, tercihen ısı uçlu | 1 | [UT89X](https://www.robotistan.com/unit-ut-89x-multifunctional-true-rms-digital-multimeter?B=MusteriHizmetleri) 2.164,36 TL (arama özeti) |
| ☐ | Havya (≥ 60 W, 12 AWG için kalın uç), lehim, flux | 1 | görülmedi |
| ☐ | Kum kovası, kuru kimyevi tozlu yangın söndürücü, koruyucu gözlük | 1’er | görülmedi |
| ☐ | Bluetooth oyun kolu (yoksa telefon paneli) | 1 | görülmedi |
| ☐ | USB kamera (UVC, herhangi) | 1 | evdekiyle başla |
| ☐ | Pi 5 soğutucusu (adaptör ve kart elde var) | 1 | görülmedi |
| ☐ | USB veri kablosu (kartların girişine göre) | 3 | görülmedi |
| ☐ | Ucu açık USB-C güç kablosu, 18 AWG, ≤ 20 cm: yalnız Pi şeridi olmayan eski kurulumda | 1 | görülmedi |
| ☐ | Isı büzüşmeli boru: 3, 6, 10 mm | 1 set | görülmedi |
| ☐ | Delikli kart 7 × 9 cm, breadboard, atlama teli | 2 + 1 + 1 | görülmedi |
| ☐ | Direnç: 330 Ω, 1 kΩ, 10 kΩ, 120 Ω; 1000 µF 16 V kondansatör | 10’ar; 2 | görülmedi |
| ☐ | JST-XH / PH krimpli tel (3S denge = XH 4 pim) | 1 set | [XH seti, 460 parça](https://www.robotistan.com/jst-xh254-male-female-connector-set-460-pieces) 405,32 TL + KDV (arama özeti) |
| ☐ | M2 / M2,5 vida ve somun (kamera, Pi) | 1 set | görülmedi |
| ☐ | M3 × 5,75 pirinç ısı somunu | 30 | [10’lu 73,50 TL](https://www.robolinkmarket.com/m3x575mm-pirinc-insert-10-adet), “tükendi” de yazıyor |
| ☐ | PETG 1 kg (deneme tepsisi; tam gövde daha çok ister) | 1 | [499,20 TL](https://www.robotzade.com/urun/solid-petg-siyah-filament-1-75mm-1kg), siyah tükenmiş; başka renk olur |
| ☐ | Tamponlu sehpa: tekerlekler yere değmez | 1 | tahta takozla olur |

### Tam araç için eklenecek küçük parçalar

Masa denemesinde gerekmez; iskelet ve gövde basılınca alınır. Gerekçeler: [`baski.md`](baski.md). Fiyatlara bakılmadı.

| | Parça | Adet | Nerede |
|---|---|---|---|
| ☐ | Karbon boru, dış Ø 6, iç Ø 4 mm | 77 cm + kesim payı | iskeletin boyuna kirişi (75, 173 ve 136 mm’den ikişer) |
| ☐ | ASA filament (ya da PA-CF), siyah | ≈ 100 g | `9-isiya-yakin` takımı: güç kartı braketi ve şasi kablo eyerleri. PETG orada yumuşar |
| ☐ | Çelik tel Ø 1,2 mm | 104 mm | hava freni menteşesinin mili |
| ☐ | Pirinç boru, dış Ø 2,6, iç Ø ≈ 1,3 mm | 4 × 12 mm | aynı milin yuvaları |
| ☐ | M3 × 8 havşa başlı vida | 2 | burun dayaması, alttan |
| ☐ | M3 gijon (saplama), 8.8 sınıfı | 4 | gövdeyi taşıyan dört direğin içi; onsuz direk ters dönmede kırılabilir (T) |
| ☐ | Çelik mil Ø 4 × 12 mm (M4 cıvatanın dişsiz gövdesi ya da Ø 4 çubuktan kesilir) | 2 | X0 söküm kolunun iki mafsalı |
| ☐ | M3 × 10 vida | 2 | söküm kolunun iki yatağı (M3 × 6’ların yerine) |
| ☐ | İki bileşenli epoksi | 1 | boru düğümleri, kablo eyerleri |
| ☐ | Pirinç ısı somunu M3 / M2,5 / M2 | ≈ 103 / 18 / 34 vida var; hepsi somun istemez | yukarıdaki 30 adet M3 yalnız ilk denemeye yeter |
| ☐ | M2,5 naylon pul, 2 mm | 1 + yedek | Pi 5’in sağ arka deliğinin altı |
| ☐ | M3 × 10 vida | 5 | güç kartı |
| ☐ | Kendinden yapışkanlı sünger bant | 1 | ön perdenin yarığı |

## Sepet B: şasi — KARAR GEREKİYOR

| | B1. Hobao HB-GTSE (projenin şasisi) | B2. Remo 8085, sürüşe hazır |
|---|---|---|
| Durum | **ÖNCE SOR** | **BEKLE**: B1 olmazsa |
| Nerede | Avrupa / İngiltere, ithalat | [Hobbytime, Türkiye](https://www.hobbytime.com.tr/remo-8085-18-olcek-4wd-on-road-rally-master-racer-turuncu-kaportali-fircasiz-motorlu-7.4v-4200mah-li-po-pilli-rc-model-a-19092) |
| Fiyat | [£274,99 liste, “birkaç adet” (CML, toptancı)](https://www.cmldistribution.co.uk/product/HBGTSE/hobao-hyper-gts-on-road-1-8-electric-roller-short-chassis-80); [Elite £247,49, stok yok](https://www.elitemodelsonline.co.uk/Cars/By-Manufacturer/HoBao/138077-/HOBAO-HYPER-GTS-ON-ROAD-1*8-ELECTRIC-ROLLER-SHORT-CHASSIS-80) | **24.189,09 TL**, KDV dahil, stok 9 |
| Aks aralığı / iz | 328–329 mm / çelişkili, ≈ 265 | 324 / 296 mm |
| Motor, ESC, kumanda, pil | yok (Sepet C) | var: 3650, 45 A, 2S 4200 mAh |
| Gövdeye uyar mı | tasarım buna göre | **uymaz sayılır**: iz 31 mm geniş, direk ve tava ayrı |
| Türkiye’ye gönderim | hiçbir sayfada doğrulanamadı | yurt içi |
| Bilinmeyen | kargo, vergi, süre | ESC / servo sinyal fişleri ayrı mı, 3S kaldırır mı |

- **Satıcıdan iste:** iz genişliğinin (iki ön tekerin orta çizgileri arası) cetvelle çekilmiş fotoğrafı. Model 265 mm ile çizildi; 210 mm çıkarsa gövde bu kite oturmaz.
- **Öneri:** önce aşağıdaki metinlerle B1’i sor. Olumlu cevap gelmezse B2, yazılımı ve sürüşü denemek için hazır yoldur; tam araca taşınacak kısmı azdır. B2’de servo ve belki 3S pil gerekmez; bu yüzden **servo ve pili şasi kararından sonra** almak en az pişmanlıktır.
- Listelenen [Robitronic HB-GTLE](https://shop.robitronic.com/en/hobao-hyper-gtb-on-road-long-chassis-hb-gtle) (€270, arama özeti) **uzun** şasidir: alma.

## Sepet C: Hobao seçilirse güç aktarımı

| Durum | Parça | Fiyat | Not |
|---|---|---|---|
| **STOKTA (25 Aralık)** | Aynı set, **Team NCRC, Türkiye**: [ESC](https://www.team-ncrc.com/shop/product/quicrun-wp-8bl150-g2-brushless-esc) + [motor](https://www.team-ncrc.com/shop/product/quicrun-4274sl-g2-2000kv-sensorless-brushless-motor-for-1-8) | 100,85 + 65,70 = 166,55 USD (≈ 8.570 TL) | ESC stok 7, motor stok **1**. KDV dahil mi sepette görülecek |
| ÖNCE SOR | Hobbywing QuicRun WP 8BL150 G2 + 4274SL 2000 kV, **TRHobi** | motor 3.011,05 TL, 1 adet (arama özeti); ESC fiyatı görülmedi | ESC sayfası açılmadı, kategoride de yok: bitmiş olabilir |
| BEKLE | Aynı set, [Lindinger](https://www.lindinger.at/en/CARS-BOATS/CAR-TRUCK-POWERPLANTS/Motor-Combos/HOBBYWING-QuicRun-Combo-WP8BL150-G2-4274SL-2000kV-G2-Sensorless/9812712) | 129,90 EUR, az kaldı | [Kargo sayfasında](https://www.lindinger.at/en/Modellbau-Lindinger/Shipping-Costs/) Türkiye yok, eski bir ürün sayfasında TR geçiyor |
| BEKLE | Aynı set, [Tower Hobbies](https://www.towerhobbies.com/product/quicrun-combo-8bl150-g2-with-4274sl---2000kv-g2/HWI38030401.html) | 149,99 USD | Şasiyle aynı koliye girmez |
| ÖNCE SOR | [GPM 13 diş, M1, 5 mm pinyon (TRHobi)](https://www.trhobi.com/urun/13t-m1-pinion-dislisi-high-carbon-steel) | 875,36 TL, stok 6 | Türkiye’de bulundu. Hobao ana dişlisinin **Modül 1** olduğu satıcıdan doğrulanmalı |

ESC çıplak telli gelir, XT60 biz lehimleriz. BEC: 6 / 7,4 V ayarlı, 6 A sürekli ([Hobbywing](http://www.hobbywing.com/en/products/quicrun-wp-8bl150-g2285)).

> **Hız düzeltmesi.** 48 dişli ana dişli, 43/13 diferansiyel (varsayım), 100 mm teker ve 11,1 V ile yüksüz hesap: 18 dişle 47 km/sa, **13 dişle 34 km/sa** (9,5 m/sn). Önceki “29 km/sa” ancak ≈ %15 yük kaybıyla çıkar. `v_full_mps` 8,0 düşük kalabilir; o zaman asistan fren mesafesini kısa hesaplar. Ölçülene kadar 13 dişte 9,5, 18 dişte 13,2 yazılması önerilir.

## Sepet D: tam araç, BEKLE

Hepsi masa denemesinin sonucunu bekler. Fiyatlar 23 Aralık’ın önceki taramasından; yurt dışı kalemler **tek kolide** toplanır (aşağıdaki gümrük bölümü).

| Parça | Adet | Fiyat | Ne zaman |
|---|---|---|---|
| UTR-1440K-TT-R + TUSS4470 | 10’ar | ≈ 12,3 USD / çift | Sönüm, yakın mesafe ve 150 cm menzil ölçülünce |
| Park sensörü denemesi: UTR-1440K-TT-R + TUSS4470 + QFN-20 çevirici | 2’şer | ≈ 26 USD + çevirici ([Newark](https://www.newark.com/pui-audio/utr-1440k-tt-r/ultrasonic-transmitter-receiver/dp/03AM0016), [DigiKey](https://www.digikey.com/en/products/detail/texas-instruments/TUSS4470TRTJR/11502045)) | İlk sürüşü bekletmez. 18 Vpp için ≥ 10 V ayarlı kaynak gerekir |
| Kameralar: [Waveshare OV4689](https://www.waveshare.com/ov4689-4mp-usb-camera-a.htm) | 1 | 17,99 USD | Motorobit’te 2.100 TL + KDV ama tükenmiş. İlk deneme evdeki bir USB kamerayla yapılır |
| İkinci kamera | 1 | 17,99 USD | İlk kameranın açısı ve gece görüşü onaylanınca |
| Yan aynalar: InnoMaker [U20CAM-1080P](https://www.inno-maker.com/product/u20cam-1080p/) | 2 | 18,69 USD | Yatay 102–106°, 32 × 32 mm, MJPEG. Akımı ve fişi üretici sayfasında yazmıyor, Türkiye’de satıcı bulunmadı. **Önce bir tane al:** boyunu ölç, [masa denemesini](kamera-modulu.md#masada-denenecekler) yap, sonra ikincisi. Yedeği Arducam UB0234. Raspberry Pi Camera 3 Wide alma |
| Kamera modülü, aday: Orange Pi Zero 3, 1 GB ([Direnc.net](https://www.direnc.net/orange-pi-zero-3-1gb)) | 1 | 4.968,00 TL (KDV dahil), **stokta yok** (29 Aralık) | Dört kamera buna takılır ([kamera-modulu.md](kamera-modulu.md)). 2 GB’lısı 8.694,00 TL, o da yok; fark yazılım için gerekmez (T). Önce masada denenir, sonra kartı çizilir. SD kart ve soğutucu ayrıca, fiyatları görülmedi |
| ~~USB çoklayıcı~~ | 0 | | **Alma.** Üç kamerayı tek hatta deneyen eski plandı; yalnız yedek [kamera kartına](elektrik/kamera-karti-sema.md) dönülürse gerekir |
| [GPS GY-GPSV3](https://www.robotistan.com/ublox-gy-gpsv3-neo-8m-m8n-antenli-gps-modulu) | 1 | 772,30 TL | Yonganın gerçek M8N olduğu doğrulanmadı |
| [GY-521 (MPU-6050)](https://www.robotistan.com/mpu6050-6-eksen-ivme-ve-gyro-sensoru-6-dof-3-axis-accelerometer-and-gyros) | 1 | 211,88 TL | |
| [Hall A1126LLHLX-T](https://www.direnc.net/a1126llhlx-t-hall-effect-sensoru) | 1 | 65,36 TL | Küçük SMD, taşıyıcı kart ister. US1881 mandallı, A3144 4,5 V ister: alma |
| [Neodim mıknatıs 4 × 2 mm](https://www.cimri.com/yuvarlak-miknatis) | 2 (50’li paket) | ≈ 390 TL (arama özeti) | Hız sensörü için: orta diferansiyelin arka çıkış kupasına karşılıklı, aynı kutup dışa; epoksi + makaron |
| [14 mm manyetik anahtar (reed), normalde açık](https://www.direnc.net/14mm-reed-role) | 4 (2 + 2 yedek) | 18,63 TL | Kit tanıma (`elektrik/bolge-kartlari-sema.md` § 10). **ÖNCE BAK:** sayfada stok sayısı yok. Cam gövde kırılgan. Gövde aşamasında al |
| [Neodim mıknatıs Ø6 × 2 mm](https://www.motorobit.com/6x2mm-neodymium-strong-magnet) | 10 | 1,89 TL | Kit panelleri için; panel mandallarıyla aynı parça, onlarla birlikte al |
| [Fan Sunon MF50151V1-1000U-G99](https://www.digikey.com/en/products/detail/sunon-fans/MF50151V1-1000U-G99/7927788) | 1 | 8,52 USD | A99 iki tellidir, devir ölçmez |
| [COB LED](https://www.waveshare.com/product/rgb-27-5v-160d.htm), ilk metre | 1 | 6,99 USD | Masada 8’li NeoPixel yeter |
| COB LED, ikinci metre | 1 | 6,99 USD | Kesim boyları yeniden bölününce |
| Manyetik fiş [Adafruit 5470](https://www.adafruit.com/product/5470), 9 pim | 1 çift | 10,95 USD | Denemek için alınabilir. Yazılı anma 12 V, pil 12,6 V: üretici onayı yok. İlk beş şarj ≤ 1 A |
| GÜÇ KARTI’nın sigorta ve pil parçaları: Würth 7461383 saplama, Keystone 3550 (F1), Keystone 3549 (F3) | 2’şer | bakılmadı | Kart siparişiyle. F3 için **3549-2 alma**, sığmıyor. Tam liste `elektrik/kicad/uretim/malzeme.csv` |
| 5 V düşürücü | 3 | **seçilmedi** | Sepet A’daki yük denemesine göre |
| X0 fişi: Molex [15-24-7240](https://www.molex.com/en-us/products/part-detail/15247240) + [15-24-6242](https://www.molex.com/en-us/products/part-detail/15246242) | 1 çift | ≈ 514 TL (Mouser) | Numune olarak alınabilir. Takılı kart arası 15,5 mm (Molex çizimi). İkisi de kalay; altınla karıştırma. 15-24-6242’nin iki naylon pimi lehimden önce kesilir (`elektrik/ana-kart-sema.md` § 7) |

### Ucuz ek parçalar

Yazılımı, yeri ve kablosu hazır; araç yürüdükten sonra alınabilir. **Sıcaklık seti alt ön bölmeden önce şart.** Nereye takılacakları: [eksik-donanim.md](eksik-donanim.md#ucuz-parçalar-yeri-hazır). Fiyatlar 24–26 Aralık arama özetidir, sayfalar açılmadı; **önce stoka bak**.

| | Parça | Adet | Fiyat |
|---|---|---|---|
| ☐ | VL53L0X mesafe modülü, 13 × 18 mm | 2 | [Motorobit 405,00 TL](https://www.motorobit.com/tof0200c-vl53l0x-2m-distance-sensor-module), stokta olmayabilir · [Robotistan 638,83 TL](https://robotistan.com/vl53l0x-time-of-flight-distance-sensor-carrier-with-voltage-regulator-200cm-max-pl2490) |
| ☐ | Halkalı uçlu (M3) 10 kΩ NTC, B 3950, ≥ 125 °C | 2 | [≈ 139 TL](https://www.cimri.com/ntc-sensor), 125 °C doğrulanmadı |
| ☐ | 10 kΩ %1 direnç, 100 nF kondansatör | 2 + 2 | Sepet A2’den |
| ☐ | MAX98357A amfi modülü | 1 | [Samm 203,78 TL](https://market.samm.com/sparkfun-i2s-audio-breakout-max98357a-en) (SparkFun kartı, **stokta yok**, boyu 19 × 18 mm’den farklı olabilir) · [Ubuy, 4’lü paket ≈ 451 TL](https://www.ubuy.com.tr/tr/product/TAUTJBZD8-4pcs-max98357a-i2s-3w-class-d-amplifier-breakout-interface-i2s-dac-decoder-module-for-rasp-berry-p-i-esp-32-ar-duino-audio-projects), yurt dışından |
| ☐ | Hoparlör 30 × 40 mm, 4 Ω | 1 | [Soberton SPM-3040L, ≈ 2,60 USD](https://www.digikey.in/en/products/detail/soberton-inc/SPM-3040L/10638217): 30 × 40 mm, 4 Ω, 2 W; TL fiyatı bulunamadı |
| ☐ | TSOP38238 kızılötesi alıcı (yalnız düello için) | 2 + 1 yedek | [TME 0,76 USD](https://www.tme.com/il/en/details/tsop38238/ir-receiver-modules/vishay/) · [Adafruit 1,95 USD](https://www.adafruit.com/product/157); TL fiyatı bulunamadı |
| ☐ | Schottky diyot, BAT54 ya da 1N5819 | 2 | bilinmiyor |
| ☐ | JST PH 6’lı fişli tel, 26 AWG, ≥ 15 cm | 2 | bilinmiyor |
| ☐ | M2 dişi-erkek dikme: 10 mm / 11 mm | 2 / 4 | bilinmiyor |
| ☐ | Kısa USB bellek, ≥ 32 GB | 1 | [SanDisk Ultra Fit 64 GB, 596,82 TL’den](https://www.epey.com/usb-bellek/sandisk-ultra-fit-sdcz430-064g-g46.html) |
| ☐ | Pi 5 saat pili | 1 | [Samm 272,71 TL](https://market.samm.com/en/raspberry-pi-5-rtc-battery) · [Waveshare 142,20 TL](https://www.motorobit.com/180mah-rtc-battery-raspberry-pi-5-compatible) |

En ucuz seçeneklerle, fiyatı bulunanların toplamı **≈ 2.350 TL** (T); yurt dışı kargo ve gümrük hariç. Dolar 51,47 TL alındı. TSOP38238 ve hoparlör için ayrı koli açma, öbür yurt dışı parçalarla birlikte iste.

## Gümrük, 2026

| Kural | Kaynak |
|---|---|
| Yurt dışı e-ticaret siparişinde basitleştirilmiş beyan **1 Şubat 2026’da bitti**, tutar fark etmez. Eşya normal ithalat usulüne tabi | [Ticaret Bakanlığı, 7 Ocak 2026](https://ticaret.gov.tr/haberler/e-ithalatta-basitlestirilmis-gumruk-beyannamesi-kapsaminin-degistirilmesine-iliskin-yeni-duzenleme-hakkinda-basin-aciklamasi) |
| 30 € kuralını kaldıran 10813 sayılı Karar 6 Şubat 2026’da yürürlüğe girdi | [EY](https://globaltaxnews.ey.com/news/2026-0158) |
| Ticari olmayan, ≤ 1.500 € ve ≤ 30 kg kolide hızlı kargo firması adına **detaylı beyan** verebilir; vergiler ödenir, firma ücret isteyebilir. Kargo bedeli kıymete eklenir | [Bakanlık SSS, soru 3](https://ticaret.gov.tr/gumruk-islemleri/sikca-sorulan-sorular/bireysel/posta-ve-hizli-kargo-muafiyeti) |
| **Oyuncak** basitleştirilmiş beyana hiç giremez; oyuncak ithalatında ayrıca TAREKS denetimi var | aynı SSS, soru 13; [2026/10 Tebliği](https://orgtr.org/oyuncaklarin-ithalat-denetimi-tebligi-urun-guvenligi-ve-denetimi-2026-10/) |
| Ar-Ge örneği istisnası (devre kartı, sensör; koli başına ≤ 30 €, ayda 5) yalnız **okul, dernek ya da teknopark belgesi** olana | aynı SSS, soru 15 |
| Gümrük müşaviri en az ücreti: hava 3.320, kara 3.390 TL / beyanname; TAREKS ve benzeri iş 940 TL (KDV’siz varsayıldı [?]) | [Resmî Gazete, 30 Aralık 2025, Ek-1](https://www.resmigazete.gov.tr/eskiler/2025/12/20251230-17-1.pdf) |

**Sonuç:** her yurt dışı koliye ≈ 80 USD’lik işlem masrafı biner. 19 USD’lik sensör için ayrı koli açma; parçayı Türkiye’de satan yerden al ya da hepsini tek koliye topla. Yurt dışına verilecek **baskı devre siparişi de** aynı kurala girer.

**Bilinmeyen:** model şasinin GTİP’i (oyuncak 9503 sayılıp sayılmayacağı), gümrük ve ilave gümrük vergisi oranı, kargo firmasının beyan ücreti. Eski %30 / %60 maktu vergi bu eşyaya artık uygulanmıyor; bütçede %20–60 aralığı (T) kullanıldı.

## Satıcıya sorulacak hazır metinler

Göndermeden önce kendin oku; ad ve adres yazılmadı.

**Motorobit, pil:**
> Merhaba, 3S 11.1V 5400 mAh 60C (138 × 47 × 35 mm, XT60) pil için: denge fişi JST-XH 4 pin mi? Kasası sert plastik mi, yumuşak paket mi? Üretim tarihi nedir ve hücreler depolama geriliminde mi gönderiliyor?

**TRHobi, güç aktarımı ve şasi:**
> Merhaba, Hobbywing QuicRun WP 8BL150 G2 ESC ve QuicRun 4274SL 2000KV motor stokta mı, set fiyatı nedir? Hobao Hyper GTS kısa şasi (HB-GTSE) ya da aks aralığı 325–330 mm olan 1/8 on-road elektrikli şasi getirebiliyor musunuz? Gümrük dahil fiyat ve süre nedir? GPM SCX6013TS 13 diş pinyon Modül 1 ve 5 mm mil için, değil mi?

**Hobbytime, Remo 8085:**
> Merhaba, Remo 8085 için: ESC ve alıcı ayrı mı, tek kart mı? Direksiyon servosu 3 telli standart servo mu? ESC 3S LiPo destekliyor mu? Yedek parçaları stokta mı?

**Yurt dışı satıcı, şasi:**
> Hello, do you ship the Hobao Hyper GTS short-chassis electric roller (HB-GTSE / HBGTSE, 328 mm wheelbase) to a private customer in Türkiye? Please confirm: (1) current stock, (2) total price without local VAT plus tracked shipping, (3) which courier, and whether it files a full import declaration for private recipients in Türkiye, (4) the HS code and country of origin on the invoice, (5) the spur gear pitch (Mod 1?) and motor shaft size, (6) whether you can add a Hobbywing QuicRun 8BL150 G2 + 4274SL 2000KV combo and a 13T 5 mm pinion to the same parcel.

**Kargo firması ya da gümrük müşaviri:**
> Merhaba, şahıs adına yurt dışından bir adet 1/8 ölçekli, motorsuz RC araba şasisi (≈ 3 kg, ≈ 300 €) gelecek. Hangi GTİP ile beyan edilir, oyuncak denetimi (TAREKS) gerekir mi? Gümrük vergisi, ilave vergi, KDV ve sizin hizmet ücretiniz toplam ne tutar?

## Uyum denetimi: projede düzeltilecekler

| Konu | Projede | Gerçekte | Ne yapılacak |
|---|---|---|---|
| Park sensörü çapı | Ø14,0 | Ø14,4 ± 0,3 | **modelde yapıldı** (23 Aralık); en dar yer 0,7 mm (`R4`) |
| Park sensörü beslemesi | 5 V | 5 V’ta ≈ 9 Vpp, pilden ≈ 18 Vpp (hesap) | V+ sigortalı pil hattına |
| Yakın mesafe | 6–15 cm | en kötü hesap ≈ 24 cm | ölçülecek |
| 5 V düşürücü | 5,2 V 6 A, 63 × 27 × 12 mm | bu ölçüde yük testi görülen modül yok; [HCW-P715](https://www.motorobit.com/hcw-p715-9-36vtan-5va-5a-voltaj-dusurucu-regulator-karti) en çok 5 A | dene; olmazsa [Pololu 5572](https://www.pololu.com/product/5572) (47,95 USD, 5,3 V) |
| LED şerit | 8 mm geniş, 6,25 mm’de kesim | 2,7 mm geniş, 12,5 mm’de kesim | **modelde yapıldı**: 288 piksel (70 + 56 + 112 + 50); `pi/`, `elektrik/`, `parts.js` ve sitedeki 3D model de 288 |
| Kamera ölçüsü | ön 23 × 23, arka 32 × 32 mm kart | 25 × 25 mm, delik arası 21 mm | **modelde yapıldı**: her kamera kendi küçük braketinde (`kam_braket_on`, `kam_braket_arka`) |
| Kamera açısı | ön ≥ 90°, arka 120° | OV4689 yatay ≈ 86° (hesap); 640 × 480 görüntüyü kırparsa ≈ 70° | masada ölç |
| Şarj portu | Ø16 yuvarlak (model), 26 × 8 (belge) | 36,0 × 8,0 mm | **modelde yapıldı**: port, 40 × 12 mm ışık çerçevesi, kart; kapak ağzı 41,4 × 13,6 mm |
| Şarj fişi pim sırası | `PORT_FIS`: şarj + ile şarj − yan yana | X5 sırası doğru olan | [güç kartı](elektrik/fisler.md) çalışmasında |
| X0 kart arası | 25 mm | 15,24 mm (+1,27 / −0); 25 mm’de pimler değmez | **modelde yapıldı**: 15,5 mm |
| ESC tabanı | 55 × 48 mm | 60 × 48 mm | **modelde yapıldı**, çakışma yok |

**Kamera seçenekleri.** Arka için 120°’lik [OV9281](https://www.motorobit.com/ov9281-1mp-mono-usb-kamera-a) sığıyor ama siyah beyaz ve 3.672,90 TL. Ön için gece görüşü en iyi [SC2210](https://www.waveshare.com/sc2210-2mp-usb-camera-a.htm) (61,99 USD) 38 × 38 mm; Ø20 merceği 8 mm’lik cama büyük. Bu yüzden önce ucuz OV4689 deneniyor.

**Manyetik fişte güvenlik.** Tek pimden 3 A geçirme: güç pimleri çiftlenir. Kablo kutbu ilk kullanımda ölçü aletiyle denetlenir. Şarj cihazı yalnız fiş takılıyken başlatılır ve durdurulur. Yedek çözüm XT30 + JST-XH.

## Doğrulanmayanlar

- HB-GTSE’yi Türkiye’ye gönderen satıcı. Sussex, SC Models, Modelsport ve eBay sayfaları otomatik okumaya kapalıydı; elle bakılmalı.
- Şasinin iz genişliği (265 / 210 ya da iki uçta ≈ 265) ve ana dişlisinin modülü; kit gelince ölçülür.
- “ÖNCE BAK” satırlarının stoku. Robolink ve Robotsepeti fiyatlarına KDV dahil mi.
- Sensörün silikon yüzükteki sönümü, Ø15 mm sürücü kartının yerleşimi.
- Mouser, DigiKey ve Farnell’in (Türkiye: Samm) bireysel alıcıya gümrük işlemini kendisinin yapıp yapmadığı.
