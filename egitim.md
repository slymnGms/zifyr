# Kodlama ve ders: bloklar, kartlar, dersler, arıza oyunu, sınıf, ROS 2

> **Durum (26 Aralık 2026): benzetimde denendi, araçta denenmedi.** Aşağıdaki hız, mesafe ve ders sınırlarının hepsi tahmindir.

Ekran: **Tanılama → Arızalar → Eğitim** (iPhone) ya da **Bakım → Sınama → Eğitim** (panel). Yalnız araç sahibi açar; öğrenci yalnız kendi sayfasını görür.

## Ortak kurallar

Bloklar, kartlar ve sınıftaki programlar aynı yoldan yürür (`pi/kosu.py`). Kurallar araçtadır, sayfayı değiştirmek onları aşmaz.

- **Basılı tut onayı:** araç yalnız düğme basılıyken yürür. Düğmenin nabzı 0,5 saniye susarsa (parmak kalktı, ekran karardı, bağlantı koptu) program biter ve araç yumuşakça durur.
- **STOP en üsttedir:** nereden basılırsa basılsın programı bitirir. Program START veremez.
- **Asistan açık olmalı.** Kapalıyken başlamaz, koşarken kapanırsa durur.
- **Hız:** gaz tavanı en düşük kiptir (≈ 1,2 m/sn). Bloklar 0,3 m/sn (yavaş) ya da 0,5 m/sn (orta) ile gider.
- **Süre:** tek koşu en çok 120 saniye.
- **Tek sürücü:** misafir ya da bilgisayardaki program bağlıyken, araç sürülürken ve çocuk modunda başlamaz.
- Gerçek araçta önce Bakım sayfasındaki hız ve fren ölçümü yapılmış olmalı.
- Program yalnız veridir (JSON). Araçta öğrencinin yazdığı kod çalışmaz.

## 1. Blok kodlama

Bloğu sürükle ya da dokun. Sürükleyemeyen, bloğu seçip ok düğmeleriyle taşır. Program telefonda saklanır, araca yalnız çalıştırırken gider.

| Blok | Aralık |
|---|---|
| İleri git, Geri git | 10–500 cm |
| Sağa dön, Sola dön | 15–360° |
| Engele kadar git | 40–140 cm kala durur |
| Bekle | 1–30 sn |
| Işığı yak, Işığı söndür | beş renk |
| Hızı seç | yavaş, orta |
| Tekrarla | 2–10 kez |
| Önde engel varsa / yoksa | 40–140 cm |
| Programı bitir | |

En çok 100 blok, 4 kat iç içe, tekrarlarla 1000 adım. Araç yerinde dönemez, en dar yarıçapı ≈ 74 cm’dir; sayfadaki yol çizimi bunu gösterir. Önü ya da arkası kapanırsa o blok biter, sonrakine geçilir. Araç 3 saniye ilerleyemezse program biter.

## 2. Komut kartları

`isaretler/kart-90.pdf` … `kart-97.pdf`: A4’e **%100 ölçekle** bas, kartona yapıştır.

| No | Kart | No | Kart |
|---|---|---|---|
| 90 | Sağa dön | 94 | Işığı söndür |
| 91 | Sola dön | 95 | Yavaş git |
| 92 | 3 saniye bekle | 96 | Orta hızda git |
| 93 | Işığı yak | 97 | Bitir |

1. Kartları **dik** koy, yere yatırma: kamera yerden yalnız 5 cm yüksekte.
2. İlk kart aracın 1–2 metre önünde, yolun 30–50 cm kenarında olsun. Sonrakileri yaklaşık 1 metre arayla diz.
3. Eğitim → Kartlar’ı aç, düğmeyi basılı tut.

Araç düz gider, kartın yanına gelince işini yapar. Sekiz karttan, “Bitir” kartından ya da 3 metre boş yoldan sonra durur. Ön kamera ve `python3-opencv` ister. Kart kendisi de engeldir: tam yolun üstüne konursa araç önünde durur.

