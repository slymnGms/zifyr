# Zifyr CAN protokolü (Pi ↔ bölge kartları)

Sürüm **1.1** (2026-12-22; 1.1: `PAIR` 5. bayt opsiyonlar, IR girişleri kalktı, su girişleri geldi). Kartlar: [`../elektrik/kartlar.md`](../elektrik/kartlar.md).
**Başlangıç sürümü (§ 13–14):** Pi CAN’a doğrudan bağlı değildir; ANA KART’taki ESP32-S3 (`ZONE_M`) USB ↔ CAN köprüsüdür. §§ 1–12’deki kareler aynıdır.
Kaynak kod: Pi tarafı `zifyr.py` (`ZoneLink`), kart tarafı `bolge/` (çekirdek `bolge/src/`, donanım katmanı `bolge/bolge.ino`).
İki tarafın sabitleri testle karşılaştırılır (`tests/test_can_protokol.py`): bu belge ile kod ayrışırsa kod geçerlidir.

## 1. Fiziksel katman

| | |
|---|---|
| Veri yolu | CAN 2.0B, **500 kbit/s**, 11 bit kimlik, veri karesi ≤ 8 bayt; uzak istek (RTR) ve 29 bit kimlik kullanılmaz |
| Düğümler | Pi 5 = 0 (kareleri hatta `ZONE_M` köprüsü yazar; yol B’de MCP2515, SocketCAN `can0`), `ZONE_F` = 1, `ZONE_M` = 2, `ZONE_R` = 3, servis aracı = 7 |
| Sonlandırma | 120 Ω iki uçta: `ZONE_F` ve `ZONE_R` |
| Bayt sırası | Küçük uç (little-endian). `u16` / `i16` iki bayt. Sıcaklık 0,1 °C, `0x7FFF` = sensör yok |

Pi kurulumu yalnız **yol B** için (`install.sh --kart-b`); köprüde gerekmez:

```
# /boot/firmware/config.txt  (kristal 8 MHz ise oscillator=8000000; INT pini taşıyıcı karta göre)
dtparam=spi=on
dtoverlay=mcp2515-can0,oscillator=16000000,interrupt=25

sudo ip link set can0 up type can bitrate 500000 restart-ms 100
sudo ip link set can0 txqueuelen 1000
```

`araclar/zifyr.json` → `"leds": {"transport": "can"}` ile kullanılır; 2026-12-23’ten beri varsayılan budur (`"esp32"`: eski USB ışık denetleyicisi).
`python-can` kuruluysa o, değilse ham SocketCAN soketi açılır; ikisi de açılamazsa araç çalışmaya devam eder, panelde
`U-037` görünür ve sürüş kilitlenir.

## 2. Kimlik planı

`kimlik = sınıf << 8 | işlev << 3 | düğüm` (3 + 5 + 3 bit). Küçük kimlik hatta önceliklidir; sınıf sırası öncelik sırasıdır.
Düğüm alanı: bölgeden çıkan karede gönderen, Pi’den çıkan karede hedef (0 = bütün kartlar).

| Sınıf | Kimlik | Ad | Yön | Yük | Periyot |
|---|---|---|---|---|---|
| 0 emniyet | `0x000` | `ESTOP` | herkes → herkes | neden, ayrıntı | olay (2 kez) |
| | `0x008` | `MODE_CMD` | Pi → kart | mod (0 çalış, 1 güvenli, 2 karart, 3 servis), bayrak (bit 0: acil durdurmayı kaldır) | olay |
| | `0x010` | `DRIVE_LOCK` | kart → Pi | kilit maskesi, 0 | değişince + 1 sn |
| 1 denetim | `0x100` | `HEARTBEAT` | iki yön | aşağıda | Pi 100 ms, kart 200 ms |
| | `0x108` | `SERVO_CMD` | Pi → kart | kanal, konum ‰ `u16`, hız (× 10 ‰/sn; 0 = sınırsız), zaman damgası ms `u16` | değişince + 250 ms |
| | `0x110` | `SERVO_CFG` | Pi → kart | kanal, min µs `u16`, max µs `u16`, güvenli konum ‰ `u16`, bayrak (bit 0 ters) | açılışta, isteğe bağlı |
| | `0x118` | `OUTPUT_CMD` | Pi → kart | çıkış (0 nişan LED’i, 1 IR atışı, 2 fan, 3 şarj portu halkası), değer, süre ms `u16` (0 = kalıcı) | olay |
| | `0x120` | `PARK_CMD` | Pi → hepsi | kip (0 kapalı, 1 açık, 2 yakın), kanal maskesi, menzil cm, dilim (0,1 ms), bayrak (1 dönüşümlü, 2 titreşim) | değişince + 1 sn |
| | `0x128` | `RADYO_YAY` | Pi → F | tür, 5 bayt yük (`../kapisma.md` § 2); kart imzalayıp yayımlar | 10 Hz |
| 2 olay | `0x200` | `INPUT_EVT` | kart → Pi | giriş no, değer, zaman ms `u16`, ek `u16` (ayrıldı) | olay |
| | `0x208` | `PARK_DIST` | kart → Pi | 6 × 10 bit mesafe (2 mm adım) + 4 bit sıra no (§ 11) | çevrim başına (37,5 ms) |
| | `0x210` | `RADYO` | F → Pi | tür, gönderen `u16`, 5 bayt yük (yalnız imzası tutan) | geldikçe |
| | `0x218` | `IR_VURUS` | F, R → Pi | atış kodu, sayaç, ms `u16` | geldikçe |
| 3 LED | `0x300` | `LED_BEGIN` | Pi → kart | kare no, bayrak (bit 0 anahtar kare), taban kare no, yük uzunluğu `u16`, CRC-16 | kare başına |
| | `0x308` | `LED_DATA` | Pi → kart | sıra no, 7 bayt yük | kare başına |
| | `0x310` | `LED_SYNC` | Pi → hepsi | kare no | kare başına |
| | `0x318` | `LED_FX` | Pi → kart | efekt, r, g, b, hız (0,1 Hz), ek | isteğe bağlı |
| | `0x320` | `ISIK_CMD` | Pi → kart | tek kartlı araç (§ 16): far, stop, sol, sağ, geri düzeyi 0–255 | değişince + 0,2 sn |
| | `0x328` | `ISIK_CFG` | Pi → kart | takılı kanal maskesi, kısılabilen kanal maskesi, 5 × pin (0 = varsayılan) | eşleşince, özet tutana kadar |
| 4 telemetri | `0x400` | `THERMAL` | kart → herkes | kart sıcaklığı `i16`, hava sıcaklığı `i16`, fan görev oranı 0–255, fan 0 devri / 30, fan 1 devri / 30, bayrak | 1 sn |
| | `0x408` | — | | ayrıldı (şarj durumu köprüden, § 13) | |
| | `0x410` | `SERVO_STATE` | kart → Pi | kanal, konum ‰ `u16`, hedef ‰ `u16`, bayrak (1 hareketli, 2 güvenli konumda) | kanal başına 0,5 sn |
| | `0x418` | `INPUT_STATE` | kart → Pi | giriş bitleri `u16`, kilit maskesi | 1 sn |
| | `0x420` | `LED_STAT` | kart → Pi | gösterilen kare no, mod, iyi kare `u16`, bozuk kare `u16`, son sn’deki kare, atılan gönderim | 1 sn |
| | `0x428` | `PARK_STAT` | kart → Pi | sağlam kanal maskesi, kirli maskesi, gürültü, ortalama çınlama (10 µs), çevrim sayacı `u16`, atılan ölçüm, takılı kanal maskesi | 1 sn |
| | `0x430` | `PANEL_STAT` | kart → Pi | takılı panel maskesi, izlenen panel maskesi, kit (yalnız arka kart; § 12) | değişince + 1 sn |
| | `0x438` | `ISIK_STAT` | kart → Pi | kurulan kanal maskesi, istenen maske, hata (1 pin uygun değil, 2 iki kanal aynı pinde), ayarın CRC-16’sı `u16` | değişince + 1 sn |
| | `0x440` | `RADYO_DURUM` | F → Pi | bayrak (1 ayarlı, 2 düğme duyuluyor, 4 basılı, 8 kesik, 16 pil), STOP kipi, son ses 10 ms (255 yok), ayarın CRC-16’sı `u16`, alınan, geri çevrilen | değişince + 250 ms |
| 5 arıza / ekran | `0x500` | `DTC_EVT` | kart → Pi | kod `u16`, durum, tekrar sayısı, değer `i16`, zaman sn `u16` | değişince; etkin kodlar 1 sn’de bir sırayla |
| | `0x508` | `DTC_CMD` | Pi → kart | komut (1 hepsini bildir, 2 tek kodu sil, 3 kayıtlıları sil), kod `u16` | olay |
| | `0x510` | `DISP_LINE` | Pi → ön | satır << 4 \| parça, 7 bayt UTF-8 | değişince + 1 sn |
| 6 yönetim | `0x600` | `HELLO` | kart → Pi | protokol büyük, küçük, yazılım 3 bayt, donanım, bölge, sıfırlama nedeni | eşleşene kadar 0,5 sn |
| | `0x608` | `CAPS` | kart → Pi | piksel, segment, servo, giriş sayısı, harita CRC-16, özellik bitleri `u16` | `HELLO` ile |
| | `0x610` | `PAIR` | Pi → kart | protokol büyük, küçük, oturum, sonuç (0 kabul, 1 sürüm uyuşmuyor, 2 unut ve yeniden tanış), **opsiyon maskesi**, ek opsiyon maskesi (§ 14) | cevap |
| | `0x618` | `PARAM_SET` | Pi → kart | anahtar (1 fan eğrisi sıcaklığı, 2 görev oranı, 3 histerezis, 4 / 5 park yankı eşikleri, 6 çınlama sınırı × 10 µs), sıra, değer `i16` | isteğe bağlı |
| | `0x620` | `RESET` | Pi → kart | `0xB7 0x4D` | servis |
| | `0x628` | `RADYO_CFG` | Pi → F | parça 0: kimlik `u16`, kanal, kip · 1–5: iki anahtarın 32 baytı · 15: 36 baytın CRC-16’sı, uygular | özet tutana dek 0,5 sn’de bir |
| 7 teşhis | `0x700`, `0x708` | — | | ayrıldı (servis aracı, ileride ISO-TP benzeri soru-cevap) | |

