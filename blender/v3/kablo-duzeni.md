# Sadeleştirilmiş kablo düzeni

28 Aralık 2026. Kaynak: [src/kablo_duzeni.py](src/kablo_duzeni.py), netlistte `kablo_sade` kurulumu. Eski düzen (`BAT_KABLO_DUZEN=eski`) 29 Aralık 2026’dan beri kurulmaz: model fiş yerlerini KiCad kartlarından okur, onlar artık yeni düzende. Eskisi gerekirse `b908bcf6` sürümüne dönülür. Araç henüz yapılmadı; her sayı modelden ya da hesaptan gelir. **(T)** = tahmin, veri sayfasında bulunamadı.

Görseller (aynı kamera, üstte önce, altta sonra): [üstten](previews/50_kablo_duzen_ust.jpg), [sağdan](previews/51_kablo_duzen_sag.jpg). Yeniden çizmek: `tools/kablo_duzen_render.py`.

## Önce / sonra

| | Önce | Sonra |
|---|---|---|
| Kablo kodu (kollar dahil) | 56 | 56 |
| Ayrı takılan kablo (kollar sayılmaz; yenide üç faz tek) | 52 | 43 |
| Fiş gövdesi | 58 | 51 |
| Toplam boy | 754,9 cm | 717,8 cm |
| Tutucu | 116 | 85, ayrıca tek parça şasi yolundaki 7 yatak |
| Kablo denetimi | 2 hata | 0 hata |

Kod sayısı aynı: `K_USB1` ve `K_USB2` çıktı, `K_KAM` ve `K_ETH` geldi; sensör kabloları ortak fişten ayrılan kol oldu.

## Düzen

- **Burun ve arka:** sensör telleri `F_EK` ve `R_EK` kılıfında birlikte gider, her kol kendi sensörünün yanında ayrılır.
- **Ortak kelepçe:** komşu iki kablo aynı direkteki iki yatağa oturur (8 yer).
- **Motor ile ESC arası:** ayrı klips yerine tek parça `sasi_kablo_yolu`. Sağda kat levhasıyla tek parça kanal, alttan sürülen kapaklı.
- **Karbon boruya yapışan kelepçe:** sağda pil çıkış hacmiyle yan panel arasında başka yüzey yok; `X3R` ve `K_SAG` orada boruya epoksiyle yapışan ayrı baskılarla tutulur.
- **Kamera:** 55 × 50 mm Linux modülü katın altında, pilin arkasında; altında fiş ve besleme kartı. Ön ve sol kameranın yuvaları ayrı kartta, boş modül yerinin önünde (`bos_yer` geçiyor). Kat üstüne sığmıyor: hoparlör ile davlumbaz arası 44 mm.

**Hedef 80 tutucuydu, 85 kaldı.** Kalanlar ayrı köşelerdeki tek kablolar; aralığı 5 cm sınırının üstüne çıkarmadan ya da ayrı fişte kalması gereken güvenlik kablolarını birleştirmeden azalmıyor.

## Kablo kanalları (model 3.6)

29 Aralık 2026. Plan: `notlar/kablo-kanal-plani.md`. Aynı kamera, üstte 3.4, altta 3.6: [ön modül](previews/52_kablo_kanal_on.jpg), [sağ üst](previews/53_kablo_kanal_sag.jpg). Araç yapılmadı; sayılar modelden.

| | 3.4 | 3.6 |
|---|---:|---:|
| Tutucu | 85 | 79 |
| Kablo tutmak için ayrı basılan parça | 8 | 7 |
| Toplam kablo boyu | 717,8 cm | 720,4 cm |
| Kablo denetimi | 0 hata | 0 hata |

Şasi yolundaki 7 yatak iki sürümde de var, tutucu sayısına katılmadı.

