# Nesne tanıma ve canlı görünce yavaşlama

Araç ön kameradaki kişi, hayvan, araç, bisiklet ve topu bulur; panelde, iPhone’da ve Unity penceresinde ince çerçeveyle gösterir. İstenirse yolda ya da kenarda insan veya hayvan görülünce gaz tavanı Hız 1’e iner.

**Güvenlik sensörü değildir.** Göremeyebilir, yanlış görebilir. Gazı artırmaz, direksiyona dokunmaz, tek başına frene basmaz ([engelin yanından geçme](engelden-gecme.md) açıkken o özelliği durdurur); park sensörleri, yola göre fren ve STOP olduğu gibi çalışır. Çerçevenin çıkmaması yolun boş olduğu anlamına gelmez.

## Ne tanır, ne tanımaz

| Tanır | Tanımaz |
|---|---|
| kişi; hayvan (kuş, kedi, köpek, at, koyun, inek, fil, ayı, zebra, zürafa); araba, otobüs, kamyon; bisiklet ve motosiklet; top | koni, kutu, duvar, kaldırım, merdiven, cam kapı, oyuncak, scooter |

Modelin bilmediği şeye ad uydurulmaz: çerçeve çizilmez. Hayvanın cinsi yazılmaz, çünkü model cinsleri karıştırıyor. Kişinin kim olduğuna bakılmaz.

## Ekranda

| Çizim | Anlamı |
|---|---|
| dolu çerçeve | aracın gideceği yolun üstünde |
| yalnız köşeler | kenarda |
| kırmızı çerçeve | yolun üstünde insan ya da hayvan |
| 1,2 m | ön park sensörünün ölçtüğü uzaklık |

- En çok üç çerçeve: önce yoldakiler, sonra canlılar, sonra yakındakiler.
- **Uzaklık görüntüden tahmin edilmez.** Yalnız yoldaki en yakın nesneye, o da nesneye bakan ön sensör ölçtüyse ve kutunun yere değdiği yer bununla uyuşuyorsa yazılır: yandaki topun yankısı arkadaki kişiye yazılmaz. Sensör 1,5 m’den ötesini görmez, bu yüzden çoğu zaman uzaklık yoktur.
- Bir şey iki karede görülmeden çizilmez, tür oy çokluğuyla seçilir, küçük oynamalar çizilmez: çerçeve titremez. Görünmeyince 1,2 sn sonra silinir; işlemci yavaşsa kareler seyrekleşir, bu süre en çok 2,8 sn’ye uzar.
- Yol, direksiyonun açısına göre hesaplanır; her yanında 8 cm pay vardır. Mercek yere yakın olduğu için uzakta bu ayrım kabadır.

## Ayar

Sürüş karakteri → **Ekran ve ses**. İkisi de araçta saklanır, konuk değiştiremez.

- **Nesne tanıma:** açık başlar.
- **Canlı görünce yavaşla:** kapalı başlar. Açınca tanıma da açılır.

## Hız tavanı

İnsan ya da hayvan görülünce (yolda ya da kenarda) ileri gazın üst sınırı 0,4 sn’de Hız 1’e iner. 3 sn görülmeyince 2 sn’de yumuşakça açılır. Neden ekranda yazar: “Sakin: insan ya da hayvan görüldü”. Geri vites ve fren etkilenmez.

- Zaten Hız 1’in altındaki bir sınır değişmez, hiçbir sınır yükselmez.
- Tanıma susarsa (işçi çökmesi, donmuş kare) son görülen canlı için sınır en çok 10 sn tutulur, sonra açılır. Bu sırada ekran tanımanın çalışmadığını yazar.
- Gizlilik açılınca kare okunmaz, tavan da çalışmaz.
- Tekrarlanan yanlış algı aracı gereksiz yavaşlatır; ayar bu yüzden kapalı başlar.

## Nasıl çalışır

`pi/nesne.py` ortak bölümdür: model, ayrı işçi süreci, sıra. `pi/on_goz.py` ön kamerayı, `pi/arka_goz.py` dikiz aynasını ([`dikiz-ayna.md`](dikiz-ayna.md)) yorumlar. Bütün kameralar **tek işçiyi** paylaşır: toplam saniyede en çok 8 kare, işçi zamanın en çok %60’ında çalışır, en çok iki çekirdek, düşük öncelik. Bir kare ön kameranın, bir kare aynalarındır (arka, takılıysa yanlar); biri istemiyorsa sırası ötekine geçer. Sürüş döngüsü işçiyi hiç beklemez; işçi takılırsa ya da çökerse öldürülüp yeniden açılır, sürüş sürer.