Öncelik gerekçesi: acil durdurma ve mod komutu her şeyin önüne geçer; kalp atışı ve servo komutları LED akışının
araya girmesinden etkilenmez (LED karesi 126 çerçeveye kadar çıkabilir, ama her çerçeve arasında daha öncelikli
kimlik hattı alır: en kötü gecikme bir çerçeve ≈ 0,27 ms); telemetri ve arıza kodları LED’den sonra gelir, kaybı zararsızdır
(hepsi periyodik yenilenir).

### Kalp atışı

| Bayt | Pi (`0x100`) | Kart (`0x101`–`0x103`) |
|---|---|---|
| 0 | sıra no | sıra no |
| 1 | durum: 0 açılıyor, 1 çalışıyor, 2 servis, 3 kapanıyor | durum: 0 `BOOT`, 1 `WAIT`, 2 `RUN`, 3 `SAFE`, 4 `SERVICE`, 5 `BLACKOUT`, 6 `ESTOP` |
| 2 | bayrak: 1 sürüşe hazır, 2 kilitli, 4 park, 8 acil durdurma | bayrak: 1 anahtar kare istiyor, 2 etkin arıza kodu var, 4 eşleşmiş, 8 acil durdurma, 16 sürüş izni açık, 32 LED’i kendi çiziyor |
| 3 | sürüş modu | kilit maskesi: 2 burun kaputu açık, 4 orta kaput açık, 32 kart çok sıcak, 128 acil durdurma |
| 4 | oturum no | gösterdiği son LED karesinin no’su |
| 5–7 | Pi saati, ms, 24 bit | oturum no, CAN hata sayacı, çalışma süresi sn (255’te durur) |

Pi saati servo komutlarındaki zaman damgasının dayanağıdır: kart, damgası 500 ms’den eski komutu uygulamaz
(kuyrukta beklemiş bir “yüzgeci aç” komutu geç gelip yanlış anda çalışmasın).

## 3. LED akışı: kare hızı hesabı ve seçilen yöntem

288 piksel × 3 bayt = **864 bayt**. Bölgelere dağılım (tablo `kablo-demeti.md` ile aynı, testle denetlenir):

| Kart | Çıkış | Düz indeks | Piksel | Ters | Bölüm |
|---|---|---|---|---|---|
| `ZONE_F` | `LED0` | 0–69 | 70 | — | V bandı 52 + hava girişi 18 |
| `ZONE_M` | `LED0` | 70–125 | 56 | — | kaput V yarıkları |
| | `LED1` | 126–161 | 36 | — | sol solungaç + etek |
| | `LED2` | 202–237 | 36 | evet | sağ etek + solungaç |
| `ZONE_R` | `LED0` | 238–287 | 50 | — | stop bandı |
| | `LED1` | 162–181 | 20 | — | sol yüzgeç |
| | `LED2` | 182–201 | 20 | evet | sağ yüzgeç |

“Ters”: şerit aralığın sonundan beslenir; çevirmeyi kart yapar (`harita.h` → `fillPort`), Pi mantıksal sırayla yollar.
Kart `CAPS` içinde kendi tablosunun CRC-16’sını bildirir; Pi’ninkiyle uyuşmazsa o karta kare gönderilmez (`U-036`),
yanlış LED’in yanması yerine kartın kendi deseni kalır.

### Ham akış sığmıyor

Bir CAN veri karesi `47 + 8n` bit + bit doldurma (en kötü `(34 + 8n − 1) / 4`) tutar: 8 baytlık kare 111–135 bit.
Kare başına 1 bayt sıra no + 7 bayt veri taşınırsa:

| | |
|---|---|
| Veri kareleri | ⌈210 / 7⌉ + ⌈384 / 7⌉ + ⌈270 / 7⌉ = 30 + 55 + 39 = **124** |
| + 3 başlangıç + 1 gösterim | 128 kare ≈ 14 130 bit (doldurmasız) … **17 180 bit** (en kötü) |
| 30 kare/sn | 424 … 515 kbit/s = hattın **%85 … %103**’i |
| Bandın yarısıyla | en kötü durumda ≈ **14 kare/sn** |

Yani sıkıştırmasız 30 kare/sn 500 kbit/s’ye sığmaz; sığsa bile kalp atışı, servo ve telemetriye yer kalmaz.

### Seçenekler

| | A. Ham akış | B. Efekt motoru kartta | C. Fark + koşu akışı (**seçilen**) |
|---|---|---|---|
| Pi ne yollar | her kare 864 bayt | efekt no + parametre, arada seyrek piksel | yalnız değişen pikseller, koşu (run-length) olarak |
| Bant | %86–105 | ≈ %1 | sahneye göre %0,5–44 (ölçüm aşağıda) |
| Tek doğru kaynak | Pi | **iki kopya**: `LightShow` Python’da + aynısı C++’ta, üç kartta | Pi (`LightShow.encode()` aynen) |
| Hat başına akım sınırı | Pi’de | kartta yeniden yazılır; hat A / B iki karta yayıldığı için kartlar birbirinin akımını bilemez | Pi’de, ESP32 yoluyla bayt bayt aynı |
| Panel “Işıklar” (piksel boyama, hazır modlar, bölge efektleri) | çalışır | her özellik aygıt yazılımına da eklenir, üç kart yeniden yüklenir | çalışır, kart yazılımı değişmez |
| Kartlar arası eşzamanlılık | `SYNC` ile | saat eşitleme + faz kayması sorunu | `SYNC` ile, yırtılma yok |
| En kötü sahne (her piksel her karede değişir) | 14 kare/sn | etkilenmez | 14–15 kare/sn’ye düşer, bütçeyi aşmaz |
| Pi susarsa | kart kendi desenine geçer | kart devam eder | kart kendi desenine geçer |

**Seçim: C, B’nin küçük bir parçasıyla.** Pi tek doğru kaynak olarak kalır; kartta yalnız Pi’siz durumlar için küçük bir
yerel desen motoru vardır (açılış, güvenli durum, servis, acil durdurma, karartma) ve `LED_FX` ile Pi isterse bant
harcamadan bir karta basit efekt verebilir (sabit, nefes, yanıp sönme, kovalama, şerit denemesi). B’yi tam uygulamak
bugün çalışan ışık mantığının (sahneler, öncelikler, kullanıcı ayarları, akım sınırı) ikinci bir kopyasını C++’ta
yazıp iki kopyayı sonsuza kadar eş tutmak demekti; ölçüm bunun gerekmediğini gösteriyor.

> `kablo-demeti.md`’nin son paragrafı “bölge kartları efektleri yerelde üretir” diyor (B). O cümle ham akışın sığmadığı
> hesabına dayanıyor; hesap doğru, ama fark + koşu akışıyla olağan sahneler 30 kare/sn’de bandın yarısından azını
> kullanıyor. Donanım açısından fark yok (aynı kart, aynı hat). Karar kullanıcıda; B istenirse protokolde yeri hazır
> (`LED_FX` + `PARAM_SET`), eksik olan efektlerin C++ karşılığıdır.

### Aktarım

1. Pi her karede `encode()` çıktısını bölgelere böler ve her bölge için iki yük hazırlar: **anahtar** (siyahtan başlayan
   koşular) ve **fark** (kartın gösterdiği son kareden farklı pikseller); kısa olan gider.
2. Koşu: `[başlangıç, başlık, veri…]`. Başlık bit 7 = dolgu (tek RGB, `sayı` piksele yayılır), bit 0–6 = `sayı − 1`.
   Dolgu değilse `sayı` × 3 bayt gelir. Bölge içi indeks 0–127 tek bayta sığar.
3. Bölge başına `LED_BEGIN` (kare no, anahtar mı, hangi karenin üstüne, uzunluk, CRC-16/CCITT-FALSE) + `LED_DATA` kareleri.
   Değişmeyen bölgeye hiçbir şey gitmez.
