# Fiziksel ekler

On beş ek: acil durdurma düğmesi, yumuşak ön tampon, takip etiketi yuvası, şarj istasyonu, taşıma çantası, aletsiz pil değişimi, az vidalı alt taban, çeki kancası ve römork, alt kızak, çamur paçalığı, kaldırma tutamakları, kaput içi ışığı, kamera koruma camı, ikinci lastik takımı, yedek parça kutusu.
Hepsi çizimdir; parça alınmadı, basılmadı. **(T)** = tahmin, gerçek parçayla ölçülecek. Fiyatlar 23.12.2026’da sayfada görüldü.

| Ek | Aracın üstünde | Basım | Basım süresi (T) | Alınacak parça | Görülen fiyat |
|---|---|---|---|---|---|
| Acil durdurma | güverte kapağında Ø33 mm ağız, içinde kırmızı düğme | PETG 10 g | 0,8 sa | 16 mm, 2 NC, mandallı düğme | IDEC XA1E-BV3U02R: 2 adet 97,50 USD |
| Yumuşak tampon | görünmez | TPU 95A 13 g | 1,5 sa | – | – |
| Etiket yuvası | görünmez | PETG 6–10 g | 0,7 sa | takip etiketi | 699–1.599 TL |
| Şarj istasyonu | ayrı | PETG ya da ASA ≈ 750 g (3 g’ı kırmızı), TPU 11 g | 54 sa | 6 × M4x12 + 2 × M4x20 + 8 somun, 1 × M4x40 + fiberli somun, 1 × M3x20, 4 × M3x10 | görülmedi |
| Çanta | ayrı | – | – | kutu ya da sert çanta + köpük | kutu 1.899 TL; sert çanta 13.500 TL (tükenmiş); köpük ayrıca |
| Pil beşiği | görünmez | PETG 12 g (yedek pil başına bir tane) | 1 sa | 2 × 20 mm cırt kemer | görülmedi |
| Alt taban | görünmez | yeni parça yok, 6 vida eksildi | – | – | – |
| Çeki kancası | takılı değilken yalnız altta iki vida başı | PETG 14 g | 1 sa | 2 × M3x10, M4x20 + kelebek somun, 1,75 mm PLA filament | görülmedi |
| Römork | ayrı | PETG ≈ 80 g | 4 sa | Ø57 mm model uçak tekeri (çift), Ø4 mm mil, 4 bilezik | teker çifti [9,69 £](https://wheelspinmodels.co.uk/i/dubro-214in-super-lite-wheels-57mm-1-pair-per-379810/) |
| Alt kızak | alttan bakınca görünür, yandan görünmez | PETG 20 g, somun plakaları 4 g | 1 sa | 4 × M3x8 havşa, 4 M3 insert | görülmedi |
| Çamur paçalığı | tekerlerin arkasında 6,5 mm sarkan dört siyah şerit | TPU 95A 7 g | 0,7 sa | – | – |
| Kaldırma tutamakları | altta dört parmak cebi | PETG 34 g | 2 sa | 4 × M3x10 | görülmedi |
| Kaput içi ışığı | görünmez | – | – | yok: LED şeridinden artan 8 piksel, 3 kısa tel | – |
| İkinci lastik takımı | takılı takımın yerine | – | – | 4 × dişli GT lastik, Ø98 × 41 mm, 17 mm altıgen | çifti 24,99 USD, takım 49,98 USD |
| Yedek parça kutusu | ayrı, çantada | PETG 109 g | 5 sa | aşağıdaki liste | aşağıda |
| Kamera koruma camı | bugünkü iki camın yeri, dış görünüş aynı | PETG < 1 g (4 mandal) | 0,1 sa | 1 mm polikarbonat, 4 × M2x4, buğu önleyici | görülmedi (cam) |

Çizim: `blender/v3/src/ekler.py`, `sasi.py` (pil beşiği), `alt_taban.py`, `stand.py`, `ceki.py`, ölçüler `fiziki_olcu.py`. STL: `blender/v3/stl/fiziki/`. Köpük şablonu: `cizimler/canta/`.
Görüntü: [gövde](cizimler/fiziki/govde.jpg), [güverte açık](cizimler/fiziki/guverte-acik.jpg), [tampon içi](cizimler/fiziki/tampon-ici.jpg), [şarj istasyonu](cizimler/fiziki/istasyon.jpg), [pil beşiği](cizimler/fiziki/pil-besigi.jpg), [alt taban](cizimler/fiziki/alt-taban.jpg), [römork](cizimler/fiziki/romork.jpg), [çeki kancası](cizimler/fiziki/ceki-kancasi.jpg), [alt kızak](cizimler/fiziki/alt-kizak.jpg), [paçalık](cizimler/fiziki/pacalik.jpg), [tutamaklar](cizimler/fiziki/tutamak.jpg), [kaput içi ışığı](cizimler/fiziki/kaput-isigi.jpg).

## 1. Acil durdurma

**Yer.** Güverte kapağının orta ekseni (x 0, s 36,4): ANA KART ile Pi arasındaki boş sütun. İki yandan aynı uzaklıkta.
Baş, gövde yüzeyinin 1,2 mm altında durur: avuçla ya da çarpmayla basılmaz, parmakla basılır.
Düğme T2 kirişine bağlı brakettedir. Kapağa kablo gitmez, kapak bugünkü gibi açılır. Braketteki yaka, ağızdaki 2 mm aralıktan içeri bakışı ve damlayan suyu keser; dibinde Ø3 tahliye deliği var.

**Kullanım.** Bas: motor gücü kesilir, düğme basılı kalır. Yeniden kurmak için güverte kapağını aç, başı çevir, sonra panelden “Sürüşü aç” de.
Başı çevirmek tek başına aracı çalıştırmaz. Pi, ESP32, ışıklar ve kameralar hep açık kalır.
Uzaktaki hareketli aracı durdurmanın yolu yine kumandadır; bu düğme aracın başındayken, yazılım yanıt vermediğinde içindir.

**Fren yok.** Güç kesilince ESC freni de gider: araç serbest yuvarlanır, yokuşta durmaz. 3 m/s’den düz zeminde ≈ 6 m (T, yavaşlama 0,7 m/s²).
Direksiyon servosu da darbesiz kalır (aynı `OE` hattı). Düğmeye tekerler yerdeyken basarsan aracı elinle tut.

### 1.1 Kartlı araç: iki bağımsız kesme

```
74AHCT125 ─100 Ω─ ESC_PWM_HAM ─ X10-1 ─[NC-A]─ X10-2 ─ ESC_PWM ─ X0-7 ─► GÜÇ KARTI darbe algılayıcısı ─► Q17 ─► Q6 ─► Q2 ─► ESC’nin pili
3,3 V ─220 Ω────── V3_ESTOP ─── X10-3 ─[NC-B]─ X10-4 ─ ESTOP_OK ─► Schmitt ─► kilit (74LVC1G74) ─► Q6 ─► tamponun OE yolu
```

- **NC-A** gaz sinyalini fiziksel koparır. Darbe gelmeyince GÜÇ KARTI Q2’yi kapatır, ESC’nin pili **82–259 ms’de** kesilir. Hat 5 V’ta takılı kalırsa en çok 0,90 sn.
- **NC-B** kilidi siler ve ESP32’ye haber verir. Kilit silinince ESP32 ne derse desin tampon açılamaz.
- Kablo koparsa ya da X10 çıkarsa iki yol da “basılı” gibi davranır: araç yürümez.
- **Yeniden kurma:** düğme bırakılmış olmalı **ve** sürücü aracı yeniden açmalı. Düğmeyi bırakmak tek başına bir şey başlatmaz; ESP32 önce Pi’den “izin yok”, sonra “izin var” görür, ardından 3 sn nötr bekler. Düğme basılıyken panel “Acil durdurma düğmesini bırak, sonra yeniden aç” der.
- **Her sürüşten önce dene:** düğmeye bas, ekranda “acil durdurma düğmesi basılı” yazmalı. Yazmıyorsa NC-B yapışmış olabilir; sürme.

| Tek arıza | Ne olur |
|---|---|
| NC-A yapışık | kilit tamponu kapatır, darbe biter, ESC’nin pili kesilir |
| NC-B yapışık | darbe koptuğu için ESC’nin pili kesilir ve ESP32 güç kaybını görüp tutar. **Kalan risk:** ≈ 0,5 sn’den kısa basışta ESC_P kapasitörde kalabilir, araç basılı gazla sürebilir. Denemeyle yakalanır |
| Kilit ya da Schmitt “açık” kalmış | NC-A yine keser |
| Q2, Q6, Q17 ya da algılayıcı “açık” kalmış | darbe kesilir ama ESC beslenir; motor sinyalsiz kalır. 5 sn sonra `P-055`, sürüş kilitlenir |
| `OE` tamponu bozuk, darbe sürüyor | NC-A koparır |
| ESP32 takılmış, darbe sürüyor | düğme iki yoldan da keser |

### 1.2 Devre: kartlara işlendi (28 Aralık 2026)

**Hesaplandı ve çizildi; kart üretilmedi, uzman bakmadı, masada denenmedi.** Köşe hesapları `elektrik/kesme_hesap.py`, sınırları `elektrik/test_kesme.py`. Uzmanın bakacağı liste: [`elektrik/kicad/README.md`](elektrik/kicad/README.md#uzman-denetimi-esc-gücünün-kesilmesi).

- **ANA KART:** X10 JST PH-5, **dik** fiş (`B5B-PH-K`; yatık olana yer yok): 1 `ESC_PWM_HAM`, 2 `ESC_PWM`, 3 `V3_ESTOP`, 4 `ESTOP_OK`, 5 `GND`. 12 cm, 26 AWG, burulmuş. Ayrıntı [`ana-kart-sema.md`](elektrik/ana-kart-sema.md#acil-durdurma-x10-ve-kilit).
- **GÜÇ KARTI:** darbe algılayıcısı ve Q17, ayrıntı [`guc-karti-sema.md` 2.13](elektrik/guc-karti-sema.md#213-esc-gücü-yalnız-gaz-darbesi-varken-algılayıcı-ve-q17).

**İlk taslakta yanlış olanlar**

| Taslak | Şimdi | Neden |
|---|---|---|
| 46–135 ms; takılı hatta 0,29–0,49 sn | 82–259 ms; ≤ 0,90 sn | eşik altı akım, sıcaklık ve C158’in de boşalması sayılmamıştı |
| `ESTOP_OK` RC süzgeçten doğrudan 74LVC1G74’e | araya 74LVC3G14 Schmitt | yonganın girişi yavaş kenar kabul etmez (≤ 10 ns/V) |
| Q_K sürüş çıkışı ile GPIO 47 arasında, ayrı yolda | Q1–Q2 zincirine seri (Q6) | tek arıza öbür izinleri atlamasın |
| X10-3’te çıplak `V3_ANA` | 220 Ω ardında `V3_ESTOP` | ezilen kablo 3,3 V’u çökertip aracı kapatırdı |

**Düğmesiz kullanım: köprü fişi.** X10 boşsa araç yürümez. Düğme takılmadan sürülecekse PH-5 dişi gövdeye iki kısa tel tak: **1–2 ve 3–4**. Üstüne “DÜĞME YOK” yaz. 1–3 ya da 2–4 köprülenmez.

**Yan etki.** ESC yalnız darbe varken beslenir. Kart önce 3 sn nötr darbe verir: ön dolum ve ESC açılışı bu süreye sığmalı; ESC’nin gerçek açılış süresi ölçülecek (T).

X10 fişi ve kablosu modelde: 11 cm, düğmenin uçlarına lehimli, T2 kirişinin yanından ana karta iner, iki klipsle tutulur. Yeri: kart ekseninde 1. bacak (31,25; 30,0), beşinci (31,25; 38,0); gövde 6 mm, takılı 8 mm. Eski taslaktaki ölçü (yatık) geçersiz.

### 1.3 Hazır modüllü ilk araç

GÜÇ KARTI yokken aynı düğme bir araç rölesini tutar. Bıraksan da röle, KUR düğmesine basılana dek çekmez.

```
Pil + ─ sigorta ─┬─ röle kontağı (30–87) ──┬─ ESC +
                 └─ KUR (anlık) ─ 10 Ω 10 W ┤
                                  ESC + ─ [NC-B] ─ röle bobini ─ GND
Alıcı / PCA9685 sinyali ─ [NC-A] ─ ESC sinyali
```

1. Röle: TE F7 (V23134J1052D642), 12 V, 70 A (23 °C) / 50 A (85 °C), bobin 90 Ω, çekme 7,2 V. 7,93 £ + KDV görüldü. Küp 26 × 26 × 25 mm, uçlar +17 mm.
2. NC-A sinyal teline, NC-B bobine seri. ESC + yalnız röleden geçer; ana sigorta ondan önce kalır.
3. Pili tak, KUR’a 1 sn bas: 10 Ω üzerinden ESC kondansatörleri dolar, röle çeker ve kendini tutar.
4. Dene: tekerler havada, düşük gazda bas. Motor hemen boşa düşmeli. Başı çevir: motor **çalışmamalı**. Sonra düğmenin bir telini çek: yine kesmeli.
5. Bobine paralel çıplak diyot takma, bırakmayı yavaşlatır; dirençli röle (HFV15-…-R sınıfı) ya da 680 Ω kullan.
6. Araç yuvarlanırken başı çevirme: motorun ürettiği gerilim röleyi tutabilir. Önce dursun.

**Düğme seçimi.** IDEC XA1E-BV3U02R: baş Ø29, panel üstü 20,6, arkası 19,5 mm; en düşük yük 5 V 1 mA ([veri sayfası](https://www.mouser.com/datasheet/2/650/SAPEN01A_D005D058_X-3473381.pdf), [fiyat](https://www.onlinecomponents.com/en/idec-corporation/xa1ebv3u02r-43773644.html)). Bu satıcı “üretimi bitti” diyor; yerine geçen kod sorulmalı.
Omron A165E-S-02 (33,99 USD) alma: okunan veri sayfasında 2 NC sürümün en düşük yükü 150 mA, sinyal kontağına uymaz. Türkiye’de okunabilen uygun fiyat bulunamadı.

## 2. Yumuşak ön tampon

`body_bumper_F`’in iç yüzüne yapışan üç TPU 95A bölge: orta alt (51 mm) ve iki kanat (34’er mm). 2 mm taban, 1,2 mm kaburga, 15 mm derinlik.
Dış yüz, derz ve renk değişmez. Panelle birlikte takılır; bozulursa panel yenisiyle aynı derzden değişir.
Poliüretan yapıştırıcı, 2 mm fitil. Kamera, IR penceresi, iki orta park sensörü ve ışık şeridinin önü boştur.

**Ne yapar, ne yapmaz.** Panel çatladığında parçayı tutar ve alt kenardan gelen hafif çarpmayı yayar. Aracı duvardan tek başına korumaz:
≈ 5,7 kg araç 1 m/s’de 2,9 J, 2 m/s’de 11 J taşır. 15 mm’nin 9 mm’si ezilirse ortalama kuvvet ≈ 320 N ve ≈ 1.270 N (T).
**Burun dayaması** (`burun_dayama`) yükün yolunu düzeltir: tampon ezilince iki kısa kol kuvveti gövde direklerine değil, şasi tamponuna ve ön diferansiyel kutusuna verir.
Hesapta direk boynu 1 m/s’de 29 yerine 14 MPa görür (sınır 20). 2 m/s’de 114 yerine 55 MPa olur, yani direk yine kırılır: hesapta sınır ≈ 1,2 m/s (T, denenmedi).
Dayama şasiyle kalır, gövdeyle sökülmez. Ölçüsü modeldeki genel tampona göredir; şasi gelince yeniden ölçülür.
Kamera ve ışık hizasında (z ≈ 38 mm üstü) katman yoktur. Asıl koruma hız sınırı ve park sensörleridir.
Seçenek: `body_bumper_F` STL’si değişmeden TPU 95A’dan basılabilir. Daha çok esner, ama boyası ve derz düzgünlüğü denenmedi.

## 3. Takip etiketi

Güverte kapağının iç yüzünde, solda (x −4,0, s 39,6). Kapak kapalıyken görünmez, kapağı iki M2 vidadır.
Üstünde yalnız 3 mm PETG var; karbon borular ve kat levhası altında kalır. Kapağı metalik ya da karbonlu boyayla / filamentle kaplama.
İki yuva STL’si: `yuvarlak` (Ø32 × 8) ve `uzun` (52,4 × 28,8 × 8). Modelde yuvarlak durur.

| Etiket | Ölçü (mm) | Pil (CR2032) | Telefon | Görülen fiyat | Yuva |
|---|---|---|---|---|---|
| [AirTag](https://www.apple.com/tr/airtag/) (2026) | Ø31,9 × 8 | > 1 yıl | iPhone, iOS 26 | 1.599 TL | yuvarlak |
| [Galaxy SmartTag2](https://www.samsung.com/tr/business/mobile-accessories/galaxy-smarttag2-black-ei-t5600bbegtr) | 52,4 × 28,8 × 8 | 500 gün | yalnız Galaxy | 1.599 TL | uzun |
| Moto Tag 2 | Ø31,9 × 8 | 600 güne kadar | Android 9+ | 40 € (haber) | yuvarlak |
| Hoco E101 | Ø32 × 7 | 6–8 ay | iPhone ya da Android | 699 TL | yuvarlak + 1 mm sünger |
| SmartTag3 / Chipolo POP | 31 × 31 × 8,2 / Ø38,8 | 550 gün / 1 yıl | Galaxy / ikisi | TR’de görülmedi | sığmaz |

**Öneri:** iPhone varsa AirTag, Android’de Moto Tag 2. Etiket ana pile bağlı değildir; araç kapalıyken ve pil çıkıkken çalışır.

**İzinsiz takip uyarısı.** Etiket sahibinden ayrı, başka biriyle hareket ederse o kişinin iPhone’u ya da Android’i uyarır; etiket bir süre sonra ses de çıkarır ([Apple](https://support.apple.com/en-us/guide/personal-safety/ips139b15fd9/web), [Google](https://support.google.com/android/answer/13658562)).
Aracı ödünç verirken etiketi o kişiyle paylaş. Hoparlörü sökme: Google bunu yasaklıyor.
Etiket kaybolan aracı bulmak içindir; hırsız da uyarı alır, gizli izleyici değildir.

## 4. Şarj istasyonu

![Şarj istasyonu, arkadan](cizimler/fiziki/istasyon.jpg)

[Yandan](cizimler/fiziki/istasyon-yan.jpg) · [fiş ve kapak](cizimler/fiziki/istasyon-uc.jpg) · [fişin kablosu](cizimler/fiziki/istasyon-kablo.jpg) · [boş, kol açık](cizimler/fiziki/istasyon-bos.jpg). Şarj cihazı maket, ölçüsü gerçek.

Araç şasi tabanından taşınır, dört teker masadan 40 mm yukarıda boştadır. Mat siyah gövde, koyu gri kol ve tabla, tek kırmızı: fişin tutamağı.
Dokuz PETG parça + iki çift TPU ped; her parça 220 mm tablaya sığar (en büyüğü 218 × 205 mm). Masada araçla birlikte ≈ 78 × 33 cm yer ister.

- **Şarjın başında dur. Kimse yokken, uyurken ya da evden çıkarken şarj etme.** Bitince fişi çek. Aynı uyarı cihazın önünde kazılı: “ŞARJDA BAŞINDA DUR”.
- **Kırmızı tutamak:** ters giden bir şey varsa bunu kaldır; fiş ayrılır, şarj kesilir. Pil yanıyorsa dokunma, uzaklaş.
- İstasyonu yanmaz zemine koy (seramik, taş); çevresinde 50 cm boş kalsın. Basılı plastik yanar, istasyon yangın önlemi değildir.
- PLA kullanma: şarj ve güneş ısısında akar. PETG ya da ASA.

| Parça | Ne yapar | Basım (T) |
|---|---|---|
| `stand_on`, `stand_arka` | kırık yüzlü dört ayak ve omurga; kısa dayamalar aracı yerinde tutar | 147 + 168 g, 22 sa |
| `stand_direk` | ara parça: fiş kolunu 40 mm yükseltir, kablo kanalı | 149 g, 11 sa |
| `stand_yatak`, `stand_kol`, `stand_uc`, `stand_tutamak` | **fiş kolu modülü:** yatak, dönen kol, yüzer uç, kırmızı tutamak | 57 g, 4 sa |
| `stand_rihtim`, `stand_tabla` | 12° eğik cihaz tablası, altında **boş** kese yeri, önünde kablo tarağı | 229 g, 16 sa |
| `stand_ped_on`, `stand_ped_arka` | TPU 95A ped | 11 g, 1 sa |

**Şarj cihazı.** Tabla iMAX B6AC sınıfına göre: [135 × 144 × 36 mm](https://www.tindie.com/products/tingtingcin/imax-b6ac-80w-smart-balance-charger-with-built-in/), [749 g](https://www.direnc.net/b6ac-lipo-pil-sarj-aleti-80w). Yanları ve altı açık: fan ve fişler kapanmaz. Başka cihaz alırsan yalnız `stand_tabla` değişir (`stand.py` → `CIHAZ`).
**LiPo kesesi.** Tablanın altına yalnız boş kese dörde katlanıp girer (150 × 130 × 16 mm (T)). Pili araçtan çıkarıp şarj edeceksen keseyi istasyondan uzağa, yanmaz zemine koy; istasyonun içinde pil şarj etme.
**Sergi.** İki vida sökülür, rıhtım ayrılır. Sergilerken pili çıkar. Tekerler boşta döner: gaz verme denemesinde el ve kablo uzak dursun.
**Arka servis kapağı istasyondayken açılmaz** (direk önünde). Önce aracı kaldır.

### Kapakla çarpışma: istasyonda çözüldü

105° açık şarj kapağı port ekseninin üstüne kadar sarkar. Bu yüzden iki sorun vardı:
1. 8,5 mm’den yüksek fiş kapağa değiyordu.
2. Eski kolun mili fişten yüksekteydi: uç kalkarken öne, kapağa gidiyordu. Eski test yalnız duran hâle baktığı için görmemişti.

Şimdi mil fişin 50 mm altında. Uç kapağın arkasından eğik gelir, kalkarken geriye gider. Ucun önü fişin kendi biçiminden taşmaz ve teller hemen geriye yatar.
Yol boyunca kapağa en az **1,9 mm** kalıyor; kapak yalnız 95° açılsa bile 1,4 mm. **Araçta değişiklik gerekmez.** Kapağı 120°’ye çıkarmak yalnız payı artırır.

Fiş ±2 mm yüzer; son 2,5 mm’de portun ağzı kılavuzluk eder, hizayı mıknatıs yapar. Uç, Adafruit 5470 çizimine göre: pimleri lehimden önce 0,8 mm’ye kırp, fişi yanlardan ve arkadan epoksiyle.

### Fiş kolu ayrı modül: stand ve garaj

![Modül ortada; solda garaj, sağda stand ara parçası](cizimler/fiziki/kol-modul.jpg)

[Garajda, tekerler yerde](cizimler/fiziki/kol-garaj.jpg). Modül iki M4x20 ile sökülür, kablosuyla bütün geçer. **Yüzü iki yerde de aynı;** yükseklik farkını ara parça karşılar: standda `stand_direk`, garajda `kol_duvar` (72 g, 5 sa (T); stand setine dahil değil).

Ölçüler `fiziki_olcu.py` → `KOL_YUZ`, `KOL_DUVAR`. Yüz düşeydir, arkaya bakar; aşağıdakiler yüzün ortasından yana / yukarı, mm.

| | Ölçü |
|---|---|
| Yüzün yeri | araçta s 604,5; ortası lastiğin bastığı yerden 36 yukarıda (standda masadan 76) |
| Yüz | 68 × 44, köşe kırığı 5 |
| Vida | 2 × M4x20, ±26,5 / +11, Ø4,4; önden girer, somun ara parçaya yandan sürülür |
| Pim | 8 × 8 × 3, ±26,5 / −11, ara parçada; yuva her yanda 0,2 geniş |
| Kablo penceresi | 18 × 10,5, −19 … −8,5 |
| Kolun mili | yüzün 28 önünde, ortasından 20 yukarıda |

`kol_duvar` 2020 profil kirişin ön yüzüne 2 × M5 + T somunla asılır (±36 mm; kiriş ekseni zeminden 125 mm, ön yüzü s 646). Yarıklar ±4 mm ayar verir. Güç kitinde araç 20 mm yüksektir: parçayı **alttaki** deliklerden as.

Araç hedefte en çok **±2 mm** yana ve öne-arkaya kayabilir; 2,0 mm alçak, 2,8 mm yüksek durabilir. Garajda araç süspansiyonun üstünde durduğu için yüksekliği ilk kurulumda yarıklardan ayarla. Hedefi 26 mm geçerse yatağa çarpar: durdurucu ondan önce tutmalı.

**Hız kiti takılıyken modülü sök** (iki M4x20; ara parça kalır): garaj denemesinde kitin kuyruğu yatağa ve parktaki kola çarpıyor. Modül standda da araca göre aynı yerde, yani orada da çarpması beklenir; standda kitlerle ayrıca denenmedi. Hız kitiyle şarj için önce kiti çıkar.

### Fiş ve kablosu (`PORT_FIS`)

![Fişin temasları ve kolun oluğundaki altı tel; araç gizli](cizimler/fiziki/istasyon-kablo.jpg)

| | |
|---|---|
| Fiş | Adafruit 5470 çifti, 36 × 8 mm; araçtaki portun ters duran eşi. Basılmaz |
| Yeri ve tutucusu | `stand_uc`'un alt yuvası; flanşı yanlara, geriye ve yukarı dayanır, altını epoksi tutar |
| Teller | altı ayrı silikon tel, **yan yana, demet yapma**: şarj + ve − 20 AWG (3 A), dört denge teli 26 AWG (T) |
| Yolu | ucun içinden oluğa, kolun altından, milin çevresinden yatak kelepçesine, direk kanalından tabla tarağına |
| Boyu | `CHG_P` 45 cm, ötekiler 42 cm; lehim ve uç için her birine 5 cm ekle |
| Cihaz ucu | iki 4 mm muz fiş + JST-XH 4 uçlu denge fişi (T; cihazınla karşılaştır) |
| Köprü | fişin arkasında 8. pin 6. pine (`CHG_N`) lehimlenir, kabloya çıkmaz: araç fişin takıldığını buradan anlar. 9. pin boş |

Tek yuvarlak kablo kolla dönmüyordu: 5 mm'lik demet milin çevresinde sığacağı yarıçapa bükülemez. Yan yana altı telde en dar büküm kol 0–60° arasında 7,9 mm (sınır 7,5: 20 AWG'nin çapının dört katı).
Pimlerin sırası [fişler](elektrik/fisler.md) tablosundan, 1. pimin hangi uçta olduğu ise varsayım (T). **Lehimden önce araçtaki portla pim pim ölç; ters sıra pili kısa devre eder.**

### Kurma ve kullanma

1. Üç bindirmenin her birini iki M4x12 ile bağla; somunlar alttan yuvaya girer. Tablayı dört M3x10 ile tut. Fiş kolu modülünü iki M4x20 ile direğe bağla.
2. Kabloyu tablanın tarağından, sırtın altındaki delikten, direğin önünden ve kolun altındaki oluktan geçir. Yatağın ve direğin yarıklarından kelepçele: çekilince yükü yatak alsın, mıknatıs değil. Kolun oluk ağzı ile yatak kelepçesi arasında tam **64 mm** serbest tel kalsın: kısası kol kalkarken gerilir.
3. Ucu alttan, tutamağı üstten kola getir, M3x20 ile birleştir.
4. Kolu geriye yatır (60°’de kendi durur), aracı dikine indir, şarj kapağını aç, kolu indir. Şarj cihazını **fiş oturduktan sonra** başlat.

### Hesap (T)

| Durum | Sonuç |
|---|---|
| Devrilme: araç + cihaz, 7,25 kg | en zayıf yön yana, 51° |
| Sergi, rıhtımsız | yana 50° |
| Ağırlık merkezi 10 mm yüksek ve 20 mm yana kaçıksa | 43° |
| Kabloya yana çekme | ≈ 46 N’da devrilir; mıknatıs çok önce ayrılır (ölçülecek) |
| Ped basıncı / ayak, 3 kat yük | 0,014 / 0,17 MPa |
| Omurga ortadan 20 N ile kaldırılırsa | 5,6 MPa (sınır 20) |

Fişe 30 N çekmede direk kökü 2,5 MPa, `kol_duvar` levhası 15 MPa (sınır 20).
Aracın yükünü ayaklar doğrudan masaya indirir. **Araç üstündeyken istasyonu kaldırma:** bindirmeler bunun için değil. Çocuk ya da hayvan varsa rafta değil yerde.
Süre hesabı 3 duvar, % 15 dolgu, 14 g/saat; dilimleyicide denenmedi.

## 5. Taşıma çantası



Ucuz kutu, katları ayrılmış. Son modelde ölçülen zarf 579 × 325 × 145 mm: değişmedi (yüzgeçler sürüş konumunda).
**Düzelen hata:** eski taban katı çamur paçalıklarını hesaba katmıyordu; arka paçalık köpüğe oturuyordu. Teker boşlukları büyüdü.

| Kap | İç ölçü (cm) | Dış (cm) | Görülen fiyat (26.12.2026) | Sonuç |
|---|---|---|---|---|
| [IKEA SAMLA 130 L, kapaklı](https://www.ikea.com.tr/urun/samla-seffaf-79x57x43-cm-130-lt-kapakli-kutu-29440819) | yazmıyor; 65 × 43 × 39 sayıldı **(T)** | 79 × 57 × 43 | **1.899 TL** ([klipslisi](https://www.ikea.com.tr/urun/samla-seffaf-siyah-79x57x43-cm-130-lt-kapakli-klipsli-kutu-59620753) 1.929) | **öneri: ev ve araba.** Tekerlekli. Su geçirmez değil, taşıma yükü yazmıyor: alttan iki elle tut |
| [Panaro MAX750H280S](https://www.neromarin.com/urun/panaro-max-750h280s-canta-816-540-306mm-black) | [75 × 48 × 28](https://www.sonovente.com/en-gb/panaro-max750h280s-p119979.html) (22 + 6) | 81,6 × 54 × 30,6 | 13.500 TL, **tükenmiş** | **sert çanta istersen bu**; yurt dışında 388,33 € + KDV |
| [Panaro MAX750H400](https://www.neromarin.com/urun/panaro-max-750h400s-079-canta-816-540-4161mm) | yazmıyor | 81,6 × 54 × 42,6 | 14.950 TL, tükenmiş | derin olanı; şablonu yok |
| [Panaro MAX620H250STR](https://www.neromarin.com/urun/panaro-max-620h250str-canta-687-528-276mm-black) | [62 × 46 × 25](https://www.sonovente.com/en-gb/panaro-max620h250s-p119905.html) | 68,7 × 52,8 × 27,6 | 11.950 TL, tükenmiş | uçlarda 2 cm köpük kalır: alma |
| [Peli 1650](https://www.csymarine.com/pelican-1650-canta) | 72,2 × 44,2 × 27 | 80,1 × 52,1 × 31,7 | 27.604,15 TL idi, tükenmişti | pahalı |

Bu ölçüde, stokta ve Panaro’dan ucuz, su geçirmez sert çanta **bulamadım**. Türkiye’de ölçüye yapan [Metropolcase](https://metropolcase.com.tr/) ve [Kazazi Case](https://kazazicase.com/) var; fiyat yalnız teklifle, sorulmadı. Koçtaş ve Trendyol sayfaları otomatik okumaya kapalıydı.

**Köpük şablonları** (`cizimler/canta/`). Kapalı hücreli PE, ≈ 30 kg/m³. SVG’ler 1:1 mm; kesmeden önce 100 mm çizgiyi ölç.

| Kat | `kutu-130/` | `panaro-750/` |
|---|---|---|
| Taban 30 mm × 1 | şasi köpüğe oturur, tekerler boşluğa iner | aynı |
| Gövde 50 mm × 3 | araç, iki el yeri | araç + LiPo kesesi, yedek kutu ve alet, şarj cihazı (dik), kablolar, oyun kolu, yedek teker |
| Eşya 80 mm (50 + 30) | aynı altı eşya | – |
| Üst kat: biri | ikinci lastik takımı **ya da** Hız kiti | ikinci lastik takımı **ya da** Hız kiti |

Katların arasına 10 mm kesilmemiş levha, en üste kapağa kadar kesilmemiş köpük koy. İstasyonun fiş ucu kolda kalır; istasyon çantaya girmez.
Köpük tutarı ([PE 100 × 100 cm](https://endustriyelkesim.com/en/polyethylene-foam-sheet/): 30 mm 1.158 TL, 50 mm 1.745 TL): bir 30’luk + iki 50’lik = **4.648 TL**, iki kap için de. 10 mm levha ve üst dolgu hariç; kutuda lastik katı bir 50’lik daha ister. Yani kutu + köpük ≈ 6.547 TL, Panaro + köpük ≈ 18.148 TL.

**Kit panelleri.** Güç ve Gizlilik panelleri 110 mm yüksek; aracın kutusuna sığmıyor. Üç kit birden **ikinci** bir SAMLA 130 L’ye girer: `kit-kutusu/` (alttan Güç, Gizlilik, Hız; Güç’ün iki karın plakası en üstte düz). Yükseklik 385 / 390 mm (T), pay çok az.
Kitler hâlâ taslak: paneller basılmadan bu köpüğü kesme. Güç kitinin büyük lastikleri sayılmadı.

**Taşıma (T).** Dolu ağırlık Panaro ≈ 22,6 kg, kutu ≈ 16,9 kg. Ağırlık merkezi ortadan en çok 7 mm kaçık: iki kulptan dengeli kalkar. Panaro’yu iki kişi taşısın.
Şasinin köpüğe basıncı 1,3 kPa. Yarım metreden düşerse araç kabaca 33 g görür.

**LiPo.** Araçta pil bırakma; ≈ 11,4 V’ta (depolama) kendi kesesinde taşı ([kese](https://www.robiduck.com/urun/lipo-saklama-cantasi-23x30cm) 562,29 TL). Uçakta yedek pil yalnız kabinde, uçları kapalı ([IATA](https://www.iata.org/en/youandiata/travelers/batteries/)); pil 55,5 Wh.

## 6. Aletsiz pil değişimi

Pil **orta kaputtan**, önü kaldırılıp eğik çekilerek çıkar. `kapaklar.md`’deki S4 (yan kapaktan kızakla) seçilmemiş bir seçenektir; modelde yan pil kapağı yok, eklenmedi.
Eskiden pili iki cırt kemer tutuyordu ve dar ağızdan iki elle açılması gerekiyordu. Şimdi kemerler pili **beşiğine** tezgâhta bağlar, araçta açılmaz.

- **Mandal:** iki sarı kolu iki parmakla sık (kol başına ≈ 2,5 mm, ≈ 2–3 N (T)), kaldır. Tek el yeter. Tırnaklar tablanın T dudağından iki yana açılır.
- **Sarsıntı:** pil yukarı zıplarsa dudak tırnağı aşağı çeker ve kol içeri döner: yük altında daha sıkı kapanır. Açılması için iki kolun birlikte sıkılması gerekir.
- **Ters takılmaz:** arka dil pilin dış yarısındadır, tablada yalnız orada pencere var. Beşiğin ön plakası pil boyunda olduğundan pil beşiğe de ters konamaz (kablolar arkadan çıkar).
- **Fiş gerilmez:** beşik tablada her yöne ≈ 1 mm’den az oynar; kablonun boyu fişe yük bindirmez. Çizimde XT60 kablosu 71 mm ve bolluğu az: pil ucunu 15–20 mm uzun bırak.
- Pil ölçüsü 138 × 47 × 35 mm (`alisveris-listesi.md`). Pilin yüksekliği ve yeri değişmedi: tabla 1,5 mm, beşik tabanı 1,5 mm.

**Çıkarma sırası**
1. Aracı kapat, orta kaputu aç.
2. **Önce XT60 ayırma fişini çek** (gövdesinden, kablosundan değil). Sonra denge ve sıcaklık fişini.
3. İki sarı kolu sık, önü kaldır, öne ve yukarı çek.

Takarken ters sıra: arka dil, ön mandal (tık), denge ve sıcaklık fişi, en son XT60. Kolları hafifçe yukarı çekip mandalın tuttuğunu denetle.
Sarı kola “ÖNCE FİŞ” yazısı yapıştır: fiş takılıyken pil çekilirse kablo gerilir, bunu mekanik bir kilit önlemiyor.

## 7. Kolay temizlik

**Karar:** taban iki şeydir. **Şasi plakası taşıyıcıdır, sökülmez**: diferansiyeller, motor, pil tablası ve direkler ona bağlı. Çevresindeki **dört örtü paneli taşımaz**; sökülüp yıkanabilir. İç astar gerekmedi.

- Vida sayısı 22’den 16’ya indi: her orta panelde 8 yerine 5 (dış kenar 3, iç kenar 2), burunda 4, kuyrukta 2. Hepsi 2 mm alyan. Dış kenarda boşalan iki insert artık kaldırma tutamağını tutuyor.
- Aletsiz tırnak yapılmadı: conta düzgün baskı ister, düşen panel tekere girer.
- **Engel:** panellerin hiçbirinde kart ya da sabit kablo yok. Tek istisna burun panelindeki **opsiyonel su sensörü** (X8): takılıysa önce fişini ayır.
- Dört panel de, araç takılıyken düz aşağı hiçbir parçaya değmeden iniyor (0–4 cm ölçüldü).
- **Su gideri:** 12 delik, Ø4 mm, üstü labirent şapkalı: burunda 6, orta panellerde 3’er. Kuyrukta delik yok, su panjurdan çıkar. Yıkarken delikleri fırçayla aç.

| Sökülüp yıkanır | Yerinde nemli bezle | Islanmaz |
|---|---|---|
| dört alt panel, drenaj şapkaları, giriş labirentleri (su sensörü sökülünce), filtre kaseti (`havalandirma.md`) | şasi plakası, salıncaklar, tekerler, gövde | pil ve fişleri, Pi 5, ana kart, güç kartı, ESC fişleri, motor, fan, hoparlör, kameralar, park sensörleri, IR tabancaları |

Sıra: pili çıkar → aracı standa değil dört takoza koy (stand orta panellerin kenarına dayanır) → panelleri sök → ılık su ve sabunla yıka, tam kurut → şasiyi fırça ve nemli bezle sil → contaya bak, tak. Araca hortum ya da basınçlı su tutma.

## 8. Çeki kancası ve römork

**Bağlantı:** şasi plakasının arka ucunun üstünde yapışık somun plakası (`ceki_yuva`). Kanca alttan 2 × M3x10 ile takılır, tamponun altından geçip arkasında yükselir. Gövde paneline yük gelmez, panelde delik yok. Kanca yokken iki M3x6 kör vida delikleri kapatır.
**Gerçek araçta iş:** şasi plakasına iki Ø3,2 mm havşa delik (x ±7 mm, burundan 498 mm). Kit gelince yerin boş olduğunu doğrula.

**Zayıf nokta:** kafa ile dil arasında tek kesitli 1,75 mm PLA filament parçası.

| Hesap (T) | N |
|---|---|
| Kalkış, %10 rampa ve yuvarlanma, 1,0 kg römork | 3,5 |
| Aynısı, 4 kat darbeyle | 14 |
| Aracın tekerlerinin verebileceği en çok çekiş (5,7 kg, sürtünme 0,8) | 45 |
| **Filament pim kopar** (30–45 MPa) | **72–108** |

Pim kopunca kafa ve römork geriye kayıp ayrılır, araçta yalnız dil kalır; dilin kökünde gerilme o anda ≈ 30 MPa. Yeni pim: 9 mm filament. Pim yalnız **çekmede** kopar; geri itmede kafa dile dayanır, korumaz.

**Yük sınırı (T):** römork toplam **1,0 kg**, yük en çok **0,75 kg**, yaya hızında (≤ 1 m/s). Sınırı pim değil frensiz römorkun aracı itmesi ve basılı mil yatağı koyar. Yükü kasanın ortasına koy: ağırlığın ≈ %8’i kancaya biner. Kayışla bağla.
Römork 120 × 180 mm kasa, dışta iki Ø57 mm hazır teker. İki yana 60° dönüşe kadar araca değmiyor. İnsan ya da hayvan taşımaz.

> **Römork takılıyken geri park yardımına güvenilmez.** Düz dururken içteki iki arka sensörün ışınlarının %16’sı 9 cm’de römorka çarpar; 30° kırıkken birinde %47’si 5 cm’de. Sensör römorku engel sanır ya da arkasını göremez. Arka kamera da römorku görür.
> Geri gitme; gerekirse römorku çöz. Yazılım önerisi: elle açılan “römork takılı” ayarı arka mesafeyi geçersiz saysın, geri vitesi ve hızı sınırlasın (`pi/` değiştirilmedi).

Kanca yerden 7,6 mm, vida başıyla 5,9 mm yukarıdadır (şasi 12 mm): eşik ve halı kenarında sürter. Kullanmadığında sök.

## 9. Değişebilir alt kızak

**Ne yapar:** şasinin ön alt yüzünde 56 × 155 mm, 2 mm kalın, iki ucu rampalı aşınma parçası (burundan 43–198 mm). Taşın ve kaldırım kenarının darbesi dört vidayla şasi plakasına gider; ön alt panel ve direksiyon altı korunur. Somunlar plakanın üstünde yapışık iki şerittedir, kızak sökülünce düşmez.
**Değiştirme:** alttan 4 × M3x8 havşa, 2 mm alyan. Vida başı kızak yüzünden taşmaz; kızak vida başına kadar aşınınca (≈ 0,3 mm) değiştir. PETG yeter, çok sürtüyorsa naylon (PA) bas.
**Gerçek araçta iş:** şasi plakasına dört Ø3,2 mm delik (x ±19 mm; burundan 91,5 ve 184 mm). Kitin kendi vidasına denk gelirse yer kayar.

| Ölçü | Önce | Kızakla |
|---|---|---|
| Yerden yükseklik, ön orta şerit | 12 mm | **10 mm** |
| Yerden yükseklik, geri kalan alt taban | 12 mm | 12 mm |
| Yaklaşma açısı (ön uç – teker teması) | 5,9° | 5,9°: sınırı yine burun koyar, kızağın açısı 7,8° |
| Şasi yere değmeden süspansiyon payı, önde | 12 mm | **10 mm** (amortisör yolu 16 mm: iki durumda da tam basınca alt yere değer, artık önce kızak değer) |
| Burun altındaki hava kesiti | ≈ 29 cm² | ≈ 28 cm² (−%4) |

- **Hava yolunu daraltmaz:** girişler x 58–80 mm’de, kızak x 28 mm’de biter; çıkış panjuru arkada. Fan debisi yeniden ölçülmedi.
- **Bedeli:** 10–12 mm arası taş artık kızağa değer. Bu yüzden kalınlık 2 mm’de tutuldu.
- **Korumadığı yer:** 12 mm’den yüksek kaldırıma ilk burun çarpar; onu yumuşak tampon karşılar.
- Burun alt panelini sökmek için önce kızak çıkar (4 vida); orta ve kuyruk panelleri için gerekmez.

## 10. Çamur paçalığı

Dört teker yuvasının arka duvarına, teker tarafından yapıştırılan 1,5 mm TPU şerit. Gövde paneline delik açılmaz, vida yok; eskiyince kazınıp yenisi yapıştırılır (tekeri sökmek gerekir).

- **Görünüş:** siyah; gövdenin 6,5 mm altına iner, yerden 5,5 mm yukarıda biter. Yandan bakınca yalnız tekerin arkasında ince bir uç görünür; gövdenin çizgisi aynı kalır. İstemezsen yapıştırma, başka hiçbir parça etkilenmez.
- **Tekere değmez:** 25 konum ölçüldü (5 direksiyon × 5 süspansiyon: tam sarkık, serbest, tam basık, iki çapraz). En dar pay önde 5,8 mm, arkada 5,9 mm.
- **Ne kadar keser:** tekerin yere değdiği yerden arkaya sıçrayan su, önde ≈ 12° yerine ≈ 5°’nin, arkada ≈ 14° yerine ≈ 6°’nin altından geçebilir (T, düz çizgi hesabı).
- **Tam örtmez:** teker x 111–154 mm, paçalık x 150 mm’ye kadar; dış 4 mm açık, çünkü daha genişi yandan görünürdü.
- Süspansiyon tam basınca, eşikte ya da halıda yere sürter; TPU esner. Kopmaması için sert PETG basma.

## 11. Gizli kaldırma tutamakları

Aracın iki yanında, alt tabanın içinde ikişer parmak cebi (56 ve 49 mm uzun, 20 mm geniş; burundan 220–346 mm). Yandan görünmez.
**Tutuş:** iki elini yanlardan alta sok, parmak uçlarını ceplere yerleştir, birlikte kaldır. Tekerler yerdeyken yer ile cep tavanı arası **20,5 mm**; alt taban düz olsaydı 12 mm’ydi.

**Yük yolu:** parmak → tutamak → eşik kirişi → iskelet çemberleri → dört direk → şasi. Gövde kabuğuna ve alt panele yük binmez; tutamak panelin ağzından 0,5 mm payla geçer, panel sökülünce iskelette kalır. Tutamak kirişe yalnız iki uçta, çemberlerin yanında basar; ortasına bassaydı kiriş çok daha fazla eğilirdi.

| Hesap (T), araç 5,7 kg | Düz kaldırma | Sert kapma (3 kat) | Sınır |
|---|---|---|---|
| Eşik kirişinde eğilme (7 × 5 mm PETG) | 12 MPa | 36 MPa | 40 MPa |
| Tutamak köprüsünde eğilme | 3 MPa | 9 MPa | 40 MPa |
| Direk vidası başına çekme (4 × M3) | 9 N | 27 N | ≥ 300 N |

- **Güvenlik payı:** düz kaldırmada **3,3 kat**, sert kapmada **1,1 kat**. Zayıf halka eşik kirişi: aracı havada silkme, tek yandan kaldırma, tutamağa ip bağlayıp asma.
- Hesap tam dolu ve kirişi boyuna basılmış parça içindir (`frame_hoops`: 4 çevre, %100 dolu eşik). Katmanlar kirişe dik gelirse pay yarıya iner.
- Kaldırmadan önce aracı durdur, pil fişini ya da acil durdurmayı kes. Tekerler havada serbesttir.
- Drenaj deliklerinin orta paneldeki sırası cepler için 7 mm içe kaydı; sayı aynı (12).
- Cepler kapalıdır, içeri su almaz; çamur dolarsa parmakla temizlenir.

## 12. Kaput içi ışığı

**Var olan LED’ler yetmez:** kaputun beş V yarığı ve yan bantlar dışarı bakar; kaput açılınca içeriyi aydınlatmaz. **Çözüm yeni parça istemez:** iki metre COB şeritte 320 piksel var, araç 288 kullanıyor. Artanın 8 pikseli (50 mm) orta kaputun iç yüzüne, sağ ön tarafa yapışır. Kaput 62° açılınca şerit pil ve kartlara yukarıdan, eğik bakar. Kablo, kaput zincirinin son yarığından (sağ ön uç) üç kısa telle devam eder; menteşeden yeni kablo geçmez. Bu üç tel modelde çizili değil.

**Ne zaman yanar**

| Durum | Davranış |
|---|---|
| `kapak_algi` açık | orta kaput açılınca (`body_hood`) kendiliğinden beyaz; kapanınca ya da 10 dakika sonra söner |
| `kapak_algi` kapalı (bugünkü varsayılan) | panelde “Kaput ışığı” düğmesi; 10 dakika sonra söner |

`kapak_algi` opsiyonu yeni alım ister (Hall algılayıcı + mıknatıs); düğmeli yol istemez. Araç kapalıyken ya da pil fişi ayrıkken ışık yoktur: pil değiştirirken el feneri gerekir.

**Önerilen değişiklik (uygulanmadı; `elektrik/` ve `pi/` bu dalda değişmedi)**

- `elektrik/`: kaput zincirinin (`X7`) sonuna 8 piksel. X7 akımı 1,68 A’den ≈ 1,92 A’ye çıkar (8 × 30 mA, netlistteki piksel başına değerle), sınır 5 A. Yeni fiş ve pin yok.
- `pi/bolge` (`ZONE_M LED0`): zincir 56 yerine 64 piksel sürülür; son 8 piksel **288’lik sıranın dışında** kalır, LED akışına ve harita CRC’sine girmez. Şarj halkasındaki (`ZONE_R`: stop zincirinin son 8 pikseli) kalıbın aynısı.
- Kural: `LID0` açıksa kart kendisi yakar (halkadaki “kapak açıksa beyaz” gibi); ayrıca Pi’den süreli bir `OUTPUT_CMD` çıkışı. Araç hareket ederken hiçbir durumda yanmaz.
- Sekiz piksel takılmazsa fazladan veri zararsızdır; yazılım iki durumda da aynı kalır.

## 13. Kamera koruma camı

Ön ve arka kamera camı artık **yapıştırılmaz**. Cam bugünkü yatağına içeriden düşer, iki yandan birer döner mandal tutar. Pencere, derz ve dış çizgi aynıdır. [Görüntü](cizimler/fiziki/kamera-cami.jpg) (ön tamponun içi).

| | Ön cam | Arka cam |
|---|---|---|
| Ölçü | 36,4 × 9,4 mm, yamuk | 38,0 × 11,7 mm |
| Kalınlık | 1 mm | 1 mm (eskiden 2 mm) |
| Mercek ucuna aralık | 0,3 mm | 2 mm |
| Değiştirmek için | ön tamponu çıkar: 2 × M3 | arka servis kapağını aç, vida yok |

**Değiştirme:** iki M2 vidayı yarım tur gevşet, mandalları dik çevir, camı al, yenisini koy, mandalları geri çevir, vidayı yalnız mandal sıkışana kadar sık. Vidalar yerinden çıkmaz; dört mandal aynı parçadır.

**Malzeme:** iki yüzü sert kaplamalı, şeffaf 1 mm polikarbonat. Akrilik daha az çizilir ama taş çarpınca çatlar. İki yüzü yansıma önleyici kaplı hazır cam var ama akrilik ve küçük: [25 × 25 × 1 mm, 12,50 £](https://www.knightoptical.com/stock/plastic-window-25x25x1mmthk-ar-hard-coated-both-sides-wpp2525); 36 mm’lik pencereyi kapatmaz. Kesim için 1:1 şablon: [kamera-cami-sablon.svg](cizimler/fiziki/kamera-cami-sablon.svg), her camdan iki adet. Yaklaşık 2 $’lık hedef doğrulanmadı: 1 mm levhanın küçük parça fiyatı bulunamadı.

**Yansıma.** Asıl kaynak gövdenin içindeki LED ışığıdır. Camın iç yüzü, kameranın baktığı ortası dışında mat siyaha boyanır (önde 12,0 × 8,1 mm, arkada 15,1 × 9,8 mm açık kalır; şablonda kesikli). Dışarıdan pencere yine koyu görünür, mandallar da görünmez. Cam merceğe yakın olduğu için kendi yansıması büyük ölçüde görüntü dışında kalır. Şeffaf cam, eski füme cama göre gece daha çok ışık geçirir.

**Buğu.** İç yüze gözlük / vizör için buğu önleyici sür (polikarbonata uygun olanı), boyadan sonra; etkisi geçince yenile. Cam kenarına ince silikon gres: su sızdırmaz, cam yine sökülür. “Hiç buğulanmaz” denemez: sıcak evden soğuk havaya çıkınca birkaç dakika bekle.

**Darbe:** ön camın ortasına ≈ 48 N’luk noktasal yük onu 0,3 mm esnetip merceğe değdirir (T, plaka hesabı). Çizilen ya da çatlayan cam değiştirilir, mercek kalır.

**Görüş:** `kamera_gorus`, mandallar hesaba katılarak: 84° × 54°, iki kamerada kesilen ışın 0. Kamera açısı ölçülünce `tools/cam_sablon.py` içindeki açı değişir ve şablon yeniden üretilir; boyamayı ondan sonra yap.

## 14. İkinci lastik takımı

**Sonuç: dış çapı en çok 100 mm, genişliği en çok 43 mm olan lastik al.** Satılan 1:8 GT lastiklerin bir bölümü 103 mm’dir; bu araçta **sürter**.

`tools/teker_takim_test.py`, 7 direksiyon × 5 süspansiyon konumunda ölçer (en dar yer):

| Lastik (çap × genişlik) | Önde | Arkada | Sonuç |
|---|---|---|---|
| **98 × 41 mm** | 2,2 mm | 2,7 mm | **uygun** |
| 100 × 43 mm (bugünkü model) | 1,1 mm | 1,9 mm | sığar, sınırda |
| 103 × 42 mm | değiyor | değiyor | **alma** (Louise GT-Shiv, GT-Tarmac, PowerHobby Beast) |
| 117 mm arazi lastiği | değiyor | değiyor | alma |

Önde en dar an, direksiyon mekanik sonda (28°) ve süspansiyon tam basıkken; yazılım 24°’de durur.

**Hangi zemine hangisi**

| Zemin | Lastik |
|---|---|
| Kuru, temiz asfalt, beton | düz (slick) ya da ince dişli GT: ilk takım |
| Tozlu ya da nemli asfalt, parke taşı | **dişli, yumuşak GT: ikinci takım** |
| Çim, çakıl, toprak | hiçbiri: yerden yükseklik kızakta 10 mm; lastik bunu çözmez |

**Aday:** GRP GT TO1 Revo, GTX01-S5: dişli, kuşaklı, janta yapıştırılmış, Ø98 × 41 mm, 17 mm altıgen, ikisi [24,99 USD](https://www.amainhobbies.com/grp-gt-to1-revo-belted-premounted-1-8-buggy-tires-black-2-s5-grpgtx01-s5/p-qqzwq2walm2xactz?v=944889). Dört teker 49,98 USD: **40 $ hedefini aşar.** Fiyat ve ölçü arama özetinden okundu, satıcı sayfası açılamadı; başka satıcılar “stok yok” ya da “üretimi bitti” diyor. Alırken ölçüyü ve stoku sor.

**Jant ve göbek:** Hobao Hyper 17 mm altıgen göbek kullanır, janta uyan ölçü budur. Jantın içe / dışa kaçıklığı adayda yazmıyor; ilk takımınkiyle aynı olmalı, yoksa paylar değişir. Dört tekeri birlikte değiştir: farklı çap ön ve arkada kullanılırsa dört çeker aktarma sürekli zorlanır.

**Hız hesabı** (`pi/araclar/zifyr.json` → `esp32.wheel_d_m`, bugün 0,100). Değer değiştirilmezse:

| Gerçek çap | Bir turda yol | Gerçek hız, gösterilene göre | Fren mesafesi, hesaplanana göre | Yerden yükseklik (kızakta) |
|---|---|---|---|---|
| 96 mm (aşınmış) | 301,6 mm | %4 az | %8 kısa | 8 mm |
| **98 mm** | 307,9 mm | %2 az | %4 kısa | 9 mm |
| 100 mm | 314,2 mm | aynı | aynı | 10 mm |
| 103 mm | 323,6 mm | %3 **çok** | %6 **uzun** | – |

98 mm’lik takım ayar unutulsa da güvenli yanda kalır. Kilometre ve tur mesafesi aynı oranda (%2) fazla sayılır.

**Doğru ayar, çapı cetvelle ölçmekten iyidir:** aracı kendi ağırlığıyla düz zeminde tam 10 m it, ölçülen yolu oku; yeni `wheel_d_m` = eski × 10 / okunan. **Öneri (uygulanmadı, `pi/` bu dalda değişmedi):** ayarlara iki kayıtlı değer, “Lastik: 1. takım / 2. takım”, ve aynı 10 m ölçümü.

> **Önce bu düzeltilmeli:** yazılım “arka aksta 2 mıknatıs” varsayıyor (`pulses_per_rev` 2). 3B modelde sensör **orta diferansiyelin çıkışında** ve orada bir mıknatıs çizili. Orası tekerden ≈ 3,3 kat hızlı döner (43/13, varsayım): tekerin bir turunda 2 değil ≈ 3,3 darbe gelir, hız ≈ 1,65 kat yüksek görünür. 10 m ölçümü bunu da düzeltir (`pulses_per_rev` ≈ 3,3), ama hangi yerin doğru olduğuna karar verilmeli.

**Hızlı değişim:** pili çıkar, aracı standa koy (tekerler 40 mm boşta), dört 17 mm somunu tekerlek anahtarıyla aç, takımı değiştir. Altıgenin pimi yerinde mi bak. İlk 5 dakikalık sürüşten sonra somunları yeniden sık. Tekerleri “ön sol, ön sağ…” diye işaretle.

**Çantada:** `kat-5-lastik-50mm.svg`: aracın üstüne 10 mm kesilmemiş levha, onun üstüne dört delikli 50 mm kat. Kapağa 40 mm köpük kalır.

## 15. Yedek parça kutusu

190 × 60 × 44 mm kapaklı kutu: bir uzun göz (120 mm) ve dört küçük göz. Çantanın “Alet, yedek vida” cebinin (200 × 67 mm) **dibine** girer, aletler üstüne gelir. Kapak geçmedir, çevresine bir lastik bant geçir. STL: `yedek_kutu`, `yedek_kapak`.

**A. Kutuda hep dursun.** Çoğu kendi basacağın parça ya da zaten alınan setlerden ayrılır.

| Parça | Adet | Neden | Göz | Görülen fiyat |
|---|---|---|---|---|
| Alt kızak | 1 | aşınma parçası | kutunun üstüne (155 mm) | kendi baskın |
| Çamur paçalığı, sağ + sol takım | 1 | yırtılır, sökülünce yenisi yapışır | uzun | kendi baskın |
| Kamera camı, ön + arka (boyalı) | 1 + 1 | çizilir | uzun, kâğıda sarılı | görülmedi |
| Kamera camı mandalı | 2 | küçük, kaybolur | küçük 1 | kendi baskın |
| Pil beşiği (mandalı üstünde) | 1 | yay boynu yorulur | kutunun üstüne (145 mm) | kendi baskın |
| Çeki pimi için 1,75 mm PLA filament | 30 cm | bilerek kopan pim | uzun | eldeki makara |
| Kablo klipsi | 6 | kırılır | küçük 1 | kendi baskın |
| Bıçak sigorta 5 A / 20 A | 3 / 2 | atar | küçük 2 | görülmedi |
| 60 A MIDI sigorta | 1 | atar; yolda eşi bulunmaz | küçük 2 | görülmedi |
| M3 vida (8, 10, 12 mm), somun, insert; M2x4 | 6’şar | düşer | küçük 3 | [415’lik M3 seti](https://www.robolinkmarket.com/m3-yhb-vida-somun-ve-pul-seti-415-parca) 487,50 TL, listede zaten var |
| XT60 çifti | 1 | erir, gevşer | küçük 4 | [95,26 TL](https://www.trhobi.com/urun/xt60-connector-1xmale-1xfemale) |
| Orta sıkı vida sabitleyici, küçük tüp | 1 | metal metale vidalar | küçük 4 | görülmedi |

**B. Şasiyle aynı kolide al.** Çarpmada ilk kırılan parçalar salıncak, aks taşıyıcı ve mildir. Türkiye’de satıcı bulunamadı; ayrı koli açmak işlem masrafı yüzünden parçadan pahalıdır (`alisveris-listesi.md`, Gümrük).

| Parça | Adet | Görülen fiyat | GTS’ye uyuyor mu |
|---|---|---|---|
| Ön alt salıncak takımı [H90001N](https://www.applianceelectronics.co.uk/viewproduct/68962/hobao-hyper-ss-front-lower-arm-set-new-version-18-buggy-h90001n) | 1 | 7,12 £ | satıcı GTS yazıyor |
| Arka alt salıncak takımı [H90007N](https://www.applianceelectronics.co.uk/viewproduct/63143/hobao-hyper-ss-cage-gtb-gts-rear-lower-arm-set-18-rc-suspension-h90007n) | 1 | 7,12 £ | satıcı HBGTSE yazıyor |
| Ön salıncak mili 4 × 66 mm [H89014](https://www.applianceelectronics.co.uk/viewproduct/63049/hobao-hyper-9-front-arm-shafts-m4x66-suspension-spares-h89014), 4’lü | 1 | 5,49 £ | satıcı GTS yazıyor (arama özeti) |
| Aks taşıyıcı çifti [H90006](https://www.applianceelectronics.co.uk/viewproduct/55073/hobao-hyper-18-steering-knuckle-set-for-ss-vs-cage-buggy-truggy-h90006) | 1 | 5,34 £ | sayfada GTS yok (SS, VS, GT): **sor** |
| 17 mm teker somunu [H85148](https://www.applianceelectronics.co.uk/viewproduct/55021/hobao-hyper-17mm-anti-loose-serrated-wheel-nuts-set-of-4-h85148), 4’lü | 1 | 6,67 £, 22 Ocak’ta gelecek | sayfada GTS yok: **sor** |
| Arka salıncak mili 4 × 74 mm [88013](https://rcteam.com/en/products/hobao-triangles-pins-4x74mm-88013), 4’lü | 1 | 7,30 € | satıcı yalnız Hyper 8.5 yazıyor: **sor** |

**Bütçe.** 15 $ hepsine yetmez. Yalnız GTS yazan üç kalem 19,73 £ (KDV dahil, kargo ve gümrük hariç). A listesinin yeni alınacakları sigorta, cam ve sabitleyicidir; fiyatları görülmedi. **Öneri:** A’yı şimdi hazırla, B’den iki salıncak takımını (14,24 £) şasi siparişine ekle, ötekileri ilk kırılmadan sonra al.

**Almaya değmez:** yedek motor, ESC, Pi (pahalı, seyrek bozulur); kardan mili (27,61 £, GTS yazmıyor). Direksiyon servosu bozulursa araç yolda kalır ama yedeği 1.449 TL: ilk arızada al. İkinci lastik takımı aynı zamanda yedek tekerdir.

LiPo kutuya konmaz; kendi kesesinde kalır. Salıncaklar uzun göze sığmazsa (ölçüsü yazmıyor) cebe, kutunun üstüne.

## 16. Denetim

Son derlemede, 24.12.2026:

| Test | Sonuç |
|---|---|
| `alt_taban_test`, `pil_yol_test`, `sozlesme_test` | geçti, 0 hata |
| `montaj_test` | bilinen 83 küçük temas, sayı aynı. 82 çift birebir aynı; GNSS modülünün değdiği kablo klipsi yer ve numara değiştirdi (`klips_kat_18` → `19`, 0,74 → 0,77 mm) |
| `ceki_test` | geçti: kanca araca değmiyor, römork iki yana 60° dönüyor |
| `ek_hareket_test` (yeni) | geçti: kızak, paçalıklar, tutamaklar, kaput ışığı ve cam mandalları 25 konumda teker ve kollara, duruşta bütün parçalara değmiyor |
| `kamera_gorus` | geçti, iki kamerada kesilen ışın 0 (cam mandalları sayılarak) |
| `teker_takim_test` (yeni) | geçti: 98 × 41 mm lastik, en dar 2,2 mm; 103 mm değiyor |
| `fiziki_stl` | 36 STL kapalı, mm ölçeğinde, 250 mm tablaya sığıyor; istasyon parçaları 220 mm’ye (`-- --stand`) |
| `kit_yuva_test` (yeni, 25.12.2026) | geçti: kit anahtarı yuvası hiçbir parçaya girmiyor; mıknatıs aralığı 3,3 mm, kaçıklık 5 mm. Parça `fiziki_stl` listesine eklendi (31 STL). Ayrıntı `elektrik/bolge-kartlari-sema.md` § 10 |
| `stand_test` (26.12.2026, yeni istasyon) | geçti: kapak açık, direksiyon tam kırık, tekerler 0 ve 20 mm sarkık; **kolun bütün yolu** ±2 mm yüzmeyle; aracın dikine inişi; cihaz ve kese; devrilme; dayanım; bağlantı yüzü iki ara parçada; **garajda** fiş takılı, geri giriş ±20 mm ve ±4°. Eski kolu ve düz kalkışı denetim hatalı buluyor |
| `stand_test` bölüm 9 (27.12.2026) | geçti: `PORT_FIS` yuvasında, temasları portla karşı karşıya; altı tel kolun sekiz açısında istasyona, araca ve birbirine değmiyor |
| `yuzgec_test` (yeni, 27.12.2026) | geçti: yüzgecin bıçağı, kaidesi, mili, çekirdeği ve servo teli yolun 21 noktasında, iki yanda; sabit ve servolu derlemede |
| `kopuk_sablon` (26.12.2026) | geçti: cepler arası en az 20 mm, kenarda en az 25 mm köpük; kit kutusunda 10 ve 20 mm. İki kap + kit kutusu, 12 SVG |

**Testlerde değişen kural:** yaylı pil mandalı dudaktan esneyerek geçer, model ise katıdır. `montaj_test` ve `pil_yol_test` yalnız bu çifti (`pil_mandal` ↔ `battery_tray`), yalnız ilk 3° dönüşte serbest sayar. Karşılığında `pil_yol_test`’e, mandal açıkken çevresine değmediğini ölçen denetim eklendi.

Derleme önceki `out/` klasörüne bağlıdır: değişiklik olmadan bile ilk derleme 94 + 7, ikincisi 83 verdi. Karşılaştırmadan önce iki kez derle.
Web varlıkları (`assets/montaj.json`, GLB, `montaj.html`) bu dalda yeniden üretilmedi.

## 17. Yalnız gerçek parçayla kapanacaklar

- Düğmenin baş kalınlığı, panel kalınlığı sınırı ve satışta olan kodu; ağız çapı ona göre.
- Darbe algılayıcının gerçek kapanma süresi ve ESC’nin besleme kesilip gelince davranışı.
- Rölenin 9,9 V’ta çekmesi, ESC’nin ön dolumda çektiği akım.
- Etiketin güverte altında duyulan sesi ve çekim mesafesi.
- Süspansiyonun istasyonda ne kadar sarktığı (20 mm’ye kadar pay var).
- Manyetik fişin karşı yarısı: ölçüsü, tutma kuvveti, `stand_uc` cebi ve pimlerin kırpılması. Önce yalnız `stand_uc` + `stand_tutamak` bas (≈ 40 dk) ve elle dene.
- Garajda aracın durduğu yükseklik ve her girişte ne kadar değiştiği (fiş −2,0 / +2,8 mm kabul eder).
- Kapağın gerçekte 95°’den çok açılıp açılmadığı ve açıkken durup durmadığı.
- Alınan şarj cihazının ölçüsü, fan ve fiş yerleri; kesenin katlanmış kalınlığı.
- Kutunun iç ölçüsü (dip ağızdan dar olabilir): köpük almadan önce ölç. 65 × 43 cm’den küçükse `kopuk_sablon.py` → `KAPLAR`.
- Kit panellerinin gerçek ölçüsü.
- TPU ezilmesi: 1 m/s’lik deneme; yapıştırıcının PETG’de tutması.
- Oyun kolu, alet ve kese cepleri: ölçüler tahmini.
- Aracın gerçek ağırlığı ve ağırlık merkezi.
- Mandalın sıkma kuvveti, tıklaması ve 1.000 açma sonrası boynu; yan yatık bas (katmanlar yaya dik gelmesin). 25 mm aralıklı kollara parmağın rahat girmesi.
- Alınan pilin gerçek ölçüsü: 138 × 47 × 35 mm’den 1 mm büyükse beşik yeniden ölçülür.
- Contanın su tutması: vida aralığı dış kenarda 72 mm, iç kenarda 182 mm oldu.
- Filamentin kopma kuvveti: mutfak terazisi ya da kantarla üç pim çek, 60–110 N dışındaysa çapı değiştir.
- Şasi plakasının arka ucunda iki deliğin yeri; tekerin göbek deliği (satıcılar 4,0 ve 4,4 mm yazıyor) ve genişliği.
- Kızak deliklerinin yeri: kitin plakasında o dört noktada vida, kaburga ya da servo ayağı olmamalı.
- Paçalık yapıştırıcısının TPU ve PETG’de, ıslakken tutması; tekerin gerçek çapı ve genişliği (3 mm’den az pay kalırsa paçalığı kes).
- Tutamağı araca takmadan dene: iskeleti ters çevir, tek tutamağa 5 kg as (≈ 2 kat yük), kirişte çatlak ya da kalıcı eğilme olmamalı. Parmağın 20,5 mm’ye rahat girmesi.
- Artan şeridin gerçekten 8 piksel kalması (kesim payı) ve ışığın pil fişine yetip yetmediği.
- Camın yatağa boşluksuz oturması, mandal vidasının titreşimde gevşememesi, buğu önleyicinin polikarbonatı matlaştırmaması, gece LED’ler yanarken yansıma.
- Lastiğin yük altındaki gerçek çapı ve genişliği, jantın kaçıklığı; direksiyon sonda ve süspansiyon basıkken elle çevirip sürtme denemesi (100 mm’de pay yalnız 1,1 mm).
- Yedek kutusunun gözleri: salıncak, mil ve sigortalar elde olunca ölçülüp bölmeler değiştirilir; kapağın sıkılığı.
