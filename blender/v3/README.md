# Zifyr v3 — Blender modeli (1:8 hazır şasi)

1:8 GT sınıfı 4WD şaftlı hazır şasi (Hobao Hyper GTS-e sınıfı: dingil 329 mm, iz 265 mm, lastik 100 × 43 mm) üstüne
ölçeklenmiş v2 gövdesi, ferah elektronik katı, hareketli eklentiler ve 3D sayfası ve kontrol için rig.
Birim cm; burun −Y, sol +X, Z yukarı. v2 klasörüne dokunmaz (yalnız karşılaştırma renderi için salt okunur bağlar).

## Çalıştırma

    /Applications/Blender.app/Contents/MacOS/Blender -b -P build.py                      # hepsi
    /Applications/Blender.app/Contents/MacOS/Blender -b -P build.py -- --only govde      # yalnız bu modül + montaj
    /Applications/Blender.app/Contents/MacOS/Blender -b -P build.py -- --views on34,ek_acik
    /Applications/Blender.app/Contents/MacOS/Blender -b -P build.py -- --no-render
    /Applications/Blender.app/Contents/MacOS/Blender -b out/montaj.blend -P tools/sozlesme_test.py

Her modül `out/<modül>.blend` yazar (geçici dosya + `os.replace`). `out/montaj.blend` modülleri **kopyalar** (Append),
rig'i kurar ve tek başına taşınabilir: oyun sahneleri bu dosyadaki `zifyr` koleksiyonunu bağlar.
`out/` git'e girmez; `previews/` küçük JPEG önizlemelerdir.

`gercek.py` sonrası `tools/ana_dosya.py`, bütün parçaları `../zifyr.blend` dosyasında toplar ve dokuları gömer. Model değişince `SURUM` artırılır.

## Başka bir şasi

`BAT_SASI=buggy-1-8` ile derle: `sasiler/<ad>.json` içindeki ölçüler `ortak.KIT` üstüne yazılır, çıktı `out-<ad>/` klasörüne gider.
Seçilmezse varsayılan `hobao-gtse` kullanılır ve hiçbir şey değişmez. Yeni şasi = yeni bir JSON. Derledikten sonra
`tools/sozlesme_test.py` çalıştır; sonuçlar `sasiler/README.md` içinde.

## Dosyalar

