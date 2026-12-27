# Gerçekçi elektronik katmanı

Elektronik parçaların yakın çizimlik hâli. Var olan modeli değiştirmez: derlenmiş montajı açar, elektronik nesnelerin **yalnız ağını** değiştirir. Ad, yer, ebeveyn, fiş ağzı ve kablo güzergâhı aynı kalır. Dış ölçü kartlarda aynıdır; küçük farklar aşağıda.

## Üretim

Sıra önemlidir. `BL` = `/Applications/Blender.app/Contents/MacOS/Blender`, klasör `blender/v3`.

| Adım | Komut | Ne zaman |
|---|---|---|
| 1 | `BL -b -P build.py` | Model değişince. `--only yan_kamera` ile bırakma: gövdeyi ikinci kez kesip üçgenleri çoğaltır (web modeli 2,80 yerine 3,35 MB), sonunda tam derle. İlk kez derleniyorsa **iki kez** koş: park sensörü yerleri önceki turun `out/anchors.json` dosyasından okunur |
| 2 | `python3 -B src/gercek/kicad_cikar.py <kicad-cli>` | Güç kartı KiCad’de değişince. Ana kart için: `… <kicad-cli> ana` |
| 3 | `BL -b out/montaj.blend -P src/gercek/olcu.py` | Kart, soket ya da vida yeri değişince |
| 4 | `python3 -B src/gercek/kart_ciz.py hepsi` | 3’ten sonra (yaklaşık 40 sn, Pillow ister) |
| 5 | `BL -b out/montaj.blend -P gercek.py` | Her zaman; `out/montaj_gercek.blend` yazar (yaklaşık 70 sn) |
| 6 | `BL -b out/montaj_gercek.blend -P tools/gercek_render.py -- hepsi 1500 96` | Görseller |
| 7 | `BL -b out/montaj.blend -P tools/gercek_zarf_test.py` | Yeni ağ başka parçaya giriyor mu |

### Kesim önbelleği

Tam derlemenin çoğu panel kesimine gider (`bosalt.py`, `yol_payi.py`). `src/onbellek.py` her kesimin sonucunu `~/Library/Caches/zifyr-kesim` altında saklar; anahtar kesimin bütün girdisi, kesen kodun metni ve Blender sürümüdür. Değişmeyen panel okunur, değişen yeniden hesaplanır. Klasörü silmek yalnız sonraki derlemeyi yavaşlatır.

- `BAT_ONBELLEK=0` kapatır, `BAT_ONBELLEK=<klasör>` başka yer kullanır. `BAT_ISCI_SAY=<n>` yardımcı Blender sayısı (0: yok; verilmezse 2, makine doluyken 0).
- Ana süreç baştan, yardımcılar sondan gider ve ortada buluşur; yardımcı düşerse işini ana süreç yapar. Yardımcılar, modüller diske yazılmadan önce durdurulur.
- Parça başına iş sınırı saatle değil işlenen yüz sayısıyla ölçülür: aynı kaynak, dolu makinede de aynı modeli verir.
- Kesen işlevlere yeni bir yardımcı ya da sabit eklersen `BL -b --factory-startup -P tools/onbellek_test.py` koş; anahtara girmeyeni bulur.
- Süreler (tam derleme, `--no-render`, 10 çekirdek, makine boşken, 2026-12-27): önce 468 sn. Şimdi önbelleksiz 164 sn, boş önbellekle 164 sn, dolu önbellekle 152 sn. Kazancın çoğu önbellekten değil, şişirme hesabının tekrar edilmemesinden gelir. Üç derleme 1549 nesnede ve `anchors.json`’da birebir aynıdır.

Başka betikten tek çağrı yeter: `import gercek; gercek.uygula()`.

## Neden katman dokusu

`kicad-cli` güç kartını GLB olarak da verebiliyor. O yol bakırı milyonlarca üçgene çıkarıyor ve gövdeler için KiCad kitaplığının hazır modellerini istiyor. Bunun yerine KiCad’in kendi katmanları (bakır, maske açıklığı, baskı, pasta) 36 piksel/mm tek dokuda birleştirildi; malzeme bu kanallardan bakır kabartısını, maskeyi ve altın kaplamayı üretir. Delikler ve kart kenarı gerçek geometridir. Parça gövdeleri ölçüden modellendi, dışarıdan dosya indirilmedi.

## Ne gerçek, ne temsili

