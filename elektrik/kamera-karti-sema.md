# Kamera kartı

Dört kameranın hepsi USB ve hepsi bu karta takılır. Kart Pi 5’in hemen önündedir; Pi’ye tek fişten, içinde iki USB hattı olan kısa bir kablo gider. ANA KART’tan yalnız 12 V alır, görüntü ANA KART’a uğramaz.

**Durum (28 Aralık 2026):** devre yazıldı, kart yerleştirildi, yolları çizildi; KiCad denetimi 0 hata, 0 uyarı. **Hiçbir şey sipariş edilmedi, üretilmedi, ölçülmedi.**

**Bu kart olağan kurulumdan çıktı (`kablo_sade`):** yerine kat altında küçük Linux modülü, fiş ve besleme kartı ile yuva kartı gelir ([kablo düzeni](../blender/v3/kablo-duzeni.md), [kamera modülü](../kamera-modulu.md)). O kartlar [çizildi](kam-kartlari-sema.md), üretilmedi; modül de masada denenmedi; bu sayfa ve çizim, modül tutmazsa geri dönülecek yedektir.

![Kamera kartı, üstten](kamera/kicad/kamera_kart.png)

Resimde sol alttaki 15’li fişin yalnız bacak yerleri görünür: KiCad kütüphanesinde gövdesinin 3D modeli yok.

| | |
|---|---|
| Ölçü | 53 × 29 mm, 4 kat, 1,6 mm; dış bakır 1 oz, iç 0,5 oz |
| Yer | Katın üstünde, Pi’nin önünde; 5 mm ara parça, 4 × M2 |
| Giriş | ANA KART’taki `K_PI` soketi (12 V, F8 5 A). ANA KART değişmez |
| Kameralara | 5,19 V (en çok 5,33 V), kamera başına en çok 0,5 A |
| Fişler | ön, sağ ve sol kamera tek 15’li fişte; arka kamera 5’li fişte; Pi 10’lu fişte; 12 V 2’li fişte |
| Pi’ye | tek fişte iki USB 2.0 hattı; Pi’den akım çekilmez |
| Yerine geçtiği | iki doğrudan USB kablosu ve iki yan kameranın şerit kablosu |

Dosyalar: devre [`kamera/kamera_devre.py`](kamera/kamera_devre.py), parça listesi [`kamera/kamera_devre.csv`](kamera/kamera_devre.csv), kart [`kamera/kicad/kamera.kicad_pcb`](kamera/kicad/kamera.kicad_pcb).

## 1. Neden böyle

