# Sürüş karakteri ve titreşimli kumanda

23 Aralık 2026. Araç yapılmadı: buradaki her sonuç benzetimdendir, zemin sayıları tahmindir.

## Sürüş ekranındaki tek mod düğmesi

Sürerken iki ayrı seçim yoktur, tek **sürüş modu** vardır. Düğmede modun adı ve en yüksek hızı yazar.

| Mod | Hız kademesi | Karakter |
|---|---|---|
| Sakin | Hız 1 | Normal |
| Normal | Hız 2 | Normal |
| Spor | Hız 3 | Normal |
| Eco, Kaygan, Halı | Hız 2 | o karakter |

- **Dokun:** Sakin → Normal → Spor → Sakin. Eco, Kaygan ya da Halı’dan dokununca Sakin’e geçer. **Basılı tut:** altısı birden.
- Mod yeni bir sınır koymaz, var olan iki seçimi araca birlikte gönderir. Çocuk, misafir, ilk deneme ve geri vites sınırları aynen geçerlidir.
- Sürerken hızlı moda geçince ya da Turbo açılınca gücün üst sınırı 2 m/sn² ile yavaş yükselir (`pi/zifyr.py` → `_yumusak_limit`): basılı gazla araç fırlamaz. Sınır düşerse hemen düşer.
- **Turbo** anahtar değildir. Spor’da gazı sonuna kadar itip 0,3 sn tutunca gelir (gazın üstündeki iki ok yanar), geri çekince biter. Uca doğrudan basmak ya da normal tam gaz Turbo’yu açmaz. Klavyede Shift, kolda RB basılı tutma eskisi gibidir.
- Araçta olmayan özellik görünmez: karakter yoksa üç kademe, kademe yoksa yalnız karakterler kalır.
- Karakterin ince ayarı Araç sayfası ve sürüş ayarındadır. Belgelerdeki ve ayar dosyasındaki Hız 1 / 2 / 3, ekrandaki Sakin / Normal / Spor kademeleridir.

Kod: `pi/static/surus-mod.js` ve `Hesap.swift` → `SurusModu`, `GazDibi`. Deneme: `pi/tests/test_surus_mod.py`.

## Karakter nedir, mod nedir

**Hız kademesi** (Hız 1 %15, Hız 2 %30, Hız 3 %55) gücün sınırıdır ve değişmedi. **Karakter**, o sınırın içinde aracın nasıl davrandığıdır. Güç / Hız / Gizlilik ise takılı gövde kitidir (taslak); karakterle ilgisi yoktur. İki seçim birlikte geçerlidir ve düşük olan kazanır: Hız 1 + Eco'da araç Hız 1 sınırında kalır, yalnız tepki yumuşar.

| | Normal | Eco | Kaygan | Halı |
|---|---|---|---|---|
| Ne zaman | Her zamanki sürüş | Menzil için yumuşak sürüş | Islak zemin, parke | Halı |
| Gaz eğrisi, kol^x | 1 | 1,5 | 1,8 | 1 |
| En çok hızlanma, m/sn² | sınır yok | 1,8 | 1,0 | 3,0 |
| Kısmi frenin artışı, çıkış / sn | hemen | 2,5 | 1,2 | hemen |
| Direksiyonun açılması, tam sapma / sn | hemen | hemen | 3,5 | 5,0 |
| En yüksek hız | mod sınırı | 11,5 km/sa | 6,5 km/sa | 8,6 km/sa |
| Asistanın güvendiği fren, m/sn² | 6,0 | 6,0 | 1,5 | 5,0 |
| Asistanın yumuşak yavaşlaması, m/sn² | 1,5 | 1,5 | 0,8 | 1,5 |
| Asistanın durma payı | 25 cm | 25 cm | 35 cm | 25 cm |
| Park bipi | 50 cm | 50 cm | 70 cm | 50 cm |

Sayılar `pi/karakter.py` içindeki `KARAKTERLER` tablosundadır; sürüş sayfası da oradan üretilir (`python3 pi/panel/uret.py`).

## Güvenlik kuralları

- Karakter gazı yalnız azaltır. Aynı komutta Normal'den fazla güç veremez, hiçbir modun sınırını aşamaz. Normal, karakter eklenmeden önceki davranışın aynısıdır.
- STOP, kilit ve gazı bırakmak hiçbir karakterde yumuşatılmaz: gaz ilk çevrimde kesilir. Kapat (Durdur) ayrı kalır ve aynı çalışır.
- Asistanın freni karakterden geçmez. Fren kolu %90'dan fazla çekilirse sürücü freni de olduğu gibi gider.
- Zemin tablosu ile `araclar/zifyr.json` → `assist` karşılaştırılır, güvenli olan geçer. Senin ölçtüğün daha düşük fren değeri korunur.
- Sürerken değişince tepki 1,2 sn içinde kayar. Asistan ise hemen iki zeminin güvenlisine geçer, gevşemesi geçiş bitince olur.
- **Kaygan ve Halı zemini algılamaz.** Doğru zemini sürücü seçer; asistan, Normal'de kaygan zeminde duramaz.

## Seçmek

| Yer | Nasıl |
|---|---|
| Araç sayfası (açılış) | Dört seçenek tek dokunuş |
| Sürüş ekranı | Seçili karakterin adı hep görünür; dokununca dört seçenek açılır |
| Oyun kolu | D-pad ← → |
| Klavye | 4 / 5 / 6 / 7 |

Son seçim `~/.config/zifyr/karakter.json` içinde saklanır. **Sürüş ayarı** sayfası (Araç sayfasında "Sürüş karakteri" satırı) açıklamaları, ölçülen tüketimi ve titreşim ayarını gösterir.

