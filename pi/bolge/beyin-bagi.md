# Seri hat: beyin kartı ve Pi şeridi

Pi ile ESP32 arasında USB kablosu yerine seri hat (UART). Kartın yazılımı da aynı hattan yüklenir. İki kart bunu kullanır:

| | Beyin kartı | Pi şeridi |
|---|---|---|
| Araç | tek kartlı hazır araç | ana araç, üç kart |
| ESP32 nerede | Pi’nin 40’lı ucunda | ANA KART’ta, `K_BEYIN` kablosuyla ([devre](../../elektrik/pi-seridi-sema.md)) |
| Kart yazılımı | `zone_m_beyin` | `zone_m_serit` |
| Mesafe sensörü | okumaz | okur, 12 sensör |
| Örnek profil | [`ornek-beyin.json`](../araclar/ornek-beyin.json) | [`ornek-serit.json`](../araclar/ornek-serit.json) |

**Durum (25 Aralık 2026): yalnız bilgisayarda sınandı. Gerçek Pi’de ve gerçek kartta hiçbir adımı denenmedi.** Profilde `hat` yoksa bağlantı USB’dir; ana araç da bugün öyle açılır.

## Bağlantı

| Pi | ESP32-S3 | İş |
|---|---|---|
| GPIO14, pin 8 | GPIO44 (RX) | Pi → kart |
| GPIO15, pin 10 | GPIO43 (TX) | kart → Pi |
| GPIO23, pin 16 | EN, MOSFET ile | Pi’de yüksek = kart sıfırlanır |
| GPIO24, pin 18 | GPIO0, MOSFET ile | Pi’de yüksek = BOOT basılı |

3,3 V, 921600 baud, 8N1, akış denetimi yok. Bu dört Pi pini başka işe verilemez; profil böyle bir ayarla açılmaz. GPIO23 ve 24 boştayken düşük kalmalı.

Beyin kartının öteki pinleri `zone_m_tek` ile ([sade ışık](sade-isik.md)), şeritli ANA KART’ınkiler `zone_m` ile aynıdır. Kartın kendi USB girişi yalnız servis içindir: `?` sorusuna kimliğini yazar, sürüş komutu kabul etmez.

## Kurulum

1. Profilin `can` bölümüne `"hat": "uart"` yaz.
   - Ana araç: `zifyr.json` içindeki `can` bölümüne ekle. `ornek-serit.json` denemek içindir (`--arac ornek-serit`); ölçtüğün değerler ve kayıtlar `zifyr`’de kalır.
   - Tek kartlı araç: kurulum ekranında “Beyin kartı” düğmesi aynı işi yapar.