| Dosya | İçerik |
|---|---|
| `src/ortak.py` | Bütün ölçüler: `KIT` (şasi, tek blok — gerçek kit ölçülünce yalnız burası değişir), gövde kesit tabloları, `MECH` (eklenti pivotları), pencereler, LED yarıkları |
| `src/sasi.py` | 1_Sasi: tava, diferansiyeller, salıncaklar, C taşıyıcı + mafsal, rotlar, amortisör (gövde/mil/yay ayrı), 4074 motor, ESC, 3S LiPo, direksiyon |
| `src/elektronik.py` | 2_Elektronik: kat (orta 230 × 193 mm + ön/arka dil), Pi 5, güç kartı (alttan XT30 + 4 sigorta), UBEC-A (10 A) / UBEC-B (15 A) / 6 V servo BEC — sigorta, düşürücü ve gövde kartı klemensi aynı x sütununda —, taşıyıcı kart (PCA9685 + amfi + USB hub; şasi fişleri alttan girer), gövde kartı (7 sıra, 14 dik fiş + 1 yedek), ön/arka sensör braketleri ve yan raylarda toplama kartları |
| `src/isiklar.py` | 4_Isiklar: opal difüzör, COB, taşıyıcılar; piksel hesabı → `out/led_pixels.json` |
| `src/govde.py` | 4_Govde: 21 parça kabuk (ışık bantları ayrım çizgisi; üç kaput, arka servis ve şarj kapağı ayrı parça) + astarlar, yüzgeçler, camlar; teker boşluğu tablosu |
| `src/iskelet.py` | 7_Iskelet: kablo kanalları + kapak + ray kartı, panel yaylı pim kontakları (`anchors.json` → `iskelet.kontaklar`), iç iskelet (2 karbon boru, 4 enine kiriş, 2 çember, eşik rayları, menteşe yanakları), burun paneli (düğme, OLED, USB-C), bölge kartları `zone_F/M/R` ve soketleri; `anchors.json → iskelet.arayuz` (alt taban ve havalandırma modülleri için bağlantı noktaları, boş hacimler, ısı kaynakları) |
| `src/eklentiler.py` | 6_Eklentiler: yüzgeç ve hava freni tahrikleri, burun kalkanı, burunda sabit IR tabancası, IR alıcılar, ToF; servo ve kart lehim uçları (`soketler`) |
| `src/demet.py` | Kablo demeti kitaplığı: fiş ölçüleri (`FIS`), `soket()`, köşe yuvarlama, `Engel` (geçiş + dikey/yanal boşluk sondası), `Demet` (kablo, fiş, klips, spiral, denetim) |
| `src/park.py` | 10_Park: 12 park sensörü (`park_<AD>`), yerleşim + kama, görüş konisi ve kapsama denetimi, ateşleme planı; `anchors.json` → `park`. Görseller `tools/park_render.py` |
| `src/ekler.py` | 11_Ekler: acil durdurma düğmesi ve braketi, takip etiketi yuvası, yumuşak ön tampon, burun dayaması; ölçüler `src/fiziki_olcu.py`. Şarj istasyonu `src/stand.py` araca girmez (yalnız onu üretmek: `tools/fiziki_stl.py -- --stand`; görseller `tools/istasyon_render.py`, `tools/canta_render.py`). STL + kapalılık denetimi `tools/fiziki_stl.py`, istasyon çakışması, kol yolu, devrilme `tools/stand_test.py`, çanta köpüğü `tools/kopuk_sablon.py`. Karar: `../../fiziki-ekler.md` |
| `src/yan_kamera.py` | 13_YanKamera: iki yan ayna kamerası (`yan_kamera_*`), yan taşıyıcıyla tek baskı yuvası (`yan_yuva_*`, `yan_kapak_*`), panele yapışan alçak kaplaması (`yan_kaplama_*`) ve kamera yuva ve fiş kartına giden kablosu (`kb_kat_K_SOL`, `kb_kat_K_SAG`). Yan paneldeki deliği `bosalt.py` açar. Kapatmak: `BAT_YAN_KAMERA=0`. Belge `../../dikiz-ayna.md` |
| `src/fpv.py` | 14_FPV: koltuk kameralı kaput modülü. **Kit:** yalnız `BAT_FPV=pi` ya da `takim` verilince üretilir, olağan modele girmez. Derleme ve denetim `tools/fpv_kit.sh`, görseller `tools/fpv_gorsel.py`. Belge `../../fpv.md` |
| `src/ek_klips.py` | MODUL taban kartı kablosunun dört klipsi. **Kit:** yalnız `BAT_OPSIYON` içinde `ek_modul` varsa üretilir, olağan modele girmez. Derleme ve denetim `tools/ek_modul_kit.sh`. |
| `src/kablolar.py` | 3_Kablolar: 37 kablo (2026-12-22, 2. tur; özet `anchors.json` → `kablolar.ozet`), üç söküm grubu (`kb_sasi_*`, `kb_kat_*`, `kb_govde_*`); denetim sonucu `out/anchors.json` → `kablolar.denetim` |
| `src/rig.py` | `BAT_Kontrol`, sürücüler, `pt_*` noktaları, `LED_chain*` / `LED_fin_*`, fiziksel değerler |
| `src/sahne.py` | montaj, GLB, renderlar, v2–v3 karşılaştırması |
| `src/onbellek.py`, `src/siralama.py` | kesim önbelleği ve yardımcı Blender'lar; modül sırası (`gercek.md`, Kesim önbelleği). Testi `tools/onbellek_test.py` |
| `tools/yuzgec_test.py` | yüzgeç mafsalı: 21 pozda aralıklar, kapalı katılar, kaide dilinin dayanımı (T). Servolu derlemede servo teli de. `Blender -b -P tools/yuzgec_test.py` (`BAT_OUT` okur) |
| `tools/kamera_gorus.py` | iki kameranın görüş alanını ışınla tarar: cam çerçevesi ya da başka parça görüntüye giriyor mu |
| `tools/sozlesme_test.py` | kontrol sözleşmesi testi (yapı, işaretler, her özellik uçlarda çarpışma, kapalıyken taşma, kablo demeti) |
| `src/yol_payi.py` | her derlemede, `bosalt`tan sonra: karbon boru yatakları ve takma yolu payları (elle yazılı `YOL` tablosu) gerçek etten kesilir; ikinci aşamada derz ağzında kalan kâğıt inceliğindeki çapaklar alınır (`KIRP` tablosu) |
| `tools/dayanim.py` | kaba dayanım: iskelet + kat levhası + ANA KART, 3B kiriş modeli, yük durumları (T). `Blender -b out/montaj.blend --python tools/dayanim.py` |
| `tools/havalandirma_hesap.py` | ısı bütçesi, fan çalışma noktası, akış payları kaydı (saf Python). Denetimi `python3 -B tools/hava_test.py` |
| `tools/hava_benzetim.py`, `.c` | kabin içi hava akışı ve yerel sıcaklık: modeli ızgaraya döker, perde denemelerini yan yana koşturur (T); clang ister |
| `src/on_bolme.py` | alt ön bölme (`havalandirma.md`, § 9) |
| `tools/bos_yer_test.py` | katın sağ şeridindeki boş modül yeri: kutu boş, sekiz delik modelde ve baskı dosyasında açık |
| `src/kit_yuva.py` | kit tanıma yuvası (11_Ekler içinde): `kit_yuva` baskı parçası, iki manyetik anahtar `kit_anahtar_A/B`, `kit_tel`; mıknatısın kit panelindeki yeri `anchors.json → ekler.kit`. Denetimi `Blender -b out/montaj.blend -P tools/kit_yuva_test.py` |
| `tools/dayanik_test.py` | dayanıklılık denetimi: ısı somunu çevresinde et (≥ 1,2 mm), kapak derzinin payı, motora ve ESC'ye yakın PETG, levha altına taşan eyer, burun dayamasının aralıkları. `Blender -b out/montaj.blend -P tools/dayanik_test.py` |
| `tools/somun_et.py` | ısı somunu delik ölçüleri (`SOMUN`) ve çevresindeki etin ölçümü; `baski.py` ve `dayanik_test.py` buradan okur |
| `tools/kutle.py` | ağırlık ve ağırlık merkezi; satın alınan parçaların ağırlık tablosu (T) |
| `tools/baski.py` | basılacak parçaları mm ölçekli STL olarak `zifyr/baski/` altına döker, `zifyr/baski.md` tablolarını yeniler |
| `tools/montaj_adimlari.sh` | montaj kılavuzu görselleri: `previews/montaj/adim_XX.jpg` (beyaz zemin, çizgi çizim; ok ve numaraları `montaj_gorsel.py` çizer). Adımlar `assets/montaj.json`dan (`tools/montaj_kilavuz.py`). `out/` içine yazmaz. |

