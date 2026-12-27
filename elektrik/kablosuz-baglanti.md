# Ana araçta kablo yerine karta oturan bağlantı

25 Aralık 2026. Araştırma ve öneri. Şerit sonradan çizildi: [pi-seridi-sema.md](pi-seridi-sema.md); sayılar farklıysa oradaki geçerlidir. Bu sayfadaki “bugün”, şeritten önceki kurulumdur; şerit artık olağan kurulum. **(T)** tahmin ya da hesap, **[?]** doğrulanamadı. Ölçüler 3D modelden ve kart dosyalarından; K1… kaynaklar sonda.

## 1. Sonuç

**Aynı fikir ana araçta bir yerde gerçekten işe yarar: Pi’nin çevresi.** Kalan kabloların çoğu yerinde kalmalı.

- **Şimdi (ANA KART siparişinden önce):** Pi’nin 40 pinli başlığına oturan küçük bir kart, **Pi şeridi**. 5 V düşürücü ve seri hat onun üstünde. `K_USB`, `K_USBC`, `K_PI` ve ayrı düşürücü modülü kalkar; ANA KART’a tek kısa kablo gider.
- **Pi’yi doğrudan ANA KART’a oturtmak: hayır.** Kart %25 büyür, arka kenarı yeniden çizilir, kazancı şeritten fazla değildir.
- **İlk sürüşten sonra:** çıplak ESP32, kart üstünde IMU ve düşürücüler; hepsi ANA KART’ın ikinci çiziminde birlikte.
- **Kit ile ortak tek “beyin modülü”: hayır.** Ortak olan devre blokları, bağlantı sözleşmesi ve yazılım olmalı.

![Bugün ve öneri](kablosuz-baglanti.svg)

| | Bugün | Pi şeridiyle |
|---|---|---|
| Pi çevresindeki kablo | 3 adet, 27,9 cm | 1 adet, ≈ 9 cm (T) |
| Kablo ucu | 6 (USB-A, 2 × USB-C, 2 klemens, VH) | 2 kilitli fiş + 40 pinli başlık |
| Elle iş | VBUS teli kesilir, 2 klemens sıkılır, modül vidalanır | yok |
| Katta boşalan yer | – | 63 × 27 mm = **17 cm²** ve `K_USBC`’nin 20 mm’lik fiş payı |
| En yüklü uç | `K_USBC` 4 A, sınırının %80’i | başlıkta pin başına 2 A; alınan 2,4 A sınırının %83’ü |

**Dürüst sınır:** araç, kat levhası ve ANA KART küçülmez. Onların boyunu X0 (59,4 mm), pil ağzı ve gövde belirliyor. Kazanç: bir dış modül, iki kablo ve titreşimde çıkabilen USB fişi eksilir.

## 2. Pi 5 için seçenekler

Yükseklikler (cm, yerden): Pi üstü 7,96 · ANA KART altı 8,61, üstü 8,77 · kaputun içi 12,0–13,4.

| Seçenek | Sığıyor mu | Bedel | Karar |
|---|---|---|---|
| A. Pi, ANA KART’ın üstünde, yüzü yukarı | yükseklik yeter | başlık yukarı bakar; karta oturmaz, altından yaylı pim ister | hayır |
| B. Pi, ANA KART’ın üstünde, yüzü aşağı | 16 mm ara gerekir; soğutucu 13,7 mm [K1] | fan karta ≈ 2 mm’den üfler, altında iki düşürücü var; USB yuvaları da 16 mm yüksek | hayır |
| C. ANA KART arkaya dil uzatır, Pi’nin başlığına biner | ancak Pi 180° dönerse: başlık bugün arkada, karttan 88 mm uzakta; dönünce 40 mm | aşağıda | hayır |
| **D. Pi şeridi + tek kablo** | evet | bir küçük kart daha | **şimdi** |
| E. Compute Module 5 | 55 × 40 mm [K2], karta iki 100 pinli fişle oturur | Pi değişir; USB, kamera ve kart yuvası bizim kartımıza çizilir | yalnız ikinci nesil için düşünülür |

**C neden elendi**

