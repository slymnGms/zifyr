# Engelin yanından geçme

Gaza basarken önüne duran bir engel çıkarsa araç yavaşlar, direksiyonu kendi çevirip yanından geçer ve eski çizgisine döner.

> **Yalnız benzetimde denendi, gerçek araçta hiç çalışmadı.** Sensörün gerçek yankısı, lastik ve direksiyon hızı ölçülünce sınırlar yeniden denetlenmeli.

Her açılışta **kapalı** başlar. Aç: sürüş ekranı → **Kendi sürüş** → **Engelin yanından geç**. Düşme sensörü yoksa önce “Yakında kenar yok” onayı ister.

## Nasıl davranır

| Durum | Ekrandaki yazı | Araç ne yapar |
|---|---|---|
| Önde engel, yan henüz belli değil | Yol arıyor | 0,6 m/sn’ye iner, daha boş yana hafif döner |
| Gövde ve pay sığıyor | Soldan geçiyor / Sağdan geçiyor | 0,8 m/sn’yi geçmeden yanından geçer |
| Engelin arkası geçildi | Çizgisine dönüyor | Eski çizgisine ve yönüne döner |
| Sığmıyor ya da emin değil | Yer yok, duruyor | Durur; gazı bırakınca yeniden senindir |
| Kamera birini gördü | Kişi görüldü, duruyor | Durur; gazı bırakınca yeniden senindir |
| Fazla hızlı | Hızlı gidiyorsun, yalnız frenliyor | Yalnız fren |

- Yalnız ileri giderken ve sen gaza basarken çalışır. Gazı bırakınca biter.
- Direksiyona dokununca sürüş hemen sana geçer.
- STOP, otomatik fren ve 25 cm durma payı üsttedir. Kaçış gazı hiç artırmaz, freni geciktirmez.
- Seçilen yol panelde, iPhone’da ve Unity’de ince bir çizgiyle görünür. Dışarıda “kendi gidiyor” ışığı yanar.

## Nerede çalışmaz

Durur ya da yalnız frenler: hareketli olduğu anlaşılan engel, ön kameranın gördüğü kişi, hayvan, araç ya da bisiklet, kenar ya da merdiven, çizilmiş yasak bölgenin yakını, kaygan zemin, 6°’yi geçen eğim, susan park ya da hareket sensörü, hız sensörü yokken, hız sabitleme ve kendi giden kiplerde. **Yarışta her zaman kapalıdır.** Yan sensörü olmayan araçta ya da park sensörünü kapatan kitle ayar açılmaz.

## Hız: en çok 1,0 m/sn (3,6 km/sa)

Sensör 1,5 m görür; karar 1,40 m’de başlar. Dönüş yarıçapı 0,74 m’dir ve gövdeyi 35–45 cm yana almak 0,70–0,78 m yol ister.

| Hız | Süzgeç ve karar (0,35 sn) | 0,6 m/sn’ye yavaşlama | Dönüşe kalan | Gereken 0,70–0,78 m’ye göre |
|---|---|---|---|---|
| 0,8 m/sn | 0,28 m | 0,07 m | 1,05 m | rahat |
| **1,0 m/sn** | 0,35 m | 0,16 m | 0,89 m | **sığar, 11 cm’den çok pay** |
| 1,2 m/sn | 0,42 m | 0,27 m | 0,71 m | sınırda |
| 1,44 m/sn | 0,50 m | 0,43 m | 0,47 m | sığmaz |

Yavaşlama 2 m/sn² alındı. Benzetim aynı yeri gösterir: sınır kaldırılıp denendiğinde geçilen düzen 1,0 m/sn’de 100’de 49, 1,2’de 45, 1,44’te 32. Bu yüzden 1,0 m/sn’nin üstünde özellik kapalıdır, araç yalnız frenler.

**Tanıtım filmi bu sınırı aşar.** Filmde araç 1,44 m/sn (5,2 km/sa) gider ve engele yaklaşık 2,1–2,3 m kala döner. Araç o uzaklığı göremez (1,5 m) ve o hızda yalnız frenler. Film yayımlanacaksa çekim yavaşlatılmalı ya da sahnenin canlandırma olduğu yazılmalı.

## Neden önce yavaşça yokluyor

Ultrasonik sensör yankının uzaklığını verir, genişliğini vermez. Karşıdan bakınca 30 cm’lik kutu ile duvar aynı okunur. Araç biraz dönünce o yandaki sensör ya boşluğu görür ya görmez; geçiş ancak görürse başlar. Önceden bütün yol, gövde + 8 cm yan pay ile denetlenir ve saniyede 10 kez yeniden bakılır.

## Benzetim sonuçları

240 rastgele düzen, 0,9 m/sn; ölçüm gürültüsü, sahte ve kayıp yankı, gecikme dahil. Aynı düzenler kaçış kapalıyken de koşuldu.

