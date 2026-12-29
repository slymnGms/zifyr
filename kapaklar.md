# Zifyr kapakları, servis erişimi ve teşhis düzeni

> **Başlangıç sürümü (2026-12-22):** kapaklar elle açılır, açık oldukları algılanmaz, şarj kapağında servo yoktur. Yüzgeç ve hava freni sabittir, burun kalkanı ve IR alıcılar takılmaz. Aşağıda kablo, kart ve şarj devresiyle ilgili ayrıntılar eski düzendendir; geçerlisi [`mimari-tur3.md`](mimari-tur3.md) ve [`elektrik/guc-ve-sarj.md`](elektrik/guc-ve-sarj.md).

## Karar (2026-12-21)

Aşağıdaki H1–H6 hareketli yapı önerilerinin **hiçbiri istenmedi**; hareketli olarak yalnız mevcutlar kaldı (yüzgeç, hava
freni, burun kalkanı, sabit IR tabancası). Onun yerine servis düzeni gerçek araba mantığıyla yeniden kuruldu ve modele
uygulandı (`blender/v3/src/iskelet.py`, `govde.py`, `rig.py`; sözleşme: `blender/kontrol-sozlesmesi.md`).

| Karar | Uygulama |
|---|---|
| İç iskelet | Şasinin dört direğine M3 ile vidalı kafes: 2 × Ø6/4 mm karbon boru (boyuna, 38 cm, x = ±7,9 cm) + 4 PETG enine kiriş (kovanlı düğüm) + 2 çember + 2 eşik rayı (5’er M3 insert). ≈ 100 g çıplak, kartlarla ≈ 195 g. Kablolar ve bölge kartları iskelette; paneller tek tek takılır |
| Işık bantları = ayrım çizgisi | Öndeki V bandının ve arkadaki stop bandının orta çizgisi parça sınırıdır: altı tampon, üstü kaput / kuyruk. Derzi bandın difüzörü örter. Gövde 14 → **21 parça** |
| Burun kaputu (`hood_nose`) | V bandının üstü, s 5–15,9 cm. Arka kenarından gizli yay‑ray menteşe, 55° açılır, 2 mıknatıs. Altında burun paneli: ışıklı **ana düğme**, 0,91" OLED **teşhis ekranı**, **USB-C servis portu**; havalandırma filtre kaseti de buradan çekilir |
| V servis kapağı (`hood_mid` + `hood_deck`) | Orta kaput öne, güverte arkaya; ikisi iskeletin T2 kirişindeki **tek enine eksenden** (s 33,8 cm) 62°’şer açılır, açıkken V biçimi. Menteşe dilleri kirişteki ortak yanaklarda, eksen derz çizgisinin tam altında: dışarıdan menteşe, vida, mıknatıs görünmez. Destek: yay çeliği çubuk, mıknatıs mandal |
| Arka servis kapağı (`rear_service`) | Stop bandının altı, iki arka tampon parçasının arası. **Aşağı** açılır (92°): yukarı açılsa stop bandına ve hava frenine çarpar; aşağı açılınca kapak tezgâha yatıp tabla olur. Arkasında park kamerası, arka sonar, arka IR alıcı |
| Şarj kapağı (`charge_flap`) | Hava freninin bittiği yerde, kuyruk rafında ayrı kapak (4,4 cm genişlik). Derzlerinin hepsi mevcut çizgilerde: önü hava freni panelinin arka kenarı, yanları rafın x = ±2,19 cm faset kırımları, arkası stop bandı; düz yüzeyin ortasından geçen derz yok. Ön kenarından gizli menteşeli. Fiş **dik** (araca dikey) girer; servis kapağı açılmadan erişilir. Kapak kenarında şarj LED’i (ışık borusu). Raf burada ≈ 20° eğimli olduğu için kapak tam yere paralel değil, rafın yüzeyinde |
| Araçta şarj | **Manyetik şarj portu** (Tesla tarzı, 2026-12-22): kapağın altında yukarı bakan 6 pinli manyetik yaylı pim konnektörü + 8 piksellik ışık halkası; araçta şarj devresi yok, harici denge şarj cihazı. Port şasinin arka braketinde (gövde–şasi arasına fiş eklemez). Ayrıntı aşağıda ve `kablo-demeti.md` “Şarj: manyetik port” |
| Eski yan şarj kapağı | `body_hatch` (XT60 + anahtar) kaldırıldı; anahtar burun paneline, şarj kuyruğa taşındı |
| Kablolar | Gövde kartına giden 14 fiş kalktı: iskelette üç bölge kartı (`ZONE_F/M/R`), CAN omurga, gövde–şasi arası tek kör geçme fiş. Bkz. `kablo-demeti.md` |

