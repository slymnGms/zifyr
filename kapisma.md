# İki araçlı oyunlar, yol kutuları ve cepteki STOP

Hiçbiri gerçek donanımda denenmedi. Hangi parçanın neyle sınandığı § 7’dedir. “(T)” tahmindir.

## 1. Kurallar

- Oyun yalnız yavaşlatır. Hiçbir özellik gazı artırmaz, fren eklemez, direksiyona dokunmaz; yarış güçleri de böyledir (`yaris/kurallar.md`). İleri giderken basılan fren hiç kısılmaz.
- STOP kararını ön kart verir. Pi çökse de düğme çalışır.
- Saha anahtarı, yani oyun kodu, hiçbir aracı durduramaz. Aracı yalnız ona USB ile eşleştirilmiş düğme durdurur.
- Yarış merkezi susarsa her araç kendi kuralına döner: tavan kendiliğinden yükselmez (`yaris/arac/sinir.py`).

## 2. Radyo

Araçta ön karttaki ESP32-S3’ün kendi radyosu kullanılır (ESP-NOW, kanal 6); ek parça istemez, `zone_f_oyun` yazılımı gerekir. Profilde `"kapisma": {"radyo": true}` yazılır.

Paket 25 bayttır: `0x5A` · sürüm ve tür · gönderen `u16` · açılış sayacı `u32` · sıra `u32` · 5 bayt yük · 8 bayt SipHash-2-4 imzası. İçerik gizli değildir, imzalıdır: anahtarı bilmeyen geçerli paket üretemez, eski paket yeniden yollanırsa sayacından anlaşılır.

| No | Tür | Yük | Anahtar |
|---|---|---|---|
| 1 | Araç haberi, 10 Hz | hız (0,05 m/sn), bayrak (1 fren, 2 sert fren, 4 STOP, 8 geri, 16 düelloda), yavaşlama (0,1 m/sn²), arka işaret, atış kodu | saha |
| 2 | Davet, 5 Hz | taze sayı `u32`, düğme basılı mı | araç |
| 3 | STOP | davetteki taze sayı `u32`, bayrak (1 basılı, 2 pil zayıf) | araç |
| 4 | Hedef vuruldu | vuruş no, vuran kod | saha |
| 5 | Kapı geçişi | geçiş no, kapının saati ms `u32` | saha |
| 6 | Kutu burada, 2 Hz | tür ve bayrak (1 pil, 2 engel), ms | saha |
| 7 | Trafik ışığı, 5 Hz | renk, kalan 0,1 sn, sonraki renk, işaret no | saha |
| 8 | Araç vuruldu | vuruş no, vuran kod, kalan can | saha |

Anahtarlar araçta `radyo.json` dosyasında durur (yalnız aracın kullanıcısı okur). Saha kodu 16 harftir ve ekranda görünür, çünkü ikinci araca elle yazılır. Araç anahtarı hiçbir ekranda görünmez. Bu dosya bozulursa sürüş kilitlenir ve düğmeyi yeniden eşleştirmen istenir.

**Eşleme.** Kutu ya da düğme araca USB ile takılır. Araç `?` sorar, kutu `ZIFYR-KUTU <tür> <no> <esli|bos|radyo-yok>` der, araç `ESLE <anahtar> <kanal>` yollar. Havadan anahtar gelmez. Yeni düğme eşleştirmek araç anahtarını değiştirir: kaybolan eski düğme o anda geçersiz olur.

## 3. Cepteki kablosuz STOP

Düğme aracı yalnız durdurur, hiçbir zaman yürütmez. Sertifikalı bir güvenlik cihazı değildir; ana anahtarın ve telefondaki STOP’un yerine geçmez.

| Kip | Düğmeye basılınca | Düğme 1 saniyeden uzun duyulmazsa |
|---|---|---|
| Kapalı | Bir şey olmaz | Bir şey olmaz |
| Yalnız düğme | Durur (neden `0x52`) | Araç yürür, ekran uyarır |
| Sinyal şart | Durur (neden `0x52`) | Durur (neden `0x53`), sinyal dönmeden kilit açılmaz |