4. Hepsi bitince tek `LED_SYNC` (kare no): kartlar hazırladıkları kareyi **aynı anda** gösterir.
5. Kart sıra, uzunluk, CRC ya da taban kare uyuşmazlığında kareyi atar, eldeki görüntüyü korur ve kalp atışında
   “anahtar kare istiyor” bayrağını kaldırır (hemen ek bir kalp atışı yollar). Pi ayrıca kalp atışındaki “gösterilen
   kare no” kendi son gönderdiği değilse (`SYNC` kaybolmuş) anahtar kare yollar. Her 2 sn’de bir, bölgeler arasında
   kaydırılmış düzenli anahtar kare gider (`keyframe_s`).
6. **Bant bütçesi**: jeton kovası, `led_budget` × bit hızı (varsayılan %50), kapasite 0,15 sn. Kare bütçeye sığmıyorsa
   **atlanır**; sıradaki denemede o anki en yeni kare gider (eskiyen kare kuyruklanmaz). Böylece en kötü sahnede bile
   kalp atışı, servo ve telemetriye hattın yarısı kalır.

### Ölçüm (gerçek `LightShow` sahneleri, `python3 -m tests.test_can_yuk`)

| Sahne | Kare/sn | CAN kare/sn | Hat yükü | Atlanan |
|---|---|---|---|---|
| Bekleme (duran araç, nefes) | 30,0 | 807 | %20,9 | 0 |
| Seyir 2,4 m/sn, far açık | 29,5 | 265 | %6,5 | 0 |
| Turbo 4 m/sn | 30,0 | 1 702 | %45,0 | 0 |
| Acil fren | 30,0 | 229 | %5,5 | 0 |
| Park | 1,5 | 21 | %0,5 | 0 |
| Kilitli (kırmızı tarayıcı) | 30,0 | 272 | %6,7 | 0 |
| Bütün bölgeler renk döngüsü (kullanıcı ayarı) | 15,0 | 1 932 | %51,6 | 480 / 4 sn |
| Gürültü: her piksel her karede (kuramsal en kötü) | 14,8 | 1 928 | %51,4 | 471 / 4 sn |
| Aynısı, bütçe %70 | 20,8 | 2 708 | %72,2 | 312 / 4 sn |

30’un altındaki “kare/sn” değerleri atlanan kare değil, **değişmeyen** karedir (gönderilecek fark yok). Ölçüm benzetilmiş
hatta, çerçeve bitleri en kötü doldurmayla sayılarak yapıldı; gerçek donanımda doğrulanmadı (bkz. Açık konular).

**Köprüyle** orta bölgenin 128 pikseli hatta çıkmaz (292 piksellik eski düzenle ölçüldü): bekleme %10,1 · seyir %0,7 · turbo **%15,8** · acil fren %1,3 ·
renk döngüsü 26,8 kare/sn · gürültü **26,0** kare/sn (%52) · gürültü, bütçe %70: 30 kare/sn (%60).

## 4. Eşleşme, sürüm, zaman aşımı, güvenli durum

**Açılış ve eşleşme.** Kart açılınca `WAIT` durumundadır (V bandının ortasında nefes alan iki piksel) ve 0,5 sn’de bir
`HELLO` + `CAPS` yollar. Pi protokolün büyük sürümünü ve harita CRC’sini denetler, `PAIR` ile oturum numarasını verir;
kart `RUN`’a geçer ve ilk anahtar kareyi ister. Pi yeniden başlarsa yeni oturum numarasıyla `PAIR` (sonuç 2) yayınlar,
kartlar yeniden tanışır. Büyük sürüm farklıysa kart eşleşmez (`U-035`, sürüş kilitli); küçük sürüm farkı uyumludur
(bilinmeyen kimlik ve fazla bayt yok sayılır).

**Zaman aşımları.**

| Olay | Süre | Sonuç |
|---|---|---|
| Kart Pi’nin kalp atışını duymuyor | 600 ms (ESP32 ışık denetleyicisindeki süreyle aynı); yeni eşleşen kart ilk atışı da bu kadar bekler, o ana kadar `SAFE`’tedir ama kod yazmaz | Kart `SAFE`: aşağıdaki tablo; `U-022` |
| Pi bir kartın kalp atışını duymuyor | 1 sn | Kart çevrimdışı: `U-031` / `U-032` / `U-033`, sürüş kilitli (`offline_locks_drive`), öbür kartlar çalışmaya devam eder |
| Servo komutunun damgası | > 500 ms eski | Komut atılır |
| Ekran satırı yenilenmedi | 3 sn | Ön kart kendi satırlarına döner |
| Fan tam güç isteği (`OUTPUT_CMD`) | 3 sn | Kart kendi eğrisine döner |

**Güvenli durum** (`SAFE`: Pi sustu ya da `MODE_CMD` 1):

| | Davranış |
|---|---|
| LED | Park / uyarı deseni, ESP32 denetleyicisindekiyle aynı renkler: V bandı beyaz %15, hava girişi amber 1 Hz, stop bandı kırmızı %25, kaput / yanlar / yüzgeçler sönük |
| Servolar | Güvenli konuma 1500 ‰/sn hızla döner (tam yol ≈ 0,7 sn, ani hareket yok): yüzgeçler park (0), hava freni kapalı (0, vardıktan sonra sinyal kesilir), burun kalkanı yukarıda (kamera açık) |
| Çıkışlar | Nişan LED’i ve IR tabancası kapalı; fan kendi eğrisinde çalışmaya devam eder |
| Sürüş | Orta kart “sürüş izni” çıkışını düşürür (aşağıdaki öneri); Pi tarafında `Pilot` gazı zaten kendi bekçisiyle keser |
| Ekran | `GÜVENLİ DURUM` + en önemli arıza kodu |
| Dönüş | Pi’nin kalp atışı gelince kendiliğinden `RUN`; kart anahtar kare ister, Pi servo hedeflerini yeniden yollar |

Pi düzgün kapanırken ışıkları 0,5 sn’de söndürür ve `MODE_CMD` 2 (karart) yollar: kartlar güvenli desene geçmeden
sönük bekler, `U-022` üretmez. **Acil durdurma** (`ESTOP`, herhangi bir düğüm): bütün kartlar `ESTOP`’a geçer
(park lambası, stop 2 Hz), Pi aracı kilitler; yalnız Pi’den `MODE_CMD` bayrak 1 ile (panel: “Acil durdurmayı kaldır”) kalkar.

**Sürüş izni hattı (`DRIVE_EN`, `ZONE_M` GPIO 47).** Direksiyon ve ESC darbesini ESP32 üretir, 74AHCT125 tamponundan çıkar; tamponun
`OE`’si bu hattadır (10 kΩ yukarı = kapalı). Ayrıntı § 13. `CHG_PRESENT` aynı hattı donanımdan da kapatır.

**Sürüş kilidi nedenleri** (herhangi biri varsa gaz 0, direksiyon serbest): burun kaputu açık, orta kaput açık, bir
kart çok sıcak (> 75 °C), bir kart çevrimdışı ya da uyumsuz, acil durdurma, **şarj kablosu takılı**, servis modu,
**bir karttan 200 ms park ölçümü gelmemesi** (`park_sensors.timeout_locks_drive`), **araç kapalı** (Başlat / Durdur).
Fişin “takılı” pimini ANA KART okur ve köprüden yollar (yol B’de `can.charge.present_pin`); evre INA226’dan çıkarılır.

**Başlat / Durdur.** Güç durumu Pi’dedir (`off → boot → on → (stopping →) shut → off`, `3d.html` ile aynı). `on` dışında
gaz ve direksiyon 0, kalp atışında `LOCKED` bayrağı, ışıklar kilit nabzında, kalkan inik. Panel düğmesi, oyun kolunun
Start’ı ve burun kaputundaki ana düğmenin **kısa basışı** aynı durumu yönetir (2 sn basılı: kilit, değişmedi). Hareket
hâlinde Durdur önce aracı durdurur (`stopping`: ileri giderken ESC freni). Açılış gösterisi `power.show` ile kapatılır.

## 5. Servolar, girişler, sıcaklık ve fan

Hepsi opsiyoneldir ve başlangıçta kapalıdır (§ 14): kapalı kanala komut gitmez, gelirse kart yok sayar, darbe üretmez.
Direksiyon bu tabloda değildir (§ 13).

| Kart | Kanal | Ad | Güvenli konum |
|---|---|---|---|
| `ZONE_F` | `SRV0` | `shield` burun kalkanı | 0 (yukarıda) |
| `ZONE_R` | `SRV0` | `airbrake` hava freni | 0 (kapalı), vardıktan sonra serbest |
| `ZONE_R` | `SRV1`, `SRV2` | `fin` sol / sağ yüzgeç | 0 (park), tutulur |
| `ZONE_R` | `SRV3` | `charge_flap` şarj kapağı | **olduğu yerde kalır** (fiş takılıyken kapanıp fişe çarpmasın) |

