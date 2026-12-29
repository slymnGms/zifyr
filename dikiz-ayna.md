# Dikiz aynası ve arkadan gelen

Kamera ekranında arka görüntü üst kenara gömülü bir aynada durur: yüzen kutu değildir, üst kenardan iner, alt köşeleri kesiktir, görüntü yatay çevrilidir. Direksiyonu kırınca dönülen yana büyür, düzelince küçülür. Arkadan yaklaşan bir şey varsa çevresine ince çerçeve çizilir, altında yönü, türü ve ölçüldüyse uzaklığı yazar.

**Yalnız bilgi verir.** Gazı, freni ve asistanı değiştirmez. Uyarının çıkmaması arkanın boş olduğu anlamına gelmez.

## Kullanım

- **Ayar:** sürüş ayarı → Ekran → Dikiz aynası: **Kapalı**, **Açık** (hep küçük), **Dönüşte büyür** (varsayılan). Her telefon kendi seçimini saklar. Unity penceresinde **M**.
- **Aynaya dokun:** iki kamera yer değiştirir; aynada bu kez ön görüntü olur ve o çevrilmez.
- **Geri viteste** ayna büyümez, büyük görüntü zaten arkadır. Park ekranında ayna ve bildirim çıkmaz.
- **Kapalı** seçilince bildirim de çıkmaz.
- Arka kamera takılı değilse ayar da ayna da görünmez. Yan kameralar takılıysa ayarın adı **Aynalar** olur, üçünü birden yönetir.

| Bildirim | Anlamı |
|---|---|
| ok ‹ ⌄ › | solda, tam arkada, sağda |
| araç, kişi, bisiklet, hayvan simgesi | tanınan tür |
| ünlemli baklava | bir şey var, ne olduğu bilinmiyor |
| “Hızlı”, kırmızı zemin | hızla yaklaşıyor |
| 0,6 m | arka park sensörünün ölçtüğü uzaklık; sensör görmüyorsa yazılmaz |
| +1 | başka yaklaşan da var |

## Büyüme kuralı

Direksiyon %35’i 0,12 sn geçince büyür, %20’nin altına inince küçülür, en az 0,7 sn büyük kalır: sınırda oynayan direksiyon aynayı titretmez. Geçiş 0,24 sn sürer; “Hareketi azalt” açıksa anında olur. En çok 1,6 kat büyür, geri düğmesini ve pil yazısını örtmez. Kameranın eğimi ne olursa olsun ufuk aynanın %42’sinde durur.

**Yeri kimseye verilmez.** Telefonda dik ve yan tutuşta üst ortada, en üst kenara gömülüdür (iPhone’da güvenli alanın hemen altında). O satırda yalnız geri düğmesi ve pil durur; görünüm düğmesi aşağıdaki sessiz sıradadır.

Aynı kural üç yerdedir, `simulasyon/tests/test_ayna_kurali.py` eş olduklarını denetler: `pi/static/surus-ayna.js`, `AynaKurali.swift`, `Ayna.cs`.

## Yan aynalar

İki yan kamera takılırsa ekranın sol ve sağ kenarına gömülü iki ayna daha olur. Üçü de yatay çevrilidir.

