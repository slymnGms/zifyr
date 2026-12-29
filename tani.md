# Zifyr Tanı

Üçüncü ürün: tablette bakılan tanılama ekranı. Ortada döndürülebilen 3B araç durur, her ölçüm aracın üstünde, ölçüldüğü yerde yazar. Aynı sayfa üç yerde açılır: aracın kendisinde (`/tani`), iPad uygulamasında ve araçsız web sürümünde. Araç henüz yapılmadı: her şey **benzetimde** denendi.

## Açmak

- **Araçta ya da benzetimde:** `http://araç-adresi:kapı/tani`. Bakım ekranındaki Kontrol listesinde de “Zifyr Tanı” satırı vardır.
- **Araçsız, bilgisayarda:** `cd pi && python3 tools/tani_site.py --ac 8400`, sonra `http://localhost:8400`. İçindeki örnek kayıt benzetimde çekildi, ekranda böyle yazar.
- **iPad:** `tani/uygulama/ios/ZifyrTani.xcodeproj`. 0.1 (1) 2026-12-27’de TestFlight’a yüklendi, yalnız iç grupta.

## Üç görünüm

| Görünüm | Ne gösterir |
|---|---|
| Canlı | Araçtan saniyede 10 kare. Bağlantı koparsa son değerler solar, yeniden bağlanır |
| Kayıt | Kara kutudaki bir kayıt (`kara-kutu.md`) ya da örnek kayıt. Zaman çizgisinde geri sarılır, 3B araç o andaki hâlini gösterir. Çizginin gövdesi hız izidir, üçgenler olaylardır |
| Karşılaştır | Ölçülen değer ile beklenen yan yana. Olağan payı aşan fark işaretlenir |

**Karşılaştır’da beklenen iki yerden gelir.** Hız, dönme, ivme ve akım için aynı gaz ve direksiyonla çalışan araç modeli (`tani-model.js`, `simulasyon/ikiz.py` ile aynı hesap). Park uzaklığı ve kart sıcaklığı için benzetim dünyasındaki doğru değer (`simulasyon/tani_gercek.py`); gerçek araçta bu kaynak yoktur, o satırlar boş kalır. Paylar tahmindir (T), araç sürülünce ayarlanacak.

## Katmanlar

On iki katman tek tek açılır: park sensörleri, zemin sensörleri, kameralar, teker ve direksiyon, ivme ve dönme, pil ve akım, sıcaklık, CAN hattı, bağlantı, işlemci, ışıklar, arızalar. Bir parçaya dokununca yanda kartı ve soketi, anlık değeri, olağan aralığı, son bir dakikası, arıza kodları ve çözüm adımları açılır. Parçaların listesi, soketleri ve sınırları `pi/static/tani-parca.js` içindedir; arıza metni `ariza-cozum.json`’dan gelir, ikinci kez yazılmaz.

- **Ölçüm yoksa sayı yoktur.** “Veri yok”, “takılı değil”, “ölçülmüyor” ayrı ayrı yazar.
- Ölçülmeyenler: 5 V hatlarının gerilimi, direksiyonun gerçek açısı (gösterilen, servoya verilen komuttur), CAN kaybı yalnız CAN katmanı açıkken sayılır.
- **Kameralar** katmanında ön, park ve iki yan kameranın görüntüsü yan yana durur. Akış açılmaz: her kameradan saniyede bir kare istenir, bir kameraya dokununca yalnız o, saniyede iki (`/tani/kamera/<on|arka|sol|sag>.jpg`). Birkaç ekran aynı anda bakarsa aynı kareyi paylaşır. Yan kamera yalnız bakılırken çalışır; benzetimde dünya onu yalnız kare istendiğinde çizer. Görüntü aynadaki gibi çevrilmez. Kayıtta ve araçsız sürümde görüntü yoktur; laptoptaki Tanı sekmesi araçsız sürümdür. Gizlilik açıkken kare verilmez.
- Işık katmanı araca o an gönderilen gerçek renkleri çizer.
- Açık katmanın kabloları parlar, ötekiler koyu kalır. Akım ve CAN çizgisi modeldeki kablonun gerçek yolunu izler (`tools/kablo_orta.py` → `zifyr_v3.json`, `kablo`); kartın içinde çizgi yoktur, yalnız akan noktalar geçer. Hangi katmanda hangi kablo olduğu `tani-parca.js`, `KABLO` tablosundadır.

## Salt okunur

- `/ws/tani` yalnız iki şey dinler: `stop` ve hangi CAN karelerinin gösterileceği. Gaz, kilit, ayar, kip komutu burada yoktur.
- **STOP** yalnız motoru durdurur, Kapat değildir. Hem açık bağlantıdan hem ayrı istekle (`/api/dur`) gider; bağlantı kopuk görünse de denenir. Kilidi bu ekran açamaz.
- Yalnız araç sahibine açıktır, misafir göremez. Aynı anda en çok 4 ekran bağlanır.
- CAN dinleyicisi Pi’nin zaten gördüğü karelerin kopyasını alır, hatta hiçbir şey yazmaz; katman kapanınca iz bırakmadan çıkar. Radyo anahtarını taşıyan karenin içeriği hiç gösterilmez. Konum bu ekrana gönderilmez.

## iPad uygulaması

Araç bulma, bağlanma ve eşleşme ana Zifyr uygulamasının Swift kodudur, kopyalanmaz. Üst çubuk ve STOP yereldir: sayfa takılsa da çalışır. 3B ekran web sayfasının kendisidir (WKWebView): iki ayrı 3B görünüm yazılsaydı biri hep geride kalırdı. Araç yokken aynı sayfa paketten açılır; `tani_site.py` her derlemede yeniden yazar. Uygulama sürüş kanalını (`/ws`) hiç açmaz (`Arac.saltOkur`), o an süren ekrana karışmaz.

Derleme: `cd tani/uygulama/ios && xcodegen generate`, sonra Xcode.

## Örnek kaydı yenilemek

`python3 simulasyon/tani_kayit.py` (yaklaşık bir dakika, aiohttp ister). Benzetimdeki araç dar yolda gider, F2 sensörünün teli kopar, duvarın önünde durur, geri çekilir, tel düzelir. Sonuç `pi/static/tani-demo.json`.

## Dosyalar

| Dosya | İş |
|---|---|
| `pi/tani.py` | `/tani`, `/ws/tani`, `/tani/kamera/…`, CAN çözümü |
| `pi/static/tani.js`, `tani-veri.js` | Ekran; canlı akış, kara kutu ve örnek kaydı aynı kareye çevirir |
| `pi/static/uc/model/tani.glb` | Hafif araç modeli: `tools/tani_model.sh` asıl modelden üretir (dokusuz, gövde ve şasi birer ağ). `tools/ariza_model.sh` de çağırır |
| `pi/static/tani-sahne.js` | 3B araç, koniler, akım ve CAN akışı, etiketler (üst üste binmez; telefonda park sensörleri ön, sağ, arka, sol diye toplanır, dokununca açılır) |
| `pi/tools/tani_site.py` | Araçsız sürüm |
| `pi/tests/test_tani_etiket.py` (etiket yerleşimi, gerçek Chrome’da), `pi/tests/test_tani_urun.py`, `tani/uygulama/test_tani_ios.py`, `simulasyon/tests/test_tani_urun.py` | Testler |

## Bekleyenler

- Gerçek donanımda hiçbir ölçüm denenmedi; sınırlar ve paylar benzetime göre.
- Siteye yayımlama, Apple hesabında açma ve TestFlight ayrı karardır.
