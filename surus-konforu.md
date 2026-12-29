# Sürüş konforu

Dokuz ek özellik: hız sabitleme, telefonu eğerek direksiyon, otomatik far, performans ölçümü, fotoğraf, kamerada yol çizgisi, dönüş sinyali, karşılama ışığı ve kumanda düzenleri. Hepsi **benzetimde** denendi. Araç henüz kurulmadığı için gerçek donanımda denenecekler en altta.

Ek parça gerekmez. Ayarlar `pi/config.json` içindeki `konfor` bölümüne yazılır; yalnız değişen sayı yazılır, varsayılanlar `pi/konfor.py` → `VARSAYILAN` içindedir.

| Özellik | Nerede | Kısayol |
|---|---|---|
| Hız sabitleme | Sürüş ve kamera görünümünde **Sabitle** | klavye `K`, oyun kolu `LB`; Gerçek sürüş açıkken sol çubuğa basmak |
| Fotoğraf | Kamera görünümünde beyaz altıgen | klavye `F` |
| Eğim, ölçüm, fotoğraf listesi | Sürüş görünümünde **Daha fazla** | |
| Otomatik far | Işıklar sayfasında Far satırındaki **Otomatik** | |
| Kumandaların yeri, karşılama ışığı | **Daha fazla → Ayarlar** | |
| Yol çizgisi, dönüş sinyali | Kendiliğinden çalışır, düğmesi yok | |

## 1. Hız sabitleme

Sürerken **Sabitle**’ye dokun, sonra parmağını gazdan kaldır. Düğmede hedef hız yazar (“Sabit 5,2”).

**Yalnız gaz verir, fren yapmaz.** Asistandan ve hız sınırlarından önce çalışır, yani ikisi de onu keser. Hiçbir sınırı yükseltmez.

Açılmak için teker hızı ölçülmeli, park sensörleri çalışmalı, asistan açık olmalı ve hız 3–12 km/sa arasında olmalı. Açılamazsa nedeni ekranda yazar. İlk deneme kipinde (`ilk_deneme`) açılmaz.

Şunlardan biri olunca hemen bırakır:

- fren ya da geri, gaza yeniden dokunmak, düğmeye basmak
- STOP, Kapat, servis modu, park modu, sürüş kilidi, pil koruması
- donanım arızası, ısı kilidi, güç kartı akım koruması, “önce gazı bırak” kuralı
- bağlantının kopması (0,5 sn), ekranın kapanması ya da sürüş ekranından çıkmak, başka bir kumandanın devreye girmesi
- asistanın araya girmesi (mesafe koruma açıksa yavaşlatması bırakmaz, freni bırakır: [`kendi-surus.md`](kendi-surus.md)), sensörlerin ya da teker ölçümünün susması
- direksiyonun 12°’yi, ya da yanal ivmenin 4 m/sn²’yi aşması
- hızın birden düşmesi (takılma, çarpma), hedefi belirgin aşması (yokuş aşağı) ya da hız sınırının hedefin altına inmesi

**Kendiliğinden geri açılmaz.** Bırakınca neden ekranda yazar.

## 2. Telefonu eğerek direksiyon

Varsayılan kapalı. **Daha fazla → Eğim** ile açılır, dokunmatik direksiyon her zaman kalır.

- Gaz parmakta kalır: parmak kalkınca gaz sıfırlanır.
- Dururken gaza basınca o anki tutuş “orta” sayılır. **Şimdi ortala** da aynı işi yapar.
- 3°’ye kadar tepki yok, 26°’de tam direksiyon. Eğim verisi 0,4 sn kesilirse direksiyon dokunmaya döner.

**`https` gerekir:** tarayıcılar hareket sensörünü yalnız güvenli sayfada açar. Pi’de `./install.sh --https` ile kurulur, adres `https://…:8443` olur; sertifika kendinden imzalı olduğu için telefon ilk açılışta uyarır. iPhone ayrıca izin sorar, soru düğmeye dokununca gelir.

## 3. Otomatik far

Ortam ışığı ön kameradan kestirilir: Pi kamerasında pozlama süresi ve kazançtan, USB kamerada görüntünün ortalama parlaklığından. USB ölçüsü daha kabadır, çünkü kamera karanlığı kendi pozlamasıyla dengeler.

- 1,5 sn karanlıkta yanar, 6 sn aydınlıkta söner; yandıysa en az 10 sn yanık kalır.
- Farın kendi ışığı ölçülür ve sönme eşiğine eklenir. Far yanlış sönmüşse eşik yükselir, bekleme iki katına çıkar. Böylece yanıp sönmez.
- Fara elle dokunmak otomatiği kapatır. Kamera yoksa **Otomatik** seçilemez, nedeni yazar.

**Eşikler tahmindir** (`konfor.far`), gerçek kamerayla ayarlanacak.