**Şarj portu ve güvenlik (2026-12-22).** USB‑C PD + IP2368 modülü kaldırıldı; “telefon şarjı” yerine otomobildeki gibi kendi şarj
istasyonu. Port: Ø16 mm manyetik, kendiliğinden hizalanan konnektör, 2 güç pimi (5 A sınıfı) + 4 denge ucu (B−, B1, B2, B+) + “fiş takılı”
pimi; mıknatıs kutuplu olduğundan ters takılmaz. Karşılığı: aynı manyetik fişli kablonun ucunda **harici akıllı denge şarj cihazı**
(ISDT / ToolkitRC sınıfı, 3S LiPo, 2–4 A ≈ 0,4–0,8 C). Dengelemeyi, hücre gerilimi sınırını, süre sınırını ve kendi sıcaklık korumasını
cihaz yapar; araç yalnız INA226 ile akım / gerilimi ve pil NTC’sini izler. **Işık halkası** (8 piksel, `ZONE_R LED0`, arka stop zincirinin son 8 pikseli): beyaz = kapak açık,
fiş yok · mavi = bağlandı / hazırlanıyor · yeşil nabız = şarj ediyor · sabit yeşil = dolu · amber = hata ya da sıcaklık. **Kapak:**
mikro servo (`ZONE_R SRV3`) ile motorlu; telefondan / 3B sayfadan “Şarj kapağını aç” ve fiş yaklaşınca açılır; `charge_flap` rig
özelliği aynı (servo henüz modellenmedi). **Sürüş kilidi:** fiş takılıyken `CHG_PRESENT` (Pi GPIO 22) `DRIVE_EN` hattını donanımdan
kapalı tutar, Pi de gazı sıfırlar. Korumalar: port girişinde 5 A sigorta (pil ara kartında), pimler kapak kapalıyken örtülü; port
pimlerinde pil gerilimi bulunduğu için güç pimi ara kartta ideal diyot / P‑MOSFET ile yalnız fiş takılıyken açılır (kısa devreye karşı).
LiPo uyarısı: gözetimsiz şarj etme, şişmiş ya da darbe almış pili şarj etme, şarj sırasında aracı yanmaz zeminde tut, şarj cihazının
hücre sayısı (3S) ve akım ayarını her seferinde doğrula, depolamada hücre başına 3,8 V. Konnektör ve şarj cihazı modeli seçilmedi
(sınıf tarifi); pim akımı ve mıknatıs kuvveti alınan parçada doğrulanmalı.

Görseller: `blender/v3/previews/20_iskelet.jpg`, `21_servis_v.jpg`, `22_burun_kaputu.jpg`, `23_arka_servis_sarj.jpg`,
`24_govde_parcalari.jpg`, `25_bolge_mimarisi.jpg`, derz yakın planları `28_derz_on_yakin.jpg`, `29_derz_arka_yakin.jpg`.

---

## Öneriler (karar öncesi kayıt)

Durum: **karar verildi, yukarıya bak** (2026-12-21). Bu bölüm karar öncesi önerilerin kaydıdır. Seçenekler gerçek v3 modelinin üstünde

Amaç: araç büyüdü (1:8, 57,6 × 32,5 × 14,5 cm), artık hareket eden ve açılan parçalar sığıyor. Üç kaynaktan fikir alındı:
F-22 Raptor (açılır yapılar ve kenar düzeni), dizüstü bilgisayarlar (servis kapağı), otomobiller (ECU ve teşhis fişi).
Daha önce çıkarılanlar (taret, dart, tavan kapağı mekanizması, vinç, duman, drone, projektör) geri önerilmedi.

## 1. Araştırma özeti

### F-22 Raptor