- Düğmenin kontağı normalde kapalıdır: kopan tel basılı sayılır.
- Bırakınca araç kendiliğinden yürümez. Kilidi sahibi ekrandan açar.
- Düğme istendiği hâlde ön kart yanıt vermiyorsa sürüş kilitlenir: çalışmayan bir STOP’a güvenilmesin.
- Bilinen sınır: kart yeniden başladıktan sonra, önceden kaydedilmiş bir “basıldı” paketi aracı bir kez durdurabilir. Yürütemez.
- 2,4 GHz’i bozan biri düğmeyi duyulmaz yapabilir. “Yalnız düğme” kipinde bu yalnız uyarı verir.

## 4. Kutular

`kutular/` klasörü. Dördü de ESP32-S3 mini karttır: `pio run -d kutular -e hedef -t upload` (kapi, isik, stop).

| Uç | Hedef | Kapı | Işık | STOP |
|---|---|---|---|---|
| 4 | TSOP38238 çıkışı | TSSP4038 çıkışı | – | normalde kapalı düğme → GND |
| 5 | WS2812 | WS2812 | kırmızı LED | WS2812 |
| 6 | – | kızılötesi LED, transistörle, 38 kHz | sarı LED | – |
| 7 | – | – | yeşil LED | – |
| 1 | pil ÷ 2 | pil ÷ 2 | pil ÷ 2 | pil ÷ 2 |

- **Hedef:** atışı çözer, 3 saniye yanar. Atış oyunu 60 saniyedir; hedef duyulmadan başlamaz.
- **Kapı:** süre, kapının kendi saatindeki iki geçişin farkıdır. Işın aracı tanımaz. Tek araç hareket ediyorsa geçiş onundur; başka araç da yürüyorsa sahibi başlangıç işaretinden bulunur, bulunamazsa geçiş kimseye yazılmaz. Işık kaynağı kızılötesi LED’dir, lazer kullanılmaz.
- **Işık:** seri porttan `SURE <yeşil> <sarı> <kırmızı> <işaret no>` (0,1 sn) ile ayarlanır. Araç, ışığın altındaki işareti görmeden yavaşlamaz. Kırmızıda yalnız gaz kesilir; duruş uzaklığı 0,7 m/sn² frensiz yavaşlamaya göre hesaplanır (T).

## 5. Araçtaki kurallar (`pi/saha.py`)

- **Araç haberi:** öndeki araç 2,5 m/sn²’den sert yavaşlarsa uyarı çıkar. Gaz ancak o aracın arka işareti kamerada, önümüzde ve 5 m’den yakındaysa 1,5 saniye %35’e iner. Radyo yönü bilmediği için arkadaki aracın freni bizi yavaşlatmaz.
- **Düello:** 5 can. Vurulan aracın gazı 2,5 saniye yarıya iner, 3 saniye yeniden vurulmaz. Yalnız düelloya girmiş araçların atışı sayılır. Araçta kızılötesi alıcı ister: `"kapisma": {"ir_alici": true}`, `zone_f_oyun` ve `zone_r_oyun`.
- **Atış:** her aracın kodu ayrıdır (1–250), kimliğinden çıkar. Yakındaki iki aracın kodu aynıysa kimliği büyük olan sıradaki boş koda geçer.
- Gaz saniyede en çok 0,8 iner, 0,6 çıkar.

## 6. Yarış sunucusundaki oyunlar (`yaris/sunucu/oyun.py`)

- **Yakalamaca:** ebe, öndeki aracın arka işaretini 1 m’den yakında görünce dokunmuş sayılır; temas gerekmez. Dokunulan araç 3 saniye yavaş kalır ve bu sürede kimseye dokunulmaz. En uzun kaçan kazanır.
- **Kral kim:** krala dokunan kral olur. En uzun kral kalan kazanır.
- Gerçek araçta ikisi de en düşük hız modunda oynanır ve her araca ayrı arka işaret gerekir. Benzetimde dokunma konumdan hesaplanır.
- **Güç levhası:** “Güç yarışı”nda araç levhayı 3 m’den yakında görünce gücü alır. Aynı levha aynı araca 6 saniyede bir verir. Sayfalar: `isaretler/guc-43…49.pdf` (43 Yavaşlat, 44 İtki, 45 Kalkan, 46 Tuzak, 47 Dalga, 48 ve 49 rastgele).
- **Kapı:** aracın ilettiği geçiş, çizgiyi 0,5 saniye içinde kesen tek araca yazılır ve o turun süresini kapının saatiyle düzeltir. İki araç yan yanaysa kestirilen süre kalır.
- **Hepsini durdur:** organizatör her evrede bütün araçların tavanını sıfırlar; yarış sürüyorsa kırmızı bayrak da açılır. Wi-Fi’dan gider, araçtaki STOP’un yerine geçmez.