## 4. Performans ölçümü

**Daha fazla → Ölçüm:** 0–20 km/sa süresi, fren mesafesi (en az 7 km/sa’ten), en yüksek hız. Koşullar listede görünür: teker sensörü, hız sınırı, düz zemin (en çok 2°), araç duruyor, sürüşe hazır. Biri tutmuyorsa ölçüm başlamaz. Son 50 sonuç saklanır.

**Ölçüm aracı hızlandırmaz ve sınırı yükseltmez.** 20 km/sa’e bugünkü ayarla yalnız Spor (Hız 3) + Turbo + asistan kapalıyken çıkılır (sınır 20,2 km/sa). Hız ve fren değerleri araçta ölçülüp `olculdu` bölümüne yazılana kadar araç Hız 1 sınırında kalır, 0–20 ölçümü de başlamaz. Asistan kapalıyken araç engelde durmaz: yalnız boş ve geniş alanda dene.

**Belirsizlik.** Sensör tekerin bir turunda 2 darbe verir, yani 15,7 cm’de bir. Teker çapı payı da %3 sayılır. Sonuç en kötü durum payıyla yazılır. Benzetimde 0–20 sonucu **2,4 sn ± 1,4** çıktı. Pay büyük, çünkü 20 km/sa sınırın hemen altında ve araç oraya çok yavaş yaklaşıyor; daha kesin bir sayı bu sensörle dürüst olmaz.

**Patinaj sonucu olduğundan iyi gösterir.** Kalkışta teker boşa dönerse hız erken 20 görünür; frende teker kilitlenirse mesafe kısa görünür. Teker hızı ivmeölçerle karşılaştırılır, kuşku varsa “teker kaymış olabilir” yazar. Kuşkulu ya da zemini ölçülemeyen sonuç “en iyi” sayılmaz.

## 5. Fotoğraf

Tek dokunuşla ön kameradan çeker; sürüş çevrimi ve canlı görüntü beklemez.

- **Pi kamerası:** canlı akışın yanında ikinci, büyük bir akıştan çekilir. Kamera iki akışı veremezse canlı akışın çözünürlüğüne döner.
- **USB kamera:** çözünürlük canlı görüntününkiyle aynıdır (`--size`, varsayılan 640×480).
- **Konum yazılmaz:** dosyadaki EXIF ve öteki ek bilgiler silinir.
- Kota 300 fotoğraf ya da 500 MB, kartta en az 1 GB boş yer kalır. Dolunca eskiler silinmez, yeni çekim durur ve söyler.
- Listeden telefona indirilir ya da silinir; silme 30 sn içinde geri alınır. Fotoğraflar araçta `~/.local/share/zifyr/foto` içindedir.

## 6. Kamerada yol çizgisi

Kamera görüntüsünün üstünde, direksiyonun o anki açısıyla aracın süpüreceği şerit çizilir. İki çizgi gövdenin kenarlarıdır (±16,3 cm). Arka kamerada kırmızı ve beyaz, ön kamerada soluk beyazdır; ikisi de aynı hesabı kullanır, yani arka kamera alınmadan ön kamerayla denenebilir.

- Hızlanınca direksiyon kısılır ve çizgi de o kadar düzleşir. Kısma, gaz komutu ile ölçülen hızdan büyük olana bakar: gaz bırakılınca araç yavaşlayana dek direksiyon tam açılmaz (`steer_speed_reduction`, `steer_speed_kaynak`; eski hâl için `"gaz"`). Ekran, aracın o an uyguladığı oranı telemetriden (`steerScale`) alır.
- **Ölçüler araç profilinden (`araclar/zifyr.json`) gelir:** aks aralığı, gövde eni ve en büyük direksiyon açısı `geometry`, kameranın yeri `konfor.cizgi` bölümündedir. Yer 3D modelden alındı.
- Hızlanınca araç direksiyonu kısar, çizgi de aynı kadar düzleşir.
- **“Yol çizgisi yaklaşık”** yazısı, kamera araçta ölçülene kadar kalır. Yükseklik (`y`), uzaklık (`z`), aşağı eğim (`egim`) ve yatay görüş açısı (`fov`) ölçülüp yazılınca `konfor.cizgi.kalibre` true yapılır. Mercek bozulması düzeltilmez; kenarlarda sapma kalır.
- Kamera yoksa ya da görüntü kesilirse çizgi çıkmaz.
- Arka görüntü ekranda ayna gibidir: aracın sağındaki engel sağda görünür. Kamera görüntüyü kendisi aynalıyorsa `konfor.cizgi.arka.ayna` true yapılır.

Kalibrasyon denemesi: aracı düz bir çizgiye paralel koy, direksiyon ortadayken ekrandaki çizgi yerdekiyle çakışmalı.

## 7. Dönüş sinyali