- **`kanal_on`:** ön taşıyıcıyla tek baskı, sol yarıda, ağzı öne bakar; `F_P1` içinde gider, `F_PL` ondan ayrılır. Kamera braketi ve vidası sığsın diye ortadan 3,4 cm sonra başlar.
- **`kanal_sag_ust`:** iki yüzlü tek parça, sağ karbon boruya üç kolla yapışır. `K_SAG` içe, `X3R` dışa bakan yuvada; boruya ayrı yapışan üç kelepçenin ikisinin yerini alır.
- Zaten var olanlar yeniden kullanıldı: `sasi_kablo_yolu`, `kanal_govde` ve sağ kat kanalı. Pil, ESC, direksiyon ve durdurma kabloları kendi yolunda.

Hava (`tools/hava_benzetim.py`, seyir, tahmin): Pi çevresi 0,5 °C ısındı; ana kart ve güç kartı değişmedi, ESC, motor ve pil 0,1 °C serinledi.

Konmayan kanallar:

| Yer | Neden |
|---|---|
| Ön sağ yarı | denendi: 2 tutucu daha azalttı ama ön kamera kablosu `K_ON` 7,7 cm, `F_PR` 6,1 cm tutucusuz kaldı |
| Arka üst | denendi: yalnız 1 tutucu azalttı, kabloyu 3 cm uzattı, `R_P1` keskin büküldü |
| Sol kat altı | denendi: 1 tutucu ekledi, kabloyu 16 cm uzattı |
| Kat arkası | `K_SOL` ve `X3R` artık pilin önünden geçiyor, orada toplanacak kablo yok |
| Ön ve arka kamera kabloları | tek tek kablolar; kanal iki baskıya yayılır ve bir parça ekler |
| ESC önü | kanal ESC’nin hava girişini kapatırdı; `J_HALL` ve `J_ISIM` motor kartından sonra ayrılıyor |

## Güç hattı eksene oturdu

29 Aralık 2026, model 3.6. Üstten bakışta 15°’den çok sapan bölüm çapraz sayılır; hedef, kapsamdaki 14 kabloda 1,5 cm’den uzun kesintisiz çapraz bölüm kalmaması. Aynı kamera, üstte önce, altta sonra: [üstten](previews/54_guc_hatti_ust.jpg), [çapraz](previews/55_guc_hatti_capraz.jpg) (kat levhası ve kartlar gizli). Araç yapılmadı; sayılar modelden.

İki sütun da kablonun kesin orta çizgisinden ölçüldü. `zifyr_v3.json` artık bu çizgiyi taşır; önceki sürüm çizgiyi ağdan okuyordu, köşeleri yumuşattığı için sayıları birkaç milimetre farklıydı. `tools/kablo_orta.py` modeldeki kablo yüzeyinin çizgiye oturduğunu 0,5 mm payla denetler.

| Kablo | Toplam çapraz (cm) | En uzun kesintisiz (cm) | Kablo boyu (cm) |
|---|---:|---:|---:|
| `J_BAT` | 3,1 → 2,1 | 3,1 → **2,1** | 7,1 → 7,2 |
| `J_BAL` | 3,4 → 0,3 | 2,0 → 0,3 | 7,9 → 7,0 |
| `J_ESC` | 0,1 → 0,1 | 0,1 → 0,1 | 13,4 → 13,4 |
| `M_A` | 6,3 → 4,8 | 3,4 → **1,7** | 15,7 → 15,7 |
| `M_B` | 3,0 → 1,5 | 3,0 → 1,5 | 15,7 → 15,4 |
| `M_C` | 4,8 → 1,5 | 3,0 → **1,54** | 16,0 → 15,4 |
| `K_BEYIN` | 4,0 → 2,4 | 1,7 → 1,3 | 9,4 → 9,2 |
| `K_PI` | 1,2 → 1,1 | 1,2 → 1,1 | 10,6 → 10,9 |
| `X5` | 9,0 → 6,1 | 7,1 → **2,3** | 23,5 → 24,6 |
| `K_MOTOR` | 6,3 → 4,0 | 2,3 → **2,2** | 12,6 → 13,3 |
| `J_ESCS` | 7,9 → 2,0 | 4,2 → 1,3 | 13,2 → 12,8 |
| `J_STEER` | 6,8 → 2,3 | 6,8 → 1,3 | 10,5 → 12,4 |
| `J_ISIM` | 6,9 → 2,3 | 6,9 → 1,0 | 9,7 → 9,4 |
| `J_HALL` | 3,5 → 2,1 | 2,2 → 1,3 | 15,6 → 14,6 |