- **Yarış merkezi:** sunucunun çalıştığı bilgisayarda `http://127.0.0.1:8200/merkez`. Etkinliği kurar ya da kodla katılır; hazır pisti ve oyunu seçtirir, araçları listeler, birlikte başlatır, süreleri toplar, hepsini durdurur. Araç sürmez; sürücüler telefonlarından katılır.

### Araçtaki iki alıcı

Yerleri modelde hazır, parçalar alınmadı.

- **Yer:** ön ve arka kamera camının arkasında, mercekten 10 mm yanda (önde sağda, arkada solda); kamera braketinin küçük kolunda. Cam kızılötesini geçirmeli: koyu film ya da kaplama kullanma. Yanlardan gelen atışı görmez; öne ve arkaya ≈ ± 45° açık (hesap).
- **Bağlantı:** 5 V ve GND zemin sensörünün pedlerinden, sinyal `F_EK` / `R_EK` 6. uçtan (ön GPIO 38, arka GPIO 14). Zemin sensörü takılı değilse üç tel doğrudan fişe gider.
- **Diyot şart:** alıcı 5 V’la beslenince çıkışı 5 V’a çekilir, kart 3,3 V ister. Araya Schottky diyot (BAT54 ya da 1N5819): katot alıcının çıkışında, anot kart tarafında.
- **Yazılım:** `zone_f_oyun`, `zone_r_oyun` ve `"kapisma": {"ir_alici": true}`.

Araçtaki ayarlar panelde ve iPhone’da **Sürüş ayarı → Karakter → Oyun sahası** altındadır. Oyun sürerken “Ateş et” düğmesi sürüş ekranının üstündeki şerittedir.

İşaret numaraları (AprilTag 36h11): 3–9 araçların arkası (8 cm) · 43 yavaşlat, 44 itki, 45 kalkan, 46 tuzak, 47 dalga, 48–49 rastgele (16 cm) · 54–59 trafik ışığının altı (10 cm).

## 7. Ne denendi

| Parça | Durum |
|---|---|
| Ön kart radyosu, kızılötesi alıcı | C++ çekirdeği masaüstünde sınandı, ESP32 için derlendi, karta yüklenmedi |
| Dört kutu | C++ çekirdeği masaüstünde sınandı, ESP32 için derlendi, karta yüklenmedi |
| Yarış sunucusundaki oyunlar | Sahte araçlarla sınandı (`yaris/tests/test_oyun.py`) |
| `pi/radyo.py` | STOP zinciri uçtan uca bilgisayarda sınandı: gerçek düğme yazılımı → gerçek kart çekirdeği → CAN → sürüş kilidi. Paket kaybı, kopan sinyal, çöken Pi, başkasının düğmesi, eski ve bozuk paket (`tests/test_radyo.py`) |
| `pi/saha.py` | Oyun kuralları benzetimde sınandı; gazı yalnız kıstığı, freni değiştirmediği rastgele olaylarla denetlendi (`tests/test_saha.py`) |
| Paneldeki “Oyun sahası”, yarış merkezi sayfası | Metin ve sözdizimi sınandı; “Oyun sahası”na tarayıcıda bakıldı, yarış merkezi sayfasına bakılmadı |
| iPhone ekranları | Derlendi, ana sayfasına simülatörde bakıldı |
| Radyo menzili, alıcıların güneşteki hâli, işaretin yürürken görülmesi, frensiz duruş | Gerçek araç bekliyor |

Kablosuz STOP kapalı gelir. Gerçek kart ve düğmeyle masa üstünde, tekerler havadayken denenmeden açılmamalı: hava, menzil ve gecikme bilgisayarda sınanamaz.

## 8. Alınacak parçalar

4 × ESP32-S3 mini kart · araç başına 2 ve hedef başına 1 TSOP38238 · kapı için 1 TSSP4038, 1 kızılötesi LED (940 nm), 1 NPN transistör · 3 × WS2812 · kırmızı, sarı, yeşil LED ve 3 × 220 Ω · normalde kapalı düğme · kutu başına küçük LiPo ve 2 × 100 kΩ. Araçtaki iki alıcının fiyatı [burada](eksik-donanim.md#ucuz-parçalar-yeri-hazır); öbürlerine bakılmadı.