- **Düz giderken ikisinin de yarısı görünür:** camın iç yarısı ekranda, dış yarısı kenarın dışındadır.
- **Direksiyonu kırdıkça dönülen yandaki kayıp açılır ve büyür,** düzeldikçe geri çekilir. Açılma %8 direksiyonda başlar, %70’te biter; arada sıçrama yoktur. Telefonda en çok 1,25, tablette ve geniş pencerede (yüksekliği 460 birim ve üstü) 1,6 kat olur. Öteki yan yarım kalır.
- **Gerçek sürüş kipinde** sinyal verilen yanın aynası dönmeden önce tam açılır ([`gercek-surus.md`](gercek-surus.md)).
- **Geri viteste kapanırlar**, arka görüntü büyükken ve park ekranında da (web paneli ve iPhone). Açık kalmaları denendi, kullanıcı geride aynaya gerek görmedi (28 Aralık 2026).
- **Ortadaki hiç büyümez:** göz tek yere bakar. O yanın kamerası yoksa ya da bozuksa ortadaki eskisi gibi büyür.
- Yatayda ve dikeyde STOP, gaz, direksiyon, sürüş modu ve görünüm düğmesi açıkta kalır (`pi/tests/test_ayna.py` dört kumanda düzeninde ölçer).
- **Yandan yaklaşan** düz giderken de o aynayı tam açar, kendi aynasında çerçevelenir; bildirimi o aynanın altında çıkar. Aynı şey hem ortada hem yanda görünüyorsa bir kez söylenir.
- Yan aynaya dokunulmaz: kenardan kaydırırken yanlışlıkla basılmasın.
- **Kapalı** üçünü de kaldırır; **Açık** dönüşte aynayı tam açar ama büyütmez.

### Donanım