Tutucu 79 → 81, şasi yolundaki yatak 7 → 6, bütün kabloların boyu 720,3 → 714,5 cm, kablo denetimi 0 hata.

### İstisnalar

Kalan çapraz bölümler düz gidiş değil, dönüş yayıdır. Yatay 90° dönüşün 15°–75° arası 1,05 × yarıçap tutar; yarıçap kalın telde 1,5 cm’nin altına inemez.

| Kablo | Kesintisiz çapraz | En az yarıçap | Neden |
|---|---:|---:|---|
| `J_BAT` | 2,1 cm | 2,25 cm | iki 12 AWG tel, pil çıkışından hemen dönüyor; tek düz dönüş 2,4 cm tutar |
| `M_A` | 1,7 cm | 2,25 cm | ESC’nin iç ucundan demete geçiş |
| `M_C` | 1,54 cm | 2,25 cm | demetin yana kayışı |
| `X5` | 2,3 cm | 1,85 cm | 90° dönüş en az 1,9 cm tutar; arka köşede yay biraz geniş |
| `K_MOTOR` | 2,2 cm | 1,80 cm | aynı: en az 1,9 cm |

`M_A`’da ayrıca 15°’nin altında eğik giden yaklaşık 4 cm var: üç faz ESC’de yan yana çıkıyor, motorda tek demete giriyor.

### Boşluk, ısı ve gerilim

| Yer | Önce | Sonra |
|---|---:|---:|
| Motor – faz telleri | 1,6–1,8 mm | 2,6–2,9 mm |
| Motor – `J_HALL` | 0,8 mm | 1,5 mm |
| ESC – `K_MOTOR` | 5,3 mm | 9,8 mm |
| ESC – `J_ESCS` | 12,8 mm | 5,4 mm |
| ESC – `J_STEER` | 11,1 mm | 10,0 mm |
| Motor – `J_ISIM` | 31,7 mm | 7,9 mm |
| Orta mil – `J_STEER` | 36 mm | en az 15 mm |

`J_BAL` eyeri motora 3,8 mm: `klips_pil_*` artık PETG değil ASA basılır (`9-isiya-yakin`).

Yaklaşan kablolar: `J_ESCS` ESC’nin öbür ucundaki fişine eksenden gidince üstünden geçiyor; `J_ISIM` motorun kendi sıcaklık sensörünün kablosu, artık motorla faz telleri arasında; `J_STEER` mili dik kesiyor. `J_STEER` milin üstünde 7,2 cm tutucusuz: olağan yerinde milden en az 15 mm yukarıda, ama serbest kalan parça gerilip mile bastırılırsa telin yüzeyi değebilir (geometri payı −1,3 mm). Üç yol ve eyer yeri denendi, pay artmadı: eyer, direk boyu sınırında. Model 3.7’de köprü bunu kapattı (aşağıda). Eski `J_STEER` direği dönen mile 0,3 mm’deydi; yenisinde 5 mm içinde tutucu yok.

Boyu uzayan, akım taşıyan kablolar (gidiş ve dönüş, 20 °C bakır, fişler hariç):

| Kablo | Akım | Gerilim düşümü | Telde ısı |
|---|---:|---:|---:|
| `J_BAT` | 29 A | 21,5 → 21,8 mV | 0,62 → 0,63 W |
| `J_STEER` | 2,35 A | 26,2 → 30,9 mV (3.7: 31,5) | 61 → 73 mW (3.7: 74) |
| `X5` | 3 A | 47,0 → 49,2 mV | 141 → 147 mW |
| `K_PI` | 1,7 A | 12,0 → 12,3 mV | 20 → 21 mW |

