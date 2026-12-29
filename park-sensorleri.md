# Park sensörleri (12 adet)

Sürüm 2 (2026-12-22, akşam). Eski 4 HC-SR04 sonarın (ön FC / FL / FR + arka R) yerine gerçek araçlardaki dizilim:
**4 ön (F1…F4, soldan sağa), 4 arka (R1…R4, soldan sağa), 4 köşe (SFL, SFR, SRL, SRR)**.

> **Başlangıç sürümünde (3. tur) farklı olanlar.** Sensörler panelde değil, iskeletteki ışık modüllerindedir; panelde yalnız delik kalır, sökerken fiş çıkmaz.
> Yan sensörler yan modül kartından **X3L / X3R** ile ANA KART’a gider (`K_L3L` / `K_L3R` yaylı kontağı kalktı); ön dördü `F_EK`, arka dördü `R_EK` demetinden ayrılan kollarla (`F_PL`, `F_PR`, `R_PL`, `R_PR` soketleri kalktı).
> Bu fişler birbirinin aynısıdır: etiket metinleri [`elektrik/fisler.md`](elektrik/fisler.md) “Etiketler” tablosunda. IR alıcı kaldırıldı, LiDAR ve yan ToF takılmaz;
> aşağıda geçtikleri yerler eski düzendir.

> **Sürüm 2’de değişenler (koordinatör incelemesi sonrası).** (1) Yan sensörler artık gerçekten yana bakar: dördü de yan panellerde
> (`body_side_L/R`), iki tekerin arasında; ön yan −82° / +82°, arka yan −105° / +105°. (2) Ön ve arka dörtlü yelpaze: iç ikisi ∓15° /
> 180° ∓ 10°, dış ikisi ∓35° / 180° ∓ 27,7°. (3) Yüzey normali istenen yönü vermeyen yerde sensör **açılı çerçeveye (kama)** oturur
> (en çok 14,6°; `park.py → BAKIS`); çerçeve yüzeyden 1–2,5 mm taşar. (4) Kart dağılımı 4 + 4 + 4: `ZONE_F` F1…F4, **`ZONE_M` SFL, SRL,
> SRR, SFR** (yan panel kontağı `K_L3L` / `K_L3R`), `ZONE_R` R1…R4. `PARK_DIST` artık üç düğümden gelir (0x209, **0x20A**, 0x20B), her
> birinde 4 kanal dolu (kanal 4–5 = 1020 “ölçülmedi”). (5) Ateşleme dilimleri: 0: F1 F4 R1 R4 · 1: F3 R2 SFL SRR · 2: F2 R3 SFR SRL.
> (6) Eski sonar donanımı modelden kaldırıldı; eski yarıklar süs olarak duruyor (içleri şimdi boş görünüyor: açık konu).
> (7) Kapsama sayısal: ön / arka dikdörtgende (araç genişliği × 15–150 cm) görülmeyen 34 cm² / 4590 cm² (yalnız ≥ 149 cm’deki
> iki köşe; ilk 100 cm’de 0); yan şeritte 190 cm² / 7290 cm² (ilk 100 cm’de 17 cm², burun ucunun yanı).
> Koni denetimi 0 kesilen ışın (servis kapağı açıkken R2 / R3 hariç). Aşağıda § 3 ve § 7 tabloları yenilendi; § 1, § 5, § 8–10’daki
> “6 + 6, köşe sensörü” anlatımı eski düzeni tarif eder, çelişen yerde bu not ve `anchors.json → park` geçerlidir.

Kaynak: `blender/v3/src/park.py` (katman `10_Park`, nesneler `park_<AD>`). Bütün sayılar derlemede hesaplanır ve
`out/anchors.json → park` altına yazılır; bu belgedeki tablolar oradan alındı. Görseller:
`blender/v3/previews/33_park_sensorleri.jpg`, `34_park_on_yakin.jpg`, `35_park_arka_yakin.jpg`
(`tools/park_render.py`).

    Blender -b -P build.py -- --only park --no-montaj        # modül + denetim (2 sn)
    Blender -b out/montaj.blend -P tools/park_render.py       # 33 / 34 / 35

> **23 Aralık 2026: gerçek parça ölçüsü.** Gövde Ø14,0 yerine **Ø14,4 × 9 mm** (UTR-1440K-TT-R; en çok Ø14,7), silikonla Ø15,9. `F1` / `F4` 2 mm
> içeri alındı (x ±12,60 → ±12,40): 0,2 mm kalan boşluk 0,8 mm oldu. En dar yer `R4`, 0,7 mm. Görünen delik ve halka değişmedi. Yerleşim, koni ve ped denetimi 0 hata.

## 1. Özet ve bilinen sınırlar

