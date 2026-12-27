# Baskı dosyaları ve basım sırası

`baski/` altındaki her STL tek baskıdır: mm ölçekli, kapalı, tablaya yatırılmış. Üreten betik (model değişince yeniden koştur, tablo da yenilenir):

    /Applications/Blender.app/Contents/MacOS/Blender -b blender/v3/out/montaj.blend --python blender/v3/tools/baski.py

`3-moduller` ve `4-govde` depoya konmadı (≈ 58 MB): betik onları yaklaşık 30 dakikada yeniden üretir.

Duvarı 0,8 mm’nin altında görünen parçalarda ince yer çoğunlukla pah ucu ya da klips dudağıdır; dilimleyicide “ince duvar” seçeneğini aç ve önizlemede bak.

(T) işaretli sayılar tahmindir. **Hiçbir parça henüz basılmadı.** Önce deneme baskısını yap, sonra takımı bas.

## Ayarlar

| | PETG (yapı, gövde) | TPU 95A (conta, rakor) | Şeffaf PETG (difüzör) |
|---|---|---|---|
| Nozul / katman | 0,4 / 0,2 mm | 0,4 / 0,2 mm | 0,4 / 0,2 mm |
| Cidar / dolgu | taşıyıcı parçada 5 cidar, % 50; gövdede 3 cidar, % 15 | 3 cidar, % 20 | 2 cidar, % 100 |
| Isı (T) | 240 / 80 °C | 225 / 50 °C | 240 / 80 °C |

- Tabla 220 × 220 × 250 mm sayıldı. Sığmayan parça bölünmüş geldi (adı `_1`, `_2`); derz epoksiyle yapışır.
- Araç güneşte ya da motorun yanında 60 °C’yi geçerse PETG yumuşar: güç kartı braketini mümkünse ASA bas.
- **60 A sigorta kapağı (`8-kapak`) yalnız polikarbonat (PC), siyah.** Sigortanın saplaması 30 A’de ≈ 89, 40 A’de ≈ 122 °C hesaplandı; PETG ve ASA orada yumuşar. Nozul ≈ 270–290, tabla ≈ 110 °C, kapalı yazıcı (T); üst yüzü tablaya, desteksiz. Kendi yazıcında PC basılmıyorsa baskı servisine ver.
- Renk: söküm kolu koyu gri, yalnız tutamağı kırmızı (boya ya da bant). Hava kanalı ve fan gövdesi koyu gri. Ayrıntı: [`kaplama.md`](kaplama.md).

## Önce deneme (≈ 1 saat, T)

1. `klips_sasi_1` ve bir `frame_nodes_T0`: Ø 6 karbon boru yatağa elle girmeli (yatak Ø 6,24). Girmezse dilimleyicide yatay delik payını + 0,1 mm yap.
2. Isı somunu: delikler M3 için Ø 4,0, M2,5 için Ø 3,4, M2 için Ø 2,8. **Elindeki somunun dış çapını ölç**; delik ondan 0,5–0,6 mm küçük olmalı. Değilse `baski.py` içindeki `SOMUN` satırını değiştir.

## Sıra

1. **İlk sürüş takımı** (`1-ilk-surus`): güç kartı braketi, pil tablası, şasi kablo eyerleri, Pi ayağı, kat levhası ve onu taşıyan çıplak kafes (dört direk, T1–T2–T3 düğümleri, iki çember, kat kulakları). Kat levhası şasiye değil iskelete asıldığı için kafes de gerekir. Panel, ışık ve sensör taşıyıcı istemez.
2. **İskeletin kalanı** (`2-iskelet`): burun ve kuyruk düğümleri, panel kulakları, mıknatıs dayamaları, kablo kanalı, park klipsleri. İlk sürüşten sonra aynı borulara takılır.
3. **Modüller** (`3-moduller`), 4. **Gövde** (`4-govde`), 5. **Alt taban** (`5-alt-taban`), 6. **Esnek** (`6-esnek`), 7. **Işık** (`7-isik`).

<!-- toplam -->
| Takım | Dosya | Gram (T) | Süre (T) |
|---|---|---|---|
| `1-ilk-surus` | 41 | 258 | 26 saat |
| `2-iskelet` | 49 | 43 | 9 saat |
| `3-moduller` | 31 | 167 | 22 saat |
| `4-govde` | 31 | 783 | 75 saat |
| `5-alt-taban` | 14 | 96 | 9 saat |
| `6-esnek` | 26 | 2 | 2 saat |
| `7-isik` | 30 | 30 | 6 saat |
| `8-kapak` | 1 | 3 | 0 saat |
| **Toplam** | 223 | 1382 | 149 saat |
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

