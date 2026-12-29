# İşaretle sürüş

Duvara astığın basılı işareti araç kamerasıyla tanır. Karşısına kendi park eder, levhaya uyar ve odadaki yerini bilir.

Basılı işaretlerle altı özellik: işarete park, pist levhaları, odada konum, aracın gördüğü ekranı, kamera ayarı ve çıkış oku.
**Yalnız benzetimde ve yapay kamera görüntüsüyle denendi. Gerçek araçta hiç çalışmadı.** Aşağıdaki doğruluk sayıları benzetimden gelir, araçta ölçülmedi.

Ekran: kamera ekranındaki işaret düğmesi (**İşaretle sürüş**). Çıkış oku ve levha bilgisi sürüş ve kamera ekranında kendiliğinden görünür.
iPhone uygulamasında da aynı yerde, aynı adla: `IsaretleSurus.swift`. Kararı yine araç verir. iPhone ekranları benzetimdeki araca bağlanarak simülatörde denendi, **gerçek telefonda ve gerçek araçla denenmedi**. Araçsız demoda yalnız ne olduğu anlatılır.
İşaretlerin temeli ve takip: [`isaret-ve-takip.md`](isaret-ve-takip.md).

| Özellik | Kod | Aracı yürütür mü? |
|---|---|---|
| İşarete park | [`pi/yanas.py`](pi/yanas.py) | Evet, düğme basılıyken |
| Pist levhaları | [`pi/levha.py`](pi/levha.py) | Hayır, yalnız gazı kısar ve frenler |
| Odada konum | [`pi/oda.py`](pi/oda.py) | Hayır. Rota tekrarı ve yasak bölgeler bu konumu kullanır: [`kendi-surus.md`](kendi-surus.md) |
| Kamera ayarı | [`pi/kamera_ayar.py`](pi/kamera_ayar.py) | Hayır |
| Çıkış oku | [`pi/cikis_oku.py`](pi/cikis_oku.py) | Hayır |
| Aracın gördüğü | [`pi/otonom.py`](pi/otonom.py), [`pi/static/surus-otonom.js`](pi/static/surus-otonom.js) | Hayır |

Hepsini araca `pi/otonom.py` bağlar. Testler [`pi/tests/test_otonom.py`](pi/tests/test_otonom.py), iPhone ile anlaşması [`pi/tests/test_otonom_iphone.py`](pi/tests/test_otonom_iphone.py).

## Basılacak işaretler

`isaretler/` klasöründe PDF ve SVG. A4’e **%100 ölçekle**, mat kâğıda bas ve sayfadaki 100 mm çizgisini cetvelle ölç.

| No | Dosya | Siyah kare | Ne işe yarar |
|---|---|---|---|
| 2 | `park-2` | 10 cm | Park ve kamera ayarı. **Sayfanın alt kenarı yere değmeli**: işaretin ortası o zaman 10 cm yüksekte olur |
| 50 | `levha-50` | 16 cm | Dur |
| 51, 52 | `levha-51`, `levha-52` | 16 cm | En çok 3 ve 6 km/sa |
| 53 | `levha-53` | 16 cm | Levha sınırı biter |
| 60–71 | `oda-1…12` | 16 cm | Oda işaretleri |

## İşarete park

1. Park sayfasını duvara as, aracı 1–1,6 m uzağa, işarete dönük koy.
2. Uzaklığı seç: 35, 40, 60 ya da 80 cm. Asistan 25 cm’de kestiği için 35 cm’den azı seçilemez.
3. **Basılı tut, park et.** Yarım saniye sonra araç en çok 1,3 km/sa ile yanaşır. Parmağını kaldırınca durur.

Yalnız ileri gider. Ortalanamayacak bir yerdeyse baştan söyler: “Buradan ortalanamaz, geri çekilip işarete dön”. Ortalayamadan durursa bunu da söyler, “park etti” demez.

Benzetimde 40 rastgele başlangıç (1,0–1,6 m, 12 cm’ye kadar yana kayık, 7°’ye kadar dönük, motor gücü %80–130): biri baştan reddedildi, 38’i park etti, biri “ortalanamadı” dedi.

| 39 duruş | Ortanca | Onda dokuzu | En kötü |
|---|---|---|---|
| Uzaklık hatası | 0,2 cm | 0,4 cm | 0,7 cm |
| Yana kayma | 1,8 cm | 4,2 cm | 7,7 cm |
| Açı | 2,3° | 4,7° | 6,8° |

**Durduranlar:** parmağın kalkması, gaza ya da direksiyona dokunma, STOP, telefonun 0,4 sn susması, önde engel, işaretin 0,6 sn görünmemesi, ön park
ya da teker sensörünün susması, asistanın kapanması, eğimli zemin, beklenmedik hızlanma, takılma. Durduktan sonra yalnız yeni bir basış başlatır.
Teker sensörünün teli yaklaşırken koparsa benzetimde 0,4–0,7 saniyede durur, bu arada en çok 45 cm yol alır.
Araç giderken “kendi gidiyor” ışığı yanar.

