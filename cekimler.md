# Çekimler

Aracın kamerasıyla ve ışığıyla yapılan işler. Hepsi yalnız **benzetimde** ve yapay görüntüyle denendi; araç daha yapılmadı. Panelde **Daha fazla → Fotoğraf → Çekimler** altındadır, 3D kameralar sürüş tekrarındadır.

| Özellik | Ne yapar |
|---|---|
| Az önceki anı sakla | Son saniyeleri geriye doğru video yapar |
| Parkta zaman atlama | Duran araç 5, 15 ya da 60 saniyede bir kare çeker |
| Yola göre hızlandırılmış video | Her 10 cm yolda bir kare; araç durunca video da durur |
| Işıkla yazı | Yan ışıklar uzun pozlu fotoğrafta havaya yazı ya da desen çizer |
| 3D tekrarda kameralar | Pist kenarı, tekerlek yanı ve tepe görünüşü kendi değişir, video olarak iner |
| Bahçe günlüğü | Aynı saksıyı haftalarca aynı yerden çeker, iki günü yan yana gösterir |
| Altı bakış | Araba ve kanepe altına bakar: far, büyütme, yerdeki ölçek, notlu fotoğraf |
| Kameraları kapatma | Tek dokunuşla iki kamera da görmez, hiçbir şey kaydedilmez |
| Sürüş videosu | Ön kameranın her karesini yazar, saniyede 30 kareye kadar |
| Kendiliğinden çekim | Atlama, hız rekoru ve en iyi turda fotoğraf ile klip; takip ederken video |
| Çekim hareketi | Geri çekilme, yaklaşma, sola ve sağa yay; araç giderken çeker |
| Evcil hayvan bakış turu | Yavaşça döner, dur kalk bakar, kıpırdayanı uzaktan fotoğraflar |
| Paylaşmaya hazırlama | Hız ve g yazısı ekler, istenen yeri kapatır |
| Bilgisayarda sabitleme | Titremeyi hareket sensörüyle alır ([program/video_duzelt.md](program/video_duzelt.md)) |

## Ortak kurallar
- Aracı yalnız **çekim hareketi** ve **bakış turu** yürütür, o da düğme basılı tutulurken. Öbürleri hareket komutu vermez. Işıkla yazı ve altı bakış yalnız hız tavanını **düşürür**. STOP her zaman üstündür.
- Kare toplama belleğe yazar; disk işi ayrı iş parçacığındadır, sürüş döngüsü beklemez. Video yalnız araç dururken yapılır.
- Video için araçta `ffmpeg` gerekir. Yoksa kareler saklanır ve ekranda söylenir.
- Araç dışarı veri göndermez.

Yer sınırı `pi/config.json` → `cekim` ile değişir; varsayılanlar `pi/cekim.py` → `VARSAYILAN` içindedir: videolar en çok 1500 MB, diskte hep 1000 MB boş yer. Yer bitince önce silinmiş, sonra en eski çekim gider; “sakla” denen çekim gitmez.

## Parkta zaman atlama
En çok 3 saat sürer. Pil %35 ve altındayken başlamaz, bu düzeye inince biter.

## Işıkla yazı
Karanlıkta telefonu sabitle, uzun pozlama aç ve aracı önünden geçir. En çok 14 harf. Araç yaklaşık 1,3 km/sa (0,35 m/sn) hızda tutulur; yazı yere sabittir, hız değişse de bozulmaz. Fren, sinyal, dörtlü ve arıza ışıkları önceliklidir.

## Bahçe günlüğü
1. `isaretler/bahce-31.pdf` … `bahce-42.pdf` sayfalarından her saksıya bir tane bas; işaretin siyah kenarı 8 cm’dir.
2. **Günlüğü aç**, aracı işaretin karşısında 3 saniye durdur. İlk fotoğrafın yeri akılda kalır.
3. Sonraki günler ekrandaki tarife göre aynı yere gel ve dur, fotoğrafı araç çeker. “Aynı yer” payı ileri 7 cm, yana 5 cm, 8 derecedir.

Her saksı için günde bir fotoğraf tutulur. En çok 400 MB; yer bitince aradaki sık günler silinir, ilk ve son gün kalır. Aracı komşunun bahçesi görüntüye girmeyecek yönde durdur.

Denemek için: `python3 zifyr.py --sim --isaret-sahne bahce` (`--sim-kamera` verme, o görüntü bunun yerine geçer).

## Altı bakış
**Yalnız tekerlekleri yerde duran arabanın altına gir. Krikodaki arabanın altına sürme.** Araç 16 cm yüksektir, en az 17 cm boşluk gerekir.

Far yanar, hız yaklaşık 1,4 km/sa (0,4 m/sn) ile sınırlanır. Kapatınca far eski hâline döner; 10 dakika kıpırdamazsa kendi kapanır. Notlu fotoğraf telefona iner, araçta saklanmaz.

Ölçek kameranın yüksekliği ve eğiminden **yaklaşık** hesaplanır ve yalnız düz yerdeki şeyler için geçerlidir.

## Kameraları kapatma
Kamera ekranındaki üstü çizili kamera düğmesi ya da **Çekimler → Kameralar**. Kapalıyken her ekranın üstünde “Kameralar kapalı” yazar, oradan açılır. Araçta ön ve arkada ortası karanlık iki mor nokta çifti yanar.

