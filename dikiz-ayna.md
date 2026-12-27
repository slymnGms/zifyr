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
- **Ortadaki hiç büyümez:** göz tek yere bakar. O yanın kamerası yoksa ya da bozuksa ortadaki eskisi gibi büyür.
- Yatayda ve dikeyde STOP, gaz, direksiyon, sürüş modu ve görünüm düğmesi açıkta kalır (`pi/tests/test_ayna.py` dört kumanda düzeninde ölçer).
- **Yandan yaklaşan** düz giderken de o aynayı tam açar, kendi aynasında çerçevelenir; bildirimi o aynanın altında çıkar. Aynı şey hem ortada hem yanda görünüyorsa bir kez söylenir.
- Yan aynaya dokunulmaz: kenardan kaydırırken yanlışlıkla basılmasın.
- **Kapalı** üçünü de kaldırır; **Açık** dönüşte aynayı tam açar ama büyütmez.

### Donanım

| | Seçim | Neden |
|---|---|---|
| Kamera | 2 × Raspberry Pi Camera Module 3 Wide, 102° × 67°, 25 × 24 × 12,4 mm ([belge](https://www.raspberrypi.com/documentation/accessories/camera.html)) | Pi 5’in sürücüsü hazır, küçük, düz görüntü |
| Bağlantı | Pi’nin iki kamera girişi: sol CAM/DISP 0, sağ CAM/DISP 1 | Boş USB yuvası en çok bir tane, iki kamera sığmaz; USB’nin toplam sınırı 1,6 A |
| Akış | 480 × 270, saniyede 15 kare, yalnız bakan varken | İkisi birden saniyede 3,9 milyon piksel; tek 640 × 480 × 30 kameranın %42’si |
| Wi-Fi | ikisi açıkken ≈ 3 Mbit/sn (kare 13 KB, ölçüldü) | Aynalar sürüş boyunca ekranda olduğu için ikisi de sürekli yayındadır |
| İşlemci | kare başına kodlama 0,16 ms, çözme 0,13 ms: **bu Mac’te ölçüldü** | Pi 5’te donanım JPEG kodlayıcısı yok; Pi’deki yük ölçülmedi, %8 tahmin |
| Güç | ≈ 1,7 W ikisi (T) | Pi’nin 4 A hattından; üretici akım yazmıyor |

Kameralar yayına ilk bakan gelince açılır, son bakandan 10 sn sonra kapanır. İleri sürüş ekranında ikisi de yayındadır; geri viteste ya da başka ekrana geçince 3 sn sonra kapanır. Wi-Fi ve işlemci yükü bu yüzden eskisinden yüksektir, gerçek Pi’de ölçülecek. Kare kara kutuya yazılmaz; gizlilik açıksa hiç okunmaz.

### Kablo

Modeldeki geniş beyaz bant bir çizim hatası değil, kablonun kendisidir: 16 mm eninde, 0,3 mm kalınlığında yassı şerit. Yana bükülmez, yalnız katlanır; yol yön değiştirince katlanır. 27 Aralık 2026’da yol yeniden çizildi: iki şerit de kendi yanından gider, ortadan geçmez. Yol solda 32,5, sağda 34,4 cm; kablo 50 cm, artan kısım Pi’nin yanındaki tepside akordeon gibi katlı durur. Her yanda dört düz katlama, boruda bir klips, Pi yanında bir tepsi var. Şeridin temas yüzünün katlamalardan sonra doğru yana baktığı tahmindir, gerçek kabloyla bakılmalı.

| Seçenek | Yandan geçen kablo | Karar |
|---|---|---|
| **Kısa yollu iki yassı şerit** | yan başına 1, yassı | **Seçilen.** Ek kart yok, sürücüsü hazır |
| [Kamera–HDMI uzatıcı](https://core-electronics.com.au/arducam-csi-to-hdmi-cable-extension-module.html) | yan başına 1, yuvarlak, her yöne bükülür | **Yedek:** şerit kopar ya da parazit yaparsa. İki uçta 27,6 × 25 mm kart ister, yuvaya sığdığı denenmedi |
| USB kamera ve çoklayıcı | yan başına 1, ince | Pi’nin 1,6 A USB sınırını paylaşır; 102° gören küçük model bulunamadı |
| Kamera çoklayıcı kart | yine 2 şerit | [Aynı anda tek kamera](https://docs.arducam.com/Raspberry-Pi-Camera/Multi-Camera-CamArray/Multi-Camera-CamArray/) akar; iki ayna birden görünmez |
| Yanda ayrı küçük kart, Wi-Fi | güç kablosu yine gerekir | Yanda ısı ve ikinci yazılım |

**Merkezi görüntü kartı kabloyu azaltmaz.** Compute Module 5, AI HAT+, OAK, Jetson ya da RK3588: görüntü yine yandan ortaya kabloyla gelir. Bu kartlar yalnız tanıma gücü ekler. Pi 5 nesne tanımada yetişemezse ilk aday AI HAT+’tır ([≈ 4.100 TL](https://www.robotistan.com/raspberry-pi-ai-kiti)); kamera girişlerini kullanmaz ama 40 pinli başlığa oturur, orada bizim kart şeridimiz var.

**Yerleşim kuralı:** iki şerit de kendi yanındaki borunun yanından, yatık gider; ortadan çapraz geçmez. Yön, 45° düz katla değiştirilir, burulmaz. İki uçta fişe yakın birer tutucu. Söküm kamera ucundan; Pi ucu takılı kalır. GPS anteninden ve motor fazlarından uzak.

**İlk deneme:** tek kamera, tek kablo. Kablo araçtaki gibi katlanır, servo ve motor çalışırken (tekerler havada) 30 dakika yayın alınır; kopan kare, `dmesg` ve GPS sinyali kabloluyken ve kablosuzken karşılaştırılır.

### Yer ve görüş

Mercek solungacın üstünde: aracın ortasından 14,0 cm yana, yerden 9,8 cm yukarıda, aksların ortasından 6,6 cm öne; düz arkadan 55° dışa, 12° aşağı bakar (`pi/yan_kamera.py` → `yer`). Yuva M-YAN taşıyıcısına vidalanır, gövdenin en dış çizgisini (16,2 cm) aşmaz. Gövde panelinde elektrik yoktur, yalnız pencere açılır. Kart kapağıyla birlikte iki M2 ile sıkılır. Birim tezgâhta kurulur; yan panel takıldıktan sonra dıştan raya vidalanır, pencerede kalan açıklığı ayrı basılan tıpa kapatır. Birimi sökmek için paneli sökmek gerekmez. Şerit kablonun yolu solda ≈ 30, sağda ≈ 25 cm; 50 cm’lik kablo alınır, fazlası katlanır. Modeli `blender/v3/src/yan_kamera.py` çizer.

| | Hesap |
|---|---|
| Görünen | aracın tam yanından arka-yana, yatayda 102° |
| Yerde görünen en yakın yer | mercekten 9–10 cm dışarısı |
| Ortadaki aynayla arada kalan kör yer | kuyruk köşesinin arkasında ≈ 27 cm uzunluğunda, en geniş yeri ≈ 15 cm olan üçgen |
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

Kameralar takılınca `pi/araclar/zifyr.json` ya da yerel ayarda `"opsiyon": {"yan_kamera": true}`. Yer, çözünürlük ve giriş `"yan_kamera": {…}` ile değişir. `python3 zifyr.py --check` iki kamerayı da yazar. Ön kamera da CSI’ya taşınamaz, girişler dolar. Fiyatlar: [eksik-donanim.md](eksik-donanim.md#yan-aynaların-kameraları). Bütün kameraların ortak bütçesi ve önde çift kamera kararı: [on-cift-kamera.md](on-cift-kamera.md).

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

Hiçbiri gerçek araçta denenmedi. Yan kameralar için iki CSI kameranın aynı anda açılması, 50 cm kablo ve gövdenin görüntüye girmesi de denenmedi. Pi 5’teki işlemci yükü, gerçek kamerada hareket eşiği ve sensörün araca dönen yankısı tahmindir.