## Pist levhaları

Düğmeyle açılır, ayar saklanır. Levhayı pistin kenarına, yüzü gelen araca bakacak biçimde dik koy. Çizgi, levhanın durduğu yerdir.

- **Dur:** araç yavaşlar, çizgiden önce durur. Gazı bırakıp yeniden basınca gider.
- **3 ya da 6 km/sa:** levhaya kadar yavaşlar, sınır “bitti” levhasına ya da ekrandaki **Kaldır** düğmesine kadar kalır.
- Hiçbir levha hızı **yükseltmez**. “Bitti” levhası yalnız levhanın koyduğu sınırı kaldırır, sürücünün hız kipi yerinde kalır.
- Kamera susarsa konmuş sınır kalkmaz. Geri giderken levhalar işlemez.

Benzetimde 1. ve 2. hız kipinde tam gazla dur çizgisini geçmeden, en çok 30 cm önce durdu. 3. kip ve turbo denenmedi: levha en çok 4 m’den okunuyor, daha hızlı araç çizgiyi geçebilir.
**Levha gözden kaçabilir, güvenlik önlemi değildir.**

## Odada konum

1. En az iki oda işaretini duvarlara as. Üç ya da dört işaret belirgin biçimde daha iyidir.
2. **Odayı öğretmeye başla**, sonra bir tur yavaşça sür. Her işaret haritada belirince **Bitir ve kaydet**.
3. Sonraki açılışlarda araç bir işareti görünce yerini bulur ve haritada gösterir.

Konum, teker ve jiroskopla ilerler, görülen işaretle düzelir. Benzetimde hatanın ortancası 5 cm, en kötüsü 15 cm. Tek ve uzak bir işaretten ilk bulunan yer 20 cm’den fazla şaşabilir; ekrandaki ± değeri bunu kapsar.
İşaret görmeden 4 m gidince yer “belirsiz” olur. İşaretin yeri değişirse odayı baştan öğret. Konum hiçbir güvenlik kararında kullanılmaz.

## Kamera ayarı

Kamera takıldıktan ya da yerinden oynadıktan sonra bir kez yapılır. Odak uzaklığını, yüksekliği ve eğimi bulur.

1. Park sayfasını dik tut, alt kenarı yere değsin. Aracın burnunu sayfadan tam **1 m** uzağa koy, **ölç**.
2. **50 cm** uzağa koy, yeniden **ölç**. İki ölçü tutarsa **Kaydet**.

Neden iki uzaklık: tek uzaklıkta yükseklik ile eğim birbirinden ayrılamıyor. Benzetimde odak %2, yükseklik 4 mm, eğim 0,5° içinde bulundu. İki ölçü uyuşmazsa sonuç kabul edilmez.
Kaydedilen değer hem işaret uzaklıklarında hem kamera görüntüsündeki yol çizgisinde kullanılır. “İlk değerlere dön” hepsini geri alır.

## Çıkış oku

Asistan aracı durdurunca park sensörlerine bakar, en açık yönü ve direksiyonu gösterir: “Geri, hafif sağa, 1,2 m açık görünüyor”. Sensörler arasında görülmeyen yerler vardır, bu yüzden “açık görünüyor” der, söz vermez.
Ölçmeyen sensörün baktığı yön önerilmez. 60 cm’den açık yön yoksa aracı elle çekmeni söyler.

## Aracın gördüğü

Park sensörlerinin ölçtüğü yerler, tanınan işaretler, aracın gideceği yol ve asistanın o anki kararı tek üç boyutlu görünümde. Sürüş ekranının yerine geçmez; STOP ve direksiyon açıkta kalır.

## Bilgisayarda denemek

```
cd pi
python3 zifyr.py --sim --yetkisiz --isaret-sahne park     # ya da levha, oda
```

## Araçta ilk deneme

1. Tekerler havadayken: park düğmesine bas, tekerler yavaşça ileri dönmeli. Parmağını kaldır, STOP’a bas, telefonun Wi-Fi’sini kapat: üçünde de durmalı.
2. Kamera ayarını yap. Cetvelle ölçülen uzaklık, park ekranındaki **Kalan yol + seçilen uzaklık** ile 3 cm içinde tutmalı.
3. Duvar yerine boş bir karton kutuyla park et. En az 10 duruşun uzaklığını ve kaymasını ölç, yukarıdaki tablonun yerine yaz.
4. Dur levhasını önce 1. hız kipinde, sonra 2. kipte dene. Çizgiyi geçerse `pi/levha.py` içindeki `YAVASLA` değerini küçült.