- Dil pil fişi cebinin (x −4,5…1,3, s 33,1–37,3) yanından geçip Pi’ye varır. Kart 120 → ≈ 166 mm olur, ≈ 27 cm² eklenir (**+%25**, T).
- X5 ve X2’nin kabloları tam orada dönüyor: ikisi, `K_PI` ve F8 taşınır. Kart kenarı, kat levhası ve kablo yolları yeniden çizilir. Şema kalır; yerleşimin arka üçte biri ve yolların çoğu gider (T).
- Kart altı ile Pi arası 6,5 mm, standart soket ≈ 11 mm ister: Pi 4,5 mm alçalmalı, levhaya ağız açılmalı.
- USB yuvaları sağa geçer: `U1` ≈ 9 cm uzar (T). Silinen 27,9 cm’nin üçte biri geri gelir.
- X0 engel değil: Pi de ANA KART da kat levhasına bağlı, söküm kolu ikisini birlikte kaldırır.

### Pi şeridi

| Konu | Öneri |
|---|---|
| Biçim | L: başlık boyunca 62 × 13,5 mm, microSD ucunda 29 × 16,5 mm daha. ≈ 13 cm² (T). **Fanın üstü açık kalır** |
| Yükseklik | 16 mm yüksek soket, 2 × M2,5 ara direk. Raspberry Pi de soğutucu üstünde 16 mm uzatıcı öneriyor [K1]. Soğutucuya ≈ 2 mm kalır: şeridin altında lehim ucu ≤ 1 mm |
| Üstte kalan | en yüksek parça ≈ 12 mm (T): kaputa ≈ 10 mm, takip etiketi yuvasına ≈ 5 mm. Acil durdurma düğmesinin önünde biter |
| Düşürücü | ZONE_F’deki **LM61480** bloğu: 5,115 V, 8 A; Pi 4 A çeker. Pololu 2866 (40,6 × 20,3 mm) L’ye sığmaz |
| Kablo `K_BEYIN` | 6 tel: `VBAT_PI`, GND, TX, RX, sıfırlama, BOOT. Nano-Fit 2×3: 9 mm en, bugünkü `K_PI` fişi 11,8 mm: **aynı yere girer**. ANA KART’ta başka 2×3 yok, karışmaz. Pin akımı 2,4 A / 5 A = %48 |
| Isı | en kötüde ≈ 2,8 W, artık Pi’nin yanında değil üstünde. Eksisi bu; Pi sıcaklığı şeritli ve şeritsiz ölçülür |
| Ek kazanç | ses açılırsa GPIO 18–21 aynı kartta: `K_SES` de kalkar (T) |

**Pi’nin güç koruması.** Raspberry Pi 5 V pinlerinden beslemeyi kabul ediyor [K3]. USB-C’deki giriş korumasının bu yolda çalışmadığı ikincil bir kaynakta yazıyor [K4] [?]. Bu yüzden:

- F8 (5 A) kalır; şeritte SMBJ5.0A ve ters akım engeli (ideal diyot) olur. Yoksa tezgâhta USB-C de takılınca iki kaynak birbirini besler.
- 5 V pinleri 2 ve 4 paralel, 4 A. Samtec SSQ soketi iki pin yüklüyken pin başına 6,3 A veriyor [K5]; seçilecek 16 mm’lik soketin değeri [?].
- Bütçe değişmez. `usb_max_current_enable=1` **şart**: yoksa USB toplam 600 mA’de kalır [K6], iki kamera 1,0 A ister.

**Seri hat yeter mi?** 921 600 baud = 92 kB/sn.

| Yük, Pi → kart | kB/sn (T) |
|---|---|
| Orta bölgenin 128 pikseli, 30 kare/sn, sıkıştırmasız | 16 |
| CAN’e gidecek kareler, hat %100 dolu | 45 |
| Sürüş komutu, 50 Hz | < 1 |
| **Toplam** | **≈ 62, hattın %67’si** |

Önden giden en uzun paket (240 bayt) sürüş komutunu ≈ 2,7 ms bekletir. Hedef < 5 ms: tutar ama pay azalır, masada ölçülür. Tutmazsa paket kısaltılır ya da hız 2 Mbaud yapılır.

**Hazır ESP32 modülünde tuzak, kit için de geçerli:** GPIO 43 / 44 ANA KART’ta boş. Ama modülün USB-seri yongası GPIO 44’ü sürüyor; aradaki dirençler 0 Ω deniyor [K7] [?]. Pi’nin TX’i oraya bağlanırsa iki çıkış çarpışır. Siparişten önce modülün şemasına bakılır; doğruysa o 0 Ω sökülür ya da kart çıplak ESP32 kullanır. Hat ayrıca 1 kΩ seri direnç ister: kapalı Pi’yi ESP32 beslemesin.

