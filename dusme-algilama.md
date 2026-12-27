# Düşme algılama

> **Durum (24 Aralık 2026): benzetimde geçti, araçta denenmedi.** Sensör alınmadı, kart ve model değişmedi, sensörün ESP32 sürücüsü yazıldı ve derlendi ama hiç sensörle çalışmadı. Aşağıdaki ölçüler hesaptır.

Öne ve arkaya, aşağı bakan birer mesafe sensörü. Zemin kaybolunca (merdiven, masa kenarı) o yöndeki gaz kesilir, ileri gidiyorsa fren yapılır. Araç hiçbir zaman kendiliğinden ters yöne sürülmez; sen geri çekersin. `config.json → opsiyon.dusme` ile açılır, kapalı gelir.

## Davranış

| Durum | Ne olur |
|---|---|
| Zemin var | Hız 1’de ve Park’ta hız, kenardan önce durabilecek kadardır. Geri viteste her modda öyledir |
| Zemin yok ya da yankı yok | O yöne gaz kesilir, ekranda “Önde zemin yok, geri çekil” yazar. Ters yön serbesttir |
| Zemin geri geldi | 0,3 sn kesintisiz görülünce **ve** gaz bırakılınca açılır |
| Takılı ama ölçmüyor | Hız en düşük mod sınırına ve güvenli hıza iner, sebebi yazar; `C-081` ön, `C-082` arka |

**Koruma sözü yalnız Hız 1 ve Park içindir.** Hız 2 ve Hız 3’te sensör yine keser ama araç kenarı geçebilir.

## Sensör seçimi

**Seçilen: 2 × VL53L0X modülü** (lazerle uçuş süresi, I2C).

| Aday | Artısı | Eksisi |
|---|---|---|
| **VL53L0X** | Bulması kolay; 13 × 18 × 2 mm; 2,6–5,5 V; tipik 20 mA, tepe 40 mA [1] | Işığı yutan yüzeyde menzili düşer [3]; pratik alt sınırı ≈ 3–5 cm [1][3] |
| VL6180X | Çok yakını iyi ölçer | Üretici ömür sonu uyarısı vermiş [2] |
| Kızılötesi yansıma (robot süpürge tipi) | Çok ucuz | Siyah zemini boşluk sanar [5][6]; analog ya da ek pim ister |
| Ultrasonik (JSN tipi) | Renkten etkilenmez | 6 cm’de çınlama ölçümü örter, boş kanal yok |

**Maliyet:** ucuz modül kargo hariç ≈ 3,5–4,4 $ [4], markalı modül 19,95 $ [1]. İki sensör **≈ 7–9 $** tutar; 4 $ hedefi yalnız tek sensöre yeter. Yalnız öne takmak geri giderken korumaz, önermiyorum.

### Siyah ve parlak zemin

- Sensör yansıyan ışığın miktarını değil dönüş süresini ölçer; koyu zemin mesafeyi büyütmez, yankıyı zayıflatır. Burada mesafe yalnız ≈ 7 cm’dir.
- Yankı tümden kaybolursa **boşluk sayılır**. Mat siyah halı, parlak fayans ya da cam üstünde araç gereksiz durabilir. Kenarda durmamasından iyidir.
- VL53L0X’in siyah ve parlak zeminde bu açıyla ne okuduğuna güvenilir bir kaynak bulamadım. **Almadan değil, takmadan önce ölç:** modülü 34 mm yükseğe, 30° eğik tut; evdeki her zeminde 100 okuma al. Beklenen okuma 39 mm, sensörün yakın sınırına (3–5 cm) yakındır: düz zemini “yankı yok” okursa araç gereksiz durur, sensör yükseltilir.
- Güneş altında menzil kısalır; açık havada ayrıca denenmeli.

## Hesap

**Araçtaki gerçek yer** (26 Aralık 2026, modelden): yerden 34 mm; ön sensör ön aksın 94 mm önünde, arka sensör arka aksın 65 mm gerisinde.

