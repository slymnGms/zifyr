# Geldiği yoldan geri çıkma

Araç son sürdüğü yolu hatırlar ve düğme basılı tutuldukça aynı yoldan yavaşça geri çıkar. Direksiyonu araç çevirir, arka kamerayı sürücü izler.
**Yalnız benzetimde denendi. Gerçek araçta hiç çalışmadı.** Hata sayıları varsayılan ölçüm hatalarıyla hesaplandı, ölçüm değildir.

Kod [`pi/geri_iz.py`](pi/geri_iz.py), ekran [`pi/static/surus-geri.js`](pi/static/surus-geri.js), testler [`pi/tests/test_geri_iz.py`](pi/tests/test_geri_iz.py),
hata ölçümü [`pi/tools/gerial_olc.py`](pi/tools/gerial_olc.py).

## Kullanım

1. Aracı açınca 8 saniye kıpırdatma (jiroskop ayarlanır), sonra her zamanki gibi ileri sür.
2. Dur, kamera ya da park ekranındaki geri okuna dokun. Ekran arka kameraya geçer; kalan yol ve beklenen hata görünür.
3. **Basılı tut, geri çık.** Yarım saniye sonra araç geri gider. Parmağını kaldırınca durur.

Durduktan sonra kendiliğinden başlamaz: parmak düğmede kalsa bile yeniden basmak gerekir. STOP her durumda üstündür.

## Sınırlar

| | Değer | Neden |
|---|---|---|
| En uzun yol | 4 m | Aşağıdaki tablo. Daha eskisi unutulur |
| En kısa yol | 0,5 m | Daha azı için elle geri gelmek kolay |
| Hız | en çok 0,40 m/sn, `park.reverse_limit` içinde | Düşme algılama takılıyken onun sınırı daha düşüktür: tam gaz 8 m/sn sayılınca 0,21 m/sn |
| Yoldan sapma | 12 cm ya da 15° | Aşınca durur, izi siler. Yalnız **ölçülen** sapmayı görür; sayaç ve jiroskopun kendi hatasını göremez |
| Bekleme | 120 sn | Jiroskop dururken kayar |
| Arkadaki engel | 40 cm | |

`config.json` içinde `"geri_iz": {"en_uzun_m": 3}` gibi yazılabilir; sınırlar yalnız **daraltılabilir**.

**Açılması için** teker sayacı, hareket sensörü, arka mesafe sensörleri ve [düşme algılama](dusme-algilama.md) takılı ve çalışıyor olmalı.
Bunlardan biri araç profilinde yoksa düğme hiç görünmez; takılı ama ölçmüyorsa düğme kapalıdır ve nedeni yazar.

**Durduranlar:** parmağın kalkması, gaza ya da direksiyona dokunma, STOP, telefon bağlantısının kopması (0,4 sn), arkada ya da yanda engel,
arkada zemin olmaması, sensörün susması, yoldan sapma, beklenmedik hızlanma, takılma, park modunun kapanması, başka bir kipin sürüşü alması.

**İzi silenler:** uzun bekleme, tekerin boşa dönmesi, savrulma, çarpma, aracın elle kaldırılması ya da çevrilmesi, yokuşta kayma, ölçümde boşluk,
durmadan yön değiştirme. İz silinince önce biraz ileri sürmek gerekir.

## Ne kadar doğru?

`python3 -B tools/gerial_olc.py`, her satır 30 deneme. Sayılar cm: yarısı / %95'i / en kötüsü bunun altında.

| Yol | Boy | Yolun başına uzaklık | Yoldan en çok sapma | Yön hatası (%95) | Tahminin altında kalan |
|---|---|---|---|---|---|
| düz | 2 m | 4 / 11 / 11 | 2 / 5 / 7 | 1,7° | %93 |
| düz | 4 m | 8 / 19 / 20 | 4 / 17 / 19 | 3,5° | %93 |
| düz | 6 m | 15 / 31 / 40 | 11 / 29 / 40 | 4,1° | %97 |
| düz | 8 m | 17 / 41 / 71 | 13 / 40 / 71 | 5,7° | %97 |
| S viraj | 2 m | 5 / 9 / 12 | 3 / 8 / 9 | 1,7° | %93 |
| S viraj | 4 m | 9 / 18 / 22 | 6 / 16 / 17 | 3,5° | %97 |
| S viraj | 6 m | 13 / 31 / 39 | 9 / 31 / 36 | 4,2° | %97 |
| S viraj | 8 m | 17 / 39 / 66 | 12 / 37 / 58 | 5,0° | %97 |
| dar L | 2 m | 3 / 10 / 10 | 3 / 9 / 10 | 2,3° | %93 |
| dar L | 4 m | 6 / 21 / 21 | 5 / 20 / 21 | 2,9° | %93 |
| dar L | 6 m | 11 / 31 / 40 | 8 / 31 / 37 | 4,2° | %97 |
| dar L | 8 m | 15 / 45 / 63 | 10 / 45 / 58 | 6,4° | %97 |