Santimetre başına ısı değişmedi, tel daha çok ısınmaz. Elektrik denetiminde direksiyon servosunun kilitliyken toplam düşümü 238 → 242 mV (%4,38 → %4,46), sınırın altında; 0 hata.

`pi/tests/test_kablo_yolu.py` ölçütü her sınamada denetler; istisnaların üst sınırı orada tek tek yazılıdır.

## Isı: kamera modülü

Yöntem: `tools/hava_benzetim.py`, sert sürüş ısısı, modüle 2,3 W ve fiş kartına 0,9 W eklenerek (T). Yonga sıcaklığı el hesabı: iki yüz, %75 etkin alan. Hepsi kaba.

| Durum | Modül çevresindeki hava | Motor çevresi | Yonga, dışarısı 40 °C, küçük soğutucu | Yonga, yeni soğutucu |
|---|---:|---:|---:|---:|
| 4 m/sn, fan çalışıyor | +4 °C | +64 °C | 87 °C | 71 °C |
| 4 m/sn, fan bozuk | +8 °C | +127 °C | 95 °C | 79 °C |

- Modül motordan uzakta ve hava çıkışına yakın: motorun ısısı oraya az gelir. Sorun modülün kendi ısısı.
- Sınır 85 °C alındı (T; yonganın kısma sıcaklığı veri sayfasından bakılacak). 14 × 14 × 5 mm soğutucu sınırı aşıyor; bu yüzden modelde **10 mm yüksek, L biçimli kanatlı alüminyum soğutucu** var. Kalkan gerekmedi.
- Araç ve fan ikisi de dururken bu model hesap yapamaz.

## Kanallar taşıyıcıya işlendi (model 3.7)

29 Aralık 2026. İskelete iki yanda ikinci bir boru sırası eklendi, kablolar bu sıradaki ve taşıyıcılardaki kanallara alındı. Araç yapılmadı; sayılar modelden, dayanım ve sıcaklık tahmindir.

- **Ek sıra (`frame_tubes_sira`, `frame_sira`):** her yanda Ø6 mm karbon boru (x ±9,4, z 9,9 cm), çemberlere kovanla geçer, ana boruya basılı örgüyle bağlanır. Boru en son, arkadan sürülür.
- **`kanal_sira`:** örgüyle tek baskı, 5,6 cm; `X3L`.
- **`kanal_guc`:** güç kartı braketiyle tek baskı, direksiyon kablosunu (`J_STEER`) dönen milin üstünden taşıyan köprü. İki yuvası var; mil yanındaki ayağı şasi plakasının 0,3 mm üstünde biter, köprü bastırılırsa plakaya oturur.
- **`kanal_guc_dis`:** aynı braketin dış yüzü, 1,8 cm; `K_MOTOR`.
- **`kanal_kat`:** kat levhasıyla tek baskı, 1,8 cm; `K_PI`.

Şasi kablosunun kanalı yalnız şasiye, gövde kablosununki iskelete ya da kata bağlıdır; gövde yine tek parça kalkar.

| | 3.6 | 3.7 |
|---|---:|---:|
| Tutucu | 87 | 84 |
| `J_STEER` en uzun tutucusuz aralık | 7,2 cm | 4,9 cm |
| `J_STEER` gerilip mile bastırılırsa en dar yer | değebilir | 5 mm |
| `X3L` boyu / klips | 28,3 cm / 5 | 28,9 cm / 4 |
| `K_SAG` klips | 1 | 2 |
| `X3R` en uzun aralık | 6,2 cm | 6,4 cm |
| Kablo denetimi | 0 hata | 0 hata |

Tutucu kazancı küçüktür: kanal, iki dönüş arasındaki düz bölüme konabilir ve kablolar kısadır. Asıl kazanç iskelettedir (`notlar/dayanim-bulgulari.md`).

Hava (`tools/hava_benzetim.py`, giriş havasına göre ısınma, 3 mm / 2,5 mm ızgara, tahmin):