| Düzen (24’er) | Kaçışsız çarpma | Kaçışlı çarpma | Geçti | En dar pay |
|---|---|---|---|---|
| Kutu | 0 | 0 | 22 | 43 cm |
| Geniş engel | 0 | 0 | 12 | 28 cm |
| Eğik engel | 0 | 0 | 21 | 27 cm |
| Direk | 0 | 0 | 24 | 36 cm |
| İki engel | 0 | 0 | 15 | 40 cm |
| Zincir engel | 0 | 0 | 13 | 36 cm |
| Duvar | 0 | 0 | 0, durdu | |
| Dar aralık | 0 | 0 | 0, durdu | |
| Koridor | 0 | 0 | 0, durdu | |
| Hareketli engel | 6 | 6 | 12 | 19 cm |
| **Toplam** | **6** | **6** | **119** | |

Altı çarpmanın hepsi aynı altı düzendedir ve kaçış hiç başlamadan olur: hareketli engel aracın önüne girer, fren yetmez. Sınır hızında (1,0 m/sn) 100 düzende sonuç 3’e 3’tür.

Unity’de gerçek sürüş yazılımıyla da denendi (`kacis` alanı): 0,73 m/sn’de iki kutunun yanından geçti, duvarda durdu, çarpma olmadı.

```bash
cd simulasyon && python3 -B kacis_dene.py --n 240 --hiz 0.9
```

## Hareketli engel ve ön kamera

Ultrasonik sensör yana hareketi görmez. Bu yüzden ön kameranın [nesne tanıması](nesne-tanima.md) da sorulur: yolda ya da kenarda kişi, hayvan, araç ya da bisiklet görülürse kaçış başlamaz, sürüyorsa araç durur. Önde engel de varsa araç hemen frenler, asistanın durma yerini beklemez. Görülen şey 3 sn hatırlanır, çünkü model arada kare kaçırır.

Kameranın bir şey görmemesi hiçbir sınırı gevşetmez. Tanıma kapalıysa, susmuşsa ya da model dosyası yoksa araç yalnız sensörlerle davranır ve ayarda “Ön kamera şu an kişi ve araç tanımıyor” yazar.

Aynı 120 hareketli engel düzeni, 0,9 m/sn:

| | Kaçışsız | Kaçış, tanımasız | Kaçış, gündüz tanıma | Kaçış, gece tanıma |
|---|---|---|---|---|
| Çarpma | 24 | 20 | 20 | 18 |
| Araç dururken engel çarptı | 20 | 12 | 9 | 9 |
| Geçmeye başladı | 0 | 98 | **60** | **53** |
| Kamera durdurdu | | | 42 | 53 |

- Tanıma, geçmeye başlamayı yaklaşık yarıya indirir. Çarpmayı belirgin azaltmaz. Kaçışsız asistanın çarpmadığı hiçbir düzende yeni çarpma olmadı.
- Gece ile gündüz arasındaki fark bu ölçümde anlamlı değildir; gece daha iyi görür demek değildir.
- Duran engelli 216 düzende tanıma hiçbir geçişi bozmadı: üç koşulda da 107 geçiş, 0 çarpma.

**Nasıl ölçüldü:** `kacis_goz.py` Unity’nin ön kamerasından üç fonda (düz alan, halı, otopark), gündüz ve farlı gecede 1920 kare çekti, model araçtaki eşikle çalıştı. `kacis_dene.py` her düzende engelin o andaki yerine en yakın karenin sonucunu gerçek `on_goz.py`’ye verdi. Kare arası 0,5 sn, gecikme 0,35 sn alındı; Raspberry Pi’de ölçülmedi. Hareketli engel hep kişi sayıldı, duran engelin yerine trafik konisi kondu. Hepsi mankendir: gerçek kamerada sayı başka çıkar.

| Kişi tek karede tanındı (kişi, hayvan, araç ya da bisiklet dendi) | Gündüz | Gece, far açık |
|---|---|---|
| 2 m’den yakın | 163’te 35 | 163’te 27 |
| 2–3 m | 162’de 98 | 162’de 56 |
| 3–4 m | 243’te 200 | 243’te 173 |

En çok gerektiği yerde, yakında en zayıftır: yalnız bacaklar görünür.

```bash
cd simulasyon && python3 -B kacis_dene.py --n 120 --ilk 1000 --tur hareketli --goz gunduz
```

## Bilinen sınırlar

- **Hareketli engelde güvenli değildir.** Kamera açıkken de hareketli engellerin yarısında geçmeye başladı ([ölçüm](#hareketli-engel-ve-ön-kamera)). İnsan, hayvan ya da başka araç olan yerde kullanma.
- İnce sandalye ayağı ve kumaş yankı vermeyebilir. Bu, otomatik frenin de sınırıdır.
- Çok geniş engelde (yaklaşık 60 cm’den fazla) çoğu kez durur.
- Çizgiye dönüş teker sayacı ve jiroskopla hesaplanır; lastik kayarsa çizgi de kayar.

## Kayıt ve kod

Kara kutu her örnekte durumu, seçilen yanı, kaymayı, iki yandaki boş genişliği ve engele uzaklığı yazar; CSV’nin son sekiz sütunudur.

Mantık [`pi/kacis.py`](pi/kacis.py), bağlantı [`pi/asistan.py`](pi/asistan.py), testler [`pi/tests/test_kacis.py`](pi/tests/test_kacis.py), toplu deneme `simulasyon/kacis_dene.py`. Ön kamera [`pi/on_goz.py`](pi/on_goz.py) → `gecme`.
