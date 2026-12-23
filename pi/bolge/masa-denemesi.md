# Masa denemesi: iki ESP32-S3, CAN ve Pi 5

Amaç: PCB siparişinden önce köprüyü, CAN hattını ve kart yazılımını hazır modüllerle sınamak. Kartlar: **A = `ZONE_M`** (ana kart, Pi’ye USB ile bağlı) ve **B = `ZONE_R`** (arka kart, LED şeridi burada). Ön kart (`ZONE_F`) bu denemede yok.

**Durum (2026-12-23):** yazılım gerçek ESP32-S3 araç zinciriyle üç kart için de hatasız derlendi (sonuçlar “Yazılım yükleme” bölümünde). Hiçbir karta **yüklenmedi ve kartta denenmedi**.

## Güvenlik

- **Motor, ESC, direksiyon servosu ve LiPo pil bağlı değil.** Bütün besleme USB’den gelir.
- Kabloları güç yokken tak. İki modülün `5V` pinlerini birbirine **bağlama**; yalnız `GND` ortaktır.
- ESP32 ve Pi pinleri en çok 3,3 V kaldırır. 5 V’a çeviren tamponun (74AHCT125) çıkışını Pi’ye bağlama.
- Park sensörünü şimdilik **bağlama**: parça seçilmedi, hat gerilimi ölçülmedi (son bölüm).

## Parçalar

| Adet | Parça | Not |
|---|---|---|
| 2 | ESP32-S3 geliştirme modülü, **N8 ya da N8R2** | N8R8 / N16R8 alma: GPIO 35–37 dolu olur. İki USB girişli (DevKitC-1 düzeni) olsun; kopya modülde pin yazılarını DevKitC-1 ile karşılaştır |
| 2 | SN65HVD230 CAN modülü | 3,3 V’luk; üstünde 120 Ω olanı uygundur |
| 1 | WS2812 uyumlu 5 V şerit, 8 LED | Alışveriş listesindeki Waveshare COB (160/m) olur: 5 cm’si 8 LED. Kesmeden denersen `--piksel 52`: kart bu çıkışta en çok 52 LED sürer |
| 1 | 330 Ω direnç, 470–1000 µF ≥ 6,3 V kondansatör | LED verisi ve beslemesi |
| 5 | 10 kΩ direnç | 4’ü sahte sıcaklık sensörü (25 °C), 1’i `DRIVE_EN` |
| 1 | 1 kΩ direnç | gecikme ölçümü teli |
| 1 | Pi 5 ve adaptörü, 2 USB **veri** kablosu, 5 V ≥ 1 A telefon adaptörü | |
| | Breadboard, atlama telleri, multimetre | |

## Bağlantı

Modüllere “A” ve “B” yaz: aynı görünürler, yazılımları farklıdır.

**A kartı (`ZONE_M`)**

| A pini | Nereye | Ne için |
|---|---|---|
| “USB” yazılı giriş (“UART” / “COM” değil) | Pi 5’in USB-A girişi | köprü ve besleme |
| `GPIO 1` | CAN modülü A: `CTX` (`TX`, `D`) | CAN gönderme |
| `GPIO 2` | CAN modülü A: `CRX` (`RX`, `R`) | CAN alma |
| `3V3`, `GND` | CAN modülü A: `3V3`, `GND` | besleme |
| `GPIO 9` | 10 kΩ ile `3V3`’e **ve** 10 kΩ ile `GND`’ye | sahte 25 °C |
| `GPIO 10` | doğrudan `3V3` | ikinci sıcaklık sensörü “yok” okunur; boş kalırsa rastgele “çok sıcak” çıkabilir |
| `GPIO 47` | 10 kΩ ile `3V3`’e | `DRIVE_EN`: sıfırlamada kapalı |
| `GPIO 41` | 1 kΩ ile Pi `GPIO 5` (başlık pini 29) | gaz darbesi, yalnız 8. adım |
| `GND` | Pi `GND` (başlık pini 30) | yalnız 8. adım |

