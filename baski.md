# Baskı dosyaları ve basım sırası

`baski/` altındaki her STL tek baskıdır: mm ölçekli, kapalı, tablaya yatırılmış. Üreten betik (model değişince yeniden koştur, tablo da yenilenir):

    /Applications/Blender.app/Contents/MacOS/Blender -b blender/v3/out/montaj.blend --python blender/v3/tools/baski.py

`3-moduller` ve `4-govde` depoya konmadı (≈ 58 MB): betik onları yeniden üretir. Hepsi, çekirdeklere bölünmüş (≈ 2 dk): `bash blender/v3/tools/baski_hepsi.sh`.

Duvarı 0,8 mm’nin altında görünen parçalarda ince yer çoğunlukla pah ucu ya da klips dudağıdır; dilimleyicide “ince duvar” seçeneğini aç ve önizlemede bak.

(T) işaretli sayılar tahmindir. **Hiçbir parça henüz basılmadı.** Önce deneme baskısını yap, sonra takımı bas.

## Ayarlar

| | PETG (yapı, gövde) | ASA (`9-isiya-yakin`) | TPU 95A (conta, rakor) | Şeffaf PETG (difüzör) |
|---|---|---|---|---|
| Nozul / katman | 0,4 / 0,2 mm | 0,4 / 0,2 mm | 0,4 / 0,2 mm | 0,4 / 0,2 mm |
| Cidar / dolgu | taşıyıcı parçada 5 cidar, % 50; gövdede 3 cidar, % 15 | 5 cidar, % 50 | 3 cidar, % 20 | 2 cidar, % 100 |
| Isı (T) | 240 / 80 °C | 250 / 100 °C, kapalı yazıcı | 225 / 50 °C | 240 / 80 °C |

- Tabla 220 × 220 × 250 mm sayıldı. Sığmayan parça bölünmüş geldi (adı `_1`, `_2`); derz epoksiyle yapışır.
- **`9-isiya-yakin` ASA ya da PA-CF basılır, PETG basılmaz.** Güç kartı braketi ve şasi kablo eyerleri motora ya da ESC’ye 5 mm’den yakın durur (en yakını 0,3 mm). Motor çevresi 67 °C hesaplandı, fan durursa 112 °C (T); PETG 75–80 °C’de, ASA ≈ 100 °C’de yumuşar. Fan durursa ASA da yetmez: motor sıcaklık sensörü çalışmadan araç sürülmez. `tools/dayanik_test.py`, 5 mm’den yakın PETG bulursa kalır.
- Tabloda **(kenarlık)** yazan parça tablaya 3 cm²’den az değer: dilimleyicide 5–8 mm kenarlık (brim) aç.
- **60 A sigorta kapağı (`8-kapak`) yalnız polikarbonat (PC), siyah.** Sigortanın saplaması 30 A’de ≈ 89, 40 A’de ≈ 122 °C hesaplandı; PETG ve ASA orada yumuşar. Nozul ≈ 270–290, tabla ≈ 110 °C, kapalı yazıcı (T); üst yüzü tablaya, desteksiz. Kendi yazıcında PC basılmıyorsa baskı servisine ver.
- Renk: söküm kolu koyu gri, yalnız tutamağı kırmızı (boya ya da bant). Hava kanalı ve fan gövdesi koyu gri. Ayrıntı: [`kaplama.md`](kaplama.md).

## Önce deneme (≈ 2 saat, T)

1. `klips_sasi_1` ve bir `frame_nodes_T0`: Ø 6 karbon boru yatağa elle girmeli (yatak Ø 6,24). Girmezse dilimleyicide yatay delik payını + 0,1 mm yap.
2. Isı somunu: delikler M3 için Ø 4,0, M2,5 için Ø 3,4, M2 için Ø 2,8. **Elindeki somunun dış çapını ölç**; delik ondan 0,5–0,6 mm küçük olmalı. Değilse `blender/v3/tools/somun_et.py` içindeki `SOMUN` satırını değiştir: baskı dosyası da denetim de oradan okur.
3. Çekme: `0-deneme/olcu_cubugu` tam 150,0 mm çizildi. Soğuyunca kumpasla ölç; dilimleyicide XY ölçeğini 150 ÷ ölçülen yap. Panelin en uzak iki bağlantısı 157 mm arayla durur: % 0,4 çekme orada 0,6 mm eder (T). Yan panellerin ve kuyruk ortasının ikinci pim deliği bu yüzden 1 mm yarıktır.

## Sıra

1. **İlk sürüş takımı** (`1-ilk-surus` ve `9-isiya-yakin`): güç kartı braketi, burun dayaması, pil tablası, şasi kablo eyerleri, Pi ayağı, kat levhası ve onu taşıyan çıplak kafes (dört direk, T1–T2–T3 düğümleri, iki çember, kat kulakları). Kat levhası şasiye değil iskelete asıldığı için kafes de gerekir. Panel, ışık ve sensör taşıyıcı istemez.
2. **İskeletin kalanı** (`2-iskelet`): burun ve kuyruk düğümleri, panel kulakları, mıknatıs dayamaları, kablo kanalı, park klipsleri. İlk sürüşten sonra aynı borulara takılır.
3. **Modüller** (`3-moduller`), 4. **Gövde** (`4-govde`), 5. **Alt taban** (`5-alt-taban`), 6. **Esnek** (`6-esnek`), 7. **Işık** (`7-isik`).

<!-- toplam -->
| Takım | Dosya | Gram (T) | Süre (T) |
|---|---|---|---|
| `0-deneme` | 1 | 6 | 1 saat |
| `9-isiya-yakin` | 13 | 39 | 5 saat |
| `1-ilk-surus` | 25 | 342 | 30 saat |
| `2-iskelet` | 49 | 50 | 9 saat |
| `3-moduller` | 29 | 214 | 25 saat |
| `4-govde` | 30 | 705 | 71 saat |
| `5-alt-taban` | 14 | 91 | 10 saat |
| `6-esnek` | 26 | 2 | 2 saat |
| `7-isik` | 30 | 33 | 8 saat |
| `8-kapak` | 1 | 3 | 0 saat |
| **Toplam** | 218 | 1486 | 160 saat |
<!-- /toplam -->

## Karbon boru (Ø 6 × 4 mm)

<!-- boru -->
| Boru | Adet | Kesim boyu mm |
|---|---|---|
| frame_tubes_on | 2 | 74,5 |
| frame_tubes | 2 | 172,2 |
| frame_tubes_arka | 2 | 135,9 |
| **Toplam** | 6 | 765 + kesim payı |
<!-- /boru -->

Kesilen ucu zımparala (tozunu soluma), boruyu yatağa kuru dene, sonra epoksile. Kurma sırası montaj kılavuzunun 4. adımında.

## Gövde direkleri

Direkler tam boy delikli (Ø 3,3). İçine **M3 gijon** (dişli çubuk) koy, alt ucu şasi somununa, üstte ısı somununa. Gijonsuz direk, yandan 10 g’de altındaki dar boyundan (Ø 6,4) kırılır (T). Gijon **8.8 sınıfı** olsun: aynı yükte dar boyunda ≈ 650 MPa hesaplandı, yani akma sınırında (T).

## Burun dayaması

