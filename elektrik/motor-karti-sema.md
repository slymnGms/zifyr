# Motor bölge kartı

Motorun ve ESC’nin bütün algılayıcı telleri bu karta gelir; GÜÇ KARTI’na tek kilitli kablo gider. 48 × 26 mm, 2 kat, 1 oz, 3 × M2,5. **Tasarım ve KiCad denetimi tamam (0 hata, 0 bağlanmamış); üretilmedi, araçta denenmedi.**

![Motor bölge kartı, üstten](modul/kicad/motor_on.png)

## Ne bağlanır

| Fiş | Nereden nereye | Fiş | Bacaklar |
|---|---|---|---|
| `K_MOTOR` | GÜÇ KARTI → motor bölge kartı | JST GH 1×8, kilitli | 1 3,3 V · 2 GND · 3 SDA · 4 SCL · 5 hız sinyali · 6 GND · 7 gaz sinyali · 8 ESC sinyal toprağı |
| `J_ESCS` | motor bölge kartı → ESC | Nano-Fit 1×5 | 1 ESC sinyal toprağı · 2 BEC artısı (yalnız ölçülür) · 3 gaz · 4–5 ESC sıcaklık sensörü |
| `J_HALL` | motor bölge kartı → hız ve motor sıcaklık sensörü | Nano-Fit 1×4 | 1 3,3 V · 2 GND · 3 sinyal · 4 motor sıcaklık sensörü (öbür ucu 2. göze, GND) |

`J_ISIM` 29 Aralık 2026’da kalktı. Üç fişin göz sayısı ayrıdır (8, 5, 4), hiçbiri ötekinin yerine girmez.

## Kartta ne var

| Parça | İş |
|---|---|
| ADS1115, I2C 0x49 | 0: motor sıcaklığı · 1: ESC sıcaklığı · 2: BEC gerilimi (100 kΩ / 75 kΩ; 7,4 V → 3,17 V) |
| 2 × 10 kΩ %0,1 | sıcaklık sensörlerinin üst direnci. Sensör yoksa ya da kopuksa giriş 3,3 V’ta kalır, yazılım “yok” sayar |
| 10 kΩ | gaz hattını ESC sinyal toprağına çeker |
| 3 × 1 kΩ + 100 nF, 10 µF | giriş koruması ve süzme |

## Güvenlik

- **`K_MOTOR` çıkarsa** gaz hattı 0’da kalır; ESC sinyal kaybı davranışına geçer (serbest bırakır (T), gerçek ESC’de denenecek). Durma zinciri değişmedi: DRIVE_EN ve ana anahtar bu karttan geçmez.
- Motor akımı (12 AWG fazlar, XT60) bu karttan **geçmez**; kart yalnız sinyal taşır.
- BEC artısı yalnız 100 kΩ’a değer, hiçbir yeri beslemez.
- Pil NTC’si ve denge kablosu GÜÇ KARTI’nda kalır: pil korumasının ucunu bir kabloya daha bağlamak onu zayıflatırdı.
- Motor ve ESC sıcaklık sensörü çalışmadan alt ön bölme takılmaz.

## Yeri

Güç kartı braketinin sol dış yüzünde, dik; `x 8,0–10,0`, `y −1,8…8,0`, `z 2,8–6,6` cm (model ekseni). ESC tarafına `J_ESCS`, motor tarafına `J_HALL` bakar.

Kaynak: [`modul/modul_devre.py`](modul/modul_devre.py) `motor()`; sınama `test_modul_kart_pcb.py`.
