# Zifyr

**Karanlıkta esen 1:8 araç.** Adı “zifir” diye okunur: *zifiri* karanlık + *zephyr* (batı rüzgârı).

![Zifyr, ön üç çeyrek](assets/img/01_on_34-1600.jpg)

1:8 ölçekli, kumandalı, sürücüsüz görünümlü bir araç: 57,6 × 32,5 × 15,7 cm, ≈ 5,2 kg. Hazır bir 1:8 GT şasinin üstüne iç iskelet, onun üstüne 21 parça PETG gövde gelir. Gövde, yapay zekâyla ürettiğimiz konsept görsellerden yola çıkılarak Blender’da sıfırdan modellendi.

> **Durum (22 Aralık 2026): tasarım aşamasında, araç henüz yapılmadı.** Kartlar üretilmedi, kart yazılımı gerçek ESP32’de çalıştırılmadı. Fiyat, ağırlık, hız ve süre tahmindir. 3D model ve montaj çizimleri aynı sürümdür; bazı panellerin takılırken sürtündüğü yerler hâlâ düzeltiliyor. Kablolamada `elektrik/` belgelerini esas al.

**Fragman (72 sn):** [YouTube’da izle](https://www.youtube.com/watch?v=SyDGG6OF3po). Blender ile çizildi; nasıl üretildiği [`blender/render/`](blender/render/README.md) içinde.

## Nasıl çalışır

| Bölüm | Görevi |
|---|---|
| **Raspberry Pi 5** | Oyun kolu, sürüş asistanı, iki kamera, ışık efektleri, telefondaki panel |
| **Ana kart (ESP32-S3)** | Pi’ye tek USB kablosuyla bağlanır. Direksiyon ve gaz sinyali, GPS, IMU, hız ve pil ölçümü, orta bölgenin ışık ve sensörleri |
| **ZONE_F, ZONE_R** | Ön ve arka bölge kartı: kendi modülünün ışık ve park sensörleri. Ana karta CAN hattıyla bağlı |
| **Güç kartı** | Şaside: ana sigorta, akım ölçümü, motor anahtarı, şarj sırasında motor kilidi |

Gövde ile şasi arasında tek bağlantı vardır: iskelet inerken kendiliğinden oturan **X0** fişi. Işıklar, sensörler ve kameralar panellerde değil, iskelete vidalanan modüllerdedir.

**Başlangıçta takılı:** 12 park sensörü, ön kamera ve park kamerası, GPS, IMU, tekerlek hız sensörü, 288 adreslenebilir LED, IR tabancası ve nişan LED’i, burun paneli, fan, manyetik şarj portu.

**Sonradan eklenebilir, şimdi kapalı:** hareketli yüzgeç, hava freni, burun kalkanı, şarj kapağı servosu, kapak algılayıcıları, sıcaklık/nem sensörü, su sensörü, ses. Anahtarları `pi/config.json` içindeki `opsiyon` bölümündedir; maliyet ve sıra [`eklentiler.md`](eklentiler.md) dosyasında.

## Belgeler

| Dosya | İçerik |
|---|---|
| [`index.html`](index.html) | Proje sayfası: parça listesi, bağlantı şeması, kurulum, ilk sürüş kontrolü |
| [`3d.html`](3d.html) | 3D model: gövde, iç düzen, parça bilgileri ve ışık denemesi. Three.js internetten yüklenir |
| [`surus.html`](surus.html) | Tarayıcıda sürüş: telefondaki panel ve test alanı |
| [`montaj.html`](montaj.html) | Adım adım montaj ve söküm; animasyonu `3d.html#montaj` |
| [`mimari-tur3.md`](mimari-tur3.md) | Geçerli mimari: modüller, fişler, montaj sırası, kabul ölçütleri |
| [`elektrik/`](elektrik/) | Fişler, kartlar, güç ve şarj; `denetim.py` bağlantıları denetler |
| [`park-sensorleri.md`](park-sensorleri.md) | 12 park sensörünün yeri, açısı ve ateşleme düzeni |
| [`havalandirma.md`](havalandirma.md) | Alt taban, sızdırmazlık ve hava akışı |
| [`kapaklar.md`](kapaklar.md) | Kapaklar ve servis erişimi |
| [`fiyatlar.md`](fiyatlar.md) | Fiyat tahminleri ve kaynakları |
| [`pi/can_protokol.md`](pi/can_protokol.md) | Kartlar arası protokol, USB köprüsü, arıza kodları |
| [`blender/v3/README.md`](blender/v3/README.md) | Blender modeli ve üretim betikleri |
| [`kablo-demeti.md`](kablo-demeti.md) | Eski kablo düzeni, yalnız kayıt |

`parts.js` parça listesidir; `index.html` ve `3d.html` ikisi de onu okur. `montaj.html` ve `assets/montaj.json` elle düzenlenmez, `tools/montaj_kilavuz.py` üretir.

## Bilgisayarda deneme

Araç gerekmez. Klasörü yerel bir sunucudan aç:

```bash
python3 -m http.server 3140
```

3D sayfa: `http://localhost:3140/3d.html`. Belirli bir yeri açmak için adresin sonuna `#govde`, `#ic`, `#montaj`, `#montaj-adim-N`, `#sokum-adim-N` ya da `#parca-<id>` ekle. Sürüş: `http://localhost:3140/surus.html`.

Araçtaki yazılımı donanımsız çalıştırmak için:

```bash
pip install aiohttp pyserial
```

```bash
python3 pi/zifyr.py --sim --no-camera
```

Panel `http://localhost:8080` adresinde açılır. Önünde sanal bir duvar vardır; gaz verince asistan yavaşlar, frenler ve durur.

## Araca kurulum

```bash
scp -r pi/ zifyr.local:~/zifyr
```

```bash
ssh zifyr.local 'cd ~/zifyr && ./install.sh --kart && sudo reboot'
```

`config.json` içinde `leds.transport` değerini `"can"` yap; yapılmazsa Pi ana kartı kullanmaz. Üç kartın yazılımı `pi/bolge/` klasöründedir (PlatformIO; `zone_f`, `zone_m`, `zone_r`). Bütün sıra ve **ilk pil bağlama uyarıları** `index.html` sayfasındadır; pili bağlamadan önce oku.

Aşağıdaki komutlardan önce `sudo systemctl stop zifyr` çalıştır:

| Komut | Ne yapar |
|---|---|
| `python3 zifyr.py --check` | Ana kart, üç bölge, hücre gerilimleri, 12 park sensörü ve ışıkları sınar |
| `python3 zifyr.py --center-servo` | Servo kolunu takarken direksiyonu ortada tutar |
| `python3 zifyr.py --calibrate-esc` | ESC’ye nötr, tam ileri ve tam geriyi öğretir. Tekerlekler havada olmalı |

## Kontroller

| | Oyun kolu | Klavye |
|---|---|---|
| Gaz / geri | RT / LT | W / S |
| Direksiyon | sol çubuk | A / D |
| Turbo | RB, basılı tut | Shift, basılı tut |
| Mod | D-pad ↑ ↓ | 1 / 2 / 3 |
| Far | A | L |
| Kilit | B | K |
| Asistan | Y | Y |
| Park | Select / Share | P |
| Başlat / durdur | Start / Options | Enter |

Telefonda aynı işler ekrandaki çubuk ve düğmelerle yapılır. İleri güç Garaj modunda %15, Sokak’ta %30, Zifiri’de %55; geri vites hepsinde en çok %45.

## Sürüş asistanı

Asistan, direksiyon açısından aracın gideceği yolu hesaplar. Engel bu yolun üstündeyse tepki verir; yandaki kaldırım fren yaptırmaz.

1. **Yavaşla:** gaz tavanı, kalan mesafede yumuşakça durulabilecek hıza iner.
2. **Fren:** hız hâlâ fazlaysa fren kademeli artar.
3. **Dur:** engele 25 cm kala o yönde gaz kapanır, ters yön serbest kalır.

Park sensörleri 1,5 m görür. Bu yüzden asistan açıkken hız ≈ 13 km/sa ile sınırlıdır. Frenin gerçek gücünü kendi aracında ölçüp `assist.esc_brake_mps2` değerine yaz.

## Güvenlik

> **Lityum pil tehlikelidir.** Tasarım donanımda denenmedi. Yanlış bağlantı pili ve ESC’yi yakar, yangın çıkarabilir. Akım sınırlı kaynakla başla, şarjın başından ayrılma, ne yaptığını bilmiyorsan pili bağlama.

- Komut 0,5 sn gelmezse ya da kol koparsa araç durur. Pi ya da USB susarsa ana kart gazı 0,3 sn’de nötre alır, 0,6 sn’de sürüş çıkışını kapatır.
- Şarj fişi takılıyken motor gücü donanımdan kesiktir. Aracı kapatıp şarj et, başından ayrılma.
- Hücre 3,3 V’a inince güç Garaj moduna sınırlanır.
- Kapakların açık olduğu algılanmaz. Sürmeden önce hepsinin kapalı olduğuna bak.

## Işıklar

288 LED’in her biri ayrı yönetilir. Panelde **Işıklar** ekranından hazır mod, bölge başına renk ve efekt ya da tek tek piksel seçilir. Stop, geri vites, sinyal ve uyarı ışıkları bu ayarları geçer; yalnız ana anahtar hepsini kapatır. Seçimler `pi/leds_user.json` dosyasında saklanır. Pi susarsa kartlar 0,6 sn sonra güvenli desene geçer.

## Sorun giderme

- **`--check` ana kartı bulmuyor:** `leds.transport` `"can"` mi, `K_USB` veri kablosu mu, bak. Port otomatik bulunmazsa `can.bridge_port` değerine yaz.
- **Bir bölge görünmüyor:** ön için X1, arka için X2 fişine bak.
- **Gaz ya da direksiyon ters:** `config.json` içinde `esc_invert` ya da `steer_invert` değerini `true` yap.
- **Araç düz gitmiyor:** `steer_center_us` değerini 10’ar µs değiştir.
- **Kamera görüntüsü yok:** `v4l2-ctl --list-devices`. Birden çok kamera varsa `usb_device` değerini yaz.
- **Pi yeniden başlıyor:** `vcgencmd get_throttled` 0x0 değilse besleme yetersiz; 5,2 V modülünü ve kablosunu ölç.
- **Tarayıcı oyun kolunu görmüyor:** kol telefona bağlıysa sayfa `https` olmalı: `./install.sh --https`.

## Lisans ve katkı

Kod [MIT](LICENSE), model ve belgeler [CC BY-SA 4.0](LICENSE-TASARIM.md). Nasıl yardım edebileceğin [`CONTRIBUTING.md`](CONTRIBUTING.md) dosyasında.

Zifyr bağımsız bir hobi projesidir; hiçbir marka, film ya da oyunla bağlantısı yoktur.