| Araçtaki yerle | Ön | Arka |
|---|---|---|
| Kenar görülünce aksın kenara uzaklığı, pay düşülmüş | 55 mm | 56 mm |
| **Kenardan önce durabilen hız** | **0,35 m/sn** (1,3 km/sa) | **0,18 m/sn** (0,6 km/sa) |

60 mm yükseklikte yer yok: orada taşıyıcı, kart ve kablolar duruyor. Kenar denemeleri bu yerle de geçer (`KenarZifyr`).

Aşağıdaki hesap ve ölçümler **ilk varsayımladır**, yazılımın varsayılanı odur: yerden 60 mm, düşeyden 30° dışa eğik, ön sensör ön aksın 10 cm önünde, arka sensör arka aksın 7 cm gerisinde. Görüş konisi 25° [1].

| | Ön | Arka |
|---|---|---|
| Düz zeminde okuma, 60 / cos 30° | 69 mm | 69 mm |
| Boşluk eşiği, zemin 50 mm alçalırsa | 127 mm | 127 mm |
| Kenar görülünce aksın kenara uzaklığı, 60 · tan(30° − 12,5°) + yer − pay (ön 50 mm, arka 20 mm) | 69 mm | 69 mm |
| Tepki süresi | 0,12 sn | 0,12 sn |
| Yavaşlama | 5 m/sn² (fren) | 0,5 m/sn² (yalnız gaz kesme) |
| **Kenardan önce durabilen hız**, v·t + v²/2a | **0,42 m/sn** (1,5 km/sa) | **0,21 m/sn** (0,8 km/sa) |

- **Pay neden önde büyük:** araç kenarda 4–5 cm kala duruyordu; gerçek fren zayıf çıkarsa yetmezdi. Pay 2 cm’den 5 cm’ye çıktı, fren tahmini değişmedi. Benzetimde ön aksın kenara kalan yolu: fren beklendiği gibiyse **9,6 cm**, yarısıysa **8,0 cm**, dörtte biriyse **4,8 cm**.
- **Arkada pay aynı (2 cm):** benzetimde **3,4 cm** kalır. Orada fren yok; daha büyük pay, tam gazda 14–15 m/sn giden aracın geri vitesini kapatıyor. Geri giderken kenara elle dikkat et.
- **Rampa:** 15° iniş başlangıcı eşiğin altında kalır, durdurmaz. Daha dik inişte araç durur.
- **Eşik:** 5 cm’den alçak basamak boşluk sayılmaz.
- **Araç kaldırılırsa** iki sensör de boşluk görür, gaz kesilir.

Yavaşlama ve tepki değerleri araçta ölçülmedi. Fren gücü ölçülünce (`assist.esc_brake_mps2`) hız sınırı kendiliğinden değişir.

### Hızlı araçta geri vites

Arkadaki 0,24 m/sn sınırı (yavaşlama 0,7 ölçülmüşse) tam gazda ≈ 12 m/sn’den hızlı araçta %2 gazın altına iner. Yazılım %2’nin altını nötr sayar, bu yüzden araç eskiden geri hiç gidemiyordu.
Şimdi %2,05 gaz **kesik kesik** verilir. Hız sınırı aynıdır: yazılım aracın olabilecek en yüksek hızını hesaplar ve o hesap sınıra gelince gazı keser. Hesap, aracın benzetimdekinden üç kat çabuk hızlandığını varsayar (0,15 sn).

| Tam gaz hızı | Geri hız, ortalama | En yüksek | Sınır |
|---|---|---|---|
| 11,9 m/sn | 0,21 | 0,21 | 0,24 |
| 13,2 m/sn | 0,14 | 0,15 | 0,24 |
| 14 m/sn | 0,11 | 0,12 | 0,24 |
| 15 m/sn | 0,06 | 0,08 | 0,24 |

- Sayılar benzetimdendir. 15 m/sn üstünde araç geri neredeyse yürümez; çözüm küçük dişli ya da ESC’nin düşük hız ayarıdır.
- **Gerçek motor sürücüsü %2 gazda hiç dönmeyebilir.** O zaman araç geri gitmez (güvenli tarafta kalır). Masada bakılacak: tekerler havadayken en düşük kaç gazda dönüyor?
- Daha hızlı geri vites için arka sensör 3 cm daha geriye konabilir: görüş 69 mm’den 99 mm’ye, sınır 0,30 m/sn’ye çıkar. Yer değişikliği olduğu için yapılmadı.
- Geri çıkma (`geri_iz.py`) kesik gazla açılmaz.