| Özellik | Ne yapıyor | Bizim için ders |
|---|---|---|
| İç silah bölmeleri | Ana bölme gövdenin altında, iki katlanır kapaklı; yan bölmeler hava girişlerinin dış yanında, birer füze. Kapak açılır, füze çıkar, kapak kapanır: bütün sıra birkaç saniye [1][2] | Kapak yalnız iş varken açık; açılma hızlı ve kısa |
| Testere dişli kenarlar | Kokpit, iniş takımı kapakları ve diğer açıklıkların kenarları zikzak; düz ek yeri bırakılmaz [3] | Kapak derzleri zikzak: hem görünüş, hem derzin “bilerek” orada olduğunu gösterir |
| Kenar hizalama | Kanat, kuyruk ve panel kenarları ortak birkaç açıya hizalı [4] | Kapak kenarları gövde fasetlerinin açısını izlemeli, rastgele dikdörtgen olmamalı |
| Hava freni | Ayrı fren paneli yok. YF-22'deki sırt freni kaldırıldı; fren işlevi dümenlerin dışa açılması, flaperonların inmesi ve kanatçıkların kalkmasıyla sağlanıyor [4][5] | Var olan yüzeyleri birlikte kullan: yeni parça eklemeden hareket |
| İtki yönlendirme | Dikdörtgen nozul, yunuslama ekseninde ±20° [4] | Kuyrukta iki lamelli “nozul” görsel olarak taklit edilebilir |
| Hava girişi kapakları | Uçuş bilgisayarı 14 yüzeyi yönetir; tahliye ve baypas kapakları da bunların içinde [5] | Küçük kapaklar ısıya göre kendiliğinden açılabilir |
| Bakım | Bakımın yaklaşık yarısı, panel açılırken bozulan kaplamanın onarımı; sık açılan paneller kaplamayı bozmadan sökülecek biçimde yeniden yapıldı [6][7] | Sık açılan yer ayrı, kolay kapak olmalı; her seferinde bütün gövdeyi sökmek en pahalı bakım |
| Teşhis | Bakımcı taşınabilir bakım bilgisayarını uçağa bağlar, arızayı okur, işi kaydeder [6][8] | Araçta tek bir bağlantı noktası, dizüstü tek kabloyla bağlanır |

### Dizüstü bilgisayar (Framework örneği)

- Alt kapak beş **tutsak** vidayla açılır (vida kapakta kalır, kaybolmaz); bellek ve disk doğrudan görünür [9].
- Her parça etiketli ve karekodlu; karekod o parçanın onarım kılavuzuna gider [9].
- Giriş-çıkış yuvaları modül: değiştirilebilir kartlar [9].
- Ders: en sık değişen şey (bizde SD kart, sigorta, fiş) tek kapağın altında, aletsiz ya da tek aletle; kapağın içinde harita.

### Otomobil: ECU ve teşhis fişi (OBD-II)

- Fiş standart: SAE J1962, 16 pin, sürücü tarafında ve sürücünün ulaşacağı yerde [10][11].
- Pinler: 16 batarya artısı, 4 şase, 5 sinyal şasesi, 6 ve 14 CAN veri yolu [10][11].
- Arıza kodu biçimi (SAE J2012): ilk harf sistemi söyler: **P** güç aktarma, **B** gövde, **C** şasi, **U** ağ; ikinci hane 0 ise herkese ortak, 1 ise üreticiye özel [12].
- RC dünyasında karşılığı: motor sürücüsünün ayar fişine takılan Bluetooth modülü; ayar ve kayıtlar telefondan okunur, ayar modunda gaz kilitlenir [13].
- Pi 5'te hazır bir seri konsol ucu var: iki HDMI arasında 3 pinli fiş, 115200 baud; ağ ve ekran olmadan açılış iletilerini verir [14].

## 2. Öneriler

Ölçüler modelden alındı; ağırlık, akım ve maliyet yaklaşık (parça başı mağaza fiyatı, doğrulanmadı). Zorluk 1 kolay, 5 zor.
Servolar mevcut 6 V / 8 A servo düşürücüsünden beslenir; servo kartında 16 kanalın 6'sı dolu (direksiyon, motor sürücüsü,
2 yüzgeç, hava freni, burun kalkanı).

### A. Hareketli yapılar (F-22 esinli)