Konum 0–1000 ‰, darbe 1000–2000 µs (`SERVO_CFG` ile değişir). Pi kuralları `3d.html` (`mechAuto`) ile aynı: yüzgeç
hızla açılır; kalkan park / kilit / araç kapalıyken iner; **hava freni** 3 m/sn üstünde sert frende (gaz ≤ −0,5 ya da
asistan fren / dur) açılır, fren bırakılınca (gaz > −0,2 ve asistan freni yok) ya da 1 m/sn altında kapanır
(`araclar/zifyr.json → airbrake`; saf işlev `airbrake_rule`). Şarj kapağı panelden açılır / kapanır; fiş takılıyken açık kalır.

**Şarj portu ışık halkası** (`ZONE_R LED0` zincirinin son 8 pikseli, stop bandından sonra; 288 piksellik sıranın **dışında**, LED akışına ve
harita CRC’sine girmez). Pi durumu `OUTPUT_CMD` çıkış 3 ile yazar (3 sn ömürlü, sn’de bir yeniler); deseni kart üretir:

| Değer | Durum | Renk |
|---|---|---|
| 0 | fiş yok | sönük; şarj kapağı açıksa (`charge_door`) kart kendiliğinden beyaz yakar |
| 1 | kapak açık | beyaz |
| 2 | bağlandı (akım yok) | mavi |
| 3 | şarj ediyor | yeşil nabız (2 sn) |
| 4 | doldu / sınıra ulaşıldı | sabit yeşil |
| 5 | hata | amber |

Şarj durumu (`ChargeMonitor`): akım > 0,1 A şarj ediyor (gerilim < 12,45 V sabit akım, üstü sabit gerilim); akım < 0,1 A
ve gerilim ≥ 12,5 V doldu; gerilim > 12,65 V, hücre ortalaması < 3,0 V ya da sıcaklık 0–45 °C dışı hata (`P-073`).
Durum 2 sn sürerse geçerli olur. Şarj sınırı (55 / 80 / 100, panelden; kalıcı) yalnız **bildirimdir**: araçta şarj
devresi olmadığı için Pi harici şarj cihazını durduramaz, sınıra gelince “Sınıra ulaşıldı, fişi çek” der.

No 0 dışındaki girişler opsiyoneldir (`kapak_algi`, `su`); kapalıyken pim okunmaz, olay ve kod üretilmez.

Girişler (`INPUT_EVT`; düğme: 1 kısa basış, 2 = 2 sn basılı; algılayıcı: 1 açık, 0 kapalı; 30 ms titreşim süzgeci):

| No | Ad | Kart | Etki |
|---|---|---|---|
| 0 | `master` ana anahtar düğmesi | F (`BTN0`) | kısa basış: Başlat / Durdur; 2 sn: araç kilitlenir (kilidi açmak panelden) |
| 2 | `nose_hood` | F (`LID0`) | `B-062`, sürüş kilidi |
| 3 | `body_hood` | M (`LID0`) | `B-060`, sürüş kilidi |
| 4 | `deck` | M (`LID1`) | `B-061` uyarı |
| 5 | `rear_hatch` | R (`LID0`) | `B-063` uyarı |
| 6 | `charge_door` | R (`LID1`) | `B-064` bilgi |
| 9, 10 | `wet_l`, `wet_r` | M (`WET0`, `WET1`) | `B-070`, `B-071` uyarı |
| 1, 7, 8 | — | | ayrıldı |

**Sıcaklık ve fan** (`havalandirma.md` § 6 ile uyumlu; karar kartta, Pi sussa da çalışır). Her kart `THERMAL` karesini
herkese yayınlar ve öbür kartlarınkini dinler:

| Kural | Fan görev oranı |
|---|---|
| Hava farkı (arka çıkış − orta giriş) < 4 °C ve kart < 45 °C | %0 |
| Hava farkı 4 → 12 °C | %30 → %100 doğrusal; 2 °C’nin altında kapanır |
| Kartın kendi sıcaklığı 45 / 58 / 70 °C | %30 / %70 / %100 (3 °C histerezis) |
| Herhangi bir kart ≥ 70 °C, ya da bir fan dönmüyor (≥ %30’da 3 sn devir yok) | %100 |
| Pi > 70 °C (Pi `OUTPUT_CMD` fan 255, 3 sn ömürlü; 65 °C’de bırakır) | %100 |
| Sıcaklık sensörü yok | %60 (emniyet) + `P-08x` |

**2. tur (2026-12-22):** emiş fanı ve giriş SHT40 ön karttan **orta karta** taşındı (`ZONE_M FAN0`, `I2C0`, kontak
`K_FAN`). Ön kartta fan yok (görev oranını hep 0 bildirir, devir alanları boş); arka kartın `FAN0`’ı yedek. `THERMAL`
karesinin hava alanı: orta kartta giriş, arka kartta çıkış havası. Köprü kanalı takılı değilse (`K_FAN`, § 12) orta
kart “fan dönmüyor” üretmez. Hava sensörü (SHT40) takılı değilse yalnız kart NTC’si kuralları çalışır. Kart 60 °C’de uyarı, 75 °C’de kritik + sürüş
kilidi (70 °C’ye inince kalkar). Çıkış havası 45 °C’yi geçince Pi parlaklık tavanını her 1 °C için %10 indirir (en az
%40, `P-072`). SHT40 kapalıyken bunun yerine en sıcak bölge kartının NTC’si kullanılır: 62 °C üstünde her 1 °C için %5, kod yok. Tavan akım sınırından sonra, bütün piksellere orantılı uygulanır.

## 6. Arıza kodları

`H-NNN` biçimi `u16` olarak taşınır: üst 2 bit harf (P 0, C 1, B 2, U 3), alt 10 bit sayı. Durum baytı: bit 0 etkin,
bit 1 kayıtlı, bit 2–3 önem (0 bilgi **B**, 1 uyarı **U**, 2 kritik **K**). Kart 16 kod saklar; etkin kodları 1 sn’de bir
sırayla yeniden bildirir (Pi 15 sn yenilenmeyen kodu düşürür). “Kayıtlı kodları sil” yalnız nedeni geçmiş kodları siler.

`kapaklar.md` § 6’daki 27 kodun tamamı Pi’deki tabloda aynı önemle durur (testle denetlenir). Bölgesel mimariyle
**eklenen** kodlar (`kapaklar.md`’ye işlenmedi, o belge bu görevin yazma alanı dışında):

| Kod | Önem | Anlam | Üreten |
|---|---|---|---|
| `P-061` / `P-062` / `P-063` | U | Ön / orta / arka kart sıcak (> 60 °C) | kart |
| `P-064` / `P-065` / `P-066` | K | Ön / orta / arka kart çok sıcak (> 75 °C): sürüş kilitli | kart |
| `P-067` / `P-068` / `P-069` | U | Ön / orta / arka fan dönmüyor (değer: duran fanların bit maskesi) | kart |
| `P-021` | U | Aşırı akım: güç kartı ısınmasın diye gaz kısıldı (§ 15) | Pi |
| `P-013` | K | Pil çok sıcak (≥ 60 °C, 55 °C’nin altına inene kadar): sürüş kilitli | Pi |
| `P-053` | K | Şarj fişi takılıyken motor güç anahtarı 5 sn’dir kapanmıyor: pili ayır | Pi (GÜÇ KARTI P3) |
| `P-054` | K | Sürüş kapalıyken motor akım çekti: güç kesiliyor (`koruma.kacak`, kapalı gelir) | ana kart |
| `P-055` | K | Darbe kesildiği hâlde ESC’nin gücü ve BEC’i 5 sn sürüyor: acil durdurmanın bağımsız yolu çalışmıyor (`bolge/src/acil.h`) | ana kart |
| `P-071` | B | Şarj kablosu takılı: sürüş kilitli | Pi |
| `P-072` | B | Çıkış havası sıcak (> 45 °C): LED parlaklığı kısıldı | Pi |
| `P-073` | U | Şarj hatası: gerilim ya da sıcaklık sınır dışı, fişi çek | Pi |
| `C-011` | K | Direksiyon sıkıştı: servo zorlanıyor (sürerken; `koruma.servo_akimi`, kapalı gelir). `C-010` da artık ana karttan gelir | ana kart |
| `C-061`…`C-064` | U | Ön park sensörü F1…F4 yanıt vermiyor | kart; Pi (zaman aşımında dördü birden) |
| `C-065`…`C-068` | U | Yan park sensörü SFL, SRL, SRR, SFR yanıt vermiyor | kart; Pi |
| `C-069`…`C-072` | U | Arka park sensörü R1…R4 yanıt vermiyor | kart; Pi |
| `C-081` / `C-082` | U | Ön / arka düşme sensörü ölçmüyor: hız düşük (`dusme` opsiyonu) | Pi |
| `C-055` / `C-056` | B | Ön kameranın / park kamerasının camı kirli (`../kamera-temizligi.md`) | Pi |
| `C-073` / `C-074` | B | Tampon / yan park sensörü kirli ya da ıslak (5 sn uzun çınlama) | kart |
| `B-065` / `B-066` / `B-067` | B | Ön / orta / arka panel takılı değil (arıza değil; § 12) | kart |
| `P-080` / `P-081` / `P-082` | U | Ön / orta / arka sıcaklık sensörü yok | kart |
| `B-062` | U | Burun kaputu açık: sürüş kilitli | kart |
| `B-063` | U | Arka servis kapağı açık | kart |
| `B-064` | B | Şarj kapağı açık | kart |
| `B-070` / `B-071` | U | Sol / sağ alt tabanda su (`su` opsiyonu) | kart |
| `P-012` | U | Pil sıcak (> 55 °C) | Pi (köprüdeki pil NTC’si) |
| `U-031` / `U-032` / `U-033` | K | Ön / orta / arka bölge kartı yanıt vermiyor | Pi |
| `U-034` | U | CAN hata sayacı yüksek ya da hat kapandı (bus-off) | kart |
| `U-035` | K | Bölge kartı protokol sürümü uyuşmuyor | Pi |
| `U-036` | U | Bölge kartının LED haritası uyuşmuyor (o karta kare gitmez) | Pi |
| `U-037` | K | ANA KART USB’de yok (yol B: CAN arayüzü açılamadı) | Pi |
| `U-038` | U | Işık çıkışı kurulamadı: lambalar yanmaz (kart yazılımı `zone_m_tek` değil ya da pin reddedildi; § 16) | Pi |

