# Alışveriş listesi

23 Aralık 2026 web taraması. Fiyat ve stok o gün görülen değerdir; sipariş öncesi yeniden bak. TL fiyatlar KDV dahil, USD / EUR fiyatlarda **kargo, gümrük ve KDV yok**. Çevrim: 1 USD = 51,47 TL (22 Aralık TCMB satış). Hiçbir parça henüz alınmadı ve ölçülmedi.

Sıra önemlidir: 1. sepet denenmeden 2 ve 3. sepetteki elektronik alınmaz.

## 1. sepet: masa denemesi (≈ 100 USD + kargo)

Neyi öğretir: kart yazılımı gerçek ESP32’de çalışıyor mu, park sensörü kaç cm’den görüyor, düşürücü yükü taşıyor mu, kamera füme camın arkasında yeterli mi.

| Parça | Adet | Fiyat | Not |
|---|---|---|---|
| [ESP32-S3 N8R2 kart (Direnc)](https://www.direnc.net/esp32-s3-n8r2-wifi-bluetooth-board) | 2 | 1.304,10 TL | N8R8 / N16R8 alma: GPIO 35 / 36 dolu. Pin dizilimi DevKitC-1 ile karşılaştırılmalı |
| [SN65HVD230 CAN modülü](https://www.akakce.com/elektronik-devre-elemani/en-ucuz-sn65hvd230-can-modulu-fiyati,2044561284.html) | 2 | ≈ 386–524 TL | İki kartlık denemede iki uçta da 120 Ω kalır. Stok sepette doğrulanmalı |
| [PUI UTR-1440K-TT-R dönüştürücü](https://www.newark.com/pui-audio/utr-1440k-tt-r/ultrasonic-transmitter-receiver/dp/03AM0016) | 2 | 18,74 USD | Stok 28 |
| [TUSS4470 sürücü](https://www.digikey.com/en/products/detail/texas-instruments/TUSS4470TRTJR/11502045) + QFN-20 çevirici kart | 2 | ≈ 7,24 USD + çevirici | Çeviricinin fiyatı aranmadı. 18 Vpp için ≥ 10 V ayarlı kaynak gerekir |
| [WG-1224S0510P düşürücü](https://www.motorobit.com/wg-1224s0510p-dc-dc-12-24vden-5v-10a-voltaj-dusurucu-modul) | 1 | 648,90 TL | Yalnız deneme: sayfada hem 10 A hem 25 W yazıyor, ikisi çelişiyor |
| [Waveshare COB LED, 5 V, 160/m, 1 m](https://www.waveshare.com/product/rgb-27-5v-160d.htm) | 1 | 6,99 USD | 2,7 mm geniş, 12,5 mm’de bir kesilir |
| [Waveshare OV4689 USB kamera (A)](https://www.waveshare.com/ov4689-4mp-usb-camera-a.htm) | 1 | 17,99 USD | Önce tek kamera: ön ve arka yerde denenir |

## 2. sepet: yürüyen aksam

Elektronik denemeden bağımsızdır, istenirse hemen alınabilir.

| Parça | Fiyat | Stok | Not |
|---|---|---|---|
| [Hobao HB-GTSE şasi](https://nitrohobbies.com/hb-gtse) | 319,99 USD | 4 | Aks aralığı 328 mm (modelde 329). Türkiye’de satıcı bulunamadı |
| [Hobbywing QuicRun 8BL150 G2 + 4274SL 2000 kV](https://www.towerhobbies.com/product/quicrun-combo-8bl150-g2-with-4274sl---2000kv-g2/HWI38030401.html) | 149,99 USD | var | Avrupa: [Lindinger 129,90 EUR](https://www.lindinger.at/en/CARS-BOATS/CAR-TRUCK-POWERPLANTS/Motor-Combos/HOBBYWING-QuicRun-Combo-WP8BL150-G2-4274SL-2000kV-G2-Sensorless/9812712). Tel uçları çıplak gelir, XT60 lehimlenir. Açma düğmesi elektronik: kart basacak |
| 13 dişli pinyon, 5 mm delik (Hobao 89327) | ≈ 8,99 USD | bilinmiyor | **Şart**, aşağıdaki hız uyarısı |
| [DS3225 servo, 180°](https://www.motorobit.com/ds3225-25kg-waterproof-digital-servo-motor) | 1.449 TL | var | 40,5 mm yüksek (modelde 38). Kartta 5,4 V ile beslenir, kendi fişi yeter |
| [Profuse 3S 5400 mAh 60C](https://www.motorobit.com/111v-3s-5400mah-60c-lipo-batarya-kutulu) | 4.176,90 TL | 9 | 138 × 47 × 35 mm, sığıyor. Satıcıya sor: denge fişi JST-XH mi, kasa sert mi |
| [iMAX B6AC şarj cihazı](https://www.motorobit.com/imax-b6ac-dahili-adaptorlu-lixx-nixx-pb-sarj-aleti) | 2.835 TL | 10+ | Elinde denge şarj cihazı varsa alma |

> **Hız uyarısı.** `pi/config.json` en yüksek hızı 8 m/sn (29 km/sa) sayar. Kitin 18 dişli pinyonuyla hesap ≈ 47 km/sa (yüksüz, 43/13 diferansiyel varsayımıyla). Asistan o durumda fren mesafesini kısa hesaplar. 13 dişle ≈ 29 km/sa’e iner. İlk sürüşten önce gerçek hız ölçülüp `v_full_mps`’e yazılmalı. ESC “ileri / geri, frenli” kipe alınır, `esc_brake_mps2` ölçülür.

## 3. sepet: masa denemesinden sonra

| Parça | Adet | Fiyat | Ne zaman |
|---|---|---|---|
| UTR-1440K-TT-R + TUSS4470 | 10’ar | ≈ 12,3 USD / çift | Sönüm, yakın mesafe ve 150 cm menzil ölçülünce |
| İkinci kamera | 1 | 17,99 USD | İlk kameranın açısı ve gece görüşü onaylanınca |
| [GPS GY-GPSV3](https://www.robotistan.com/ublox-gy-gpsv3-neo-8m-m8n-antenli-gps-modulu) | 1 | 772,30 TL | Yonganın gerçek M8N olduğu doğrulanmadı |
| [GY-521 (MPU-6050)](https://www.robotistan.com/mpu6050-6-eksen-ivme-ve-gyro-sensoru-6-dof-3-axis-accelerometer-and-gyros) | 1 | 211,88 TL | |
| [Hall A1126LLHLX-T](https://www.direnc.net/a1126llhlx-t-hall-effect-sensoru) | 1 | 65,36 TL | Küçük SMD, taşıyıcı kart ister. US1881 mandallı, A3144 4,5 V ister: alma |
| [Fan Sunon MF50151V1-1000U-G99](https://www.digikey.com/en/products/detail/sunon-fans/MF50151V1-1000U-G99/7927788) | 1 | 8,52 USD | A99 iki tellidir, devir ölçmez |
| COB LED, ikinci metre | 1 | 6,99 USD | Kesim boyları yeniden bölününce |
| Manyetik fiş [Adafruit 5470](https://www.adafruit.com/product/5470), 9 pim | 1 çift | 10,95 USD | Denemek için alınabilir. Yazılı anma 12 V, pil 12,6 V: üretici onayı yok. İlk şarjlar 2 A |
| 5 V düşürücü | 3 | **seçilmedi** | 1. sepetteki deneme sonucuna göre |
| X0 fişi: Molex [15-24-7240](https://www.molex.com/en-us/products/part-detail/15247240) + [15-24-6242](https://www.molex.com/en-us/products/part-detail/15246242) | 1 çift | ≈ 514 TL (Mouser) | Numune olarak alınabilir. Takılı kart arası 15,5 mm (Molex çizimi). İkisi de kalay; altınla karıştırma |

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

- Yurt dışı satıcıların Türkiye’ye gönderimi, kargo ve gümrük tutarı. En büyük belirsizlik şasidedir.
- Şasinin iz genişliği: satıcı sayfaları çelişkili (265 / 210 ile iki uçta ≈ 265); kit gelince ölçülür.
- Sensörün silikon yüzükteki sönümü, Ø15 mm sürücü kartının yerleşimi.
- Trendyol, Hepsiburada ve n11 taranamadı; Samm ve Özdisan sonuç vermedi.