Direkler tam boy delikli (Ø 3,3). İçine **M3 gijon** (dişli çubuk) koy, alt ucu şasi somununa, üstte ısı somununa. Gijonsuz direk, yandan 10 g’de altındaki dar boyundan (Ø 6,4) kırılır (T).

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
| Yandan 10 g | gövde direği | 17 | geçer |
| Önden 20 g | gövde direği | 45 | kopma sınırında; ≈ 9 g’ye kadar rahat |
| Ters dönme 10 g | gövde direği, T1 kirişi, çember | 56 / 40 / 38 | direk gijonsuz kırılır; ≈ 3,5 g rahat, ≈ 8 g kopma |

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
**1-ilk-surus** (PETG)

| Parça | Ölçü mm | Duvar mm | Yukarı | Destek cm² | Gram | Süre |
|---|---|---|---|---|---|---|
| `battery_tray` | 52 × 146 × 14 | 0,7 | üst | 0,6 | 11,9 | 58 dk |
| `body_post_0` | 45 × 12 × 12 | 1,5 | sol yan | 3,8 | 2,3 | 18 dk |
| `body_post_1` | 45 × 12 × 12 | 1,5 | sol yan | 3,8 | 2,3 | 18 dk |
| `body_post_2` | 47 × 12 × 12 | 1,1 | sol yan | 4,0 | 2,4 | 19 dk |
| `body_post_3` | 47 × 12 × 12 | 1,1 | sol yan | 4,0 | 2,4 | 19 dk |
| `deck_ek_sag` | 17 × 38 × 3 | 3,0 | üst | – | 1,6 | 11 dk |
| `deck_ek_sol` | 51 × 38 × 3 | 3,0 | üst | – | 4,6 | 23 dk |
| `deck_plate_1` | 58 × 197 × 30 | 0,8 | üst | 0,7 | 18,6 | 92 dk |
| `deck_plate_2` | 70 × 173 × 21 | 2,0 | üst | – | 15,3 | 75 dk |
| `deck_plate_3` | 217 × 146 × 29 | 2,0 | üst | 0,4 | 29,4 | 138 dk |
| `deck_plate_4` | 137 × 158 × 26 | 1,4 | üst | 0,8 | 29,1 | 135 dk |
| `frame_hoops_1` | 64 × 170 × 91 | 0,8 | üst | 12,5 | 15,5 | 107 dk |
| `frame_hoops_2` | 64 × 170 × 91 | 0,8 | üst | 12,5 | 15,4 | 107 dk |
| `frame_kulak_kat_B_1` | 43 × 13 × 29 | 0,5 | sağ yan | 3,9 | 3,2 | 29 dk |
| `frame_kulak_kat_B_2` | 43 × 13 × 29 | 0,4 | sol yan | 3,9 | 3,2 | 29 dk |
| `frame_nodes` | 186 × 53 × 42 | 0,6 | üst | 33,6 | 24,8 | 132 dk |
| `frame_nodes_T2` | 173 × 38 × 22 | 0,7 | üst | 28,3 | 15,4 | 82 dk |
| `frame_nodes_T3` | 216 × 194 × 19 | 1,1 | üst | 23,5 | 19,5 | 100 dk |
| `guc_braket` | 126 × 86 × 58 | 0,7 | alt | 36,4 | 28,3 | 155 dk |
| `klips_pil_1` | 42 × 22 × 22 | 0,5 | sağ yan | – | 0,3 | 11 dk |
| `klips_sasi_1` | 12 × 19 × 11 | 1,0 | arka | 0,3 | 0,2 | 7 dk |
| `klips_sasi_10` | 8 × 21 × 10 | 0,5 | ön | 0,4 | 0,2 | 7 dk |
| `klips_sasi_11` | 33 × 8 × 7 | 0,5 | sağ yan | 0,7 | 0,2 | 6 dk |
| `klips_sasi_13` | 5 × 35 × 29 | 0,5 | ön | – | 0,2 | 13 dk |
| `klips_sasi_17` | 23 × 41 × 9 | 0,5 | arka | 0,9 | 0,3 | 7 dk |
| `klips_sasi_18` | 8 × 44 × 9 | 1,2 | ön | 0,8 | 0,3 | 7 dk |
| `klips_sasi_19` | 10 × 45 × 11 | 0,5 | ön | 0,9 | 0,3 | 8 dk |
| `klips_sasi_2` | 8 × 20 × 8 | 0,5 | arka | 0,4 | 0,2 | 6 dk |
| `klips_sasi_20` | 13 × 42 × 8 | 0,5 | ön | 0,8 | 0,3 | 7 dk |
| `klips_sasi_3` | 9 × 21 × 8 | 0,5 | ön | 0,4 | 0,2 | 6 dk |
| `klips_sasi_4` | 8 × 20 × 8 | 0,5 | ön | 0,4 | 0,2 | 6 dk |
| `klips_sasi_5` | 8 × 27 × 10 | 0,5 | ön | 0,6 | 0,2 | 7 dk |
| `klips_sasi_6` | 8 × 21 × 9 | 0,5 | ön | 0,4 | 0,2 | 7 dk |
| `klips_sasi_7` | 10 × 25 × 8 | 0,5 | ön | 0,5 | 0,2 | 6 dk |
| `klips_sasi_8` | 8 × 33 × 12 | 0,5 | ön | 0,7 | 0,3 | 8 dk |
| `klips_sasi_9` | 11 × 31 × 8 | 0,5 | ön | 0,6 | 0,2 | 6 dk |
| `sokum_itici_L` | 31 × 8 × 5 | 2,0 | sol yan | 0,5 | 0,5 | 7 dk |
| `sokum_itici_R` | 31 × 8 × 5 | 2,0 | sol yan | 0,5 | 0,5 | 7 dk |
| `sokum_kolu` | 38 × 74 × 18 | 1,7 | üst | 7,9 | 5,2 | 34 dk |
| `sokum_yatak_L` | 12 × 22 × 15 | 0,8 | üst | – | 1,0 | 12 dk |
| `sokum_yatak_R` | 14 × 22 × 21 | 1,4 | üst | – | 1,4 | 15 dk |