**Arıza nasıl yayılır:** `K_BEYIN` koparsa Pi hem gücünü hem hattı yitirir; ESP32 300 ms’de gazı nötre alır, 600 ms’de çıkışı kapatır. Yanlış sıfırlama da güvenlidir: çıkışlar dirençle kapalıdır. Düşürücü kısa devre olursa 12 V Pi’ye gidebilir; bugün de öyle, TVS ile F8 bunun için var.

## 3. Döküm

### Kat üstü

| Bağlantı | Bugün | Seçenek ve kazanç | Risk | Karar |
|---|---|---|---|---|
| `K_USB` | 8 cm, VBUS elle kesik | Pi şeridinden UART | hız ve gecikme payı | **şimdi** |
| `K_USBC` | 7,6 cm, 4 A | şerit, başlık pinleri | Pi’nin giriş koruması atlanır | **şimdi** |
| `K_PI` | 12,3 cm, VH 2 pim | `K_BEYIN` 2×3 | model denetimi: acil düğmesine bugün 1,05 mm | **şimdi** |
| Pi’nin 5 V modülü | katta ayrı, 63 × 27 mm | şerit: 17 cm² | Pi’nin üstünde ısı | **şimdi** |
| ESP32 modülü | sokette, 69 × 25 × 15,7 mm | çıplak WROOM / MINI: 12 mm alçalır, soket kalkar | fırın dizgisi; arızada elle değişmez | sonra |
| U_5K, U_5M | iki Pololu, 74 USD, sınırlı stok | LM61480 bloğu, ikisi ≈ 22 USD (T) | blok henüz denenmedi | sonra |
| IMU GY-521 | iğne üstünde modül, 21 × 16 mm | yonga karta lehimli: ≈ 3 cm², gevşeyecek iğne yok | yeni yonga = yeni sürücü ve ayar; kart gerilmesi kayma yapar | sonra |
| `K_GPS` | 4 cm düz | karta oturtma | anten düşürücülere yaklaşır | bırak |
| X0 | kör geçme | – | zaten kablosuz | bırak |

**Üçüncü düşürücü ANA KART’a ya da GÜÇ KARTI’na konur mu?** Hayır.

- ANA KART’ta parçalar arası en geniş pay 1 mm; ikinci büyük modül bile sığmamıştı.
- GÜÇ KARTI zaten 30 A’de 5,2 W ısınıyor ve X0’ın 24 pimi dolu; 4 A’lik 5 V hattı yeni pim ister.

### Kameralar

| | USB (bugün) | CSI şerit kablo |
|---|---|---|
| Ön, `U1` 49,2 cm | çalışır, 11 mm’lik kanaldan geçer | resmî en uzun kablo 50 cm [K8]: pay 8 mm. Yana bükülmez, kanala sığması şüpheli (T). **Bırak** |
| Arka, `U2` 13,9 cm | çalışır | 20 cm’lik kablo yeter. **Sonra**, yalnız gecikme ölçülüp USB yetersiz çıkarsa |
| Gecikme | ölçülmedi | Pi 5 için karşılaştırmalı ölçüm bulunamadı [?]; “CSI hızlı” diye karar verilmez |
| İşlemci | kamera JPEG yollar, `usb_copy` açılınca olduğu gibi aktarılır | JPEG’i Pi üretir; yazılım hazır (`picamera2`) |
| Fiş | kilit braketli USB-A | ince mandallı FPC; titreşim ve takma ömrü değeri bulunamadı [?] |

CSI’ye geçiş kamera modülünü ve braketini de değiştirir.

