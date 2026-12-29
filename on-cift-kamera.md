# Önde çift kamera (FPV) incelemesi

26 Aralık 2026. Aracı içinden bakar gibi sürmek (FPV) için öne iki kamera koymaya değer mi? Bu bir incelemedir: tasarım değişmedi, hiçbir şey alınmadı, gerçek araçta denenmedi. **(T)** tahmindir.

**28 Aralık 2026:** bu inceleme eski düzene göredir (iki USB, iki şerit kablolu kamera). Artık dört kamera da USB’dir ve [kamera modülüne](kamera-modulu.md) takılır; Pi’nin iki şerit girişi boştur. Öneri değişmedi: önde tek kamera.

## Öneri

**Önde çift kamera koyma. Tek ön kamerayla sür, önce gecikmeyi ölç.**

- Sürüşü asıl zorlaştıran derinlik eksikliği değil, geciken görüntüdür. İkinci kamera gecikmeyi azaltmaz, veriyi iki katına çıkarır.
- Beş ayrı kamera Pi’ye sığmaz. Yan aynalar iki kamera girişini, ön ve arka kamera iki USB yuvasını doldurur.
- Çift kamera bugünkü buruna sığmaz: kızılötesi tabancası ve iki park sensörü yolunda.
- Denemek istersen önce **yeni kamera almadan** telefonu gözlük kutusuna tak. Aynı görüntü iki göze gider; derinlik vermez, ama FPV’yi sevip sevmediğini gösterir.

Yan aynalarla birlikte seçim: **önde ve arkada bugünkü tek USB kameralar, yanlarda iki Camera Module 3 Wide.** Ek maliyet yalnız yan aynalar: ≈ 6.104 TL, kargo hariç.

## Seçenekler

| | Tek ön kamera, telefon ekranı | Tek kamera, telefon + gözlük kutusu | Tek kartta çift kamera (USB) | İki ayrı CSI kamera |
|---|---|---|---|---|
| Derinlik | yok | yok, iki göze aynı görüntü | var, göz aralığı 52 mm | var, en az 25 mm |
| Eşzamanlı kare | gerekmez | gerekmez | donanımda, aynı karede | yazılımla, 1 ms’nin altında |
| Yan aynalarla birlikte | evet | evet | evet, ön kameranın yerine | **hayır**, kamera girişleri dolu |
| Buruna sığar | evet | evet | **hayır**, burun yeniden çizilir | bugünkü pencere dar |
| Görüş | 84° | 84° | 65° | 102° (Wide) |
| Wi-Fi yükü | 5 Mbit/sn | 5 Mbit/sn | ≈ 18 Mbit/sn (T) | ≈ 11 Mbit/sn (T) |
| Çevreyi görmek | evet | **hayır**, yanında gözcü gerekir | gözlükle hayır | gözlükle hayır |
| Ek maliyet | 0 | ≈ 750–950 TL | ≈ 3.450 TL + gözlük, kargo ve gümrük hariç | ≈ 6.104 TL + gözlük |
| Karar | **öneri** | istersen dene | şimdilik hayır | hayır |

## Neden

**Göz aralığı ve ölçek.** İnsanda göz aralığı ≈ 63 mm. 1:8 araçta sürücünün gözleri ≈ 8 mm aralıklı olurdu.

- 8 mm: oda gerçek boy bir şehir gibi büyük görünür, ama 2 m’de derinlik neredeyse kaybolur. En küçük kamera kartı 25 mm olduğu için yan yana konamaz.
- 52 mm: derinlik güçlüdür, oda ve araç oyuncak boyunda hissedilir. Yakındaki şeyler gözü yorar: stereo fotoğrafçılıktaki 1/30 kuralına göre rahat en yakın uzaklık 1,6 m, evin içinde ise engeller çoğu zaman daha yakındır.

Bir piksellik kaymanın derinlik hatası (hesap: 65°, göz başına 1280 piksel):