4 m'de sapma çoğunlukla 20 cm'nin altında, 6 m'de 30 cm'ye çıkıyor. Bu yüzden sınır 4 m. Düşünülen "10–15 m, birkaç cm" bu sensörlerle olmuyor;
daha uzunu için yere bakan ya da işaret okuyan bir kamera gerekir. Ekrandaki ± sayısı da bu tahmindir, garanti değildir: her 100 denemenin yaklaşık
5'i dışında kaldı. **Her yanda en az 30 cm boşluk yoksa kullanma.**

## Bilinen sınırlar

- 1 m/sn altındaki savrulma ve 0,8 m/sn altındaki teker boşa dönmesi doğrudan yakalanmaz.
- **Tam gaz hızı yüksekse geri çıkma kapalı kalır.** Düşme algılama takılıyken geri hız, kenarda durabilecek hızla sınırlıdır. Araç tam gazda yaklaşık
  12 m/sn'den hızlıysa (beklenen yüksüz hız 13,2) bu, en düşük sürekli gazın altında kalır. **Elle geri gidilir**: gaz kesik kesik verilir
  ([düşme algılama](dusme-algilama.md#hızlı-araçta-geri-vites)); yolu kendisi izleyen geri çıkma bu kesik gazla denenmediği için açılmaz.
  Ekran bunu "Kenarda durabilecek hız, motorun en düşük gazından az" diye yazar. Çözüm düşük hız için ESC ayarı ya da dişli oranıdır; sınır yükseltilmez.
- iPhone uygulamasında da ekranı var; kameralı gerçek araçla denenmedi.

## Gerçek araçta ilk deneme

**A. Tekerler havada** (araç takozda, sabit)

1. Teker çapını, tam gaz hızını ve yavaşlamayı ölç ([`ilk-deneme.md`](ilk-deneme.md)). Ölçülmemiş araçta özellik açılmaz.
2. Gazı çok hafif ver (0,5 m/sn altı), dur. Kalan yol artmalı. Daha hızlıda iz "Teker boşa döndü" diye silinebilir; havada bu doğrudur.
3. Düğmeyi basılı tut: tekerler **geri** dönmeli, direksiyon ortada kalmalı. Araç dönmediği için iz havada hep düzdür; direksiyon yönü yerde denenir.
4. Tek tek dene, hepsinde teker durmalı: parmağını kaldır · gaza dokun · direksiyona dokun · STOP · telefonun kablosuz bağlantısını kapat ·
   arka sensörün önüne elini koy · düşme sensörünün altını boşalt.
5. Aracı takozdan kaldırıp çevir: iz silinmeli.

**B. Açık, düz alan** (çevrede en az 3 m boşluk, biri STOP'ta)

1. Yere başlangıç işareti koy. 1 m düz git, geri çık, işarete uzaklığı ölç. Beş kez.
2. Direksiyonu hafif sağa kırıp 1 m git, geri çık: tekerler yine **sağa** kırılmalı ve araç aynı yaydan dönmeli. Sola da dene.
   Ters kırıyorsa hemen bırak; jiroskopun ya da direksiyonun yönü yanlış girilmiştir.
3. Aynısını 2 m ve 4 m düz, sonra S ve L ile yap. Sonuçları yukarıdaki tabloyla karşılaştır.
4. Fark tablonun %95 sütununu aşıyorsa `en_uzun_m` değerini küçült. Önce teker çapına ve jiroskopun takılış yönüne bak.
5. Arkaya karton kutu koy: araç kutuya değmeden durmalı.
6. Dar yerde ancak bunlardan sonra dene.