Sıralı amber sinyal eskiden yalnız 4,3 km/sa’in altında ve direksiyon yarıdan çok çevriliyken yanıyordu; yani pratikte yalnız Hız 1’de. Artık **üç modda ve her hızda** aynı kuralla çalışır (`pi/isik_ek.py`):

- Direksiyon 8,4°’yi (tam açının %35’i) 0,15 sn geçince yanar, 4,8°’nin altında söner. Küçük düzeltmeler yakmaz, sınırda titremez, yanınca en az bir tam akış görünür.
- **Öncelik sırası:** acil fren çakışı, sonra sinyal ve stop. Fren yaparken stop ışığı iki yanda da tam parlak kalır; dönülen yandaki amber akış onun üstünden geçer.
- Araç kilitliyken ve ışıklar kapalıyken yanmaz. Tek bir bölgeyi kapatmak ya da renk efekti seçmek sinyali örtmez (ışık ayarındaki güvenlik önceliği açıkken; varsayılan açık).

**Elle sinyal isteğe bağlıdır.** Gerçek sürüş kipi açılınca sinyali sürücü verir, araç kendi yakmaz: [`gercek-surus.md`](gercek-surus.md). Varsayılan kapalıdır.

## 8. Karşılama ve uğurlama ışığı

Telefon bağlanınca ışık önden arkaya uyanıp söner, araç kapatılınca yavaşça söner: [`karakter-ve-defter.md`](karakter-ve-defter.md) § 2.

- Misafir bağlanınca çıkmaz.

**Aracı bul.** Ana ekrandaki düğme ön ve arka bandı üç kez tam parlak yakıp söndürür (1,15 sn; `pi/isik_ek.py` → `Bul`). Yalnız duran araçta çalışır, kilitliyken de yanar; fren ve sinyal ışıklarını örtmez, ışıklar kapalıysa yanmaz. Ses yok.

## 9. Kumandaların yeri

**Daha fazla → Ayarlar**’da dört düzen var; seçim o telefonda saklanır, dikeyde ve yatayda geçerlidir.

| Düzen | Gaz | Direksiyon |
|---|---|---|
| İki el (varsayılan) | solda | sağda |
| Solak | sağda | solda |
| Yalnız sağ el | tek kumandada, sağda | aynı kumandada |
| Yalnız sol el | tek kumandada, solda | aynı kumandada |

Tek kumandada yukarı ileri, aşağı geri, yana direksiyondur. Ortasında ölü bölge vardır: düz giderken direksiyon, dönerken gaz titremez. Parmak kalkınca ikisi de sıfırlanır. Eğerek direksiyon açıksa kumandadan yalnız gaz alınır.

**STOP her düzende ekranda kalır**, kumandanın hemen yanındadır ve üstüne hiçbir düğme binmez. Tek elde STOP’a basmak için başparmak kumandadan kalkar; bu gazı zaten keser.

Yatayda tek elle Far, Işıklar, Asistan ve Görünüm ekranın öteki yanında kalır. Tek elle sürüş için dikey tutuş daha rahattır.

## Benzetimde deneme

```bash
python3 pi/zifyr.py --sim --sim-kamera --no-gamepad
```

`--sim-kamera` yapay bir ön ve arka kamera açar, Pillow ister. Benzetimde aracın 2–3 m önünde sanal bir duvar vardır: asistan hız sabitlemeyi birkaç saniyede bıraktırır, bu doğrudur. Testler: `cd pi && python3 -m unittest tests.test_konfor`.

## Yalnız gerçek donanımla kapanacaklar

1. Hız sabitlemenin gaz ayarı (`kp`, `ki`, `pay_mps`): gerçek ESC, motor ve yokuşla.
2. Teker sensörünün düşük hızda (3 km/sa) düzeni ve gerçek teker çapı.
3. Oyun kolunun Bluetooth bağlantısı kopunca sabitlemenin ne kadar sonra bıraktığı.
4. Eğerek direksiyon: iPhone izni, `https` uyarısı, 3° / 26° ayarının eldeki hissi.
5. Otomatik farın eşikleri ve farın kendi ışığının payı.
6. İki akışlı kamera ayarı, fotoğraf anında Pi’nin yükü ve canlı görüntünün akıcılığı.
7. Patinaj ve kilitlenme uyarısının gerçek lastik ve zeminle doğruluğu; bir ölçümü şerit metre ve videoyla karşılaştır.
8. Yol çizgisi: kameraların gerçek yüksekliği, eğimi ve görüş açısı; arka kamera henüz alınmadı. Direksiyonun gerçek en büyük açısı 24° değilse çizgi de yanlış olur.
9. Dönüş sinyali ve karşılama ışığının gerçek LED’lerde gündüz ve gece görünürlüğü.
10. Tek el düzeninin eldeki hissi ve ölü bölgenin genişliği.