`burun_dayama` şasi tamponunun üstüne alttan iki M3 × 8 havşa vidayla bağlanır, arka ucu ön diferansiyel kutusunun 0,2 mm önünde durur. Duvara çarpmada gövde burnu birkaç mm ezilince yük bu iki koldan şasiye geçer; dört basılı direğe yalnız gövdenin kendi ataleti kalır. Kolların arası ön kamera kablosuna açıktır. Ölçü modeldeki genel tampona göredir: **şasi gelince tamponu ve diferansiyel kutusunu ölç**, `src/fiziki_olcu.py` → `DAYAMA`’yı düzelt, sonra bas.

## X0 fişini takıp çıkarma

X0 ≈ 100 N ister (T). Bu kuvvet kat levhasından geçerse levha kırılır; o yüzden kartın üstünde bir **söküm kolu** var. Kol, X0’ın iki yanındaki yataklara asılıdır. Tutamağı çekince iki plastik itici ana karttaki deliklerden inip şasideki güç kartına basar. İticilerin altında braketin iki dik duvarı durur. Böylece fişi ayıran kuvvet iki kart arasında kalır, levhaya binmez.

- **Takarken:** kol yatık ve çıtçıtında olsun. İki başparmakla kolun iki yatağına bastır; gövdenin dört direk vidasını fiş oturduktan sonra sık.
- **Sökerken:** pil çıkmış, orta kaput açık olsun. **Önce dört direk vidasını sök.** Kırmızı tutamağı tek elle yukarı çek (≈ 21 N, 2 kg kaldırır gibi). Kol 64° döner, iticiler 10 mm iner, fiş ayrılır. X0 aracın sol yarısındadır, gövdenin ağırlığı sağda kalır: öbür elinle sağ eşiği hafifçe destekle, yana yatmasın. Kolu çıtçıtına geri yatır (gövdenin ≈ 19 N ağırlığı fişi yeniden takmaz; kol dik kalırsa kaput kapanmaz), sonra gövdeyi eşiklerinden kaldır.
- **Vida unutulduysa** kol sert gelir. Zorlama: kol ve yatak 100 N’a göre hesaplandı.

![Önce, kol yatık ve kol çekili: ana kartın üstünde söküm kolu](blender/v3/previews/36_x0_sokum_kolu.jpg)

Kol, iki yatak ve iki itici PETG basılır. Satın alınacak: iki çelik mil Ø 4 × 12 mm ve iki M3 × 10 vida. İticiler yatık basılır; ana kartın ve kat levhasının deliklerinde serbest kaymalıdır, sıkarsa zımparala.

Neden bu yol seçildi:

| Yol | Artısı | Neden seçilmedi |
|---|---|---|
| X0’ın iki yanına sökme vidası | en güçlüsü | fiş 10 mm yol ister: vida başına ≈ 20 tur, alet gerekir, iki yan sırayla çevrilmezse fiş çarpılır |
| Kat levhasını kalınlaştırmak | yeni parça yok | kuvvet yine levhadan geçer; gövde ağırlaşır, fiş birden kurtulunca gövde fırlar |
| **Söküm kolu (seçilen)** | aletsiz, kuvvet levhaya girmez, iniş yolu sınırlı | beş küçük baskı ve iki mil ekler; ana kartta kolun altına yüksek parça konmaz (sağda ≤ 11,5, solda ≤ 5 mm) |

## MODUL taban kartı kiti

