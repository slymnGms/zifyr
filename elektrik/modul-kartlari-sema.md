# Modül kartları: şema ve kart çizimi

Durum (29 Aralık 2026): **üretilmedi, uzman gözü bekliyor.** On kartın KiCad çizimi var ve kural denetimi 0 hata. IR kartının yalnız şeması var. Hiçbir şey ölçülmedi.

(T) = tahmin ya da hesap. [?] = doğrulanamadı.

| Kart | Ölçü (mm) | Kat, bakır | KiCad | Görüntü |
|---|---|---|---|---|
| BURUN, burun paneli | 60 × 24,5 × 1,6 | 2 kat, 1 oz | [burun](modul/kicad/burun.kicad_pcb) | [ön](modul/kicad/burun_on.png), [arka](modul/kicad/burun_arka.png) |
| PORT, şarj halkası | 52 × 23,4 × 1,6 | 2 kat, 1 oz | [port](modul/kicad/port.kicad_pcb) | [ön](modul/kicad/port_on.png), [arka](modul/kicad/port_arka.png) |
| YAN_L | 45 × 18 × 1,6 | 2 kat, 1 oz | [yan_l](modul/kicad/yan_l.kicad_pcb) | [ön](modul/kicad/yan_l_on.png), [arka](modul/kicad/yan_l_arka.png) |
| YAN_R | 45 × 18 × 1,6 | 2 kat, 1 oz | [yan_r](modul/kicad/yan_r.kicad_pcb) | [ön](modul/kicad/yan_r_on.png), [arka](modul/kicad/yan_r_arka.png) |
| PARK, 12 adet | Ø 15 × 0,8 | **4 kat**, dış 1 oz | [park](modul/kicad/park.kicad_pcb) | [ön](modul/kicad/park_on.png), [arka](modul/kicad/park_arka.png) |
| MODUL, takılan modülün tabanı | 34 × 22 × 1,6 | 2 kat, 1 oz | [modul](modul/kicad/modul.kicad_pcb) | [ön](modul/kicad/modul_on.png), [arka](modul/kicad/modul_arka.png) |
| MOTOR, motor bölge kartı | 48 × 26 × 1,6 | 2 kat, 1 oz | [motor](modul/kicad/motor.kicad_pcb), [belge](motor-karti-sema.md) | [ön](modul/kicad/motor_on.png), [arka](modul/kicad/motor_arka.png) |
| KAM_FIS, KAM_YUVA, KAM_UST | 34 × 36 · 28,7 × 27 · 14,8 × 11,8, hepsi 1,6 | 4 kat, dış 1 oz | [belge](kam-kartlari-sema.md) | belgede |
| IR_TABANCA | 17 × 13 × 1,2 (T) | – | çizilmedi | – |

![Altı kart: BURUN, PORT, YAN_L, YAN_R, MODUL, PARK (arka)](modul/kartlar.png)

HAVA, KAPUT ve KEMER tasarımdan çıktı, çizilmedi.

Bacak bacak devre: PARK, YAN, BURUN ve PORT [`bolge/bolge_devre.py`](bolge/bolge_devre.py) içinde; MODUL ve IR [`modul/modul_devre.py`](modul/modul_devre.py) içinde. KAM kartları [`modul/kam_devre.py`](modul/kam_devre.py) içinde. On kartın üretilen ağ listesi [`modul_devre.net.json`](modul/modul_devre.net.json), **malzeme listesi** [`modul_devre.csv`](modul/modul_devre.csv). Fiyatı bulunamayan satırda `[?]` yazar.

```bash
cd elektrik && python3 -B modul/modul_devre.py --yaz                 # denetim, ağ ve malzeme listesi
python3 -B -W ignore -m unittest test_modul_kart_pcb                 # kart ↔ devre ↔ netlist, pim pim
cd modul/kicad && python3 modul_yer.py && python3 modul_yol.py       # yerleşim ya da devre değişirse
python3 modul_hepsi.py /…/KiCad.app/Contents                         # kart, KiCad denetimi, akım, görüntü
```

## BURUN

| Parça | Bağlantı |
|---|---|
| `X9`, 2×6 erkek başlık, **altta** | 1 V3_F, 2 GND, 3 F_SDA, 4 F_SCL, 5 GND, 6 PWR_BTN, 7 BTN_LED, 8 GND, 9 USB_DP, 10 USB_DN, 11 GND, 12 kesik |
| `J_OLED` | 1 GND, 2 V3_F, 3 F_SCL, 4 F_SDA |
| `J_DUGME` | 1 PWR_BTN, 2 GND, 3 BTN_LED, 4 GND. Düğme panele takılır, telleri buraya lehimlenir |
| `J_USB`, USB-C | CC1 ve CC2: 5,1 kΩ aşağı. D+ / D−: `USBLC6-2SC6` üstünden X9’a. **VBUS araca gitmez** |