| Yer | 3.6 | 3.7 |
|---|---:|---:|
| ESC | 17,5 / 17,4 °C | 16,5 / 15,9 °C |
| Motor | 56,5 / 57,5 °C | 56,0 / 56,6 °C |
| Güç kartı | 45,5 / 47,4 °C | 46,6 / 47,4 °C |
| Pil çevresi | 17,5 / 16,1 °C | **19,1 / 18,3 °C** |
| Pi | 28,4 / 38,4 °C | 28,4 / 38,4 °C |
| Ana kart | 14,1 / 14,0 °C | 14,4 / 13,9 °C |

Köprünün ayağı akışı biraz ESC’ye çeviriyor: ESC serinliyor, pil çevresi 2 °C kadar ısınıyor. Pi iki ızgarada 10 °C ayrı çıkıyor; önce ile sonra yalnız aynı ızgarada karşılaştırılır.

Konmayanlar: ESC sinyal kabloları (`J_ESCS`) için kanal ESC’yi 1 °C’den çok ısıttı, kaldırıldı. `X5`, `K_MOTOR`’un enine bölümü ve `K_BEYIN`’de dönüşten sonra kanala yetecek düz boy kalmıyor. 3.6’da elenen ön sağ, arka üst ve sol kat altı yeniden denenmedi.

## Tutucular taşıyıcıya yedirildi (model 3.8)

29 Aralık 2026. Kablo artık tek tek direklerde değil, taşıyıcıyla aynı baskıda çıkan ve kablonun kıvrımını izleyen üstü açık oluklarda gidiyor (`kablolar.py` `oluk_yerleri`, `demet.py` `oluk`). Kabloların yolu değişmedi. Araç yapılmadı; hepsi model ve hesap.

| | 3.7 | 3.8 |
|---|---:|---:|
| Direkli tutucu | 78 | 30 |
| 2 cm ve daha uzun direk | 27 | 10 |
| Bunlardan ayrı basılıp yapıştırılan | 6 | 6 |
| Oluk | – | 46 parça, 128 cm |

- **Oluk:** taban ve iki duvar 1,2 mm, 2 cm’de bir dudak; ağzı kablonun takıldığı yana bakar. Taşıyıcıya 3 × 3 mm köklerle iner: iki kök arası en çok 6,5 cm, kökten sonra boşta uzanan uç en çok 2,2 cm.
- **Kökler:** 51 kök var, en uzunu 3,9 cm. Yani direk bütünüyle kalkmadı; kablonun taşıyıcıdan uzak geçtiği yerde oluğu bir kök taşıyor. Uzun kök yandan zorlanmaz: kablo oluğa kök doğrultusunda bastırılır (tahmin: 3,9 cm’lik kök ucuna yandan 3–5 N ile kırılabilir).
- **Kalan 30 direk:** 6’sı ayrı yapışır: şasi plakası ve diferansiyel hazır parça (4), karbon boru da baskı değil (2: `X3R`, `K_SAG`). Bu ikisini ek sıranın örgüsüyle tek baskı yapmak denendi; örgü boruya üstten otururken oluk boruya 2 mm giriyordu, geri alındı. Ötekiler fişin hemen arkasında, kablonun ayrıldığı yerde, kaputta ya da sökme yolunun kıyısında; oluk oraya sığmıyor.
- **Denenip bırakılan:** kabloları taşıyıcı yüzeyine çekmek. Oluk boyu yaklaşık 8 cm arttı ama iki kablo birbirine değdi, iki yerde büküm sınırın altına indi.
- **Kötüleşen:** `K_SES`’in tutucusuz aralığı 3,5 → 6,3 cm (yatağını taşıyan `K_ARKA` direği kalktı), `YL_LED` 4,8 → 5,4 cm. `X3L` ve `X4R` 5 cm’nin altında kalarak biraz uzadı. İyileşen: `R_L4` 7,1 → 5,3, `K_ARKA` 6,7 → 5,7, `R_EK` 6,3 → 5,2, acil durdurma kablosu `X10` 4,9 → 4,1 cm.
- **Takma yolu:** oluk konan yerler `montaj` testiyle sınandı; parça takılırken komşusuna değen sekiz yerde oluk yasak (`OLUK_YASAK`). Oluklar yer kapladığı için 11 park klipsi yer değiştirdi.

