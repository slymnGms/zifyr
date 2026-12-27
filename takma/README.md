# Takma seti: beyni hazır araca bağlamak

İki seçenek var. Kamera ayağı ve bağlama yarıkları ikisinde ortak.

| | Kablolu set | [Beyin kartlı kutu](#beyin-kartlı-kutu) |
|---|---|---|
| Ne zaman | ilk denemeler; özel kart gerekmez | denemeden sonra, kart üretilince |
| Ölçü (araca bağlanan hâli) | 172 × 97 × 36 mm | 78 × 91 × 40 mm (kulaklarla en 103) |
| Hacim | 606 cm³ | **284 cm³, %53 küçük** |
| Araçtaki alan | 167 cm² | 94 cm² (kulaklar dahil) |
| Kutunun içindeki kablo | 2: Pi–ESP32 USB, düşürücü–Pi USB-C | **0** |
| Bu kabloların ucu | 3 USB fişi, 4 vidalı klemens | 40 pinli başlık |
| Araç kabloları | tek tek iğnelere ve klemenslere | 5 fiş, tek kenarda; üçü kilitli |
| Basılan parça (kamera hariç) | 6 | 3, ≈ 61 cm³ |
| Montaj | 10 adım | 7 adım |
| Senin lehimin | yok | düşürücü, 40 pinli soket, 5 fiş; küçük parçalar dizgi servisinde |

Buradan sonrası **kablolu settir**.

Pi 5, bir ESP32 kartı ve 5 V düşürücü tek kutuda; kamera eğimi ayarlanan ayrı bir ayakta. Kutu tek bir şasiye göre çizilmedi: altındaki levha vida, kablo bağı, cırt bant ya da çift taraflı bantla bağlanır.

**Durum (2026-12-25):** çizildi, bilgisayarda sınandı. **Hiçbir parça basılmadı, gerçek kartla denenmedi.** (T) yazan ölçüler satıcıdan ya da parçadan doğrulanmadı.

![Set](onizleme/01_set.jpg)

| Kapak açık | Fişler | Kamera |
|---|---|---|
| ![](onizleme/02_kapak_acik.jpg) | ![](onizleme/03_fis_yani.jpg) | ![](onizleme/05_kamera.jpg) |

Kutu levhasıyla 172 × 97 × 36 mm’dir. Araçta bu yer yoksa düz bir yere tek başına, levhasız da bağlanır (147 × 97 × 32 mm).

## Basmadan önce ölç

| Ne | Çizimdeki | Uymazsa |
|---|---|---|
| ESP32 kartının eni | 25,4 ya da 28 mm | iki ayak takımı var, uyanı bas; başkaysa `olcu.py → ESP_EN` |
| ESP32 kartının boyu (USB kenarından karta, anten hariç) | 62,7 mm | arka ayak yarıkta ± 3 mm kayar |
| Düşürücü (HCW-P715) | 63 × 27 × 12 mm (T) | `olcu.py → DUS` |
| Kamera kartı ve delik aralığı | 25 × 25 mm, 21 mm | yalnız Waveshare OV4689 (A) için; başka kamerada `KAM` |
| Isı somununun dış çapı | delik M3 Ø 4,0, M2,5 Ø 3,4 mm | `olcu.py → SOMUN`; delik somundan 0,5–0,6 mm küçük olmalı |

Ölçü değişince iki komut (ikisi de birkaç saniye):

```bash
/Applications/Blender.app/Contents/MacOS/Blender -b -P takma.py
```

```bash
/Applications/Blender.app/Contents/MacOS/Blender -b -P test_takma.py
```

## Baskı

PETG, 0,4 mm uç, 0,2 mm katman, 240 / 80 °C (T). Dosyalar baskı yönünde durur, çevirme. Destek gerekmez (T); kapaktaki ESP32 penceresi 30 mm köprüdür.

| Dosya (`stl/`) | Adet | Duvar / doluluk | Renk |
|---|---|---|---|
| `kutu_alt` | 1 | 4 / %25 | mat siyah |
| `kutu_kapak` | 1 | 4 / %25 | mat siyah |
| `izgara` | 1 | 4 / %40 | mat siyah |
| `taban` | 1 | 5 / %50 | koyu gri |
| `esp_ayak_usb_25` + `esp_ayak_anten_25` **ya da** `_28` | 1 takım | 5 / %50 | koyu gri |
| `kamera_ayak`, `kamera_cerceve` | 1’er | 5 / %50 | mat siyah |
| `kamera_topuz` | 2 | 4 / %40 | kırmızı |

Toplam ≈ 172 cm³: bu dolulukta ≈ 150–180 g (T). PETG 60 °C’de yumuşar: kutuyu motorun ve ESC’nin üstüne koyma.

## Vida ve parça

| Parça | Adet | Nerede |
|---|---|---|
| M3 ısı somunu, 5 mm | 12 | kutu kuleleri (4 üst, 4 alt), ESP32 ayakları (2), kamera çerçevesi (2) |
| M2,5 ısı somunu, 4 mm | 4 | Pi ayakları |
| M3 × 25 havşa başlı | 4 | kapak |
| M3 × 8 havşa başlı | 4 | levha, alttan |
| M3 × 8 imbus | 2 | ESP32 ayakları |
| M2,5 × 6 imbus | 4 | Pi |
| M2 × 6 havşa başlı, plastik için | 3 | ızgara |
| M2 × 10, plastik için | 4 | kamera, arkadan |
| M3 × 16 imbus + yaylı rondela | 2 | kamera mili; başı topuza yapıştırılır |
| Kablo bağı 2,5 mm | 8 | düşürücü (2), kablo çıkışları (4), kamera (2) |

## Montaj sırası

1. Isı somunlarını 240 °C havyayla dik bas. Delik ağzıyla aynı hizada kalsın.
2. Levhayı kutunun altına **şimdi** vidala; sonra araçta vida başlarına ulaşamazsın. Levhasız kullanacaksan atla.
3. ESP32 ayaklarını gevşek vidala. Kartı takmadan tornavida buradan girer.
4. Kablo bağlarını düşürücü raylarının altından geçir. Düşürücüyü klemensleri kablo çıkışına bakacak biçimde koy, bağları sık. Bağ bobinin ve kondansatörün **üstünden geçmesin**.
5. Düşürücünün tellerini bağla, çıkışını Pi’ye takmadan ölç: 5,0–5,2 V. Artı ile eksiyi iki kez denetle.
6. ESP32’nin iğnelerine telleri tak, sonra kartı iki ayağın arasına bastır: tırnaklar kenarına oturur. Ayak vidalarını sıkmak için kartı bir kez çıkarıp tak.
7. Pi’yi (soğutucusu takılı) dört vidayla bağla.
8. Telleri çıkıştaki köprülere bağla: çekince yük bağa gelsin, klemense değil.
9. Izgarayı kapağın içinden üç vidayla tak, kapağı düz indir, dört vidayı sık.
10. Kamerayı çerçeveye önden değil **arkadan** tak, fişi alttaki boşluğa gelsin. Çerçeveyi ayağın kolları arasına koy, iki topuzu eğim ayarlanınca sık.

Çerçeve −20° (aşağı) ile +35° arasında ayağa değmez. Titreşimde eğim kayarsa topuzları daha çok sık; bu tutuş hesaplanmadı ve denenmedi.

## Kablolar

| Nereden | Nereye | Kablo |
|---|---|---|
| Pil ya da güç dağıtımı | düşürücü girişi (9–36 V) | 18 AWG, pile yakın **5 A sigorta** |
| Düşürücü 5 V çıkışı | Pi’nin USB-C’si, kutunun dışından | ucu açık USB-C güç kablosu, 18 AWG, en çok 25 cm |
| ESP32, “USB” yazılı giriş | Pi’nin USB-A girişi | kısa USB-C **veri** kablosu; besleme de buradan gelir |
| Kamera | Pi’nin USB-A girişi | kameranın kendi kablosu |
| ESP32 iğneleri | ESC ve servo sinyali | sinyal ve GND, [ilk açılış](../ilk-acilis.md) |
| ESP32 iğneleri | lamba sürücü devresi | [sade ışık çıkışı](../pi/bolge/sade-isik.md); lambayı doğrudan bağlama |

Servo ve lambalar bu düşürücüden beslenmez: Pi ile kart onu zaten %89 dolduruyor.

## Araca bağlama

- Kutunun yönü serbest. Pi’nin USB-A ucunda 40 mm, USB-C yanında 30 mm fiş payı bırak. Anten tarafını (kablo çıkışları) metal levhaya dayama.
- **M3:** levhadaki dört yarık, 16 mm ayar payı. **Cırt bant:** ortadaki iki yarık, 20 mm bant. **Kablo bağı:** aynı yarıklar. **Bant:** levhanın altı düz; tek başına banta güvenme, bir de bağ geçir.
- Kamera ayağı ayrı durur: yarık ve altı delik M3, iki yarık kablo bağı.
- Kutu su ve çamur geçirir. Islak zeminde kullanma. Izgara tozlanınca üç vidayla sökülür.
- Güç düğmesi ve durum ışığı küçük pencerede, microSD altındadır; kartı cımbızla çek. `BOOT` ve `RST`’ye kapaktaki yarıktan ince bir uçla basılır.

## Sınananlar

`test_takma.py` 1459 denetim yapar: ağlar kapalı, en ince yer ≥ 1,6 mm (ölçülen 1,65), en büyük parça 172 mm (tabla 220), hiçbir parça elektroniğe ya da takılı fişe girmiyor, kapak yukarıdan çarpmadan iniyor, vidalar delikten geçiyor, ızgaranın açık alanı 612 mm² (soğutucunun ağzı 346 mm²), kamera bütün eğimlerde boşta, STL dosyaları ölçülerle aynı.

**Sınanmayanlar:** baskı toleransı, tırnakların esnemesi, sıcaklık, titreşim, çarpma, ESP32 kopyasının ve düşürücünün gerçek ölçüsü.

---

# Beyin kartlı kutu

Pi 5, üstüne oturan [beyin kartı](../elektrik/beyin-karti-sema.md), ikisini saran küçük kutu. Kutunun içinde kablo yok.

**Durum (2026-12-25):** çizildi, bilgisayarda sınandı. **Kart üretilmedi, hiçbir parça basılmadı.**

![Beyin kartlı kutu](onizleme/07_beyin_set.jpg)

| Kapak açık | Parçalar | Pi’nin fişleri |
|---|---|---|
| ![](onizleme/08_beyin_kart_takili.jpg) | ![](onizleme/09_beyin_patlatma.jpg) | ![](onizleme/10_beyin_pi_yani.jpg) |

- **Araç fişleri tek kenarda.** Pencere aşağı açıktır: kapak, fişler takılıyken kalkar.
- **USB-C’nin penceresi bilerek yok.** Pi’nin gücü karttan gelir; iki besleme birden takılmasın.
- **RST** kapaktaki esneyen dildir. Yanındaki iki delikten dile yakın olanı BOOT (iğneyle), uzak olanı kırmızı `DURDU` ışığıdır.
- Hava kırmızı ızgaradan girer, karttaki Ø 25 mm delikten Pi’nin fanına iner, iki kartın arasından yanlara çıkar.

## Baskı

PETG, ayarlar yukarıdakiyle aynı. Dosyalar baskı yönünde durur.

| Dosya (`stl/`) | Adet | Duvar / doluluk | Renk |
|---|---|---|---|
| `beyin_alt` | 1 | 5 / %40 | koyu gri |
| `beyin_kapak` | 1 | 4 / %25 | mat siyah |
| `beyin_izgara` | 1 | 4 / %40 | kırmızı |

Kamera ayağı aynı: `kamera_ayak`, `kamera_cerceve`, 2 × `kamera_topuz`. Yarıklar aynı M3 ve aynı 64,6 mm aralık; iki kulak arası 161 yerine 92 mm. Kablolu setin deliklerine takılacaksa bir yanın deliği yeniden açılır.

## Vida ve parça

| Parça | Adet | Nerede |
|---|---|---|
| M2,5 ısı somunu, 4 mm | 4 | alt gövde |
| M2,5 × 16 mm ara parça, bir ucu vidalı (6 mm), 5 mm altıköşe | 4 | Pi ile kart arası |
| M2,5 × 12 mm ara parça, bir ucu vidalı (6 mm), 5 mm altıköşe | 4 | kart ile kapak arası |
| M2,5 × 6 havşa başlı | 4 | kapak |
| M2 × 5 havşa başlı, plastik için | 2 | ızgara |
| Kablo bağı 2,5 mm | 5 | araç kabloları, kulaktaki yarıklar |

## Montaj sırası

1. Isı somunlarını alt gövdeye bas.
2. Pi’yi (soğutucusu takılı) koy, dört **16 mm** ara parçayla sık. Düz yüzleri soğutucuya baksın; köşesi değebilir.
3. Kartı 40 pinin üstüne dik bastır, ara parçalara otursun. Bir sıra kaymış olmasın: kartın dört deliği dört direğe denk gelir.
4. Dört **12 mm** ara parçayla kartı sık.
5. Araç kablolarını tak, her birini kulaktaki yarığa bağla: çekince yük bağa gelsin.
6. Kapak takılmadan ilk açılışı yap ([karttaki ölçümler](../elektrik/beyin-karti-sema.md#7-dizgi)).
7. Izgarayı kapağın içinden vidala, kapağı düz indir, dört vidayı sık, RST’nin tıkladığını duy.

## Sınananlar

`test_beyin_takma.py` 2766 denetim yapar; kartın parçaları KiCad yerleşiminden okunur. Kapalı ağ, en ince yer ≥ 1,6 mm, hiçbir parça karta, Pi’ye ya da takılı fişe girmiyor, kapak fişler takılıyken çarpmadan iniyor, soğutucuya 2,1 mm ve kapağa 0,5 mm pay kalıyor, ızgara 497 mm² açık (soğutucunun ağzı 346), sıcak hava çıkışı 1094 mm².

**Sınanmayanlar:** baskı toleransı, RST dilinin gerçek esnemesi (hesap ≈ 1,4 N), kutu içi sıcaklık, titreşim, dişi fişlerin ve düşürücünün gerçek ölçüsü.

```bash
/Applications/Blender.app/Contents/MacOS/Blender -b -P beyin_takma.py
/Applications/Blender.app/Contents/MacOS/Blender -b -P test_beyin_takma.py
```