**2-iskelet** (PETG)

| Parça | Ölçü mm | Duvar mm | Yukarı | Destek cm² | Gram | Süre |
|---|---|---|---|---|---|---|
| `frame_dayama_1` | 16 × 12 × 10 | 1,1 | arka | 0,4 | 0,4 | 8 dk |
| `frame_dayama_2` | 16 × 12 × 10 | 1,1 | arka | 0,4 | 0,4 | 8 dk |
| `frame_dayama_3` | 12 × 16 × 8 | 0,7 | alt | 0,3 | 0,4 | 7 dk |
| `frame_dayama_4` | 12 × 16 × 8 | 0,7 | alt | 0,3 | 0,4 | 7 dk |
| `frame_dayama_5` | 15 × 9 × 8 | 1,1 | ön | 0,3 | 0,4 | 7 dk |
| `frame_dayama_6` | 15 × 9 × 8 | 1,1 | ön | 0,3 | 0,4 | 7 dk |
| `frame_dayama_7` | 8 × 14 × 7 | 0,4 | alt | 0,3 | 0,3 | 6 dk |
| `frame_dayama_8` | 8 × 14 × 7 | 0,4 | alt | 0,3 | 0,3 | 6 dk |
| `frame_kulak_haunch_L_B_1` | 17 × 9 × 9 | 0,3 | ön | 0,5 | 0,6 | 8 dk |
| `frame_kulak_haunch_L_B_2` | 12 × 8 × 8 | 0,2 | ön | 0,3 | 0,4 | 7 dk |
| `frame_kulak_haunch_R_B_1` | 17 × 9 × 9 | 0,3 | ön | 0,5 | 0,6 | 8 dk |
| `frame_kulak_haunch_R_B_2` | 12 × 8 × 8 | 0,3 | ön | 0,3 | 0,4 | 7 dk |
| `frame_kulak_side_L_B` | 9 × 8 × 6 | 0,3 | üst | – | 0,3 | 6 dk |
| `frame_kulak_side_R_B` | 9 × 8 × 6 | 0,3 | üst | – | 0,3 | 6 dk |
| `frame_nodes_K_1` | 26 × 51 × 85 | 0,5 | üst | 6,4 | 5,1 | 58 dk |
| `frame_nodes_K_2` | 26 × 51 × 85 | 1,1 | üst | 6,0 | 5,0 | 57 dk |
| `frame_nodes_T0` | 208 × 46 × 82 | 0,8 | üst | 17,4 | 10,3 | 81 dk |
| `kanal_govde_1` | 22 × 147 × 11 | 0,6 | sağ yan | – | 3,9 | 23 dk |
| `kanal_govde_2` | 20 × 94 × 11 | 0,6 | sağ yan | – | 2,7 | 18 dk |
| `kanal_govde_3` | 15 × 70 × 11 | 0,6 | sağ yan | – | 1,9 | 15 dk |
| `kanal_kapak_1` | 9 × 94 × 1 | 1,0 | üst | – | 1,1 | 8 dk |
| `kanal_kapak_2` | 5 × 147 × 1 | 1,0 | üst | – | 0,9 | 7 dk |
| `kanal_kapak_3` | 9 × 70 × 1 | 1,0 | üst | – | 0,8 | 7 dk |
| `park_klips_U1_A` | 5 × 5 × 4 | 4,4 | üst | – | 0,1 | 5 dk |
| `park_klips_U1_B` | 5 × 5 × 4 | 4,4 | üst | – | 0,1 | 5 dk |
| `park_klips_U2_A` | 5 × 5 × 4 | 4,4 | üst | – | 0,1 | 5 dk |
| `park_klips_U2_B` | 5 × 5 × 4 | 4,4 | üst | – | 0,1 | 5 dk |
| `park_klips_X1_A` | 5 × 5 × 4 | 4,4 | üst | – | 0,1 | 5 dk |
| `park_klips_X1_B` | 5 × 5 × 4 | 4,4 | üst | – | 0,1 | 5 dk |
| `park_klips_X2_A` | 5 × 5 × 4 | 4,4 | üst | – | 0,1 | 5 dk |
| `park_klips_X2_B` | 5 × 5 × 4 | 4,4 | üst | – | 0,1 | 5 dk |
| `park_klips_X3L_A` | 5 × 5 × 4 | 4,4 | üst | – | 0,1 | 5 dk |
| `park_klips_X3L_B` | 5 × 5 × 4 | 4,4 | üst | – | 0,1 | 5 dk |
| `park_klips_X3R_A` | 5 × 5 × 4 | 4,4 | üst | – | 0,1 | 5 dk |
| `park_klips_X3R_B` | 5 × 5 × 4 | 4,4 | üst | – | 0,1 | 5 dk |
| `park_klips_X4L_A` | 5 × 5 × 4 | 4,4 | üst | – | 0,1 | 5 dk |
| `park_klips_X4L_B` | 5 × 5 × 4 | 4,4 | üst | – | 0,1 | 5 dk |
| `park_klips_X4R_A` | 5 × 5 × 4 | 4,4 | üst | – | 0,1 | 5 dk |
| `park_klips_X4R_B` | 5 × 5 × 4 | 4,4 | üst | – | 0,1 | 5 dk |
| `park_klips_X5_A` | 5 × 5 × 4 | 4,4 | üst | – | 0,1 | 5 dk |
| `park_klips_X5_B` | 5 × 5 × 4 | 4,4 | üst | – | 0,1 | 5 dk |
| `park_klips_X6_A` | 5 × 5 × 4 | 4,4 | üst | – | 0,1 | 5 dk |
| `park_klips_X6_B` | 5 × 5 × 4 | 4,4 | üst | – | 0,1 | 5 dk |
| `park_klips_X7_A` | 5 × 5 × 4 | 4,4 | üst | – | 0,1 | 5 dk |
| `park_klips_X7_B` | 5 × 5 × 4 | 4,4 | üst | – | 0,1 | 5 dk |
| `yan_serit_klips_L` | 32 × 9 × 8 | 0,8 | arka | – | 0,8 | 9 dk |
| `yan_serit_klips_R` | 32 × 9 × 8 | 0,8 | arka | – | 0,8 | 9 dk |
| `yan_serit_tepsi_L` | 24 × 28 × 11 | 0,9 | üst | 0,4 | 1,1 | 11 dk |
| `yan_serit_tepsi_R` | 24 × 27 × 11 | 0,9 | üst | 0,4 | 1,0 | 11 dk |

