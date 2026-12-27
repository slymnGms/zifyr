# Eksik donanım

24 Aralık 2026. Belgeler, 3D model ve yazılımın beklediği donanım karşılaştırıldı. Hiçbir şey sipariş edilmedi, hiçbir şey gerçek araçta denenmedi.

**26 Aralık 2026:** ucuz dört parçanın (düşme sensörü, motor ve ESC sıcaklığı, hoparlör, kızılötesi alıcı) yeri, tutucusu, kablosu ve akım hesabı modele ve elektrik listesine girdi. Parçalar alınmadığı için araç ayarında kapalı dururlar: [ucuz parçalar](#ucuz-parçalar-yeri-hazır).

- Görsellerdeki kırmızı gövdeler ölçekli yer tutucudur. Yalnız çizim sırasında eklenir.
- Fiyatlar 24 Aralık 2026 tarihli arama özetinden alındı; ürün sayfaları tek tek açılmadı. Almadan önce fiyatı ve stoku kontrol et. Bulunamayana “bilinmiyor” yazıldı.
- **(T)** tahmin demektir.
- Acil durdurma, tampon, stand, çanta, yedek parça kutusu, pil beşiği, kamera camı ve öteki fiziksel ekler ayrı dalda (`feat/fiziki`, `fiziki-ekler.md`) hazır; burada eksik sayılmadı.

## Özet

| # | Eksik | Grup | Fiyat |
|---|---|---|---|
| 1 | [Şasi kararı](#1-şasi-kararı) | Olmadan sürülmez | £274,99 ya da 24.189,09 TL |
| 2 | [Hız sensörünün mıknatısı, kartı ve ayarı](#2-hız-sensörü) | Olmadan güvenli değil | ≈ 390 TL (50 mıknatıs) |
| 3 | [Akım sınırlı masa kaynağı ve ölçü aletleri](#3-akım-sınırlı-masa-kaynağı-ve-ölçü-aletleri) | Olmadan güvenli değil | ≈ 4.000 TL + 2.700 TL |
| 4 | [Park sensörü sürücü kartı](#4-park-sensörü-sürücü-kartı) | Olmadan normal kip açılmaz | kart basımı bilinmiyor |
| 5 | [Düşme sensörü](#5-düşme-sensörü) | Merdiven ya da masa varsa şart | 2 × 405–794 TL |
| 6 | [Bağımsız nötr darbe üreteci](#6-bağımsız-nötr-darbe-üreteci) | Yalnız sınama kalırsa şart | bilinmiyor |
| 7 | [Motor ve ESC sıcaklığı](#7-motor-ve-esc-sıcaklığı) | Alt ön bölmeyle şart | ≈ 400 TL |
| 8 | [Direksiyon akımı](#8-direksiyon-akımı) | Olursa iyi olur | ≈ 1 USD + şönt |
| 9 | [Geniş açılı ön kamera](#9-geniş-açılı-ön-kamera) | Önce ölç | 45,99 USD ya da 1.672,52 TL |
| 10 | [USB bellek](#10-usb-bellek) | Olursa iyi olur | ≈ 600 TL |
| 11 | [Pi saat pili](#11-pi-saat-pili) | Olursa iyi olur | 272,71 TL |
| 12 | [Kart üstü tanı ışıkları](#12-kart-üstü-tanı-ışıkları) | Şemaya işlendi | bilinmiyor, kuruşluk parça (T) |
| 13 | [Hoparlör ve amfi](#ucuz-parçalar-yeri-hazır) | Olursa iyi olur | ≈ 340 TL |
| 14 | [Kızılötesi alıcı](#ucuz-parçalar-yeri-hazır) | Yalnız düello için | 2 × ≈ 40 TL |

| | Ek | | |
|---|---|---|---|
| | [Yan aynaların iki kamerası](#yan-aynaların-kameraları) | Olursa iyi olur | ≈ 6.104 TL |

Listede olmayan küçük parçalar [aşağıda](#sipariş-listesinde-olmayan-küçük-şeyler).

---

## Ucuz parçalar, yeri hazır

Hepsi modelde ve `elektrik/netlist.json` içinde. Dördü birden takılınca elektronik hattı en kötü 15,2 A çeker; akım, düşüm ve sigorta denetimi hatasız geçer.

| Parça | Nerede durur | Nereye bağlı | Takınca açılan ayar |
|---|---|---|---|
| 2 × VL53L0X zemin sensörü | Ön ve arka taşıyıcıda, yerden 34 mm, 30° dışa eğik. Ön: ortadan 55 mm sağda. Arka: 20 mm solda. Alt panelde ve arka tamponda yalnız bakış ağzı var | `F_EK` / `R_EK`: 1 (5 V), 2 (GND), 3 (SDA), 4 (SCL) | `opsiyon.dusme` |
| 2 × TSOP38238 kızılötesi alıcı | Ön ve arka kamera camının arkasında, mercekten 10 mm yanda (önde sağda, arkada solda); kamera braketinin kolunda | 5 V ve GND zemin sensörünün pedinden, sinyal `F_EK` / `R_EK` 6. uçtan. Sinyale Schottky diyot (BAT54 ya da 1N5819): katot alıcıda, anot kartta | `kapisma.ir_alici` + `zone_f_oyun`, `zone_r_oyun` yazılımı |
| ADS1115 + 2 halkalı NTC | Modül katın sol şeridinde. Uçlar motorun arka kapağında ve ESC’nin üstünde | Modül `X6`’nın 3, 5, 6, 7. gözlerine. Motor ucu 2’li, ESC ucu 3’lü PH: karışmaz, kat kalkınca çekilir | `koruma.isi.motor.takili`, `esc.takili` |
| MAX98357A amfi + 30 × 40 mm hoparlör | Katın sağ şeridinde, yedek modül yerinin arkasında; o yer boş kalır. Amfi Pi’nin yanında | `K_SES`: Pi şeridinin üstüne çıkan pim uçlarına lehim (2, 6, 12, 35, 38, 40). `K_SPK`: amfiden hoparlöre | `opsiyon.ses` |

Alınacaklar:

| Parça | Adet | Fiyat (24–26 Aralık 2026, arama özeti) |
|---|---|---|
| VL53L0X modülü, 13 × 18 mm | 2 | [Motorobit 405,00 TL](https://www.motorobit.com/tof0200c-vl53l0x-2m-distance-sensor-module), stokta olmayabilir · [Robotistan 638,83 TL](https://robotistan.com/vl53l0x-time-of-flight-distance-sensor-carrier-with-voltage-regulator-200cm-max-pl2490) |
| TSOP38238 | 2 (+ 1 yedek) | [TME 0,76 USD](https://www.tme.com/il/en/details/tsop38238/ir-receiver-modules/vishay/) · [Adafruit 1,95 USD](https://www.adafruit.com/product/157); TL fiyatı bulunamadı |
| Schottky diyot, BAT54 ya da 1N5819 | 2 | bilinmiyor, kuruşluk parça (T) |
| ADS1115 modülü | 1 | [126,53 TL](https://www.robotistan.com/ads1115-16-bit-4-kanal-adc) ya da [79,39 TL](https://www.direnc.net/ads1115-16-bit-i2c-4-kanal-modul) |
| Halkalı uçlu 10 kΩ NTC, B 3950 | 2 | [≈ 139 TL](https://www.cimri.com/ntc-sensor) |
| MAX98357A modülü | 1 | [Samm 203,78 TL](https://market.samm.com/sparkfun-i2s-audio-breakout-max98357a-en) (SparkFun kartı, **stokta yok**, boyu 19 × 18 mm’den farklı olabilir) · [Ubuy, 4’lü paket ≈ 451 TL](https://www.ubuy.com.tr/tr/product/TAUTJBZD8-4pcs-max98357a-i2s-3w-class-d-amplifier-breakout-interface-i2s-dac-decoder-module-for-rasp-berry-p-i-esp-32-ar-duino-audio-projects), yurt dışından |
| Hoparlör 30 × 40 mm, 4 Ω, 2–3 W | 1 | [Soberton SPM-3040L, ≈ 2,60 USD](https://www.digikey.in/en/products/detail/soberton-inc/SPM-3040L/10638217): 30 × 40 mm, 4 Ω, 2 W; TL fiyatı bulunamadı |
| JST PH 6’lı fişli tel | 2 | bilinmiyor |
| JST PH 2’li ve 3’lü fiş çifti, XH 6’lı fişli tel | 2 + 1, 1 | sette var |
| M2 dikme, dişi-erkek: 10 mm ve 11 mm; M2 insert ve vida | 2 ve 4; 8 | bilinmiyor |

- **Hoparlörü almadan ölçüsüne bak:** modelde vida aralığı 24 × 34 mm, mıknatıs Ø 20 mm ve en çok 9 mm derin alındı (T).
- **Zemin sensörünü takmadan ölç:** 34 mm yüksekte, 30° eğik, evdeki her zeminde. Sensörün yakın sınırı 3–5 cm, okuması 39 mm olacak: sınıra yakın.
- `F_EK` ve `R_EK` artık bu iki parçanın. 5. uç (TX) boş, 5 V’ta ≈ 0,3 A pay kalır.

**Dışarıda bırakılanlar:**

| Parça | Neden |
|---|---|
| LiDAR’lı telefon, Apple Watch | Pahalı; araca takılmaz |
| İkinci araç, yarış sunucusu | Ayrı bir araç ya da bilgisayar |
| İkinci pil, CSI kamera, gövde servoları, römork | Pahalı ya da büyük |
| Direksiyon akımı (INA180A1 + 20 mΩ) | Ucuz, ama basılacak GÜÇ KARTI’nın çizimini değiştirir |
| Acil durdurma düğmesi | Ucuz sayılmaz (25–50 USD); yeri ve devresi zaten hazır ([fiziki-ekler.md](fiziki-ekler.md)) |
| Hedef kutusu, bitiş kapısı, trafik ışığı, cep düğmesi | Araçta durmaz. Kablosuz STOP kapalı kalır |
| Kapak, su ve nem algılayıcıları | Kart yerleri hazır, başlangıçta takılmaz; ıslak zemine çıkmadan önce karar ver |

---

## Olmadan sürülmez ya da güvenli değil

### 1. Şasi kararı

| | |
|---|---|
| Ne işe yarar | Tekerler, süspansiyon ve aktarma. Gövde, pil tavası ve sensör yerleri buna göre çizildi |
| Olmazsa | Araç yok. Motor, pinyon ve hız sensörünün yeri kesinleşmez |
| Yeri | En alttaki taşıyıcı |
| Bağlantı | Dört direk, 4 × M3 |
| Güç payı | Etkilemez |
| Fiyat | [Hobao HB-GTSE £274,99 liste](https://www.cmldistribution.co.uk/product/HBGTSE/hobao-hyper-gts-on-road-1-8-electric-roller-short-chassis-80), Türkiye’ye gönderim doğrulanmadı · [Remo 8085 24.189,09 TL](https://www.hobbytime.com.tr/remo-8085-18-olcek-4wd-on-road-rally-master-racer-turuncu-kaportali-fircasiz-motorlu-7.4v-4200mah-li-po-pilli-rc-model-a-19092) |
| **Öneri** | Önce Hobao’yu sor, hazır metin [alışveriş listesinde](alisveris-listesi.md). Olumlu cevap gelmezse Remo ile yazılımı ve sürüşü dene; ama bu gövde ona uymaz (tekerler 31 mm daha geniş) |

### 2. Hız sensörü

![Orta diferansiyelin arka çıkış kupasında iki mıknatıs ve hız sensörü](blender/v3/previews/eksik/hiz_sensoru.jpg)

**Karar verildi (24 Aralık 2026): modeldeki yer, 2 mıknatıs.** Yazılım ayarı `pulses_per_rev: 6.62` oldu. Eskiden yazılım arka aksta 2 mıknatıs varsayıyordu, model ise sensörü orta diferansiyelin arkasına, 1 mıknatısla koyuyor. İki mıknatıs da modelde. Sensörün yüzü mil ekseninden 9,5 mm uzakta ve mille aynı yükseklikte durur. O mil, teker bir tur atarken 43/13 = 3,31 tur döner. Ayar değişmeseydi hız yanlış okunurdu.

| | |
|---|---|
| Ne işe yarar | Hız sınırı, park freni, düşme durdurması ve kilometre bu sensöre dayanır |
| Olmazsa | Hız bilinmez, bu korumalar yanlış çalışır |
| Yeri | Orta diferansiyelin arka çıkış kupası (modelde burundan 36 cm) |
| Bağlantı | GÜÇ KARTI `J_HALL`: 1 `V3_ANA`, 2 GND, 3 `HALL` → X0-6 → ANA KART GPIO 39. Hazır modüllü ilk araçta doğrudan GPIO 39 ve 4,7 kΩ |
| Güç payı | Var: ≈ 5 mA; `V3_ANA` 0,50 / 0,80 A |
| Fiyat | Sensör listede (65,36 TL). Listede olmayanlar: 4 × 2 mm mıknatıs, [50’lisi ≈ 390 TL](https://www.cimri.com/yuvarlak-miknatis); SMD sensör için küçük taşıyıcı kart, bilinmiyor |
| **Karar** | **Modeldeki yer, karşılıklı 2 mıknatıs, `pulses_per_rev: 6.62`.** İki mıknatıs mili dengeler ve okunabilen en düşük hızı ≈ 0,39’dan ≈ 0,12 m/sn’ye indirir (hesap). Mıknatısı epoksiyle yapıştır, üstüne makaron geçir: kupa hızlı döner. Takınca mili elle bir tur çevir: mıknatısla sensör arasında 1–2 mm boşluk kalmalı, hiç değmemeli |

43/13 oranı varsayımdır; şasi gelince tekeri elle bir tur çevirip darbeyi say, ayara o sayıyı yaz.

### 3. Akım sınırlı masa kaynağı ve ölçü aletleri

[İlk açılış](ilk-acilis.md) ve kart sınama sırası bu aletleri istiyor, alışveriş listesinde yalnız multimetre var. Araçta yerleri ve fişleri yok, bu yüzden görselleri de yok.

| Alet | Ne işe yarar, olmazsa ne olur | Fiyat | Öneri |
|---|---|---|---|
| Ayarlı kaynak, 0–30 V / 5 A, akım sınırlı | İlk gerilim pille değil bununla verilir. Olmazsa ters bağlı bir tel LiPo’nun bütün akımını çeker | [Sunline SL-3005, 3.996,32 TL](https://robotistan.com/sunline-sl-3005-ayarlanabilir-guc-kaynagi-30v-5a); başka ilanda 2.609,93 TL · [Sunline 3005D-III, 4.234,19 TL](https://www.direnc.net/sunline-3005d-iii-0-30v/0-5a-dc-ayarli-slim-kasa-guc-kaynagi) | **Al ya da ödünç bul.** İlk elektrikten önce şart |
| DC ölçen pens ampermetre | Motor akımını kabloyu kesmeden ölçer. Multimetre 10–20 A üstünü ölçemez | [UNI-T UT210E, ≈ 2.670–2.870 TL](https://www.akakce.com/pens-ampermetre/uni-t.html) | **Al.** AC’ye özel pens işe yaramaz |
| Isı ölçer | Motor ve ESC ilk sürüşlerde elle ölçülür | [UT300S, 889,18 TL](https://www.direnc.net/ut-300s-infrared-termometre); üretimi bitmiş olabilir | 7. madde takılana kadar al |
| Osiloskop | GÜÇ KARTI dalgalanması ve park sensörü yankısı | bilinmiyor | Ödünç yeter; ilk hazır modüllü araçta gerekmez |
| 10 Ω 50 W direnç | Kart sınamasında yük | bilinmiyor | Kart basılırsa al |

### 4. Park sensörü sürücü kartı

![Park sensörünün arkasındaki yuvarlak sürücü kartı](blender/v3/previews/eksik/park_karti.jpg)

| | |
|---|---|
| Ne işe yarar | Her sensörün arkasındaki Ø15 mm kart sesi üretir, yankıyı ölçer |
| Olmazsa | 12 sensör de çalışmaz. Yazılım normal kipi açmaz, yalnız %12 güçlü ilk deneme kipi kalır |
| Yeri | Önde 4, arkada 4, yanlarda 4; yerleri modelde hazır |
| Bağlantı | 3 tel. Ön ZONE_F, arka ZONE_R, yanlar ANA KART |
| Güç payı | Elektrik tablosunda sayılmış, ek pay gerekmez |
| Fiyat | Sensör 9,37 + TUSS4470 3,62 + STM32C011F6 1,63 USD (tanesi, [fiyatlar.md](fiyatlar.md)). Kart basımı ve dizgi bilinmiyor |
| **Öneri** | 12 kart bastırma. **Önce 2 sensörle tezgâh denemesi yap.** Yakın mesafe hesapta en kötü 24 cm çıkıyor; ölçüm kötüyse başka sensöre geçmek o aşamada ucuzdur. Kartın çizimi ve STM32 yazılımı da henüz yok |

### 5. Düşme sensörü

![Burunda, park sensörlerinin arkasında aşağı bakan düşme sensörü](blender/v3/previews/eksik/dusme_on.jpg)

![Arkada, kameranın altında aşağı bakan düşme sensörü](blender/v3/previews/eksik/dusme_arka.jpg)

| | |
|---|---|
| Ne işe yarar | Zemin bitince (merdiven, masa kenarı) o yöndeki gazı keser |
| Olmazsa | Araç boşluğu görmez; kamera ve park sensörleri de fark etmez |
| Yeri | Ön ve arka taşıyıcıda, yerden 3,4 cm; ikisi de 30° dışa bakar. 25° görüşünü yalnız alt panel ve arka tampon kesiyordu, oralara ağız açıldı |
| Bağlantı | Kartlarda dizili genişleme fişleri: ön `F_EK`, arka `R_EK`, uç 1–4 (GPIO 35 / 36). Yeni fiş gerekmez |
| Güç payı | Var: tepe 40 mA, fişin 5 V’undan (sürekli sınır 350 mA) |
| Fiyat | 2 × VL53L0X: [Motorobit 405,00 TL](https://www.motorobit.com/tof0200c-vl53l0x-2m-distance-sensor-module), stokta olmayabilir · [Robotistan 638,83 TL](https://robotistan.com/vl53l0x-time-of-flight-distance-sensor-carrier-with-voltage-regulator-200cm-max-pl2490) · [direnc.net 793,91 TL](https://www.direnc.net/gy-vl53l0xv2-lazer-mesafe-modulu) |
| **Öneri** | Evde merdiven ya da masa üstü varsa **ilk sürüşten önce tak**. Fişi ve pencereyi kart ve tampon basılmadan önce ekle |

- Yukarıdaki görseller ilk öneridir; geçerli yer modeldedir. Sensör daha alçakta olduğu için kenarı ≈ 1,5 cm geç görür: güvenli hız önde 0,35, arkada 0,18 m/sn’ye indi. Değerler `araclar/zifyr.json → dusme` içinde.
- Kart yazılımı yazıldı, gerçek sensörle denenmedi. `opsiyon.dusme` kapalı.
- Yalnız Hız 1’de ve park ederken korur. Hızlı giderken fren mesafesi yetmez.

### 6. Bağımsız nötr darbe üreteci

| | |
|---|---|
| Ne işe yarar | Ana kart donarsa ESC’ye “dur” darbesi yollar |
| Olmazsa | ESC sinyal kesilince kendisi durmuyorsa araç son gazla gider |
| Yeri | GÜÇ KARTI ile ESC arası, `J_ESCS` hattı |
| Güç payı | Birkaç mA (T) |
| Fiyat | bilinmiyor |
| **Öneri** | **Şimdi alma.** [İlk açılıştaki](ilk-acilis.md) sinyal kesme sınaması 0,6 saniyede durduruyorsa gerek yok. Geçemezse bu parça olmadan sürme. Acil durdurma düğmesi ayrı bir korumadır, bunun yerini tutmaz |

---

## Olursa iyi olur

### 7. Motor ve ESC sıcaklığı

![Motorun arka kapağında ve ESC’de sıcaklık sensörü, pilin yanında ikinci ölçüm modülü](blender/v3/previews/eksik/sicaklik_akim.jpg)

| | |
|---|---|
| Ne işe yarar | Motor 80, ESC 70 °C’de gücü kısar |
| Olmazsa | Ekranda “Ölçülmüyor” yazar, güç kısılmaz. **Alt ön bölmeyi takma:** fan bozulursa motor ve ESC hızla ısınır ([havalandirma.md](havalandirma.md) § 9) |
| Yeri | Halkalı uç motorun arka kapak vidasına ve ESC’nin üstüne. Ölçüm modülü katın sol şeridinde; hepsi modelde. Görselde modül eski yerinde, pilin yanında |
| Bağlantı | İkinci ADS1115, aynı I2C hattı, adres 0x49. A0 motor, A1 ESC; her birine 3,3 V’a 10 kΩ. ANA KART’ın `X6` fan fişinde dört uç boş (3,3 V, GND, SDA, SCL): kart değişmeden oraya takılır, modül üst katta kalır ([adımlar](koruma.md#parça-ve-bağlantı)) |
| Güç payı | Var: 1 mA’in altında (T) |
| Fiyat | ADS1115 [126,53 TL](https://www.robotistan.com/ads1115-16-bit-4-kanal-adc) ya da [79,39 TL](https://www.direnc.net/ads1115-16-bit-i2c-4-kanal-modul), stok belirsiz · delikli uçlu 10 kΩ NTC [≈ 139 TL](https://www.cimri.com/ntc-sensor), 125 °C dayanımı doğrulanmadı |
| **Öneri** | **Al.** GÜÇ KARTI henüz basılmadığı için ikinci ADS1115’i ayrı modül yerine karta çizdirmek daha temiz. Pi ve ESP32 yazılımı hazır, yalnız benzetimde denendi ([koruma.md](koruma.md)) |

### 8. Direksiyon akımı

| | |
|---|---|
| Ne işe yarar | Teker sıkışınca servonun zorlandığını anlar |
| Olmazsa | Servo sıkışık kalır, ısınır, bozulabilir. Sigorta (4 A) yalnız kısa devrede atar |
| Yeri | GÜÇ KARTI, `J_STEER` fişinin 6 V hattı; ölçümü 7. maddedeki modül yapar |
| Bağlantı | 20 mΩ direnç + INA180A1 → ikinci ADS1115 A2. 2,35 A’de ≈ 0,94 V |
| Güç payı | Var: 0,26 mA |
| Fiyat | [INA180A1 ≈ 0,61–0,99 USD](https://www.digikey.com/en/products/detail/texas-instruments/INA180A1QDBVRQ1/10434701); direnç bilinmiyor |
| **Öneri** | GÜÇ KARTI basılmadan önce şemaya ekle; sonradan eklemek zordur. İlk hazır modüllü araçta atla |

### 9. Geniş açılı ön kamera

![Ön kameranın yerde görmediği alan](blender/v3/previews/eksik/kor_alan.jpg)

Kamera 84° × 54° görüyor (üreticinin 92° çapraz değerinden hesap). Burnun önünde **ortada 7, kenarda 17 cm** yer görünmüyor; araç genişliğinin tamamı ancak 17 cm ileride kadraja giriyor. Yanlar hiç görünmüyor.

| | |
|---|---|
| Ne işe yarar | Kaldırıma ya da duvara yanaşırken burnun köşelerini gösterir |
| Olmazsa | Son 17 cm’de ekrana değil park sensörüne güvenirsin; onun da yakın sınırı 6–24 cm (hesap) |
| Yeri | Bugünkü ön kameranın yeri |
| Güç payı | USB: Pi’nin 1,6 A sınırında bugünkü kameranın yerini alır, fark bilinmiyor |

| Seçenek | Ortada / kenarda görünmeyen | Bağlantı | Fiyat |
|---|---|---|---|
| Bugünkü OV4689, 92° | 7 / 17 cm | USB, `U1` | listede |
| [Waveshare OS05A20 (B), 175°](https://www.waveshare.com/product/os05a20-5mp-usb-camera-b.htm) | 4 / 4 cm | USB, aynı yuva; 25 × 24 mm | 45,99 USD |
| [Pi Camera 3 Wide, 120°](https://www.robotistan.com/raspberrypicameramodule3-sensorwideaf-en) | 6 / 12 cm | Pi’nin boş CSI girişi, `"camera": "csi"`; 40 cm’ye yakın şerit kablo | 1.672,52 TL; ilan “sensör” diyor, kart ve kablo dahil mi sor |

**Öneri: şimdilik değiştirme.** Kamera gelince görüşünü cetvelle ölç. Kenar gerçekten 17 cm çıkar ve park ederken rahatsız ederse OS05A20 (B) al. Görüntüsü balıkgözü gibi eğridir; işaret tanıma ayarı yeniden yapılır. Gövde kenarının görüntüye girip girmediği de geniş açıda denenmedi.

### Yan aynaların kameraları

| | |
|---|---|
| Ne işe yarar | Dönerken arkadan-yandan geleni gösterir; ortadaki ayna kuyruğun yanını görmez ([dikiz-ayna.md](dikiz-ayna.md#yan-aynalar)) |
| Olmazsa | Yan aynalar ve ayarı görünmez, ortadaki ayna eskisi gibi dönülen yana büyür. Sürüşü engellemez |
| Yeri | Solungacın üstünde, M-YAN taşıyıcısına bağlı küçük yuva; gövde panelinde elektrik yok, yalnız pencere |
| Bağlantı | USB yuvaları dolu, bu yüzden Pi’nin iki boş kamera girişi: sol CAM/DISP 0, sağ CAM/DISP 1 |
| Güç payı | İkisi ≈ 1,7 W (T), Pi’nin 4 A’lık 5 V hattından; USB’nin 1,6 A sınırına girmez |

| Parça | Adet | Birim | Toplam |
|---|---|---|---|
| [Raspberry Pi Camera 3 Wide, tam kart](https://www.robotistan.com/raspberry-pi-3-wide-camera) (102° × 67°, 25 × 24 × 12,4 mm) | 2 | 2.819,13 TL | 5.638,26 TL |
| [Pi 5 kamera kablosu, standart–mini, 500 mm](https://www.robotistan.com/raspberry-pi-kamera-kablosu-standard-mini-500mm) | 2 | 232,94 TL | 465,88 TL |
| M2 × 5 ve M2 × 10 vida, M2 insert, baskı parçası (yuva + kapak) | 4 + 4 + 8 + 4 | bilinmiyor | kuruşluk (T) |
| **Toplam** | | | **≈ 6.104 TL**, kargo hariç |

Fiyatlar 27 Aralık’ta KDV dahil okundu; ikisi de o gün stokta yoktu. Önceki ≈ 3.761 TL, adı [“Sensör”](https://www.robotistan.com/raspberrypicameramodule3-sensorwideaf-en) olan ilandandı. Raspberry Pi aynı adla [destek kartı olmayan bir parça](https://www.raspberrypi.com/news/available-now-from-15-raspberry-pi-camera-module-3-sensor-assemblies/) satıyor; ilan kartın dahil olduğunu yazmıyor. Satıcı “kart dahil, şerit kabloyla Pi’ye takılır” derse o da olur.

**Daha ucuzu:** [Waveshare RPi Camera (G), 160°](https://market.samm.com/raspberry-pi-camera-fish-eye-lens-g-en), 1.454,43 TL. Görüntüsü balıkgözü gibi eğridir, merceği iri; modeldeki yuvaya sığmaz. **Satın almadan önce:** picamera2’nin aynı süreçte iki kamerayı açması ve kamera adresleri gerçek kartta denenmedi. Önce birini al, `zifyr.py --check` görürse ikincisini.

### 10. USB bellek

![Pi 5’in dördüncü USB yuvasında bellek ve tablada saat pili](blender/v3/previews/eksik/pi_saat_bellek.jpg)

| | |
|---|---|
| Ne işe yarar | [Kara kutu](kara-kutu.md) kaydını SD karttan ayırır |
| Olmazsa | Kayıt SD karta gider. Çarpmada pil koparsa son saniyeler kaybolur |
| Yeri, bağlantı | Pi 5’in boş kalan son USB yuvası. 19 mm’den kısa gövde seç: yanından kablo geçiyor |
| Güç payı | Var, model seçilince tüketimine bak; Pi’nin USB toplamı 1,6 A |
| Fiyat | SanDisk Ultra Fit 64 GB, [596,82 TL’den başlıyor](https://www.epey.com/usb-bellek/sandisk-ultra-fit-sdcz430-064g-g46.html). Boyu 29,8 mm; bir kısmı yuvanın içinde kalır, dışarıda kalanı almadan ölç |
| **Öneri** | **Al:** kısa gövdeli, en az 32 GB (T). exFAT yap, adını **ZIFYR** koy; başka adlı belleğe yazılım dokunmaz |

### 11. Pi saat pili

| | |
|---|---|
| Ne işe yarar | Araç kapalıyken Pi’nin saatini korur |
| Olmazsa | Araç kendi ağını kurar, internet görmez. Telefon bağlanana kadar kayıtların tarihi yanlış ya da boş |
| Yeri, bağlantı | Pi 5’in iki pinli pil girişi (USB-C’nin yanı); pil tablada çift taraflı bantla |
| Güç payı | Var, yok denecek kadar az |
| Fiyat | [Resmî pil 227,25 TL + KDV = 272,71 TL](https://market.samm.com/en/raspberry-pi-5-rtc-battery) · [Waveshare 142,20 TL](https://www.motorobit.com/180mah-rtc-battery-raspberry-pi-5-compatible) |
| **Öneri** | **Al.** Ucuz, lehim istemez. Resmî pil şarj edilebilir, şarjı ayardan açılır; şarj edilmeyen pilde o ayarı açma |

### 12. Kart üstü tanı ışıkları

![ANA KART’ın sağ kenarında üç yeşil, bir sarı ve bir kırmızı tanı ışığı](blender/v3/previews/eksik/tani_isiklari.jpg)

Bilgisayar anakartındaki hata ışıkları ve Arduino’daki veri ışıkları gibi. **Şemalara ve kart yazılımına işlendi** (24 Aralık 2026); gerçek kartta denenmedi.

| Işık | Renk | ANA KART | ZONE_F ve ZONE_R |
|---|---|---|---|
| 12 V, 5 V, 3,3 V | yeşil | O hat var; sönükse sorun beslemede | aynı |
| Veri | sarı | CAN hattında trafik var | Karta mesaj geldikçe kırpar |
| Arıza | kırmızı | Beyin durdu (bekçi yongası yakar) | Yanıp sönme sayısı arızanın türünü söyler (1–5) |
| Sigorta attı | kırmızı | F5, F6, F7, F8, F10’un yanında birer tane | yok |

| | |
|---|---|
| Olmazsa | Arızada multimetreyle hat hat ararsın |
| Yeri | Kart üstünde; kaput kapalıyken görünmez, dış görünüş değişmez |
| Bağlantı | ANA KART’ta boş pin olmadığından ışıkları yalnız donanım sürer. ZONE_F ve ZONE_R: GPIO 42 veri, 47 arıza |
| Güç payı | Var: ışık başına 0,5–1,5 mA, ana karttaki sarı yanarken 4,6 mA (T). Hepsi ana anahtardan sonra: kapalı aracın pilini tüketmez |
| Fiyat | 0603 LED ve direnç; bilinmiyor, parça numarası seçilmedi |

- Sayıların anlamı: [bölge kartları](elektrik/bolge-kartlari-sema.md#tanı-ışıkları). Devre: [ana kart](elektrik/ana-kart-sema.md#tanı-ışıkları).
- GÜÇ KARTI’na ışık konmadı: kartın yolları çizilmiş durumda, 12 V’u ANA KART’taki yeşil ışık zaten gösteriyor. Ana sigorta (60 A) atarsa bütün ışıklar söner.
- Pi 5’in kendi güç ve etkinlik ışığı var.

---

## Sipariş listesinde olmayan küçük şeyler

Belgelerde ya da modelde geçiyor, [alışveriş listesinde](alisveris-listesi.md) yok:

| Parça | Nerede gerekir | Miktar | Fiyat | Öneri |
|---|---|---|---|---|
| XT60 → 4 mm muz fişli şarj kablosu | iMAX B6AC ile pil arası | 1 | [137,61 TL](https://www.direnc.net/lipo-battery-connectors) | Şarj aletinin kutusundan ne çıktığı ilanda yazmıyor. Önce sor |
| M5 halkalı kablo ucu, 4–6 mm² | 60 A sigorta kutusu | 6 | bilinmiyor | **Al.** Kutunun vida çapını önce ölç |
| Kablo ucu sıkma pensesi | Halkalı uçlar | 1 | bilinmiyor | **Al ya da ödünç bul**; penseyle ezilen uç ısınır |
| M3 × 5,75 pirinç somun | İskelet ve paneller | listede 30 | 10’lu 73,50 TL | Modelde 100 M3 vida var. Hepsi somuna girmez, ama 30 az görünüyor; iskelet basılmadan say |
| M3 × 6 / 8 / 10 / 20 vida | Gövde ve iskelet | 19 / 73 / 8 / 4 | sette | 415’lik setin boyları ilanda belirsiz. **73 adet M3 × 8** var mı bak |
| M2 vida: 4, 5, 6, 8, 10, 12 mm | Kamera, taşıyıcılar | 2 / 7 / 17 / 2 / 2 / 4 | bilinmiyor | Boy karışık set al |
| M2,5 × 6 vida | Pi ve kartlar | 18 | bilinmiyor | Aynı sette olsun |
| Orta güçte vida sabitleyici | Şasi ve motor vidaları | 10 ml | [Loctite 243, 600–837 TL](https://www.cimri.com/loctite-243) | **Al.** Plastiğe değdirme, çatlatır |
| 17 mm teker anahtarı | Teker somunları | 1 | yurt dışında ≈ 6 USD; TL bilinmiyor | Şasi kutusundan çıkmazsa al |
| Alyan ve küçük tornavida seti | Her şey | 1 | bilinmiyor | Evde yoksa al |
| TPU 95A filament | Yumuşak tampon, paçalık, contalar | 1 makara | [751,67 TL](https://robotistan.com/porima-3d-175mm-tpu-98a-filament-black-en) | Gövde aşamasında al |
| Ø6 × 2 mm mıknatıs | Panel mandalları | modelden say | [bilinmiyor](https://www.motorobit.com/6x2mm-neodymium-strong-magnet) | Gövde aşamasında al |
| Karbon boru Ø6 × 4 mm | İskelet | 2 × 40 cm | [fiyatlar.md](fiyatlar.md) | Gövde aşamasında al |
| Akrilik kart verniği | Kartları neme karşı korur | 200 ml | yurt dışında ≈ 13–15 € / £; TL bilinmiyor | Bütün sınamalar bittikten sonra. Fişlere ve sensörlere sıkma |
| Conta 3 × 6 mm, filtre süngeri, dielektrik gres | Alt taban ve fişler | – | bilinmiyor | Islak zemine çıkmadan önce |
| Kablo bağı, cırt kemer, kapton bant | Kablo tutma | 1’er paket | bilinmiyor | İlk siparişe ekle |

Isıyla daralan makaron, yedek sigorta, pil kesesi, lehim takımı ve multimetre zaten planda.

---

## Gerek yok

| Parça | Neden |
|---|---|
| Yokuşta tutan fren ya da ESC | Seçili sensörsüz motor ve sürücü yokuşta tutamaz; 20°’de saniyede 14–35 cm kayar (hesap). Tutan sistem başka motor ve ESC demek. **Yokuşta park etme ya da takoz koy** |
| Yan lazer, LiDAR | USB ve pin yeri yok; 12 park sensörü çevreyi kapsıyor |
| Pusula | Motor ve kabloların mıknatıs alanı bozar; daha önce elendi |
| Ayrı siren | `ses` seçeneğinin yeri hazır (hoparlör ve sürücü). Araçtan ses istersen onu aç |
| İkinci uzaktan kapatma | Bağlantı kopunca yazılım durduruyor, üstüne acil durdurma düğmesi geliyor |
| Harici Wi-Fi anteni | Önce menzili ölç |
| Pi için yedek güç | Kara kutu ani kesilmeye göre yazıldı |
| Yedek motor, ESC ve Pi | Pahalı ve şasi kararı bekliyor. Küçük yedekler zaten kutuda |

---

## Yan bulgu

`pi/araclar/zifyr.json` park çizgileri için kamerayı 9,6 cm yükseklikte, 15° eğik ve 110° görüşlü sayıyor. Modelde arka kamera 8,5 cm yüksekte, yere paralel ve 84°. Bu hâliyle ekrandaki park çizgileri yanlış yere düşer. Donanım eksiği değil; kamera takılınca ölçülüp düzeltilmeli.

## Görselleri yeniden üretme

`blender/v3` içinde, `out/montaj_gercek.blend` hazırken:

```bash
Blender -b -t 4 out/montaj_gercek.blend -P tools/eksik_render.py -- hepsi 1500 64 /tmp/eksik && python3 tools/eksik_yazi.py /tmp/eksik previews/eksik
```