Var olan kodlardan kartların ürettikleri: `U-022` (Pi yanıt vermiyor), `B-060`, `B-061`. `C-021`…`C-024` (eski dört
HC-SR04 sonar) artık üretilmez; `kapaklar.md` tablosunda durdukları için Pi’deki tabloda “kullanım dışı” notuyla kaldı.

## 7. Teşhis ekranı

0,91″ SSD1306 (128 × 32) iki satır gösterir. Protokol 4 satır × 28 bayt UTF-8 taşır (`DISP_LINE`, satır başına 4 parça);
ön kart bunları iki sayfa hâlinde 3 sn’de bir dönüşümlü gösterir (21 harf sığar, fazlası kırpılır):

| Sayfa | Satır | Pi çalışırken | Pi yokken (kartın kendi yazdığı) |
|---|---|---|---|
| 1 | 0 | `11,4 V  %78` | `ZIFYR  v0.1.0` |
| | 1 | `GARAJ` / `PARK` / `KİLİTLİ` / `KAPALI` / `SÜRÜŞ KİLİTLİ` / `SERVİS MODU` | `Pİ BEKLENİYOR` / `GÜVENLİ DURUM` / `ACİL DURDURMA` |
| 2 | 2 | hız, ya da ilk kilit nedeni | `36,5 °C  FAN %30` |
| | 3 | en önemli arıza kodu + metni, ya da `KOD YOK` | en önemli kod + kısa metin |

Ana anahtar düğmesinin halka LED’i: çalışırken sürekli, güvenli durum / acil durdurmada 2 Hz, eşleşmeden önce yavaş.
Ön ve arka kartın USB-C’si: `?` sorusuna `BATBOLGE F proto 1.1 …` cevabı.

## 8. Yapılandırma (`config.json` ve araç profili `araclar/zifyr.json`)

`ilk_deneme` `config.json`’da, araca özel olanlar ([`araclar/README.md`](araclar/README.md)) profildedir.

| Anahtar | Varsayılan | Anlam |
|---|---|---|
| `ilk_deneme` | `acik` false, 0,12 / 0,12, F M R | park sensörsüz ilk sürüş kipi (§ 15). `kartlar`: araçta gerçekten olan kartlar |
| `olculdu` | `{}` | ölçülen değerler ve tarihleri; `--olc` / `--yaz` doldurur (§ 15) |
| `kit` | `"yok"` | `guc`, `hiz`, `gizlilik`: `hiz` arka, `gizlilik` ön ve arka park sensörlerini kapatır, o yön kör sayılır |
| `esc_ac` | `"role"` | ESC’yi GÜÇ KARTI rölesi açar; `"elle"`: röle hiç basmaz |
| `kol_sessizlik_s` | 2,0 | gaz basılıyken koldan bu süre olay gelmezse gaz kesilir |
| `leds.transport` | `"can"` | `"can"`: bölge kartları. `"esp32"`: eski USB ışık denetleyicisi |
| `opsiyon` | hepsi `false` | § 14 |
| `can.interface`, `can.bridge_port` | `"kopru"`, `"auto"` | ANA KART USB köprüsü. Yol B: `"socketcan"` (`python-can` varsa onun arayüz adı) |
| `can.channel` | `"can0"` | yalnız yol B |
| `can.bitrate` | 500000 | Yalnız yük hesabı için; hattın hızı `ip link` ile ayarlanır |
| `can.led_fps` | 30 | En yüksek kare hızı |
| `can.led_budget` | 0.5 | LED akışına ayrılan bant payı |
| `can.keyframe_s` | 2.0 | Düzenli anahtar kare aralığı |
| `can.offline_locks_drive` | `true` | Bir kart çevrimdışıyken sürüş kilitlensin mi |
| `can.charge` | `present_pin` null | fiş pimi (BCM, yalnız yol B), `active_low`, `current_sign`, eşikler (`charging_a`, `cv_v`, `full_v`, `fault_v`, `cell_min_v`, `cell_max_v`, `temp_min_c`, `temp_max_c`), `limit_pct` / `limits`, `temp_zone`, `settle_s` |
| `sonars` | 12 sensör | `id`, `zone`, `ch`, `f` / `r` / `z` (m), `a` (derece), `tilt`. Eski `trig` / `echo` biçimi reddedilir |
| `park_sensors` | 1,5 m, 12,5 ms, 0,2 sn | `range_m`, `slice_ms`, `timeout_s`, `timeout_locks_drive`, `alternate`, `jitter`, `duzelt_m` (her ölçümden düşülür, 0,035), `ring_limit_us` (null: kartın 1800 µs’si) |
| `assist` | — | `stop_m`, `soft_mps2`, `firm_mps2`, `esc_brake_mps2`, `coast_mps2`, `range_m`, `sensor_cone_deg`, `wall_tol_m`, `warn_m`, `side_warn_m`, `turn_deg` |
| `power` | açık başlar, gösteri açık | `start_locked`, `show`, `boot_s`, `wake_s`, `shut_s` |
| `dusme` | yoksa varsayılan | düşme sensörünün yeri ve eşiği (`../dusme-algilama.md`) |
| `nobet` | yoksa varsayılan | nöbet eşikleri, kayıt ve pil sınırı (`../nobet-modu.md`) |
| `airbrake` | 3 / 1 m/sn | `on_mps`, `off_mps`, `brake_t`, `release_t` |
| `can.segments` | — | Verilmezse yukarıdaki tablo; değişirse `bolge/src/harita.h` ile birlikte değişmeli |

`python3 zifyr.py --sim` ile `transport: "can"` seçilirse üç kart süreç içinde benzetilir (panelde “Bölgeler” dolar).
`python3 zifyr.py --check` CAN arayüzünü ve üç kartın eşleşmesini de denetler.

## 9. Eski ESP32-S3 ışık denetleyicisi

Model tablosuna göre kalktı; işi üç bölge kartına dağıldı. Kart aynı MCU olduğu için (ESP32-S3) boşa çıkan modül bir
bölge kartının prototipi olarak kullanılabilir: yanına 3,3 V CAN alıcı-verici (SN65HVD230) eklenir, `bolge.ino`
`-DZONE_M` ile yüklenir (4 veri çıkışından 3’ü yeter). `pi/esp32/zifyr_leds` ve `leds.transport: "esp32"` yolu
silinmedi; varsayılan artık `"can"`. Eski yola dönmek için ayar **ve** direksiyon ile ESC telleri birlikte değişir.

## 10. Açık konular

- `bolge.ino` üç kart için de gerçek ESP32-S3 araç zinciriyle derlendi (2026-12-23), ama hiçbir karta yüklenmedi ve
  **kartta denenmedi**. Çekirdek (`bolge/src/`) ayrıca masaüstünde derlenip test edildi.