## Kontrol arayüzü

`blender/kontrol-sozlesmesi.md` geçerlidir. Kök `BAT_Kontrol`: zeminde, iki aksın ortasında, burun −Y.
Hareket eden her parça gerçek menteşe/mil konumundaki bir Empty çiftine (`rig_*_taban` + `rig_*`) bağlıdır; sürücüler
Blender'ın basit ifade alt kümesindedir (betik çalıştırma izni gerekmez).

## Kablo demeti

Kurallar (`kablo-demeti.md` + v3 ekleri): her uç bir sokete eksenel takılan gerçek ölçülü fiştir; her modül
soketlerini `demet.soket()` ile `anchors.json → <modül>.soketler` altına yazar, fişi `Demet.kablo` çizer. Denetim
(`Demet.denetle`): kablo–parça geçişi, kablo–kablo, kablo–yabancı fiş, fiş ekseni/çarpışması, **bükülme yarıçapı ≥ 5 × çap**
ve **fiş arkası düz kuyruk ≥ 1,5 cm**. Hepsi hata sayılır; `kablolar.py` sonunda toplam 0 olmalı.

Düzen kuralı: kablolar yalnız araç eksenlerine paralel doğrularda gider (raylar + kısa dik inişler). Denetim bunu da
ölçer (`denetim.duzen`, hata sayılmaz, rapora yazılır): `capraz_cm` = eksenden ≥ 15° sapan parça uzunluğu, `egik_cm` =
≥ 3° sapan, `ray_disi_cm` = tanımlı ray koridorlarının dışındaki uzunluk. Kat ve gövde grubunda çapraz 0 olmalı; kalan
çapraz yalnız şasideki kalın güç / motor uçlarının ve sensör demetinin tek S-geçişleridir (yükseklik farkı 2 × bükülme
yarıçapından küçük olduğu için dik adım atılamıyor).

| Grup | Kablo | Nereye takılır | Sökerken |
|---|---|---|---|
| `govde` | 4 LED zinciri (L1–L4) + 2 yüzgeç beslemesi (FL, FR: 5 V + GND + veri) + LiDAR + 7 eklenti (E1–E7) + yüzgeç içi 2 esnek demet (DL, DR) | gövde kartına **üstten dik** 14 fiş, servis kapağından (güverte paneli `body_deck`) | kapak kalkar, 14 fiş yukarı çekilir, sonra gövde kalkar |
| `kat` | sigorta → UBEC-A / UBEC-B / servo BEC → gövde kartı, Pi USB-C, USB'ler, I2C, hoparlör, yan raylar | kat üstündeki kartlar arasında | katla birlikte kalkar, hiçbiri sökülmez |
| `sasi` | pil → XT60 → anahtar → dağıtım → ESC, 3 motor fazı, ön/arka sensör braketi, servo, ESC sinyali, hall | taşıyıcı kartın 7 fişi katın **sağ kenar sütununda** alttan girer (`EDGE_X` −9,95; K1–K7); XT30 + INA fişi **güç kulesinde** (`klips_sasi_kule`) | 7 fiş sağ yandan aşağı çekilir; kule fişleri kat kalkarken kendiliğinden ayrılır |