| | |
|---|---|
| Yerleşim | 12 sensörün hepsi köşe ve orta tampon panellerinde, yüzeyle aynı hizada, sol–sağ simetrik. Yerleşim denetimi 0 hata |
| Görüş konisi | ±35° yatay / ±20° düşey, 2–150 cm, sensör başına 135 ışın: sürüş pozlarında (kapalı; hava freni + burun kaputu + şarj kapağı açık ve direksiyon ±28°) **hiçbir ışın kesilmiyor** |
| Çevrim | 3 dilim × 12,5 ms = 37,5 ms → **26,7 Hz** (hedef ≥ 10 Hz) |
| **Tam karşı (ön)** | Ön tamponun düz orta yüzü dolu (kamera camı, IR alıcı, eski orta yarık, IR tabancası). Dört ön sensör de V kanatlarında, **±27–28° dışa** bakıyor. ±35° koniyle burnun tam önündeki eksen ancak **39 cm’den sonra** iki koninin içine giriyor |
| **Tam yan** | Köşe tamponlarında yana bakan yüz yok (ön köşede ≈ 5 mm’lik şerit, arkada hiç). Köşe sensörleri önde 27° , arkada 28° (araç eksenine göre 152°) dışa bakıyor: köşeyi görür, aracın tam yanını görmez. Tam yan için D1 yan ToF (`pt_tof_L/R`) duruyor |
| **Kör bölge** | 2 cm gerçekçi değil. Kapalı dönüştürücüde çınlama yüzünden uzun darbede ≈ 12–15 cm, kısa darbede ≈ 6–8 cm beklenir (tezgâhta ölçülecek) |
| Gövdede delik | `govde.py` henüz delik açmıyor; sensör şu an yüzeyin üstüne oturuyor. Delik listesi `park.delikler` |

## 2. Sensör seçimi

