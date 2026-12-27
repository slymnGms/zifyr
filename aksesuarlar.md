# Yol, atölye ve sergi takımı

Aracın dışında duran yedi yardımcı takım: teker takozu, işaret ayakları ve kapı, tamir sehpası, vida tepsisi, kit askısı, telefon tutucu, taşıma kapakları.

> **Durum (26 Aralık 2026):** hepsi çizim. Hiçbiri basılmadı, gerçek araçla denenmedi. Çakışma, yük ve yazılım denetimleri modelde geçiyor. **(T)** tahmin demektir.
> Şarj standı ve taşıma çantası burada değil: [`fiziki-ekler.md`](fiziki-ekler.md).

## Özet

| Takım | Baskı | Ağırlık | Süre (T) | Satın alınacak |
|---|---|---|---|---|
| [Teker takozu](#1-teker-takozu) (2 teker) | 2 A, 2 B, 4 TPU taban | 69 g | 3,5 sa | yapıştırıcı |
| [İşaret ayakları ve kapı](#2-işaret-ayakları-ve-kapı) | 6 koni, 2 tapa, 2 dirsek, 2 park ayağı | 745 g | 37 sa | Ø12 mm çubuk, 3 mm levha |
| [Tamir sehpası](#3-tamir-sehpası) | 2 eyer, 2 kol, 2 ayak, 4 çıta | 615 g | 31 sa | alüminyum profil, 9 vida |
| [Vida tepsisi](#4-vida-ve-parça-tepsisi) | 2 tepsi, 1 kapak | 477 g | 24 sa | yok |
| [Kit askısı](#5-kit-paneli-askısı) (üç kit) | 20 kol, 20 TPU tarak, 3 levha | 1050 g | 53 sa | 40 duvar vidası ve dübel |
| [Telefon tutucu](#6-telefon-tutucu) | 5 parça | 132 g | 7 sa | 20 mm cırt kemer |
| [Taşıma kapakları](#7-taşıma-kapakları) | 2 kırmızı TPU | 26 g | 1,5 sa | yok |
| **Hepsi** | | **3,1 kg** | **≈ 155 sa** | |

Ağırlıklar kabuk ve dolgu payıyla modelden hesaplanır, süre saatte 20 g kabulüyle (T). Kırmızı geçmelerin toplamı 5 g.

**Önce bas:** takoz ve taşıma kapakları (toplam 95 g, ≈ 5 sa). Askıyı elindeki kit kadar bas; üç kit birden gerekmez.

### Ortak baskı kuralları

- Malzeme mat siyah ya da koyu gri PETG. Adında `TPU95A` olanlar TPU 95A. Katman 0,2 mm, 3 çevre, %25 dolgu (T).
- STL dosyaları basılacak yönde durur, **destek gerekmez**. Uzun köprüler var: eyer ve kolun profil yuvası 20 mm, telefon yuvasının altı 24 mm. Köprü ayarın kötüyse önce `sehpa_eyer_arka` ile dene.
- `vurgu_<parça>.stl` üç eğik çizginin kırmızı geçmesidir. Tek renk yazıcıda ayrı basıp yuvasına yapıştır; çok renklide aynı parçaya ikinci gövde olarak ekle.
- En büyük parça 210 × 200 mm, 220 mm tablaya sığar.

## 1. Teker takozu

![Takoz tekerde](cizimler/aksesuar/takoz.jpg)

Araçta **mekanik park freni yok**; motor boşken araç yokuşta kayar. Takım iki kamadır: biri tekerin önüne, biri arkasına girer. Dişli çubuk lastiğin dışından geçip ikisini kilitler.

1. A ile B'yi tekerin iki yanına koy.
2. İkisini birbirine it; mandal 2 mm'lik adımlarla oturur ve geri açılmaz.
3. Çıkarırken A'nın yanındaki kulağı dışa çek.

Boşta duran iki parça aynı dişle birbirine geçer ([parçalar](cizimler/aksesuar/takoz-parca.jpg)).

| Zemin (sürtünme, T) | İki teker takozlu | Dört teker takozlu |
|---|---|---|
| Kuru beton (0,6) | 17° (%30) | 31° |
| Pürüzsüz zemin (0,4) | 11° (%20) | 22° |

- STL adetleri **iki teker** içindir. Aynı dingilin iki tekerini takozla.
- Tablo kaymaya başlama sınırıdır. Kural: **%10'dan dik yokuşta aracı bırakma**, takozlu da olsa.
- Islak, tozlu ya da buzlu zemin hesaplanmadı.
- TPU tabanı kamanın altına yapıştır; tutan odur.

## 2. İşaret ayakları ve kapı

![Kapı ve başlangıç işareti](cizimler/aksesuar/kapi.jpg)

Koni tek parçadır, üç iş görür: slalom konisi, işaret levhasının ayağı, kapı direğinin ayağı. Altı koni iç içe 128 mm yer tutar ([istif](cizimler/aksesuar/koni.jpg)).

| Yazılımın beklediği | Bu takımda |
|---|---|
| Levha işaretinin ortası yerden 10–35 cm | 222 mm |
| Park işaretinin ortası yerden 100 mm | 100,0 mm |
| İşaret kenarı ve beyaz çerçevesi | `isaretler/` içindeki 48 sayfayla aynı, ayaklar beyaz çerçeveyi örtmez |

Sayfayı **%100 ölçekte** yazdır, 3 mm levhaya yapıştır, koninin yarığına indir. Park sayfası iki `park_ayak` arasında durur, alt kenarı **yere değer** ([görsel](cizimler/aksesuar/isaret.jpg)).

**İşaret kapının yanında da üstünde de durabilir.** Tur sayacının kendi koduyla (`pi/tur.py`), yapay kamerayla denendi:

| Yer | Denenen hız | Geçiş anı hatası |
|---|---|---|
| Kapının yanında, yola 60 cm | 1,2–5 m/sn | 60 ms’den az |
| Çubuğun altında, 34,5 cm yüksekte | 1,2 ve 4 m/sn | 80 ms’den az |
| Çubuğun üstünde, 52 cm yüksekte | 2,5 m/sn | 80 ms’den az |

Üstteki işaret araç ≈ 1 m kala görüşten çıkar; sayaç bunu işaretin yüksekliğinden bilir. Yandaki işaret çizgiye daha yakına kadar görülür, süre daha kesindir: yarışta yanda dursun. Gerçek araçta denenmedi.

Kapı açıklığı 508 mm (araç 325 mm), üst pay 265 mm. Çubuk boyları: 2 × 410 mm dik, 1 × 640 mm yatay. Çubuklar sıkı geçer, yapıştırma; sökülüp koninin yanında taşınır.

## 3. Tamir sehpası

![Araç ters duruyor](cizimler/aksesuar/sehpa-ters.jpg)

Aracı düz, yan ([görsel](cizimler/aksesuar/sehpa-yan.jpg)) ve ters tutar. Yük şasiden 20 × 20 × 2 mm alüminyum profile, oradan iki ayağa gider. Gövde panellerine ve yüzgeçlere hiçbir şey değmez ([yalnız sehpa](cizimler/aksesuar/sehpa-parca.jpg)).

**Kurulum**

1. **Pili çıkar.** Alt kızağı sök (4 vida).
2. Ön eyeri kızağın dört deliğine, arka eyeri çeki yuvasının iki deliğine M3×12 havşa başlı vidayla bağla. Aracın kendi vidaları (M3×8, M3×6) kısa kalır.
3. Profili iki eyerden geçir, ön eyerin yanındaki M4×35 ile sabitle.
4. İki kolu profilin uçlarına tak, M4×50 ile bağla.
5. Aracı iki kişi kaldırıp kolların kare göbeğini ayakların yuvasına bırak.

**Çevirme:** aracı iki uçtan 40 mm kaldır, 90° çevir, bırak. Kare göbek 0, 90, 180 ve 270 derecede oturur. Ters çevirmeden önce mıknatıslı kaputları, kapakları ve gevşek parçaları çıkar.

| Denetim | Sonuç |
|---|---|
| Dört konumda ayağa ve masaya değme | yok; en az 37 mm boşluk |
| Profil, üç kat yük | 16 MPa (sınır ≈ 150) |
| Yan duruşta eyer vidası, üç kat yük | vida başına 55 N (sınır ≈ 500 N, T) |
| Devrilme | yana 27°, öne arkaya 23° |

- Ağırlık merkezi pil takılıyken hesaplandı (5,68 kg). Pilsiz merkez değişir; kare göbek dönmeyi yine tutar, ama çevirirken elini çekme.
- Sehpa tamir içindir. Üstünde teker döndürme, araca yaslanma.

## 4. Vida ve parça tepsisi

![Tepsi](cizimler/aksesuar/tepsi.jpg)

İki tepside 24 göz var; **göz numarası montaj kılavuzunun adım numarasıdır** (1 = `m01`, 24 = `m24`). Kılavuz değişirse test uyarır. Tepsiler üst üste oturur, kapak üsttekini kapatır.

Bir adımı sökerken vidasını o adımın gözüne koy, toplarken 1'den başla. En kalabalık adım `m01`: 37 vida gözün yarısını doldurmaz.

Kapak mandalsızdır, yalnız oturur. Tepsiyi ters çevirme; taşırken lastik geçir. Numaralar kabartmadır, okunması için üstünü açık renk kalemle boyayabilirsin.

## 5. Kit paneli askısı

![Kit askısı](cizimler/aksesuar/aski.jpg)

Paneller, iki duvar kolunun üstündeki TPU tarağa dik dizilir. Panel yalnız yumuşak tarağa değer. Bir kol çiftinde 9 diş var; diş arası 20 mm.

| Kit | Kol çifti | Kullanılan diş |
|---|---|---|
| Güç | 4 | 28 |
| Hız | 3 | 22 |
| Gizlilik | 3 | 24 |

- Diş sayısı her panelin en dar ölçüsünden hesaplandı; bombeli paneller birden çok diş kaplar.
- Kollar arası 12 cm çoğu panele uyar. Güç kitinin 52 cm'lik karın panelleri için bir çiftin arasını 35 cm yap.
- 10 cm'den kısa parçalar (jant kolları, halkalar, diskler, göz çizgileri) askıya uymaz; kutuda sakla.
- Kol başına iki Ø4 vida ve dübel. Üç kat yükte üst vidaya 32 N düşer. Alçıpanda alçıpan dübeli kullan.

## 6. Telefon tutucu

![Telefon tutucu](cizimler/aksesuar/telefon.jpg)

Aynı yuva iki ayağa oturur: pitte masa ayağına, sürüşte oyun koluna. Yuva yukarıdan kırlangıç dile kayar; değiştirmek için yukarı çek. [Arkadan görünüş](cizimler/aksesuar/telefon-arka.jpg).

- Telefon eni **64–88 mm**, kalınlığı kılıfla **15 mm**'ye kadar (T). Üst çeneyi bastır, mandal 2 mm'lik adımla tutar; açmak için alttaki kulağı yana çek.
- Kol eyeri tek 20 mm cırt kemerle bağlanır, altında TPU yastık vardır. **Oyun kolu ölçülmedi**: eyer 64 × 46 mm düz bir yüzey ister. Kemerin tuş ya da havalandırma deliği kapatmadığına bak.
- Telefon yatay durur, şarj kablosu yandan girer. Masa ayağının içindeki delik kabloyu arkada toplar.
- Aracı telefondan sürerken tutucuda değil elinde tut: basılı tutma güvenliği ele göredir.

## 7. Taşıma kapakları

![Ön kapak](cizimler/aksesuar/kapak-on.jpg)

![Arka kapak](cizimler/aksesuar/kapak-arka.jpg)

İki kırmızı TPU kapak kamera camlarını çizilmeye karşı örter. Kapağın tapası kameranın çukuruna girer, **cama değmez**. Kırmızı şerit yere kadar iner ve aracın dışına uzanır: takılı unutursan görürsün.

- **Şarj portu ayrı bir tapa almaz.** Port, kapalı kapağın altında; arada ince bir tapaya bile yer yok (≈ 0,2 mm). Arka kapağın üst kolu şarj kapağının 27 mm'sinin 22'sini örtüp onu yolda kapalı tutar.
- Kapak takılıyken sürme. Yazılım takılı kapağı tanımaz; kamera karanlık görür.
- Sıkılık yan başına 0,15 mm (T). Gevşek ya da sıkıysa `KP['siki']` değerini değiştirip yalnız kapağı yeniden bas.

## Alınacaklar

| Parça | Adet | Nerede |
|---|---|---|
| Alüminyum kutu profil 20 × 20 × 2 mm, **636 mm** | 1 | sehpa |
| M3×12 havşa başlı vida | 6 | iki eyer |
| M4×50 vida ve somun | 2 | sehpa kolları |
| M4×35 vida ve somun | 1 | ön eyer |
| Ø12 mm ahşap çubuk, 1 m | 2 | kapı (410 + 410 + 640 mm) |
| 3 mm köpük levha ya da karton, A4 | işaret başına 1 | işaretler |
| Ø4 vida ve dübel | kol başına 2 (üç kit: 40) | askı |
| 20 mm cırt kemer, ≈ 40 cm (T) | 1 | oyun kolu |
| PETG siyah/gri 2,7 kg, kırmızı 5 g | | |
| TPU 95A siyah 375 g, kırmızı 26 g | | |
| Plastik yapıştırıcısı | 1 | geçmeler, takoz tabanı |

Hiçbiri satın alınmadı, fiyat araştırılmadı.

## Gerçek parça bekleyenler

| Ölçülecek | Etkilediği | Değişecek yer |
|---|---|---|
| Lastiğin gerçek çapı, eni ve dişi | takozun oyuğu ve çubuğu | araç modeli, sonra `aksesuar_olc.py` |
| Şasi deliklerinin yeri ve insert derinliği | eyerler, M3 vida boyu | araç modeli |
| Aracın gerçek ağırlığı ve ağırlık merkezi | sehpa göbeğinin yüksekliği | `out/kutle.json` |
| Telefonun eni ve kalınlığı | çene | `TL` |
| Oyun kolunun üst yüzü | eyer ve yastık | `KOL` |
| Basılmış burun ve kuyruk panelleri | iki taşıma kapağı | `KP` |
| Kit panellerinin basılmış hâli | tarak dişleri | `AS` |
| Levhanın kalınlığı | koni ve park ayağı yarığı | `KART` |
| Zemindeki gerçek sürtünme | takozun yokuş sınırı | 5,7 kg yükle eğimli tahtada dene |

İlk baskıda sırayla dene: takozun mandalı, telefon mandalı, kapağın sıkılığı, koni yarığı. Dördü de ince toleransa bağlı.

## Dosyalar ve yeniden üretme

| Ne | Nerede |
|---|---|
| Parçalar | `blender/v3/src/aksesuar_yol.py`, `aksesuar_atolye.py`, `aksesuar_tasima.py` |
| Araçtan okunan ölçüler | `blender/v3/src/aksesuar_olcu.json` (elle değiştirme) |
| STL ve özet | `blender/v3/stl/aksesuar/`, `ozet.json` |
| Görseller | `cizimler/aksesuar/` |

Araç modeli değişince `blender/v3` içinde sırayla:

```bash
B=/Applications/Blender.app/Contents/MacOS/Blender
$B -b out/montaj.blend -P tools/kutle.py -- --yaz
$B -b out/montaj.blend -P tools/aksesuar_olc.py
$B -b --factory-startup -P tools/aksesuar_stl.py
$B -b out/montaj.blend -P tools/aksesuar_test.py
$B -b out/montaj_gercek.blend -P tools/aksesuar_render.py -- hepsi 1200 40
```

`aksesuar_stl.py` kapalı gövde, parça sayısı, tabla ve sarkma; `aksesuar_test.py` çakışma, yük, devrilme ve yazılım uyumu denetler. İkisi de `GECTI` ile bitmeli. Tek görsel için `hepsi` yerine adını yaz (`takoz`, `sehpa_ters`, …).