### Koruyamadığı yerler

- Kenara **çapraz** yaklaşınca köşedeki teker, ortadaki sensörden önce kenara varabilir. Yaklaşık 20°’de pay 5 cm azalır, 46° dolayında kalmaz.
- Yana kayarak düşme görülmez; yanda sensör yok.
- Hız 1’in hızı bu kadar düşünce gaz, motor sürücüsünün ölü bandında kalabilir. Araç hiç kalkmıyorsa ilk bakılacak yer burası.

## Donanım

Modelde ve elektrik listesinde hazır (26 Aralık 2026). Parça alınmadı, araca takılmadı.

| | Ön | Arka |
|---|---|---|
| Yer | ön taşıyıcı, ortadan 55 mm sağda, burundan 32 mm | arka taşıyıcı, ortadan 20 mm solda, burundan 520 mm |
| Mercek | yerden 34 mm, 30° öne | yerden 34 mm, 30° arkaya |
| Bakış ağzı | alt burun panelinde | arka tamponda |
| Fiş | ZONE_F `F_EK` | ZONE_R `R_EK` |

- **Uçlar iki kartta aynı:** 1 = 5 V (0,5 A sigortalı), 2 = GND, 3 = SDA (GPIO 35), 4 = SCL (GPIO 36). Bu hat ESP32’nin ikinci I2C’sidir: bozuk sensör ekranı ve nem sensörünü durduramaz. Adres `0x29`.
- **Modül kendi düşürücüsünü taşımalı** (VIN 5 V, SDA ve SCL 2,8–3,3 V). SDA ve SCL’si 5 V’a çekili modül alma.
- **Panelde parça yok:** sensör taşıyıcıda kalır, panel kablosuz çıkar. Ağza cam, bant ya da plastik koyma.
- **Çamur ve su** merceği kapatırsa yankı kaybolur, araç durur. Islak sürüşten sonra merceği sil.
- **Ayar:** `araclar/zifyr.json → dusme` modeldeki yeri taşır; takınca cetvelle ölçüp düzelt, sonra `opsiyon.dusme: true` yap.
- **Kart yazılımı:** **Yazıldı, ön ve arka kart için derlendi, donanımda denenmedi.** ≈ 30 ms’de bir ölçer, yankı yoksa boşluk sayar; sensör susarsa arıza verir. Masada bakılacak: modülün kimliği okunuyor mu, 6 cm’deki okuma ±5 mm içinde mi, siyah mat halı ve parlak parke. Üreticinin ince ayar tablosu ve SPAD seçimi yok; okuma oynaksa ilk eklenecek onlar

## Benzetimde deneme

`araclar/zifyr.json` içinde `opsiyon.dusme: true` yap (denemeden sonra geri al), `--sim` ile aç. Tarayıcı konsolunda:

```js
__zifyr.arka.gonder({ type: 'dusmeSim', yon: 'on', durum: 'bosluk' })   // yon: on | arka, durum: bosluk | ariza | zemin
```

Testler: `pi/tests/test_dusme.py`, `pi/bolge/masaustu/test_cekirdek.cpp`.

## Kaynaklar

1. Pololu VL53L0X: https://www.pololu.com/product/2490
2. Pololu VL6180X: https://www.pololu.com/product/2489
3. Adafruit VL53L0X kılavuzu: https://learn.adafruit.com/adafruit-vl53l0x-micro-lidar-distance-sensor-breakout
4. Ucuz modül ilanları (fiyat değişir): https://www.ebay.com/itm/162875349189 , https://www.ebay.com/itm/192033313424 , https://www.ebay.com/itm/143151513109
5. Xiaomi destek, koyu zeminde düşme sensörü: https://www.mi.com/global/support/article/KA-07748/
6. US10429851, koyu yüzeyde düşme sensörü: https://patents.google.com/patent/US10429851