**B kartı (`ZONE_R`)**

| B pini | Nereye | Ne için |
|---|---|---|
| USB girişi | telefon adaptörü (Pi değil) | besleme |
| `GPIO 1`, `GPIO 2`, `3V3`, `GND` | CAN modülü B: A’daki gibi | CAN |
| `GPIO 9` | 10 kΩ ile `3V3`’e **ve** 10 kΩ ile `GND`’ye | sahte 25 °C |
| `GPIO 4` | 330 Ω ile şerit `DIN` | LED verisi |
| `5V`, `GND` | şerit `5V`, `GND`; arada kondansatör (+ ucu 5V’ta) | LED beslemesi |

B’nin `5V` pininde multimetreyle ≈ 4,7–5 V gör; bazı kopya modüllerde bu pin USB’den beslenmez, arkadaki “IN-OUT” köprüsü lehim ister.

**İki kart arası:** `CANH` ↔ `CANH`, `CANL` ↔ `CANL` (birlikte burulmuş, ≤ 1 m), `GND` ↔ `GND`.

**Sonlandırma.** Hattın iki ucunda birer 120 Ω olmalı; masada iki kart zaten iki uçtur. Güç yokken `CANH`–`CANL` arasını ölç:

| Ölçüm | Anlamı | Yapılacak |
|---|---|---|
| ≈ 60 Ω | iki 120 Ω da var | doğru, dokunma |
| ≈ 120 Ω | yalnız biri var | öbür modülün `CANH`–`CANL` arasına 120 Ω tak |
| çok yüksek | hiç yok | iki uca birer 120 Ω tak |
| < 50 Ω | fazla direnç ya da kısa devre | bul ve düzelt |

Araçta A hattın **ortasında** olacak: ZONE_F ve ZONE_R gelince A modülünün üstündeki 120 Ω sökülür.

## Yazılım yükleme (Mac)

Araç zinciri geliştirme bilgisayarında `~/.venvs/pio` ve `~/.platformio` altında kurulu (≈ 1,7 GB). Başka bir bilgisayarda ilk derleme ≈ **1,2 GB indirir**. Bunun 585 MB’ı bu kartın kullanmadığı RISC-V derleyicisidir.

Geliştirme bilgisayarında RISC-V derleyicisi ve iki hata ayıklayıcı (gdb) indirilmedi; yerlerinde boş yer tutucu klasörler var. ESP32-S3 derlemesi ve yüklemesi bunları kullanmaz. `pio debug` ya da ESP32-C3 / C6 gibi bir kart gerekirse önce yer tutucuları sil, PlatformIO gerçeklerini indirir:

```bash
rm -r ~/.platformio/packages/toolchain-riscv32-esp ~/.platformio/packages/tool-riscv32-esp-elf-gdb ~/.platformio/packages/tool-xtensa-esp-elf-gdb
```

**Derleme sonucu (2026-12-23)**

| Ortam | Flash (3 342 336 bayt) | RAM (327 680 bayt) |
|---|---|---|
| `zone_f` | 392 045 (%11,7) | 30 896 (%9,4) |
| `zone_m` | 393 013 (%11,8) | 41 048 (%12,5) |
| `zone_r` | 379 109 (%11,3) | 30 384 (%9,3) |

RAM değeri derleme anındaki sabit kullanımdır; çalışırken ayrılan bellek (USB, CAN, LED sürücüsü) buna eklenir.

Sürümler: PlatformIO 6.2.0, `espressif32` 8.0.0, Arduino çekirdeği 3.3.12, `toolchain-xtensa-esp-elf` 14.2.0+20260121, esptool 5.4.0, FastLED 3.10.3, U8g2 2.36.18 (yalnız `zone_f`). Platform ve iki kitaplık `platformio.ini` içinde sabittir.

Kalan uyarılar zararsız: `src/park.h:105` (karışık enum/sayı türü) ve FastLED’in kendi dosyaları.