**3-moduller** (PETG)

| Parça | Ölçü mm | Duvar mm | Yukarı | Destek cm² | Gram | Süre |
|---|---|---|---|---|---|---|
| `carrier_fin_L` | 36 × 29 × 6 | 1,4 | sol yan | – | 2,4 | 15 dk |
| `carrier_fin_R` | 36 × 29 × 6 | 1,4 | sağ yan | – | 2,4 | 15 dk |
| `carrier_front_1` | 82 × 96 × 148 | 0,5 | sağ yan | 13,4 | 18,5 | 142 dk |
| `carrier_front_2` | 74 × 95 × 52 | 0,5 | sağ yan | 8,0 | 10,7 | 72 dk |
| `carrier_front_3` | 44 × 73 × 148 | 0,5 | sağ yan | 4,7 | 7,6 | 92 dk |
| `carrier_hood_1` | 78 × 2 × 30 | 1,0 | arka | 0,9 | 0,9 | 16 dk |
| `carrier_hood_2` | 72 × 2 × 29 | 1,0 | ön | 0,8 | 0,8 | 15 dk |
| `carrier_hood_3` | 68 × 2 × 28 | 1,0 | ön | 0,8 | 0,8 | 15 dk |
| `carrier_hood_4` | 65 × 2 × 28 | 1,0 | ön | 0,8 | 0,8 | 15 dk |
| `carrier_hood_5` | 54 × 2 × 24 | 1,0 | ön | 0,6 | 0,6 | 13 dk |
| `carrier_rear_1` | 78 × 99 × 147 | 0,3 | sol yan | 24,3 | 16,0 | 130 dk |
| `carrier_rear_2` | 78 × 87 × 83 | 0,5 | sol yan | 10,8 | 10,0 | 79 dk |
| `carrier_rear_3` | 50 × 27 × 147 | 0,3 | sol yan | 6,5 | 5,7 | 83 dk |
| `carrier_side_L` | 149 × 19 × 70 | 1,0 | alt | 14,2 | 17,2 | 108 dk |
| `carrier_side_R` | 149 × 25 × 70 | 0,8 | alt | 14,6 | 17,3 | 108 dk |
| `fan_govdesi` | 54 × 19 × 50 | 0,3 | üst | – | 3,3 | 32 dk |
| `filtre_kaseti` | 54 × 4 × 51 | 0,8 | üst | 1,3 | 6,1 | 45 dk |
| `finbase_L` | 77 × 19 × 18 | 0,1 | alt | 1,4 | 1,8 | 16 dk |
| `finbase_R` | 77 × 19 × 18 | 0,1 | alt | 1,4 | 1,8 | 16 dk |
| `fincore_L` | 16 × 17 × 29 | 1,0 | ön | 0,3 | 1,3 | 17 dk |
| `fincore_R` | 16 × 17 × 29 | 1,0 | ön | 0,3 | 1,3 | 17 dk |
| `ir_gun` | 29 × 17 × 15 | 0,7 | sağ yan | 1,0 | 1,1 | 12 dk |
| `kam_braket_arka` | 28 × 37 × 24 | 1,1 | arka | 0,3 | 3,1 | 23 dk |
| `kam_braket_on` | 53 × 44 × 25 | 1,4 | üst | 2,5 | 5,0 | 36 dk |
| `kopru_kanali` | 95 × 51 × 33 | 1,0 | arka | 1,8 | 8,7 | 55 dk |
| `on_bolme` | 36 × 163 × 52 | 1,2 | alt | – | 16,0 | 87 dk |
| `on_bolme_yan_L` | 8 × 29 × 18 | 1,2 | üst | – | 0,9 | 12 dk |
| `on_bolme_yan_R` | 8 × 36 × 18 | 1,2 | üst | – | 1,1 | 13 dk |
| `on_perde_1` | 33 × 38 × 2 | 1,6 | arka | – | 1,8 | 11 dk |
| `on_perde_2` | 33 × 38 × 2 | 1,6 | arka | – | 1,6 | 10 dk |
| `sarj_halka` | 40 × 12 × 3 | 1,4 | üst | – | 0,7 | 7 dk |