| # | Öneri | Ne yapar | Yer | Servo | ≈ g | Akım | Zorluk | ≈ $ |
|---|---|---|---|---|---|---|---|---|
| H1 | **Yan sensör bölmesi kapakları** (önerilen) | IR alıcı ve mesafe sensörü pencerelerini zikzak kenarlı kapak örter; sürüşte 78° yukarı açılır. İşlev: mercek koruması + gizlilik modu | İki yan panel, üst faset, 11 × 1,8 cm | 2 × 9 g | 34 | hareket 0,4 A | 3 | 8 |
| H2 | Burun silah bölmesi | IR tabancasının önünde ortadan zikzakla ayrılan iki kanat; atıştan önce açılır, sonra kapanır | Burun, 2,3 × 2,2 cm | 1 × 9 g | 16 | 0,2 A | 4 | 5 |
| H3 | **Birleşik hava freni** | Yeni parça yok: sert frende hava freni 50° + iki yüzgeç 14°. Yalnız yazılım | Kuyruk (mevcut) | 0 | 0 | — | 1 | 0 |
| H4 | Kuyruk nozulu lamelleri | Kuyruk altında iki yatay lamel, gazla açılır, içi kırmızı yanar. Yalnız görsel | Kuyruk ortası, sonarın altı, 9 cm | 1 × 9 g | 22 | 0,2 A + 6 LED 0,36 A | 3 | 6 |
| H5 | Arka teker yuvası kapakları | Parkta arka tekerleri örter, hareketten önce açılır | Arka yuvalar, 12 × 8,5 cm | 2 × 13 g | 70 | 0,7 A | 5 | 14 |
| H6 | Soğutma panjurları | Kaputta güç düşürücülerinin üstünde 2 × 4 lamel; ısıya göre açılır. İşlev: soğutma | Kaput yanları | 1 × 9 g | 30 | 0,25 A | 3 | 6 |

Notlar:
- H3'ün aerodinamik katkısı küçük: hava freni paneli (15,6 × 5,6 cm, 50°) 10 m/s'de yaklaşık 0,5 N direnç üretir. Değeri görsel.
- H4 araç boyunu ≈ 2,5 cm uzatır ve teşhis seçeneği D2 ile aynı yeri ister.
- H5 açıkken her yanda ≈ 8,5 cm taşar; kapak kapalıyken gaz verilmesini engelleyen kilit şart. Önerilmez.
- H6'dan önce ölçüm: kapalı kabukta Pi ve düşürücüler gerçekten ısınıyor mu? Isınmıyorsa gereksiz.

### B. Servis kapakları

| # | Kapak | Erişilen | Açılma | Alet | ≈ g | Zorluk | ≈ $ |
|---|---|---|---|---|---|---|---|
| S1 | **Kaput servis kapağı** (önerilen) | Pi 5 (SD kart, USB, seri konsol ucu), güç kartı + 4 sigorta, iki LED düşürücüsü, servo düşürücüsü | Arka kenardan menteşeli, 62°; ön köşelerde 2 tutsak çeyrek tur kilit; destek çubuğu | Yok | 12 | 2 | 4 |
| S2 | **Güverte fiş kapağı** | Gövde kartının 14 fişi, ışık denetleyicisi, sensör kutusu | Mıknatıs + pim, yukarı çekilir | Yok | 4 | 1 | 1 |
| S3 | Şarj ve anahtar kapağı (modelde var) | Ana anahtar, şarj girişi; **ek:** dengeleme fişi → batarya yerinde şarj olur | Mıknatıs; alt kenardan menteşe önerilir | Yok | 3 | 1 | 2 |
| S4 | Sağ yan batarya kapağı | Batarya (yandan kızakla) | Alt kenardan menteşeli | Yok | 25 | 4 | 5 |
| S5 | Kuyruk servis paneli | Hava freni servosu, arka kamera, arka sonar, IR alıcı | Düz arkaya çekilir; 2 pim + 2 mıknatıs + 1 tutsak M3 | Alyan | 3 | 2 | 1 |

Notlar:
- Kaput, güverte ve kuyruk ortası zaten ayrı baskı parçaları: derz yeni değil, yalnız bağlantı biçimi değişiyor
  (yapıştırma yerine menteşe / mıknatıs / vida). Derzler panel kırımlarına denk geliyor, gövde fasetleri bozulmuyor.
- S1'de kaput LED zinciri ve LiDAR kablosu menteşe yanından ≈ 4 cm servis payıyla geçer (esnek silikon kablo).
- S4 sağ solungaç LED'lerini ve etek LED'ini böler, şasi yan korumasını keser. S3'teki yerinde şarj varsa çoğu zaman
  gereksiz; batarya değişimi için gövde kaldırılır. Önerilmez.
