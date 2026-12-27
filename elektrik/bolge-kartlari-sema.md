# Bölge kartları, park sensörü ve modül kartları: şema

Durum: **devre bağlantısı yazıldı ve otomatik denetimden geçti; ZONE kartları (§ 9) ve modül kartları ([ayrı belge](modul-kartlari-sema.md)) çizildi; üretilmedi, uzman gözü bekliyor, hiçbir şey ölçülmedi.** Bacak bacak tanım [`bolge/bolge_devre.py`](bolge/bolge_devre.py), parça numaraları [`bolge/parcalar.py`](bolge/parcalar.py), üretilen liste [`bolge/bolge_devre.csv`](bolge/bolge_devre.csv).

(T) = tahmin ya da hesap, ölçülmedi. [?] = doğrulanamadı.

```bash
cd elektrik && python3 -B -m unittest test_bolge_devre     # denetim + bozma denemeleri
python3 -B bolge/bolge_devre.py --yaz                      # özet, csv ve ağ listesi
```

## 1. Önce karar isteyenler

| # | Konu | Öneri |
|---|---|---|
| 1 | Park sensörünün V+ hattı `netlist.json`’da 5 V | Sigortalı pil hattı (§ 4). Yama hazır: `bolge/vpark_onerisi.py` |
| 2 | V+ 12 V olunca `R_RING` ile `R_P1…4` aynı fiş kalamaz | Konu kapandı: `R_RING` kalktı, halka stop bandından lehimli beslenir (§ 9). 12 V’luk XH fişin takılabileceği 5 V’luk XH yuva ZONE_R’de yok |
| 3 | `bolge.ino` park zamanlaması sensörle uyuşmaz | İki satırlık değişiklik (§ 4) |
| 4 | Kart `BURUN`: X9 | **Kablosu kalktı** (25 Aralık 2026): kart ZONE_F’nin üstüne 2×6 pim başlığıyla oturur ([burun-istif.md](burun-istif.md)) |
| 5 | 3,3 V düşürücü netlist’te 2 A; yük 0,41 A | TPS62162, 1 A |

## 2. ZONE_F ve ZONE_R

| Blok | ZONE_F (70 × 45, 4 kat 1 oz) | ZONE_R (80 × 47, 4 kat, dış 2 oz) |
|---|---|---|
| Beyin | ESP32-S3-MINI-1-N8. EN: 10 kΩ + 1 µF. IO0: 10 kΩ | aynı |
| Yükleme | USB, X9 kart-kart başlığından burun paneline; yedek 1×6 delik `J_PROG` | USB pedleri + `J_PROG` (fiş yok) |
| 5,1 V | LM61480, 8 A; en çok yük 6,0 A | LM61495, 10 A; en çok yük 6,7 A (ikisi de dolu genişleme fişiyle) |
| 3,3 V | TPS62162, 5 V’tan | aynı |
| 6 V | yok | LM62460: **boş yer** |
| CAN | SN65HVD230 + 120 Ω + PESD2CAN | aynı |
| LED tamponu | 74AHCT125: LED + kalkan servosu, 2 kapı boş | üç kapı LED (stop + halka, iki yüzgeç), 1 kapı boş |
| Servolar | kalkan: 5 V darbe | dört servo: 3,3 V darbe, 220 Ω (T); DS sınıfı servoda dene |
| Park | 4 hat: 4,7 kΩ yukarı + 220 Ω seri | aynı |
| Sıcaklık | NTC 10 kΩ **B3950** (Abracon), GPIO 9 | aynı |
| Tanı ışıkları | 12 V, 5 V, 3,3 V yeşil; GPIO 42 veri sarı; GPIO 47 arıza kırmızı | aynı |
| Genişleme | `F_EK`, 6 uçlu PH (§ 10) | `R_EK`, aynı |
| Kit tanıma | yok | `R_KIT`, üç lehim pedi; GPIO 33, 34 (§ 10) |