## 3. Sürüş dersleri

Sen sürersin, araç yalnız ölçer; sürüşe dokunmaz. Dersi Eğitim sayfasında başlat, sürüş ekranında sür, sonucu Eğitim sayfasında oku.

| Ders | Ölçülen |
|---|---|
| Yumuşak fren | en sert yavaşlama, duruş mesafesi, asistan araya girdi mi |
| Slalom | dönüş sayısı, bitişte yön farkı, ortalama hız |
| Geri park | duvara kalan, manevra sayısı, yön farkı |

Araç koniyi görmez: slalomda koniye değip değmediğine sen bakarsın. Alan insandan ve eşyadan uzak olmalı.

## 4. Arıza bulma oyunu

**Yalnız benzetimde açılır.** Bir parça gizlice bozulur; öğrenci arıza kodlarını okur, istediği yeri “ölçer” ve bozuk parçayı söyler. 100 puandan başlar, ilk iki ölçüm bedavadır, sonraki her ölçüm 8, her yanlış tahmin 25 puan götürür.

Arıza yalnız bu sayfadadır: aracın arıza listesine, ayarlarına ve kaydına yazılmaz. Araç yürürken açılmaz, yürürse kapanır. Yanıt, oyun bitene kadar telefona gönderilmez.

## 5. Sınıf modu

1. Eğitim → Sınıf → **Sınıfı aç**. Kare kod ve 6 haneli kod çıkar.
2. Öğrenci aynı Wi-Fi’de kodla katılır, blok dizer, gönderir. En çok 32 öğrenci.
3. Öğretmen süreyi (15, 30, 60, 120 sn) ve en yüksek hızı seçer, düğmeyi basılı tutar: sıradaki program çalışır.

- **Ad sorulmaz.** Araç “Turuncu Penguen” gibi bir takma ad verir. Hiçbir şey diske yazılmaz, güvenlik günlüğünde yalnız “Öğrenci” geçer; sınıf kapanınca her şey silinir.
- Öğrenci aracı süremez, kamerayı, konumu ve ayarları göremez. Yalnız program gönderir ve STOP’a basabilir.
- Kod denenerek bulunamaz: yanlış denemeler sınırlıdır.

## 6. ROS 2 köprüsü

Bilgisayarda çalışır, araca bir şey kurmaz: [`program/README.md`](program/README.md). ROS 2 bu projede kurulu değil; köprü **sahte düğümlerle** sınandı, gerçek ROS 2 ile hiç çalıştırılmadı.

## Dosyalar

| Dosya | İş |
|---|---|
| `pi/blok.py`, `pi/kart.py` | blok dili ve yorumlayıcısı, kart okuyucu |
| `pi/kosu.py` | basılı onay, süre, STOP; komutu `Program.isle` kapısından yollar |
| `pi/ders.py`, `pi/ariza_oyunu.py`, `pi/sinif.py` | ders ölçümü, oyun, sınıf sırası |
| `pi/egitim.py` | web uçları |
| `pi/static/blok.js`, `egitim.*`, `ogrenci.*` | sayfalar |

## Deneme

```bash
cd pi && python3 -m unittest tests.test_blok tests.test_blok_js tests.test_egitim tests.test_kart tests.test_ros_kopru
cd simulasyon && python3 -m unittest tests.test_egitim
```

`test_kart` OpenCV, `test_egitim` ve `test_ros_kopru` aiohttp ister; yoksa atlanır.

## Gerçek araçta bakılacaklar

- Gaz bırakılınca yavaşlama (`blok.FREN`, 0,45 m/sn² varsayıldı) ve gerçek dönüş yarıçapı: mesafe ve açı hatası buna bağlı.
- Kartların gerçek ışıkta ve hareketli görüntüde okunması.
- Ders sınırları.