| Parça | Durum |
|---|---|
| Güç kartı ve ana kart | Yollar, dolgular, delikler, baskı: KiCad dosyasının kendisi. Ana kartta parça ve fiş yerleri de oradan okunur (`src/ana_pcb.py`); gövde yükseklikleri (T) |
| ZONE_F ve ZONE_R | Parça yeri, bakır, delik ve baskı çizilmiş karttan (`elektrik/bolge/kicad`, `kicad_cikar.py zone_f` / `zone_r`) |
| Pi şeridi | Çizilmiş karttan (`elektrik/serit/kicad`, `kicad_cikar.py serit`) |
| Küçük kartlar | Parça listesi ve bağlantılar şemadan; soket yerleri modelden. Küçük parçaların yeri ve **yollar temsili, üretim verisi değil** (yönlendirici her bağlantıyı bitirmez) |
| Pi 5 | Kart ve konnektör yerleri üretici çiziminden; küçük parçalar ve yollar temsili |
| Hazır modüller | Ölçü ve pin sırası üretici sayfasından; yollar temsili |
| X0 söküm kolu | `src/gercek/sokum.py`: modeldeki katıların birleşimi, kenarları yuvarlatılmış; dış ölçü farkı en çok 0,12 mm. Katman izi, yönü ve renk (koyu kol, kırmızı tutamak, koyu yatak, beyaz itici) görünüm kararıdır |
| Burun kartı | X9 erkek başlığı 2×6, altta; ekran, düğme ve USB-C yerleri modelden. **Kartın yerleşimi çizilmedi**: yol, yazı ve küçük parça konmadı, kart bu yüzden boş durur |
| Kablolar | Tel sayısı, kesit ve hat `elektrik/netlist.json` dosyasından. **Renkler görünüm kuralıdır**: artı kırmızı, toprak siyah, ötekiler ayrı renk. Kanaldan geçen X1, X2 ve X5’te örgü kılıf da görünüm kararıdır, alışveriş listesinde yoktur |

## Zifyr tasarımı (kendi kartlarımız)

Küçük kartlarda: pahlı köşeler ve kenarda sığ girintiler (dış ölçünün içinde), kartı çapraz geçen incelen beyaz çizgiler, maske açıklığından görünen altın ZIFYR yazısı. Hepsi normal kart üretiminde yapılabilir (dış çizgi, baskı, maske). Girinti ve yazı yerini betik boş alana göre seçer.

- Ana kartın baskısı KiCad dosyasındadır (`elektrik/ana/kicad/ana_tarz.py`): üstte arka kenarda ZIFYR ve sağda çizgi demeti, altta kart boyunca büyük ZIFYR; köşeleri düzdür. ZONE_F ve ZONE_R’ninki `elektrik/bolge/kicad/bolge_tarz.py`; köşeleri pahlı, kenar girintisi yok.
- Güç kartının büyük ZIFYR baskısı ve çizgi demetleri de KiCad dosyasının baskı katmanındadır (`elektrik/kicad/tarz.py`). İki kart da siyah maske, beyaz baskı. Altın imza yok, yalnız beyaz baskı: kart pil akımını taşıyor, açık bakır istenmez. Kural denetimi öncekiyle aynı (0 hata, 76 baskı uyarısı).

## Tanı ışıkları

Şemadaki 0603 LED’ler (`eksik-donanim.md` madde 12) kartlarda renkli gövdeyle durur. Görselde sağlıklı araç hâli çizilir: 12V, 5V, 3V3 yeşil ve VERI sarı yanık; ARIZA ile sigorta ışıkları (F5–F8, F10) sönük kırmızı.

- Ana kart: ışıkların yeri çizilen karttan (`yerles.json`).
- Çizim, elle konan ışık başka parçanın üstüne gelirse durur; başlık yazısı dolu yere gelirse uyarır.
- Bölge kartları: ışıkların yeri çizilen karttan. Bir kısmının adı baskıya sığmadı.

## Hız sensörü mıknatısları

`src/gercek/miknatis.py`, orta diferansiyelin arka çıkış kupasına karşılıklı iki mıknatıs (4 × 2 mm) ve epoksi dolgusu koyar; temel ağdaki iki sade diskin yerine geçer. Karardaki ısıyla daralan kılıf çizilmedi, mıknatıs görünsün diye.

**Boşluk:** mıknatısların dönüş yarıçapı 7,9 mm. Sensör 24 Aralık 2026’da 3 mm dışarı alındı ve mil eksenine hizalandı (`sasi.py` → `HALL_X`); en dar aralık 1,6 mm, 0,5 mm’lik kılıfla ≈ 1,1 mm. `tools/sozlesme_test.py` her üretimde ölçer, 1–3 mm dışına çıkarsa kalır.