### Model dosyası

Depoda **yoktur**. `pi/modeller/object_detection_nanodet_2022nov.onnx` olarak konur: OpenCV’nin Hugging Face sayfasındaki NanoDet, 3 800 954 bayt, SHA-256 `4b82da9944b88577175ee23a459dce2e26e6e4be573def65b1055dc2d9720186`. Dosya yoksa tanıma kapalıdır ve ayarda “Tanıma modeli yüklü değil” yazar. Kitaplık: `python3-opencv`.

`araclar/<araç>.json` ya da yerel ayarda değişebilir:

```json
{"nesne": {"model": "modeller/object_detection_nanodet_2022nov.onnx", "esik": 0.45, "en_cok_hz": 8, "pay": 0.6}}
```

## Kayıt ve arama

Görüntü değil, yalnız etiket yazılır: `kisi:yol,top:kenar`. Boş metin “bakıldı, bir şey yok”, boş alan “bakılmadı” demektir.

- **Kara kutu:** Kayıtlar listesinde “Önde görülen” süzgeci, zaman çizgisinde “Kişi görüldü” işareti.
- **Ölçüm kaydı:** `gor` alanı, CSV’de `gorulen` sütunu.
- **Kayıtlara soru:** “hangi kayıtlarda kişi görüldü” (`pi/tools/kayit_sor.py`).

## Ölçüm

Unity’nin ön kamerasından 166 kare, araçtaki eşikle (0,45). Konulan kişi, hayvan ve araçlar modellenmiş mankendir; gerçek kamerada sayı başka çıkar. Doğru: aynı tür ve kutuların en az 0,4 örtüşmesi. Her sayı tek karedir. “Farsız gece” yalnız otopark lambalarıdır.

| Karede olan | Gündüz (düz alan + otopark) | Gece, far açık | Gece, farsız |
|---|---|---|---|
| kişi, çocuk | 24’te 16 | 10’da 1 | 10’da 0 |
| hayvan | 12’de 2 (6’sına “canlı” dedi) | 6’da 0 (2’sine “canlı” dedi) | 6’da 0 |
| araç | 8’de 3 | 4’te 0 | 4’te 0 |
| bisiklet | 6’da 4 | 3’te 2 | 3’te 0 |
| top | 8’de 1 | 4’te 0 | 4’te 0 |

| Yanlış çerçeve | Gündüz | Gece, far açık | Gece, farsız |
|---|---|---|---|
| boş yolda | 32 karede 1 | 8 karede 2 | 8 karede 5 |
| nesneli karelerde | 60 karede 9 | 29 karede 6 | 29 karede 2 |

**Sonuç gündüz orta, gece zayıf.**

- 1,5–2,5 m’deki kişinin yalnız bacakları görünür, çoğu kez kaçar. En çok gerektiği yerde en zayıftır.
- Yakındaki kedi ve köpeğe sık sık “kişi” der. Hız tavanı ikisinde de çalıştığı için bu onu bozmaz.
- Gece trafik konisini “kişi” sanabilir: hız tavanı boş yolda da devreye girebilir.
- Ağacın tepesini top sandığı oldu.

Eşik bu sayılara bakılarak değiştirilmedi. Yinelemek için: `simulasyon/tanima_olc.py cek KLASÖR`, sonra `say KLASÖR`.

**Hız tavanı, yürürken:** düz alanda, 9 m ilerideki kişiye doğru Hız 3’te tam gaz. Tavan kapalıyken 3,55 m/sn, açıkken 1,2 m/sn (Hız 1).

**Süre:** Mac’te kare başına ortanca 48 ms, en uzun 70 ms (iki çekirdek, makine başka işlerle de meşguldü). Raspberry Pi 5’te ölçülmedi. Tahmin: kare başına 150–250 ms, yani bütün kameralara toplam saniyede 2–4 kare.

## Telemetri

`onGoz`: `{"tanima":true,"tavan":false,"n":[{"no":4,"tur":"kisi","k":[x,y,w,h],"yol":true,"d":null}],"neden":null,"kisti":false}`. `k` ham karede, 0…1, üstten. `d` metre ya da `null`. `kisti`: gaz şu an canlı yüzünden kısılı. İstek: `{"type":"goz","is":"tanima","on":true}` ya da `"is":"tavan"`.