- **Tek tür kamera.** Şerit kablo (CSI) araç içinde uzun gidemez, kilidi zayıftır ve kırılır. USB yuvarlak kabloyla gider, dört kameranın uç sırası aynıdır.
- **Ön kamera ayrı hatta.** Kamera ekranından sürerken ön görüntüye bakılır, takip ve işaret tanıma da onu kullanır. O kamera karttan düz geçer ve Pi’de kendi USB portuna gider; öbür üçü onu yavaşlatamaz.
- **Kamera beslemesi kartta.** Pi’nin USB portları toplam 1,6 A verir. Dört kamera bunun hepsini isteyebilirdi.
- **Takılan kamera yazılımdan kapatılıp açılabilir.** Her kameranın akım sınırlı anahtarı var. Arka, sağ ya da sol kamerada kısa devre öbürlerini kapatmaz (hesap: tepe 3,9 A, düşürücünün sınırı en az 4,25 A). **Ön kamera ayrı:** onun anahtarı 2,7 A’e kadar verebilir; en kötü parçalarla kısa devresi kartı kapatıp açtırabilir, dört görüntü de gider. Sonucu [aşağıda](#ortak-fiş-çıkarsa). Ön anahtarın arıza ucu bağlı değildir, Pi ön kameranın kesildiğini görüntüden anlar.

## 2. Fişler

Bilgisayar kasasındaki güç kablosu gibi: bir uçta tek fiş, öbür uçta kollar. Fişlerin hepsi dik ve kilitlidir.

| Kartta | Fiş | Kart yazısı | Kablolar |
|---|---|---|---|
| `J_KAM` | JST GH 15’li, BM15B-GHS-TBT | ÖN+YAN | `K_SOL`, `K_SAG`, `K_ON` |
| `J_ARKA` | JST GH 5’li | ARKA | `K_ARKA` |
| `J_PI` | JST GH 10’lu, BM10B-GHS-TBT | PI | `K_USB1`, `K_USB2` |
| `J_GUC` | Micro-Fit 2’li | 12V | `K_PI` |

15’li ve 10’lu fişin karşısı GHR-15V-S ve GHR-10V-S. Parça adları ve ayak izi KiCad kütüphanesindendir; fiyatı ve stoğu bakılmadı (T).

**Kamera ucu**, dört kamerada aynı: 1 ekran (GND), 2 GND, 3 D+, 4 D−, 5 5 V. `J_KAM` üzerinde her kamera art arda beş göz alır:

| `J_KAM` gözü | Kamera |
|---|---|
| 1–5 | sol |
| 6–10 | sağ |
| 11–15 | ön |

**`J_PI`:**

| Göz | Hat | Kablo |
|---|---|---|
| 1, 2 | ön kamera D−, D+ | `K_USB1` |
| 3, 6 | GND | `K_USB1` |
| 4, 5 | çoklayıcı D+, D− | `K_USB2` |
| 7, 9 | GND | `K_USB2` |
| 8 | 5 V, ön kameranın portundan | `K_USB1` |
| 10 | 5 V, öbür porttan | `K_USB2` |

Bu sıra, USB yollarının kartta birbirini kesmemesi için seçildi. İki 5 V kartı beslemez, yalnız “Pi açık” bilgisidir.

15’li, 10’lu ve 5’li fişler birbirine girmez. Yanlışlık artık fişi takarken değil, **kabloyu yaparken** olur: bir tel yanlış göze girerse başka kameranın 5 V’una ya da toprağa denk gelebilir. Bu yüzden kablo takılmadan önce [elle denetim listesiyle](../kablo-testi/elle-denetim.html) ölçülür; komşu kabloların telleri de listededir. Test kutusunda bu fişlerin karşılığı yoktur.

### Ortak fiş çıkarsa

`J_KAM` çıkarsa ön, sağ ve sol görüntü birlikte gider; arka kalır. `J_PI` çıkarsa dördü de gider. Araç yazılımının yaptığı:

- **Kamera ekranından sürülüyorsa** görüntü 0,5 saniye gelmeyince gaz kesilir. Fren ve direksiyon çalışır. Araç kendiliğinden fren yapmaz, yavaşlayarak durur.
- **Ön kamerayla kendi giden kipler** (takip, çizgi) kapanır.
- **Araca bakarak sürülüyorsa araç durmaz.** Otomatik fren ön mesafe sensörleriyle çalışır, kameradan etkilenmez.

Bu davranış yazılımda var, gerçek araçta denenmedi. Fiş kilitlidir; kablo demeti fişten hemen sonra tutucuya bağlanır ki çekme fişe binmesin.

### Sık sorulanlar

**Kameralar gücü nereden alıyor?** Bu karttan. Kart 12 V’u 5 V’a indirir ve her kameraya kendi anahtarından verir. Pi kameralara akım vermez.

**Pi’ye tek kablo mu gidiyor?** Kart ucunda evet: tek fiş, tek demet. İçinde iki veri çifti var ve Pi ucunda iki USB fişine ayrılır. Neden iki: ön görüntü sürüş görüntüsüdür ve kendi hattından gider. Arka, sağ ve sol öbür hattı paylaşır; dördü tek hatta olsaydı ön görüntü de sıkışabilirdi.

**Neden iki kart değil?** İkinci kart da 12 V beslemesi ve Pi kablosu ister: yaklaşık 25 cm fazla kablo (tahmin) ve iki fiş daha. Arka kameranın kablosu zaten ters yöne gider; ikinci kart onu kısaltmaz.

Kablo hazır USB kablosundan yapılır: Pi ucunda USB-A kalır (kilit braketli), kart ucuna GH gövde takılır; ortak fişte üç kameranın telleri aynı gövdeye girer. GH ucu küçüktür (26–30 AWG); kendi pensesi yoksa uçları hazır kablo alınır.

## 3. Devre

- **5 V:** [AP64350SP](https://www.diodes.com/assets/Datasheets/AP64350.pdf) (3,5 A), 5,6 µH, 3 × 22 µF, 500 kHz. Dört kamera 0,5 A çekerse 2,2 A; girişte 9,9 V’ta 1,24 A. Yonganın altı metaldir ve ısısını deliklerle iç toprak katlarına verir. İlk seçilen TPS54302 bu yükte aşırı ısınabiliyordu (en kötü hesapla 174 °C), stoğu da yoktu. Kart bu yüzden 5 mm genişledi.
- **Kararlılık:** 15 kΩ + 3,3 nF ve 47 pF, üreticinin formülünden. Çıkış kondansatörünün gerçek değeri (30–36 µF, T) ölçülmedi: ilk kartta ani yük denemesi yapılır.
- **Çoklayıcı:** USB2514B, 24 MHz. 4. portu kullanılmaz, kapalıdır. Eşi TI TUSB2514B aynı yere oturur; o takılırsa RBIAS 9,53 kΩ, VBUS bölücüsü 90,9 kΩ / 10 kΩ, süzgeç ≤ 2,2 µF olur.
- **Anahtarlar:** arka, sağ ve solda AP2171W (en çok 1,9 A), yalnız önde TPS2069D. Arka, sağ ve sol çoklayıcıdan, ön Pi’nin kendi portundan açılır. Bacakları aynıdır; ön kablo 42 cm olduğu için direnci düşük olan seçildi ([106 mΩ](https://www.ti.com/lit/gpn/TPS2069D), öbürü [140 mΩ](https://www.diodes.com/assets/Datasheets/AP2161_71.pdf), ikisi de 85 °C’de en çok).
- **Anahtar girişleri:** her anahtarın 5. bacağının 1,4–1,6 mm yakınında 1 µF. Kısa devre kesilirken 5 V’un sıçramasını yutar.
- **Sıfırlama:** 3,3 V düşünce D7 (BAT54) sıfırlama hattını da düşürür; kısa kesintiden sonra çoklayıcı yeniden başlar.
- **Süzgeçler:** çoklayıcının iki iç besleme ucunda 100 nF; [üretici](https://ww1.microchip.com/downloads/en/DeviceDoc/00001692C.pdf) daha büyüğünü istemiyor.
- **Koruma:** her kamera fişinde USBLC6-2SC6, 12 V’ta SMBJ18A, 5 V’ta SMBJ5.0A.
- **Kamera 5 V yolları:** ön, sağ ve solunki geniş bakır alandan gider. Dört kamera 0,5 A çekerken karttaki düşüm en çok 9 mV (hesap).
- **USB yolları:** beş çift de üst katta, deliksiz, altında kesintisiz toprak. 0,30 mm yol, 0,20 mm ara: hesapla 88 Ω (hedef 90 Ω ± % 15). Bir çiftin iki hattı en çok 1,5 mm farklı; üreticinin önerisi 1,27 mm, fark ≈ 10 ps ve bit süresi 2.083 ps olduğundan önemsiz sayıldı.

| Hesap | Kamera başına 0,25 A (beklenen, T) | Kamera başına 0,5 A (en kötü) |
|---|---|---|
| Toplam 5 V akımı | 1,17 A | 2,17 A |
| Düşürücünün kaybı | 0,53 W | 0,98 W |
| Yonga sıcaklığı, 45 °C havada | 68–79 °C | 86–106 °C |
| 40 cm kablonun ucunda en az | 4,97 V | 4,89 V |

Yonganın sınırı 125 °C; en kötü hesapta 19 °C pay kalıyor. Aralığın üst ucu, üreticinin ısı direncinin 1,5 katıyla hesaplandı. Kart üretilince kızılötesiyle ölçülür.

## 4. Üretimden önce

**Bu bölüm yalnız yedek karta dönülürse gerekir.** Olağan kurulumda çoklayıcı yoktur; önce [modülün masa denemesi](../kamera-modulu.md#masada-denenecekler) yapılır, çoklayıcı satın alınmaz.

1. **Üç kamera aynı anda açılamayabilir; bu kartın en büyük belirsizliğidir.** Arka, sağ ve sol tek USB 2.0 hattını paylaşır. Kamera, küçük görüntü verirken bile hattın büyük kısmını kendine ayırabilir; o zaman ikinci kamera hiç açılmaz ([örnek ölçüm](https://www.thegoodpenguin.co.uk/blog/multiple-uvc-cameras-on-linux/)). Aşağıdaki masa denemesi yapılmadan kart sipariş edilmez.
2. **Yan kamera seçildi, alınmadı:** InnoMaker [U20CAM-1080P](https://www.inno-maker.com/product/u20cam-1080p/), 18,69 USD, yatay 102–106°, 32 × 32 mm. Akımı ve fişi üreticinin sayfasında yazmıyor. Yedeği Arducam UB0234.
3. USB 2.0’ın eski üst sınırı 5,25 V’tur; kart boşta en çok 5,33 V verebilir. Kameranın 5,5 V’a dayandığı üreticiden ya da ölçümle doğrulanır.
4. Kristalin markası sipariş günü seçilir; bütün stoklar yeniden bakılır.
5. Üretici 90 Ω için yol enini kendi katman dizilimine göre yeniden hesaplar.

### Masa denemesi: üç kamera, bir çoklayıcı

Gereken: arka kamera, iki yan kamera, dışarıdan beslenen dört portlu bir USB 2.0 çoklayıcı, Pi 5.

1. Üç kamerayı çoklayıcıya, çoklayıcıyı Pi’nin bir USB 2.0 portuna tak. `lsusb -t` üçünü de aynı hatta göstermeli.
2. Her kamerada `v4l2-ctl -d /dev/videoN --list-formats-ext`: 640 × 480 ya da daha küçük MJPEG var mı?
3. Üçünü birden 15 kare/sn aç, 10 dakika çalıştır. “No space left on device” yazarsa hat dolmuştur.
4. Çoklayıcının 5 V telinde akımı ölç: kamera başına 0,5 A’i geçmemeli.

| Sonuç | Yapılacak |
|---|---|
| Üçü de akıyor | Kart olduğu gibi sipariş edilir |
| İkisi akıyor | Kart yine olur: araç yazılımı yan aynaları sırayla gösterir, park kamerası hep önceliklidir |
| Yalnız biri akıyor | Sipariş verilmez; başka kamera denenir ya da kart iki USB hattına bölünecek biçimde değişir |
