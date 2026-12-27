# Zifyr: aracın beyni

> **Karar (24 Aralık 2026):** Zifyr bir araç değil, aracın beynidir. Kendi aracımız onun bütün özelliklerini gösteren tam donanımlı hâlidir. Aynı beyin hazır araçlara da takılır; hangi donanım varsa o özellikler açılır.
>
> Bu belge yeni fazın tasarımıdır. 1., 3. ve 4. adım ile 2. adımın web paneli yazıldı, benzetimde sınandı; hiçbiri gerçek araçta denenmedi. **(Ö)** öneri demektir.

“Hazır araç” burada uzaktan kumandalı model araçtır. Trafiğe çıkan gerçek araçlar kapsam dışıdır.

## Üç kural

1. **Tek yazılım.** Hazır araç için ayrı sürüm çıkmaz; fark, aracın profil dosyasındadır.
2. **Takılı olmayan parça arıza değildir.** İlgili özellik hiç görünmez. Profilde “takılı” yazan parça susarsa bu arızadır ve bugünkü güvenli duruş aynen çalışır.
3. **Eksik algı hızı düşürür.** Mesafe sensörü olmayan araçta otomatik fren yoktur ve gaz tavanı düşüktür. Kamera, sensörün yerine fren yaptırmaz.

## Paketler

Her paket bir öncekinin üstüne eklenir; ışık her aşamada seçilebilir.

| Paket | Takılan | Açılan |
|---|---|---|
| **Göz** | Pi 5, kamera, ayrı 5 V besleme | Canlı görüntü, video ve olay kaydı, işaret tanıma (yalnız ekranda uyarı). Araç kendi kumandasıyla sürülür, elektroniğine dokunulmaz |
| **Sürüş** | + bir ESP32 kartı (direksiyon ve motor sürücüsüne) | Telefon ve oyun koluyla sürüş, hız kipleri, STOP, bağlantı kopunca durma, sahip / misafir yetkisi. Gaz tavanı düşük |
| **Algı** | + ön mesafe sensörleri, teker hız sensörü; isteğe bağlı arka ve yan sensör, ivme ölçer, GPS, pil ölçümü | Otomatik fren, park yardımı, hız sabitleme, takip, konum, kalan süre. Her özellik kendi sensörüyle açılır |
| **Işık** (seçmeli) | Aracın kendi farı, stopu, sinyali ya da LED şerit | Far, fren, sinyal, dörtlü. Hangi ışık varsa yalnız o |
| **Tam** | Kendi aracımız | Üç kart, 12 sensör, 288 piksel, kitler, kaput ekranı, yüzgeçler |

## Hangi araca takılır

| Sınıf | Tanıma | Durum |
|---|---|---|
| A | Direksiyon servosu ve motor sürücüsü ayrı, üç telli fişli | **İlk hedef.** Alıcının yerine bizim kart girer |
| B | Alıcı ve motor sürücüsü tek kartta, servo beş telli | Yalnız Göz paketi. Sürüş için kartın değişmesi gerekir; sonraya |
| C | Tank gibi iki motorla dönen | `drive: "tank"` kodda var, bu yapıda denenmedi; sonraya |

**Remo 8085** A sınıfıysa ilk deneme aracı olabilir: gövdemiz ona uymaz ama beyin uyar. Fişlerinin ayrı olduğu doğrulanmadı; satıcıya sorulacak metin [alışveriş listesinde](alisveris-listesi.md) hazır. Bu yol, masa denemesinden sonraki sürüşü Hobao beklemeden mümkün kılar.

## Araç profili

Her araç için bir dosya: `pi/araclar/<ad>.json`. Bugünkü araç `zifyr.json`; yeni araç eklemek: [`pi/araclar/README.md`](pi/araclar/README.md).

| Bölüm | İçinde |
|---|---|
| Kimlik | ad, sınıf, ölçek |
| Ölçüler | aks aralığı, burun ve kuyruk payı, genişlik, en çok direksiyon açısı, teker çapı |
| Sürüş | servo orta noktası ve sınırları, yönler, motor sürücüsü türü, gaz tavanı |
| Donanım | hangi kart, kamera, sensör ve ışık takılı; kameranın yeri ve açısı |
| Pil | hücre sayısı, kapasite, ölçüm var mı |
| Ölçülenler | en yüksek hız, fren ivmesi, tarihleri. Boşsa temkinli değer kullanılır |

Özellikler gerekenini kendisi bildirir (örnek: otomatik fren = ön mesafe + teker hızı + ölçülmüş fren). Sunucu eldekiyle karşılaştırıp açık özellik listesini çıkarır (`pi/ozellik.py`, karşılama mesajında `arac`); web paneli ve telefon uygulaması 2. adımda yalnız bu listeyi çizecek.

## Bugün ne hazır, ne eksik

| Konu | Bugün | Yapılacak |
|---|---|---|
| Tek kartla, sensörsüz sürüş | Var: örnek profil `ornek-kamera` (gaz iki yönde %12, en çok %15, turbo yok). Yalnız benzetimde sınandı | Gerçek araçta deneme |
| Yalnız kamera (Göz) | Var: `drive: "yok"`, örnek `ornek-goz`; sürüş çıkışı hiç açılmaz | Gerçek araçta deneme |
| Sensörsüz normal kip | Takılı sensör susarsa kilit, profilde yoksa kilit ve kod yok ama tavan düşük | Hazır |
| Ölçüler | Sunucu profilin `geometry` bölümünü okuyor, panel karşılama mesajından alıyor. Tanıtım sayfasında ve bağlantı yokken Zifyr’in ölçüsü | Hazır |
| Eksik parça bildirimi | Kart, kamera, sensör, ışık ve pil ölçümü profilin `donanim` bölümünde; özellik listesi eksik parçayı adıyla söyler | Hazır |
| Işıklar | Tek kartlı araçta far, stop, iki sinyal ve geri lambası ayrı çıkışlardır, profilde hangisi yazılıysa o çıkar ([sade ışık çıkışı](pi/bolge/sade-isik.md)). Lamba ile mesafe sensörü tek kartta birlikte çalışmaz | Gerçek kartta ve lambayla deneme |
| Web paneli | Olmayan özelliğin düğmesi, sayfası, tuşu ve uyarısı çıkmıyor; ayrıntısı aşağıda | Gerçek araçta deneme; telefon uygulaması ayrı iş |
| Simülasyon | Sunucunun `--sim` kipi üç profille de açılıyor; Unity dünyası yalnız bizim araç | İkinci profil: tek kart, yalnız kamera |