- LED girişlerinde 100 kΩ aşağı direnç var: ESP32 sıfırlanırken pinler boşta kalır, LED’ler rastgele yanmasın.
- `DRIVE_EN` (X1-8, X2-8) ve ZONE_R’de `PWR_BTN` (X2-4) karta gelir ama kullanılmaz; `pinler.h`’de pinleri yok. Bilerek boş.
- IR ve nişan sürücüsü (MOSFET + direnç) ZONE_F’de değil, **IR tabancasının kendi kartında** (`eklentiler.py`). Şeması ve parça listesi [modul-kartlari-sema.md](modul-kartlari-sema.md#ir_tabanca-yalnız-şema); kartı çizilmedi.
- NTC tuzağı: 0603’te yaygın Murata NCP18XH103 B3380’dir; bu yazılımla 80 °C’de ≈ 9 °C düşük okur (T).

### Tanı ışıkları

LED numaraları ANA KART’ınkiyle aynı: [ana-kart-sema.md](ana-kart-sema.md#tanı-ışıkları). Dirençler: 12 V 10 kΩ, 5 V 2,2 kΩ (5,1 idi, öbür yeşillerin yarısı kadar yanıyordu), 3,3 V 1 kΩ, sarı 1 kΩ, kırmızı 2,2 kΩ (1 idi). Hesapla yeşiller 4–6, sarı kırparken ≈ 20, kırmızı 39 mcd (T).

Yazılımı `pi/bolge/src/tani.h`. Yeşiller doğrudan hattan yanar. Sarı, CAN’den mesaj geldikçe kırpar. Kırmızı açılışta yarım saniye yanar (ışık sağlam mı), sonra sayar:

| Yanıp sönme | Anlamı | İlk bakılacak |
|---|---|---|
| 1 | CAN hattı hatalı | CAN telleri, 120 Ω dirençler |
| 2 | Kart ile Pi’nin yazılım sürümü uyuşmuyor | kartın yazılımını yeniden yükle |
| 3 | Pi susuyor | sarı da kırpmıyorsa CAN kablosu, kırpıyorsa Pi |
| 4 | Isı ya da fan | düşürücü, hava yolu |
| 5 | Sensör yanıt vermiyor | NTC, park sensörü fişleri |

Birden çok arıza varsa en küçük sayı gösterilir. Açık kapak sayılmaz: ışığa bakan kişi kapağı zaten açmıştır. Pi düzgün kapanınca sarı ve kırmızı söner. Ayrıntılı kod telefonda ve burun ekranındadır.

### Düşürücü hesabı (400 kHz, girişte 12,6 V)

Kaynak: TI SNVSBZ4A denklem 5–6, tablo 9-2 [K1]; Coilcraft XAL7070 [K2]. V = 1 V × (1 + 100 kΩ / R_alt).

| | U_5F LM61480 | U_5R LM61495 | U_6R LM62460 (boş yer) |
|---|---|---|---|
| R_alt → çıkış | 24,3 kΩ → 5,115 V | 24,3 kΩ → 5,115 V | 20 kΩ → 6,000 V |
| En küçük bobin | 2,66 µH | 2,13 µH | 4,17 µH |
| Seçilen bobin | XAL7070-472, 4,7 µH | XAL7070-332, 3,3 µH | XAL7070-472 |
| Dalga (tepeden tepeye) | 1,62 A (%20) | 2,30 A (%23) | 1,67 A (%27) |
| Bobin tepe akımı / doyma | 6,8 / 15,2 A | 7,9 / 19,4 A | 5,1 / 15,2 A |
| Bobin kaybı | 0,50 W | 0,42 W | 0,26 W |

Ortak: giriş 2 × 10 µF 50 V + 2 × 470 nF; çıkış 5 × 22 µF 25 V + 220 µF alüminyum; C_FF 15 pF + 4,99 kΩ; RT 40,2 kΩ; VCC 1 µF; CBOOT 100 nF.

**Dikkat:** kısa devrede yonganın akım sınırı (15,6 / 20 A) bobinin doyma akımını biraz geçer. Bobin yumuşak doyar; yine de çıkış kısa devre denemesi yapılmalı (T).

## 3. Alan

Kaba hesap: her parçanın avlusu + delikli fişin öbür yüzdeki lehim payı, vida yerleri çıkarılmış alana bölündü (T). Yerleşim çizimi değildir; ZONE_F ve ZONE_R sonradan çizildi (§ 9).

| Kart | En dolu yüz | Yorum |
|---|---|---|
| ZONE_F | %65 | Çizildi: devre üst yüzde, kablo fişleri alt yüzde (§ 9) |
| ZONE_R | %77 | Çizildi: sığdı, 7 fiş arka yüzde (§ 9) |
| Park Ø15 | arka %57 | İki yüzlü dizgi, 0402 / 0603. Toplam yükseklik ≈ 11,6 mm; sınır 12, **pay yok** (T) |
| BURUN | %55 | Ekran modülü kartın çoğunu kaplar |
| YAN, PORT | %47–50 | Sığdı |

## 4. Park sensörü

**Devre.** V+ → 10 Ω → TUSS4470 (VPWR) ve V+ → TPS70933 → 3,3 V → STM32C011F6 + TUSS4470 (VDD). OUTA / OUTB doğrudan UTR-1440K-TT-R’ye. TUSS değerleri 40 kHz için veri sayfası bağıntılarından [K3]: INP 200 Ω + 330 pF, INN 100 nF, FLT 15 nF, VDRV 2,2 µF.

**Neden pil hattı.** Tepeden tepeye sürüş 2 × VDRV’dir. V+ 5 V iken ≈ 9 Vpp kalır. Pil hattında 16 Vpp bütün pil aralığında güvenli; 18 Vpp pil 9,9 V’a inince tutmayabilir (T). UTR sınırı 140 Vpp [K4]. VDRV sıfırlamada kapalıdır, SPI ile açılmalıdır.

**Besleme değişikliği** (12 sensör, 20 mA’lik (T) yük; **netlist.json’a ve ANA KART’a işlendi**, 23 Aralık 2026):

| Yer | Önce | Şimdi |
|---|---|---|
| `F_P1…4` pim 1 | `V5_F` | `VPARK_F` = VBAT_F → PTC `F_PKF` |
| `R_P1…4` pim 1 | `V5_R` | `VPARK_R` = VBAT_R → PTC `F_PKR` |
| `YL_P1/2`, `YR_P1/2` pim 1 | `V5_X3L/R` | `VPARK_M` |
| `X3L`, `X3R` pim 7 | boş | `VPARK_M` (ANA KART’ta VBAT → PTC `F_PKM`), birer tel |
| `R_RING` | XH 1×3 | PH 1×3; 25 Aralık’ta kalktı (§ 9) |

PTC: Bourns MF-MSMF050-2, 0,5 A tutma, 15 V. `denetim.py` 0 hata. X4’e dokunmaz. Değişikliği yapan betik `bolge/vpark_onerisi.py`; yeniden çalıştırılırsa bir şey değiştirmez.

**Hat protokolü: uyuşmuyor.** Kart hattı 50 ya da 200 µs çeker, bırakır ve ilk yükselmeyi “çınlama bitti” sayar. Sensör darbenin uzunluğunu ancak hat bırakılınca bilir; hattı 5–20 µs sonra tutar. O kısacık yükselme çınlama yerine geçer, `ring < 80` olur ve **sağlam sensör “yanıt yok” arızası verir**. `pi/bolge/bolge.ino` için öneri:

```cpp
// parkEdge(): t satırından sonra
if (c.st == 1 && t - c.t0 < 80) return;      // sensör hattı devralana kadar kör
// parkPoll(): "if (st == 1) ring = parkListen;" yerine
if (st == 1) ring = digitalRead(PARK_PIN[c]) ? 0 : parkListen;   // hat yüksek: sensör yok; düşük: hiç bırakılmadı
```

Sensör yazılımının sözü: bırakıldıktan sonra ≤ 20 µs içinde hattı tut, en az 100 µs ve çınlama bitene kadar bırakma, sonra yankıda yeniden çek. Patlama, bırakılmadan sabit süre sonra başlasın.

- Süreler: çınlama ≈ 1,4 ms (sınır 1,8), dinleme 9,5 + 1 ms (dilim 12,5): sığar (T).
- Zarf süzgeci yankıyı ≈ 0,1–0,2 ms geciktirir; mesafe **1,7–3,4 cm fazla** okunur (T), yani tehlikeli yönde. Kalibre edilen bir düzeltme sabiti gerekir.
- Sensör yazılımı (STM32) **henüz yok**.

## 5. Dört modül kartı

HAVA ve KAPUT kartları 2026-12-25’te tasarımdan çıktı: fanın teli doğrudan X6’ya, X7 doğrudan kaput LED şeridine gider ([neden ve geri dönüş](kablo-ikinci-bakis.md)). KAPUT’un üç parçası (330 Ω, 220 µF, 100 nF) şeridin ucuna geçti.

| Kart | Fişler | Kart üstünde |
|---|---|---|
| YAN_L | X3L; YL_P1 (SFL), YL_P2 (SRL); LED pedi | 330 Ω, 220 µF, 100 nF; V+ için 10 µF |
| YAN_R | X3R; YR_P1 (**SRR**), YR_P2 (**SFR**); LED pedi | aynı; kanal sırası L’nin tersi |
| BURUN | X9 (altta, 2×6 erkek başlık) | ekran, düğme, USB-C, 2 × 5,1 kΩ (CC), USBLC6-2. **VBUS araca bağlanmaz** |
| PORT | X5 (altta) ↔ manyetik fiş, 1:1; 7 boş | 8 × WS2812B-2020, 8 × 100 nF, 10 µF, `PTC1` 0,5 A; `R_HALKA` pedleri (stop bandından) |

PORT’ta şarj eksisi (`CHG_N`) ile LED toprağı **kart üstünde birleştirilmez**. Şarj yolları 3 A: 1 oz bakırda en az 1,4 mm (IPC-2221, 10 °C, hesap); ≥ 3 mm çiz.

**Tek panel, 94 × 82 mm** (üst ve alt 5 mm ray, aralar ≥ 2 mm, kırma köprüsü). Sol alt köşeler, mm:

| Kart | x, y | Boy |
|---|---|---|
| YAN_L / YAN_R | 1, 7 / 48, 7 | 45 × 18 |
| BURUN | 1, 27 | 60 × 24,5 (arka köşede kulak) |
| PORT | 1, 53,5 | 52 × 23,4 |

Tek panel tek kalınlık ve tek bakır demektir: 1,6 mm, 1 oz. PORT bu yüzden 1 oz’a indi; 3 A’lik yollar ≥ 3 mm alan olarak çizildi. PARK dört katlı ve 0,8 mm olduğu için bu panele girmez.

## 6. Parçalar ve fiyat

Tam liste `bolge/bolge_devre.csv`. Önemliler (USD, 1 adet, 23 Aralık 2026 arama sonuçları; siparişten önce yeniden bak):

| Parça | Adet | Birim | Parça | Adet | Birim |
|---|---|---|---|---|---|
| ESP32-S3-MINI-1-N8 | 2 | 5,43 | TUSS4470TRTJR | 12 | 3,62 |
| LM61480RPHR | 1 | 5,08 | UTR-1440K-TT-R | 12 | 9,37 |
| LM61495RPHR | 1 | 5,83 | STM32C011F6U6TR | 12 | 1,63 |
| XAL7070-472MEC | 1 | 4,06 | SN65HVD230DR | 2 | 2,18 |
| TPS62162DSGR | 2 | 1,57 | XAL7070-332MEC | 1 | [?] |

Fiyatı bilinenlerin toplamı ≈ 235 USD; ≈ 182 USD’si on iki park sensörü. Fişlerin çoğunun, kartların ve dizginin fiyatı **dahil değil** [?]. Numarası kesinleşmeyenler: manyetik fiş, düğme.

## 7. İlk deneme yolu: bu kartlar olmadan

İlk sürüş için bu kartların hiçbiri **gerekmez**. Bütün araç için kurulum [`../ilk-deneme.md`](../ilk-deneme.md)’dedir; burada yalnız ön ve arka kart var. Yazılım: `platformio.ini` → `zone_f_ilk` ve `zone_r_ilk` (bağlı olmayan ölçüm pinleri “takılı değil” sayılır).

| İşlev | Hazır parça | Bağlantı |
|---|---|---|
| Beyin (F ve R) | ESP32-S3 N8R2 geliştirme kartı, 2 adet | pinler `pinler.h` ile aynı |
| CAN | SN65HVD230 modülü, 2 adet | GPIO 1 → CTX, 2 → CRX. **F ve R’de 120 Ω kalır, ANA KART modülünde sökülür**; ölçüm ≈ 60 Ω |
| 5 V | Pi’nin USB’si | Pi’yi besleyen HCW-P715 %89 dolu: **LED şeridi buradan beslenmez**; 8’li NeoPixel en çok 0,5 A (T), ayrı 5 V ister |
| LED tamponu | 74HCT125 DIP-14 (sepette) | LED0; boş girişler GND’ye |
| Sıcaklık | gerekmez | `_ilk` yazılımı NTC’yi okumaz. Normal `zone_f` / `zone_r` yüklenirse GPIO 9’a 10 kΩ + 10 kΩ (sahte 25 °C) |
| Düğme | BAT54 ya da 1N5819 | anot GPIO 15 (F), katot `PWR_BTN` |

Alışveriş listesindeki 3 ESP32 ve 3 CAN modülü (F, orta, R) bu yola **yeter**.

| İlk sürüşte | İşlevler |
|---|---|
| **Şart** | F ve R kartlarının CAN’de canlı olması (biri yoksa sürüş kilitlenir), ortak GND, dal sigortası |
| İyi olur | Stop bandı: 8’li NeoPixel, R kartı GPIO 4 |
| **Ertelenir** | Park sensörleri, burun ekranı, IR / nişan, şarj halkası, bütün servolar, kapak algılayıcıları, SHT40, yüzgeç / yan / kaput LED’leri |

Park sensörü yokken kart “takılı değil” bildirir (`_ilk` yazılımı; normal yazılımda “arıza”). Normal kipte ön ve arkada ölçen hiç sensör yoksa sürüş **kilitlidir**; yalnız bir yön körse **Garaj** sınırı uygulanır. Sensörsüz ilk araç yalnız `ilk_deneme.acik` ile, gaz %12’de sürülür ([`ilk-acilis.md`](../ilk-acilis.md)). `offline_locks_drive` kapatılmaz.

## 8. Siparişten önce

1. § 1’deki beş karar.
2. Bir park sensörü masada denensin (UTR + TUSS4470 + çevirici); 12’li sipariş ondan sonra.
3. [?] kalan numaralar; SHT40 ve PESD2CAN bacak sırası üretici sayfasından.
4. ZONE_F ve ZONE_R: § 9’daki liste. Modül kartları ve park sensörü: [modul-kartlari-sema.md](modul-kartlari-sema.md#siparişten-önce).
5. Dizgi sonrası ilk açılış: akım sınırlı kaynak, 5,1 V ve 3,3 V ölçümü, sonra LED ve CAN.

## 9. ZONE_F ve ZONE_R kart çizimi

Dosyalar [`bolge/kicad/`](bolge/kicad/README.md). **Sipariş izni değildir**: kartlar üretilmedi, ölçülmedi, uzman bakmadı. Bu bölümdeki bütün sayılar hesaptır.

![ZONE_F](bolge/kicad/zone_f_kart.png)

![ZONE_R ön yüz](bolge/kicad/zone_r_kart.png)

![ZONE_R arka yüz](bolge/kicad/zone_r_arka.png)

| Denetim | ZONE_F (70 × 45) | ZONE_R (80 × 47) |
|---|---|---|
| KiCad 10.0.9 kural denetimi | 0 hata, 0 bağlanmamış, 13 uyarı (kenara dayalı yatık fişlerin baskı çizgisi) | 0 hata, 0 bağlanmamış, 12 uyarı (kenardan taşan R_L4, R_P1, X4R ve R_EK gövdelerinin baskı çizgisi) |
| Netlist | 103 parçanın her bacağı `bolge_devre.net.json` ile aynı ağda | 140 parça, aynı |
| Dizilmeyen | 2 | 27 (6 V bölümü ve seçenek fişleri) |
| Dizgi | SMD ve X9 soketi üst yüzde; altta 10 delikli fiş (ikisi dizilmez) | SMD yalnız ön yüzde; arkada 6 delikli fiş |

### Katlar

4 kat, 1,6 mm. En ince yol ve aralık 0,2 mm, delik 0,6 / 0,3 mm. Ara yalıtkan kalınlıkları (T).

| Kat | ZONE_F (dış 1 oz, iç 0,5 oz) | ZONE_R (dış 2 oz, iç 1 oz) |
|---|---|---|
| Üst | parçalar, düşürücü alanları, sinyal | aynı |
| İç 1 | kesintisiz GND, hiçbir yol geçmez | aynı |
| İç 2 | `V3_F`; `VBAT_F` ve `V5_F` adaları | `V3_R`; ortada `VBAT_R` adası, birkaç kısa sinyal |
| Alt | `V5_F` alanı, sinyal, GND | `V5_R` ve `V6_R` alanları, sinyal, GND |

2 oz dış bakırda 0,2 mm yol ve aralık **yapılıyor** (25 Aralık 2026): [JLCPCB](https://jlcpcb.com/capabilities/pcb-capabilities) çok katlıda en az 0,15 / 0,15 mm yazıyor. [PCBWay](https://www.pcbway.com/capabilities.html) “normal” sınıfta 0,178 / 0,203, “orta” sınıfta 0,152 / 0,178 mm yazıyor; bizim 0,20 aralık “orta” sınıfa düşer, fiyatı artabilir. ZONE_R 2 oz kalır, akım hesabı değişmez.

### Akım

Akımlar netlist bütçesi. Direnç karttaki gerçek bakırdan çözüldü (`zone_f_akim.json`, `zone_r_akim.json`, 25 °C). Isı benzetimi değildir.

| Kart | Ağ | Akım | En çok düşüm | Bakır kaybı | Dış katta en yoğun |
|---|---|---|---|---|---|
| F | `VBAT_F` | 3,5 A | 13 mV | 0,04 W | 1,5 A/mm |
| F | `V5_F` | 5,95 A | LED fişi 7 mV; kalkan servosu 10 mV | 0,05 W | 1,4 A/mm |
| F | GND dönüşü | 6,0 A | 10 mV | 0,05 W | 1,9 A/mm |
| R | `VBAT_R` | 6,9 A | 14 mV | 0,06 W | 2,6 A/mm |
| R | `V5_R` | 6,7 A | 7 mV | 0,04 W | 2,4 A/mm |
| R | `V6_R` (dizilirse) | 4,3 A | 12 mV | 0,04 W | 1,7 A/mm |
| R | GND dönüşü | 6,8 A | 4 mV | 0,02 W | 1,9 A/mm |

- **Dar yer:** düşürücünün SW bacağı çıkışı, ZONE_F 4,7 ve ZONE_R 5,1 A/mm (ortalama akım). Yol 0,35 mm’lik bacaktan başlar ve hemen genişler.
- En yüklü geçiş deliği 1,1 A.
- Yonganın kendi kaybı bakırınkinden çok büyük (§ 2, düşürücü hesabı). Kartın gerçek sıcaklığı ilk örnekte ölçülecek.

### Elle yönetilen yerler

- **Düşürücü** (üç blok aynı kalıp, TI SNVSBZ4A 11.1): iki 470 nF, pedi VIN ve PGND bacaklarına 0,64 mm. SW alanı 25–28 mm², yalnız üst katta ve deliksiz. Geri besleme direnci FB bacağına 1,5 mm, bobine 9 mm ve daha uzak. Yonganın çevresinde (7 mm) U_5F’de 13, U_5R’de 15, dizilmeyen U_6R’de 10 GND deliği.
- **NTC:** ZONE_F’de düşürücüden 7,8 mm, ZONE_R’de 5 V düşürücüsünden 4,4 mm. ZONE_R’de 6 V düşürücüsü 30 mm uzakta: NTC onu **görmez**.
- **CAN:** ZONE_F 15 / 19 mm, ZONE_R 20 / 18 mm. Hat üst katta, altında kesintisiz GND; her kartta kısa bir parça başka kata iner. Empedans hesaplanmadı; 500 kbit/s’de önemsiz (T).
- **LED verisi:** seri direnç tamponun çıkışına 1–8 mm. Devredeki değer 330 Ω (ANA KART’ta 33 Ω).
- **Anten:** ESP32’nin anteni kart kenarında; altında ve önünde hiçbir katta bakır yok. İki kartta da üst (v büyük) kenar. ZONE_F’de bu kenar aracın arkasına, 3,5 mm ötedeki amortisör kulesine bakar: kule plastik değilse menzil düşer [?].
- ESP32’nin alt pedi çevresinde 5–6 GND deliği var; Espressif’in örneğinde 12. Alt pedi lehimlemek zorunlu değil, ısı için yararlı [K5]: engel değil.

### Fiş yerleri

3D model fişleri, vidaları, dış hattı ve gövdeleri bu iki karttan okur (`blender/v3/src/bolge_pcb.py`). ZONE_F’nin bütün fişleri 25 Aralık 2026’da alt yüze, kablosunun geldiği kenara alındı ([burun-istif.md](burun-istif.md)).

ZONE_R’nin fişleri 25 Aralık 2026’da montaj ve bakıma göre yeniden dizildi. Kural: **araçta takılıp sökülen fiş arka yüzde**, arka servis ağzının önünde; ön yüzde yalnız modül tezgâhtayken takılan iki fiş. Ağız ortası, mm (u: kartın önünden bakınca soldan sağa, yani aracın sağından soluna; v: alttan yukarı):

| Fiş | Önce (yüz; u; v) | Şimdi (yüz; u; v) | Neden |
|---|---|---|---|
| X2 | ön; 57,6; 35,5 | **arka; 58,5; 35,5** | Önde mandalı amortisör kulesine bakıyordu, arada 5 mm vardı; oysa fiş modül araca takıldıktan sonra takılır |
| X4L | arka; 61,35; 12,1 | arka; 61,35; **22,4** | Yüzgece yukarı gider; R_P1’in kablosuyla artık kesişmiyor |
| R_P1 | arka; 74,0; 34,1 | **ön; 80,0; 11,0** | Sensörü altta: kablo dolanmadan iner. Tezgâh fişi |
| R_P2 | arka; 58,0; 23,4 | arka; 59,0; **12,5** | Sensörünün hizası; üstünden kablo geçmiyor |
| R_L4 | ön; 80,0; 22,8 | ön; 80,0; **33,0** | R_P1’e yer açtı, şeride yakın köşe |
| X4R, R_P3, R_P4 | arka; −0,5; 36,5 · 0,8; 23,2 · 0,8; 12,5 | aynı | Zaten en iyi yer: kablo düz çıkar, önü boş |
| R_RING | arka, dik; 48,2; 4,7 | **yok** | Halka stop bandının ucundan beslenir (aşağıda) |
| R_E2, R_E8 (dizilmez) | ön; 77,8 / 74,3; 13,9 | ön; 77,8 / 74,3; 23,8 | R_L4 ile R_P1’in arası; dik servo fişi ≈ 20 mm ister (T) |

![Arka modül, önce ve şimdi](arka-soket.jpg)

R_LID0, R_LID1, R_TC, F_E1 ve F_LID için `*_yerles.json`’a bak. `MODEL` artık bu yerleri taşır, `SAPMA` boştur.

### Şarj halkası: stop zincirinin sonu

PORT’taki 8 piksel ZONE_R’den ayrı kabloyla değil, **arka stop bandının son pikselinden** (50.) beslenir: zincir 58 piksel, halka 50–57. sırada. `R_HALKA`: 3 × 28 AWG, iki ucu lehimli kısa kuyruk; 5 V ve GND bandın ortadaki kesim pedinden, veri bandın sağ ucundan şerit yuvasında geri döner (30 AWG, ≈ 12–15 cm, (T)).

- **Neden sonda:** veri tek yönde akar. Halkadaki ölü piksel ya da kopuk tel yalnız ondan sonrakini karartır; stop bandı önce gelir, etkilenmez. Ortada olsaydı aynı arıza bandın yarısını söndürürdü.
- **Kısa devre:** PORT’ta 5 V girişinde `PTC1` (0,5 A, 1206). Halkadaki kısa devre `V5_R`’yi çekemez; eski `R_RING`’de böyle bir koruma yoktu. Kalan açık: PTC’den önceki kuyruk ezilir ya da kopup toprağa değerse stop da söner. Lehim yerleri makaronlanır, kuyruk bağla tutulur.
- **Bandın kendisi bozulursa** o pikselden sonrası ve halka söner; bu, halkadan bağımsız eski durumdur.
- **Yazılım:** halkayı yine ZONE_R çizer (`renderRing`), Pi’nin 288 piksellik sırası ve harita CRC’si değişmedi. Halkanın renkleri zincir yazılırken sona eklenir (`fillChain`). Pi kapalıyken de çalışır.
- **Süre:** 58 piksel ≈ 1,7 ms (T); en uzun zincir hâlâ ZONE_F’nin 70’i.
- **Akım:** `R_L4` en çok 1,50 + 0,24 = 1,74 A / uç (sınır 4 A). ZONE_R’nin toplam yükü değişmedi.
- **Boşa çıkanlar:** GPIO21, 74AHCT125’in 4. kapısı, R_RING’in yeri. GPIO21 yedek; kartta bağlı değil.
- **Sökme:** band da port kartı da M-ARKA taşıyıcısında. Port kartı için X5 ve iki vida sökülür, kart 5 cm’lik kuyruk payı kadar kalkar; tam ayırmak için üç tel lehimden alınır.

- ZONE_R’nin boyu **47 mm**; belgelerde ve `netlist.json`’da 50 yazıyordu, düzeltildi.
- Kartlarda kenar girintisi yok, dört köşe pahlı (2,2 mm); model de böyle.
- ZONE_R’de CE_X4L / R Ø6,3: Ø8 sığmadı. U_6R’nin ayrı 220 µF’ı kalktı, aynı çıkışta 470 µF `CE_V6` var.

### Fiş kuralı

ANA KART’taki `fis_alti` kuralı aynen kullanıldı, iki yüze uygulandı: fişin gövdesi, takma yolu, lastik ucu ve düz kablosu altındaki parça, boşluktan alçak olmalı. Öbür yüzden gelen lehim ucu 1,0 mm sayılır.

- ZONE_F’de yatık fişler alt yüzde kenara dayalı, takma yolu kartın dışında. Dik fişin 3 mm çevresinde 3 mm’den yüksek parça yok (`CE_V6` R_LID1’in dibindeydi, taşındı).
- ZONE_F’nin burun panelinin altında kalan yerinde parça en çok 8 mm; tanı ışıkları panelin gölgesinin dışında.
- **ZONE_R’de elle lehimlenen fişlerin ucu 1,0 mm’den uzun kalmamalı:** arkadaki fişlerin altında kesilecek.
- Fiş ölçüleri 3D modelden (T).

### Siparişten önce

- [x] ZONE_R’nin fiş yerleri 3D modele işlendi: kablo yolu, komşu parça, takma payı (25 Aralık 2026). Gerçek parçayla denenmedi.
- [x] Nano-Fit numaraları doğrulandı (25 Aralık): [fisler.md](fisler.md#nano-fit-numaraları).
- [x] JST fişler: PH delik Ø 0,75 (çizim 0,7 +0,1), XH Ø 0,95 (0,9 +0,1), aralar 2,0 ve 2,5 mm: uygun ([PH](https://cdn.sparkfun.com/assets/0/e/f/7/2/ePH.pdf), [XH](https://pcb.mit.edu/labs/lab_01_KiCAD/eXH.pdf)).
- [ ] Micro-Fit (X1, X2) ve Nano-Fit: Molex çizimi açılamadı. Kılıflar KiCad’in Molex çizimine dayanan kütüphanesinden. Kâğıt denemesinde her numaradan bir fiş, bacakları ve plastik pimiyle denenecek.
- [ ] Düşürücülerin çevresindeki küçük parçalar 0,64–0,8 mm uzakta; JLCPCB bu yonga türü için 1,0 mm öneriyor. TI kondansatörü bacağın dibinde istediği için bilerek böyle: dizgiciye sorulacak.
- [ ] İki kart 1:1 kâğıda basılıp gerçek fişler üstüne konsun; fiş altı boşluğu ölçülsün.
- [x] 2,2 µH bobin ve üç kondansatör seçildi, kart değişmedi: [aşağıda](#seçilen-güç-parçaları).
- [x] ESP32-S3-MINI-1 pedleri Espressif’in v1.7 çizimiyle (şekil 11-1) karşılaştırıldı: 60 ped, köşeler, alt ped ve anten payı aynı; 65 bacağın görevi de tablo 3-1 ile aynı. Tek fark alt pedin 1. bacak köşesindeki 0,6 mm pah. Anten alanında hiçbir katta bakır, yol ya da delik yok.
- [x] ZONE_R: 2 oz’da 0,2 mm yapılıyor, yukarıda “Katlar”.
- [x] TI’ın örnek yerleşimiyle karşılaştırıldı: [aşağıda](#ti-yerleşimiyle-karşılaştırma). Siparişi durduran sapma yok.
- [ ] İkinci göz: kart uzmanı.
- [ ] ZONE_F siparişinden önce ZONE_R’nin ilk örneği ısı ve dalgalanma için ölçülsün.

### Seçilen güç parçaları

25 Aralık 2026; alınmadı, ölçülmedi.

| Yer | Parça | Neden uyar |
|---|---|---|
| `L_U_3`, 2,2 µH | Coilcraft `XFL4020-222MEC` | 4 × 4 × 2,1 mm, kartın pedi bu ailenin. Yük 0,41 A, 5 V girişte tepe ≈ 0,6 A (T); doyma 3,1 A. 23,5 mΩ’da 4 mW ısı ([Coilcraft](https://e2e.ti.com/cfs-file/__key/communityserver-discussions-components-files/196/xfl4020_2D00_270756.pdf), arama alıntısı) |
| `CE_U_5F`, `CE_U_5R`, 220 µF | Panasonic `EEE-FK1E221P`, 25 V | Ø 8 × 10,2 mm. **Önceki `EEE-FK1C221P` yanlıştı:** o Ø 8 × 6,2’dir ve pedler arası 2,2 mm ister, kartta 3,0 var. Yenisi 3,1 ister. 0,16 Ω, 600 mA |
| `CE_X4L`, `CE_X4R`, 220 µF | Panasonic `EEE-FK1C221XP`, 16 V | Ø 6,3 × 7,7 mm; 0,34 Ω, 280 mA |
| `CE_V6`, 470 µF (dizilmez) | Panasonic `EEE-FK1E471P`, 25 V | Ø 10 × 10,2 mm; 0,08 Ω, 850 mA. 16 V’luk 470 µF Ø 8’dir, bu pede uymaz |

- Kondansatör ölçüleri ve önerilen pedler: [Panasonic FK belgesi](https://docs.rs-online.com/2a16/A700000015346754.pdf).
- 5 V çıkışında 400 kHz dalgalanmanın neredeyse hepsini beş seramik taşır; alüminyuma ≈ 0,02–0,03 A düşer (T).
- YAN_L ve YAN_R de aynı değeri kullanıyor: o kartlar çizilirken yükseklik 6,2 değil 10,2 mm alınacak.

### TI yerleşimiyle karşılaştırma

Kaynak: [K1] SNVSBZ4A, bölüm 11 ve şekil 11-2. Ölçüler kart dosyasından, pedden pede.

| TI’ın istediği | Bizde | Sonuç |
|---|---|---|
| Giriş kondansatörü iki VIN / PGND çiftinin dibinde, simetrik | iki yanda 470 nF 0,64 mm, 10 µF 2,3 mm | uyuyor |
| İki VIN’i orta katta birleştir | iç 2’de VBAT adası | uyuyor |
| CBOOT ve RBOOT yakın; SW yolu yonganın altından, VIN2 ile RBOOT arasından | RBOOT 0,7 mm, yol aynı yerden; CBOOT 2,9 mm | uyuyor |
| VCC kondansatörü VCC ve AGND’nin dibinde | VCC ucu 1,1 mm, **GND ucu AGND’ye 3,1 mm** | sapma, küçük |
| Geri besleme dirençleri FB’nin dibinde | alt direnç 0,7 mm; **üst direnç ve ileri besleme 4,2 mm** | sapma, küçük; SW’den uzak |
| SW küçük, kısa, geniş | üst katta 25–28 mm², deliksiz; bobin 2,2 mm | uyuyor |
| Altta kesintisiz GND | iç 1 | uyuyor |
| Yonganın altında, AGND yakınında üç GND deliği | **U_5F ve U_5R’de bir, U_6R’de hiç** | sapma: ısı biraz daha zor çıkar |
| Bakır 2 / 1 / 1 / 2 oz, en az 1 oz | ZONE_R öyle; **ZONE_F 1 / 0,5 / 0,5 / 1** | sapma: ZONE_F daha çok ısınır |

Dört sapma da ısı ya da gürültü payını azaltır, devreyi bozmaz. Düzeltmek düşürücünün çevresini yeniden çizmek demek; ilk örnek ölçülmeden yapılmadı. Ölçüm: 5 V hattından 6 A, 10 dakika, açık masa; yonganın üstü 90 °C’yi ve SW’deki sivri uç 20 V’u geçerse yeniden çizilir (T).

## 10. Genişleme fişi: F_EK ve R_EK

Sonradan takılacak modüller için her kartta aynı fiş: JST PH, dik, 6 uç (`B6B-PH-K-S`); ZONE_F’de alt yüzde. Araçta 6 uçlu başka PH yok, yanlış yere takılamaz. **Yeri ayrılan iki modül:** zemin sensörü VL53L0X (uç 1–4, `opsiyon.dusme`) ve kızılötesi alıcı TSOP38238 (uç 1, 2, 6). İkisinin yazılımı, kablosu ve yeri hazır; parçalar takılmadı.

| Uç | Hat | F_EK | R_EK |
|---|---|---|---|
| 1 | 5 V, 0,5 A sigortalı (`PTC2`, kendini toparlar; sıcakta 0,35 A) | `V5_EKF` | `V5_EKR` |
| 2 | Toprak | GND | GND |
| 3 | SDA | GPIO 35 | GPIO 35 |
| 4 | SCL | GPIO 36 | GPIO 36 |
| 5 | TX (karttan modüle) | GPIO 37 | GPIO 37 |
| 6 | RX (modülden karta) | GPIO 38 | GPIO 14, analog da okur |

- **5. uçta bugün tel yok.** Kartta hat GPIO 37’ye gider, zemin sensörü ve alıcı kullanmaz. `netlist.json` bunu “hat BOS, `kartta`: `F_EKTX` / `R_EKTX`” diye yazar; `bolge_devre.py` kart ucunu, kablo testi telin yokluğunu denetler.
- **Açılış pimi değiller** (0, 3, 45, 46), 19 / 20 (USB) de değil. Yalnız hazır kartta (DevKitC-1) dikkat: v1.1’de kart üstü renkli LED de GPIO 38’dedir, ön alıcıyla çakışır; 8 MB’lık sekizli PSRAM’li modüllerde (N8R8, N16R8) 35, 36 ve 37 doludur.
- **Sinyaller 3,3 V.** 5 V sinyal veren modül seviye çevirici ister. Modül 3,3 V istiyorsa kendi düşürücüsünü taşır.
- **Dört uç da başka işe verilebilir:** hattın görevini ESP32’de yazılım seçer. 3 ve 4’te 4,7 kΩ yukarı çekme takılıdır. Örnek: iki teker hız sensörü (3, 4) ile bir radar (5, 6) aynı fişten çıkar.
- **I2C ekranın ya da SHT40’ın hattı değildir**, ESP32’nin ikinci denetleyicisidir. Bozuk modül kartın öbür işlerini tutamaz; bu yüzden sıcak takma tamponu konmadı. Yine de modül araç kapalıyken takılır.
- Her sinyalde 100 Ω seri direnç, 5 V’ta 10 µF var. **ESD diyotu yok:** uzun ya da dışarı çıkan kabloda modülün kendi kartında olmalı.
- Uçlar hem ESP32-S3-MINI-1’de hem ilk denemedeki DevKitC-1’de vardır. GPIO 26, 33 ve 34 yalnız MINI-1’de; 33 ve 34 arka kartta kit tanıma pedlerine bağlandı (aşağıda), 26 boş.
- **Kimlik:** kartın kimliği ESP32’nin değişmez MAC adresidir, ayrı yonga gerekmez. Modülün kimliği modülde durur: I2C EEPROM, adres 0x50. Yalnız kural, kod yazılmadı.
- **Bütçe:** iki fiş de dolu (2 × 0,5 A) iken `denetim.py` 0 hata verir; elektronik hattının en kötüsü 15,4 A’dan 15,9 A’ya çıkar. Bugünkü iki modül 0,042 A çeker ve `netlist.json` yük listesindedir.
- **Yer (modelden):** F_EK aşağı bakar, ağzının altında ≈ 40 mm boş (T). R_EK’te **≈ 11 mm** (amortisör kulesi): teller gövdenin hemen arkasında tek tek aşağı kırılır, makaronla bağlanır; modelde kuleye 2,2 mm kalır. R_EK’in gövdesi kart kenarından 0,7 mm taşar.
- **`PTC2` = Bourns MF-NSMF050-2** (25 Aralık 2026): 1206, 0,5 A tutar, 1 A’de atar, 13,2 V, 0,15–0,70 Ω, 3,2 × 1,6 × 0,85 mm ([LCSC C75464](https://www.lcsc.com/product-detail/C75464.html), [DigiKey](https://www.digikey.com/en/product-highlight/b/bourns/multifuse-polymer-ptc-resettable-fuses-mf-nsmf-series)). Hat 5,1 V; araya yanlışlıkla pil gerilimi (12,6 V) gelse de sınırın altında. Kılıf karttakiyle aynı; üreticinin önerdiği ped çizimi okunmadı [?].
- **Sıcakta daha az tutar:** 40 °C’de 0,44, 60 °C’de 0,35, 85 °C’de 0,26 A ([Bourns tablosu, arama alıntısından](https://www.farnell.com/datasheets/3273781.pdf) [?]). Modülün sürekli akımı **0,35 A’i geçmemeli**; daha çok isteyen modül kendi beslemesini taşır. Stok sayısı okunamadı; sipariş günü bakılır.

### Kit tanıma pedleri: R_KIT (yalnız ZONE_R)

Takılı kiti (Güç, Hız, Gizlilik) aracın kendisinin tanıması için ayrılmış yer. Yazılım pedleri okur (25 Aralık 2026); araçta denenmedi.

| Ped | Hat | GPIO |
|---|---|---|
| 1 | Toprak | |
| 2 | A | 33 |
| 3 | B | 34 |

- Fiş değil, kartın alt kenarında üç lehim pedi: ikinci bir fişe yer kalmadı.
- **Anahtarlar panelde değil, araç tarafında durur:** iki manyetik anahtar (reed) şasiye ya da taşıyıcıya, kit panelinin oturduğu yerin hemen altına sabitlenir; telleri bu pedlere lehimlenir. Panelde yalnız mıknatıs vardır, gövde panellerine elektrik girmez.
- Mıknatıs anahtarı kapatır, anahtar ucu toprağa çeker. Yukarı çekme ESP32’nin içindedir; her uçta 1 kΩ seri direnç var.
- **Okuma terstir:** anahtar açıkken (mıknatıs yok) uç 1, kapalıyken 0 okunur. Yazılım tersini alır; böylece 00 = kit yok olur ve kopuk tel de “kit yok” okunur. Kalan üç durum: yalnız A kapalı = Güç, yalnız B kapalı = Hız, ikisi birden = Gizlilik. En çok sensörü kapatan kit iki anahtarı birden ister; bir tel koparsa kit olduğundan küçük okunur, sensörler paneli engel sayar ve araç durur.
- **Yazılım:** arka kart uçları 50 ms’de bir okur, okuma 0,5 sn aynı kalınca kabul eder (panel takılırken anahtarlar sırayla kapanır) ve Pi’ye bildirir (`pi/can_protokol.md` § 12). Pi okunanı yalnız ayarda `"kit": "oto"` yazıyorsa kullanır; anahtar takılmamış araçta pedler hep “kit yok” okuduğu için varsayılan yine elle yazılan kittir.
- 33 ve 34 ilk denemedeki hazır kartta (DevKitC-1) bacağa çıkmaz; orada kit yine elle yazılır (`pinler.h`: `PIN_KIT0/1`, hazır kartta −1).
- **Seçilen parçalar (25 Aralık 2026; alınmadı, ölçülmedi):**

  | Parça | Seçilen | Adet | Fiyat |
  |---|---|---|---|
  | Anahtar | [14 mm cam gövdeli manyetik anahtar, normalde açık](https://www.direnc.net/14mm-reed-role) | 2 + 2 yedek | 18,63 TL |
  | Mıknatıs | [Ø6 × 2 mm neodim disk](https://www.motorobit.com/6x2mm-neodymium-strong-magnet), panel mandallarıyla aynı parça | Güç 1, Hız 1, Gizlilik 2 + yedek = 10 | 1,89 TL |

  Toplam ≈ 93 TL. Kablolu, plastik gövdeli kapı tipi anahtar (MC-38) daha sağlam olurdu ama bakılan yerli satıcılarda yok; yurt dışından tek parça getirmek bu yıl mantıklı değil (`alisveris-listesi.md`, gümrük).
- **Neden bu anahtar:** pedlerde besleme yok (yalnız toprak ve iki uç), bu yüzden Hall algılayıcı olmaz; manyetik anahtar besleme istemez. Üzerinden ≈ 0,07 mA geçer (3,3 V, dahili ≈ 45 kΩ yukarı çekme): her anahtarın sınırının çok altında.
- **Mıknatısın yeri önemli:** disk panelde yatık durur, ekseni anahtara diktir. Böyle bir mıknatıs anahtarın **tam ortasının üstündeyken anahtarı kapatmaz**; bir ucunun üstünde durmalıdır (ortadan ≈ 5 mm kaydırılmış). Yuva buna göre çizilir.
- **Aralık hedefi ≤ 4 mm:** panel 2 mm + yuva duvarı 1 mm + boşluk 1 mm. Bu mıknatısın bu anahtarı ≈ 8–12 mm’den kapatması beklenir (T, satıcı sayfasında değer yok). Yetmezse iki disk üst üste konur (Ø6 × 4).
- **Yerleşim:** iki anahtar birbirinden ve kapak mandalı mıknatıslarından, motordan, hoparlörden ≥ 40 mm uzakta (T). Cam gövde kırılgandır: bacaklar cama 3 mm’den yakın bükülmez, anahtar baskı yuvasına yumuşak silikonla gömülür, tel ucu makaronlanır.
- **Yuva modelde çizildi (25 Aralık 2026; basılmadı, denenmedi):** `kit_yuva`, tek PETG baskı (81 × 21 × 10 mm, ≈ 5 g, `blender/v3/stl/fiziki/kit_yuva.stl`, düz ön yüzü tablada). Arka taşıyıcının üç tampon kolunun altına epoksiyle yapışır; iki tırnak orta ve sol kola yandan dayanır, bir dayama orta pim göbeğinin önüne gelir (yapışma aralığı 0,1–0,3 mm). Vida yok, taşıyıcı değişmedi. Anahtar oluğa dış ucundan sürülür, yumuşak silikonla sabitlenir.
  - **Anahtarlar orta arka tamponun (`body_bumper_R`) arkasında**, panelin iç yüzüne paralel ve araca enine yatık: A solda, B sağda, ortaları x = ± 27 mm, yerden 24 mm. Bu panel üç kitte de sökülüp değişen tek ortak paneldir. Camlar arası 40 mm.
  - **Kod:** Güç panelinde yalnız A mıknatısı, Hız panelinde yalnız B, Gizlilik panelinde ikisi. Olağan tamponda mıknatıs yoktur: “kit yok”.
  - **Mıknatısın yeri (kit paneli için ölçülü kural):** her mıknatıs anahtarının **dış ucunun** üstünde, x = ± 32 mm’de (ortadan 5 mm kaçık); ekseni panel yüzüne dik; anahtara bakan yüzü anahtar ekseninden 3,3 mm uzakta. Olağan tamponun iç yüzüne göre bu yüz 3 mm içeridedir: kit paneli iç yüzünde 3 mm’lik bir göbek taşır (mıknatıs 2 mm + 1 mm taban), mıknatıs göbeğe yapıştırılır. Göbekle yuva arasında 1 mm boşluk, yuvada camla boşluk arasında 1 mm duvar kalır. Tam koordinat: `blender/v3/out/anchors.json` → `ekler.kit.miknatis`.
  - **Panel aynı derzden, arkadan sürülerek takılır;** göbek yuvaya arkadan yaklaşır, sürtmez. Panele elektrik girmez, panelin üstüne parça eklenmez.
  - **Tel:** 3 × 28 AWG, ped başına bir renk. Pedler kartın ön yüzünde, alt kenardadır; tel pedlerden aşağı iner, perdenin alt rayının altından arkaya geçer, köprünün ön yüzü boyunca iki yana ayrılır (köprüye iki damla silikon). Toprak iki anahtarın iç ucuna, A ve B dış uçlara lehimlenir. En uzun tel ≈ 8 cm. İki ucu da lehimdir, fiş yoktur; bu yüzden kablo demeti listesinde (`kablolar.py`) yer almaz.
  - **Ölçülen (model):** en yakın mıknatıs ya da motor 87 mm (motor), bir kitin mıknatısı öbür anahtara 52 mm, en yakın çelik parça 25 mm. `tools/kit_yuva_test.py` aralığı, kaçıklığı, çarpmayı, ped sırasını ve kodun kart yazılımıyla aynı olduğunu denetler. Yuva kablo yönlendiricisinin engel listesinde değildir (içindeyken kamera kablosu başka yol bulup bir park sensörü kablosunun fiş payını kısaltıyordu); kablolara değmediğini bu test ölçer: en yakın yabancı parça 3,3 mm.
  - **Kit panelleri henüz basılabilir model değil:** `notlar/modlar/kitler.py` taslaktır, mıknatıs göbeği çizilmedi. Taslak yüzeyler mıknatıs noktasına 0–6 mm uzaktan geçiyor; göbek, paneller basılabilir çizilirken eklenecek.
- **Almadan sonra masada ölçülecek [?]:** (1) kapanma ve açılma uzaklığı, araya 1 mm’lik pullar koyarak: kapanma ≥ 8 mm olmalı; (2) mıknatıs öbür anahtarın üstündeyken bu anahtar açık kalıyor mu; (3) kit yokken kapaklar açılıp kapanırken ve motor dönerken okuma 00 kalıyor mu; (4) araç sarsılırken okuma değişiyor mu (yazılım 0,5 sn’den kısa değişimi zaten yok sayar).

## Kaynaklar

- [K1] [TI LM61480 / LM61495 / LM62460](https://www.ti.com/lit/ds/symlink/lm61495.pdf), [TPS62162](https://www.ti.com/lit/ds/symlink/tps62162.pdf), [TPS709](https://www.ti.com/lit/ds/symlink/tps709.pdf), [SN65HVD230](https://www.ti.com/lit/ds/symlink/sn65hvd230.pdf), [SN74AHCT125](https://www.ti.com/lit/ds/symlink/sn74ahct125.pdf)
- [K2] [Coilcraft XAL7070](https://www.coilcraft.com/pdfs/xal7070.pdf)
- [K3] [TI TUSS4470](https://www.ti.com/lit/ds/symlink/tuss4470.pdf), [ST STM32C011F6](https://www.st.com/resource/en/datasheet/stm32c011f6.pdf)
- [K4] [PUI UTR-1440K-TT-R](https://api.puiaudio.com/filename/UTR-1440K-TT-R.pdf)
- [K5] [Espressif ESP32-S3-MINI-1](https://documentation.espressif.com/esp32-s3-mini-1_mini-1u_datasheet_en.pdf), [WS2812B-2020](https://www.tme.com/Document/f57342b0dc3e7d573aa1f8b6b5942fcf/WS2812B-2020-V6_V1.2_EN.pdf)
- [K6] Fiyat: DigiKey [LM61495](https://www.digikey.com/en/products/detail/texas-instruments/LM61495RPHR/15853821), [LM61480](https://www.digikey.com/en/products/detail/texas-instruments/LM61480RPHR/15853851), [ESP32-S3](https://www.digikey.com/en/products/detail/espressif-systems/ESP32-S3-MINI-1-N8/15295890), [MF-MSMF050-2](https://www.digikey.com/en/products/detail/bourns-inc/MF-MSMF050-2/662816), [SN65HVD230](https://www.digikey.com/en/products/detail/texas-instruments/SN65HVD230DR/404367)