Hava (`tools/hava_benzetim.py`, girişe göre ısınma, 3 mm / 2,5 mm ızgara, tahmin):

| Yer | 3.7 | 3.8 |
|---|---:|---:|
| ESC | 16,5 / 15,9 °C | 14,4 / 14,3 °C |
| Motor | 56,0 / 56,6 °C | 54,8 / 55,6 °C |
| Güç kartı | 46,6 / 47,4 °C | 42,2 / 46,0 °C |
| Pil çevresi | 19,1 / 18,3 °C | 17,7 / 17,8 °C |
| Pi | 28,4 / 38,4 °C | 29,1 / 40,0 °C |
| Ana kart | 14,4 / 13,9 °C | 13,6 / 13,9 °C |

Pi 1–2 °C ısınıyor, ötekiler serinliyor ya da aynı kalıyor. Hesap `klips_` adlı parçaları atlıyordu; oluklar da bu adı taşıdığı için artık ayrıca sayılıyor. Izgara olukların duvarından kalın, bu yüzden oluk hesapta gerçekte olduğundan kalın görünür. Ağırlık: tutucu ve oluklar en çok 35 g, 3.7’de 9 g (tahmin).

## Dayanım: kat levhasındaki iki açıklık

`tools/dayanim.py`, sınır 20 MPa. Var olan yüklerde fark yok: iki açıklık önceki sonuçların hiçbirini kötüleştirmedi (en büyük fark 0,1 MPa).

| Yeni yük (T) | Kat levhası | Sonuç |
|---|---:|---|
| Modül, kart ve kablolar 100 g, 20 g darbe | 16,7 MPa | sınırın %84’ü |
| Ağ kablosunu 20 N çekmek | 10,9 MPa | %55 |
| Yuva kartına desteksiz 40 N bastırmak | 25,4 MPa | **sınırın %127’si** |

Bu yüzden **ön ve sol kameranın fişi takılırken yuva kartı alttan elle desteklenir**; montaj adımında yazılı. Kulak da o yükte aşıyor (27,4 MPa).

## Fişlerin takılma sırası (model 3.9)

Montaj fabrikası benzetimi robot ucunun 16 fişe ulaşamadığını gösterdi. Boru ve taban kesilmedi, kart yeri değişmedi; sıra değişti. Ölçüler benzetimdendir, uç takım ölçüleri tahmindir.

| Fiş | Ne yapıldı |
|---|---|
| `K_ON`, `K_SOL`, `K_SAG`, `K_ARKA` (kart ucu), `K_KAM` | Tezgâhta, kat iskelete girmeden takılır; kanal kapağı sonra kapanır. Boş uçlar bantla bekler |
| `K_SOL`, `K_SAG` (kamera ucu) | Yan modül yerinden 1–2 cm dışarıdayken takılır; 1 cm’de olağan uç sığıyor. İki kablo 2 cm uzadı (`BOLLUK`) |
| `X10` | Düğmeye tezgâhta lehimlenir, ölçü aletiyle sınanır, düğmeyle birlikte gelir. Fişi üstten, görerek takılır; kör takma kalktı. Düğme artık tezgâh denemesinden önce yerindedir |
| `X6` | Değişmedi: 1 mm parmaklı uç tam üstten gelince sığıyor |
| `M_A`, `M_B`, `M_C` (ESC ucu), `K_SPK` | Hatta takılacak fiş değil: ESC’nin kendi teli, hoparlörün lehimi. Uç türü artık veride (`tur`: fis, lehim, kendi, kol) |
| `J_BAT`, `J_BAL` | **Elle.** Araç pil bağlı taşınmaz; kısa ara kablo pil hattına yeni bir temas eklerdi |
| `X7` | **Elle.** Fişin bir yanında `X8` yuvası 1 mm ötede, öbür yanında kablo kanalı var. Elle erişim ölçülmedi (tahmin) |