## Yazılar nereden

- Yonga üstü yazılar: üreticinin veri sayfasındaki işaretleme tablosu (`src/gercek/yazilar.py`). Direnç kodları değerden hesaplanır.
- Elektrolitik üstündeki değer (ör. 220u 16V) parça listesinden türetildi; üreticinin gerçek baskı düzeni değildir.
- Kablo üstündeki “12 AWG” ve “USB 2.0 28AWG/1P + 24AWG/2C” netlist kesitlerinden yazıldı; satın alınan kablonun baskısı farklı olacaktır. Kablo etiketleri basılacak gerçek etiketlerdir (aşağıda).

**Bilinmeyen, boş bırakılan ya da genel çizilen:**

- XAL7070 üst işareti, STM32C011 işareti, WS2812B-2020 ayrıntısı
- ESP32-S3-WROOM-1 ve MINI-1 kalkanındaki tam metin ile onay numaraları (yalnız marka ve model adı yazıldı)
- 451 serisi sigortanın tam yazısı, bıçak sigorta ve XT60PW’nin kalıp yazıları
- HCW-P715 5 V düşürücünün görünüşü (kart, yonga ve bobin genel; ürün gelince düzeltilmeli)
- GY-521’in yonga yazısı, GNSS modülünün etiketi
- Pi 5 bellek yongasının yazısı ve RP1’in ikinci satırı; soğutucu fanının hangi yana baktığı kablo tarafından çıkarıldı
- Nano-Fit gövdesinin ince ayrıntıları, Keystone parçalarının yüzeyi

## Parça ve kablo etiketleri

Kaynak `zifyr/etiketler.md` ve `etiket/etiketler.pdf`. Doku baskı sayfasının kendisidir; etiket yeniden çizilmez, `etiket/` klasörüne yazılmaz. Ölçü gerçek boydur (kart ve modül 41,4 × 17 mm, küçük etiket 17 × 17 mm), kalınlık 0,15 mm (kâğıt ve şeffaf bant).

| Adım | Komut |
|---|---|
| Etiket sayfası değişince | `python3 -B src/gercek/etiket_doku.py` |
| Yerleştirme | `gercek.py` içinde kendiliğinden (2–4 dk); yerler `out/etiket_yer.json` |
| Kodları çiz ve oku | `CIZ_CPU=1 BL -b out/montaj_gercek.blend -P tools/gercek_etiket_test.py -- <klasör>`, sonra `python3 -B tools/gercek_etiket_test.py <klasör>` |
| Başka parçanın içinden geçiyor mu | `BL -b out/montaj_gercek.blend -P tools/gercek_etiket_kesisim.py` (gövde panelini delen varsa kalır) |
| Neyin üstüne geliyor | `BL -b out/montaj_gercek.blend -P tools/gercek_etiket_ortme.py` |
| Etiketli araç görselleri | `BL -b out/montaj_gercek.blend -P tools/gercek_arac_render.py -- etiket_ic,dis_kapali,dis_arka 1500 64`; yakın çekim (K50): `-- etiket_yakin 1500 64 previews/gercek K50` |

`etiketler.md` yer için kural verir, parça parça yer yazmaz. Yer bu yüzden ölçülerek seçilir: düz yüzey, delik ve bileşen yok, üstünde en az 0,8 mm boşluk, kapalı araçta dışarıdan görünmez. **Seçilen yerler öneridir.**

**Kablo etiketinin yeri:** kablo boyunca ve çevresinde her yer denenir. Başka parçaya girmek, soğutucunun, ESC’nin ya da motorun üstüne sarkmak, fişe 2 cm’den yakın durmak, kıvrım ve eğik bakış pahalıdır; en ucuz yer seçilir. Kare kodlu etiket a ucunda görünmüyorsa b ucuna geçer, yazılı küçük etiket a ucunda kalır.

**Önü kapanan etiket:** düz etiketin telefon yeri, kablo etiketleri takılmadan önce seçilir. Sonradan önü kapanırsa bakış yeniden seçilir; hiç açı bırakmayan kablo etiketi başka yere asılır (`etiket.py` → `yeniden_bak`, `baska_bakis`). Günlükte “önüne başka etiket gelen kodlar: yok” yazmalı.