**4-govde** (PETG)

| Parça | Ölçü mm | Duvar mm | Yukarı | Destek cm² | Gram | Süre |
|---|---|---|---|---|---|---|
| `airbrake_hinge` | 104 × 2 × 1 | 0,1 | arka | – | 0,2 | 4 dk |
| `body_airbrake` | 155 × 33 × 58 | 2,3 | arka | 4,5 | 22,7 | 129 dk |
| `body_bumper_F` | 51 × 47 × 226 | 0,4 | sol yan | 8,2 | 30,9 | 227 dk |
| `body_bumper_FL` | 65 × 39 × 58 | 1,2 | sağ yan | 3,0 | 9,9 | 70 dk |
| `body_bumper_FR` | 65 × 39 × 58 | 1,2 | sol yan | 3,0 | 9,9 | 70 dk |
| `body_bumper_R` | 128 × 24 × 36 | 0,6 | üst | 4,7 | 13,6 | 79 dk |
| `body_bumper_RL` | 83 × 28 × 117 | 1,6 | sol yan | 5,1 | 25,2 | 161 dk |
| `body_bumper_RR` | 83 × 28 × 117 | 1,7 | sağ yan | 4,8 | 25,2 | 161 dk |
| `body_charge_flap` | 44 × 13 × 27 | 2,5 | ön | – | 3,0 | 24 dk |
| `body_deck` | 155 × 21 × 118 | 2,0 | arka | 3,1 | 45,3 | 254 dk |
| `body_haunch_L` | 162 × 110 × 153 | 0,5 | arka | 31,7 | 50,4 | 290 dk |
| `body_haunch_R` | 163 × 110 × 153 | 0,5 | arka | 31,8 | 50,4 | 290 dk |
| `body_hood` | 26 × 179 × 155 | 1,3 | sol yan | 14,1 | 72,7 | 393 dk |
| `body_hood_nose` | 208 × 58 × 159 | 1,6 | arka | 2,7 | 83,1 | 443 dk |
| `body_nose_L` | 107 × 169 × 96 | 1,3 | sağ yan | 33,9 | 36,7 | 207 dk |
| `body_nose_R` | 107 × 169 × 96 | 1,3 | sol yan | 33,9 | 36,7 | 206 dk |
| `body_service_R` | 49 × 13 × 2 | 0,4 | arka | – | 0,2 | 4 dk |
| `body_side_L` | 92 × 111 × 186 | 0,6 | arka | 49,5 | 76,6 | 422 dk |
| `body_side_R` | 92 × 111 × 186 | 0,4 | arka | 47,0 | 78,5 | 431 dk |
| `body_tail_C_1` | 44 × 14 × 38 | 0,7 | ön | 1,2 | 3,8 | 30 dk |
| `body_tail_C_2` | 44 × 14 × 38 | 0,8 | ön | 1,2 | 3,8 | 30 dk |
| `body_tail_L` | 107 × 17 × 38 | 1,0 | ön | 2,5 | 7,7 | 53 dk |
| `body_tail_R` | 107 × 17 × 38 | 0,5 | ön | 2,3 | 7,7 | 53 dk |
| `fin_L` | 100 × 20 × 42 | 0,6 | alt | 1,7 | 7,3 | 52 dk |
| `fin_R` | 100 × 20 × 42 | 0,6 | alt | 1,7 | 7,3 | 52 dk |
| `liner_FL_1` | 66 × 90 × 1 | 1,4 | arka | – | 8,9 | 41 dk |
| `liner_FL_2` | 47 × 128 × 2 | 1,4 | sağ yan | 0,6 | 5,5 | 27 dk |
| `liner_FR_1` | 66 × 90 × 1 | 1,4 | arka | – | 8,9 | 41 dk |
| `liner_FR_2` | 47 × 128 × 2 | 1,4 | sol yan | 0,6 | 5,5 | 27 dk |
| `liner_RL` | 100 × 116 × 61 | 1,4 | sol yan | 2,1 | 22,6 | 129 dk |
| `liner_RR` | 100 × 116 × 61 | 1,0 | sağ yan | 2,1 | 22,5 | 129 dk |