- S3 güvenlik: LiPo araç içinde şarj olur; yalnız dengeleme şarj cihazıyla, başında durarak, yanmaz zeminde.
- Her kapağın iç yüzüne harita etiketi (sigorta değerleri, fiş adları ve renkleri).

### C. Teşhis ve ekran

| # | Öneri | İçerik | Yer | ≈ g | Akım | Zorluk | ≈ $ |
|---|---|---|---|---|---|---|---|
| D1 | **Sağ yan teşhis kapağı** (önerilen) | Seri konsol (USB-C), 8 pinli teşhis fişi, 0,91″ durum ekranı, 3 LED, servis düğmesi | Sağ yan panel, sol şarj kapağının ikizi, 5,6 × 3 cm | 28 | 40 mA | 3 | 18 |
| D2 | Kuyruk altı teşhis kapağı | D1 ile aynı | Kuyruk ortası, sonarın altı | 28 | 40 mA | 3 | 18 |
| D3 | Kuyruk telemetri plakası | 1,3″ OLED (128 × 64): batarya, mod, arıza kodu; dışarıdan hep görünür | Arka kameranın solu | 8 | 25 mA | 2 | 6 |
| D4 | Güverte e-kâğıt ekranı | 2,13″ e-kâğıt: araç kapalıyken de son durumu gösterir | Güverte, sol yarı | 12 | yenilemede 8 mA | 3 | 16 |
| D5 | Kaput altı servis ekranı | 2″ renkli ekran: canlı sensör, arıza listesi, servo denemesi | Kaputun iç yüzü (S1 gerekir) | 15 | 60 mA | 2 | 8 |

## 3. Önerilen paket