Sekiz park klipsi kalktı (26 → 18): kamera kablolarının kart ucu, `X6` ve `X7` iskelette hiç beklemiyor.

`K_KAM` uzatılmadı. Metal uçtan metal uca 134 mm düz gider; dışarıda kalan 118 mm’nin tamamı kanalın içindedir. 5 mm fazlalık bile 15 mm’lik bir yay ister (hesap), kanal bunu almaz. Kablo 134 mm, −0/+2 mm yapılır.

## Tutucusuz uzun aralıklar

Sınır 5 cm. `K_ON`, `K_SOL`, `K_SAG`, `J_NTC` ve `J_ISIE` kapandı. Kalanlar:

| Kablo | Aralık | Neden |
|---|---:|---|
| `J_ESC` | 10,9 cm | kalın, kendi duruyor; altı pil ve ön bölme |
| `J_HALL` | 10,8 cm | motorun üstünden geçiyor; sıcak yüzeye klips konmaz |
| `J_BAT` | 7,2 cm | pil çıkış hacmi boş kalmalı |
| `X3R` | 6,4 cm | arada yalnız gövde paneli var; panele klips konmaz |
| `K_SES` | 6,3 cm | altı sökme yolu ve yay hacmi |
| `K_ARKA`, `F_PR`, `K_ETH`, `YL_LED`, `R_L4`, `R_EK`, `J_BAL` | 5,7 / 5,6 / 5,5 / 5,4 / 5,3 / 5,2 / 5,2 cm | sınırı az aşıyor |

## KiCad: kart kart durum

29 Aralık 2026’da çizildi; KiCad denetimi hepsinde 0 hata. Hiçbiri üretilmedi.

| Kart | Durum |
|---|---|
| KAM_FIS (yeni) | **Çizildi**, 34 × 36 mm. `K_ARKA` arka kenarda, modül kısa tellerle; modelle farkları [kart belgesinde](../../elektrik/kam-kartlari-sema.md#modelle-uyuşmayanlar) |
| KAM_YUVA (yeni) | **Çizildi**, taban 28,7 × 27 mm ve üst kart 14,8 × 11,8 mm. Üst kart kendi dayanağını ister |
| KAMERA | Olağan kurulumda yok; çizimi yedek, değişmedi |
| ZONE_F, ZONE_R | **Çizildi.** `F_EK` / `R_EK` 4. göz 12 V park, 5 ve 6 veri; `F_PL`, `F_PR`, `R_PL`, `R_PR` kalktı. Bedeli: fişten TX çıktı |
| YAN_L, YAN_R | **Çizildi.** `P1` 1×4, `P2` kalktı |
| MOTOR_KART | **Çizildi.** Motor sıcaklığı `J_HALL` 4. gözde, `J_ISIM` kalktı |
| Park sensör kartı | **Çizildi.** Adres köprüsü eklendi; göz, pin ve dirençler [park-hatti.md](../../elektrik/park-hatti.md). `park.h` değişmeli |
| MODUL (listede yoktu) | **Çizildi.** `F_EK` 4. gözü 12 V olunca eski taban onu kısa devre ederdi; o göz boşaltıldı |
| ANA, GUC, PI_SERIT, PORT | değişmedi |

## Açık kalan

- Masada: modülde dört kameranın aynı anda açılması, gecikme, açılış süresi. Dördüncü USB hattının modülde gerçekten ayrı olduğu doğrulanmadı.
- Ağ kamerası ve `park.h` yazıldı (29 Aralık), yalnız bilgisayarda denendi. Sensör kartının kendi yazılımı henüz yok.
- **`J_KAMB` modülün başlığına doğrudan geçmez:** Orange Pi Zero 3’ün 13 uçlu başlığında dört değil iki USB hattı var; öbür ikisi USB-A ve USB-C’ye telle gider ([kamera-modulu.md](../../kamera-modulu.md#usb-hatları)).
- (T): modülün kalınlığı, delik, soket ve yonga yerleri, fiş ölçüleri, yeni kablo çapları.