**Sonuç (25 Aralık 2026):** 93 koddan 76’sı modelde (5’i yalnız kare kod), 16’sına yer yok, biri (K60, şarj kablosu) araç dışında. 76 kodun **76’sı**, 20 cm’den 12 MP telefon çözünürlüğündeki çizimden doğru okundu. Bu bir benzetimdir, gerçek yazıcı ve telefonla denenmedi. Okuma çiziminde etiket dışındaki her şey düz gridir.

**Son görsel turu (26 Aralık 2026, gece):** yan kameralar ve ucuz parçalarla modelde 80 kod var, **80’i** aynı çizimden doğru okundu; yanlış okunan, görünmeyen ya da başka parçaya giren etiket yok. Bir önceki sayım 75’ti.

| Kod | Ne yapıldı | Nerede okunur |
|---|---|---|
| K05 `X4L` | `R_P2`’den önce yerleşir, tek görünür yeri boş kalır | kapaklar açılınca |
| K65 `X6_ISI` | klipsi 3,2–5,4 cm aralığından çekildi (`src/kablolar.py` → `ETIKET_BOS`) | kapaklar açılınca |
| K53, K55 `M_A`, `M_C` | üç motor teli birlikte tarandı, açıları sabit (`etiket.py` → `ACI_B`) | gövde panelleri sökülünce |
| K54 `M_B` | aynı tarama; ortadaki tel | **modül çıkarılınca** |
| K52 `J_ESC`, K58 `J_HALL` | eski yerleri karanlıktı; ışık alan yere alındı (`KARANLIK`) | **modül çıkarılınca** |
| E19 Pi şeridi | katın altına, Pi’nin etiketinin (E13) yanına geçti; yazısı artık örtülmüyor | **modül çıkarılınca** |
| K16 `R_L4`, K44 `K_GPS` | komşuya 0,8 ve 3 mm uzak, kesişim yok | paneller sökülünce; kapaklar açılınca |

K55 en dar yerde: komşu parçaya 0,5 mm. Elle yapıştırırken değebilir.

| Kod nerede okunur (80) | Sayı |
|---|---|
| Kapaklar açılınca | 31 |
| Gövde panelleri sökülünce | 16 |
| Parça ya da modül çıkarılınca (panellerin iç yüzü burada) | 33 |

**Zor okunanlar:** M05 (ön modül), M10 (sağ yüzgeç) ve K29 (`F_E5`) ancak 45° yandan görünüyor. K53, K54 ve K55 (motor kabloları) ESC yanında elektronik katının altında kalıyordu; kare kodları motor ucuna alındı.

**41,4 × 17 mm etikete yer olmayan 21 parça:**

- **5’i yalnız kare kod alır (17 × 17 mm):** M06 burun paneli, M09 ve M10 yüzgeç modülleri, M24 ve M25 ön tampon köşeleri. Hepsi modele yapıştırıldı.
- **16’sı etiketsiz:** E04 arka bölge, E05 burun, E06 şarj portu, E17 ön kamera, E18 park kamerası; M03 iskelet, M07 ve M08 yan modüller, M11 ve M12 yüzgeç takımları, M13 arka modül, M23 ön tampon ortası, M26, M27 ve M28 kuyruk, M36 şarj kapağı.
- E05 tek başına bakılınca M06 ile aynı yere sığar; yer tektir, panele verildi. M03 için bulunan tek yer acil durdurma düğmesinin üstüydü; düğmeye etiket yapışmaz (`estop_` aramadan çıkarıldı).
- M06 burun panelinin iç yüzünde durur. Burun kartının yerleşimi çizilmediği için kart çizilince yer yeniden ölçülmeli.
- Yerleştirici etiketsizlere her koşuda yeniden bakar; yer açıldıysa `listede YERSIZ ama … sığıyor` yazar.

**Belgeyle çelişen ya da dikkat isteyenler:**