- Canlı görüntü, video, fotoğraf, nöbet, kara kutu görüntüsü, işaret tanıma ve takip birlikte durur. Süren çekim o ana kadarıyla biter, bellekte dönen kareler silinir.
- Seçim kalıcıdır. Araç yeniden açılınca kapalı kalır; kayıt okunamazsa kapalı başlar.
- Yalnız araç sahibi değiştirir. **Eski çekimler silinmez**, sahibi izlemeyi sürdürür.
- Kapatma yazılımdadır, kameranın elektriği kesilmez: kameranın **kendi ışığı yanık kalabilir**.

Kod [`pi/gizlilik.py`](pi/gizlilik.py): kameraya bakan her modül bu perdenin arkasındadır.

## Sürüş videosu
ZIFYR adlı USB bellek takılıysa oraya, `zifyr-video` klasörüne yazılır (en çok 8000 MB); yoksa SD karta. Kameranın sıkıştırdığı kare olduğu gibi yazılır, Pi yeniden sıkıştırmaz.

- Bellek yavaşlarsa kare atlanır ve ekranda sayısı yazar. Sürüş beklemez.
- Kayıt ışığı (ortada iki kırmızı nokta) yanmıyorsa başlamaz. En çok 20 dakika sürer, 10 dakika kıpırdamazsa biter.
- Kamera ters takılıysa kareyi çevirmek gerekir, o zaman akıcı yazma kullanılamaz; önizleme hızında yazılır.
- Yanına `.olcum` dosyası yazılır: karelerin anı, hareket sensörü ve hız. Yazı ve sabitleme bundan yapılır.

**Paylaşmaya hazırlama** telefonda olur, araçtaki video değişmez. Görünmesini istemediğin yere dokun ya da çerçeve çiz. Kutu yüz aramaz ve hareket edeni izlemez. Hazırlama videonun kendi süresi kadar sürer, ekran açık kalmalıdır.

## Kendiliğinden çekim
İkisi de kapalı gelir, **Çekimler → Kendiliğinden çekim** ile açılır. Yeni hareket yetkisi vermezler.

- **Güzel anları yakala:** atlama, yeni en yüksek hız, yeni en iyi tur. Bir fotoğraf ve 8 saniyelik klip saklanır, ekranda yazar, sürüş özetinde listelenir. Bir sürüşte en çok 12.
- **Takip ederken çek:** Beni takip et açılınca video başlar, takip bitince biter. Elle başlattığın videoya dokunmaz.

## Çekim hareketi
**Çekimler → Çekim hareketi.** Hareketi seç, düğmeyi **basılı tut**. Araç yavaşça gider, video kendiliğinden başlar. Parmağın kalkınca, ekran kapanınca ya da bağlantı kopunca durur.

| Hareket | Araç ne yapar |
|---|---|
| Geri çekil | 2 m geri. Düşme algılama açık ve arka park sensörü ölçüyor olmalı |
| Yaklaş | En çok 2,5 m ileri, öndeki şeye 60 cm kala biter |
| Sola yay, sağa yay | Çeyrek daire; yanda da boş yer ister |

Hız, Garaj sınırının üstüne çıkmaz. Pedala ya da kola dokunursan sürüş sana geçer. STOP her zaman üstündür.

## Evcil hayvan bakış turu
Araç yavaşça döner, en çok 9 kez durup bakar. Dururken görüntüde bir yer değişirse fotoğraf çeker ve biter. Hiç geri gitmez; 80 cm’den yakına bir şey gelirse durur. Düğme basılı tutulur.

- **Hayvanı tanımaz, kıpırtıyı görür.** İnsan, perde ya da gölge de fotoğraf çektirir. **Uyuyan hayvanı bulamaz.**
- Karanlıkta çalışmaz. Eşikler tahmindir, evde ölçülmedi.

## Denenmeyenler
**Panelde gözle denenmedi**
- Altı bakışın son hâli. İlk denemede “Görüntü bekleniyor” yazısı görüntüyü örtüyordu; düzeltildi, sonucu ekranda görülmedi. Bu yüzden canlı görüntü, ölçek çubuğu ve işaret de görülmedi.
- Altı bakışta fotoğrafı telefona kaydetme ve hız sınırıyla sürüş
- Bütün çekim ekranlarının İngilizcesi, yatay ekranı ve açık teması
- ffmpeg yokken görünen ekran ve sürüş ekranındaki Sakla düğmesi

**Test**
- Bütün pi takımı bu dalda bir arada çalıştırılmadı; yalnız ilgili testler çalıştırıldı.
- `yaris/tests/test_dil.py` bu dalda üç hata verir: “zemin tutuşu ölçümü” (iki sınama) ve “Yavaşlat”. İkisi de dalın çıktığı kayıtta vardı; birleştirince yeniden çalıştır.

**Gerçek araçta ölçülecek**
- USB kameranın gerçekten saniyede 30 kare verip vermediği, USB belleğin yazma hızı ve Pi’nin yükü
- Kare anı ile hareket sensörü anı arasındaki kayma ve sabitlemenin gerçek sarsıntıdaki sonucu
- Çekim hareketlerinin yolu, durma uzaklığı ve yayın yarıçapı
- Atlama eşiği, bakış turunun kıpırtı eşiği ve gerçek bir hayvanla davranışı
- Mor gizlilik ışığının gündüz görünüp görünmediği
- Duran aracı yavaşça kaldıran gaz (`isik_yazi.KALKIS`, şimdi %8, tahmin)
- Işıkla yazının gerçek hızda ve gerçek ışıklarla görünümü
- Kameranın yeri, eğimi ve görüş açısı (altı bakış ölçeği, bahçede “aynı yer”)
- Zaman atlamanın pil tüketimi
- Raspberry Pi’de video yapma süresi ve ısınma