- İlk kurulum ve ölçümler: [`bolge/masa-denemesi.md`](bolge/masa-denemesi.md) (hazır modüller), betik `tools/masa_olcum.py`.
- Gaz gecikmesi hedefi (< 5 ms) yalnız USB + kart işlemesidir; 50 Hz darbe 0–20 ms, Pilot çevrimi 0–20 ms daha ekler.
- GPIO numaraları (`bolge/pinler.h`) öneridir; kart şeması çizilince güncellenir.
- IR tabancası gönderimi yazıldı (`OUTPUT_CMD` 1 = tek atış, `bolge/src/ir.h`: 38 kHz, NEC 32 bit, adres `0x5A`, en sık 0,2 sn). LED’le denenmedi. Panelde düğmesi yok; WebSocket `fire` / `aim`. IR alıcı ve vuruş mantığı kaldırıldı.
- Köprünün gerçek USB gecikmesi ve MCP2515’siz CAN yükü araçta ölçülmedi; bekçi zamanlayıcı Arduino çekirdeği 3.x’te 500 ms, 2.x’te 1 sn.
- Yalnız yol B: MCP2515’in 3 gönderme arabelleği turbo sahnesindeki ≈ 1 650 kare/sn’yi taşımayabilir.
- Filtre dolu uyarısı yok.
- **En uzun döngü turu:** ZONE_M’nin dış bekçisi ≈ 0,22 sn’dir (hesap). Yonga yalnız yükselen
  kenarda yenilenir ve kart düzeyi turda bir çevirir: kenar iki turda bir gelir, **bir turun payı ≈ 0,11 sn’dir**. `FastLED.show()` ≈ 4 ms (T).
  Takılı I2C hattı tur başına en çok bir süre aşımı (10 ms) ekler, susan yonga 1 sn dinlendirilir (`bolge/src/i2chat.h`); masaüstü testi 40 ms’yi
  sınırlar. Gerçeği kart ölçer (`DURUM` bayt 14); `--check` 110 ms’yi geçerse uyarır.
- **Şarj akımı (3. turda çözüldü, araçta ölçülecek):** şarj hattı şöntün araç tarafına girer; IN+ pil tarafında, şarj eksi
  okunur (`current_sign: −1`). Pi açıkken çektiği ≈ 1–2 A de aynı hatta: şönt yalnız pile **giren net** akımı görür.
- **Pil sıcaklığı:** pakete yapıştırılan NTC’den, köprüyle gelir; araçta kalibre edilmedi.
- **Park dönüştürücüsünün hat protokolü** sayısaldır: iki sensör tek telde sırayla yanıt verir (`bolge/src/park.h` `ParkHat`, `park-sensorleri.md` § 2). Yalnız masaüstü testi var, sensörle denenmedi.
- **`v_full_mps`, `coast_mps2`, `esc_brake_mps2`** ölçülmedi: ölçülene kadar güvenli değer ve Garaj sınırı geçerli (§ 15).
- Efektleri kartta üretme (B) ile fark akışı (C) arasındaki seçim: bkz. § 3’teki not.

## 11. Park sensörleri ve çarpışma asistanı (2026-12-22, uygulandı)

Kaynak: `kablo-demeti.md` “2. tur”, `park-sensorleri.md`. Eski dört HC-SR04 ve Pi GPIO yolu kalktı (GPIO 5, 6, 16, 17,
23, 24, 26, 27 boşta). 12 sensör üç karta dörder kanal bağlı: `ZONE_F` F1…F4, `ZONE_M` SFL, SRL, SRR, SFR, `ZONE_R` R1…R4.

**Ateşleme.** 3 dilim × 12,5 ms = 37,5 ms çevrim (≈ 26,7 Hz): 0: F1 F4 R1 R4 · 1: F3 R2 SFL SRR · 2: F2 R3 SFR SRL
(aynı dilimdekilerin konileri kesişmez). Dilim sayacı Pi’nin kalp atışındaki saatten türetilir
(`n = pi_ms × 10 / dilim`; `n mod 3` dilim), böylece üç kart eşzamanlı ateşler. Kart yalnız `RUN` / `SERVICE`’te ölçer.

**`PARK_DIST`** (`0x209` ön, `0x20A` orta, `0x20B` arka): 64 bit küçük uç tek sayı; bit 0–59 altı adet 10 bit mesafe
(kanal 0…5, 2 mm adım, 0–1000 = 0–2 m), bit 60–63 sıra no. Özel değerler: 1023 arıza (8 çevrim yanıt yok), 1022 yankı
yok, 1021 çok yakın (çınlama bitmeden yankı), 1020 ölçülmedi (maske dışı, kanal 5, arka servis kapağı açıkken R2 / R3) ya da iki yankı uyuşmuyor,
**1019 panel takılı değil** (§ 12). Kanal 4 ön ve arka kartta düşme sensörüdür (`dusme` opsiyonu; kapalıysa 1020, 150 ms susarsa 1023, yankı yoksa 1022).
Kart her kanalda son 3 ölçümü süzer: ± 3 cm uyum, yoksa aracın hareketiyle açıklanan fark; geçerli iki yankı varken 1022 yollamaz (`park-sensorleri.md` § 5).

**Pi tarafı.** `ParkArray` son `PARK_DIST`’leri sensörlere dağıtır. Bir karttan 200 ms ölçüm gelmezse o kartın dört
sensörü “bilinmiyor”: dört `C-06x` kodu + sürüş kilidi. Gidiş yönündeki bir sensör ölçemiyorsa (arıza, panel yok)
asistan o yönde kördür: hız en düşük mod sınırına (Garaj) iner. **Ön ve arkada ölçen tek sensör bile yoksa sürüş kilitlenir**
(asistanı kapatmak bunu açmaz); sensörsüz sürüş yalnız ilk deneme kipindedir (§ 15). `timeout_locks_drive` ayrı bir kilittir: sensör takılı
değilken kart ölçüm iletisini yine yollar, o yüzden zaman aşımı işlemez. Her ölçümden `duzelt_m` düşülür: alıcı süzgeci mesafeyi 1,7–3,4 cm (T) fazla okutur.

**Asistan** (`PathAssist`; `3d.html` `assistStep` ile aynı kademeler: uyarı → yavaşla → fren → dur):

- Sensörler adlarına değil **açılarına** göre gruplanır (öne bakan, arkaya bakan, sol, sağ); sayı ve dizilim serbest.
- Gidiş yönündeki grup fren yaptırır (ileri: ön, geri: arka). Yan sensörler fren yaptırmaz: dönüşte iç yandaki engel
  35 cm’den yakınsa yalnız uyarır; panel radarında eşikleri 15 / 30 / 60 cm’dir (ön / arka 30 / 60 / 120 cm).
- Yol koridoru: direksiyon açısından aracın gideceği yay, yarı genişlik = gövde 16,3 cm + 5 cm.
- Güvenli hız menzilden: 1,5 m gören sensörle durulabilecek hız ≈ 3,5 m/sn (≈ 13 km/sa). Geri viteste ESC fren yapmaz
  (yalnız gaz kesilir): üst hız kendi yavaşlamasına göre ≈ 1,2 m/sn, ve durma yolu (v² / 2a, a = `coast_mps2`) mesafeden
  baştan düşülür; araç duvara 25 cm kala durur (eskiden 1–2 cm).
- Gaz tavanı geçerli sınırdan (park, geri vites, Garaj) aşağı iner; 1’den başlamaz.

**Yön kestirimi.** Sensör yalnız mesafe verir (± 35° koni): yankının koridorda olup olmadığı tek ölçümden bilinemez.
Yön bilmeden koridor testi yapılırsa yola paralel duvar ve dar geçit sürekli fren yaptırır. `PathAssist.locate` sırayla:

1. **Duvar uyumu.** Yola paralel bir yüzeyi her sensör konisinin o yandaki *kenarıyla* görür. Komşu iki sensörün kenar
   noktaları aynı yan mesafeye düşüyorsa (± 3 cm), bu mesafe gövdenin dışındaysa ve dıştaki sensör daha yakın okuyorsa
   yüzey yanda bir duvardır; aynı duvara uyan öbür sensörler de katılır. Duvar koridorun dışındaysa yalnız uyarı.
2. **Üçgenleme.** Duvara bağlanmayan iki sensörün mesafe çemberleri iki koninin de içinde kesişiyorsa yankı o noktadadır.
3. **Tek sensör.** Yalnız bir sensör görüyorsa yankı kendi ekseninde sayılır: koridordaysa fren, dışındaysa yalnız uyarı.

Duvar uyumu üçgenlemeden önce gelir: iki yanı duvar olan geçitte iki orta sensör aynı mesafeyi okur ve üçgenleme
“tam önde engel” verirdi. Bilinen sınırlar: geçidin içinde, tam bu mesafedeki bir engel ≈ 4 cm geç fark edilir (duvar
uyumu bozulana kadar); iki sensör *farklı* cisimleri görüyorsa kesişim sahte bir nokta verebilir (koridora düşerse
gereksiz fren, düşmezse öbür sensörlerin noktaları yine sayılır). Gerçek dönüştürücüde düz duvar eğik açıdan yankı
vermeyebilir (ayna yansıması): o durumda duvar hiç görünmez, sonuç yine “fren yok”tur. Testler: `tests/test_park_asistan.py`
(paralel duvar 8 cm yanda → fren yok; dar geçit → fren yok; önde duvar / direk → fren; geri viteste 25 cm’de durma).

## 12. Panel kontakları: “takılı değil” ile arızayı ayırmak (3. turda kullanılmıyor)

**3. tur:** panellerde elektrik kalmadı, yaylı pim kontakları kalktı; `bolge/pinler.h` içinde bütün `PIN_PNLx` = −1 (panel hep
“takılı”). Kod ve protokol yerinde duruyor. Yeni fişler: `../elektrik/fisler.md`, kart pinleri: `../elektrik/kartlar.md`.