Yeni bilgisayarda kurulum:

```bash
python3 -m venv ~/.venvs/pio && ~/.venvs/pio/bin/pip install platformio
```

`pi/bolge` klasöründe, her seferinde Mac’e **yalnız bir kart** takılıyken:

```bash
~/.venvs/pio/bin/pio run -e zone_m -t upload
```

```bash
~/.venvs/pio/bin/pio run -e zone_r -t upload
```

Port bulunamazsa kartta `BOOT`’u basılı tut, `RST`’ye bas bırak, `BOOT`’u bırak, komutu yinele; yükleme bitince `RST`’ye bas.

## Pi tarafı

1. `pi` klasörünü Pi’ye kopyala, içinde `./install.sh` çalıştır (`--kart` **verme**), yeniden başlat.
2. Servisi durdur; port aynı anda tek programa açılır:

```bash
sudo systemctl stop zifyr
```

3. Ayrı bir masa ayarı üret. Aracın `config.json` dosyası değişmez:

```bash
sed 's/"transport": "esp32"/"transport": "can"/' config.json > ~/masa.json
```

Ölçüm betiği `tools/masa_olcum.py` bu dosyaya gerek duymaz; `config.json`’ı okur ve CAN’i yalnız kendi belleğinde açar.

## Denemeler

Sırayla yap; biri geçmeden sonrakine başlama.

### 1. Bağlantı denetimi (güç yok)

**Geçti:** `CANH`–`CANL` ≈ 60 Ω; iki kartta da `3V3`–`GND` ve `5V`–`GND` kısa devre değil.

### 2. Derleme ve açılış

İki kartı yukarıdaki komutlarla yükle. B hâlâ Mac’e takılıyken `~/.venvs/pio/bin/pio device monitor` aç ve `?` yaz.

**Geçti:**
- İki ortam da hatasız derlendi.
- B `BATBOLGE R proto 1.1 fw …` diye cevap verdi.
- Şerit çok kısık kırmızı yandı (Pi bekleniyor deseni).
- Kart 1 dakika boyunca kendiliğinden yeniden başlamadı.

A aynı soruya cevap vermez: onun USB’si Pi köprüsünündür.

### 3. USB köprüsü

A’yı Pi’ye, B’yi telefon adaptörüne tak.

```bash
python3 tools/masa_olcum.py kopru
```

**Geçti:** 300/300 cevap, gidiş dönüşün %95’i < 10 ms, bozuk paket 0.

### 4. İki kart arası CAN

```bash
python3 tools/masa_olcum.py izle
```

**Geçti:** 3 sn içinde `Orta kart: hazır` ve `Arka kart: hazır` görünür. Arka kart Pi’ye yalnız CAN’den ulaşabildiği için bu satır hattın iki yönde çalıştığını kanıtlar. `U-034` görünmez.

**Beklenen kodlar, arıza değil:** `U-031` (ön kart yok), `C-065`…`C-072` (park sensörü bağlı değil).

### 5. Tanılama ekranı

```bash
python3 zifyr.py --config ~/masa.json --no-camera --no-gamepad --no-sound
```

Telefondan `http://zifyr.local:8080` → Tanılama.

**Geçti:**
- CAN satırı `2/3 kart yanıt veriyor` der.
- Ana kart ve Arka kart ≈ 25 °C gösterir; park sensörü kodları yüzünden “uyarı” yazmaları normaldir.
- Ön kart “Yanıt yok” ve `U-031` gösterir. Sürüş kilitlidir.

Ctrl+C ile kapat.

### 6. Kart sökülünce arıza kodu

4. adımdaki `izle` açıkken B’nin **USB beslemesini** çek, 5 sn bekle, geri tak. Sonra aynısını yalnız `CANH` telini çekerek yinele.

**Geçti:** her ikisinde de ≈ 1 sn içinde `U-033` gelir; geri takınca 5 sn içinde `U-033` gider ve kart `hazır` olur, elle yeniden başlatma gerekmez. Kopukken `U-034` de çıkabilir (A’nın karelerini onaylayan kart kalmaz); bağlanınca o da geçmeli.