## Web paneli olmayanı göstermez

- Panel, karşılama mesajındaki `arac.ozellik` listesini `pi/static/surus-ozellik.js` ile okur. Liste gelmezse (eski sunucu, tanıtım sayfası) her şey açık sayılır.
- Zifyr’in ekranı değişmedi. Öteki araçlar ve parçası eksik bir Zifyr, `pi/panel/sade_parca.py`’deki akış yerleşimini kullanır: kapalı parça çıkınca kalanlar kapanır, Zifyr’in resmi yerine aracın kendi kamerası durur.
- Yalnız kameralı araç bir izleme ekranıdır: START, kilit, gaz ve “Sürüş kilitli” yoktur; tek ana düğme deklanşördür. Ekrana bakan biri varken unutma koruması aracı kapatmaz.
- Engelleri görmeyen araçta gazın sınırı Araç sayfasında ve sürüş ekranında tek satırla yazar; pencere açılmaz.
- Takılı ama bozuk parça gizlenmez, arızasıyla görünür. Tanılama → Bu araç, açık özellikleri ve eksik her parçanın neyi açacağını söyler.
- Ekrana güvenilmez: kapalı özelliğin isteğini sunucu da geri çevirir (`ozellik.ISTEK`). STOP, bakım modu ve “kapat” istekleri her araçta geçer.
- Yeni özellik eklerken üç yer: `ozellik.GEREK`, isteği varsa `ozellik.ISTEK`, adı `surus-ozellik.js`.

## Güvenlik

- Sürüş paketinde ESP32 kartı ve **bağlantı kopunca nötr** pazarlık dışıdır: Pi doğrudan motora komut vermez.
- STOP, tek elle çekilen güç fişi ve tekerler havada üç durma sınaması her araçta yeniden yapılır ([`ilk-acilis.md`](ilk-acilis.md)).
- Kurulum bitmeden (direksiyon ortası, yön, durma sınaması) gaz açılmaz.
- Aracın kendi ışığı karta doğrudan bağlanmaz; gerilimi ve akımı ölçülür, sürücü katından geçer.
- (Ö) Aracın kendi kumandası yedek olarak kalabilir: bir anahtar denetimi anında ona verir. Ek devre ister, ilk sürümde yok.

## Sıra

| Adım | İş | Parça gerekir mi |
|---|---|---|
| 1 | Araç profili ve özellik listesi. Kendi aracımızın davranışı değişmez, bütün testler aynı kalır. **Yazıldı, yalnız benzetimde sınandı** | hayır |
| 2 | Web paneli ve telefon uygulaması listeye göre çizilir. **Yazıldı, yalnız benzetimde sınandı** | hayır |
| 3 | Simülasyona ikinci araç: tek kart, yalnız kamera; sonra aynı araca ön sensör. **Yazıldı; ön sensör ve teker hızı eklenince otomatik fren açıldı** | hayır |
| 4 | Kurulum sihirbazı: ölçü gir, direksiyonu ortala, yönü dene, durma sınaması. **Yazıldı, yalnız benzetimde sınandı** ([README](pi/araclar/README.md#araç-kurulumu-ekranı)) | hayır |
| 5 | Takma seti: kutu, kamera ayağı, kablolar ([takma](takma/README.md)), [sade ışık çıkışı](pi/bolge/sade-isik.md). **Çizildi ve yazıldı; basılmadı, karta yüklenmedi** | baskı, lamba devresi; küçük kutu için beyin kartı |
| 6 | Hazır bir araçta deneme: önce Göz, sonra Sürüş | araç + Sepet 1 |

Bitti sayılması için: aynı yazılım, yalnız profil değişerek iki farklı araçta (önce simülasyonda, sonra gerçekte) çalışır ve hiçbir ekranda olmayan bir parça görünmez.

## Kart

Kendi aracımızın ana kartı hazır araca uymaz: altındaki güç kartına oturur. Hazır araç için iki yol var:

| | İlk denemeler | Sonra |
|---|---|---|
| Donanım | hazır ESP32 modülü + hazır düşürücü | **[beyin kartı](elektrik/beyin-karti-sema.md)**: Pi’nin üstüne oturan tek kart |
| Kutu | 172 × 97 × 36 mm, içinde 2 kablo | 78 × 91 × 40 mm, içinde kablo yok (%53 küçük) |
| Durum | çizildi, basılmadı | devre ve kart çizildi (KiCad denetimi 0 hata), **üretilmedi, ölçülmedi** |

Beyin kartının yazılımı hazır: ESP32 Pi’nin pinlerine oturur, USB kablosu yoktur ([beyin kartı bağlantısı](pi/bolge/beyin-bagi.md)). Donanımda denenmedi. Kartı, USB’li setle ilk sürüşten sonra ısmarla: lamba, servo ve fiş seçimi orada kesinleşir. İki kutunun karşılaştırması: [takma seti](takma/README.md).