| Göz aralığı | 0,5 m | 1 m | 2 m | 3 m |
|---|---|---|---|---|
| 8 mm | 3 cm | 12 cm | 50 cm | 112 cm |
| 25 mm | 1 cm | 4 cm | 16 cm | 36 cm |
| 52 mm | 0,5 cm | 2 cm | 8 cm | 17 cm |

**Eşzamanlı yakalama gerekir.** Araç dönerken iki göz ayrı anları görürse derinlik bozulur ve mide bulanır.

- Tek kartta çift kamera iki görüntüyü aynı karede verir: [Waveshare AR0144](https://www.waveshare.com/ar0144-stereo-usb-camera-a.htm), global obtüratör, 52 mm aralık, 65° × 43°, 1600 × 600’de (göz başına 800 × 600) saniyede 60 kare. Renkli olup olmadığı sayfada açık değil.
- İki ayrı Raspberry Pi kamerası yazılımla eşlenebilir; üretici [1 ms’nin altında](https://www.raspberrypi.com/documentation/accessories/high-quality-camera.html) diyor. Camera Module 3’te satır satır okuma nedeniyle dönüşte görüntü eğrilir (T).

**Yer.** Ön pencere 36 mm, AR0144 kartı 66 × 30 mm. Kartın yerinde kızılötesi tabancası (merkezden 23–38 mm) ve iki park sensörü (32 mm’den dışa) var. Sığdırmak için pencere ikiye katlanır, tabanca taşınır.

**Derinlik verisi.** Engel mesafesi çıkarılabilir, ama kazancı az: 12 park sensörü 1,5 m’ye kadar zaten ölçüyor, düz duvar ve cam gibi desensiz yüzeylerde kamera derinliği tutmaz. Eşleme Pi’de ek yük ister; ölçülmedi.

## Gecikme

**Bugünkü uçtan uca değer bilinmiyor.** Eldeki tek ölçüm benzetimdeki komut gidiş dönüşü (ortanca 0,9 ms); kamera, Wi-Fi ve ekran içinde değil.

| Parça | Tahmin (T) |
|---|---|
| Pozlama ve okuma, saniyede 24 kare | 25–50 ms |
| Kamera içi sıkıştırma ve USB | 10–40 ms |
| Pi ve Wi-Fi | 5–20 ms |
| Çözme ve ekran | 15–30 ms |
| **Toplam** | **55–140 ms** |

- Bir robot çözümlemesinde USB kameralı toplam [150–180 ms](https://discourse.openrobotics.org/t/where-does-latency-in-webrtc-video-streaming-come-from-an-analysis/54566) bulundu; ≈ 100 ms’si kamera ve USB. Tahminim iyimser olabilir.
- Uzaktan sürüş benzetiminde kararlılık [150 ile 225 ms arasında](https://arxiv.org/abs/2603.06850) çöküyor, parkuru bitirme %100’den %50’nin altına iniyor.
- **Benim sınırım: ortanca ≤ 100 ms iyi, ≤ 150 ms kabul, üstünde FPV kullanılmaz.** 11,5 km/sa hızda araç 100 ms’de 32 cm, 150 ms’de 48 cm yol alır.

**Nasıl ölçülür:** telefonda çalışan milisaniye sayacını aracın kamerasına göster, sayacı ve sürüş ekranını başka bir telefonla ağır çekimde birlikte çek. İki sayının farkı uçtan uca gecikmedir. 20 kareden ortancayı al.

**Azaltmanın sırası:** kameranın sıkıştırdığı kareyi olduğu gibi aktar (`usb_copy`), 60 kare/sn’lik kipe geç, pozlamayı kısalt. Üçü de yeni parça istemez; kamera 60 kareyi veriyorsa.

## İzleme

| | Artısı | Eksisi | Fiyat |
|---|---|---|---|
| Telefon ekranı | çevreyi ve aracı görürsün, STOP elinin altında | içine alma hissi az | 0 |
| Telefon + gözlük kutusu | ucuz, uygulamaya yalnız ikiye bölünmüş ekran eklenir | ekrandaki düğmelere basılmaz: gerçek kumanda ve ayrı STOP gerekir | [749–949 TL](https://www.epey.com/sanal-gerceklik/vr-box-vr-01.html), arama özeti |
| Hazır gözlük (Meta Quest 3S) | daha rahat, kendi ekranı | ayrı uygulama ya da web sayfası ister; pahalı | [22.398,75 TL’den](https://www.cimri.com/sanal-gerceklik-gozlugu/en-ucuz-oculus-meta-quest-3s-128-gb-sanal-gerceklik-gozlugu-fiyatlari,2444256740) |

Kamera sabit olduğu için başını çevirince görüntü dönmez; bu, gözlükte mide bulantısını artırır. **Gözlükle sürerken çevreyi görmezsin:** yalnız kapalı alanda, düşük hızda, STOP’u tutan ikinci bir kişiyle.

## Bütün kameraların bütçesi

Bugün önerilen dört kamera:

| Kamera | Bağlantı | Akış | Piksel/sn | Wi-Fi | İşlemci (Mac’te, tek çekirdek) | Güç (T) |
|---|---|---|---|---|---|---|
| Ön, OV4689 | USB | 640 × 480, 24 kare | 7,4 M | 4,6 Mbit/sn | %1,6 | 1,25 W |
| Arka, aynı model | USB | 640 × 480, 20 kare | 6,1 M | 3,8 Mbit/sn | %1,3 | 1,25 W |
| Sol, Camera Module 3 Wide | CAM/DISP 0 | 480 × 270, 15 kare | 1,9 M | 1,6 Mbit/sn | %0,4 | 0,85 W |
| Sağ, aynı model | CAM/DISP 1 | 480 × 270, 15 kare | 1,9 M | 1,6 Mbit/sn | %0,4 | 0,85 W |
| **Toplam, hepsi açık** | 2 USB + 2 CSI | | **17,3 M** | **≈ 12 Mbit/sn** | **%3,7** | **≈ 4,2 W** |

- İşlemci sütunu bu Mac’te ölçülen kare başı kodlama ve çözme süresinden hesaplandı. Pi 5 daha yavaştır; oradaki yük **ölçülmedi**. İşaret ve nesne tanıma bu tabloda yok.
- Olağan sürüşte yan kameralar kapalıdır, dönüşte biri açılır.
- Pi’nin 5 V hattı 4 A (20 W) hedefler. USB kameralar 1,6 A’lık ortak USB sınırında ≈ 0,5 A tutar; yan kameralar bu sınıra girmez.

Beşinci akış eklenirse:

| Birleşim | Bağlantı | Sonuç |
|---|---|---|
| İki ayrı ön + arka + iki yan | 4 CSI ya da 3 USB + 2 CSI | **Sığmaz.** Pi’de 2 kamera girişi var; öbür iki USB yuvası ANA KART ve USB bellekte |
| İki CSI ön + USB arka, yan ayna yok | 2 CSI + 1 USB | Çalışır, yan aynalardan vazgeçilir |
| **Tek kartta çift ön (USB) + arka + iki yan** | 2 USB + 2 CSI | Bağlantı sığar: ön kameranın yuvasını kullanır. Wi-Fi ≈ 25 Mbit/sn (T), burun yeniden çizilir |
| Beslemeli USB çoklayıcı | +1 yuva | Yer, güç ve titreşim sorunu; önermiyorum |

## Ne zaman yeniden bakılır

1. Araç yürür, gecikme yukarıdaki yolla ölçülür ve ortanca 100 ms’nin altındadır.
2. Gözlük kutusunda tek kamerayla FPV denenmiş ve sevilmiştir.
3. Derinlik eksikliği gerçekten rahatsız ediyordur.

Üçü de tutarsa seçim: ön kameranın yerine **Waveshare AR0144, 66,99 USD** (≈ 3.450 TL, kargo ve gümrük hariç) ve onun için yeni burun. Önce kartın renkli olduğunu satıcı sayfasından doğrula.

Fiyatlar 26 Aralık 2026’da görüldü; dolar 51,47 TL alındı. Yan aynalar: [dikiz-ayna.md](dikiz-ayna.md#yan-aynalar), parçalar: [eksik-donanim.md](eksik-donanim.md#yan-aynaların-kameraları).