LED gücü üç ayrı hat (en kötü durum 60 mA/px, her hat ≤ % 80): UBEC-A 5 V / 10 A → ön + kaput zinciri 126 px = 7,56 A
(% 76); UBEC-B 5 V / 15 A (soğutuculu) → yan + arka zinciri 162 px = 9,72 A (% 65); Pi ayrı 5 V / 5 A düşürücüde.
Sigortalar pil tarafında, 3S en düşük gerilimdeki (9,9 V, verim 0,88) giriş akımına göre: Pi 2,9 A → 5 A, UBEC-A 4,4 A
→ 7,5 A, UBEC-B 5,6 A → 10 A, servo BEC 5,5 A → 7,5 A.

Yollar: şaside sol yan koruma üstü güç + motor, sağ yan koruma üstü sinyal. Katta üç güç hattı baştan sona tek doğru
(sigorta = düşürücü = gövde kartı klemensi aynı x'te). Gövde kabloları: fişin üstünde dik kuyruk → kartın üstünde enine
köprü → iniş → tavana askılı iki kablo merdiveni (sol / sağ, |x| 6,7–9,3) → hedefte dik iniş. Kartta her sırada bir
yana en çok bir kablo var ve dış şerit öne yakın sıranındır; hiçbir kablo başkasının enine kolunu kesmez.

Yüzgeç LED'leri (zincir sırası değişmedi: sol solungaç → etek → sabit ön kısım 6 px → bıçak 14 px → sağ bıçak → …):
FL / FR gövde kartından kuyruk boşluğuna iner, yüzgeç kaidesinin altındaki delikten kaide kanalına girer ve bıçak
burnunun içindeki kök pedine lehimlenir (2 × 22 AWG besleme + 26 AWG veri, gevşek bükümlü; bükülme kuralı tel çapına
uygulanır). Pedden çıkan esnek demet (DL / DR, 4 × 28 AWG) bıçakla döner; menteşe eksenine 2,4 mm uzaklıkta geçtiği
için 7° dönüşte kök ucu 0,4 mm oynar. Sol bıçağın ucundan dönen veri teli FL ile gövde kartına gelir, tamponlanıp FR
ile sağ bıçağın ucuna gider. Şerit parçaları arasındaki kısa köprü telleri (ör. etek sonu → yüzgeç ön ucu) kabuk iç
yüzeyine yapışık şerit montajının parçasıdır, demete dahil değildir.

### Montaj arayüzleri ve erişim denetimi

Gövde üstten inerken hiçbir fiş körlemesine takılmaz; üç arayüz bunu sağlar:

- **Servis kapağı:** güverte paneli `body_deck` (15,5 × 11,8 cm, gövde kartının tam üstü) komşu parçaların flanşına
  pim + mıknatısla oturur ve tek başına kalkar. Kendi flanşı yoktur; taşıyan şeritler kaputta ve iki arka omuzdadır
  (arka kiriş hava freni menteşesini de taşır). Kablo merdiveni askıları ve klipsler `SOKULUR` yüzeylere
  (`body_deck`, `body_airbrake`) tutunmaz.
- **Kenar sütunu:** taşıyıcı kartın 7 alt soketi katın sağ kenarından 1,55 cm içeride tek sütunda (`CARRIER_BOTTOM`,
  `EDGE_X`); kat vidalandıktan sonra sağ yandan görerek takılır. Her şasi kablosu yan koruma üstündeki yoldan
  (`LANE_S/U/V`) kendi soketinin s'inde enine kolla kenara çıkar; kollar birbirini kesmez.
- **Güç kulesi** (`klips_sasi_kule`): dağıtım kartının üstünde, XT30 ve JST-XH fişini yakasında tutan baskı kule; iki
  konik kılavuz pim kattaki deliklere girer. Kat inerken iki fiş kendiliğinden oturur (`KILAVUZLU`).

`kablolar.montaj_denetimi()` her takılır fiş için çekme yönünü, 30 cm'lik ışın + Ø 15 mm parmak koridoruyla erişimi,
üstten / yandan görünürlüğü ve komşu boşluğunu ölçer; sonuç `anchors.json → kablolar.montaj` (sınıf: kolay / orta /
zor / kor / kilavuzlu). `BAT_KAPAKSIZ=1` servis kapağı yokmuş gibi ölçer (karşılaştırma için). Fiş nesneleri uç
başınadır: `fis_<grup>_<KOD>_<A|B>` (montaj animasyonu ve kılavuz görselleri tek tek hareket ettirir).

Deneme build'i `out/` klasörüne dokunmadan: `BAT_OUT=<klasör> BAT_PREVIEW=<klasör> Blender -b -P build.py …`
(sözleşme testi de `BAT_OUT` okur).

Olağan kurulum [Pi şeritlidir](../../elektrik/pi-seridi-sema.md) (`netlist.json` → `yapilar.pi_seridi.acik`). `BAT_YAPI=eski`: ayrı 5 V modülü ve üç Pi kablosu (`K_PI`, `K_USBC`, `K_USB`); `BAT_OUT` ile birlikte kullan.

**Boş `out/` ile iki kez derle** (`katalog/model.sh 2`): park sensörü yerleri önceki turdan okunur. `--only` ile çok kez üst üste derlemek yüzgeç yatağı ve yan panel gibi kesilmiş parçaları az az değiştirir; teslimden önce hepsini derle.

Görünümler: `11_kablo_demeti`, `12_sokum` (gövde / kat / şasi ayrılmış), `13_fis_yakin`, `19_yuzgec_derz` (yüzgeç birleşimi yakın plan: sol park, sağ sürüş pozu).

## İç iskelet, kapaklar, bölge kartları (2026-12-21)

Karar ve gerekçe: [`../../kapaklar.md`](../../kapaklar.md) (baştaki “Karar”), kablolar: [`../../kablo-demeti.md`](../../kablo-demeti.md) (“Bölgesel mimari”), rig: [`../kontrol-sozlesmesi.md`](../kontrol-sozlesmesi.md) (son bölüm).
**Bu dosyanın yukarıdaki “Kablo demeti” bölümündeki gövde kartı, 14 fiş, UBEC-A/B ve servo BEC anlatımı eski düzendir**; geçerli olan şudur:

- Gövde ↔ şasi: kablo yok, tek kör geçme fiş (B0, `backbone_board` ↔ `zone_M`). Gövde içi 19 kısa kablo üç bölge kartına; kat içi 11 kablo (P7 omurga beslemesi, C0 CAN).
- Yeni `BAT_Kontrol` özellikleri: `hood_nose`, `hood_mid`, `hood_deck`, `rear_service`, `charge_flap` (0..1). Eksenler `ortak.lid_axis()`, açılar `ortak.MECH`.
- `tools/sozlesme_test.py` kapakları tek tek ve birlikte, kablolar dahil çarpışmaya karşı dener.
- Yeni görünümler: `20_iskelet`, `21_servis_v`, `22_burun_kaputu`, `23_arka_servis_sarj`, `24_govde_parcalari`, `25_bolge_mimarisi`, `28_derz_on_yakin`, `29_derz_arka_yakin`.
- Ağırlık tahmini: iskelet + bölge kartları 0,19 kg.

## 3. tur (2026-12-22): modüller, tutucular, kablolar

- Sözleşme: `../../mimari-tur3.md` (kararlar ve bilinen kusurlar dosyanın sonunda).
- `build.py` modüllerden sonra `baglanti_yaz()` çalıştırır: `out/anchors.json → baglanti` ve `moduller.json` (modüller, üyeler, tutucular, fişler, kablolar). Her düğüm tam bir modüldedir; kayıtsız parça tabandan başlayan zincire en yakın takılı parçadan bağlanır ve aralığı `aralik_mm` olarak yazılır.
- Vida kaydında `nokta` = baş oturma yüzü, `arayuz` = iki parçanın birleştiği nokta, `eksen` = takma yönü.
- Kablo düğümleri `kb_<modül>_<ad>`, fişler `fis_<modül>_<ad>_<A|B>`, klipsler `klips_<modül>_<n>`, saha kablosu bekleme yerleri `park_klips_<ad>_<A|B>`.
- Görseller: `Blender -b out/montaj.blend -P tools/tur3_render.py -- previews` → `previews/40_…48_*.jpg`.
- Testler: `tools/sozlesme_test.py`, `tools/alt_taban_test.py`, `tools/montaj_test.py` (önce `python3 ../../tools/montaj_kilavuz.py`).