![Araç sayfası](assets/img/surus-karakteri/arac.jpg) ![Sürüş ayarı](assets/img/surus-karakteri/surus-ayari.jpg) ![Sürüş ekranı](assets/img/surus-karakteri/surus.jpg)

![Yatay ekranda seçici](assets/img/surus-karakteri/yatay-secici.jpg)

**Eco'nun kazancı** yüzdeyle yazılmaz. Pil akımı ve tekerlek hızı gerçekten ölçülüyorsa her karakterin Wh/km değeri ayrı birikir ve 200 m'den sonra yanında görünür. Benzetimde hiç görünmez.

## Benzetimde karşılaştırma

`python3 pi/tools/karakter_tablo.py` üretir. Kaygan zemin, tekerleğin yere aktarabildiği ivme mu × g ile sınırlanarak benzetildi.

Aynı komut: Hız 3, tam gaz, asistan kapalı. Fren 1,5 m/sn'den, tutunan zeminde:

| Karakter | 1 sn sonra (m/sn) | En yüksek hız (km/sa) | Yarım fren yolu (m) | Tam fren yolu (m) |
|---|---|---|---|---|
| Normal | 3,71 | 15,8 | 0,54 | 0,26 |
| Eco | 1,07 | 11,5 | 0,80 | 0,26 |
| Kaygan | 0,59 | 6,5 | 1,02 | 0,26 |
| Halı | 1,68 | 8,6 | 0,54 | 0,26 |

Aynı komut: Hız 3, 6 m ötedeki duvara tam gaz, asistan açık. Son üç sütun, durunca duvara kalan mesafe:

| Karakter | En yüksek hız (km/sa) | Tutunan zemin | Kaygan, mu 0,30 | Çok kaygan, mu 0,15 |
|---|---|---|---|---|
| Normal | 12,5 | 14 cm | **çarptı** | **çarptı** |
| Eco | 11,2 | 15 cm | **çarptı** | **çarptı** |
| Kaygan | 6,1 | 25 cm | 25 cm | 25 cm |
| Halı | 8,6 | 15 cm | 15 cm | **çarptı** |

## Titreşim

Sürüş çevriminin dışında çalışır: olayları ayrı bir görev okur, kola ayrı bir iş parçacığı yazar. Kol takılıp yanıt vermese de sürüş beklemez.

| Olay | His | Ekranda | Kaynak |
|---|---|---|---|
| Engel yaklaşıyor | Kısa, hafif vuruş; 0,7 sn'den 0,14 sn'ye sıklaşır | "Engel 45 cm" | Asistan (yavaşla, fren, dur) |
| Teker kayıyor | Üç hızlı tıkırtı | "Araç kayıyor" | `olaylar.py`: `patinaj`, `savrulma` |
| Pil | İki uzun, yumuşak | "Batarya azaldı, dönüşe geç" ya da "Batarya bitti, hemen dur" | `pil_sure.py` kademesi |
| Bağlantı koptu | Uzun, kısa, uzun | "Bağlantı koptu" ya da "Zifyr'e ulaşılamıyor" | Kartlar; telefonda Wi-Fi |
| Çarpma | Tek, uzun, güçlü | "Çarpma" | `olaylar.py`: `carpma` |

- Önemli olan önemsizi keser. Yalnız aracı süren kol titrer; masada duran kol susar.
- Kayma, çarpma ve pil titreşimi, o modüller birleştirilene kadar kapalıdır.
- Ayar: Kapalı, Hafif, Orta, Güçlü ve "Dene". Kol desteklemiyorsa "Bu kolda desteklenmiyor" yazar.
- Pi'ye bağlı kolda evdev kuvvet geri bildirimi, telefona bağlı kolda tarayıcının `vibrationActuator` özelliği kullanılır. Telefon kolu için sayfa `https` olmalı.
- **Gerçek kolla denenmedi.** İkisi de sahte kolla sınandı.

## Gerçek zeminde ayarlanacaklar

Ölçülen değer `araclar/zifyr.json` → `karakter.ayar` içine yazılır, örnek: `{"kaygan": {"ust": 1.5, "asistan": {"firm_mps2": 1.2}}}`. Normal değiştirilemez.

1. **Fren ivmesi** (`firm_mps2`): ıslak zemin, parke ve halıda ayrı. Asistan kapalı, düşük hız, tam fren: v² / (2 × yol). En kötü ölçümün altını yaz.
2. **Yumuşak yavaşlama** (`soft_mps2`): tekerin kaymadan yavaşladığı en yüksek değer.
3. **Kalkış** (`kalkis`): kaygan zeminde patinaj başlamadan hemen önceki değer.
4. **Gaz eğrisi ve düşük hız**: Eco ve Kaygan'da motorun takılmadan döndüğü en küçük gaz. Halı motoru yavaşlatır; araç kalkmıyorsa Halı yerine Normal kullan.
5. **Direksiyon** (`direk`) ve halıda devrilme eğilimi.
6. **Titreşim**: şiddetler ve desenlerin gerçek kolda ayırt edilip edilmediği.
7. **Tüketim**: Eco'nun gerçekten daha az harcayıp harcamadığı.

## Dosyalar ve testler

`pi/karakter.py`, `pi/titresim.py`, `pi/static/surus-titresim.js`, `pi/tools/karakter_tablo.py`. Testler `pi/tests/test_karakter.py` ve `pi/tests/test_titresim.py`:

```bash
cd pi && python3 -m unittest discover -s tests -t .
```