- `J_BAT` ve `J_ESC` iki ayrı 12 AWG teldir. Teller modelde 6 mm aralıklı, ikisinin birlikte çevresi 26,1 mm. Sarma payı 23,9’dan 27,1 mm’ye çıkarıldı (`etiket/uret.py` → `TEL_ARA`); etiket artık ikisini birden sarıyor. Teller montajda daha açık durursa önce yan yana sık.
- Belge fişten 2–3 cm der; kare kodlu 17 etiket 3,4–8,8 cm’ye kaydı, çünkü yakını dolu ya da sıcak. En uzağı `U1` (8,8 cm). 15 etiket ise 2 cm’den yakın.
- Kare kodu b ucunda olanlar: `X3L`, `M_A`, `M_B`, `M_C`.
- Pi soğutucusunun üstünde kablo etiketi kalmadı. ESC’ye az taşanlar: `J_STEER` (%16) ve `J_ESCS` (%12, önce iki ucu da üstündeydi).
- Başka parçanın üstünü örtenler: `X5` → `U1` fişi (%17), `X4L` ve `X4R` b → birer yüzgeç vidası (%16). `F_P4` sağ hava girişinin üstünden geçer.
- Hiçbir etiket komşu parçanın içinden geçmiyor (önce 8, sonra 2, sonra 1). `R_L4`’ün klipsi ≈ 7 mm kaydı, boşalan 3,3–5,4 cm aralığı etikete ayrıldı (`src/kablolar.py` → `ETIKET_BOS`); klipsler arası en uzun boşluk 4,6 cm. Etiket artık kapaklar açıkken değil, arka modül çıkarılınca okunur. `K_GPS` etiketinin teması, ana kart çizilen yerlere geçince kalkmıştı.
- E01 ve E16’nın önünden M17 etiketi geçiyor, ikisi de yine okunuyor. Söküm kolu 64° kalkarken hiçbir etikete değmiyor (`tools/sokum_test.py`, `montaj_gercek.blend` ile).
- Kart etiketlerinin hiçbiri kartın kendisine sığmadı; hepsi yanındaki taşıyıcıda ya da panelde. Yanlış karta ait sanılabilir: E07 ve E08 (yan kartlar) elektronik katında duruyor.
- Kablo 6 cm’den kısaysa belgeye göre yalnız a ucu etiketlidir (10 kablo).

**Dış görünüm:** `dis_kapali.jpg` ve `dis_arka.jpg`. Gövde belgedeki gibi mat siyah PETG. 0,2 mm katman izi ve toz varsayımdır; yüzey işlemi (zımpara, astar) belgelerde karara bağlanmamış.

## Web için hafif sürüm

3D sayfanın modeli budur (24 Aralık 2026’dan beri). Kartların az üçgenli ağı kalır, üstüne gerçekçi kartın dik görseli kaplanır (`src/gercek/hafif.py`). Yakın çizim ağı 1,33 milyon üçgendir, web’e konmaz.

| Dosya (`assets/model/`) | Boy | Ne zaman iner |
|---|---|---|
| `zifyr_v3.glb` | 2,95 MB | Sayfa açılırken |
| `zifyr_v3_etiket.glb` | 0,35 MB | “İç düzen”de **Etiketler** düğmesine basılınca |

**Sınır:** ana model en çok 3 MB (3.000.000 bayt). `tools/web_model.py` → `SINIR`; aşılırsa üretim durur. `etiket/test_etiket.py` de bakar.

Yenileme sırası:

1. Kart görünümü değiştiyse: `BL -b out/montaj_gercek.blend -P src/gercek/hafif.py -- cek`
2. Etiket sayfası ya da yeri değiştiyse: `BL -b out/montaj_gercek.blend -P src/gercek/hafif.py -- etiket`
3. Her zaman: `tools/web_model.sh` (önce `hafif_jpg.py` görsellerden dosya yolunu siler; Pillow ister)

Boyu denemek için (yalnız `out/deneme_web`): `BL -b out/montaj.blend -P src/gercek/hafif.py -- dene`.

Etiket ağı yapıştığı parçanın yerel çerçevesindedir; sayfa onu adı `ana` özelliğinde yazan parçaya takar. Parça adı değişirse 2. adım yeniden koşulmalı.

## Bilinen küçük temaslar

`tools/gercek_zarf_test.py` 4 küçük temas yazar; hepsi 1 mm’nin altındadır:

- `R_HALKA` ucu port kartına giriyor (lehim ucu).
- İki yüzgeç fişi (0,3 mm) ve şarj halkası (0,2 mm) karşı parçaya değiyor.

Çizilen ana kartta `X6` fişi F_X3L, D5 ve Q5’e, `K_GPS` kablosu F9 ve F_PKM’ye değiyor. Çözüm kartta: [`ana-kart-sema.md`](../../elektrik/ana-kart-sema.md), 7. bölüm.

`montaj_test.py` yeni ağla koşulursa fazladan 4 yol uyarısı (en çok 1,3 mm) ve 11 aralık uyarısı (en çok 1,0 mm) verir: gerçek fişlerin ağzı boştur, eski kutular doluydu. Bu yüzden testler `out/montaj.blend` ile koşulur, `montaj_gercek.blend` yalnız çizim içindir.