**5-alt-taban** (PETG)

| Parça | Ölçü mm | Duvar mm | Yukarı | Destek cm² | Gram | Süre |
|---|---|---|---|---|---|---|
| `alt_panel_burun` | 213 × 183 × 14 | 1,2 | üst | 0,6 | 26,5 | 121 dk |
| `alt_panel_kuyruk` | 195 × 31 × 13 | 1,3 | üst | 0,5 | 7,8 | 40 dk |
| `alt_panel_orta_L_1` | 109 × 132 × 14 | 1,2 | üst | 0,5 | 11,4 | 56 dk |
| `alt_panel_orta_L_2` | 91 × 132 × 14 | 0,5 | üst | 0,2 | 12,5 | 61 dk |
| `alt_panel_orta_R_1` | 108 × 132 × 14 | 1,2 | üst | 0,5 | 11,3 | 56 dk |
| `alt_panel_orta_R_2` | 90 × 132 × 14 | 1,2 | üst | 0,2 | 12,4 | 60 dk |
| `cikis_panjuru_1` | 50 × 4 × 5 | 0,7 | ön | – | 0,2 | 6 dk |
| `cikis_panjuru_2` | 50 × 4 × 5 | 0,7 | ön | – | 0,2 | 6 dk |
| `cikis_panjuru_3` | 50 × 4 × 5 | 0,7 | ön | – | 0,2 | 6 dk |
| `cikis_panjuru_4` | 49 × 4 × 5 | 0,7 | ön | – | 0,2 | 6 dk |
| `cikis_panjuru_5` | 49 × 4 × 5 | 0,7 | ön | – | 0,2 | 6 dk |
| `cikis_panjuru_6` | 50 × 4 × 5 | 0,7 | ön | – | 0,2 | 6 dk |
| `giris_labirenti_L` | 29 × 27 × 27 | 1,0 | sağ yan | 3,6 | 6,3 | 42 dk |
| `giris_labirenti_R` | 29 × 27 × 27 | 1,0 | sol yan | 3,6 | 6,3 | 42 dk |