### 7. LED deseni ve CAN yükü

```bash
python3 tools/masa_olcum.py renk --piksel 8
```

**Geçti:** sırayla kırmızı, yeşil, mavi; sonra beyaz nokta ilk LED’den sona koşar, titreme yok. Renkler yer değiştirdiyse `pinler.h` → `COLOR_ORDER`. Betik kapanınca şerit söner; B’yi yeniden başlatınca kısık kırmızı döner.

```bash
python3 tools/masa_olcum.py yuk
```

En ağır sahneyi 20 sn yollar (şeritte 8 LED olsa da arka kartın 94 pikselinin verisi gider).

**Geçti:** yük ≈ %34 (benzetim: %34, 30 kare/sn), en az 28 kare/sn, bozuk kare 0, CAN hata sayacı 0, düşen kare 0. Yük Pi’de en kötü bit doldurmayla **hesaplanır**; osiloskop ölçümü değildir. Ana kartın 128 pikseli USB’de kalır, bu yüzden araçtaki üç kartlı yük bununla ölçülmüş olmaz.

### 8. Gaz komutundan darbeye gecikme

A `GPIO 41` → 1 kΩ → Pi `GPIO 5` telini ve ortak `GND`’yi tak. **ESC takılı değil.**

```bash
python3 tools/masa_olcum.py gecikme --gpio 5
```

```bash
python3 tools/masa_olcum.py gecikme --gpio 5 --yuk
```

| Satır | Geçme ölçütü |
|---|---|
| komut → darbe işleme (USB + kart) | **< 5 ms** (kartlar.md’deki hedef) |
| komut → yeni darbenin başlangıcı | en uzun < 25 ms |
| darbede görülmeyen komut | 0 |
| Pi susunca gaz nötr | 280–350 ms |
| Pi susunca darbe kesildi | 580–650 ms |

**5 ms neyi kapsar?** ESC darbesi 50 Hz: kart yeni değeri hemen yazsa da darbe bir sonraki 20 ms’lik periyotta değişir. Yani toplam gecikme 5 ms’nin altına **inmez**; 0–20 ms (ortalama 10) bekleme eklenir. Betik ikisini ayrı verir: “işleme”, bir sonraki darbeye yetişemeyen komutların en geç olanından bulunur, yani bir alt sınırdır. Sürüşte Pilot çevrimi (50 Hz) 0–20 ms daha ekler. Bu yeterli gelmezse seçenek darbe hızını artırmaktır; önce ESC’nin ve servonun kılavuzuna bakılmalı.

## Sorun çıkarsa

| Belirti | Bak |
|---|---|
| `ANA KART USB'de yok` | “USB” girişi mi? Kablo veri taşıyor mu? `ls /dev/serial/by-id` “Espressif” gösteriyor mu? `groups` içinde `dialout` var mı? Sunucu kapalı mı? |
| Orta kart var, arka yok | B’de `zone_r` mi yüklü? `CTX` / `CRX` ters mi? `CANH` / `CANL` ters mi? Ortak `GND`? 60 Ω? |
| Arka kart gidip geliyor, `U-034` | sonlandırma, gevşek tel, uzun atlama teli |
| `P-065` / `P-066` “çok sıcak” | `GPIO 9` bölücüsü, A’da `GPIO 10` → `3V3` |
| Bozuk paket artıyor | USB kablosu; A’da başka bir şey seri porta yazıyor olabilir |
| Şerit yanmıyor ya da ilk LED yanlış | `DIN` yönü; `5V` pini; gerekiyorsa veriyi 74AHCT125 ile 5 V’a çıkar |
| İşleme ≥ 5 ms | önce `--yuk` olmadan dene. Fark büyükse neden büyük olasılıkla `FastLED.show()` süresidir |
| Kart her ≈ 0,5 sn’de yeniden başlıyor | bekçi zamanlayıcı: döngü takılıyor. `UART` girişinden `pio device monitor` çıktısını sakla |