| Sıra | Öğe | Neden | ≈ $ | ≈ g |
|---|---|---|---|---|
| 1 | S1 Kaput servis kapağı | En sık gereken her şey (SD kart, sigorta, Pi) gövde sökülmeden; parça zaten ayrı | 4 | 12 |
| 2 | S2 Güverte fiş kapağı (+ S3'e dengeleme fişi) | Gövde sökümü buradan başlar; yerinde şarj batarya kapağını gereksiz kılar | 3 | 7 |
| 3 | D1 Sağ yan teşhis kapağı | “Sol enerji, sağ veri”: tek standart yer; Pi kapalıyken de konsol ve arıza kodu | 18 | 28 |
| 4 | H1 Yan sensör bölmesi kapakları | F-22'ye en çok benzeyen hareket ve gerçek işlev (mercek koruması) | 8 | 34 |
| 5 | H3 Birleşik hava freni | Bedava; kuyruk tek bir bütün gibi hareket eder | 0 | 0 |

Toplam ≈ 33 $, ≈ 80 g, 2 servo kanalı (16'nın 8'i dolar). Servo düşürücüsüne en kötü durumda ≈ 1,3 A ek (iki mikro servo
aynı anda kilitlenirse); kapaklar mod geçişinde açıldığı için direksiyon yüküyle çakışması kısa.

Sonraya bırakılanlar: H6 (önce ısı ölçümü), D3 ya da D5 (ikinci ekran isteğe bağlı), H4 (D2 seçilmezse). Önerilmeyenler:
H5 ve S4 (yukarıdaki notlar), H2 (parçalar 1:8'de çok küçük).

## 4. Elektronik düzeni: gerçek araç → Zifyr

| Gerçek araç | Zifyr | Görev |
|---|---|---|
| Ana bilgisayar / ağ geçidi | Raspberry Pi 5 | Sürüş mantığı, asistan, kameralar, pano; arıza kodlarını toplar ve saklar |
| Gövde kontrol modülü (BCM) | Işık denetleyicisi (ESP32-S3) | LED zincirleri, durum ekranı ve LED'leri; Pi'den bağımsız kalp atışı izler |
| Aktüatör sürücüsü | Servo kartı (PCA9685) | Direksiyon, motor sürücüsü sinyali, kapak ve kanat servoları |
| Motor kontrol ünitesi | Motor sürücüsü (ESC) + hall sensörü | Tahrik |
| Batarya yönetimi | Akım / gerilim sensörü (INA226) | Gerilim, akım, harcanan enerji |
| Sigorta kutusu | Güç kartı (4 sigorta) | Pi, LED hattı A, LED hattı B, servo hattı |
| Gövde konnektör bloğu | Gövde kartı (14 fiş) | Gövde ile kat arasındaki tek ayrılma yeri |
| Teşhis fişi (OBD-II) | Sağ yan teşhis kapağı (D1) | Konsol + teşhis fişi |
| Arıza lambası (MIL) | Arıza LED'i + durum ekranı | Kod varsa yanar |
| Dondurulmuş kare (freeze frame) | Arıza anı kaydı | Kod oluştuğu andaki gerilim, akım, hız, mod, sıcaklık |
| Hazırlık testleri | Açılış özdenetimi | Her açılışta: veri yolu → sensörler → servolar → LED'ler |
| Servis modu | Servis modu | Motor kilitli, parçalar tek tek denenir |

Veri yolu: araçta CAN yok; kartlar I2C ve USB ile bağlı. Teşhis fişinde iki pin ileride CAN (ya da RS-485) için
ayrıldı, şimdilik boş.

## 5. Teşhis kapağının içi

### Seri konsol (USB-C)

USB-C yuvası → içeride USB–seri köprüsü → Pi 5'in 3 pinli hata ayıklama ucu (115200 baud, 8N1). Köprü dizüstünden
beslenir: araç kapalıyken takılıp açılış baştan izlenebilir. Dizüstünde ek sürücü gerekmez; ağ ya da SD kart bozulsa
da çalışır. Köprünün 5 V'u araca **bağlanmaz** (yalnız RX, TX, şase): dizüstü aracı beslemeye çalışmaz.

### 8 pinli teşhis fişi (taslak)

Kilitli yuvarlak fiş (GX12-8 sınıfı): tek yönde takılır, vidayla kilitlenir, panel deliği 12 mm.

| Pin | Sinyal | Not | OBD-II karşılığı |
|---|---|---|---|
| 1 | Batarya + (anahtardan sonra) | 9,9–12,6 V; 1 A kendini kuran sigorta | 16 |
| 2 | Güç şasesi | | 4 |
| 3 | Sinyal şasesi | | 5 |
| 4 | +5 V (Pi hattı) | ölçüm için; 0,5 A kendini kuran sigorta | — |
| 5 | Pi seri veriş (TX) | 3,3 V; 1 kΩ seri direnç | 7 (K hattı benzeri) |
| 6 | Pi seri alış (RX) | 3,3 V; 1 kΩ seri direnç | — |
| 7 | Veri yolu A (yedek) | ileride CAN-H / RS-485 A | 6 |
| 8 | Veri yolu B (yedek) | ileride CAN-L / RS-485 B | 14 |

Koruma: fiş tek yönde girer (ters takılamaz); güç pinleri sigortalı; seri hatlarda seri direnç; kapak kapalıyken
toz girmez. Şarj dengeleme uçları bu fişte **yok**: sol şarj kapağında, şarj cihazının kendi fişiyle.

Daha sade seçenek: yalnız USB-C konsol (8 pinli fiş olmadan). Gerilim ölçümü ve ileride veri yolu gerekmeyecekse
yeterli; ≈ 8 $ ve 12 g daha az.

### Durum ekranı, LED'ler, düğme

- 0,91″ ekran şeridi (128 × 32): iki satır, ör. `11,4 V  %78` / `KOD YOK` ya da `C-021 SONAR ÖS`.
- 3 LED: güç (sabit), kalp atışı (Pi çalışıyorsa saniyede bir), arıza (uyarıda sabit, kritikte yanıp söner).
  Renk tek başına anlam taşımaz: her durumun yanma biçimi farklı ve kod ekranda yazar.
- Hepsi ışık denetleyicisinden sürülür: Pi açılmasa da “Pi yanıt vermiyor” kodu görünür.
- Servis düğmesi: 2 sn basılı → servis modu; tekrar 2 sn → çıkış.

### Servis modu

Giriş: servis düğmesi, Pi panosu ya da oyun kolunda iki düğmeye birlikte 2 sn. Çıkış aynı yollarla ya da 10 dk
hareketsizlikte.

- Motor sürücüsüne gaz gitmez (tekerler dönmez); direksiyon ve eklentiler serbest.
- Kapak ve kanatlar tek tek açılıp kapanır; her LED zinciri sırayla yanar.
- Sensörlerin canlı değerleri panoda (ve varsa D5 ekranında).
- Kayıtlı kodlar listelenir, tek tek ya da toplu silinir.
- Araç LED'leri yavaş kehribar nabız: servis modunda olduğu dışarıdan anlaşılır.

## 6. Arıza kodu taslağı

Biçim `H-NNN`: harf sistemi (P güç ve tahrik, C şasi ve algı, B gövde: ışık ve eklenti, U ağ), ilk hane alt grup.
Önem: **K** kritik (araç durur), **U** uyarı (sürüş kısıtlı), **B** bilgi. “Algılama” sütunu kodun bugün ölçülebilir
olup olmadığını söyler.

| Kod | Anlam | Önem | Algılama |
|---|---|---|---|
| P-010 | Batarya düşük (< 10,5 V) | U | akım / gerilim sensörü |
| P-011 | Batarya kritik (< 9,9 V): motor kesilir | K | akım / gerilim sensörü |
| P-013 | Pil çok sıcak (≥ 60 °C): sürüş kilitli | K | pil NTC’si |
| P-021 | Aşırı akım (30 sn ortalama > 30 A ya da 15 sn > 50 A): gaz kısıldı | U | akım / gerilim sensörü |
| P-030 | Motor sürücüsü hazır değil | K | dolaylı (hall sensöründe hız yok) |
| P-031 | Gaz var, teker dönmüyor (kilitlenme) | K | hall sensörü |
| P-040 | Pi beslemesi düşük | U | Pi'nin kendi düşük gerilim bayrağı |
| P-041 | Pi sıcak (> 80 °C) | U | Pi sıcaklık sensörü |
| P-050 / P-051 | LED hattı A / B akım sınırına takıldı | B | yazılım hesabı (ölçüm değil) |
| P-053 | Motor güç anahtarı kapanmıyor: pili ayır | K | güç kartı |
| P-052 | Servo hattı 6 V yok | K | şimdilik yok: gerilim bölücü gerekir |
| C-010 | Direksiyon servosu yanıt vermiyor | K | direksiyon komutu değişince servo akımı görülmez (GÜÇ KARTI U11; ölçüm takılıysa, koruma.md § 5) |
| C-021…C-024 | Sonar yanıt vermiyor (ön sol, ön orta, ön sağ, arka) | U | yankı zaman aşımı |
| C-031 / C-032 | Yan mesafe sensörü yok (sol / sağ) | U | I2C yanıtı |
| C-040 | LiDAR verisi yok | U | veri akışı |
| C-051…C-054 | Kamera yok (ön, arka, sol, sağ) | U | USB |
| B-021 / B-022 | Yüzgeç konuma ulaşmadı (sol / sağ) | B | şimdilik yok |
| B-030 | Hava freni konuma ulaşmadı | B | şimdilik yok |
| B-040 | Burun kalkanı konuma ulaşmadı | B | şimdilik yok |
| B-050 / B-051 | Yan bölme kapağı açılmadı (sol / sağ): yan sensörler devre dışı | U | kapakta mıknatıs anahtarı (H1 ile) |
| B-060 | Kaput açık: sürüş kilitli | U | kaputta mıknatıs anahtarı (S1 ile) |
| B-061 | Güverte kapağı yerinde değil | U | mıknatıs anahtarı (S2 ile) |
| U-001 | I2C veri yolu kilitli | K | Pi |
| U-010 | Servo kartı yanıt vermiyor | K | I2C yanıtı |
| U-011 | Akım / gerilim sensörü yanıt vermiyor | U | I2C yanıtı |
| U-020 | USB dağıtıcı yok | U | USB |
| U-021 | Işık denetleyicisi yanıt vermiyor | U | USB seri |
| U-022 | Pi yanıt vermiyor (ışık denetleyicisi görür) | K | kalp atışı |
| U-030 | Kumanda bağlantısı koptu (> 0,5 sn): araç durur | K | pano / oyun kolu |

Kapak anahtarları (B-050…B-061) 3 mm'lik mıknatıs anahtarı ile: kapaktaki mıknatıs zaten var, anahtar başına ≈ 0,5 $.

## 7. Açık sorular (karar)

1. **Hareketli yapı:** H1 (yan sensör bölmesi) uygun mu, yoksa görsel etkisi daha büyük olan H4 (kuyruk nozulu) mu?
   İkisi birlikte de olur (3 servo); H4 seçilirse teşhis kapağı sağ yanda (D1) kalmalı.
2. **Kaput:** servis kapağı olarak menteşelensin mi? Menteşe arka kenarda (ön kalkar) önerildi.
3. **Teşhis fişi:** USB-C konsol + 8 pinli fiş mi, yalnız USB-C mi?
4. **Teşhis yeri:** sağ yan (D1) mı, kuyruk altı (D2) mı?
5. **Ekran:** kapağın içindeki 0,91″ şerit yeterli mi; dışarıdan görünen bir ekran (D3 kuyruk plakası ya da D4
   e-kâğıt) da istenir mi?
6. **Batarya:** yerinde şarj (S3 + dengeleme fişi) kabul mü, yoksa batarya her seferinde çıkarılıp dışarıda mı şarj
   edilecek? İkincisinde batarya erişimi yeniden düşünülmeli (S4 ya da gövdenin daha hızlı kalkması).
7. **Soğutma panjuru (H6):** önce kapalı gövdede sıcaklık ölçülsün mü?
8. Belgelerde 14. parça “güverte kapağı” diye geçiyor; modeldeki 14. parça sol yandaki şarj kapağı (`body_hatch`),
   güverte tek parça (`body_deck`). S2 seçilirse güvertenin kendisi kapak olur ve ad tutarlı hale gelir; seçilmezse
   metin düzeltilmeli.

## Kaynaklar

1. [Power & Motion: F-22 silah bölmesi kapaklarının hidroliği](https://www.powermotiontech.com/applications/aerospace/article/21883505/hydraulics-efficiently-operate-weapon-bay-doors-on-f-22-raptor)
2. [MiGFlug: iç silah bölmesi nasıl çalışır](https://migflug.com/afterburner/how-internal-weapons-bay-works-stealth-fighter-f-22-f-35-ejector-launcher/)
3. [HowStuffWorks: F/A-22 Raptor (testere dişli kenarlar)](https://science.howstuffworks.com/f-22-raptor3.htm)
4. [Wikipedia: Lockheed Martin F-22 Raptor](https://en.wikipedia.org/wiki/Lockheed_Martin_F-22_Raptor)
5. [FlightGlobal: uçuş yönetim sistemi ve fren işlevi](https://www.flightglobal.com/balancing-act/382.article), [ortak modüller](https://flightglobal.com/common-modules-take-control/380.article)
6. [Lockheed Martin: F-22 Sustainment](https://www.lockheedmartin.com/en-us/who-we-are/business-areas/aeronautics/sustainment/f-22-sustainment.html)
7. [ABD Hava Kuvvetleri (ACC): LO, how the F-22 gets its stealth](https://www.acc.af.mil/News/Features/Display/Article/662259/lo-how-the-f-22-gets-its-stealth)
8. [GlobalSecurity: F-22 destek sistemi (taşınabilir bakım bilgisayarı)](https://www.globalsecurity.org/military/systems/aircraft/f-22-sys-supt.htm)
9. [iFixit: Framework Laptop sökümü](https://www.ifixit.com/News/51614/framework-laptop-teardown-10-10-but-is-it-perfect), [Framework 12](https://www.ifixit.com/News/111201/tough-tiny-and-totally-repairable-inside-the-framework-12)
10. [SAE J1962: teşhis fişi](https://saemobilus.sae.org/content/J1962_201207)
11. [NI: CAN OBD-II kablosu pinleri](https://ni.com/en/support/documentation/supplemental/18/specifications-for-the-can-obd-ii-cable.html), [OBD Innovations: J1962 pin dizilimi](https://obdinnovations.freshdesk.com/support/solutions/articles/36000025322-16-pin-obd2-j1962-connector-pigtail-pin-out-wiring-colors)
12. [SAE J2012: arıza kodu tanımları](https://saemobilus.sae.org/content/J2012_201612), [UDS belgeleri: DTC](https://uds.readthedocs.io/en/latest/pages/knowledge_base/dtc.html)
13. [Hobbywing OTA Programmer](https://hobbywing.com/en/products/ota-programmer23)
14. [Raspberry Pi: hata ayıklama fişi belirtimi](https://datasheets.raspberrypi.com/debug/debug-connector-specification.pdf), [Debug Probe belgeleri](https://www.raspberrypi.com/documentation/microcontrollers/debug-probe.html)

Doğrulanamayanlar: silah bölmesi kapaklarının açılma süresi için resmî bir rakam bulunamadı (kaynaklar “birkaç saniye”
diyor); F-22'de sık açılan paneller için ayrı bir tasarım kuralı bulunamadı (yalnız sonradan yapılan iyileştirme).