Gövde panelleri yaylı pimli kontak bloklarıyla takılır; panel sökülünce üzerindeki LED zinciri ve sensörler doğal olarak
yanıt vermez. Bunun arıza sayılmaması için her kontak bloğuna bir **varlık pimi** önerilir: panel tarafındaki ped kartı
bu pimi toprağa köprüler, bölge kartı pimi dahili yukarı çekmeyle okur (`PNLx`, takılı = düşük).

| Kart | Bit | Kontak | Panel | Park kanalları | Durum |
|---|---|---|---|---|---|
| `ZONE_F` | 0 | `K_PFL` | ön tampon sol (ışık) | — | + 1 pim gerekir |
| | 1 | `K_PFR` | ön tampon sağ (F1…F4) | 0–3 | bloğun yedek pimi |
| `ZONE_M` | 0 | `K_L2` | kaput | — | + 1 pim |
| | 1 | `K_L3L` | sol yan panel (SFL, SRL) | 0, 1 | + 1 pim |
| | 2 | `K_L3R` | sağ yan panel (SRR, SFR) | 2, 3 | + 1 pim |
| | 3 | `K_FAN` | köprü kanalı (fan + giriş SHT40) | — | + 1 pim |
| `ZONE_R` | 0 | `K_L4` | arka taşıyıcı (stop bandı + halka) | — | + 1 pim |
| | 1, 2 | `K_FL`, `K_FR` | sol / sağ yüzgeç | — | + 1 pim |
| | 3 | `K_RL` | arka tampon sol (R1, R2) | 0, 1 | bloğun yedek pimi |
| | 4 | `K_RR` | arka tampon sağ (R3, R4) | 2, 3 | bloğun yedek pimi |

Yazılım hazır: `bolge/pinler.h` `PIN_PNLx` (−1 = o kontakta varlık pimi yok: panel takılı sayılır, eski davranış),
çekirdek `Zone::setPanels(takılı, izlenen)`. Panel yokken: o paneldeki park kanalları **1019** yollar ve `C-06x`
üretmez, kart bilgi kodu `B-065` / `B-066` / `B-067` üretir, `PANEL_STAT` ile hangi kontağın boş olduğunu bildirir;
`K_FAN` boşken “fan dönmüyor” üretilmez. Panelde kart satırının altında “takılı değil: …” olarak (uyarı renginde
değil) görünür; radarda o sensörlerin yayları çizilmez. Sürüş kilitlenmez; yalnız o yöndeki sensörler olmadığı için
asistan hızı Garaj sınırına indirir. LED zincirleri için ayrı bir işlem yok (veri tek yönlü, zincirin yokluğu ölçülemez).

### Kit tanıma (arka kart, `R_KIT` pedleri)

Panel kontaklarından ayrıdır ve kullanılır: kit panelinde yalnız mıknatıs, araç tarafında iki manyetik anahtar vardır
(`../elektrik/bolge-kartlari-sema.md` § 10). `PANEL_STAT`’ın 3. baytı:

| Bit | Anlam |
|---|---|
| 0–1 | kit: 0 yok, 1 Güç (yalnız A kapalı), 2 Hız (yalnız B kapalı), 3 Gizlilik (ikisi) |
| 7 | okundu: kartta ped var ve okuma oturdu. 0 ise kit bildirilmiyor (hazır kart, ön ve orta kart, eski yazılım) |

- Kart uçları 50 ms’de bir okur; okuma **0,5 sn** aynı kalmadan kabul etmez. Değişiklik saniyelik yayını beklemeden yollanır.
- Kit sürüşü kilitlemez, arıza kodu üretmez.
- Pi okunanı yalnız `"kit": "oto"` ise kullanır (`araclar/<araç>.json`). Okuma yokken ya da arka kart susunca kit “yok” sayılır:
  hiçbir sensör panel arkasında sayılmaz, takılı bir panel engel olarak görülür ve araç durur (güvenli taraf).
- Ayarda kit elle yazılıysa o geçerlidir (anahtar takılmamış araçta pedler hep “yok” okur). Araç başka bir kit görürse
  panelde eksikler arasında yazar; telemetride `kit` geçerli olan, `kitOkunan` karttan okunandır.

## 13. USB köprüsü (Pi ↔ ANA KART)

A / B karşılaştırması: [`../elektrik/kartlar.md`](../elektrik/kartlar.md). Kod: `bolge/src/kopru.h`, `surus.h`, `anakart.h`; Pi tarafı `EspBridge`.

**Paket:** `COBS(tip | yük | CRC-16/CCITT-FALSE, küçük uç)` + `0x00`. Yük ≤ 240 bayt. Bozuk paket atılır, sonraki `0x00` akışı toparlar.

| Tip | Yön | Ad | Yük | Sıklık |
|---|---|---|---|---|
| `0x01` | Pi → kart | `CAN` | art arda [`u16` kimlik \| uzunluk << 12][veri] | olay |
| `0x02` | Pi → kart | `SURUS` | sıra, bayrak (bit 0 izin, bit 1 ESC’yi açabilirsin, bit 2 yeniden dene, bit 3 bu gaz frendir; bit 2 değişince), direksiyon µs, gaz µs, nötr µs (`u16`) | 50 Hz |
| `0x03` | Pi → kart | `KAPAT` | `B7 4D`, gecikme sn: süre dolunca `PWR_KILL_N`. Sürüş çıkışı açıkken ya da son 1 sn’de teker darbesi geldiyse **reddedilir**; geri sayarken sürüş açılırsa vazgeçilir. Teker sensörü yoksa yalnız sürüş çıkışına bakılır | Pi kapanırken, kabul edilene kadar 0,3 sn’de bir (en çok 20 sn) |
| `0x04` | Pi → kart | `KIM` | — | port aranırken |
| `0x05` | Pi → kart | `SAVRULMA` | bayrak (1 açık, 2 ileri viteste, 4 gazı da kes, 8 direksiyon ters, 16 gaz ters), güç % (en çok 20 sayılır), darbe başına yol (`u16`, 0,01 mm), dingil (`u16`, mm), en büyük açı °, direksiyon ortası µs (`u16`), tam sapma µs (`u16`): 11 bayt. 300 ms yinelenmezse düzeltme sıfırlanır | 10 Hz |
| `0x06` | Pi → kart | `KORUMA` | bayrak (1 servo akımını izle, 2 direksiyon arızasını sil, 4 motor kaçağında gücü kes), `i16` sıkışma akımı, `u16` ms, `i16` yanıt akımı, `u16` ms, `u16` adım µs, `i16` kaçak akımı, `i16` hızlanırken kaçak akımı: 15 bayt; akımlar ham şönt adımı (2,5 µV). Kural: [`../koruma.md`](../koruma.md) § 5 | 1 Hz |
| `0x81` | kart → Pi | `CAN` | `0x01` ile aynı | olay |
| `0x82` | kart → Pi | `NAV` | bayrak (1 IMU var, 2 hall), 6 × `i16` ham IMU, `u32` darbe sayısı, son aralık µs, son darbeden beri µs | 100 Hz |
| `0x83` | kart → Pi | `NMEA` | GGA / RMC satırı | GPS hızında |
| `0x84` | kart → Pi | `GUC` | bayrak (1 INA226, 2 ADS1115, 4 şarj fişi, 8 kart şarjı kesti, 16 motor / ESC sıcaklığı var), `i16` şönt, `u16` hat, 4 × `i16` ADS1115; bayrak 16 varsa + 2 × `i16`: motor, ESC (ikinci ADS1115, 0x49; `0x7FFF` = ölçüm yok); servo akımı da ölçülüyorsa + `i16` servo şöntü (INA226 0x40, adım 2,5 µV, 10 mΩ’da 0,25 mA). Boy 13, 17 ya da 19 bayt | 10 Hz |
| `0x85` | kart → Pi | `DURUM` | köprü sürümü (1), yazılım × 3, sürüş durumu, son sıra, açılış nedeni, `u16` düşen CAN, `u16` bozuk paket, bayrak (bayt 11: 1 = güç kesme bekliyor, 2 = yeni açıldım, yalnız [beyin kartında](bolge/beyin-bagi.md), 4 = kapanış isteği reddedildi, 8 = motor kaçağı, güç kesiliyor; 0.6.0’dan beri 16 = acil durdurma düğmesi basılı ya da X10 çıkık, 32 = sürücünün yeniden açması bekleniyor, 64 = ESC’nin gücü kesilemiyor); 0.3.0’dan beri 15 bayt: 12 = ESC durumu \| deneme << 4, 13 = TCA9534 girişleri \| `0x80` okunuyor, 14 = en uzun döngü turu (ms, 255’te durur); 0.5.0’dan beri 18 bayt: 15 = direksiyon (0 kapalı, 1 ölçülmüyor, 2 izleniyor, 3 sağlam, 4 yanıt yok, 5 sıkıştı), 16–17 = `u16` I2C hata sayısı. Kısa paket eski karttır: bu alanlar “bilinmiyor” olur | 200 ms + değişince |
| `0x86` | kart → Pi | `SAV_DURUM` | durum (0 kapalı, 1 sensör oturuyor, 2 hazır, 3 düzeltiyor, 4 şüpheli, 5 bıraktı), `i8` düzeltme %, düzeltme sayısı (255’te başa döner); yalnız `SAVRULMA` gelirken | 10 Hz |