## `leds.transport` ne zaman `"can"` olur?

Bu ayar yalnız ışıkları değiştirmez: direksiyon, ESC, pil ölçümü, IMU ve GPS de PCA9685 / eski USB kutularından **ANA KART’a geçer**. Masa denemesinin geçmesi tek başına yetmez. Koşullar:

1. Yukarıdaki 8 deneme geçti.
2. **Üç kart da** (`ZONE_F`, `ZONE_M`, `ZONE_R`) araçta. Biri eksikse sürüş kilitlenir (`can.offline_locks_drive`); kilidi kapatarak geçiştirme.
3. Direksiyon ve ESC, ANA KART’ın 74AHCT125 tamponuna bağlı; `DRIVE_EN` 10 kΩ ile yukarıda. GÜÇ KARTI’nın I2C hattı bağlı.
4. CAN: yalnız `ZONE_F` ve `ZONE_R`’de 120 Ω var, A’daki sökülü, hat ≈ 60 Ω.
5. Park sensörü protokolü doğrulandı. Ölçüm gelmezse sensörler arıza verir ve asistan hızı Garaj sınırına indirir.

Adımlar:

1. `config.json`’ı yedekle; `"leds": {"transport": "can"` yap. `can.interface` `"kopru"` kalır.
2. `./install.sh --kart` (Pi kapanınca gücü kestirir), yeniden başlat.
3. Servis kapalı, **tekerlekler havada**: `python3 zifyr.py --check`. Üç kart da ✓ olmalı.
4. `python3 zifyr.py --center-servo`, ardından Garaj modunda gaz ve direksiyon.
5. Sürerken USB kablosunu çek: motor ≈ 0,3 sn’de nötre inmeli, ≈ 0,6 sn’de darbe kesilmeli.

Geri dönüş: ayarı `"esp32"` yap **ve** direksiyon ile ESC’yi PCA9685’e geri tak; tek başına ayar yetmez.

## Park sensörü: tek sensör denemesi (sonra)

**Aday, karar değil:** PUI UTR-1440K-TT-R (Ø14,4 × 9 mm, 40 kHz, sönüm en çok 1,2 ms) + TI TUSS4470 + küçük MCU. Satın alınmadı, ölçülmedi. Hat protokolünü sensör kartındaki MCU’nun yazılımı uygular; `src/park.h` ve `bolge.ino`’daki protokol o yüzden kaba bir taslak olarak kalabilir. PGA460 bu protokolle uyumsuz.

Önce sensörü B kartına bağlamadan, kendi beslemesi ve osiloskopla ölç:

| Ölçüm | Nasıl | Beklenen (hesap ya da veri sayfası) |
|---|---|---|
| Sönüm süresi | 9 Vpp ve 18 Vpp sürüşte ayrı ayrı | ≤ 1,2 ms |
| En yakın mesafe | düz levhayı yaklaştır, yankı sönümden ayrılamayınca dur | en kötü ≈ 24 cm |
| Menzil | 150 cm’de düz levha, iki sürüşte de | yankı her seferinde seçiliyor |
| Zemin yankısı | sensör araçtaki yükseklik ve eğimde (`config.json` → `sonars`: `z`, `tilt`), önü boş | 150 cm’ye kadar sahte yankı yok |

Sonra B kartına bağla. Hat boştayken 3,3 V’u geçmemeli; geçiyorsa seviye çevirici olmadan bağlama. İlk kanal `GPIO 38`’dir (`R1`, 3,3 V’a 4,7 kΩ). Bazı DevKitC-1 sürümlerinde (v1.1) kart üstü RGB LED de `GPIO 38`’dedir; öyleyse `GPIO 39`’u (`R2`) kullan.

**Uzun tetik süresi:** Uzun tetik süresi kodda ve `park-sensorleri.md`’de **200 µs**’dir; ilk denemede osiloskopla ölç.