> **Aday parçalar (23 Aralık 2026, satın alınmadı, ölçülmedi):** [PUI UTR-1440K-TT-R](https://api.puiaudio.com/filename/UTR-1440K-TT-R.pdf)
> (Ø14,4 ± 0,3 × 9 mm, 70° ± 15 koni, sönüm ≤ 1,2 ms, en çok 140 Vpp) + [TUSS4470](https://www.ti.com/lit/ds/symlink/tuss4470.pdf) + küçük MCU.
> Besleme sigortalı pil hattından olmalı (≈ 18 Vpp; 5 V’tan ≈ 9 Vpp, hesap). Sensör başına ≈ 12,3 USD, MCU ve kart hariç.
> PGA460 elendi: 5 V’ta çalışmaz, IO hattı pil geriliminde boşta durur ve komut süreleri (400 / 1010 µs) `park.h` ile uyuşmaz.
> Yakın bölge için isteğe bağlı ek: öne ve arkaya birer VL53L4CD (0,1–120 cm, 18°). Önce 2 sensörlük masa denemesi: [`alisveris-listesi.md`](alisveris-listesi.md).

**Seçilen:** Ø14,4 mm kapalı tip (su geçirmez, alüminyum zarlı) 40 kHz ultrasonik dönüştürücü, tek dönüştürücü hem
verici hem alıcı; arkasında **Ø15 mm** sürücü kartı (TUSS4470 sınıfı doğrudan sürüşlü analog ön uç + 3 × 3 mm MCU).
Dönüştürücü gövdesi Ø14,4 × 9 mm, silikon yüzük içinde (dış Ø15,9) (titreşim panelden yalıtılır); panelin dış yüzünden kartın
arkasına **11,6 mm**.

| Ölçü | Değer |
|---|---|
| Görünen zar | Ø14,4 mm, çerçeve halkasından 0,25 mm geride |
| Çerçeve halkası | dış Ø17,2 mm, saten siyah, yüzeyden 0,45 mm taşar |
| Gövde deliği | Ø18,2 mm (`park.py → R_HOLE`; panel sensör sökülmeden çıkar) |
| Sürücü kartı | Ø15 mm (önerilen Ø16, `F2`’de IR tabancasına 0,3 mm giriyordu) |
| Panel içi boy | 11,6 mm (sınır 12 mm) |
| Arayüz | 3 tel: **V+, GND, IO** (lehim pedi kartın arkasında, eksenel çıkış) |

Gerekçe:

- **Boyut.** Hazır modüllerin hiçbiri 1:8 tampona sığmıyor: JSN-SR04T sınıfı Ø22 mm dönüştürücü + ayrı kart, otomobil
  yedek parça sensörleri Ø18–25 mm gövde + 12 V + kapalı protokol. Ø14 mm bulunabilen en küçük kapalı dönüştürücü
  sınıfı; yine de ölçekte gerçek bir park sensörünün 6–7 katı (gerçek Ø15–18 mm → 1:8’de ≈ 2 mm olurdu).
- **Kapalı tip.** Açık tip (HC-SR04) dönüştürücü ızgaralı ve su alır, tampon yüzeyine gömülemez. Kapalı tipin zarı
  boyanabilir, yüzeyle aynı hizada durur.
- **Tek hat.** Çağrı ve yanıt aynı hatta (açık kollektör, bölge kartında 4,7 kΩ çekme). Sensör başına 3 tel; ön ve arkada
  iki sensör bir teli paylaşır. HC-SR04’ün 4 teline göre 12 sensörde 12 tel az.
- **Analog ön uç sensörde.** Yankı µV düzeyinde; 3–25 cm’lik ince tellerde LED ve servo gürültüsünün yanından
  analog taşımak yerine sayısal hat taşınır.

**Veri teli (29 Aralık 2026).** Ön ve arkada iki sensör tek teli paylaşır: `F1` + `F2`, `F3` + `F4`, `R1` + `R2`, `R3` + `R4`. Yanda her sensör kendi
telindedir. Kart tek sensörü çağırır, o ölçer ve sonucu aynı telden sayı olarak yollar; öbürü susar. Teli herkes yalnız düşüğe çeker.

| Adım | Tel | Süre (T) |
|---|---|---|
| Çağrı | kart teli düşüğe çeker; darbenin eni adresi ve darbe türünü söyler | uzun darbe: A 200, B 300 µs · kısa darbe: A 50, B 100 µs |
| Ölçüm | tel boşta | tel bırakıldıktan sonra uzun 9500, kısa 3800 µs |
| Yanıt | sensör 29 düşen kenar üretir (28 bit); iki kenar arası 20 µs = 0, 34 µs = 1; her düşük ≈ 8 µs | en çok ≈ 0,95 ms |

Yanıtın bitleri, yüksek bit önce: adres 1 · kısa darbe 1 · ölçüm sayacı 2 (her ölçümde artar) · çınlama 7 (20 µs’lik adım, 0 = zar çınlamadı) · yankı 10
(10 µs’lik adım, 0 = yankı yok) · CRC 7 (x⁷ + x³ + 1, başlangıç 0x7F, ilk 21 bit üzerinden). Adres sensör kartındaki pedle verilir: boş = A (`F1 F3 R1 R3` ve
dört yan sensör), dizili = B (`F2 F4 R2 R4`).

Yanıt gelmezse, bozuksa, iki sensör birden konuştuysa, yanlış sensör yanıtladıysa ya da sayaç ilerlemediyse o ölçüm yok sayılır: yön o çevrimde “bilinmiyor”
(`1020`) olur, eski mesafe gösterilmez ve “yol açık” denmez. Art arda 8 kayıpta (≈ 0,3 sn) arıza kodu yazılır. Tek istisna, kartın kendisi
geciktiği için **hiç çağrılmayan** sensördür: değeri yalnız bir çevrim kalır, sonra o da “bilinmiyor” olur. Kaynak: `pi/bolge/src/park.h` “Ortak veri teli”.
Kart tarafı masaüstünde sınandı; **sensör kartının kendi yazılımı henüz yok** ve süreler gerçek telde denenmedi.

Doğrulanması gerekenler (tahmin, ölçülmedi):

- **Besleme.** TUSS4470 köprüsü 5 V ile zarı ≈ 10 Vpp sürer; kapalı dönüştürücüyle 150 cm menzil sınırda olabilir.
  Yetmezse V+ teli 5 V yerine pil hattından (9,9–12,6 V, bölge kartında sigortalı ve süzgeçli) beslenir; tel sayısı
  değişmez, kartta 3,3 V düşürücü zaten gerekir. Karar tezgâh ölçümüne bağlı.
- **Dönüştürücü** için aday UTR-1440K-TT-R (Ø14,4 × 9 mm, 40 kHz); satın alınmadı. Başka parça seçilirse `park.py` başındaki `R_DISC` / `R_SIL` güncellenir.
- **Ø15 mm kart.** TUSS4470 (4 × 4 mm) + MCU (3 × 3 mm) + ≈ 12 pasif iki yüze sığar görünüyor; yerleşim çizilmedi.

Değerlendirilip seçilmeyenler: VL53 sınıfı optik ToF (kör bölgesi yok, 5 mm pencere yeter; ama siyah mat yüzeyde ve
güneşte menzili düşer, “park sensörü” görünümü vermez; yan ToF olarak zaten var), dönüştürücüyü panelde bırakıp
kartı bölge kartına almak (panel içi boy 9 mm’ye iner, ama 12 analog hat gerekir).

## 3. Yerleşim

Koordinatlar cm; x sol +, s burundan uzaklık, z yerden. `yaw` Pi düzeniyle: 0° = ileri, + = sağa. `tilt` + = yukarı.

| Ad | Panel | x | s | z | yaw | tilt | kama | Bölge / kanal | Dilim | Panel arkasında en yakın parça | Alt koni kenarı yere değer |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `F1` | `body_bumper_FL` | +12,40 | 4,55 | 3,30 | −35,0° | +3,1° | 6,5° | `ZONE_F` / 0 | 0 | `body_bumper_FL` 0,8 mm | 10,8 cm |
| `F2` | `body_bumper_F` | +4,90 | 0,59 | 3,10 | −15,0° | +3,1° | 12,4° | `ZONE_F` / 1 | 2 | `ir_gun` 1,1 mm | 10,2 cm |
| `F3` | `body_bumper_F` | −4,90 | 0,59 | 3,10 | +15,0° | +3,1° | 12,4° | `ZONE_F` / 2 | 1 | `body_bumper_F` 1,7 mm | 10,2 cm |
| `F4` | `body_bumper_FR` | −12,40 | 4,55 | 3,30 | +35,0° | +3,1° | 6,5° | `ZONE_F` / 3 | 0 | `body_bumper_FR` 0,8 mm | 10,8 cm |
| `SFL` | `body_side_L` | +13,37 | 22,20 | 6,50 | −82,0° | −6,7° | 7,9° | `ZONE_M` / 0 | 1 | `body_side_L` 1,7 mm | 12,9 cm |
| `SRL` | `body_side_L` | +13,30 | 33,50 | 6,50 | −105,0° | −5,1° | 14,6° | `ZONE_M` / 1 | 2 | `body_side_L` 1,7 mm | 13,9 cm |
| `SRR` | `body_side_R` | −13,30 | 33,50 | 6,50 | +105,0° | −5,1° | 14,6° | `ZONE_M` / 2 | 1 | `body_side_R` 1,7 mm | 13,9 cm |
| `SFR` | `body_side_R` | −13,37 | 22,20 | 6,50 | +82,0° | −6,7° | 7,9° | `ZONE_M` / 3 | 2 | `body_side_R` 1,7 mm | 12,9 cm |
| `R1` | `body_bumper_RL` | +13,20 | 52,70 | 5,70 | −152,3° | +0,8° | 0,0° | `ZONE_R` / 0 | 0 | `liner_RL` 1,2 mm | 16,4 cm |
| `R2` | `body_bumper_RL` | +7,00 | 53,17 | 5,70 | −170,0° | +0,9° | 10,0° | `ZONE_R` / 1 | 1 | `body_bumper_RL` 1,4 mm | 16,5 cm |
| `R3` | `body_bumper_RR` | −7,00 | 53,17 | 5,70 | +170,0° | +0,9° | 10,0° | `ZONE_R` / 2 | 2 | `body_bumper_RR` 1,4 mm | 16,5 cm |
| `R4` | `body_bumper_RR` | −13,20 | 52,70 | 5,70 | +152,3° | +0,8° | 0,0° | `ZONE_R` / 3 | 0 | `liner_RR` 0,7 mm | 16,4 cm |

Panel başına: `body_bumper_F` 2, `body_bumper_FL` / `FR` 1’er, `body_side_L` / `R` 2’şer, `body_bumper_RL` / `RR` 2’şer. Açılan kapaklarda
(servis kapağı, burun kaputu) sensör yok: hiçbir sensör kablosu menteşe geçmez.

### Neden istenen yerleşimden sapıldı

- **Ön 4 sensörün dördü de `body_bumper_F` üstünde olamadı.** Panelin kanadında eski yan yarık (x 6,05–9,98) ile
  köşe derzi (x 10,44) arasında 4,6 mm kalıyor. `F1` / `F4` derzin hemen dışına, köşe paneline alındı.
- **Ön sensörler düz ileri bakamıyor.** Düz orta yüzde (x ±3,96) sırayla kamera camı, IR alıcı penceresi, eski orta
  yarık (x ±2,2) ve IR tabancası penceresi (x 2,56–3,67) var; Ø17 mm’lik boş yer yok. Kanat yüzünün normali 27,4°.
- **Tam yana bakan köşe sensörü yok.** Ön köşe panelinin yan yüzü ≈ 5 mm genişliğinde bir şerit; arkasından hemen teker
  yuvası başlıyor. Arka köşede pah yüzü 28° ile bitiyor, yan yüz yok.
- **Arka sıra eski yarığın ekseninde (z 6,06) değil, z 5,70’te.** Arkada yüzgeç servosu z 6,22’den, hava freni servo
  beşiği z 6,55’ten başlıyor. 5,70’te `R3` beşiğin 0,9 mm altından geçiyor; halkanın alt kenarı panelin alt kırışımına
  1,1 mm.
- **Arka sıra eşit aralıklı değil** (10,5 · 7,0 · −7,0 · −10,5): x 7,4–10,4 arası yüzgeç servosu, x < 6 servis kapağı.
- **`SRL` / `SRR` pah yüzünün iç ucunda** (x 13,2). Daha dışta sensör gövdesi teker yuvası astarına giriyor.
- **`SFL` / `SFR` yüzeyi tam düz değil:** köşe panelinin dış üçgeni 4,6° burulmuş, Ø17 halkanın altında 0,27 mm boşluk
  kalıyor. Baskıda Ø18 mm düz oturma yüzü verilmeli.

### Seçenekler (karar gerekirse)

| | Ne kazanılır | Bedeli |
|---|---|---|
| **A. Eski orta yarığı (FC) iki sensöre çevirmek** (x ±1,3, yaw 0°) | Tam karşı görüş 39 cm yerine ≈ 2 cm’den başlar; ön dizilim gerçek araçtaki gibi 2 düz + 2 köşe olur | `ortak.sonar_slots()['FC']` ve hava girişi ışık çizgisinin orta parçası kalkar (`govde.py`, `isiklar.py`); ön görünüm değişir |
| **B. `R2` / `R3`’ü servis kapağına almak** (x ±3,45) | Arka sıra eşit aralıklı (10,5 · 3,45 · −3,45 · −10,5); tam arkadaki kör üçgen 10 cm’den 5 cm’ye iner | İki kablo menteşe geçer (92°). x −3,8 · z 6,06’da hava freni servo beşiğine 2,7 mm giriyor; z 5,70’te denenmedi |
| **C. Köşe sensörlerini gövde yanına almak** (ön teker arkası s ≈ 21, arka teker önü s ≈ 37,5; yaw ±90°) | Gerçek yan görüş | Sensörler tamponda değil; kablolar `ZONE_M`’ye gider; ön köşe örtüsü kalmaz |

Önerim A. B ve C gerekli değil.

## 4. Görüş konisi denetimi

Her sensörden ±35° yatay / ±20° düşey içinde 5° adımlı 15 × 9 = 135 ışın, 150 cm’ye kadar. Engel kümesi: şasi,
elektronik, ışıklar, gövde, eklentiler, iskelet, alt taban, havalandırma + direksiyon açısındaki dört lastik.

| Poz | İçerik | Kesilen ışın |
|---|---|---|
| `kapali` | her şey kapalı, direksiyon 0° | 12 sensörde 0 |
| `acik_sol` | hava freni 50°, burun kaputu 55°, şarj kapağı 105° açık; direksiyon +28° | 12 sensörde 0 |
| `acik_sag` | aynısı, direksiyon −28° | 12 sensörde 0 |
| `servis` | ek olarak arka servis kapağı 92° açık | `R2` ve `R3`’te 10’ar ışın (kapağın kenarı, 3 cm’de, iç yan − aşağı köşe); diğerleri 0 |

Burun kalkanı (`shield_plate`) kamera camının arkasında, gövdenin içinde çalışır; hiçbir koniye girmez. Arka servis
kapağı yalnız araç dururken açılır (`B-063`); o durumda `R2` / `R3` ölçümü yok sayılmalı (bkz. § 9).

**Zemin.** Sensörler yerden 3,1–5,7 cm’de. Alt koni kenarı (−20°) yere önde 10–11 cm’de, arkada 16,5 cm’de değer; 150
cm’de zemin eksenin yalnız 1–2° altındadır. Yani zemin her zaman koninin içinde. Düz zemin (parke, fayans) sesi
ileri yansıtır, yankı dönmez; halı, çakıl, derz ve eşik döner. Ön sıra 3,1° yukarı baktığı için daha az etkilenir;
`SFL` / `SFR` 1,3° aşağı bakıyor (eksen yere 178 cm’de değer, menzil dışında). Gereken: mesafeye göre yükselen eşik
(yakında yüksek, uzakta düşük) ve açılışta boş zeminde eşik öğrenme. 1:8 ölçekte bundan kaçış yok.

## 5. Ateşleme planı

Ön ve arka ayrı bölge kartlarında (`ZONE_F`, `ZONE_R`); iki kart birbirinden bağımsız ve aynı anda çalışır (53 cm
ara, ters yön). Kart içinde kanal sırası tampon boyunca soldan sağadır; aynı dilimde yalnız **aralarında iki sensör
bulunanlar** ateşler.

| Dilim | Kanal | `ZONE_F` | `ZONE_R` |
|---|---|---|---|
| 0 | 0 + 3 | `SFL` + `F3` | `SRL` + `R3` |
| 1 | 1 + 4 | `F1` + `F4` | `R1` + `R4` |
| 2 | 2 + 5 | `F2` + `SFR` | `R2` + `SRR` |

| Hesap | Değer |
|---|---|
| 150 cm gidiş–dönüş (343 m/s) | 2 × 1,5 / 343 = **8,75 ms** |
| Darbe (8 periyot, 40 kHz) | 0,2 ms |
| Dinleme penceresi | 8,75 + 0,2 + 0,55 (zarf gecikmesi) = **9,5 ms** |
| Sönme payı | 3,0 ms (uzak yankılar bir sonraki dilime taşmasın) |
| Dilim | **12,5 ms** |
| Çevrim | 3 × 12,5 = **37,5 ms → 26,7 Hz** |
| Belirsizlik menzili | 12,5 ms × 343 / 2 = 214 cm: bundan uzaktaki güçlü yansıtıcı bir sonraki dilimde sahte yakın hedef gibi görünebilir |

Karışmaya karşı önlemler: (1) her çevrimde dilim başına ±0,5 ms rastgele kaydırma: sahte yankı yer değiştirir,
gerçek hedef değiştirmez; (2) bir mesafe ancak son 3 ölçümün 2’si birbirini tutarsa geçerli (aşağıda);
(3) aynı dilimdeki iki sensör arasındaki doğrudan yol (≥ 14 cm → ≥ 0,4 ms) çınlama maskesinin içinde kalır.
Süzgeçten sonra geçerli veri gecikmesi ≈ 75 ms; dönüşümlü darbede (§ 6) menzile yeni giren engel en geç 5 çevrimde (≈ 190 ms) görülür.

**Süzgeç** (`pi/bolge/src/park.h` → `parkFilter`; benzetimde geçti, sensörle denenmedi). Son 3 ölçüme sırayla bakar:

| Son 3 ölçüm | Çıkış |
|---|---|
| en az ikisi ± 3 cm içinde | onların ortancası |
| fark hareketle açıklanıyor (çevrim başına en çok 15 cm = 4 m/sn) | üçü aynı hızla yaklaşıyorsa en yenisi; değilse en yavaş değişen çiftin yakını |
| üç geçerli yankı var, uyuşmuyor | en yakını |
| iki geçerli yankı uyuşmuyor, üçüncüsü boş | `1020` “bilinmiyor”: asistan o yönde Hız 1 sınırına iner |
| en çok bir yankı | `1022` yankı yok |
| bu çevrimin yanıtı gelmedi ya da bozuk | `1020` “bilinmiyor” |
| tek yankı var, öbür yanıtlar kayıp | `1020` “bilinmiyor” |

İki geçerli yankı varken çıkış hiçbir zaman “yankı yok” olmaz. Eski kural yalnız ± 3 cm’ye bakıyordu; araç 1 m/sn’de çevrim
başına 3,75 cm yol aldığı için yaklaşan duvar “yol açık” okunuyordu. Tek sahte yankı boş yolda engel saymaz, yaklaşırken de duvarı
sildirmez; 15 cm’lik payın içine düşerse benzetimde 1,2 m/sn’ye kadar en çok 9 cm eksik okuttu.

İsteğe bağlı: ateşlemeyen komşular da dinlerse (çapraz yankı) iki sensörün arasındaki ince direk konumlanabilir.
İlk sürümde yok.

## 6. Kör bölge

Tek dönüştürücü ateşledikten sonra zarı sönene kadar dinleyemez. Beklenen değerler (benzer kapalı dönüştürücülerin
tipik davranışı; **bu donanımda ölçülmedi**). Aday parçanın veri sayfasındaki en kötü sönüm (1,2 ms) uzun darbede ≈ 24 cm verir; aşağıdaki tablo iyimser olabilir:

| Kip | Çınlama | En yakın ölçülebilir mesafe |
|---|---|---|
| Uzun darbe (8 periyot, tam menzil) | ≈ 0,7–0,9 ms | **≈ 12–15 cm** |
| Kısa darbe (2 periyot, düşük enerji; menzil ≈ 50 cm) | ≈ 0,35–0,45 ms | **≈ 6–8 cm** |
| Çınlama süresi uzadı (zara çok yakın cisim) | — | mesafe yok, yalnız “çok yakın” bayrağı (≈ < 3 cm) |

İstenen 2 cm alt sınır bu sensörle tutmuyor. Öneri: çevrimler dönüşümlü uzun / kısa darbe (kısa darbe yakın bölgeyi,
uzun darbe menzili verir). Uygulanan (`alternate: true`): karttaki bir kanal 60 cm’den yakında yankı görüyorsa iki çevrimde bir,
yoksa dört çevrimde bir kısa darbe atılır; böylece uzak ölçüm gereksiz seyrelmez. Bir darbenin “yankı yok” demesi yalnız o
darbenin görebildiği yankıyı siler: kısa darbe 40 cm’den uzağı, uzun darbe 25 cm’den yakını silemez. `alternate: false` seçilirse
çınlamanın örttüğü ≈ 24 cm’den yakın engel “yankı yok” okunabilir; varsayılanı kapatma. 6 cm’nin altı için sürüş yazılımı son
geçerli ölçümü + tekerlek yolunu kullanmalı (gerçek araçlardaki gibi). 1:8 ölçekte 6 cm gerçek araçta 48 cm’ye karşılık
gelir; “tampona 2 cm kala dur” bu sensörle yapılamaz.

## 7. Pi `config.json` tablosu

Mevcut `sonars` biçimiyle aynı alanlar (`f` = arka aksa göre ileri [m], `r` = sağa [m], `a` = açı [°, sağa +]);
`trig` / `echo` pinleri yerine `zone` + `ch`. `z` ve `tilt` bilgi içindir. Kaynak: `anchors.json → park.config`.

```json
"sonars": [
  {"id": "F1", "zone": "F", "ch": 0, "f":  0.408, "r": -0.126, "a":  -35.0, "z": 0.033, "tilt":  3.1},
  {"id": "F2", "zone": "F", "ch": 1, "f":  0.449, "r": -0.049, "a":  -15.0, "z": 0.031, "tilt":  3.1},
  {"id": "F3", "zone": "F", "ch": 2, "f":  0.449, "r":  0.049, "a":   15.0, "z": 0.031, "tilt":  3.1},
  {"id": "F4", "zone": "F", "ch": 3, "f":  0.408, "r":  0.126, "a":   35.0, "z": 0.033, "tilt":  3.1},
  {"id": "SFL", "zone": "M", "ch": 0, "f":  0.233, "r": -0.134, "a":  -82.0, "z": 0.065, "tilt": -6.7},
  {"id": "SRL", "zone": "M", "ch": 1, "f":  0.120, "r": -0.133, "a": -105.0, "z": 0.065, "tilt": -5.1},
  {"id": "SRR", "zone": "M", "ch": 2, "f":  0.120, "r":  0.133, "a":  105.0, "z": 0.065, "tilt": -5.1},
  {"id": "SFR", "zone": "M", "ch": 3, "f":  0.233, "r":  0.134, "a":   82.0, "z": 0.065, "tilt": -6.7},
  {"id": "R1", "zone": "R", "ch": 0, "f": -0.072, "r": -0.132, "a": -152.3, "z": 0.057, "tilt":  0.8},
  {"id": "R2", "zone": "R", "ch": 1, "f": -0.077, "r": -0.070, "a": -170.0, "z": 0.057, "tilt":  0.9},
  {"id": "R3", "zone": "R", "ch": 2, "f": -0.077, "r":  0.070, "a":  170.0, "z": 0.057, "tilt":  0.9},
  {"id": "R4", "zone": "R", "ch": 3, "f": -0.072, "r":  0.132, "a":  152.3, "z": 0.057, "tilt":  0.8}
]
```

## 8. Eski → yeni eşleme

| Eski | Eski konum (f, r, a) | Yeni karşılığı | Not |
|---|---|---|---|
| `FL` / `pt_sonar_FL` | 0,433 · −0,080 · −27,7° | **`F2`** (0,448 · −0,052 · −27,4°); yedek `F1`, `SFL` | yön aynı, 2,8 cm içeride ve 1,5 cm önde |
| `FC` / `pt_sonar_FC` | 0,454 · 0 · 0° | **min(`F2`, `F3`)** | tam karşılığı yok: iki sensör de 27° dışa bakıyor, eksen 39 cm’den sonra örtülüyor |
| `FR` / `pt_sonar_FR` | 0,433 · +0,080 · +27,7° | **`F3`**; yedek `F4`, `SFR` | `FL`’nin aynası |
| `R` / `pt_sonar_R` | −0,077 · 0 · 180° | **min(`R2`, `R3`)** | yön aynı; iki sensör eksenin 7 cm sağında ve solunda, eksen 10 cm’den sonra örtülüyor |

Menzil 4,0 m’den 1,5 m’ye, koni yarı açısı 15°’den 35°’ye değişti. Çarpışma asistanının 8 m/sn’deki fren mesafesi
1,5 m’yi aşar: yeni sensörler **park / manevra** içindir, yüksek hızda ön engel için kamera + LiDAR gerekir.

## 9. CAN mesajı önerisi (`pi/can_protokol.md`’ye eklenecek)

`pi/` altındaki kod ve belge değiştirilmedi. Aşağıdaki metin `can_protokol.md` biçimindedir.

### Kimlik planına eklenecek satırlar

| Sınıf | Kimlik | Ad | Yön | Yük | Periyot |
|---|---|---|---|---|---|
| 1 denetim | `0x120` | `PARK_CMD` | Pi → kart | kip (0 kapalı, 1 açık, 2 yalnız yakın), kanal maskesi (bit 0–5), menzil cm, dilim (0,1 ms; 0 = varsayılan 125), bayrak (bit 0 uzun / kısa darbe dönüşümlü, bit 1 dilim kaydırma) | değişince + 1 sn |
| 2 olay | `0x208` | `PARK_DIST` | kart → Pi | aşağıda | her çevrim (37,5 ms) |
| 4 telemetri | `0x428` | `PARK_STAT` | kart → Pi | sağlam maskesi (bit 0–5), kirli maskesi, gürültü düzeyi 0–255, ortalama çınlama (10 µs), çevrim sayacı `u16`, atılan ölçüm | 1 sn |

`PARK_DIST` kimliği düğümle birlikte `0x209` (`ZONE_F`) ve `0x20B` (`ZONE_R`) olur. Sınıf 2: servo ve kalp atışından
sonra, LED akışından önce. Yük: iki kart × 26,7 kare/sn × ≈ 130 bit ≈ 6,9 kbit/s = hattın % 1,4’ü.

### `PARK_DIST` yükü (8 bayt, küçük uç, 64 bit tek sayı olarak)

| Bit | Alan | Anlam |
|---|---|---|
| 0–9 | kanal 0 | mesafe, **2 mm** adım: 0–1000 = 0–200 cm |
| 10–19 | kanal 1 | aynı |
| 20–29 | kanal 2 | aynı |
| 30–39 | kanal 3 | aynı |
| 40–49 | kanal 4 | aynı |
| 50–59 | kanal 5 | aynı |
| 60–63 | sıra no | her çevrimde + 1 (0–15); Pi atlanan kareyi buradan görür |

Özel değerler: `1023` = sensör arızalı ya da kapalı, `1022` = yankı yok (menzilde cisim yok), `1021` = çok yakın
(çınlama uzadı, mesafe yok), `1020` = ölçülmedi (kanal maskesi dışında ya da kapak açık) ya da ölçümler uyuşmuyor (§ 5).
Kanal sırası: `ZONE_F` = SFL, F1, F2, F3, F4, SFR; `ZONE_R` = SRL, R1, R2, R3, R4, SRR (tampon boyunca soldan sağa).
Mesafe kartta süzülmüş değerdir (son 3 ölçümün 2’si, § 5); kart `HEARTBEAT` durumu `RUN` değilken `PARK_DIST` göndermez.

### Zaman aşımı ve arıza kodları

| Durum | Süre | Sonuç |
|---|---|---|
| Pi `PARK_DIST` almıyor | 200 ms | o bölgenin 6 sensörü “bilinmiyor”; park asistanı o yönde en düşük hız sınırına iner |
| Sıra no atladı | — | sayaç; 1 sn’de > 5 ise `U-034` değeri artar |

| Kod | Sınıf | Anlam | Kaynak |
|---|---|---|---|
| `C-061` … `C-066` | U | Ön park sensörü yanıt vermiyor (SFL, F1, F2, F3, F4, SFR) | kart |
| `C-067` … `C-072` | U | Arka park sensörü yanıt vermiyor (SRL, R1, R2, R3, R4, SRR) | kart |
| `C-073` / `C-074` | B | Ön / arka park sensörü kirli ya da ıslak (çınlama uzun; değer: kanal maskesi) | kart |

`C-021` … `C-024` (eski 4 sonar) kullanım dışı kalır. `CAPS` özellik bitlerine boş bir bit
(“park sensörü dizisi var”) eklenir; `PARAM_SET` anahtarları: 4 = yankı eşiği (yakın), 5 = yankı eşiği (uzak), 6 = çınlama maskesi (10 µs).

## 10. Yazılımın eklemesi gerekenler

**Bölge kartı (`pi/bolge/`):**

1. 6 tek hatlı kanal: açık kollektör çıkış + zamanlayıcı yakalama girişi (kanal başına 1 pin, 4,7 kΩ çekme).
2. Ateşleme çizelgesi: 3 dilim × 12,5 ms, dilim başına ±0,5 ms kaydırma, uzun / kısa darbe dönüşümü.
3. Yankı çözümü: çınlama süresi, ilk yankı zamanı → mesafe (sıcaklık düzeltmeli: kartta hava sıcaklığı zaten var),
   mesafeye bağlı eşik, 3’te 2 süzgeci.
4. `PARK_DIST` / `PARK_STAT` gönderimi, `PARK_CMD` ve yeni `PARAM_SET` anahtarları, `C-061…074`.
5. `ZONE_R`: arka servis kapağı (`LID0`) açıkken kanal 2 ve 3 için `1020`.
6. `CAPS` özellik biti; `harita.h`’ye kanal → ad tablosu.

**Pi (`pi/zifyr.py`, `araclar/zifyr.json`):**

1. `araclar/zifyr.json → sonars`: § 7’deki 12 satır; `trig` / `echo` yerine `zone` + `ch`.
2. `SonarArray`: GPIO tetik / yankı yerine `ZoneLink`’ten `PARK_DIST` okuyan kaynak; 200 ms zaman aşımı; benzetim
   kipi 12 sensörle.
3. Çarpışma / park asistanı: `FC` ve `R` adlarına bağlı yerler § 8’deki eşlemeyle (`min(F2, F3)`, `min(R2, R3)`);
   yüzgeç ucuna kalan mesafe hesabı (`rear_m`) `R2` / `R3`’ten.
4. Arıza kodları: `C-021…024` yerine `C-061…074`.
5. Panel: 4 dilimli sonar radarı yerine 12 dilimli park göstergesi (ön 6, arka 6; yan boş). Özel değerler:
   `1021` = kırmızı dolu, `1022` = boş, `1023` / `1020` = gri.
6. `tests/test_can_protokol.py`: yeni kimlikler ve bit paketleme.

## 11. Blender tarafı

| | |
|---|---|
| Modül | `src/park.py`, katman `10_Park`, 12 nesne `park_<AD>` (10 992 üçgen), `build.py` sırasında `govde`’den sonra, `kablolar`’dan önce |
| Rig | `park` katmanı gövdeye bağlı (yunuslama / yalpa ile oynar); 12 nokta `pt_park_<AD>` (`range` 1,5 · `cone` 35). Eski `pt_sonar_*` duruyor |
| `park.sensorler[ad]` | `p`, `n`, `u`, `w` (yüzey noktası ve eksen takımı), `panel`, `kuyruk_p`, `kuyruk_n` (3 telli kuyruğun kartın arkasından çıktığı nokta ve yön), `x`, `s`, `z`, `yaw`, `tilt`, `zone`, `kanal`, `dilim`, `arka_bosluk_mm`, `zemin_alt_kenar_cm` |
| `park.soketler` | `park_<AD>`: `lehim` tipi soket (kablo demeti kitaplığı biçimi) |
| `park.config` | § 7 tablosu |
| `park.koni` | poz başına kesilen ışın sayısı, engel adları, en yakın 4 kesişim |
| `park.atesleme` | § 5 hesabı ve dilim tablosu |
| `park.delikler` | gövdede açılacak 12 delik (`p`, `n`, `r` = 0,72 cm, `panel`) |
| `park.denetim` | hata sayısı + liste (0 olmalı) |

Denetimler (hepsi hata sayılır): sensör beklenen panelde mi; halkanın oturduğu daire aynı panelde ve ≤ 0,35 mm düz
mü, kırışım ≤ 6° mi; yarık, ışık çizgisi, cam, IR / ToF penceresi ve LED yarıklarına halka kenarından ≥ 1,2 mm;
panel arkasındaki gövde (Ø15,2 × 9 mm + Ø15 kart) komşu parçalara ≥ 0,5 mm; sürüş pozlarında koni temiz.

## 12. Açık konular

- Gövdede delik yok (`park.delikler` hazır; `govde.py` kesmeli, `SFL` / `SFR` için düz oturma yüzü).
- Eski sonar braketleri, yarıkları ve `sonar_*` nesneleri duruyor; `F2` / `F3` eski `sonar_FL` / `FR` gövdesine 2,3 mm.
- Panel arkası boşlukları dar: `SRR` 0,5 mm (teker yuvası astarı), `F2` / `F3` 0,7 mm (yarık tüneli), `R3` 0,9 mm
  (hava freni beşiği). Bu parçalar oynarsa `park.denetim` hata verir.
- Dönüştürücü parça numarası, besleme gerilimi ve kör bölge tezgâhta doğrulanmadı (§ 2, § 6).
- Tam karşı görüş için seçenek A kararı (§ 3).