**Yönlendirme.** Düğüm 2’ye giden kare kartta kalır, CAN’a çıkmaz; ortak kareler (`ESTOP`, kalp atışı, `LED_SYNC`…) ikisine de gider.
Orta bölgenin ürettiklerinden yalnız `THERMAL` ve `ESTOP` hatta yazılır (öbür kartlar dinler), hepsi Pi’ye gider. Sınıf 0–2 LED’in önüne geçer.

**Sürüş bekçisi.** Darbe yalnız hepsi doğruysa çıkar: orta bölge `RUN` / `SERVICE`, paket taze, izin biti 1, şarj fişi yok. ESC kapalıyken gaz nötrde tutulur.

| Olay | Sonuç |
|---|---|
| Açılış, sıfırlama, soket boş | `DRIVE_EN` dirençle kapalı, darbe yok |
| 300 ms sürüş paketi yok | gaz nötr, direksiyon son yerinde |
| 600 ms paket yok, acil durdurma, şarj fişi | `DRIVE_EN` kapalı, darbe yok |
| Yeniden açılma | 3 sn **aralıksız nötr** gaz görmeden açılmaz: ESC artık yalnız darbe varken beslenir, ön dolum ve açılışı bu sürede biter |
| Acil durdurma düğmesi, ya da darbe giderken `ESC_P` 100 ms kesildi | `DRIVE_EN` kapalı kalır; düğme bırakılmış **ve** Pi önce “izin yok” demiş olmalı: araç yalnız sürücünün açık komutuyla açılır |
| Darbe 800–2200 µs dışında | paket yok sayılır |
| Kart çevrimi takıldı | iç bekçi (500 ms) sıfırlar; ANA KART’ta dış bekçi `PIN_KALP` (GPIO 37) ≈ 0,22 sn yükselmezse çıkışı keser: bir tur en çok ≈ 0,11 sn sürebilir |
| Direksiyon servosu yanıt vermiyor ya da sıkıştı | gaz nötr, yalnız fren geçer; sürücü silene kadar (`koruma.servo_akimi.takili` ise) |

`SURUS` paketini yalnız Pilot çevrimi üretir; bağlantı iş parçacığı eski gazı yinelemez. Böylece Python çevrimi takılırsa da araç durur.

**Şarj vetosu.** Pil < 0 °C ya da > 45 °C (2 °C histerezis), NTC okunmuyor, ya da bir hücre > 4,25 V (fiş çekilene kadar) → TCA9534 P0 şarjı keser.

**ESC’yi açma** (`bolge/src/escac.h`; devre `elektrik/guc-karti-sema.md` 6.1). “Açık mı” motor bölge kartındaki ADS1115’in 2. kanalından okunur (BEC gerilimi), P5 düğme rölesi. Motor kartı okunmuyorsa düğmeye basılmaz.

| Durum | Anlam | Sürüş |
|---|---|---|
| 0 okunmuyor | GÜÇ KARTI yok: ESC düğmesine elle basılır | serbest |
| 1 elektrik yok, 2 kapalı | basmaya hazır değil | gaz nötr |
| 3 basıyor, 4 bekliyor | 1 sn oturma, röle 0,3 sn, 3 sn bekleme; en çok 3 deneme | gaz nötr |
| 5 açık | 3 sn nötr darbeden sonra gaz | serbest |
| 6 açılmadı | 3 deneme bitti; panel: “Motor sürücüsünü yeniden aç” (`escRetry`) | kilitli, `P-030` |
| 7 kendiliğinden kapandı | sürüşte kapandı, kendisi yeniden açmaz | kilitli, `P-030` |

Röle yalnız BEC kapalı derken, şarj fişi yokken, Pi izin verdiyse ve nötr darbe çıkıyorsa basar. TCA9534: P0 şarj kesme, P5 röle çıkış;
P2 6 V var (`P-052`), P3 `ESC_P` (`P-053`) giriştir; P6 boştur, pakette onun yerinde BEC ölçümü gider.

## 14. Opsiyonlar

`araclar/zifyr.json → opsiyon`; aynı adlar `elektrik/netlist.json` ve `blender/v3/moduller.json`’da. Pi maskeyi `PAIR`’in 5. baytıyla yollar;
kart 0 ile açılır, bayt yoksa 0 sayar. **Kart yazılımı opsiyona göre yeniden derlenmez.**

| Bit | Ad | Kapalıyken yok olan |
|---|---|---|
| 0 | `sht40` | hava sıcaklığı, hava farkı fan kuralı, `P-072` (yerine kart NTC’si) |
| 1 | `su` | girişler 9, 10; `B-070`, `B-071` |
| 2 | `kapak_algi` | girişler 2–6; `B-060`…`B-064`, kapak kilitleri. **Açık kaputla sürüşü artık hiçbir şey engellemez** |
| 3 | `sarj_kapak_servo` | `ZONE_R SRV3`, panel düğmesi, `chargeFlap` |
| 4 | `yuzgec_servo` | `ZONE_R SRV1`, `SRV2` (yüzgeç LED’leri çalışır) |
| 5 | `hava_freni` | `ZONE_R SRV0`, otomatik kural, telemetri alanı |
| 6 | `kalkan` | `ZONE_F SRV0` |
| 7 | `ses` | türbin sesi, panel düğmesi, oyun kolu tuşu |
| 6. bayt, 0 | `dusme` | aşağı bakan mesafe sensörleri, `C-081`, `C-082` (`../dusme-algilama.md`). Üç dosyaya henüz eklenmedi; yoksa kapalı sayılır |

## 15. İlk deneme kipi, ölçülmemiş değerler ve gaz kilitleri

**İlk deneme** (`ilk_deneme.acik` ya da `--ilk-deneme`): hazır ESP32-S3 kartlarıyla, park sensörü ve GÜÇ KARTI olmadan sürüş.
Gaz ileri / geri değerini geçmez (en çok 0,15; ayarla aşılamaz), turbo yok, asistan “yok” görünür. `can.offline_locks_drive` açık kalır:
`kartlar` listesindeki kart susarsa sürüş kilitlenir. Kart yazılımı `zone_f_ilk`, `zone_m_ilk`, `zone_r_ilk`: boş girişler (NTC, su, kapak, fan, park) okunmaz.

**Ölçülmemiş değer.** `olculdu`’da adı olmayan hız / fren değeri yerine güvenli tarafı kullanılır: `v_full_mps` ≥ 14, `esc_brake_mps2` ≤ 5,
`coast_mps2` ≤ 0,5. Gaz, asistan kapalı olsa da Garaj sınırını (0,15) geçmez. Pil ölçülmüyorsa da aynı sınır geçerlidir.

**Gazın sıfıra zorlandığı durumlar** (`Pilot.engel_nedeni`, panelde `block`): açılıştaki ilk 2 sn, kilit, güç kapalı, servis modu, kart / CAN / fiş
kilitleri, park sensörü hiç ölçmüyor, pil bitti (yükte 10 sn < 3,3 V/hücre ya da 2 sn < 3,2 V/hücre = 9,6 V; yeniden 3,6 V/hücrede açılır), pil ≥ 60 °C, çevrim hatası, donanım açılamadı.
**Aşırı akım** (`akim_koruma`, `P-021`): INA226’nın 30 sn ortalaması 30 A’i ya da akım 15 sn boyunca 50 A’i aşarsa gaz tavanı saniyede %20 iner
(Garaj gücüne; orada da akım yüksekse sıfıra), ortalama 20 A’in altına inince aynı hızla açılır. Fren kısılmaz. INA226 yoksa bu koruma **yoktur**; panel söyler.
Sınır GÜÇ KARTI’nın ısı hesabından gelir, ölçülmedi.

Engel kalkınca ya da kumanda yeni bağlanınca **önce gaz bırakılmalıdır** (`release`): basılı kalmış gazla araç kalkmaz.

## 16. Sade ışık çıkışı (tek kartlı araç)

Şerit yerine en çok beş lamba: far, stop, sol, sağ, geri. Yalnız profilinde lamba yazan tek kartlı araçta kullanılır; üç kartlı araçta bu üç kare hiç gönderilmez. Devre, pinler ve desenler: [`bolge/sade-isik.md`](bolge/sade-isik.md).

- Kart yazılımı `zone_m_tek`’tir; `CAPS` özellik bitlerinde 128 (`FT_SADE_ISIK`) bildirir. Bu bit yoksa Pi `ISIK_*` göndermez, `U-038` gösterir.
- Kart `ISIK_CFG` gelene kadar hiçbir pini çıkışa çevirmez. Pin listesi iki tarafta aynıdır ve testle karşılaştırılır; listede olmayan pini kart da reddeder, öteki lambalar çalışır.
- `ISIK_CMD` 0,6 sn gelmezse kart kendi güvenli desenine geçer: far kısık, stop orta, sinyaller birlikte yanıp söner.
- Kareler USB köprüsünde kalır, CAN hattına çıkmaz.