2. Pi’de `./install.sh` çalıştır, yeniden başlat. Yalnız bu ayar seçiliyse seri hattı açar, seri konsolu kapatır, `esptool` kurar. Dosyaların ilk hâli `.zifyr-yedek` adıyla kalır.
3. Bir kez elle: `sudo rpi-eeprom-config --edit`, `PSU_MAX_CURRENT=5000` satırını ekle. Pi beslemeyi pinlerden aldığında adaptörün gücünü soramaz. Yalnız 5 V hattı gerçekten 5 A verebiliyorsa yaz.
4. Pi şeridinde: ESP32 modülünün R7 direnci sökülmüş olmalı ([neden](../../elektrik/pi-seridi-sema.md#1-önce-çözülmesi-gereken-gpio-44)). `K_PI`, `K_USBC` ve `K_USB` takılmaz.
5. Karta yazılım yükle (aşağıda), sonra `python3 zifyr.py --check`.
6. Durma sınamalarını yap. Hat değişince USB’li eski kayıtlar geçersiz olur.

## USB’ye dönmek (ana araç)

1. Aracı kapat. `K_BEYIN`’i çıkar; `K_PI`, `K_USBC` ve `K_USB`’yi tak.
2. Karta USB yazılımını geri yükle: bilgisayarı modülün **“USB”** yazılı girişine bağla, `pi/bolge` klasöründe `~/.venvs/pio/bin/pio run -e zone_m -t upload`. `zone_m_serit` USB’den sürüş komutu almaz, bu adım atlanırsa araç “ANA KART USB'de yok” der.
3. Profildeki `"hat": "uart"` satırını sil. `install.sh` eski seri hat ayarını geri almaz ama USB’ye zararı yoktur; istersen `.zifyr-yedek` dosyalarını elle geri koy.
4. Durma sınamalarını yeniden yap. R7’yi geri takmak gerekmez.

## Yazılım yükleme

```
# Bilgisayarda, pi/ klasöründe. Ana araç için:
~/.venvs/pio/bin/pio run -d bolge -e zone_m_serit
python3 -B kart_yukle.py --paketle --ortam zone_m_serit

# Beyin kartı için:
~/.venvs/pio/bin/pio run -d bolge -e zone_m_beyin
python3 -B kart_yukle.py --paketle

# Pi'de
python3 -B kart_yukle.py zifyr-serit-0.4.0.zip
```

Hangi yazılımın yükleneceğini seçili araç profili söyler. Öbür kartın paketi geri çevrilir: hem paketin adına hem derlenmiş dosyanın içindeki damgaya bakılır.

Araç açıksa, gaz yeni bırakıldıysa ya da teker dönüyorsa yüklemez. Sonra sürüş servisini durdurur, karttan “çıkış kapalı” cevabını bekler, yazar, doğrular, kartı sıfırlar, yeni sürümü okur ve servisi açar. Hata olsa da, Ctrl+C’ye basılsa da BOOT bırakılır, kart sıfırlanır, servis geri açılır. (`kill -9` ya da elektrik kesintisi bunun dışındadır.)

Boş ya da bozuk kart cevap veremez: tekerleri havaya al, motoru güçsüz bırak, `--kart-sessiz` ekle ve sorulunca onayla. Beyin kartında motor pilini çıkar. Ana araçta motor sürücüsünün güç fişini (`J_ESC`) ayır: Pi de aynı pilden beslenir, pil çıkarsa yükleme yarıda kalır.

## Hat koparsa

- Kart 0,3 saniyede gazı nötre alır, 0,6 saniyede sürüş çıkışını kapatır, lambaları güvenli desene geçirir. USB’li kartla aynıdır.
- Hat geri gelince gaz iki saniye nötrde beklemeden motor açılmaz.
- Yalnız Pi → kart yönü koparsa kart konuşmayı sürdürür ama Pi’yi duymaz. Pi bunu karta sorduğu soruların cevapsız kalmasından anlar, en geç iki saniyede sürüşü kilitler. Gazı yine kart keser, yukarıdaki sürelerde.
- Kart sürüş ortasında sıfırlanırsa açılışta bunu bildirir (`DURUM` 11. bayt, 2 değerli bit). Pi bağlantıyı kopmuş sayar ve baştan kurar.
- Kartın açılış yazısı ve hat gürültüsü paket sayılmaz; her paket CRC-16 taşır.

Kurulumdaki “USB kopunca duruyor mu?” sınaması burada “Pi susunca duruyor mu?” olur: çekilecek kablo yoktur, tekerler dönerken Pi susar. Kart çıkışı kendisi kapatmazsa sınama geçmez. Bu, lehim ya da pin kopmasını değil kartın bekçisini dener. RST sınaması için kartta basılabilir bir RST düğmesi gerekir. Pi şeridinde `K_BEYIN`’i çekmek sınama yerine geçmez: Pi’nin beslemesi de o kablodadır.

Ana aracın profilinde kurulum ekranı yoktur; aynı süreleri `python3 tools/masa_olcum.py gecikme --gpio 5 --yuk` ölçer.

## Ekrandaki neden

| Yazı | Yapılacak |
|---|---|
| Pi’nin seri hattı kapalı, izin yok, Pi’nin konsolu açık | `./install.sh`, yeniden başlat |
| Seri hattı başka program kullanıyor | Sürüş servisi açıkken ikinci bir araç çalıştırma |
| Yanıt vermiyor | Kart ya da `K_BEYIN` oturuyor mu, güç geliyor mu, doğru yazılım yüklü mü |
| Pi’yi duymuyor | Pi şeridinde: modülün **R7 direnci sökülmemiş**. Söküldüyse `K_BEYIN`’in 2. teli. Beyin kartında: Pi pin 8 |
| Anlaşılmayan veri geliyor | Yanlış ya da sürekli yeniden başlayan yazılım; yeniden yükle |
| Yazılım uyumsuz | `kart_yukle.py` ile güncelle |

## Sürüş komutu ne kadar bekler

Bir LED karesi hatta 30 ms’ye kadar sürer. Pi eskiden bütün kareyi bir kerede yazıyordu, sürüş komutu onun arkasında kalıyordu. Şimdi sürüş, kalp atışı ve acil durdurma hemen yazılır; kalan her şey, hatta en çok 1 ms’lik iş kalınca küçük parçalarla verilir. Önceki LED karesi bitmeden yenisi üretilmez. Kart tarafı ve bütün güvenlik süreleri aynı kaldı.

| Ana araç, en ağır yük | Önce | Şimdi |
|---|---|---|
| Sürüş komutu, en uzun | 24,2 ms | **1,4 ms** (hedef 5) |
| Sürüş komutu, ortanca | 4,5 ms | 0,14 ms |
| Kalp atışı, en uzun | 19,0 ms | 1,3 ms |
| Pi → kart doluluğu | 59 kB/sn (%64) | 44 kB/sn (%48) |
| Işık | 25 kare/sn | 25 kare/sn |

- **Nasıl ölçüldü:** bilgisayarda, gerçek Pi kodu ve C++ kart çekirdeği arasında hattın bayt bayt benzetimiyle. Süre, komutun verildiği andan son baytının karta vardığı ana kadardır. En ağır yük: 288 LED’in hepsi her karede değişir, servolar, ekran, 12 sensör, 50 Hz sürüş; 6 koşu, her biri 12 saniye. Beyin kartında en uzun bekleme 0,3 ms.
- **İçinde olmayan:** Pi’nin işlem gecikmesi ve kartın döngü turu (≈ 5 ms (T), USB’de de aynıdır). Gerçek değeri `masa_olcum.py gecikme --gpio 5 --yuk` verir.
- Işığı 25 karede tutan bu hat değil, iki uç kartın CAN payıdır (`can.led_budget`).
- Yeniden ölçmek: `YUK_YAZ=1 python3 -m unittest tests.test_hat_gecikme`.

## Kaynaklar

- Pi 5 seri hatları ve konsol: [Raspberry Pi, configuration](https://www.raspberrypi.com/documentation/computers/configuration.html), [raspi-config](https://raw.githubusercontent.com/RPi-Distro/raspi-config/trixie/raspi-config) (`dtparam=uart0=on`), [cihaz ağacı](https://raw.githubusercontent.com/raspberrypi/linux/rpi-6.12.y/arch/arm64/boot/dts/broadcom/bcm2712-rpi.dtsi)
- Pi 5 GPIO yongası çekirdeğe göre gpiochip4 ya da 0’dır, bu yüzden adla aranır: [linux#6144](https://github.com/raspberrypi/linux/pull/6144)
- Pinlerden besleme, `PSU_MAX_CURRENT`: [RP-009856-WP](https://pip-assets.raspberrypi.com/categories/685-app-notes-guides-whitepapers/documents/RP-009856-WP-1-USB%20Power%20delivery%20on%20Raspberry%20Pi%205.pdf)
- ESP32-S3 yükleme kipi: [Espressif, boot mode](https://docs.espressif.com/projects/esptool/en/latest/esp32s3/advanced-topics/boot-mode-selection.html)
- Debian’ın esptool paketinde yardımcı program yok (`--no-stub`): [README.Debian](https://metadata.ftp-master.debian.org/changelogs/main/e/esptool/esptool_4.7.0+dfsg-0.2_README.Debian)