- X9’un on iki pimi ve üç dikme deliği ZONE_F’nin KiCad dosyasındaki yerlerin tam üstünde; test iki dosyayı karşılaştırır.
- **Arka sol köşede 2,5 mm’lik kulak var.** Dikme deliği 22 mm’lik kartta arka kenara 1,5 mm düşüyordu, arada yalnız 0,15 mm malzeme kalıyordu.
- OLED modülünün pim sırası ve deliğinin kenara uzaklığı üreticiye göre değişir [?]: almadan önce sırayı karşılaştır.

## PORT

| Hat | X5 (altta) | Mıknatıslı fişin pimi (Adafruit 5470, 9 pim) |
|---|---|---|
| CHG_P, 3 A | 1 | 1 ve 2 |
| BAL_BP / BAL_B2 / BAL_B1 / BAL_BN | 2 / 3 / 4 / 5 | 3 / 4 / 5 / 6 |
| CHG_N, 3 A | 6 | 7 ve 8 |
| boş | 7 | yok |
| CHG_PRESENT_N | 8 | 9 |

`R_HALKA` (V5_R, GND, LED_RING) → `PTC1` 0,5 A → 8 × WS2812B-2020 zinciri.

- **CHG_N ile LED toprağı kartta birleşmez**; test bunu korur.
- 3 A’de hesap (T): CHG_P 10 mV, CHG_N 5 mV, en yoğun yer 1,3 A/mm. `netlist.json`’daki 2 oz bu yüzden 1 oz oldu; kart ortak panelle aynı bakırı kullanır.
- **Kart 47,5’ten 52 mm’ye uzadı.** Yatık Nano-Fit’in gövdesi 11,8 mm derin; daha kısa kartta bacakları uçtaki LED’e ve vidaya giriyor.
- `R_HALKA` pedleri üst yüzde: altta X5’in gövdesi ve kablosu var.

## YAN_L ve YAN_R

| Parça | Bağlantı |
|---|---|
| `X3`, Nano-Fit 2×4 yatık | 1 V5, 2 GND, 3 LED, 4 park, 5 V5, 6 GND, 7 VPARK_M, 8 park |
| `P1`, Nano-Fit 1×4 dik | 1 VPARK_M, 2 GND, 3 ve 4 park hatları. L: SFL, SRL. **R: SRR, SFR**. `P2` 29 Aralık 2026’da kalktı |
| LED pedleri | V5, GND, veri (330 Ω sonrası). 2 × 2,6 mm ped |

220 µF ve 100 nF 5 V’ta, 10 µF VPARK_M’de. LED yolunda 2,16 A için hesap (T): gidiş ve dönüş toplamı L’de 9 mV, R’de 5 mV; delik başına en çok 0,6 A.

Park fişi **dik**: kablo yukarıdan takılır, mandallıdır; ikinci sensörün kolu kabloda ayrılır.

## PARK

```mermaid
flowchart LR
  J1[J1 kuyruk<br/>V+ GND HAT] -->|10 Ω| U1[TUSS4470]
  J1 --> U3[TPS70933 3,3 V] --> U2[STM32C011]
  U3 --> U1
  U2 <-->|SPI, IO1, IO2, OUT3, OUT4| U1
  U1 <-->|OUTA, OUTB| BZ1[UTR-1440K]
  BZ1 -->|200 Ω + 330 pF| U1
  U1 -->|VOUT zarf| U2
  U2 <-->|100 Ω| J1
```

- Ön yüzde yalnız dönüştürücü var; bütün devre arkada.
- **İki kata sığmadı**, dört kat oldu: 1. iç kat kesintisiz toprak. Yol ve aralık 0,15 mm, delik 0,45 / 0,2 mm. Bu yüzden öteki kartlarla **aynı panele girmez**, kendi panelinde 12 adet basılır.
- Sığması için 100 nF, 10 nF, 15 nF, 330 pF, 10 kΩ ve 100 Ω 0402 oldu. Değerler değişmedi.
- **UTR-1440K-TT-R’nin bacak aralığı bulunamadı [?].** Delik yerine 3,6 × 2,4 mm iki yüzey pedi var; 6–12,5 mm arası bacak bükülerek lehimlenir. Parça eline geçince ölç.
- Parça adlarına yer yok; baskıda yalnız V+ pedinin yanında `+` var. Dizgi için `park_yerles.json` ya da KiCad dosyası gerekir.
- **Adres köprüsü `R6`** (0 Ω 0402, boş gelir): F2, F4, R2 ve R4’te lehimlenir. Hat ve pinler: [park-hatti.md](park-hatti.md).
- Pedler: `J1` 1 V+, 2 GND, 3 HAT. `TP_SWD` 1 SWDIO, 2 SWCLK, 3 NRST.

## MODUL