| | Seçim | Neden |
|---|---|---|
| Kamera | 2 × küçük USB kamera, yatayda ≈ 100°, MJPEG çıkışlı. Seçilen: InnoMaker [U20CAM-1080P](https://www.inno-maker.com/product/u20cam-1080p/), 32 × 32 mm (18,69 USD, alınmadı) | Dört kamera da aynı soketi ve aynı kabloyu kullanır |
| Bağlantı | [Kamera modülü](kamera-modulu.md): sol `K_SOL`, sağ `K_SAG`, kilitli 4 uçlu fiş | Modülün besleme kartı 5 V’u kendi üretir; Pi’nin 1,6 A USB sınırına takılmaz |
| Akış | 480 × 270, saniyede 15 kare, yalnız bakan varken | İkisi birden saniyede 3,9 milyon piksel; tek 640 × 480 × 30 kameranın %42’si |
| Wi-Fi | ikisi açıkken ≈ 3 Mbit/sn (kare 13 KB, ölçüldü) | Aynalar sürüş boyunca ekranda olduğu için ikisi de sürekli yayındadır |
| İşlemci | kare başına kodlama 0,16 ms, çözme 0,13 ms: **bu Mac’te ölçüldü** | Pi 5’te donanım JPEG kodlayıcısı yok; Pi’deki yük ölçülmedi, %8 tahmin |
| Güç | ≈ 1,7 W ikisi (T) | Modülün besleme kartından; kamera başına 0,5 A’e göre hesaplandı |

Kameralar yayına ilk bakan gelince açılır, son bakandan 10 sn sonra kapanır. İleri sürüş ekranında ikisi de yayındadır; geri viteste ya da başka ekrana geçince 3 sn sonra kapanır. Wi-Fi ve işlemci yükü bu yüzden eskisinden yüksektir, gerçek Pi’de ölçülecek. Kare kara kutuya yazılmaz; gizlilik açıksa hiç okunmaz.

### Kablo

28 Aralık 2026’da şerit kablolar kalktı. Her yan kamera tek, yuvarlak, 3 mm’lik USB kablosuyla kamera modülünün kartlarına gider: solda 24, sağda 19,5 cm (modelden). Kablo her yöne bükülür, iki ucunda kilitli fiş vardır, yolda klipslerle tutulur.

Dört kameranın modülde ayrı USB hattı olması beklenir; görüntüler Pi’ye tek ağ kablosundan gelir. Hatların gerçekten ayrı olduğu ve dördünün birlikte açıldığı **denenmedi**: kart ısmarlanmadan önce masada bakılacak ([deneme](kamera-modulu.md#masada-denenecekler)). Yedek [kamera kartına](elektrik/kamera-karti-sema.md) dönülürse arka, sağ ve sol aynı USB hattını paylaşır; hat yetmezse araç iki aynayı 6 saniye arayla sırayla açar.

**İlk deneme:** servo ve motor çalışırken (tekerler havada) 30 dakika yayın alınır; kopan kare, `dmesg` ve GPS sinyali kameralar açıkken ve kapalıyken karşılaştırılır.

### Yer ve görüş

Kamera 28 Aralık 2026’da gövdenin içine alındı. Mercek solungacın üstünde: aracın ortasından 13,5 cm yana, yerden 8,9 cm yukarıda, aksların ortasından 4,8 cm öne; düz arkadan 64° dışa, 8° aşağı bakar (`pi/yan_kamera.py` → `yer`). Mercek panelden yaklaşık 4,5 mm öndedir; eskiden 23 mm dışarıdaydı. Çevresindeki alçak kaplama en çok 7 mm yüksektir ve öne doğru panele sıfırlanır.

Yuva M-YAN taşıyıcısıyla tek baskıdır ve üst rayın ön parçasının yerini tutar. Kamera ile kapağı tezgâhta içeriden iki M2 ile takılır, yan panel sonra üstüne gelir. Panelde ve kaplamada elektrik yoktur. **Bedeli:** kamerayı değiştirmek için önce yan paneli, sonra yan taşıyıcıyı sökmek gerekir. Yan modül kartı yuvaya yer açmak için 12 mm arkaya kaydı. Modeli `blender/v3/src/yan_kamera.py` çizer.

| | Hesap |
|---|---|
| Görünen | aracın yanından arka-yana, yatayda 102°; düz arkaya göre 13°’den başlar (eskiden 4°) |
| Yerde görünen en yakın yer | mercekten ≈ 10 cm dışarısı |
| Ortadaki aynayla arada kalan kör yer | kuyruk köşesinin arkasında ≈ 40 cm uzunluğunda, en geniş yeri ≈ 19 cm olan üçgen (tahmin). Mercek içeri alınınca yaklaşık yarı yarıya büyüdü: arka çamurluk 11–12°’ye kadar görüşü zaten kesiyor |
| Görünmeyen | tekerler, ön tekerin hizasının önü ve tekerin dibi |

**Aynada bir şey görünmemesi yanın boş olduğu anlamına gelmez.** Kör üçgende arka köşe park sensörleri ölçmeye devam eder.

### Yan aynada tanıma

NanoDet’in başarısı yan kamera için kabaca ölçüldü: ön kameranın 166 benzetim karesi 102°’nin küçülttüğü boya ve 480 × 270’e indirildi, araçtaki eşikle (0,45) çalıştırıldı. Yan kameranın kendi karesi ve gerçek görüntü değildir.

| | Gündüz | Gece |
|---|---|---|
| kişi | 24’te 12 | 20’de 3 |
| araç | 14’te 4 | 20’de 0 |
| bisiklet | 6’da 3 | 6’da 3 |
| hayvan | 12’de 5 | 12’de 1 |
| yanlış çerçeve | 92 karede 9 | 74 karede 6 |

**Tanıma zayıf, gece neredeyse yok. Çerçeve çıkmaması kimse yok demek değildir.** Asıl uyarı kaynağı park sensörleri ve araçtaki AprilTag’dir. Eşik gevşetilmedi.

### Açmak

Kameralar takılınca `pi/araclar/zifyr.json` ya da yerel ayarda `"opsiyon": {"yan_kamera": true}`. İki kamera [kamera modülüne](kamera-modulu.md) `K_SOL` ve `K_SAG` ile takılır, Pi’de `"camera": "ag"` yazılır. Hangisinin hangisi olduğu takıldığı yuvadan bulunur. Yer, çözünürlük ve yuva `"yan_kamera": {…}` ile değişir. `python3 zifyr.py --check` iki kamerayı da yazar. Fiyatlar: [eksik-donanim.md](eksik-donanim.md#yan-aynaların-kameraları). Bütün kameraların ortak bütçesi ve önde çift kamera kararı: [on-cift-kamera.md](on-cift-kamera.md).

### FPV kaputu takılıysa

`"opsiyon": {"fpv_kaput": true}` yapılınca CAM/DISP 1’deki kamera FPV kaputunun koltuk kamerasıdır (`pi/fpv_kamera.py`, [fpv.md](fpv.md)). Yan aynalar USB olduğu için ikisi de çalışmayı sürdürür. Araç bu kamerayı ekranlara ancak görüntü 2 saniye aksamadan akınca ve araç dururken tanıtır. Görüntü 1,5 saniye kesilirse tanıtımı geri alır, koltuk ön kameraya döner. Donan görüntüde gaz bundan önce kesilir. Yer ve çözünürlük `"fpv_kamera": {…}` ile değişir. Yapay görüntüyle denemek için `zifyr.py --sim --sim-kamera`; Unity dünyasında bu kamera yoktur.

## Arkadan geleni kim görür

Kararı araç verir (`pi/arka_goz.py`), ekranlar yalnız çizer. Kaynaklar birlikte çalışır:

1. **İşaret:** üstünde AprilTag taşıyan araç, her hızda.
2. **Hareket:** yalnız araç dururken; tür “bir şey” kalır.
3. **Arka ve yan park sensörleri:** 1,5 m içinde uzaklık ve yaklaşma. Yandakiler yalnız yan ayna takılıysa söyler; kendi hızının %60’ından yavaş yaklaşan şey duvar sayılır. Tek başına da uyarır. Aracın kendi dönüşü, geri gidişi ve yanından geçtiği duvar sayılmaz.
4. **Tanıma modeli:** isteğe bağlı sinir ağı; araç, kişi, bisiklet ve hayvanı ayırır. Model dosyası araca kurulmadıysa işaretsiz bir aracı hareket hâlinde yalnız sensörler, 1,5 m’den fark eder.

Yaklaşma, kutunun saniyede %10’dan çok büyümesi ve 0,35 sn sürmesidir. Tanıma ön kamerayla ortaktır: karelerin yarısı önün, yarısı aynalarındır. Yan kameralar da varsa aynaların payı sırayla kullanılır; toplam artmaz, dönerken yalnız ortadaki ve o yan bakılır. Kare tanıması ayrı süreçte, saniyede en çok 8 kez ve yalnız bir sürüş ekranı bağlıyken çalışır; çökerse sürüş etkilenmez. Gizlilik açıksa kare hiç okunmaz.

### Model

Tanıma ön kamerayla ortaktır: model dosyası, ayar ve paylaşım kuralı [`nesne-tanima.md`](nesne-tanima.md). Aynada top gösterilmez. Hazır model gerçek araba fotoğraflarıyla eğitildi: 1:8 aracı ne kadar tanıyacağı denenmeden bilinmez.

iPhone’un Vision çerçevesi kişi ve hayvan bulur, araç için hazır kutu vermez; web’de de yoktur. Bu yüzden tanıma araçtadır, bütün ekranlar aynı sonucu görür.

## Telemetri

`arkaGoz`: `{"n":[{"no":1,"tur":"arac","yer":"sol","ayna":"arka","k":[x,y,w,h],"yak":true,"hizli":false,"d":1.2}],"model":false}`. `k` aynada göründüğü gibi, 0…1; yalnız sensör gördüyse `null`. `ayna` hangi aynada göründüğüdür: `arka`, `sol`, `sag`. `d` metre ya da `null`. Tanıma çalışmıyorsa `neden` yazar.

## Benzetim

Unity’de arka kamera öbür araçların kutusunu köprüden yollar (`simulasyon/kopru-iletisi.md` → `arka`), kimin yaklaştığına yine araç yazılımı karar verir. Duvarın arkasında kalan araç yollanmaz. Telefonun ve sayfanın demosunda arkadan gelen bir araç vardır. Benzetimde Zifyr’de yan kameralar takılı sayılır (`calistir.py --yan-kamerasiz` kapatır).

## Denenmeyen

Hiçbiri gerçek araçta denenmedi. Arka, sol ve sağ kameranın aynı USB hattını paylaşması ve gövdenin görüntüye girmesi de denenmedi. Pi 5’teki işlemci yükü, gerçek kamerada hareket eşiği ve sensörün araca dönen yankısı tahmindir.