**26 Aralık 2026:** iki kamera girişi yan aynalara ayrıldı ([dikiz-ayna.md](../dikiz-ayna.md#yan-aynalar)). Modelde şerit yolu solda ≈ 30, sağda ≈ 25 cm; 50 cm’lik kablo alınır, fazlası katın üstünde düz katlanır. Ön ve arka kamera USB’de kalır.

### Öbür kartlar

| Bağlantı | Neden kablo kalır | Karar |
|---|---|---|
| X1, X2 (18,2 / 19,2 cm), X5 (23,8 cm) | bölge kartları uçlarda, ayrı sökülen modüllerde | bırak |
| X3L/R, X4L/R, X6 | yan, yüzgeç ve hava modülü ayrı çıkar; kör geçme her birine hizalama pimi ister | bırak |
| X7, `KP_LED` | kaput 62° açılıyor | X7 kaldı; `KP_LED` ve kaput kartı [sonradan kalktı](kablo-ikinci-bakis.md) |
| X9 (6,9 cm) | burun paneli ZONE_F’nin üstüne 2×6 başlıkla oturdu ([burun-istif.md](burun-istif.md)) | **kalktı** (25 Aralık 2026) |
| Park sensörleri, LED uçları, `F_E5`, `R_HALKA` | sensör ve ışık panel çizgisinde; yan LED’ler zaten lehimli | bırak |
| `H_FAN` (8,5 cm) | teli hava kartına lehimlemek bir fişi siler, fan değişimini zorlaştırır | [sonradan kalktı](kablo-ikinci-bakis.md): fanın teli doğrudan X6’ya |
| `J_BAT`, `J_ESC`, motor fazları | 20–29 A ve titreşim; pil her gün çıkar | bırak |
| `J_BAL`, `J_NTC`, `J_STEER`, `J_ESCS`, `J_HALL` | pil, servo ve ESC’nin kendi telleri | bırak |

ZONE_F ve ZONE_R’de ESP32 ve düşürücüler zaten çıplak yonga: orada yapılacak yok.

## 4. Kit ile ortak beyin modülü olur mu?

Olur, ama ayrı ANA KART’tan iyi değil.

- ANA KART’taki ESP32’nin **28 ucu** araca gidiyor. Modül olursa bunlar ve besleme için ≈ 40 pimlik yeni bir kart fişi gerekir; gaz, direksiyon ve izin hattı da o fişten geçer.
- Taşıyıcıda X0, sigortalar, tamponlar, bekçi ve bütün X fişleri kalır. Eksilen yalnız ESP32 modülüdür.
- Kit kartı küçük ve ucuz kalmak ister; ana aracın 28 hattını taşıması onu büyütür.

**Ortak tutulacaklar:** Pi başlığı sözleşmesi (GPIO 14/15, 23/24, 921 600 baud), 5 V bloğu, köprü yazılımı. Kit kartının Pi’ye binen bölümü şeritle aynı çizilebilirse tek PCB, iki dizgi denenir; kit kartının ölçüsü bitmediği için bugün söylenemez [?].

## 5. ANA KART ne kadar değişir?

| Değişiklik | Kaybolan iş (T) | Ne zaman |
|---|---|---|
| **Pi şeridi:** `K_PI` → 2×3 fiş, 4 sinyal yolu, ≈ 6 küçük parça | 150 parçanın 1’i değişir. Yerleşim ve güç alanları kalır; yollar betikle yeniden çizilir (≈ 20 dk hesap), testler ve model güncellenir | siparişten önce |
| Dil (C) | arka üçte bir + yolların çoğu + kat levhası | yapılmaz |
| Çıplak ESP32 + IMU + iki LM61480 | yerleşimin yarısından çoğu | ikinci çizim |

Zaman uygun: sipariş sırası GÜÇ KARTI → ZONE_R → **en son ANA KART**. ZONE kartları gelince düşürücü ve çıplak ESP32 blokları denenmiş olur.

Şeridin parça bedeli ≈ 20–25 USD, kalkan modül ve kablolar ≈ 10–13 USD: araç başına ≈ **+10 USD** (T).

## 6. Sıra

**Kart siparişinden önce**

1. Masada UART köprüsü: 921 600 baud, tam LED yükü, gaz komutu < 5 ms. **Geçmezse USB kalır, şerit yalnız güç verir.**
2. Hazır ESP32 modülünde GPIO 44’ü kimin sürdüğü (kit kartı da bekliyor).
3. ANA KART’ta `K_PI` → 6 uçlu `K_BEYIN`. Modülün USB soketi yedek ve yükleme için erişilir kalır.
4. Pi şeridini çiz; modelde düğme, takip etiketi ve pil fişi yolunu denetle.
5. Pi’yi 5 V pinlerinden 4 A ile 30 dk çalıştır: başlık ≤ 20 °C ısınmalı, düşük gerilim uyarısı çıkmamalı.

**İlk sürüşten sonra:** ANA KART ikinci çizim (ESP32, IMU, düşürücüler birlikte) · arka kamerada CSI, ölçüm isterse.

**Hiç:** Pi’yi ters çevirip karta oturtmak · bölge kartlarını, kapakları ve pili kör geçmeyle bağlamak · Pi’nin düşürücüsünü GÜÇ KARTI’na almak · ön kamerada 50 cm CSI.

## 7. Senin kararın

1. **Pi şeridi ilk siparişe girsin mi?** Öneri: evet. Hayır dersen bugünkü kart olduğu gibi çalışır; sonradan eklemek ANA KART’ın yeniden siparişi demektir.
2. **İkinci nesilde standart Pi 5 mi, Compute Module 5 mi?** Öneri: Pi 5. CM5 yeri en çok küçülten yoldur ama Pi’yi evdeki yedekle değiştirme kolaylığı gider. Bugün karar gerekmez.

## 8. Doğrulanmayanlar

- Şerit çizildi ve modelde denendi: kablo 9,4 cm, çarpışma yok ([ayrıntı](pi-seridi-sema.md#6-kablo-ve-model)).
- LM61480 bloğu L’ye sığdı; ısısı hesap (T), blok hiç üretilmedi.
- HAT+ belgesinin geri besleme bölümü ve Pi 5 şeması okunamadı; ideal diyot önerisi ikincil kaynaktan [K9].
- 16 mm soketin marka, akım ve takma ömrü; Nano-Fit takma ömrü.
- Pi 5’in başlık UART’ında 921 600 baud’un sürekli yükte hatasız çalışması.

## 9. Kaynaklar

Çoğu arama alıntısından okundu; veri sayfalarının tamamı açılmadı.

| | |
|---|---|
| K1 | [Raspberry Pi: Pi 5’i soğutmak](https://www.raspberrypi.com/news/heating-and-cooling-raspberry-pi-5/) (16 mm uzatıcı); soğutucu ölçüsü 63,5 × 42,5 × 13,7 mm: [ELV’deki ürün sayfası](https://media.elv.com/file/253864_info.pdf) |
| K2 | [Compute Module 5 tanıtımı](https://pip-assets.raspberrypi.com/categories/944-raspberry-pi-compute-module-5/documents/RP-008181-DS-10-cm5-product-brief.pdf) |
| K3 | [Raspberry Pi donanım belgesi](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html): 5 V pinleri besleme girişi olabilir |
| K4 | [Pi’yi GPIO’dan beslemek](https://katakata--kata.blogspot.com/2026/03/powering-raspberry-pi-via-gpio.html), kişisel blog |
| K5 | [Samtec SSQ, Mouser](https://www.mouser.com/en/new/samtec/samtec-ssq-socket-strips/) |
| K6 | [Raspberry Pi: Pi 5’te USB güç](https://pip-assets.raspberrypi.com/categories/685-app-notes-guides-whitepapers/documents/RP-009856-WP-1-USB%20Power%20delivery%20on%20Raspberry%20Pi%205.pdf) |
| K7 | [DevKitC-1 v1.1 kılavuzu](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html) (açıldı: 43 / 44 = J3-2 / 3, RST = J1-3, GPIO 0 = J3-14); 0 Ω bilgisi [DeepBlue](https://deepbluembedded.com/esp32-s3-pinout-devkitc-1-datasheet-schematic/) alıntısından |
| K8 | [Resmî Pi 5 kamera kablosu](https://www.raspberrypi.com/products/camera-cable/): 200, 300, 500 mm |
| K9 | [HAT+ belgesi](https://datasheets.raspberrypi.com/hat/hat-plus-specification.pdf) (yalnız içindekiler görüldü); geri besleme özeti [SparkFun](https://learn.sparkfun.com/tutorials/preassembled-40-pin-pi-wedge-hookup-guide/logic-levels-and-power) |

Proje içi: [fisler.md](fisler.md), [ana-kart-sema.md](ana-kart-sema.md), [guc-karti-sema.md](guc-karti-sema.md), [bolge-kartlari-sema.md](bolge-kartlari-sema.md), [can_protokol.md](../pi/can_protokol.md) § 13, `blender/v3/src/tutucu.py`, `elektronik.py`.
