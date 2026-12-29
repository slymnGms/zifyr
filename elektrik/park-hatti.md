# Park hattı: tek telde iki sensör

29 Aralık 2026. Fiş gözü, pin ve direnç için **tek kaynak bu sayfadır**; `park.h` ve sensör yazılımı buradan okur. Kartlar çizildi, hiçbiri üretilmedi, hat ölçülmedi. **(T)** = tahmin.

## Kart ucu

| Hat | Kart | GPIO | Fiş, göz | Sensör A (köprü boş) | Sensör B (köprü dizili) |
|---|---|---|---|---|---|
| `PARK_F1` | ZONE_F | GPIO7 | `F_EK` 5 | F1 | F2 |
| `PARK_F3` | ZONE_F | GPIO10 | `F_EK` 6 | F3 | F4 |
| `PARK_R1` | ZONE_R | GPIO38 | `R_EK` 5 | R1 | R2 |
| `PARK_R3` | ZONE_R | GPIO40 | `R_EK` 6 | R3 | R4 |
| `PARK_SFL` | ANA | GPIO11 | `X3L` 4, `YL_P1` 3 | SFL | – |
| `PARK_SRL` | ANA | GPIO16 | `X3L` 8, `YL_P1` 4 | SRL | – |
| `PARK_SRR` | ANA | GPIO21 | `X3R` 4, `YR_P1` 3 | SRR | – |
| `PARK_SFR` | ANA | GPIO38 | `X3R` 8, `YR_P1` 4 | SFR | – |

- Yanlarda her sensörün teli hâlâ ayrıdır; ortak olan yalnız fiş, 12 V ve topraktır.
- `F_EK` ve `R_EK`, 1’den 8’e: 5 V, GND, SDA, **12 V park (`VPARK`)**, park hattı 1, park hattı 2, SCL, RX. Eski 6. göz (TX, GPIO37) fişten çıktı.
- `YL_P1` ve `YR_P1`, 1’den 4’e: 12 V park, GND, park hattı 1, park hattı 2.
- Boşta kalan: ZONE_F GPIO8 ve 18, ZONE_R GPIO39 ve 41, ikisinde GPIO37. `pinler.h`’de `PIN_PARK1`, `PIN_PARK3` ve `PIN_EK_TX` adları durur; kartta bir yere gitmezler.

## Sensör ucu (STM32C011F6U6, UFQFPN20)

| Bacak | Pin | Ağ | İş |
|---|---|---|---|
| 18 | PB6 | `HAT_M` | 100 Ω (R5) üzerinden hatta. TIM1_CH3, açık savak (yedek: USART1_TX, AF0) |
| 1 | PC15 | `ADR` | açılışta bir kez okunur, dahili yukarı direnç açık. 1 = A, 0 = B (R6, 0 Ω 0402 dizili) |

- PB6 veri sayfasında `FT_f`: 5 V’a dayanıklı, `USART1_TX` AF0’da ([DS13866 Rev 5](https://www.st.com/resource/en/datasheet/stm32c011f6.pdf), tablo 12 ve 15).
- Seri uç yedektir, bugünkü protokol kullanmaz. Gerekirse tek telli kip: `USART_CR3.HDSEL` = 1. RX bacağı kullanılmaz, TX **açık savak** seçilir ve hatta dış yukarı direnç ister; çakışmayı donanım değil yazılım önler (RM0490, 26.5.15).
- PC15 düşük hız kristalinin bacağıdır; kristal yok, sıradan giriş olarak kullanılır.
- On iki kart aynıdır. F2, F4, R2, R4 olacak dördünde R6 lehimlenir; öbürleri boş kalır.

## Dirençler ve gerilim

| Parça | Değer | Yer |
|---|---|---|
| Yukarı direnç | 4,7 kΩ, 3,3 V’a | bölge kartı, hat başına bir tane. Sensörde yok |
| Seri, kart ucu | 220 Ω | GPIO ile hat arası |
| Seri, sensör ucu | 100 Ω | PB6 ile hat arası, her sensörde |

| Durum | Hesap | Sınır |
|---|---|---|
| Akım, hat çekiliyken | 3,3 V / 4,7 kΩ = 0,7 mA | yonga ucu 8 mA |
| Sensör çeker, ESP32 okur | 0,4 V + 0,7 mA × 100 Ω = **0,47 V** | 0,25 × 3,3 = 0,83 V |
| ESP32 çeker, sensör okur | ESP32’nin 0’ı (en çok 0,33 V) + 0,7 mA × 220 Ω = **0,48 V** | 0,3 × 3,3 = 0,99 V |
| İkisi birden çeker | açık savak: kısa devre olmaz | – |
| Yükselme | 4,7 kΩ × 100 pF (T) ≈ 0,5 µs | yanıttaki en kısa düşük ≈ 8 µs (T) |

## Protokol

Süreler, bit sırası ve hata kuralları burada **yazılmaz**: tek kaynak [park-sensorleri.md](../park-sensorleri.md) § 2 ve `pi/bolge/src/park.h` (“Ortak veri teli”). Kart çizimini ilgilendiren kısmı:

- Kart adresi darbenin eniyle seçer, sensör sonucu aynı telden düşen kenarların aralığıyla yollar. Seri uç (USART) kullanılmaz; PB6’nın zamanlayıcı görevi (TIM1_CH3, açık savak) yeter. Kartta değişiklik gerekmez.
- Adres ucu: köprü boşken pin 1 okunur = A, dizili iken pin 0 okunur = B. Yanlardaki dört sensör A’dır.
- Aynı hattaki iki sensör hiçbir dilimde birlikte çağrılmaz.
- Sensör kartının kendi yazılımı henüz yok. Masada iki sensörle denenmeden on iki kart basılmaz.

## Dikkat

- `F_EK` ve `R_EK`’te 12 V (4. göz), 3,3 V’luk SDA (3. göz) ile yan yana. Fiş kilitli ve anahtarlıdır; yanlış krimp SDA’ya 12 V verir ve ESP32’yi bozabilir. Kablo, takılmadan önce kablo testinden geçer.
- Hat ya da 12 V kısa devre olursa o hattaki **iki sensör birden** susar; eski düzende biri susardı.