Bu dört klips yalnız [MODUL kartı](elektrik/modul-kartlari-sema.md#modul) boş modül yerine takılırsa basılır; olağan aracın baskı listesinde yoktur. Kartın kablosunu ön bölge kartından kata kadar tutarlar. Dosyalar `blender/v3/stl/modul/`, malzeme PETG, her birinden bir tane.

| Klips | Nereye | Nasıl tutunur |
|---|---|---|
| `klips_ek_1` | burun köprüsünün sağ çubuğu (5 × 5 mm) | alttan geçme |
| `klips_ek_2` | sağ üst ön boru (Ø 6) | içeriden dışarı geçme |
| `klips_ek_3` | katın sağ ön askı ayağı | geçme |
| `klips_ek_4` | kat levhasının boş modül deliği, x −77,5 / 218,5 mm | bir M2.5 × 6 vida |

Kablo `F_EK` demetinden tezgâhta çatallanır ve ön modülle gelir. Araçta önce klipsleri tak, kabloyu yataklara bastır, en son fişini modüle tak. Geçmelerin sıkılığı basılı parçada denenmedi (T); bol gelirse klipsin dibine ince bir bağ yeter. Yeniden üretmek ve sınamak için: `bash blender/v3/tools/ek_modul_kit.sh`.

## Dayanım özeti (T)

`blender/v3/tools/dayanim.py`: kiriş modeli, PETG tasarım sınırı 20 MPa (kopma ≈ 45). Gövde panellerinin katkısı sayılmadı, yani sonuç kötümser.

<!-- dayanim -->
| Yük | En zorlanan yer | Gerilim MPa | Sonuç |
|---|---|---|---|
| X0’ı takma, yataklara bastırarak (100 N) | söküm direği / kat levhası | 9 / 5 | geçer |
| X0’ı söküm koluyla sökme (100 N), yük iki yanda eşit | kat levhası / söküm direği | 10 / 8 | geçer |
| Aynısı, yükün % 60’ı bir yanda | kat levhası / söküm direği | 15 / 14 | geçer |
| Söküm kolunun kendisi, % 60 bir yanda | mil deliği / ayak / kol | 18 / 17 / 15 | geçer |
| Kolsuz sökme (eski yol: kat levhasından çekmek) | kat levhası | 38 | **sınırı aşıyor**, yapma |
| X0’ı vidayla çekme ya da eşikten kaldırma | kat levhası | 87 | **kırılır**, yapma |
| Yandan 10 g | direk boynu (Ø 6,4) / gövde direği | 19 / 15 | geçer; içindeki gijon ≈ 650 MPa, 8.8 sınıfının akma sınırında |
| Duvara 1 m/sn (320 N), dayama **yok** | direk boynu | 29 | sınırı aşar |
| Duvara 1 m/sn (320 N), dayama **var** | direk boynu | 14 | geçer |
| Duvara 2 m/sn (1.270 N), dayama **yok** | direk boynu | 114 | **kırılır** |
| Duvara 2 m/sn (1.270 N), dayama **var** | direk boynu / dayama kolu | 55 / 8 | **direk yine kırılır**; dayama hesapta dayanır, şasinin kendisi hesaplanmadı. Direk ≈ 1,2 m/sn’ye kadar sınırın altında |
| Önden 20 g | direk boynu / çember | 48 / 34 | kopma sınırında; ≈ 8 g’ye kadar rahat |
| Ters dönme 10 g | gövde direği, T1 kirişi, çember | 59 / 43 / 41 | direk gijonsuz kırılır; ≈ 3,4 g rahat, ≈ 7,5 g kopma |
| Gövdeden kaldırma, iki yandan, 2 g | gövde direği | 8 | geçer |
| Gövdeden kaldırma, tek elle arka köşeden, 1,5 g | T3 kirişi | 11 | geçer; yüzgeçten kaldırma |

100 N fişin veri değerinden tahmindir. İlk sökmede tutamağı el kantarıyla çek: kantar 21 N’u geçerse fiş 100 N’dan çok istiyor demektir, dur. İki kart kendi içinde de geçer: güç kartı ≈ 34, ana kart ≈ 60 MPa (FR4 sınırı 200).

Güç kartı braketi elle hesaplandı: braket plakaya 4 × M3 ile bağlı. X0 ortadan çekilirse vida başına ≈ 37 N, bir ucundan çekilirse ≈ 75 N düşer. Kartın kendi beş vidasında en çok ≈ 45 N. PETG içinde M3 somun ≈ 500 N taşır, yani beş vida yeter. Pimler yalnız konum verir. Sol kılavuz pim 1 mm kalın dilde durur: en zayıf yer odur, yandan zorlama.

Bu turda bulunup düzeltilen iki ciddi hata: braketin iki vidası metal plakanın dışına, plastik yan korumaya denk geliyordu; kat levhasının orta yarımadası iskelete hiç bağlı değildi (artık T1’den inen iki askı ve 2 × M3 taşıyor).
<!-- /dayanim -->

## Elle kapatılacak iki yer

- `on_perde` iki ayrı kanattır; köprü kanalının koluna epoksile. Kanat, sabit dil ve davlumbaz arasındaki yarıkları (borunun altında ≈ 6 × 35 mm) sünger bantla kapat.
- `on_bolme`: rafı tablaya gelecek şekilde bas (desteksiz), iki `on_bolme_yan` parçasını üstüne epoksile. Kat levhasının iki ön vidası bu yüzden **M3x10**. Sacın önündeki 8 mm’lik yarığı kapatma: ESC oradan soğur.
- Pi’nin sağ arka deliğinin altına 2 mm M2,5 naylon pul koy: o direk, microSD yuvası üstünden geçsin diye alçak.

## İz genişliği: kit gelince tek ölçü

Satıcı 210 ve 265 mm diyor. Model 265 mm ile çizili: 265 + 43 (lastik eni) = 308, satıcının “en 310 mm”siyle tutar; 210 ile tutmaz.

1. Kiti düz yere koy, iki ön tekerin **dıştan dışa** genişliğini ölç (W), sonra lastiğin enini (b).
2. İz = W − b. `blender/v3/src/ortak.py` → `KIT['track']` (cm). Salıncak, amortisör, rot ve aks yerleri bundan türer; başka sayı girilmez.
3. Yeniden derle, dört testi koştur.

| Ölçülen iz | Ne olur |
|---|---|
| 260–270 mm | Yalnız yeniden derle. Davlumbazla teker arası her yanda en çok 2,5 mm oynar |
| ≈ 210 mm | Teker 27,5 mm içeri gelir: iç yüzü x 84 mm’ye iner, davlumbaza (x 86–98) ve boylama borulara (x 78 ± 5) girer. Gövde bu kite oturmaz. Yan başına 27,5 mm uzatma aksı ve rulmanı zorlar; önerim kiti değiştirmek |

Satın almadan önce satıcıdan bu ölçünün fotoğrafını iste.

## Kopukluk denetimi

`baski.py` her parçanın kaç ayrı baskı olduğunu sayar. Listede (`ADA`) gerekçesi yazılı olanlar dışında her parça tek parça olmalıdır; değilse `KOPUK` yazar ve hata koduyla biter. Tablaya sığmayan parça bölünürken derzde 15 mm³’ten büyük bir parça düşerse de aynı hatayı verir. `blender/v3/tools/kopuk_ada.py` ayrıca her ısı somununun ve pirinç dikmenin ana gövdeye oturduğuna bakar: göbeği tümüyle kesilen vida, STL tek parça göründüğü için ada sayımından kaçıyordu. Aynı ölçüt montaj testinin 8. maddesidir. İlk taramada bulunup düzeltilenler:

- **Pil tablası:** dıştaki ön dayama tabladan taşıyordu ve havadaydı. Kaldırıldı; ortadaki ve içteki dayama yeter.
- **Burun köşesi kulakları (T0 ve T1, dört adet):** ön davlumbaz üstten inerken kulağın kolunu kesiyordu. Artık davlumbazın iç kanadında alttan açık yarıklar var.
- **Arka tampon orta parçası:** iki vida pulu tampona bağlı değildi. Yatay kolla bağlandı.
- **IR tabancası:** kulak yatağa yalnız satın alınan tüple bağlıydı. Tüpü saran basılı yaka eklendi.
- **Pi’nin yanındaki X5 kablo eyeri:** Pi’nin takılma yolunda kaldığı için başı kopuktu. Eyer bu yola artık konmuyor.
- **Kat levhasının derzindeki X5 eyeri:** levha s 372,7 mm’de iki baskıya bölünüyor, eyerin kolu tam oradan geçiyordu ve başı düşüyordu. Derz artık pil ağzında eyerin çevresinden dolaşıyor (`DERZ_CEP`); eyer bütünüyle arka yarıda kalıyor.
- **Ön taşıyıcıdaki orta LED rafı:** yalnız soldan tutuluyordu; parça ortadan bölününce rafın sağ yarısı (53 mm³) düşüyordu. Sağa da kol eklendi.
- **Yüzgeç vidasının göbeği (iki yan, 26 Aralık 2026):** davlumbazın takılma yolu göbeğin kolunu kesiyordu, vida havadaki bir somuna giriyordu. Kol artık lastiğin üstünden, davlumbazdaki üstü açık yarıktan geçip T3 düğümüne 8 × 9 mm kökle bağlanıyor; tam sıkışmada lastiğe 2 mm kalıyor. Yük hesabı kaba (T): vidada 20 N ile kökte ≈ 9 MPa, en dar kesitte ≈ 18 MPa; PETG ≈ 50 MPa.
- **Yan modül kartının arka vida göbeği (iki yan):** ray kirişine 0,1 mm kala bitiyordu. Göbek kirişin içine uzatıldı.
- **Burun alt panelinin dili:** zemin algılayıcısının ağzı üstünde iki parça (43 mm³) havadaydı. Dil orada artık kesiliyor.
- **Sağ kuyruk köşesi:** flanş kabuğa 0,1 mm kala bitiyordu. Baskı dosyasında kaynatılıyor. Kaynatma 26 Aralık 2026’ya kadar parçanın kendisini de yitirebiliyordu; artık hacim, ada ve delik tutmazsa sonuç alınmıyor.

## Delik denetimi

Vida, pim ve ısı somununun yeri baskı dosyasından tek tek kesilir. Her kesimden sonra deliğin içinde et kalıp kalmadığı ölçülür. Kalmışsa `baski.py` `DELIK` yazar ve hata koduyla biter; 26 Aralık 2026’ya kadar yalnız uyarı veriyordu. O gün düzeltilenler:

- **Arka taşıyıcı, ön tampon (iki delik), sol kalça:** bu yerler başka bir kesiciyle zaten boşalmıştı. İkinci kesim hacmi değiştirmediği için “açılamadı” sayılıyordu.
- **Yüzgeç kabukları (`fin_L`, `fin_R`):** içi dolu blok olarak çıkıyordu; itme pimi, vidası ve çekirdek girecek yer bulamazdı. Artık 1,2 mm cidarlı, altı ve burnu açık kabuk.

Kat levhası bilerek iki parçadır: ESC kablosunun çıktığı yarık (x 57–70 mm) ortadaki yarımadayı ayırır. Yarımadayı T1’den inen iki askı taşır.

## Parça tablosu

Duvar: en ince yer (alanın en ince % 1’i sayılmadan). Destek: destek isteyen alan. Yukarı: parçanın araçtaki hangi yönü tablada yukarı bakar.

<!-- tablo -->
**0-deneme** (PETG)

| Parça | Ölçü mm | Duvar mm | Yukarı | Taban cm² | Destek cm² | Gram | Süre |
|---|---|---|---|---|---|---|---|
| `olcu_cubugu` | 150 × 10 × 4 | 4,0 | üst | 15,0 | – | 6,5 | 32 dk |

**9-isiya-yakin** (ASA)

| Parça | Ölçü mm | Duvar mm | Yukarı | Taban cm² | Destek cm² | Gram | Süre |
|---|---|---|---|---|---|---|---|
| `guc_braket` | 86 × 136 × 56 | 0,8 | üst | 12,0 | 29,7 | 36,8 | 193 dk |
| `klips_sasi_1` | 8 × 8 × 31 | 0,5 | üst | 0,5 (kenarlık) | 0,2 | 0,2 | 13 dk |
| `klips_sasi_11` | 5 × 35 × 29 | 0,5 | ön | 0,0 (kenarlık) | – | 0,2 | 12 dk |
| `klips_sasi_12` | 15 × 46 × 8 | 0,5 | ön | 0,0 (kenarlık) | 1,1 | 0,3 | 7 dk |
| `klips_sasi_13` | 11 × 37 × 30 | 0,9 | ön | 0,0 (kenarlık) | – | 0,2 | 13 dk |
| `klips_sasi_16` | 19 × 37 × 10 | 0,5 | ön | 0,0 (kenarlık) | 0,8 | 0,2 | 7 dk |
| `klips_sasi_17` | 20 × 42 × 10 | 1,2 | ön | 0,0 (kenarlık) | 0,8 | 0,2 | 7 dk |
| `klips_sasi_18` | 34 × 11 × 30 | 1,2 | sol yan | 0,0 (kenarlık) | – | 0,2 | 13 dk |
| `klips_sasi_2` | 12 × 32 × 8 | 0,5 | ön | 0,0 (kenarlık) | 0,6 | 0,2 | 6 dk |
| `klips_sasi_3` | 8 × 8 × 26 | 0,5 | üst | 0,5 (kenarlık) | 0,2 | 0,2 | 11 dk |
| `klips_sasi_4` | 19 × 11 × 12 | 1,0 | sağ yan | 0,3 (kenarlık) | 0,5 | 0,2 | 7 dk |
| `klips_sasi_5` | 8 × 21 × 8 | 0,5 | arka | 0,0 (kenarlık) | 0,4 | 0,2 | 6 dk |
| `klips_sasi_6` | 8 × 8 × 30 | 0,5 | üst | 0,5 (kenarlık) | – | 0,2 | 13 dk |

**1-ilk-surus** (PETG)

| Parça | Ölçü mm | Duvar mm | Yukarı | Taban cm² | Destek cm² | Gram | Süre |
|---|---|---|---|---|---|---|---|
| `battery_tray` | 52 × 146 × 14 | 0,7 | üst | 61,0 | 0,6 | 13,5 | 65 dk |
| `body_post_0` | 45 × 12 × 12 | 1,5 | sol yan | 0,2 (kenarlık) | 3,8 | 3,2 | 23 dk |
| `body_post_1` | 45 × 12 × 12 | 1,5 | sol yan | 0,2 (kenarlık) | 3,8 | 3,2 | 23 dk |
| `body_post_2` | 47 × 12 × 12 | 1,1 | sol yan | 0,1 (kenarlık) | 4,1 | 3,3 | 23 dk |
| `body_post_3` | 47 × 12 × 12 | 1,1 | sol yan | 0,1 (kenarlık) | 4,1 | 3,3 | 23 dk |
| `burun_dayama` | 38 × 76 × 14 | 3,0 | üst | 7,3 | 14,1 | 17,4 | 89 dk |
| `deck_ek_sag` | 17 × 38 × 3 | 3,0 | üst | 6,5 | – | 2,3 | 14 dk |
| `deck_ek_sol` | 51 × 38 × 3 | 3,0 | üst | 19,4 | – | 6,5 | 32 dk |
| `deck_plate_1` | 58 × 197 × 16 | 1,6 | üst | 53,2 | 0,4 | 26,3 | 121 dk |
| `deck_plate_2` | 70 × 173 × 32 | 1,0 | üst | 62,8 | 0,6 | 22,1 | 108 dk |
| `deck_plate_3` | 217 × 146 × 40 | 0,5 | üst | 125,0 | 1,4 | 44,2 | 205 dk |
| `deck_plate_4` | 135 × 157 × 43 | 1,6 | üst | 81,4 | 0,7 | 42,0 | 196 dk |
| `frame_hoops_1` | 64 × 170 × 91 | 1,5 | üst | 10,6 | 11,6 | 21,6 | 135 dk |
| `frame_hoops_2` | 64 × 170 × 91 | 1,3 | üst | 10,9 | 12,0 | 21,7 | 136 dk |
| `frame_kulak_kat_B_1` | 43 × 13 × 29 | 0,5 | sağ yan | 1,6 (kenarlık) | 4,4 | 4,8 | 36 dk |
| `frame_kulak_kat_B_2` | 43 × 13 × 29 | 0,5 | sol yan | 1,6 (kenarlık) | 4,1 | 4,7 | 35 dk |
| `frame_nodes` | 186 × 74 × 45 | 0,5 | üst | 0,4 (kenarlık) | 38,5 | 38,0 | 194 dk |
| `frame_nodes_T2` | 195 × 38 × 39 | 0,5 | üst | 0,1 (kenarlık) | 27,9 | 22,4 | 120 dk |
| `frame_nodes_T3` | 216 × 194 × 29 | 1,7 | üst | 0,0 (kenarlık) | 32,8 | 28,5 | 145 dk |
| `klips_pil_1` | 42 × 22 × 22 | 0,5 | sağ yan | 0,0 (kenarlık) | – | 0,3 | 11 dk |
| `sokum_itici_L` | 31 × 8 × 5 | 2,0 | sol yan | 0,6 (kenarlık) | 0,5 | 0,8 | 8 dk |
| `sokum_itici_R` | 31 × 8 × 5 | 2,0 | sol yan | 0,6 (kenarlık) | 0,5 | 0,8 | 8 dk |
| `sokum_kolu` | 38 × 74 × 18 | 1,7 | üst | 1,0 (kenarlık) | 7,9 | 7,4 | 44 dk |
| `sokum_yatak_L` | 12 × 22 × 15 | 0,8 | üst | 1,7 (kenarlık) | – | 1,4 | 13 dk |
| `sokum_yatak_R` | 14 × 22 × 21 | 1,4 | üst | 2,0 (kenarlık) | – | 1,9 | 17 dk |

**2-iskelet** (PETG)

| Parça | Ölçü mm | Duvar mm | Yukarı | Taban cm² | Destek cm² | Gram | Süre |
|---|---|---|---|---|---|---|---|
| `frame_dayama_1` | 12 × 10 × 16 | 1,1 | sol yan | 0,5 (kenarlık) | 0,4 | 0,5 | 10 dk |
| `frame_dayama_2` | 12 × 10 × 16 | 1,1 | sağ yan | 0,5 (kenarlık) | 0,4 | 0,5 | 10 dk |
| `frame_dayama_3` | 12 × 16 × 8 | 0,7 | alt | 0,7 (kenarlık) | 0,3 | 0,5 | 7 dk |
| `frame_dayama_4` | 12 × 16 × 8 | 0,7 | alt | 0,7 (kenarlık) | 0,3 | 0,5 | 7 dk |
| `frame_dayama_5` | 9 × 8 × 15 | 1,1 | sol yan | 0,5 (kenarlık) | 0,4 | 0,4 | 9 dk |
| `frame_dayama_6` | 9 × 8 × 15 | 1,1 | sağ yan | 0,5 (kenarlık) | 0,4 | 0,4 | 9 dk |
| `frame_dayama_7` | 8 × 14 × 7 | 0,4 | alt | 0,5 (kenarlık) | 0,3 | 0,3 | 6 dk |
| `frame_dayama_8` | 8 × 14 × 7 | 0,4 | alt | 0,5 (kenarlık) | 0,3 | 0,3 | 6 dk |
| `frame_kulak_haunch_L_B_1` | 17 × 9 × 9 | 1,2 | ön | 0,4 (kenarlık) | 0,5 | 0,7 | 9 dk |
| `frame_kulak_haunch_L_B_2` | 8 × 8 × 12 | 0,2 | sol yan | 0,6 (kenarlık) | 0,4 | 0,5 | 9 dk |
| `frame_kulak_haunch_R_B_1` | 22 × 9 × 10 | 0,5 | arka | 0,3 (kenarlık) | 0,7 | 0,7 | 9 dk |
| `frame_kulak_haunch_R_B_2` | 8 × 8 × 12 | 0,3 | sağ yan | 0,6 (kenarlık) | 0,4 | 0,5 | 9 dk |
| `frame_kulak_side_L_B` | 8 × 9 × 6 | 1,5 | alt | 0,4 (kenarlık) | – | 0,3 | 6 dk |
| `frame_kulak_side_R_B` | 8 × 9 × 6 | 1,5 | alt | 0,4 (kenarlık) | – | 0,3 | 6 dk |
| `frame_nodes_K_1` | 46 × 51 × 85 | 1,6 | üst | 0,8 (kenarlık) | 6,5 | 7,1 | 67 dk |
| `frame_nodes_K_2` | 27 × 51 × 85 | 1,6 | üst | 0,8 (kenarlık) | 6,2 | 7,0 | 66 dk |
| `frame_nodes_T0` | 208 × 46 × 82 | 1,0 | üst | 0,9 (kenarlık) | 17,2 | 14,6 | 100 dk |
| `kanal_govde_1` | 25 × 147 × 26 | 0,5 | sol yan | 1,1 (kenarlık) | 14,5 | 4,5 | 34 dk |
| `kanal_govde_2` | 20 × 94 × 11 | 0,6 | sağ yan | 9,9 | – | 2,7 | 18 dk |
| `kanal_govde_3` | 15 × 70 × 11 | 0,6 | sağ yan | 7,0 | – | 1,9 | 15 dk |
| `kanal_kapak_1` | 9 × 94 × 1 | 1,0 | üst | 8,7 | – | 1,1 | 8 dk |
| `kanal_kapak_2` | 5 × 147 × 1 | 1,0 | üst | 6,8 | – | 0,9 | 7 dk |
| `kanal_kapak_3` | 9 × 70 × 1 | 1,0 | üst | 6,3 | – | 0,8 | 7 dk |
| `park_klips_K_ARKA_A` | 5 × 5 × 4 | 4,4 | üst | 0,2 (kenarlık) | – | 0,1 | 5 dk |
| `park_klips_K_ARKA_B` | 5 × 5 × 4 | 4,4 | üst | 0,2 (kenarlık) | – | 0,1 | 5 dk |
| `park_klips_K_ON_A` | 5 × 5 × 4 | 4,4 | üst | 0,2 (kenarlık) | – | 0,1 | 5 dk |
| `park_klips_K_ON_B` | 5 × 5 × 4 | 4,4 | üst | 0,2 (kenarlık) | – | 0,1 | 5 dk |
| `park_klips_K_SAG_A` | 5 × 5 × 4 | 4,4 | üst | 0,2 (kenarlık) | – | 0,1 | 5 dk |
| `park_klips_K_SAG_B` | 5 × 5 × 4 | 4,4 | üst | 0,2 (kenarlık) | – | 0,1 | 5 dk |
| `park_klips_K_SOL_A` | 5 × 5 × 4 | 4,4 | üst | 0,2 (kenarlık) | – | 0,1 | 5 dk |
| `park_klips_K_SOL_B` | 5 × 5 × 4 | 4,4 | üst | 0,2 (kenarlık) | – | 0,1 | 5 dk |
| `park_klips_X1_A` | 5 × 5 × 4 | 4,4 | üst | 0,2 (kenarlık) | – | 0,1 | 5 dk |
| `park_klips_X1_B` | 5 × 5 × 4 | 4,4 | üst | 0,2 (kenarlık) | – | 0,1 | 5 dk |
| `park_klips_X2_A` | 5 × 5 × 4 | 4,4 | üst | 0,2 (kenarlık) | – | 0,1 | 5 dk |
| `park_klips_X2_B` | 5 × 5 × 4 | 4,4 | üst | 0,2 (kenarlık) | – | 0,1 | 5 dk |
| `park_klips_X3L_A` | 5 × 5 × 4 | 4,4 | üst | 0,2 (kenarlık) | – | 0,1 | 5 dk |
| `park_klips_X3L_B` | 5 × 5 × 4 | 4,4 | üst | 0,2 (kenarlık) | – | 0,1 | 5 dk |
| `park_klips_X3R_A` | 5 × 5 × 4 | 4,4 | üst | 0,2 (kenarlık) | – | 0,1 | 5 dk |
| `park_klips_X3R_B` | 5 × 5 × 4 | 4,4 | üst | 0,2 (kenarlık) | – | 0,1 | 5 dk |
| `park_klips_X4L_A` | 5 × 5 × 4 | 4,4 | üst | 0,2 (kenarlık) | – | 0,1 | 5 dk |
| `park_klips_X4L_B` | 5 × 5 × 4 | 4,4 | üst | 0,2 (kenarlık) | – | 0,1 | 5 dk |
| `park_klips_X4R_A` | 5 × 5 × 4 | 4,4 | üst | 0,2 (kenarlık) | – | 0,1 | 5 dk |
| `park_klips_X4R_B` | 5 × 5 × 4 | 4,4 | üst | 0,2 (kenarlık) | – | 0,1 | 5 dk |
| `park_klips_X5_A` | 5 × 5 × 4 | 4,4 | üst | 0,2 (kenarlık) | – | 0,1 | 5 dk |
| `park_klips_X5_B` | 5 × 5 × 4 | 4,4 | üst | 0,2 (kenarlık) | – | 0,1 | 5 dk |
| `park_klips_X6_A` | 5 × 5 × 4 | 4,4 | üst | 0,2 (kenarlık) | – | 0,1 | 5 dk |
| `park_klips_X6_B` | 5 × 5 × 4 | 4,4 | üst | 0,2 (kenarlık) | – | 0,1 | 5 dk |
| `park_klips_X7_A` | 5 × 5 × 4 | 4,4 | üst | 0,2 (kenarlık) | – | 0,1 | 5 dk |
| `park_klips_X7_B` | 5 × 5 × 4 | 4,4 | üst | 0,2 (kenarlık) | – | 0,1 | 5 dk |

**3-moduller** (PETG)

| Parça | Ölçü mm | Duvar mm | Yukarı | Taban cm² | Destek cm² | Gram | Süre |
|---|---|---|---|---|---|---|---|
| `carrier_fin_L` | 12 × 42 × 29 | 0,5 | ön | 0,8 (kenarlık) | 0,5 | 2,9 | 24 dk |
| `carrier_fin_R` | 36 × 29 × 6 | 1,4 | sağ yan | 10,2 | – | 2,8 | 17 dk |
| `carrier_front_1` | 76 × 96 × 148 | 0,5 | sağ yan | 0,0 (kenarlık) | 14,4 | 23,3 | 164 dk |
| `carrier_front_2` | 75 × 95 × 63 | 0,5 | sağ yan | 1,6 (kenarlık) | 9,9 | 14,9 | 95 dk |
| `carrier_front_3` | 44 × 74 × 148 | 0,5 | sağ yan | 0,1 (kenarlık) | 4,4 | 8,4 | 95 dk |
| `carrier_hood_1` | 30 × 78 × 2 | 1,0 | alt | 1,1 (kenarlık) | 5,7 | 1,0 | 9 dk |
| `carrier_hood_2` | 29 × 72 × 2 | 1,0 | alt | 1,0 (kenarlık) | 5,3 | 0,9 | 9 dk |
| `carrier_hood_3` | 28 × 68 × 2 | 1,0 | alt | 1,2 (kenarlık) | 4,7 | 0,9 | 8 dk |
| `carrier_hood_4` | 65 × 28 × 2 | 1,0 | üst | 0,3 (kenarlık) | 5,6 | 0,9 | 8 dk |
| `carrier_hood_5` | 24 × 54 × 2 | 1,0 | alt | 0,8 (kenarlık) | 4,0 | 0,7 | 8 dk |
| `carrier_rear` | 210 × 210 × 78 | 0,5 | alt | 6,6 | 53,1 | 40,6 | 218 dk |
| `carrier_side_L` | 34 × 149 × 87 | 0,5 | üst | 1,0 (kenarlık) | 24,6 | 25,7 | 153 dk |
| `carrier_side_R` | 34 × 149 × 87 | 0,7 | üst | 1,0 (kenarlık) | 23,4 | 25,5 | 152 dk |
| `fan_govdesi` | 54 × 19 × 50 | 0,3 | üst | 10,3 | – | 3,3 | 32 dk |
| `filtre_kaseti` | 54 × 4 × 51 | 0,8 | üst | 1,8 (kenarlık) | 1,3 | 8,6 | 55 dk |
| `finbase_L` | 19 × 18 × 77 | 0,1 | ön | 0,1 (kenarlık) | 1,6 | 2,8 | 44 dk |
| `finbase_R` | 19 × 18 × 77 | 0,1 | ön | 0,1 (kenarlık) | 1,6 | 2,8 | 44 dk |
| `fincore_L` | 16 × 17 × 29 | 1,0 | ön | 0,5 (kenarlık) | 0,3 | 1,9 | 20 dk |
| `fincore_R` | 16 × 17 × 29 | 1,0 | ön | 0,5 (kenarlık) | 0,3 | 1,9 | 20 dk |
| `ir_gun` | 29 × 17 × 15 | 0,7 | sağ yan | 1,8 (kenarlık) | 1,0 | 1,1 | 12 dk |
| `kam_braket_arka` | 29 × 37 × 24 | 1,4 | arka | 9,2 | 0,3 | 4,4 | 29 dk |
| `kam_braket_on` | 53 × 25 × 44 | 1,4 | ön | 3,6 | 7,5 | 7,0 | 52 dk |
| `kopru_kanali` | 33 × 95 × 51 | 1,0 | alt | 14,6 | 11,9 | 8,7 | 62 dk |
| `on_bolme` | 36 × 163 × 52 | 1,2 | alt | 22,8 | – | 16,9 | 91 dk |
| `on_bolme_yan_L` | 8 × 29 × 18 | 1,2 | üst | 0,4 (kenarlık) | – | 0,9 | 12 dk |
| `on_bolme_yan_R` | 8 × 36 × 18 | 1,2 | üst | 0,5 (kenarlık) | – | 1,1 | 13 dk |
| `on_perde_1` | 33 × 38 × 2 | 1,6 | arka | 9,9 | – | 2,0 | 12 dk |
| `on_perde_2` | 33 × 38 × 2 | 1,6 | arka | 8,5 | – | 1,7 | 11 dk |
| `sarj_halka` | 40 × 12 × 3 | 1,4 | üst | 2,2 (kenarlık) | – | 0,7 | 7 dk |

**4-govde** (PETG)

| Parça | Ölçü mm | Duvar mm | Yukarı | Taban cm² | Destek cm² | Gram | Süre |
|---|---|---|---|---|---|---|---|
| `body_airbrake` | 154 × 33 × 58 | 2,3 | arka | 1,3 (kenarlık) | 4,0 | 19,4 | 114 dk |
| `body_bumper_F` | 213 × 170 × 47 | 0,7 | ön | 0,3 (kenarlık) | 99,5 | 27,3 | 146 dk |
| `body_bumper_FL` | 39 × 58 × 65 | 1,2 | alt | 0,0 (kenarlık) | 10,1 | 8,7 | 67 dk |
| `body_bumper_FR` | 39 × 58 × 65 | 1,2 | alt | 0,0 (kenarlık) | 10,0 | 8,7 | 67 dk |
| `body_bumper_R` | 128 × 24 × 36 | 0,6 | üst | 0,6 (kenarlık) | 4,7 | 11,8 | 71 dk |
| `body_bumper_RL` | 83 × 28 × 117 | 1,6 | sol yan | 0,8 (kenarlık) | 5,1 | 21,8 | 146 dk |
| `body_bumper_RR` | 83 × 28 × 117 | 1,6 | sağ yan | 0,8 (kenarlık) | 4,8 | 21,8 | 146 dk |
| `body_charge_flap` | 44 × 13 × 27 | 2,5 | ön | 0,9 (kenarlık) | – | 2,6 | 22 dk |
| `body_deck` | 154 × 21 × 118 | 2,2 | ön | 2,2 (kenarlık) | 2,6 | 38,0 | 221 dk |
| `body_haunch_L` | 162 × 110 × 153 | 0,6 | arka | 0,8 (kenarlık) | 31,8 | 46,1 | 270 dk |
| `body_haunch_R` | 163 × 110 × 153 | 0,7 | arka | 0,7 (kenarlık) | 31,9 | 46,1 | 270 dk |
| `body_hood` | 155 × 26 × 179 | 1,3 | ön | 4,4 | 30,2 | 63,1 | 358 dk |
| `body_hood_nose` | 58 × 159 × 208 | 1,6 | sol yan | 2,5 (kenarlık) | 1,7 | 70,8 | 404 dk |
| `body_nose_L` | 96 × 107 × 169 | 1,4 | ön | 0,6 (kenarlık) | 37,5 | 34,0 | 221 dk |
| `body_nose_R` | 96 × 107 × 169 | 1,3 | ön | 0,6 (kenarlık) | 37,5 | 34,0 | 221 dk |
| `body_service_R` | 51 × 12 × 107 | 0,6 | sağ yan | 1,5 (kenarlık) | 0,7 | 11,0 | 82 dk |
| `body_side_L` | 92 × 111 × 186 | 0,6 | arka | 0,3 (kenarlık) | 49,8 | 66,4 | 376 dk |
| `body_side_R` | 92 × 111 × 186 | 0,4 | arka | 1,5 (kenarlık) | 47,2 | 67,4 | 380 dk |
| `body_tail_C_1` | 44 × 14 × 38 | 0,8 | ön | 0,7 (kenarlık) | 1,2 | 3,3 | 29 dk |
| `body_tail_C_2` | 44 × 14 × 38 | 0,8 | ön | 0,7 (kenarlık) | 1,3 | 3,3 | 29 dk |
| `body_tail_L` | 107 × 16 × 38 | 1,1 | ön | 1,6 (kenarlık) | 2,4 | 6,7 | 48 dk |
| `body_tail_R` | 107 × 17 × 38 | 0,8 | ön | 1,6 (kenarlık) | 2,3 | 6,8 | 48 dk |
| `fin_L` | 20 × 42 × 100 | 0,6 | arka | 0,3 (kenarlık) | 0,3 | 6,5 | 61 dk |
| `fin_R` | 20 × 42 × 100 | 0,6 | arka | 0,3 (kenarlık) | 0,3 | 6,5 | 61 dk |
| `liner_FL_1` | 66 × 90 × 1 | 1,4 | arka | 54,1 | – | 8,7 | 41 dk |
| `liner_FL_2` | 47 × 128 × 2 | 1,4 | sağ yan | 31,7 | 0,6 | 5,4 | 27 dk |
| `liner_FR_1` | 66 × 90 × 1 | 1,4 | arka | 54,1 | – | 8,7 | 41 dk |
| `liner_FR_2` | 47 × 128 × 2 | 1,4 | sol yan | 31,7 | 0,6 | 5,4 | 27 dk |
| `liner_RL` | 100 × 116 × 61 | 1,4 | sol yan | 21,9 | 2,1 | 22,2 | 127 dk |
| `liner_RR` | 100 × 116 × 61 | 1,0 | sağ yan | 21,9 | 2,1 | 22,2 | 127 dk |

**5-alt-taban** (PETG)

| Parça | Ölçü mm | Duvar mm | Yukarı | Taban cm² | Destek cm² | Gram | Süre |
|---|---|---|---|---|---|---|---|
| `alt_panel_burun` | 213 × 183 × 14 | 1,2 | üst | 115,8 | 0,6 | 25,0 | 114 dk |
| `alt_panel_kuyruk` | 195 × 31 × 13 | 1,3 | üst | 29,7 | 0,5 | 7,7 | 40 dk |
| `alt_panel_orta_L_1` | 109 × 132 × 14 | 1,2 | üst | 49,0 | 0,5 | 10,8 | 53 dk |
| `alt_panel_orta_L_2` | 91 × 132 × 14 | 0,5 | üst | 58,2 | 0,2 | 11,8 | 58 dk |
| `alt_panel_orta_R_1` | 108 × 132 × 14 | 1,2 | üst | 48,3 | 0,5 | 10,6 | 53 dk |
| `alt_panel_orta_R_2` | 90 × 132 × 14 | 1,2 | üst | 57,5 | 0,2 | 11,7 | 57 dk |
| `cikis_panjuru_1` | 4 × 5 × 50 | 0,7 | sol yan | 0,0 (kenarlık) | – | 0,2 | 19 dk |
| `cikis_panjuru_2` | 4 × 5 × 50 | 0,7 | sol yan | 0,0 (kenarlık) | – | 0,2 | 19 dk |
| `cikis_panjuru_3` | 4 × 5 × 50 | 0,7 | sol yan | 0,0 (kenarlık) | – | 0,2 | 19 dk |
| `cikis_panjuru_4` | 4 × 5 × 49 | 0,7 | sol yan | 0,0 (kenarlık) | – | 0,2 | 19 dk |
| `cikis_panjuru_5` | 4 × 5 × 49 | 0,7 | sol yan | 0,0 (kenarlık) | – | 0,2 | 19 dk |
| `cikis_panjuru_6` | 4 × 5 × 50 | 0,7 | sol yan | 0,0 (kenarlık) | – | 0,2 | 19 dk |
| `giris_labirenti_L` | 29 × 27 × 27 | 1,0 | sağ yan | 7,9 | 3,6 | 6,3 | 42 dk |
| `giris_labirenti_R` | 29 × 27 × 27 | 1,0 | sol yan | 7,9 | 3,6 | 6,3 | 42 dk |

**6-esnek** (TPU)

| Parça | Ölçü mm | Duvar mm | Yukarı | Taban cm² | Destek cm² | Gram | Süre |
|---|---|---|---|---|---|---|---|
| `alt_drenaj_1` | 12 × 12 × 4 | 0,8 | alt | 1,4 (kenarlık) | – | 0,2 | 5 dk |
| `alt_drenaj_10` | 12 × 12 × 4 | 0,8 | alt | 1,4 (kenarlık) | – | 0,2 | 5 dk |
| `alt_drenaj_11` | 12 × 12 × 4 | 0,8 | alt | 1,4 (kenarlık) | – | 0,2 | 5 dk |
| `alt_drenaj_12` | 12 × 12 × 4 | 0,8 | alt | 1,4 (kenarlık) | – | 0,2 | 5 dk |
| `alt_drenaj_13` | 4 × 4 × 2 | 2,0 | üst | 0,1 (kenarlık) | – | 0,0 | 4 dk |
| `alt_drenaj_14` | 4 × 4 × 2 | 2,0 | üst | 0,1 (kenarlık) | – | 0,0 | 4 dk |
| `alt_drenaj_15` | 4 × 4 × 2 | 2,0 | üst | 0,1 (kenarlık) | – | 0,0 | 4 dk |
| `alt_drenaj_16` | 4 × 4 × 2 | 2,0 | üst | 0,1 (kenarlık) | – | 0,0 | 4 dk |
| `alt_drenaj_17` | 4 × 4 × 2 | 2,0 | üst | 0,1 (kenarlık) | – | 0,0 | 4 dk |
| `alt_drenaj_18` | 4 × 4 × 2 | 2,0 | üst | 0,1 (kenarlık) | – | 0,0 | 4 dk |
| `alt_drenaj_19` | 4 × 4 × 2 | 2,0 | üst | 0,1 (kenarlık) | – | 0,0 | 4 dk |
| `alt_drenaj_2` | 12 × 12 × 4 | 0,8 | alt | 1,4 (kenarlık) | – | 0,2 | 5 dk |
| `alt_drenaj_20` | 4 × 4 × 2 | 2,0 | üst | 0,1 (kenarlık) | – | 0,0 | 4 dk |
| `alt_drenaj_21` | 4 × 4 × 2 | 2,0 | üst | 0,1 (kenarlık) | – | 0,0 | 4 dk |
| `alt_drenaj_22` | 4 × 4 × 2 | 2,0 | üst | 0,1 (kenarlık) | – | 0,0 | 4 dk |
| `alt_drenaj_23` | 4 × 4 × 2 | 2,0 | üst | 0,1 (kenarlık) | – | 0,0 | 4 dk |
| `alt_drenaj_24` | 4 × 4 × 2 | 2,0 | üst | 0,1 (kenarlık) | – | 0,0 | 4 dk |
| `alt_drenaj_3` | 12 × 12 × 4 | 0,8 | alt | 1,4 (kenarlık) | – | 0,2 | 5 dk |
| `alt_drenaj_4` | 12 × 12 × 4 | 0,8 | alt | 1,4 (kenarlık) | – | 0,2 | 5 dk |
| `alt_drenaj_5` | 12 × 12 × 4 | 0,8 | alt | 1,4 (kenarlık) | – | 0,2 | 5 dk |
| `alt_drenaj_6` | 12 × 12 × 4 | 0,8 | alt | 1,4 (kenarlık) | – | 0,2 | 5 dk |
| `alt_drenaj_7` | 12 × 12 × 4 | 0,8 | alt | 1,4 (kenarlık) | – | 0,2 | 5 dk |
| `alt_drenaj_8` | 12 × 12 × 4 | 0,8 | alt | 1,4 (kenarlık) | – | 0,2 | 5 dk |
| `alt_drenaj_9` | 12 × 12 × 4 | 0,8 | alt | 1,4 (kenarlık) | – | 0,2 | 5 dk |
| `rakor_tavan_L` | 4 × 2 × 1 | 1,2 | üst | 0,1 (kenarlık) | – | 0,0 | 3 dk |
| `rakor_tavan_R` | 4 × 2 × 1 | 1,2 | üst | 0,1 (kenarlık) | – | 0,0 | 3 dk |

**7-isik** (PETG şeffaf)

| Parça | Ölçü mm | Duvar mm | Yukarı | Taban cm² | Destek cm² | Gram | Süre |
|---|---|---|---|---|---|---|---|
| `led_fin_L` | 5 × 12 × 96 | 0,8 | arka | 0,0 (kenarlık) | – | 0,2 | 32 dk |
| `led_fin_R` | 5 × 12 × 96 | 0,8 | arka | 0,0 (kenarlık) | – | 0,2 | 32 dk |
| `led_finbase_L` | 3 × 10 × 37 | 0,8 | ön | 0,0 (kenarlık) | – | 0,1 | 14 dk |
| `led_finbase_R` | 3 × 10 × 37 | 0,8 | ön | 0,0 (kenarlık) | – | 0,1 | 14 dk |
| `led_gill_L_1` | 20 × 5 × 36 | 1,5 | alt | 0,1 (kenarlık) | – | 0,4 | 15 dk |
| `led_gill_L_2` | 20 × 5 × 36 | 1,4 | alt | 0,1 (kenarlık) | – | 0,4 | 15 dk |
| `led_gill_L_3` | 16 × 6 × 31 | 2,4 | alt | 0,1 (kenarlık) | – | 0,3 | 14 dk |
| `led_gill_L_4` | 36 × 20 × 5 | 1,5 | sağ yan | 0,1 (kenarlık) | 1,6 | 0,3 | 7 dk |
| `led_gill_L_5` | 16 × 5 × 30 | 2,4 | alt | 0,1 (kenarlık) | – | 0,3 | 13 dk |
| `led_gill_L_6` | 5 × 13 × 23 | 2,4 | üst | 0,1 (kenarlık) | – | 0,2 | 11 dk |
| `led_gill_R_1` | 20 × 5 × 36 | 1,5 | alt | 0,1 (kenarlık) | – | 0,4 | 15 dk |
| `led_gill_R_2` | 20 × 5 × 36 | 1,4 | alt | 0,1 (kenarlık) | – | 0,4 | 15 dk |
| `led_gill_R_3` | 16 × 6 × 31 | 2,4 | alt | 0,1 (kenarlık) | – | 0,3 | 14 dk |
| `led_gill_R_4` | 36 × 20 × 5 | 1,5 | sol yan | 0,1 (kenarlık) | 1,6 | 0,3 | 7 dk |
| `led_gill_R_5` | 16 × 5 × 30 | 2,4 | alt | 0,1 (kenarlık) | – | 0,3 | 13 dk |
| `led_gill_R_6` | 5 × 13 × 23 | 2,4 | üst | 0,1 (kenarlık) | – | 0,2 | 11 dk |
| `led_hood_1` | 26 × 76 × 4 | 1,5 | alt | 2,1 (kenarlık) | 1,7 | 1,7 | 13 dk |
| `led_hood_2` | 70 × 24 × 5 | 1,5 | üst | 1,9 (kenarlık) | 4,1 | 1,6 | 12 dk |
| `led_hood_3` | 65 × 24 × 5 | 1,5 | üst | 1,8 (kenarlık) | 3,8 | 1,5 | 12 dk |
| `led_hood_4` | 24 × 63 × 5 | 1,5 | alt | 0,9 (kenarlık) | 4,3 | 1,4 | 12 dk |
| `led_hood_5` | 52 × 20 × 5 | 1,5 | üst | 1,4 (kenarlık) | 3,0 | 1,2 | 11 dk |
| `led_intake_1` | 19 × 33 × 2 | 1,1 | alt | 0,0 (kenarlık) | 0,9 | 0,1 | 4 dk |
| `led_intake_2` | 19 × 33 × 2 | 1,1 | alt | 0,0 (kenarlık) | 0,9 | 0,1 | 4 dk |
| `led_intake_3` | 35 × 3 × 1 | 1,1 | üst | 0,9 (kenarlık) | – | 0,1 | 4 dk |
| `led_sill_L_1` | 4 × 126 × 5 | 2,4 | üst | 1,5 (kenarlık) | 1,5 | 1,8 | 13 dk |
| `led_sill_L_2` | 3 × 128 × 6 | 1,5 | üst | 0,9 (kenarlık) | 0,9 | 1,4 | 11 dk |
| `led_sill_R_1` | 4 × 126 × 5 | 2,4 | üst | 1,5 (kenarlık) | 1,5 | 1,8 | 13 dk |
| `led_sill_R_2` | 3 × 128 × 6 | 1,5 | üst | 0,9 (kenarlık) | 0,9 | 1,4 | 11 dk |
| `led_tail` | 213 × 213 × 19 | 3,7 | ön | 9,2 | 1,9 | 7,4 | 44 dk |
| `led_v` | 213 × 213 × 62 | 0,4 | arka | 1,6 (kenarlık) | 23,3 | 7,0 | 58 dk |

**8-kapak** (PC)

| Parça | Ölçü mm | Duvar mm | Yukarı | Taban cm² | Destek cm² | Gram | Süre |
|---|---|---|---|---|---|---|---|
| `kapak_f0` | 15 × 44 × 18 | 0,8 | alt | 4,5 | 1,7 | 3,1 | 25 dk |

(*) örgüde açık ya da kendi içine binen kenar var; dilimleyicinin onarımından geçir, önizlemeye bak.
<!-- /tablo -->