**6-esnek** (TPU)

| Parça | Ölçü mm | Duvar mm | Yukarı | Destek cm² | Gram | Süre |
|---|---|---|---|---|---|---|
| `alt_drenaj_1` | 12 × 12 × 4 | 0,8 | alt | – | 0,2 | 5 dk |
| `alt_drenaj_2` | 12 × 12 × 4 | 0,8 | alt | – | 0,2 | 5 dk |
| `alt_drenaj_3` | 12 × 12 × 4 | 0,8 | alt | – | 0,2 | 5 dk |
| `alt_drenaj_4` | 12 × 12 × 4 | 0,8 | alt | – | 0,2 | 5 dk |
| `alt_drenaj_5` | 12 × 12 × 4 | 0,8 | alt | – | 0,2 | 5 dk |
| `alt_drenaj_6` | 12 × 12 × 4 | 0,8 | alt | – | 0,2 | 5 dk |
| `alt_drenaj_7` | 12 × 12 × 4 | 0,8 | alt | – | 0,2 | 5 dk |
| `alt_drenaj_8` | 12 × 12 × 4 | 0,8 | alt | – | 0,2 | 5 dk |
| `alt_drenaj_9` | 12 × 12 × 4 | 0,8 | alt | – | 0,2 | 5 dk |
| `alt_drenaj_10` | 12 × 12 × 4 | 0,8 | alt | – | 0,2 | 5 dk |
| `alt_drenaj_11` | 12 × 12 × 4 | 0,8 | alt | – | 0,2 | 5 dk |
| `alt_drenaj_12` | 12 × 12 × 4 | 0,8 | alt | – | 0,2 | 5 dk |
| `alt_drenaj_13` | 4 × 4 × 2 | 2,0 | üst | – | 0,0 | 4 dk |
| `alt_drenaj_14` | 4 × 4 × 2 | 2,0 | üst | – | 0,0 | 4 dk |
| `alt_drenaj_15` | 4 × 4 × 2 | 2,0 | üst | – | 0,0 | 4 dk |
| `alt_drenaj_16` | 4 × 4 × 2 | 2,0 | üst | – | 0,0 | 4 dk |
| `alt_drenaj_17` | 4 × 4 × 2 | 2,0 | üst | – | 0,0 | 4 dk |
| `alt_drenaj_18` | 4 × 4 × 2 | 2,0 | üst | – | 0,0 | 4 dk |
| `alt_drenaj_19` | 4 × 4 × 2 | 2,0 | üst | – | 0,0 | 4 dk |
| `alt_drenaj_20` | 4 × 4 × 2 | 2,0 | üst | – | 0,0 | 4 dk |
| `alt_drenaj_21` | 4 × 4 × 2 | 2,0 | üst | – | 0,0 | 4 dk |
| `alt_drenaj_22` | 4 × 4 × 2 | 2,0 | üst | – | 0,0 | 4 dk |
| `alt_drenaj_23` | 4 × 4 × 2 | 2,0 | üst | – | 0,0 | 4 dk |
| `alt_drenaj_24` | 4 × 4 × 2 | 2,0 | üst | – | 0,0 | 4 dk |
| `rakor_tavan_L` | 4 × 2 × 1 | 1,2 | üst | – | 0,0 | 3 dk |
| `rakor_tavan_R` | 4 × 2 × 1 | 1,2 | üst | – | 0,0 | 3 dk |