Ek bir algılayıcıyı `F_EK` ya da `R_EK` fişine bağlayan küçük taban ([genişleme fişi](bolge-kartlari-sema.md#10-genişleme-fişi-f_ek-ve-r_ek)).

```mermaid
flowchart LR
  EK[J_EK, Nano-Fit 2×4<br/>5V GND SDA – – – SCL RX] --> LDO[AP2112K 3,3 V] --> MOD[J_MOD, 1×7 delik<br/>3V3 GND SDA SCL TX RX 5V]
  EK <-->|I2C, UART + ESD| MOD
  LDO --> ID[M24C02 kimlik<br/>I2C 0x50]
  EK <--> ID
  IR[TSOP38238, istenirse] -->|BAT54| EK
```

- `J_EK`’nin gözleri `F_EK` ve `R_EK` ile aynı sıradadır; **4, 5 ve 6. göz (12 V ve park hatları) bu kartta boştur**. Eski çizimde 4. göz topraktı: yeni fişe takılsaydı 12 V’u kısa devre ederdi, kart bu yüzden yeniden çizildi. TX artık yok; karttan veri bekleyen seri modül kullanılamaz.
- Sınır fişinkidir: 5 V’ta sürekli 0,35 A. 3,3 V’tan en çok 0,15 A al (ısı, T).
- Kimlik belleği yazmaya kapalıdır. Yazarken `TP_WP` 1 ile 2’yi köprüle.
- I2C yukarı çekmeleri bölge kartında (4,7 kΩ); burada yok.
- `IR1`, `D3`, `R2`, `C6` boş yerdir, takılı gelmez.
- Ölçüsü ve devresi yeni, benim önerimdir: önceden tanımlı bir taban kartı yoktu.

## IR_TABANCA (yalnız şema)

```mermaid
flowchart LR
  V[V5_F] -->|2 × 91 Ω 1206 paralel| L1[TSAL6200, 940 nm] --> Q1[AO3400A] --> G[GND]
  V -->|330 Ω| L2[5 mm kırmızı LED] --> Q2[AO3400A] --> G
  TX[IR_TX] --> Q1
  AIM[AIM] --> Q2
```

| `F_E5` | Hat | Kartta |
|---|---|---|
| 1 | V5_F | iki LED’in direnci, 10 µF, 100 nF |
| 2 | GND | iki MOSFET’in kaynağı |
| 3 | IR_TX | `Q1` kapısı, 100 kΩ aşağı |
| 4 | AIM | `Q2` kapısı, 100 kΩ aşağı |

- Kapı seri direnci (100 Ω) ZONE_F’dedir. 100 kΩ, tel koparsa iki ışığı da kapalı tutar.
- Yazılım takılıp çıkışı sürekli açık bıraksa bile IR LED’inden 89 mA geçer (sınır 100), kart toplam 0,10 A çeker (hattın sınırı 0,15). 38 kHz, %33 görevde ortalama 0,04 A (T).
- Nişan ışığı sıradan LED’dir, lazer değildir.

## Doğrulanan ve doğrulanamayan ölçüler

| Ölçü | Sonuç |
|---|---|
| Samtec TSW-106-07-G-D yalıtkan boyu | **2,54 mm**: [DigiKey](https://www.digikey.ca/en/products/detail/samtec-inc/TSW-106-07-G-D/1101271) “insulation height 0.100"”. [Samtec’in sayfası](https://www.samtec.com/products/tsw-106-07-g-d) yalnız pim boylarını verir, toplamı tutar |
| JST S4B-XH-A yüksekliği | **6,10 mm**: [DigiKey](https://www.digikey.ca/en/products/detail/jst-sales-america-inc/S4B-XH-A/1651041), arama sonucundaki özet; JST çizimi açılmadı |
| 16 mm 40 pinli soketin üreticisi ve pin akımı | **Doğrulanamadı.** [Raspberry Pi](https://www.raspberrypi.com/products/m2-hat-plus/) yalnız “16mm stacking header” der. Benzeri: [Pololu 2749](https://www.pololu.com/product/2749), 3 A, üreticisi yazmıyor |
| UTR-1440K-TT-R bacak aralığı | **Doğrulanamadı** |
| Adafruit 5470 pim kalınlığı | **Doğrulanamadı**; delik 0,9 mm (T) |
| OLED modülünün ve düğmenin delikleri | **Doğrulanamadı**; parçalar seçilmedi |
| TSOP38238, AO3400A, AP2112K, TSAL6200 bacak sırası ve sınırları | Bilgiden yazıldı, veri sayfası açılmadı [?] |

## Siparişten önce

1. Bir uzman altı çizime baksın.
2. Yukarıdaki doğrulanamayan her ölçüyü parça elindeyken ölç.
3. Kartları 1:1 kâğıda bas; fişleri ve vidaları üstünde dene.
4. Önce bir PARK ve bir BURUN bastır; öbür on bir PARK çalıştığı görüldükten sonra.