**7-isik** (PETG şeffaf)

| Parça | Ölçü mm | Duvar mm | Yukarı | Destek cm² | Gram | Süre |
|---|---|---|---|---|---|---|
| `led_fin_L` | 12 × 96 × 5 | 0,8 | sol yan | 0,7 | 0,2 | 5 dk |
| `led_fin_R` | 12 × 96 × 5 | 0,8 | sağ yan | 0,7 | 0,2 | 5 dk |
| `led_finbase_L` | 10 × 37 × 3 | 0,8 | sağ yan | 0,3 | 0,1 | 4 dk |
| `led_finbase_R` | 10 × 37 × 3 | 0,8 | sol yan | 0,3 | 0,1 | 4 dk |
| `led_gill_L_1` | 5 × 36 × 20 | 1,5 | ön | 0,6 | 0,4 | 11 dk |
| `led_gill_L_2` | 5 × 36 × 20 | 1,4 | arka | 0,6 | 0,4 | 11 dk |
| `led_gill_L_3` | 16 × 6 × 31 | 2,4 | alt | – | 0,3 | 14 dk |
| `led_gill_L_4` | 5 × 36 × 20 | 1,5 | arka | 0,5 | 0,3 | 10 dk |
| `led_gill_L_5` | 16 × 5 × 30 | 2,4 | alt | – | 0,3 | 13 dk |
| `led_gill_L_6` | 5 × 13 × 23 | 2,4 | üst | – | 0,2 | 11 dk |
| `led_gill_R_1` | 5 × 36 × 20 | 1,5 | ön | 0,6 | 0,4 | 11 dk |
| `led_gill_R_2` | 5 × 36 × 20 | 1,4 | ön | 0,6 | 0,4 | 11 dk |
| `led_gill_R_3` | 16 × 6 × 31 | 2,4 | alt | – | 0,3 | 14 dk |
| `led_gill_R_4` | 5 × 36 × 20 | 1,5 | arka | 0,5 | 0,3 | 10 dk |
| `led_gill_R_5` | 16 × 5 × 30 | 2,4 | alt | – | 0,3 | 13 dk |
| `led_gill_R_6` | 5 × 13 × 23 | 2,4 | üst | – | 0,2 | 11 dk |
| `led_hood_1` | 26 × 76 × 4 | 1,5 | alt | 1,7 | 1,4 | 11 dk |
| `led_hood_2` | 70 × 24 × 5 | 1,5 | üst | 4,1 | 1,6 | 12 dk |
| `led_hood_3` | 65 × 24 × 5 | 1,5 | üst | 3,8 | 1,5 | 12 dk |
| `led_hood_4` | 24 × 63 × 5 | 1,5 | alt | 4,3 | 1,4 | 12 dk |
| `led_hood_5` | 52 × 20 × 5 | 1,5 | üst | 3,0 | 1,2 | 11 dk |
| `led_intake_1` | 19 × 33 × 2 | 1,1 | alt | 0,9 | 0,1 | 4 dk |
| `led_intake_2` | 19 × 33 × 2 | 1,1 | alt | 0,9 | 0,1 | 4 dk |
| `led_intake_3` | 35 × 3 × 1 | 1,1 | üst | – | 0,1 | 4 dk |
| `led_sill_L_1` | 4 × 126 × 5 | 2,4 | üst | 1,5 | 1,5 | 12 dk |
| `led_sill_L_2` | 3 × 128 × 6 | 1,5 | üst | 0,9 | 1,4 | 11 dk |
| `led_sill_R_1` | 4 × 126 × 5 | 2,4 | üst | 1,5 | 1,5 | 12 dk |
| `led_sill_R_2` | 3 × 128 × 6 | 1,5 | üst | 0,9 | 1,4 | 11 dk |
| `led_tail` | 213 × 213 × 19 | 3,7 | ön | 1,9 | 5,6 | 36 dk |
| `led_v` | 212 × 212 × 19 | 0,4 | üst | 13,4 | 6,7 | 41 dk |

**8-kapak** (PC)

| Parça | Ölçü mm | Duvar mm | Yukarı | Destek cm² | Gram | Süre |
|---|---|---|---|---|---|---|
| `kapak_f0` | 15 × 44 × 18 | 0,8 | alt | 1,7 | 3,1 | 25 dk |

(*) örgüde açık ya da kendi içine binen kenar var; dilimleyicinin onarımından geçir, önizlemeye bak.
<!-- /tablo -->
