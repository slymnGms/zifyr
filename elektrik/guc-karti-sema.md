# GÜÇ KARTI: çizime hazır şema

23 Aralık 2026. [`netlist.json`](netlist.json), [`kartlar.md`](kartlar.md) ve [`guc-ve-sarj.md`](guc-ve-sarj.md) üzerine kuruldu. Kart yapılmadı, hiçbir akım ölçülmedi, devre benzetimi yapılmadı.

**İşaretler:** (T) = varsayım ya da hesap, ölçülmedi. **[?]** = kaynakta doğrulanamadı, çizimden ya da siparişten önce bakılacak. Kaynak numaraları (K1…) belgenin sonunda.

## Önce bilinecekler

1. **Şarj yolunda 2 değil 3 P-MOSFET var.** İki MOSFET’li sırt sırta düzende şarj akımını yalnız biri keser; o kısa devre olursa üç koruma yolunun üçü birden boşa çıkar. Üçüncü MOSFET (Q3c) yalnız BQ2947’ye bağlıdır.
2. **LM393 yerine TLV7042.** LM393’ün girişi besleme − 2 V’a kadar çalışır [K8]; 3,3 V’ta sınır 1,3 V’tur, NTC ise 0 °C’de 2,54 V verir. Soğuk sınırı ölçemez.
3. **Q2’nin sürücüsü belirlendi:** LM74502. Netlist yalnız “yüksek taraf sürücü” diyordu.
4. **Şarj mantığı `CHG_P`’den değil, fiş takılınca pilden beslenir.** `CHG_P`’den beslenseydi fiş çekildikten sonra Q3 kendi beslemesini açık tutabilirdi. Bedeli “Bilinen sınırlar”da.
5. **2 × 470 µF, P düğümünden `ESC_P`’ye taşındı.** Pil takılırken kıvılcım olmaz ve kapasitör sızıntısı uyku akımına binmez.

## 1. Beslemeler ve ağ adları

| Ağ | Kaynak | Ne zaman var | Ne besler |
|---|---|---|---|
| `P` (= netlist `P_ANA`) | pil, F0 ve RS1 sonrası | pil takılıyken | F1, F3, Q2, LM74502 VS |
| `P_AO` | P → R1 1 kΩ → C1 1 µF 50 V | pil takılıyken | LTC2954, TPS70933 |
| `V33A` | TPS70933 | pil takılıyken | `CHG_PRESENT_N` çekmesi, V33C anahtarı |
| `V_ON` | P → Q5 | araç açıkken | Q1 izni, INA226 VBUS, Q6 |
| `V_ESC_ON` | V_ON → Q6 | araç açık, şarj fişi yok **ve** gaz darbesi geliyor (2.13) | ön dolum, Q2 izni |
| `V33C` | V33A → Q7 | şarj fişi takılı **ya da** araç açık | TLV7042, NTC, `GATE_OK` |
| `V3_ANA` | ANA KART, X0-16 | araç açıkken | INA226, ADS1115, TCA9534 |

`GND`, `ESC_N`, `CHG_N` yalnız J_BAT eksi ucunda birleşir; `SGND` GND’den ayrı çekilir, `ESC_SG` 10 Ω ile bağlanır (netlist’le aynı).

## 2. Bloklar

### 2.1 Pil girişi, şönt, INA226

`J_BAT-1 (BAT_P)` → **F0** 60 A → `BAT_F` → **RS1** 0,5 mΩ → `P`. `J_BAT-2 (BAT_N)` → yıldız nokta.

- P’de: 2 × 10 µF 50 V X7R + 100 nF + D1 SMCJ16A (katot P, anot yıldız nokta). TVS 16 V’a kadar iletmez, 57,7 A’de 26 V’ta kırpar [K17].
- RS1: 30 A’de 15 mV, 0,45 W; 100 A’de (≤ 2 sn) 50 mV, 5 W. INA226 tam ölçeği 81,92 mV = **164 A**, adımı 2,5 µV = 5 mA.

| U1 INA226AIDGSR [K5] | Bağlantı |
|---|---|
| 1 A1 / 2 A0 | GND / VS → adres 0x41 |
| 3 ALERT | sınama noktası TP_ALERT |
| 4 SDA / 5 SCL | X0-5 / X0-17 |
| 6 VS / 7 GND | V3_ANA + 100 nF / GND |
| 8 VBUS | `V_ON` (P değil: 830 kΩ girişi kapalıyken ≈ 15 µA çekerdi). Q5 düşümü < 1 mV |
| 10 IN+ | 10 Ω → RS1 pil tarafı ölçüm ucu |
| 9 IN− | 10 Ω → RS1 P tarafı ölçüm ucu; IN+ ile IN− arasında 100 nF |

IN+ pil tarafında: deşarj +, şarj −. Yazılımdaki `current_sign: −1` değişmez. I2C çekme dirençleri ANA KART’tadır, burada tekrarlanmaz.

### 2.2 Aç / kapa: LTC2954-2, Q5

| U2 LTC2954ITS8-2 [K2] | Bağlantı |
|---|---|
| 1 VIN | P_AO + 100 nF |
| 2 PB̅ | X0-19 `PWR_BTN` → 5,1 kΩ → PB̅; PB̅’de 100 nF GND’ye; X0 tarafında ESD diyotu |
| 3 ONT | 33 nF GND’ye |
| 4 GND | GND |
| 5 INT̅ | TP_INT (X0’da pimi yok) |
| 6 EN̅ | R 150 kΩ → Q5 kapısı |
| 7 PDT | 820 nF GND’ye |
| 8 KILL̅ | X0-8 `PWR_KILL_N` → 1 kΩ → KILL̅; KILL̅’de 100 kΩ + 1 nF GND’ye |

- **Q5** DMP4065S: S = P, D = V_ON, kapı 470 kΩ ile P’ye, 150 kΩ ile EN̅’ye. V_GS = 0,76 × V_P: 9,9 V’ta −7,5 V, 12,6 V’ta −9,6 V (sınır ± 20 V). V_ON’da 100 kΩ yük direnci. −2 türü seçildi: çip beslenmezse kapı yukarı çekilir, araç **kapalı** kalır.
- Açma süresi 32 ms + 6,4 s/µF × 0,033 µF ≈ **0,24 sn**. Zorla kapatma 64 ms + 6,4 s/µF × 0,82 µF ≈ **5,3 sn**; yazılımın 2 sn’lik kilit basışından uzun.
- KILL̅ eşiği 0,6 V. ANA KART’ta V3_ANA’ya 10 kΩ ile 3,0 V olur. Açılışta KILL̅ 400–650 ms yok sayılır: **V3_ANA 400 ms’den önce gelmeli**. Hesap ≈ 100 ms (T), ölçülecek.

### 2.3 Elektronik dalı: F1, Q1 (LM74800)

`P` → **F1** 20 A → `EV_F` → Q1A (S = EV_F, D = `Q1_D`) → Q1B (D = `Q1_D`, S = VBAT) → `VBAT` → X0-1, 2, 13, 14 ve F4.

| U3 LM74800QDRRRQ1 [K1] | Bağlantı |
|---|---|
| 1 DGATE | Q1A kapısı |
| 2 A | EV_F |
| 3 VSNS, 4 SW | birbirine ve VS’ye |
| 5 OV | 0 Ω ile GND: aşırı gerilimde kesme yok. LM7480 belgesi kullanılmayan OV’yi yazmıyor, aynı ailenin LM74502 belgesi GND der [K3]. Boş üst direnç yeri (R116) var |
| 6 EN/UVLO | V_ON’dan 56 kΩ 1 %, GND’ye 10 kΩ 1 %: pil 7,5 V’un altına inince kapanır (7,1–7,8), 8,1 V’ta (7,8–8,5) açılır |
| 7 GND | GND |
| 8 HGATE | Q1B kapısı; ayrıca 1 kΩ + 47 nF seri → GND (yumuşak açma) |
| 9 OUT | VBAT |
| 10 VS | `Q1_D` + 100 nF GND’ye |
| 11 CAP | 470 nF → VS (kural: ≥ 10 × ΣC_iss = 228 nF) |
| 12 C | `Q1_D` |
| RTN (alt pad) | **boşta, GND’ye bağlanmaz**; bağlanırsa ters gerilim koruması çalışmaz |

- Kapasitör dolum akımı = I_HGATE × C_yük / 47 nF. 1500 µF (T) için: tipik 55 µA’de 1,8 A, 11 ms; en yüksek 75 µA’de 2,4 A. Hedef ≤ 5 A: C_yük 3100 µF’a kadar tutar.
- **Pilin yazılımsız koruması bu bölücüdür.** Önceki 10 k / 100 k değerleriyle yazılım donarsa pil sonuna kadar boşalırdı. VBAT düşünce V3_ANA ve KILL̅ de düşer, LTC2954 her şeyi kapatır ve kapalı kalır. Ani akımda pil 7,5 V’a çökerse araç sürerken de kapanır: soğuk pille denenir (bölüm 7, adım 5b).
- Q1A, Q1B: CSD18510Q5B, en çok 0,96 mΩ. 14 A’de MOSFET başına ≈ 0,3 W (sıcakta × 1,6 (T)).
- VBAT’ta SMBJ16A + 10 µF + 100 nF.
- Kapalıyken `Q1_D` düğümünde pil gerilimi vardır (Q1A gövde diyotu); VBAT ölüdür.

### 2.4 Çekiş dalı: ön dolum, Q2 (LM74502)

**V_ESC_ON.** Q6 DMP4065S: S = V_ON, D = V_ESC_ON, kapı 100 kΩ ile V_ON’a, 33 kΩ ile Q8’in drain’ine. Q8 BSS138: G = `CHG_PRESENT_N`, S = `Q8_S` → Q17 → GND. Şarj fişi takılıyken hat 0 V olur, çekiş **donanımla** kapanır; gaz darbesi yokken de Q17 aynı yolu keser (2.13). V_ESC_ON’da 2,2 kΩ boşaltma direnci (12,6 V’ta 72 mW).

**Ön dolum.** V_ESC_ON → D2 B140-13-F (1 A 40 V) → 2 × 47 Ω 2512 2 W **paralel** → PTC1 0,2 A → `ESC_P`.

- Tepe akım ≈ 0,54 A. PTC 0,2 A tutar, 0,4 A’de atar: ESC kısa devreyse dirençler ısınıp yanmadan akım düşer. PTC atana kadar toplam ≈ 6 W, direnç başına ≈ 3 W. **Direnç buna dayanır:** Yageo’nun sınaması 5 sn boyunca 2,5 × anma gerilimidir (24 V, 12 W); bizde en çok 12,6 V [K37]. Akım 0,4 A’in altında kalıp PTC atmazsa direnç başına ≤ 1,9 W, yani 2 W anmanın içinde. PTC’nin 0,5 A’deki atma süresi belgede yok (yalnız 8 A’de 0,02 sn) [K38]: adım 8’de ölçülür.
- 940 µF (kart) + 2040 µF (aday ESC, üretici broşürü [K18]) = 2980 µF: 6,2 V’a en geç ≈ 80 ms (pil 9,9 V).
- Bu sırada ESC ≈ 0,14 A’den çok çekerse eşiğe ulaşılmaz ve Q2 açılmaz. ESC’nin boşta akımı ölçülecek.

| U4 LM74502DDFR [K3] | Bağlantı |
|---|---|
| 1 EN/UVLO | ESC_P’den 100 kΩ, GND’ye 27 kΩ ∥ 470 nF; D3 BAT54 (anot EN, katot V_ESC_ON) |
| 2 GND / 3 NC | GND / boş |
| 4 VCAP | 1 µF 25 V → VS |
| 5 VS | P + 100 nF |
| 6 GATE | `Q2_G`: her MOSFET’e ayrı 4,7 Ω; Q2_G’den 100 Ω + 47 nF seri → GND |
| 7 OV | GND (belge izin veriyor) |
| 8 SRC | 22 Ω → ESC_P |

- **Q2A–Q2D** 4 × CSD18510Q5B paralel: D = P, S = ESC_P. Q2_G ile ESC_P arasında **tek** 2,2 MΩ. MOSFET başına 100 kΩ konmaz: dördü 12 V’ta 0,48 mA çeker, sürücü ise yalnız 40–77 µA verir ve kapı açılmaz.
- **Eşik:** ESC_P 5,83 V’u (5,46–6,21) geçince açılır, 5,36 V’un (4,83–5,81) altında kapanır; ESC kısa devreyse Q2 **hiç açılmaz**. En boş pilde (9,9 V) bile kapanma payı ≈ 4 V.
- Kapı hızı ≈ 1,2 V/ms: 2980 µF’a kalan ≈ 7 V için 3,7 A, 5,5 ms (sürücünün en yüksek akımında 4,7 A, 4,3 ms). 22 nF kalsaydı 10 A’e çıkardı. MOSFET’in 12 V / 10 ms eğrisi ≈ 4–5 A (grafikten okundu) [K10]; burada gerilim ≤ 7 V ve düşüyor. Osiloskopla doğrulanacak.
- V_ESC_ON düşünce D3, EN’i ≈ 0,3 V’a indirir ve Q2 birkaç ms’de kapanır.
- Kayıp: 30 A’de MOSFET başına ≈ 0,09 W, 60 A’de ≈ 0,35 W (sıcak (T)).
- ESC_P’de 2 × 470 µF 25 V + 2 × 10 µF 50 V. Bu dalda hızlı elektronik aşırı akım kesmesi **yok**, yalnız F0 var.
- **Açıkken sert ESC kısa devresi:** ESC_P çökerken kapı 47 nF ile ≈ 24 V’ta kalır; Q2’nin V_GS sınırı ± 20 V, LM74502’nin GATE–SRC sınırı 15 V. TI’ın örnek devresi de böyledir. Q2 ve U4 bozulabilir, F0 yangını önler. Kapı–kaynak arasına 15 V Zener bir sonraki kart sürümünün işidir.

### 2.5 Direksiyon 5,4 V (hat adı `V6_S` kaldı): F4, LM62460

`VBAT` → **F4** 4 A → `V6S_IN` → U5 → `V6_S` → **RS2** 10 mΩ → `V6_SRV` → J_STEER-2.

| U5 LM62460RPHR [K4] | Bağlantı |
|---|---|
| 1 PGND2, 15 PGND1, 8 AGND | GND |
| 2 VIN2, 14 VIN1 | V6S_IN; her birinde 10 µF 50 V + 470 nF, bacağın dibinde |
| 3 RBOOT | 0 Ω → CBOOT (yavaşlatma yeri) |
| 4 CBOOT | 100 nF → SW |
| 5 BIAS | V6_S + 100 nF |
| 6 VCC | 1 µF → AGND |
| 7 FB | V6_S’ye 100 kΩ 1 %, AGND’ye **22,6 kΩ** 1 %; 100 kΩ’a paralel 15 pF + 4,99 kΩ |
| 9 RT | 40,2 kΩ → AGND (400 kHz) |
| 10 RESET̅ | 10 kΩ → V3_ANA; TCA9534 P2 |
| 11 SPSP | GND |
| 12 SYNC/MODE | VCC (sabit frekans) |
| 13 EN | V6S_IN |
| 16 SW | L1 4,7 µH → V6_S |

- Çıkış = 1 V × (1 + 100/22,6) = 5,42 V; toleransla 5,28–5,57 V. 6 V’tan indirildi: servo kilitlenince fiş sınırının (2,4 A) altında kalır (6.1).
- L1 alt sınırı 6 / (400 kHz × 0,6 × 6 A) = 4,17 µH. Dalgalanma 12,6 V’ta 1,7 A, 6 A yükte tepe 6,8 A. Çipin akım sınırı 8–12,6 A; seçilen bobin 15,2 A’de doyar.
- Çıkış: 4 × 47 µF 16 V + 470 µF 25 V.
- **Giriş akımı:** 2,35 A yükte 9,9 V’ta ≈ 1,5 A. 6 A çekilirse 4,0 A, yani F4’ün tam sınırı: bu yol **sürekli 6 A’lik değildir**, sınır ≈ 4,4 A (F4’ün %75’i).
- **Servo akımı (28 Aralık 2026):** RS2 (0805, metal, 0,5 W) ile U11 INA226, I2C adresi **0x40** (A0 = A1 = GND). IN+ `V6_S`, IN− ve VBUS `V6_SRV`; VS `V3_ANA` + 100 nF. 2,4 A’de 24 mV ve 0,06 W; servo bu kadar az gerilim yitirir. Bağlantısı koparsa yalnız ölçüm kaybolur, direksiyon çalışır; RS2 koparsa servo beslemesi kesilir.
- INA226AIDGSR 28 Aralık’ta DigiKey’de yoktu (2 500 adet 18 Ocak 2027’de); LCSC C49851. Kartta iki tane var.
- J_STEER: 1 GND, 2 V6_SRV, 3 `STEER_PWM` ← 100 Ω ← X0-18, 10 kΩ GND’ye.

### 2.6 Şarj yolu: F3, Q3a, Q3b, Q3c

`CHG_P` (X0-12) → **Q3a** (D → S) → `Q3_S` → **Q3b** (S → D) → `Q3_M` → **Q3c** (S → D) → `CHG_F` → **F3** 5 A → `P`. Üçü de DMP4015SPS.

| MOSFET | Görevi | Kapısı |
|---|---|---|
| Q3a | port ucunu pilden ayırır (ters yön) | `Q3AB_G`: 100 kΩ → Q3_S; 33 kΩ → Q9 |
| Q3b | şarjı keser | `Q3AB_G`, aynı |
| Q3c | şarjı **ayrıca** keser | `Q3C_G`: 100 kΩ → Q3_M; 33 kΩ → Q12 |

- V_GS = 0,75 × V: 9,9 V’ta −7,4 V, 12,6 V’ta −9,5 V. Üçünün toplam direnci ≤ 33 mΩ: 3 A’de 0,3 W.
- **F3 bıçak sigorta** (297 serisi, 1 kA / 32 V), yatık yuvada (6.2). SMD 451 serisi 32 V DC’de 300 A keser [K31]; F3 doğrudan LiPo barasında olduğu için yetmeyebilir.
- `CHG_P`’de SMBJ16A + 100 nF.

**Mantık (hepsi BSS138):**

| Eleman | Bağlantı | Sonuç |
|---|---|---|
| Q9 | G = `GATE_OK`, S = GND, D = 33 kΩ → Q3AB_G | GATE_OK yüksekse Q3a/b açık |
| `GATE_OK` | V33C’ye 220 kΩ, GND’ye 1 µF | açılış gecikmesi ≈ 60–135 ms |
| Q10 | G = `CHG_PRESENT_N`, D = GATE_OK | fiş yoksa kapatır |
| Q11 | G = TCA9534 P0 (100 kΩ GND’ye), D = GATE_OK | P0 = 1 → ESP32 keser |
| U6 çıkışları | açık drenaj, GATE_OK’a | sıcaklık dışındaysa keser |
| Q12 → Q13 seri | Q12 G = `OV_OK`, Q13 G = V33C, Q13 S = GND | hücreler iyi ve fiş takılı (ya da araç açık) ise Q3c açık |
| `OV_OK` | CELL_BP’ye 2,2 MΩ, GND’ye 2,2 MΩ + 1 nF | denge fişi yoksa 0 V → Q3c kapalı |
| Q14 | G = BQ2947 OUT (100 kΩ GND’ye), D = OV_OK | aşırı gerilimde keser |

**Üç bağımsız yol:** BQ2947 → Q3c. TLV7042 → Q3a/b. ESP32 → Q3a/b. Tek bir MOSFET ya da tek bir çip bozulunca en az bir donanım yolu kalır.

**`CHG_PRESENT_N`** (X0-20): V33A’ya 1 MΩ, GND’ye 1 nF, ESD diyotu (çalışma gerilimi **≥ 15 V**: istasyon yanlış bağlanırsa bu hatta 12,6 V gelebilir; BSS138 ± 20 V, BAS116 75 V, ANA KART’taki seri Schottky bunu taşır). Fiş takılınca istasyon CHG_N’ye çeker.
**V33C anahtarı:** Q7 DMG2305UX (V_GS sınırı ± 8 V; burada 3,3 V): S = V33A, D = V33C, kapı `V33C_G` 1 MΩ ile V33A’ya. V33C_G’yi iki şey düşürür: D8 BAS116 (anot V33C_G, katot CHG_PRESENT_N; 28 Aralık 2026’ya kadar BAT54’tü: araç açıkken ters kutuplu kalıyor, 75 °C’de ≈ 2 µA sızdırıp 1 MΩ’luk hattı ≈ 1,4 V’a düşürüyordu, yani sürerken ESC kesilebilirdi (T). İlk açılışta D8 85 °C’ye ısıtılıp hat ölçülür) ve Q15 BSS138 (G = V_ON’dan 100 kΩ / 100 kΩ).

### 2.7 Hücre aşırı gerilimi: BQ2947

| U7 BQ294700DSGR [K6] | Bağlantı |
|---|---|
| 1 VDD | CELL_BP → 100 Ω; 100 nF VSS’ye |
| 2 V4 | VDD ucuna, yani pil + ’ya kısa (3S) |
| 3 V3 | CELL_BP → 1 kΩ; 100 nF V2 ağına |
| 4 V2 | CELL_B2 → 1 kΩ; 100 nF V1 ağına |
| 5 V1 | CELL_B1 → 1 kΩ; 100 nF VSS’ye |
| 6 VSS, alt pad | CELL_BN |
| 7 CD | 100 nF VSS’ye: 1–2 sn gecikme |
| 8 OUT | Q14 kapısı |

Eşik 4,350 V, geri dönüş 300 mV altında (4,05 V). Uçlar denge sigortalarından **önce**, J_BAL’dan alınır. `F_BP / F_B2 / F_B1 / F_BN` 1 A, X0-24 / 23 / 11 / 10’a gider. 3S bağlantısını K6 Şekil 8-3 ile karşılaştırarak çiz.

### 2.8 Sıcaklık penceresi: TLV7042

NTC: J_NTC-1 → `NTC_PIL`; V33C’den 10,0 kΩ %0,1; GND’ye 100 nF. NTC 10 kΩ, B = 3950.
Eşik dizisi: V33C → 22,6 kΩ → `TH_C` → 46,4 kΩ → `TH_H` → 30,1 kΩ → GND (%0,1).

| U6 TLV7042DGKR [K7] | Bağlantı |
|---|---|
| 1 OUTA / 7 OUTB | GATE_OK |
| 2 INA− / 3 INA+ | NTC_PIL / TH_C: **soğuk ya da NTC kopuk → keser** |
| 5 INB+ / 6 INB− | NTC_PIL / TH_H: **sıcak ya da NTC kısa → keser** |
| 4 VEE / 8 VCC | GND / V33C + 100 nF |

| | 0 °C | 45 °C |
|---|---|---|
| NTC direnci | 33,6 kΩ | 4,35 kΩ |
| NTC gerilimi | 2,54 V | 1,00 V |
| Eşik oranı | 0,772 | 0,304 |
| Hesaplanan eşik | −0,1 °C | 44,9 °C |
| Kayma + histerezis payıyla | −0,5 … +0,2 °C | 44,5 … 45,3 °C |

Oran karşılaştırıldığı için 3,3 V’un doğruluğu eşiği değiştirmez. NTC’nin kendi toleransı (± %1 → ± 0,3 °C) ve B farkı eklenir. ADS1115’e yol: NTC_PIL → Q16 BSS138 (G = V_ON’dan 100 kΩ / 150 kΩ) → AIN3; böylece beslemesiz ADS1115 kapalı araçta NTC’yi yüklemez.

### 2.9 Ölçüm ve kumanda: ADS1115, TCA9534

| U8 ADS1115 [K9] | Bağlantı |
|---|---|
| 1 ADDR / 3 GND | GND → 0x48 |
| 2 ALERT | boş (sınama noktası) |
| 4 AIN0 | CELL_B1 ÷ 2: 10 k / 10 k → 4,2 V’ta 2,10 V |
| 5 AIN1 | CELL_B2 ÷ 4: 30 k / 10 k → 8,4 V’ta 2,10 V |
| 6 AIN2 | CELL_BP ÷ 5: 40 k (30 k + 10 k) / 10 k → 12,6 V’ta 2,52 V |
| 7 AIN3 | Q16’dan NTC |
| 8 VDD / 9 SDA / 10 SCL | V3_ANA + 100 nF / X0-5 / X0-17 |

Dirençler %0,1; her AIN’de 100 nF. Her bölücünün üstünde bir BSS8402DW yarısı: P-kanal S = hücre ucu, D = bölücü, kapı 100 kΩ ile hücre ucuna; N-kanal kapısı `P1`, drain’i P kapısına. Açıkken toplam 0,67 mA. N-kanalın eşiği en kötü 2,5 V, P1 3,3 V verir: yeter ama pay dar. B1 ucunda P-kanal yalnız 3,0–4,2 V kapı gerilimi görür; küçük hatası **ilk açılışta multimetreyle kalibre edilir**.

| U9 TCA9534PWR [K11] | Bağlantı |
|---|---|
| 1–3 A0–A2 / 8 GND | GND → 0x20 |
| 4 P0 | Q11 (şarjı kes) |
| 5 P1 | bölücü anahtarları, 100 kΩ GND’ye |
| 6 P2 | 6 V hazır (U5 RESET̅) |
| 7 P3 | ESC_P var mı: 100 k / 33 k |
| 9 P4 | CHG_P var mı: 100 k / 33 k |
| 10–12 P5–P7 | 100 kΩ GND’ye |
| 13 INT̅ | boş |
| 14 SCL / 15 SDA / 16 VCC | X0-17 / X0-5 / V3_ANA + 100 nF |

P2–P4 için yazılım **yazılmadı**; yön yazmacı (0xFC) bu bacakları zaten giriş yapıyor. P3 Q2’nin, P4 Q3’ün kısa devresini yakalar (bkz. bölüm 5).

### 2.10 Sürekli 3,3 V: TPS70933

U10 TPS70933DBVR [K12]: 1 IN = P_AO + 1 µF, 2 GND, 3 EN = boş (açık), 4 NC, 5 OUT = V33A + 4,7 µF.

### 2.11 Fişler ve X0

| Fiş | Bacaklar |
|---|---|
| J_BAT XT60PW-M | 1 BAT_P, 2 BAT_N |
| J_BAL XH-4 | 1 CELL_BN, 2 CELL_B1, 3 CELL_B2, 4 CELL_BP |
| J_ESC XT60PW-F | ESC_P, ESC_N |
| K_MOTOR GH-8 | 1 V3_MOT (V3_ANA’dan akım sınırlı, 2.14), 2 GND, 3 SDA_M, 4 SCL_M (100 Ω seri + ESD), 5 HALL → X0-6, 6 GND, 7 ESC_PWM ← 100 Ω ← X0-7 (2,2 kΩ GND’ye), 8 ESC_SG (10 Ω → GND). Tek kablo [motor bölge kartına](motor-karti-sema.md) gider; hız sensörü, gaz ve sıcaklık telleri oradan ayrılır |
| J_NTC GH-2 | 1 NTC_PIL, 2 SGND (netlist’te GND; J_BAT eksisinde birleşir) |

X0: 1, 2, 13, 14 VBAT · 3, 9, 15, 21 GND · 4 SGND · 5 SDA · 6 HALL · 7 ESC_PWM · 8 PWR_KILL_N · 10 BAL_BN · 11 BAL_B1 · 12 CHG_P · 16 V3_ANA · 17 SCL · 18 STEER_PWM · 19 PWR_BTN · 20 CHG_PRESENT_N · 22 CHG_N · 23 BAL_B2 · 24 BAL_BP. Netlist’le birebir aynı.

### 2.12 Uyku akımı (araç kapalı, fiş yok)

| | tipik µA | en çok µA |
|---|---|---|
| LTC2954 | 6 | 12 |
| LM74800 kapalı | 2,9 | 5 |
| OV_OK bölücüsü (4,4 MΩ) | 2,9 | 2,9 |
| TPS70933 | 1,3 | 2,1 |
| BQ2947 | 1 | 2 |
| LM74502 kapalı | 0,9 | 1,5 |
| D11 ters sızıntısı (2.15; 85 °C) | < 0,01 | < 0,1 |
| **Toplam** | **15** | **25** |

Hedef < 50 µA. TVS ve MOSFET sızıntıları eklenmedi; ölçülecek.

### 2.13 ESC gücü yalnız gaz darbesi varken: algılayıcı ve Q17

28 Aralık 2026’da eklendi. **Hesaplandı, bir uzman bakmadı, masada denenmedi.** Bütün köşeler [`kesme_hesap.py`](kesme_hesap.py)’de, sınırları `test_kesme.py` sınar.

`ESC_PWM` (X0-7) → R183 100 Ω → C158 220 nF → `PULS_B` → D9 BAV99 (1 GND, 3 `PULS_B`, 2 `PULS_OK`) → C159 100 nF ∥ R184 1 MΩ → Q17 BSS138’in kapısı. Q17, Q8’in kaynağı ile GND arasına seridir: Q6 ancak “fiş yok **ve** darbe var” iken açılır, Q2 de Q6’ya bağlıdır.

| Ne | Köşelerde | Sınır |
|---|---|---|
| `PULS_OK`, 50 Hz ve 1 ms darbeyle en az | 1,98 V (4,75 V besleme, BAV99 0,8 V, kapasitör ± %20, 0,1 µA sızıntı) | Q17 için ≥ 1,62 V (− 10 °C) |
| Darbe kesildikten sonra Q17 | 82–259 ms’de kapanır (85 °C’de 0,45 V’a kadar beklenir) | 40 ms’den uzun (tek darbe kaybı kesmesin), 300 ms’den kısa |
| Hat 5 V’ta takılı kalırsa | en çok 0,90 sn’de kapanır | 1 sn |
| Hat 0 V’ta ya da kopuk | darbe yoktur, aynı 82–259 ms | – |

- **İlk taslaktaki 46–135 ms ve 0,29–0,49 sn iyimserdi:** eşik altı akım ve hat takılınca C158’in C159’a eklenmesi sayılmamıştı.
- **Q2 yük altında kapanınca:** EN düşünce sürücü kapıyı çeker (en çok 2,4 A), ama ESC_P’de 940 + 2040 µF vardır. 60 A’de ESC_P milisaniyede ≈ 20 V’tan hızlı düşemez, kapanma ise µs sürer: Q2 neredeyse 0 V ile kapanır, lineer bölgede kalmaz. Pil tarafındaki ≈ 1 µH’nin (T) 60 A’deki 1,8 mJ’ü D1’e (SMCJ16A) gider. Yol yeni değildir: şarj fişi takılınca da aynı kapanma olur.
- **Motor geri beslerse** akım Q2’nin gövde diyotundan pile döner; ESC_P pilin 1 V üstünü geçmez.
- **Fren gider.** ESC’nin gücü kesilince motor freni de kalmaz, araç yuvarlanır. STOP’un freni bu yüzden yazılım yolundadır: darbe sürerken fren komutu gider; donanım kesmesi yedektir.
- **Her sürüş açılışında ön dolum yinelenir** (≈ 80 ms), ESC yeniden açılır. Kart önce 3 sn nötr darbe gönderir (`surus.h`), ESC kendiliğinden açılmıyorsa röle basar (`escac.h`).
- **Çalışmıyorsa görülür:** darbe yokken ESC_P ve BEC 5 sn sürerse kart “kesilemiyor” der, `P-055` çıkar ve sürüş kilitlenir (`acil.h`).

### 2.14 Karttan çıkan 3,3 V ve I2C

`V3_ANA` artık hiçbir kabloya doğrudan çıkmaz: orada kısa devre 3,3 V’u çökertir, KILL̅ düşer, araç kapanırdı.

- **U12 TPS22945:** V3_ANA → `V3_MOT` (K_MOTOR-1). 100–200 mA’de sınırlar, 5–20 ms sonra keser, 40–160 ms’de bir yeniden dener. 10 mA’de düşüm ≈ 5 mV. Isı ölçümü kart başına aynı 3,3 V’tan beslendiği için NTC oranı bozulmaz. Direnç aynı işi görmez (10 Ω, NTC bölücüsünde ≈ %3 hata), PTC geç kalır (≈ 0,1 sn; KILL̅ süzgeci 10 ms).
- SDA ve SCL: 100 Ω seri + D10 PESD5V0S2BT. D10’un bacak sırası çizimden bakılacak **[?]**.

### 2.15 Şarj algısının sertleştirilmesi

V3_ANA → R187 47 kΩ → D11 BAS116 → `CHG_PRESENT_N`. Yalnız araç açıkken çeker; kapalıyken D11 ters kalır, uyku akımına ≈ 0 eklenir.

| `CHG_PRESENT_N` | Eski | Şimdi |
|---|---|---|
| porttan 470 kΩ kir, araç açık | 0,70 V: ESC sürerken **kesilirdi** | 2,28 V (gereken 1,62 V) |
| sürüşü kesen kir | ≈ 1 MΩ | ≈ 90 kΩ’un altı |
| gerçek fiş | algılanır | temas ≤ 7,8 kΩ iken kesin algılanır (köşeler dahil) |
| fiş takılı, araç açık | – | 65 µA ek |

Dirençler GÜÇ KARTI’ndadır, ANA KART’ta değil: X0-20 değmezse ANA KART hâlâ kendi 10 MΩ’uyla “fiş takılı” okur ve sürüş açılmaz. **Araç kapalıyken** 470 kΩ kir yine “fiş takılı” gibi görünür; V33C açılır, pil biraz daha hızlı boşalır.

U3_EN ile GND arasında dizilmeyen C162 yeri vardır: sürerken düşük gerilim kesmesi erken atarsa 10 nF takılır.

## 3. Davranış sırası

**Açma**
1. Düğme 0,24 sn basılı → EN̅ düşer → Q5 açılır, V_ON gelir.
2. LM74800 açılır; VBAT ≈ 11 ms’de yükselir. ANA KART’ta V3_ANA gelir, KILL̅ yükselir (sınır 400 ms).
3. ANA KART `DRIVE_EN`’i açar ve nötr darbe gönderir; o ana kadar ESC_PWM 2,2 kΩ ile 0 V’tadır ve ESC güçsüzdür.
4. Fiş yoksa V_ESC_ON gelir, ön dolum başlar; ESC_P ≈ 5,8 V’u geçince Q2 açılır. Gaz, ESC açıldıktan sonra 3 sn aralıksız nötr görülmeden geçmez.

**Kapatma**
- Normal: Pi kapanır, ESP32 15 sn sonra KILL̅’i çeker → Q5, Q1, Q6, Q2 kapanır.
- Yazılım donarsa: düğme 5,3 sn basılı → donanım keser.
- Gövde çekilirse: KILL̅ 100 kΩ ile düşer → aynı sonuç.

**Şarj, araç kapalı**
1. Fiş oturur, en son kısa `CHG_PRESENT` pimi değer → V33C gelir.
2. Karşılaştırıcı NTC’ye bakar; ≈ 0,1 sn sonra GATE_OK yükselir, Q3a/b açılır. Hücreler < 4,35 V ve denge fişi takılıysa Q3c de açıktır. Port artık pil gerilimindedir.
3. Şarj cihazı elle başlatılır.
4. Fiş çekilirken `CHG_PRESENT` önce ayrılır → Q3 kapanır, sonra güç pimleri ayrılır. Güç pimleri ayrılmadan akım kesilsin diye şarj cihazı önce durdurulur.

**Şarj, araç açık:** aynı; ayrıca Q2 kapalı kalır ve ESP32 P0’dan kesebilir.

**Soğuk ve sıcak**

| Durum | Şarj | Sürüş |
|---|---|---|
| < 0 °C ya da NTC kopuk | donanım keser, ısınınca kendiliğinden döner | GÜÇ KARTI kesmez |
| 0–45 °C | açık | açık |
| > 45 °C ya da NTC kısa | donanım keser | GÜÇ KARTI kesmez; 55 °C üstünde `P-012` (yazılım) |

Karşılaştırıcının histerezisi ≈ 0,3 °C’dir: sınırda şarj açılıp kapanabilir. ESP32’nin 2 °C’lik histerezisi yalnız araç açıkken yardım eder.

## 4. Tek arıza çözümlemesi

| Arıza | Sonuç | Kim yakalar | Kalan risk |
|---|---|---|---|
| Q3a kısa | şarj koruması tam; **port ucu fiş yokken canlı** (F3 arkasında) | P4 = 1, yazılım yazılınca | port ucunda pil gerilimi |
| Q3b kısa | sıcaklık ve ESP32 kesmesi düşer; BQ2947 → Q3c kalır | **çalışırken görünmez** | düzenli sınama gerekir |
| Q3c kısa | BQ2947 kesmesi düşer; sıcaklık ve ESP32 (hücre > 4,25 V, yalnız araç açıkken) kalır | **çalışırken görünmez** | düzenli sınama gerekir |
| Q1A kısa | ters gerilim koruması düşer | görünmez | yalnız XT60 yönü korur |
| Q1B kısa | araç kapanmaz, VBAT hep canlı | araç kapanmayınca görülür | X0 canlı takılır: ark |
| Q2’den biri kısa | ESC hep canlı; şarjda çekiş kilidi yalnız `DRIVE_EN` ve yazılımda | P3 = 1, yazılım yazılınca | pili ayır |
| D9’un üst diyotu kısa | darbeler arası kapı boşalır, ESC gücü gelmez | araç yürümez | yok |
| D9’un alt diyotu ya da C158 kopuk | algılayıcı dolmaz, ESC gücü gelmez | araç yürümez | yok |
| C158 kısa | 5 V’ta takılı hat “darbe” sayılır; darbe **bitince** yine keser | **görünmez** | çift arıza: hat takılı + C158 |
| R184 kopuk | Q17 dakikalarca açık kalır | `P-055` (5 sn) | düğmenin NC-A ve kilit yolu darbeyi keser, motor sinyalsiz kalır |
| Q17 ya da Q8 kısa, U4 ya da Q6 “açık” kalmış | darbe bitse de ESC güçlü (Q8 kısa ise şarj fişi kilidi de yalnız `DRIVE_EN`’de kalır) | Q17, Q6, U4: `P-055`. **Q8 kısa: yalnız adım 10e’de görülür** | aynı |
| Q17 kopuk | ESC gücü gelmez | araç yürümez | yok |
| U12 kısa | K_MOTOR-1’deki kısa devre yine aracı kapatır | görünmez | eski davranış |
| D11 kısa | araç kapalıyken V3_ANA’ya 1 MΩ üzerinden ≤ 3,3 µA kaçar, `CHG_PRESENT_N` düşer: “fiş takılı” görünür | araç kapalıyken V33C açık | uyku akımı artar |
| R187 ya da D11 kopuk | eski davranış: 470 kΩ kir ESC’yi keser | görünmez | adım 7b’de ölçülür |
| Q5 kısa | araç kapanmaz | düğme çalışmaz | pil boşalır |
| NTC kopuk | soğuk okunur, şarj kesilir | ESP32 “okunamıyor” der | yok |
| NTC kısa | sıcak okunur, şarj kesilir | ESP32 | yok |
| NTC pilden düşmüş | ortam sıcaklığı okunur | **hiçbir şey** | mekanik bağ sınanmalı |
| Denge fişi takılı değil | OV_OK = 0, Q3c kapalı, şarj yok | ESP32 hücreleri 0 V okur | yok |
| B1 ya da B2 teli kopuk | BQ2947 yanlış bölünmüş gerilim görebilir | ESP32, yalnız araç açıkken | **kapalıyken kesin yakalanmaz** |
| BQ2947 beslenmiyor | OUT “sorun yok” der | görünmez | diğer iki yol kalır |
| Karşılaştırıcı çıkışı açık kalmış | sıcaklık kesmesi düşer | ESP32, yalnız araç açıkken | düzenli sınama |
| `CHG_PRESENT` hep GND’de | araç açılır, çekiş çalışmaz; port canlı | sürüş yok | F3 5 A |
| `CHG_PRESENT` kopuk | şarj başlamaz; **fiş takılıyken çekiş kilidi yok** | şarj cihazı pili görmez | kullanıcı fark etmeli |
| Ters pil | Q1A elektronik dalı korur. D1 iletir; Q2 gövde diyotları ESC’ye ters gerilim verir | F0 atar | **ESC, D1, LM74502 ve INA226 bozulabilir**; tek engel XT60 yönü |
| X0 yarım: KILL̅ ya da V3_ANA değmiyor | 0,4–0,65 sn sonra kapanır | açılmayınca görülür | yok |
| X0 yarım: VBAT pimlerinden biri değmiyor | 14 A üç pime kalır, 4,7 A | görünmez (ısı) | 6 A’in altında; %80 payla (4,8 A) sınırda, park yükü eklenirse aşar |
| X0 yarım: GND eksik | dönüş akımı kalan GND ve SGND’ye kayar | görünmez | `SGND` hattı ısınır; takılma yüksekliği ölçülür |
| X0 yarım: BTN değmiyor | araç açılmaz | görülür | yok |
| İstasyonda `CHG_P` / `CHG_N` ters bağlı | SMBJ16A ters yönde iletir, şarj cihazı kısa devre görür; Q3 açıksa pil de ters uca akar | F3 atar. Bazı cihazlar ters bağlantıyı tanıyıp başlamaz [K39]; cihaz seçilmedi, **koruma var sayılmaz** | **karta özel koruma yok**: kablo ilk kullanımda ölçülür |
| İstasyonda denge telleri karışık | hücreler sigortalar üzerinden birbirine kısa kalır | 1 A denge sigortaları | sigorta değişir; bağlamadan önce ölç |
| `CHG_PRESENT` pimi kısa değil (aday fişte görünmüyor) | ayrılma sırası rastgele; Q3 ≈ 2–3 ms (T) sonra kapanır, güç pimi akım altında ayrılabilir | – | ark, pim aşınması: önce şarj cihazı durdurulur |
| Şarj güç pimi çiftinden biri değmiyor | 3 A tek pime kalır (anma 3 A) | görünmez (ısı) | akımı 2 A’de tut ya da sıcaklığı ölç |
| BQ2947’nin B− teli kopuk | yonganın eksi ucu (VSS) yalnız bu tele bağlı: alt hücre gerçekte olduğundan düşük okunur, **alt hücrenin aşırı gerilim koruması kaybolabilir** (T; TI bu durumu yazmıyor [K6]) | ESP32, yalnız araç açıkken | adım 10c: J_BAL-1’i ayır, alt hücreyi 4,40 V yap, 5 sn içinde Q3C_G kapanıyor mu yaz |
| `CHG_PRESENT` yanlışlıkla 12,6 V’a bağlı | 1 MΩ üzerinden V33A’yı 3,3 V’un üstüne itebilir (≤ 10 µA) | görünmez | çift hata; D7 15 V’a kadar tutmaz |
| Yazılım donar, pil boşalır | U3 7,5 V’ta keser, LTC2954 kapalı kilitler | araç kapanır | kapalıyken 15–25 µA akmaya devam eder |
| ESC kısa devre | ön dolum eşiğe varmaz, Q2 açılmaz | ESC_P < 5,8 V | sürüşte olursa yalnız F0 |

“Çalışırken görünmez” satırları için **aylık sınama**: NTC fişini çek → şarj kesilmeli (Q3a/b). Tak, denge fişini çek → şarj yine kesilmeli (Q3c).

### Bilinen sınırlar

- Port, fiş takılıyken pil gerilimindedir. `CHG_PRESENT` ile `CHG_N`’yi metal bir şey köprülerse port fiş yokken de canlanır; F3 5 A ile sınırlıdır. Porta kapak gerekir.
- Akıllı şarj cihazı başlamak için pil gerilimini ister; örnek bir kılavuzda “pil yok” ve “gerilim yanlış” ayrı hatadır [K39]. Kart bunu sağlar: fiş takılınca Q3 açılır, port ≈ 0,1 sn sonra pil gerilimindedir. Cihaz seçilince adım 15’te denenir.
- Q2 yolunda milisaniyelik kısa devre kesmesi yok.
- Denge sigortalarının (451) kesme akımı 125 V’ta 50 A, 32 V DC’de 300 A [K31]. Denge teli ve fişlerin direnci akımı ≈ 60 A ile sınırlar (T): yeter.

## 5. Netlist ve belgelerle çelişkiler

**Düzeltilen kesin hatalar:**
- `netlist.json` PORT_FIS: `CHG_P` ile `CHG_N` yan yanaydı (3 hücre, 12,6 V). Sıra X5 ile aynı yapıldı: CHG_P, B+, B2, B1, B−, CHG_N, boş, PRESENT. `denetim.py` E12 bu fişe bakmıyordu; eklendi, sınaması yazıldı.
- `fisler.md` X0 ömrü: “30 takma (kalay), altın al” gerekçesi yanlıştı (bölüm 6.2).

Aşağıdakiler tasarım kararıdır, **işlenmedi**:

| # | Şimdiki | Bu şema | Etki |
|---|---|---|---|
| 1 | Q3: 2 × P-MOSFET 30 V, 20 mΩ | 3 × 40 V, ≤ 33 mΩ | 3 A’de + 39 mV; netlist `r_mohm`, kartlar.md |
| 2 | LM393 | TLV7042 | LM393 3,3 V’ta soğuk sınırı ölçemez: **parça hatası**, kartlar.md + guc-ve-sarj.md |
| 3 | karşılaştırıcı `CHG_P`’den beslenir | V33C (pilden, fiş takılınca) | davranış aynı: araç kapalıyken de çalışır |
| 4 | Q2 sürücüsü adsız | LM74502DDFR | netlist `parca` |
| 5 | ön dolum 47 Ω, 100 ms | 2 × 47 Ω paralel + PTC, **gerilim eşiğiyle** | sabit süre ESC kısa devresini ayırt etmez |
| 6 | 2 × 470 µF P’de | ESC_P’de | kıvılcım ve sızıntı |
| 7 | F3 “5 A SMD ya da mini bıçak” | yalnız mini bıçak | kesme akımı; netlist’e 17,75 mΩ işlendi |
| 8 | U_6S 6 A, F4 4 A | sürekli ≈ 4,4 A | servo kilitli akımı 5,57 V’ta en çok ≈ 2,35 A: sorun yok |
| 9 | denge sigortası “466/467 sınıfı” | 0451001.MRL | gövde 2410, 0466’dan büyük; yer hesabı |
| 10 | LTC2954 INT̅ | X0’da pimi yok | düğme olayını ESP32 kendi okur; gerekmez |
| 11 | `CHG_PRESENT_N` | araç kapalıyken de 3,3 V’ta (1 MΩ) | ANA KART’taki seri Schottky **zorunlu** |
| 12 | F0 “M5” cıvatalı | kart üstü M5 saplama | Würth 7461383, pres geçme [K34] |
| 13 | guc-ve-sarj.md: `CHG_PRESENT` pimi **kısa** | aday fişin çiziminde bütün pimler eşit | istasyon yarısındaki pim kısaltılır ya da fiş değişir |
| 14 | guc-ve-sarj.md: denge akarken fark ≤ 20 mV | hat başına ≈ 0,16 Ω (sigorta 78 + fiş 50 + X0 10 + X5 ≈ 20 mΩ): 0,5 A’de **≈ 80 mV** | 20 mV ancak ≤ 0,13 A’de tutar. Sınır ya “denge dururken” diye yazılmalı ya da denge akımı düşürülmeli |
| 15 | `J_STEER` 2,3 A | DS3225: 5 V’ta 2,1 A, 6,8 V’ta 2,9 A [K24] | **çözüldü:** hat 5,4 V’a indirildi, en çok ≈ 2,35 A (sınır 2,4 A) |
| 16 | PORT_FIS gövdesi 26 mm | aday fiş 36 × 8 mm | **çözüldü:** netlist, port yuvası ve 3B model 36 × 8 mm |

## 6. Parça listesi

Fiyatlar ABD doları, en küçük adet. **LCSC** = lcsc.com ürün araması, 23 Aralık 2026’da sayfadan okundu. Tek kart için adet. X0, servo ve şarj fişinin aday numaraları `alisveris-listesi.md` dosyasında; şarj fişi kesinleşmedi.

| Ref | Parça | Kılıf | Adet | Birim | Stok | Kaynak |
|---|---|---|---|---|---|---|
| U3 | TI LM74800QDRRRQ1 | WSON-12 | 1 | 2,58 | 4.859 | LCSC C3215600 |
| U4 | TI LM74502DDFR | SOT-23-8 | 1 | bulunamadı (1) | LCSC: yalnız 3.000’lik makara, 0,4841 | LCSC C3236215 |
| U2 | ADI LTC2954ITS8-2#TRPBF | TSOT-23-8 | 1 | 8,72 | 378 | LCSC C580656 |
| U5 | TI LM62460RPHR | VQFN-16 | 1 | 4,13 | **136** | LCSC C3188408 |
| U7 | TI BQ294700DSGR | WSON-8 | 1 | 0,62 | 300 | LCSC C414622 |
| U6 | TI TLV7042DGKR | VSSOP-8 | 1 | 1,80 | **76** | LCSC C2760466 |
| U10 | TI TPS70933DBVR | SOT-23-5 | 1 | 0,33 | 99.805 | LCSC C89347 |
| U1, U11 | TI INA226AIDGSR | VSSOP-10 | 2 | 0,67 | 2.443 | LCSC C49851 |
| RS2 | Vishay WSLP0805R0100FEA | 0805, 10 mΩ % 1, 0,5 W | 1 | 1,00 | 107.911 | DigiKey, 28 Aralık 2026 |
| U8 | TI ADS1115IDGST | VSSOP-10 | 1 | 1,54 | 1.577 | LCSC C468683 (IDGSR yalnız makara) |
| U9 | TI TCA9534PWR | TSSOP-16 | 1 | 0,90 | 10.307 | LCSC C783615 |
| Q1A–B, Q2A–D | TI CSD18510Q5B | SON 5×6 | 6 | 2,62 | 1.000 | LCSC C2876544 |
| Q3a–c | Diodes DMP4015SPS-13 | PowerDI5060-8 | 3 | 1,09 | 2.413 | LCSC C155290 |
| Q5, Q6 | Diodes DMP4065S-7 | SOT-23 | 2 | 0,26 | 18.990 | LCSC C182476 |
| Q7 | Diodes DMG2305UX-7 | SOT-23 | 1 | bulunamadı | bulunamadı | LCSC C150470 (sayfa var, fiyat okunamadı) |
| Q8–Q17 | onsemi BSS138 | SOT-23 | 10 | 0,07 | 29.420 | LCSC C52895 |
| 3 bölücü anahtarı | Diodes BSS8402DW-7-F | SOT-363 | 3 | 0,31 | bulunamadı | LCSC araması |
| RS1 | Bourns CSS4J-4026R-L500F | 4026 | 1 | 0,71 | LCSC **0**; Arrow 774 (2) | LCSC C2076423 |
| F0 | Littelfuse 0498060.M-CN | MIDI, M5 | 1 | 0,70 | 180 | LCSC C411795 |
| F0 saplaması | Würth 7461383, M5, 180 A | pres geçme, 16 pim | 2 | bakılmadı | bakılmadı | [K34] |
| F1 | Littelfuse 0287020 (ATO, standart boy) | bıçak, yatık | 1 | bulunamadı | bulunamadı | Mouser’da sayfası var |
| F3 | Littelfuse 0297005.WXNV | mini bıçak | 1 | 0,10 | 8.820 | LCSC C151093 |
| F1 yuvası | Keystone 3550 klips (30 A) (3) | delikli, yatık | 2 | bulunamadı | bulunamadı | Future Electronics |
| F3 yuvası | Keystone **3549** çıplak klips (3) | delikli, yatık | 2 | bakılmadı | bakılmadı | [K35]. 3549-2 yuvası 17,8 mm geniş, sığmaz |
| F4 | Littelfuse 0451004.MRL | 2410 | 1 | 0,25 | 7.060 | LCSC C27515 |
| F_BP, B2, B1, BN | Littelfuse 0451001.MRL | 2410 | 4 | 0,22 | 8.045 | LCSC C3099 |
| L1 | Coilcraft XAL7070-472MEC | 7 × 7 mm | 1 | 6,88 | 1.397 | LCSC C3911513 |
| D1 | Vishay SMCJ16A-E3/57T | SMC | 1 | 0,32 | 290 | LCSC C1976569 |
| VBAT, CHG_P TVS | Littelfuse SMBJ16A | SMB | 2 | 0,14 | 6.075 | LCSC C151254 |
| PTC1 | Littelfuse 1812L020PR | 1812 | 1 | 0,07 | 8.020 | LCSC C151167 |
| V33C_G diyodu (D8) | Diodes BAS116-7-F, 150 °C’de ≤ 80 nA; **yerine Schottky konmaz** | SOT-23 | 1 | bakılmadı | bakılmadı | LCSC C151331 |
| D3 | Diodes BAT54-7-F | SOT-23 | 1 | 0,04 | 29.820 | LCSC C106920 |
| 10 µF 50 V X7R | Murata GRM32ER71H106KA12L | 1210 | 7 | 0,28 | 14.175 | LCSC C77102 |
| 47 µF 16 V X5R | Murata GRM32ER61C476KE15L | 1210 | 4 | 0,25 | 39.085 | LCSC C77101 |
| 470 µF 25 V | JIERR PH25V470M8X11 polimer, 16–20 mΩ, 1,6 A dalgalanma, 125 °C’de 2000 saat. Sızıntısı okunamadı ama **önemi yok**: üçü de kapalı araçta gerilimsizdir. Bu sınıf için yazılan 0,2 × C × V bile 2,4 mA eder (T); ön dolumun 0,14 A payı yanında küçük. Stok ve fiyat siparişte bakılacak. Yedek: Rubycon 25PX470MEFC8X11.5 (düşük ESR değil) | Ø 8 × en çok 11,5 | 3 | [?] | [?] | LCSC C49232874; yedek C88730 |
| J_BAT | Amass XT60PW-M | yatık | 1 | 0,59 | 81.559 | LCSC C98732 |
| J_ESC | Amass XT60PW-F | yatık | 1 | 0,65 | 81.509 | LCSC C428722 |
| Köprü teli W1–W2 | 12 AWG silikon, ≈ 60 mm (6.2.2) | elle lehim | 1 | – | – | – |
| X0 (kalay) | Molex 15-24-7240 | 2×12 | 1 | 4,87 | **30** | LCSC C586540; ANA KART eşi 15-24-6242, bkz. 6.2 |
| J_BAL | JST S4B-XH-A (yandan takılan) | XH | 1 | bakılmadı | bakılmadı | önceki satırdaki B4B üstten takılıyordu |
| K_MOTOR | JST SM08B-GHS-TB (yandan, kilitli) | GH | 1 | bakılmadı | bakılmadı | DigiKey’de bol (28 Aralık 2026) |
| J_ESC_SW | JST SM03B-GHS-TB (yandan, kilitli) | GH | 1 | bakılmadı | bakılmadı | orta göz boş |
| J_NTC | JST SM02B-GHS-TB (yandan, kilitli) | GH | 1 | bakılmadı | bakılmadı | |
| Pil NTC’si | TDK B57861S0103F040 | telli | 1 | 0,48 | 10.237 | LCSC C209896 (4) |
| D2 | Diodes B140-13-F | SMA | 1 | bakılmadı | bakılmadı | LCSC C15759 |
| D7 / D4 | Nexperia PESD15VL1BA / PESD5V0S1BA, çift yönlü | SOD-323 | 1 + 1 | bakılmadı | bakılmadı | LCSC C85378 / – |
| K1 | Panasonic AQY212S, 60 V 0,5 A, LED en çok 3 mA ister [K33] | SOP-4, 2,54 mm | 1 | bakılmadı | bakılmadı | yalnız ESC kendiliğinden açılıyorsa dizilmez |
| 2 × 47 Ω 2 W | Yageo RC2512FK-7W47RL; 5 sn aşırı yük yeter (2.4) | 2512 | 2 | bakılmadı | bakılmadı | Avnet listesi |
| J_STEER | 1 × 3 yatık 2,54 mm iğne; tutucu klips [fisler.md](fisler.md) | – | 1 | bakılmadı | bakılmadı | genel parça |
| D9 | BAV99, çift silisyum diyot; yerine Schottky konmaz | SOT-23 | 1 | bakılmadı | bakılmadı | 2.13 |
| U12 | TI TPS22945DCKR | SC-70-5 | 1 | bakılmadı | bakılmadı | 2.14 |
| D10 | Nexperia PESD5V0S2BT | SOT-23 | 1 | bakılmadı | bakılmadı | 2.14 |
| Küçük R ve C (0603) | değerler şemada | 0603 | – | bakılmadı | bakılmadı | – |

Fiyatı bulunanların toplamı ≈ **67 USD** (LM74502 hariç, dizgi ve PCB hariç). En pahalısı altı MOSFET: ≈ 16 USD.

1. DigiKey’in ABD sayfası açıldı, tek adet fiyatı okunamadı. Web arama özetinde bölge sayfalarına göre 1,82–2,50 USD ve ≈ 10.000 stok görünüyor; tarihsiz, kesin sayılmaz.
2. Arrow: web arama özeti, tarihsiz (0,71 USD). LCSC fiyatı stok olmadan listeleniyor.
3. 3568 dik yuvadır, bıçakla 12 mm’ye sığması beklenmez; bırakıldı. 3550’nin yalıtkanlı hali 3550-2 (20 A), DigiKey UK’de 1,30 GBP, 5.981 adet. 3549-2 5,8 mm yüksek, 17,8 mm geniştir; Q2 ile kat levhası arasına sığmadığı için aynı delikli çıplak klips (3549) seçildi.
4. B(25/100) = 3988 K; şema ve yazılım 3950 kullanıyor. Eşikler 0,1 °C ve 44,7 °C olur, yani fark önemsiz. **Pilin içinden gelen NTC varsa o kullanılır, B değeri ölçülür.**

### 6.1 Aday parçalar (23 Aralık 2026; alınmadı, ölçülmedi)

| Parça | Bu karta etkisi | Sonuç |
|---|---|---|
| ESC Hobbywing QuicRun WP 8BL150 G2 | 2040 µF iç kapasitör, 150 A sürekli / 950 A tepe, BEC 6 / 7,4 V [K18] | ön dolum ve Q2 kapısı buna göre (2.4). Karttaki ve pildeki sınır ESC değil **F0 60 A** |
| | **Elektronik güç düğmesi: kısa bas aç, uzun bas kapat** [K19] | Kendiliğinden açıldığını yazan belge yok. **Açılmadığı varsayılır**, düğmeye kart basar (aşağıda) |
| | gaz kablosunun kırmızı teli 6 / 7,4 V verir [K19] | kartı **beslemez**; yalnız “ESC açık mı” ölçümü için kullanılır |
| | pil fişi | ESC çıplak telli gelir (10 AWG, 150 mm) [K25]; XT60 biz lehimleriz |
| Motor 4274SL 2000 kV | akımı ölçülmedi | INA226 164 A’e kadar ölçer. **F0 100 A’e 2 sn dayanır:** Littelfuse tablosunda %200 akımda (120 A) en az 5 sn açmaz, %150’de (90 A) en az 90 sn [K34]. RS1 de dayanır: 100 A’de 5 W = anma; sınaması 5 sn 25 W, yani ≈ 220 A [K40] |
| Servo DS3225 | kilitli akım 5 V’ta 2,1 A, 6,8 V’ta 2,9 A [K24]; ara değer 6 V’ta ≈ 2,5 A, 5,4 V’ta ≈ 2,3 A | **Hat 5,4 V’a indirildi, servo kendi fişiyle takılır.** Bedel: tork 26,4 → 25,3 kg·cm (hesap). Servo 4,8–6,8 V kabul eder. Başka bir kopya 1,9 / 2,3 A yazıyor; yüksek olan alındı |
| Pil Profuse 3S 5400 mAh, XT60 | 3 A şarj = 0,56 C | uygun. JST-XH denge fişi satıcı sayfasında doğrulanamadı; benzer 3S pillerde yaygın. **Elde pil varken:** 4 uç, uçlar arası 2,5 mm, 1. uç (siyah) ile 2. uç arası ≈ 3,7–4,2 V |

**ESC’yi açma: karar.** ESC’nin açılışı belgeye bağlı bırakılmaz; tasarım iki durumda da çalışır:

- `J_ESC_SW` (2 bacak) ESC düğmesinin iki teline paralel. Arasında yalıtımlı katı hâl röle (Panasonic AQY212S; LED 330 Ω ile ≈ 6 mA (T)); düğme hattının gerilimi ve yönü önemsizdir. BSS138 kullanılmaz.
- TCA9534 **P5** röleyi 0,3 sn kapatır = kısa basış. Yalnız ESC kapalıyken: açıkken tekrar basılmaz.
- “ESC açık mı”: BEC gerilimi artık [motor bölge kartında](motor-karti-sema.md) ölçülür (ADS1115 0x49, kanal 2). U9’un **P6** girişi boştur, 75 kΩ ile GND’ye çekilidir.
- Kapatma ayrıca gerekmez: Q2 beslemeyi keser. ESC kapalıyken de az akım çektiği için bu zaten gerekli.
- P5 / P6 yazılımı yazıldı (`pi/bolge/src/escac.h`; masaüstü testi geçti, kartta denenmedi). Masada ilk iş: kapalı ESC’yi pile tak, açılıyor mu bak. Açılıyorsa röle dizilmez.

**Park sensörleri pil hattına geçerse X0 payı.** Şimdi 5 V’tan 12 × 25 mA (T) çekiyorlar, bu VBAT’ta ≈ 0,17 A’dir. `I_park` = pil hattından ölçülecek toplam akım:

| | Şimdi | Sensörler VBAT’ta | Sınır | I_park en çok |
|---|---|---|---|---|
| X0 VBAT, 4 pim | 14,0 A (3,5 A/pim) | 13,8 + I_park | 19,2 A | 5,4 A |
| X0 VBAT, 1 pim değmezse | 4,7 A/pim | (13,8 + I_park) / 3 | 14,4 A | **0,6 A** |
| F1 20 A (eski servo hesabı, 6 V 2,9 A; şimdi daha düşük) | 16,0 A | 15,8 + I_park | 20 A | 4,2 A |

En dar sınır tek pim arızasıdır: ölçülen toplam **0,6 A’i aşarsa** X0 payı yeniden konuşulur. Bu 14,0 A her şeyin aynı anda en yüksekte olduğu hâldir. Park dalının sigortası ANA KART / ZONE tarafında olur; sensörün 9,9–12,6 V’u kabul ettiği belgesinden doğrulanmalı.

### 6.2 X0: Molex Mini-Fit BMI

| Soru | Bulunan |
|---|---|
| Kalay çift | 15-24-7240 (42385, GÜÇ KARTI) + 15-24-6242 (ANA KART). 7240 LCSC’de 30 adet; 6242’nin stoku burada ayrıca bakılmadı |
| Altın çift | 15-24-7242 + 15-28-6242. 7242 katalogda altın [K20]; 23 Aralık’ta stok 0 |
| 42440 numarası | **15-24-6242** = 24 devre, kalay, tahliye deliksiz, 94V-0; altını 15-28-6242 (Molex çizimi, sayfa 4) [K26] |
| Akım | kart–kart, pirinç, 12–24 devre: **6 A/pim**, 30 °C artışla, bütün pimler yüklü [K22]. 16 AWG notu katalogda; kart–kart tablosunda tel yok, bakır yolu belirler |
| Ömür | Molex ürün belgesi: kart–kart **kalay 75, altın 100** takma [K22]. Ürün sayfaları ikisi için de 30 yazıyor [K20]. Güvenli taraf 30 |
| Altın gerekli mi | **Ömür için hayır.** Altının yararı titreşimde ve mA’lik sinyallerde (SDA, SCL, KILL) temasın bozulmamasıdır; bu da araçta ölçülmedi |
| Kart kalınlığı | soket için katalog **en çok 1,78 mm** [K20], ürün sayfası 1,20 mm önerir; başlık için katalog 1,60 mm [K21]. **1,6 mm kalabilir** |
| Lehim ucu | soket 3,50 mm: 1,6 mm karttan **1,9 mm** çıkar. Eski braket tablası kartın yalnız 1,4 mm altındaydı (belgedeki 3 mm yanlıştı); tabla şimdi açık çerçeve, uçların altında 2,4 mm ya da daha çok var (6.2.1). Başlık 3,56 mm (18 pimlik kardeşi) |
| Soket yüksekliği | karttan 8,90 + 2,44 = **11,34 mm** [K20]. Boy 57,62, en 9,60 mm |
| Başlık yüksekliği | karttan **14,1 ± 0,38 mm**; pim ucu ağızdan ≈ 4,8 mm içeride (çizimden ölçekle okundu) [K26]. Boy 59,4, en 15,0 mm |
| **Takılı kart arası** | **15,24 mm, +1,27 / −0** (42385 + 42440, çizim sayfa 2) [K27]. Dört temas noktası için sapma ≤ 0,51 mm. **Tasarım: 15,5 mm.** Önceki 16,5 mm hesabı sınırın ucundaydı, daha eski 25 mm’de pimler hiç değmiyordu |
| Ayak izi | başlık GÜÇ KARTI’na 1,4 mm yaklaşır: altındaki **59,4 × 15 mm** alanda soketten başka parça olmaz |
| Hizalama payı | her yönde 2,54 mm’ye kadar; kör geçişte kılavuz **ve esneme payı** gerekir, kart başına tek başlık [K27]. Kılavuz pimler fişten ≈ 9 mm önce burca girer; soldaki pim ANA KART’taki Ø 8 delikten geçer |
| **Akım paylaşımı** | Molex uygulama belgesi: fiş **akım paylaşımı için tasarlanmamıştır** [K26, K27, K28]. VBAT ve GND’yi 4’er pime bölmek üreticinin önermediği kullanımdır: her pimin sıcaklığı 14 A’de ölçülmeden onaylanmaz |

Altın ile kalay çiftlenmez: Molex açıkça yasaklıyor [K28]. **Karar: kalay çift, 15-24-7240 + 15-24-6242.** İkisi de stokta.

**3D modele işlendi:** ANA KART 9,5 mm indi, X0 4,2 mm geriye, J_ESC 3 mm yana, düşürücü ve Q1 yerinden oynadı. GÜÇ KARTI üstünde kalan yükseklik (modelden ölçüldü):

| Bölge | Serbest yükseklik |
|---|---|
| ANA KART’ın altı | 15,5 mm. ANA KART’ın lehim uçları için pay bırakınca **parça sınırı 12 mm** (eski 22) |
| X0 başlığının altı | parça yok |
| Kat levhasının iki dili (X0’ın iki yanı, s 30,3–31,7) ve arka sağdaki dil | 0,4 mm: **parça yok** |
| ANA KART’ın arkasında kalan son 25 mm | kat levhası ve ANA KART yok; sınırı kablolar belirler |

470 µF kapasitörler dik konur (Ø 8 × 11,5; 6.2.2).

**F1 ve F3: yatık bıçak sigorta.**

| Seçenek | Yükseklik | Kesme, 32 V DC | Erime I²t | Sonuç |
|---|---|---|---|---|
| **F1:** ATO 20 A (0287020) + Keystone 3550 | yuva **6,2 mm** (3550-2 çizimi) [K29] | 1000 A | 520 A²s [K30] | **seçildi.** 10 A’lik daldan ≥ 4 kat geç atar |
| F1: SMD 0456020.ER | 3,1 mm | 1000 A | **18 A²s** [K32] | olmaz: alt daldaki 5 A (25) ve 10 A (93–122 A²s) bıçaktan **önce** atar, lehimlidir |
| **F3:** mini 5 A (0297005) + 2 × Keystone 3549 klips | klips ≤ 5,8 mm [K35] | 1000 A | 25 A²s | **seçildi** |
| F3 yedek: ATO 5 A + 3550-2 | 6,2 mm [K29] | 1000 A | bakılmadı | yedek |
| F3: SMD 0451005.MRL | 2,7 mm | 300 A [K31] | – | olmaz: kesme akımı düşük |

- F1’de 15,4 A en yüksek (hepsi açıkken 18,8 A). 3550-2’nin 20 A sınırına çok yakın; bu yüzden aynı ailenin 30 A’lik çıplak klipsi. Klipsler pil geriliminde: **üstüne yalıtkan kapak şart**.
- Sigortanın gövdesi 5,1 mm kalın; yuvayla toplam ≈ 8 mm’yi geçmesi beklenmez (hesap, numuneyle ölçülecek).
- **Yer (3D modele işlendi, sığıyor):** F1 X0’ın sol önünde, F3 sağ önünde; ikisinin üstünde ANA KART’a 8,3 mm kalıyor. Sigortalar yana, F1 sola ve F3 sağa çekilir; yolu yalnız kat levhası kapatır, yani **sigorta gövde kaldırılınca değişir**. 6 V düşürücü, şönt, dört denge sigortası ve sol vida geriye, `J_STEER` 6 mm öne kaydı.
- F3 yuvası 3D modelde hâlâ eski varsayımla (12,5 × 10 × 7 mm) çizili; karttaki yeri ve delikleri artık Keystone çiziminden (6.2.2). Yedek: ATO 5 A + 3550-2.
- **Kart alanı:** önceki “%96 dolu” hesabı alt yüzü saymıyordu; yerleşim denemesi 6.2.1’de.
- I²t değerleri arama sonuçlarındaki veri sayfası özetlerinden; siparişten önce belgenin kendisinden okunur.

#### 6.2.1 Yerleşim denemesi: 95 mm yetiyor mu?

[`yerlesim/yerlesim.py`](yerlesim/yerlesim.py) listedeki 221 parçayı (11’i yeri sabit fiş ve sigorta, küçükler dahil) dış ölçüleriyle iki yüze yerleştirir. Boşluklar 3D modelden 1 mm aralıkla okunur; çakışma ayrıca denetlenir. Kılıf ölçüleri standart kılıflardan (T), kesin lehim yüzeyleri çizimde belli olur.

| Kart | Braket tablası | Bütün parçalar sığıyor mu | Sığdığı en geniş parça aralığı |
|---|---|---|---|
| 60 × 95 (eski) | açık | **hayır**, 2 × 470 µF’tan biri dışarıda | – |
| **60 × 99** | **açık** | **evet** | **0,8 mm** |
| 60 × 100 | açık | evet | 0,8 mm |

- **Karar: 60 × 99 mm, 4 kat. 3D modele işlendi.** Kart arkaya uzadı; F0 ve J_BAT 4 mm geriye gitti, kat levhasının ağzına 2 mm kaldı. Yana büyüme yok: iki yan kat levhasının altı. İlk denemede 100 mm daha rahat görünüyordu; üst parçalar levhadan yana 1 mm uzak tutulunca fark kalmadı.
- **Braket tablası açık çerçeve:** X0, F1, F3 ve ön fişlerin altı boş. Arka kollar 1 mm indi (kartla arası 2,4 mm, motor flanşına 0,5 mm). Çerçevenin dayanımı hesaplanmadı.
- Hall kablosu kat levhasının altından gider; yoksa gövde kalkarken kabloyu çekerdi.
- Modelde kapladığı alan 8,5 mm²’den büyük parçalar çizili, küçükler çizilmedi.
- **2 kat bakır yetmez (T):** parçalar iki yüzü de kaplayınca 60 A’lik yola ve toprağa kesintisiz yer kalmıyor. **4 kat** seçildi ([`kartlar.md`](kartlar.md)); kart pahalılaşır.
- **Sınanmayan:** yolların çizilebilirliği, ısı ve düşürücünün gürültüsü. Bazı parçalar ideal yerinden uzak düşebilir. Kesin cevap KiCad çiziminde.
- XT60 fişlerinin karta oturan boyu modeldeki 12 mm’dir (T); gerçeği daha uzunsa yer daralır.
- Çizimler: [60 × 99](yerlesim/yerlesim_60x99.png), [60 × 95](yerlesim/yerlesim_60x95.png).

#### 6.2.2 KiCad kartı: gerçek kılıflarla

Kaynak: [`kicad/guc_devre.py`](kicad/guc_devre.py) (248 öğe, 136 ağ, bacak bacak). Sıra: `kilif.py` → `yerlestir.py` → `yol.py` → `elle.py` → `ekle.py` (servo akım ölçümünü hazır karta ekler) → `ek_yer.py` ve `ek_yol.py` (28 Aralık’ın parçaları: eskiler kıpırdamaz, yalnız altı ince ağ yeniden çizildi) → `kart.py` → `sina_kart.py` → `modele.py` (3D model için parça listesi); çıktı [`kicad/guc.kicad_pcb`](kicad/guc.kicad_pcb), [görünüm](kicad/kart.png), [dört bakır katı](kicad/katlar.png). KiCad şema sayfası (`.kicad_sch`) yok. Yolları kendi yazdığımız çizici (`yol.c`) çizdi; bir devre kartı uzmanı bakmadı.

**4 kat, hepsi 2 oz. Bütün bağlantılar çizili, KiCad denetiminde hata yok.** En dar yol ve boşluk 0,2 mm, geçiş deliği 0,6 / 0,3 mm.

| Kat | İçinde |
|---|---|
| Üst, alt | parçalar, sinyal, güç adaları, boş yerlerde toprak |
| İç 1 | solda GND, sağda ESC_N (motor dönüşü) |
| İç 2 | sağda P (pil artı), arkada ESC_N şeridi, solda GND ve küçük güç adaları |

- **Motorun gidişi ve dönüşü** sağ şeritte üst üstedir; halka alanı küçük kalır.
- **Üç 470 µF da dik** (Ø 8 × 11,5): yatık sığmıyor.
- **Dört Q2 elle sabitlendi:** J_ESC’in dibinde, iki yüzde simetrik. Serbest bırakılınca 45 mm dağılıyorlardı; akım eşit bölünmezdi. Kapı yolları 2–24 mm; Q2 sürekli açık bir anahtar, PWM yapmaz.
- **6 V düşürücü elle dizildi:** anahtarlama ağları kısa (U5_CB < 12, U5_RB < 8, U5_SW ≤ 20 mm). `yol.py` bunu seçimde sayar, test de sınar.
- **Dar aralıklı kılıfların padleri inceltildi** (VSSOP, SOT-23-8): 2 oz bakırda padler arası en az 0,2 mm kalsın diye.
- **XT60:** KiCad kılıfında pad 1 **eksi**. Eşleme `kilif.py`’de çevrilir, `test_kicad_kart.py` kılıftaki + işaretine bakarak sınar.
- **X0:** delikler Molex SDA-42385 s. 1’den (4,20 / 5,50 mm, Ø 1,40; iki Ø 3,00 sabitleme deliği, 55,60 mm). Mini-Fit Jr. kılıfı kullanılamaz: ikinci sıra ters tarafta kalır.
- **U5** gövdesi 3,5 × 4,5 mm (TI RPH0016); 6.2.1’de 3,9 × 2,9 sayılmıştı.
- **Küçük fişler yandan takılan `S…` serisi.** Listedeki `B…` serisi üstten takılır, 3D modeldeki kablo yollarına uymaz.

Direnç, çizilen gerçek bakırdan hesaplandı (`guc_yolu.py`; oda sıcaklığı, 80 °C’de %24 artar):

| 60 A yolu | mΩ | 60 A’de kayıp |
|---|---|---|
| Pil artı: J_BAT → F0 → RS1 | 0,15 | 0,55 W |
| P: RS1 → Q2 | 0,82 | 2,95 W |
| ESC_P: Q2 → J_ESC | 0,13 | 0,47 W |
| ESC_N ve BAT_N: J_ESC → J_BAT, köprü teliyle | 1,22 | 4,4 W |
| **Toplam** | **2,32** | **8,3 W** (40 A’de 3,7 W, 30 A’de 2,1 W) |

**Köprü teli (W1–W2):** motorun eksi dönüşüne paralel 12 AWG silikon tel, kartın üstünde.

- W1 J_ESC_SW’nin sağında, W2 J_BAT ile F0 arasında; delik 2,8 mm, boy ≈ 60 mm.
- Güzergâh: W2’den NT1’in üstünden sağa, D1’in önünden, H3’ün üstünden W1’e. Tel ekseni 54 mm, en dar büküm yarıçapı 8,3 mm, en üst nokta karttan 11,8 mm (sınır 12), parçalara en az 0,45 mm (J_ESC_SW). `modele.py` hesaplar, testi `test_kicad_kart.py`’de.
- **H3 vida değil, konumlama pimi:** tel üstünden geçtiği için tornavida inemiyor. Braketten çıkan Ø 2,9 mm pim karttaki Ø 3,2 deliğe girer; kart 5 vidayla tutulur, delik ve bakır aynı kaldı. Vidayı kaydırmak denendi, RS1 direğe değiyor.
- **Tel takılmadan yüksek akım verilmez:** akımın %82’si telden geçer; telsiz direnç 1,21 yerine 2,54 mΩ’dur.
- Daha öne uzatılamaz: braketin kirişi kartın üstünü y 54–69 arasında kapatıyor.
- Hesap: tel 5,2 mΩ/m ve 60 mm; lehim noktaları hesapta yok. Güzergâh 3D modelde denendi, gerçek parçayla denenmedi.

**Isı benzetimi** ([`kicad/isi.py`](kicad/isi.py); 4 kat, akım dağılımı gerçek bakırdan, parça kayıpları dahil). Hepsi (T): 45 °C hava (30 °C gün + araç içi 15 °C), fanla 0,5 m/s. Kablo ve braketin çektiği ısı sayılmadı. Akım, INA226’nın gördüğü pil akımıdır.

| Pil akımı (elektronik payı) | Isı | En sıcak yer | Q2 kavşağı | X0 lehimi |
|---|---|---|---|---|
| 25 A (5 A) | 3,6 W | 74 °C, F0 | 66 °C | 65 °C |
| 30 A (5 A), fanlı / fansız | 5,2 W | 86 / 95 °C, F0 | 75 / 83 °C | 73 / 81 °C |
| 40 A (5 A), fanlı / fansız | 9,3 W | 117 / 128 °C, F0 | 99 / 110 °C | 94 / 104 °C |
| 60 A (5 A), kararlı | 23 W | **200 °C: olmaz** | 172 °C | 153 °C |
| 25 A (14 A: X0’da pim başına 3,5 A) | 6,3 W | 108 °C, L1 / U5 | 82 °C | 80 °C |
| masada 25 °C hava, 20 A (5 A) | 2,4 W | 53 °C, L1 | 45 °C | 46 °C |

- **Sürekli sınır 30 A.** Kart 105 °C’ye 36 A’de varır (fansız 33 A; kötümser varsayımlarla 32–34 A). XT60’ın sürekli anması da 30 A’dir, 60 A en çok 1 dakika [K36]. Littelfuse’ün genel kuralı (MIDI’ye özel değil) oda sıcaklığında anmanın %75’idir: F0 için 45 A. Modelde sürüşün en kötü toplamı 25 A.
- **F0 kapağı:** iki saplamayı örten PC kapak F0’ı 25 A’de ≈ 2, 30 A’de ≈ 3 °C ısıtır; o alandan hiç ısı çıkmasa 5 °C. Sınır 30 A’de kalır (`../kaplama.md`).
- **Kısa süre:** 30 A’le ısınmış kartta 60 A en çok ≈ 20 sn, 80 A ≈ 5–10 sn. 100 A 2 sn: en sıcak 104 °C (RS1), MOSFET 89 °C.
- 14 A elektronik payı servo kilitliyken geçici en kötü hâldir; o payla sürekli sınır 22 A’e iner (U5 / L1). Bir VBAT pimi eksikken (4,7 A/pim) lehim sıcaklığı 1 °C’den az değişir; temasın kendi ısınması hesapta yok.
- **Ağ sıklığı:** 1,0 ve 0,5 mm ızgara arası fark ≤ 1 °C; 0,25 mm’de 40 A sonucu 116,5 °C (116,9’a karşı). Giren ve çıkan ısı eşit.
- **En belirsiz sayılar:** XT60 ve saplama temas direnci, araç içi hava sıcaklığı ve hızı. Masadaki 20 A sınaması (adım 14) modeli doğrular ya da çürütür: beklenen 53 °C.

**Güç delikleri:** 3–4 A’lik hatlarda ana akım en az iki delikten geçer (en yüklüsü 1,9 A); 60 A yolunda en yüklü delik 4,6 A. Çizici eş deliği yolun parçası sayar; Q3_S’nin eşi `elle.py` ile eklendi, yerleşim değişirse yeniden bakılır.

**Kılıflar üretici çizimine çekildi** (23 Aralık 2026 gözden geçirmesi). Yerleşimde üç parça oynadı, bütün yollar yeniden çizildi:

| Parça | Ne değişti |
|---|---|
| RS1 | gerçek boyu 3 mm’dir (1 mm sayılmıştı), alt yüzden sarkar ve braket koluna girerdi: 0,6 mm geriye alındı, arada 0,5 mm var (3D modelde bakılmalı) |
| F0 | M5 delik yerine 2 × 16 pres geçme delik, merkezler 30 mm |
| F3 | iki 3549 klips: 7,5 × 10,2 mm, Ø 1,93 / 1,17; 1,1 mm sağa, 0,5 mm öne |
| K1 | AQY212S padi (2,54 mm aralık); 0,4 mm sola |
| Q1, Q2 | TI’ın önerdiği akaç, kaynak ve krem açıklığı |
| Q3, U3 | Diodes ve TI padleri |
| F1 | ölçüler [K29]; küçük deliğin çapı çizimde yazmıyor. Bacak 1,55 mm geniş, sac ≈ 0,4 mm: köşegen ≈ 1,6 mm, **1,8 mm delik yeter** (T) |

**Zifyr çizgisi:** `kicad/tarz.py` ön yüze büyük ZIFYR, kart adı ve iki hız çizgisi demeti, arka yüze ZIFYR basar. Harf boyu önde 5,4, arkada 4 mm. `kart.py` kendiliğinden çağırır; tek başına KiCad’in Python’uyla koşulabilir ve yalnız kendi baskısını yeniler. Baskı pad, delik, parça alanı ve yazıların çevresinde kesilir, en ince ayrıntısı 0,15 mm. Yalnız beyaz baskıdır, maske siyahtır: bakır, maske açıklığı, delik ve kart ölçüsü değişmez (gerber dosyaları önce ve sonra aynı). Öteki kartlardaki altın imza burada kullanılmadı, çünkü açık bakır pil düzleminde kısa devre yolu olur.

**Üretim paketi:** `python3 kicad/uretim.py <kicad-cli>` → [`kicad/uretim/`](kicad/uretim/URETIM.md): gerber, delik, malzeme listesi, dizgi yerleri, üretim notu. Denetimde hata varsa üretmez. Sipariş izni değildir.

**Sipariş öncesi kalan:** [`kicad/README.md`](kicad/README.md). 76 KiCad uyarısının 71’i baskı yazılarında, 5’i 0,15 mm’den kısa yol artığı. Yerleşim değişince `modele.py` ve `uretim.py` yeniden koşulur, 3D model yeniden üretilir; testler bayat kalanı yakalar.

### 6.3 Şarj fişi adayı: Adafruit 5470

Üretici çiziminden [K23]: 9 pim, 2,2 mm aralık, pim başına 3 A, 12 V, temas ≤ 50 mΩ, 50.000 takma. Boy çizimdeki formülle 36 × 8 mm.

Önerilen sıra uygundur, her komşu çift ≤ 1 hücre: `CHG_P, CHG_P, B+, B2, B1, B−, CHG_N, CHG_N, PRESENT`. Fiş kesinleşince netlist’e işlenir; şimdilik 8 pimli sıra düzeltildi.

- **Akım:** çift pimle 3 A’de 1,5 A/pim (sınır 3 A). Temas en kötü 2 × 25 mΩ: 0,15 V, 0,45 W. **Karar: ilk şarjlar 2 A** (1 A/pim, 0,2 W); fişin ısısı ölçülünce 3 A.
- **Gerilim:** çizimde “rated 12 V”, dolu pil 12,6 V: yazılı değer %5 aşılıyor. Komşu pimler arası en çok 4,2 V, tam gerilim uçtaki pimler arasında; dayanım sınaması 1000 V. Yalıtım açısından sorun beklenmez, ama bu **bizim değerlendirmemizdir**, üretici onayı yok.
- **Ters takma:** satıcı ters çevrilince mıknatısların ittiğini yazıyor. Elle denenir.
- **Kısa pim yok:** çizimde bütün pimler eşit (çelişki 13).
- **Yanlış istasyon kablosu:** kart bunu önlemez. İstasyon ucu ilk kullanımda pilsiz ölçülür: CHG_P–CHG_N yönü, sonra B− → B1 → B2 → B+.

## 7. İlk açılış planı

Gerekenler: 0–15 V akım sınırlı kaynak, multimetre, osiloskop, 10 kΩ potansiyometre (NTC yerine), 3 × 1 kΩ (denge bölücüsü), 10 Ω 50 W yük. **LiPo ancak 11. adımda.** Motor hiçbir adımda bağlı değil. ESC gücü darbe ister (2.13): **7, 8, 10e, 11 ve 13. adımlarda X0-7’ye 5 V, 50 Hz, 1,5 ms darbe ver** (işaret üreteci ya da ESP32); öbür adımlarda verme. Bir satır tutmazsa dur. **3–6 ve 9. adımlarda `CHG_PRESENT_N` GND’ye bağlı durur:** çekiş dalı kapalı kalır, yoksa ön dolum düşük akım sınırında kaynağı çökertir.

| # | Kaynak | Yap | Ped | Beklenen |
|---|---|---|---|---|
| 0 | yok | Göz + direnç: P–GND, VBAT–GND, ESC_P–GND, V6_S–GND, CHG_P–GND | TP4, TP5, TP6, TP18, TP12 | hiçbiri kısa değil. LM74800 alt padi GND’ye **bağlı değil** |
| 1 | 10 V, 50 mA | F1, F3 takılı değil. J_BAT’a ver | TP8 | akım < 1 mA (dolumdan sonra); P_AO ≈ 10 V, V33A 3,27–3,33 V |
| 2 | 12,6 V, 50 mA | µA ölçer ile bekleme | – | 15–25 µA; > 50 µA ise dur |
| 3 | 12 V, 0,1 A | KILL̅’e dışarıdan 3,3 V, `PWR_BTN`’i GND’ye 0,5 sn | TP7, TP17 | V_ON ≈ 12 V. KILL̅’i bırak → V_ON düşer |
| 4 | 12 V, 0,1 A | KILL̅ boşta, düğmeye bas | TP7, TP17 | 0,40–0,65 sn sonra kendiliğinden kapanır. Süreyi yaz |
| 5 | 12 V, 0,3 A | F1’i tak, aç. X0 boş | TP5, TP13 | VBAT 12 V; HGATE − VBAT > 8 V; VBAT yükselişi rampalı |
| 5b | 12 → 7 V, 0,3 A | açıkken kaynağı yavaşça indir | TP5, TP7 | 7,1–7,8 V arasında VBAT kesilir, araç kapanır ve gerilim yükselince **kendiliğinden açılmaz** |
| 6 | 12 V, 1 A | V6_S yüksüz, sonra 10 Ω yük | TP18 | 5,28–5,57 V; dalgalanma < 60 mV (T) |
| 7 | 12 V, 1 A | darbe ver, CHG_PRESENT’i bırak, ESC yok; ESC_P’yi osiloskopla izle | TP6, TP14, TP21 | 5,5–6,2 V’a dolar, sonra Q2 açılır; Q2_G − ESC_P > 8 V |
| 7a | 12 V, 1 A | darbeyi kes; sonra yeniden ver, hattı 5 V’ta tut | TP21, TP20, TP14 | darbe varken PULS_OK ≥ 1,7 V (uç payı düşülmüş). Kesilince Q2_G en geç 0,3 sn’de, 5 V’ta en geç 1 sn’de düşer. Süreleri yaz; aşarsa dur |
| 7b | 12 V, 1 A | V3_ANA = 3,3 V dışarıdan, darbe var; X0-20 ile GND arasına 470 kΩ, sonra 1 kΩ | TP19, TP6 | 470 kΩ: ≥ 1,7 V ve ESC_P sürer. 1 kΩ: ESC_P kesilir |
| 7c | 12 V, 0,3 A | V3_ANA = 3,3 V dışarıdan (0,5 A sınırlı); K_MOTOR-1’i GND’ye değdir | – | V3_ANA 3,1 V’un altına inmez (T); ayırınca K_MOTOR-1 1 sn içinde 3,3 V’a döner |
| 8 | 12 V, 1 A | ESC_P’yi 1 Ω 10 W ile GND’ye bağla, darbe ver, aç | TP6, TP14, TP20 | Q2 **açılmaz**. Atma süresini yaz: 5 sn’yi geçerse ya da direnç 120 °C’yi geçerse dur, PTC küçültülür |
| 9 | 12 V, 0,3 A | V3_ANA = 3,3 V dışarıdan; I2C tara | – | 0x20, 0x40, 0x41, 0x48. INA226 akımı kaynağınkiyle ± %3 |
| 10a | 12 V, 0,3 A | F3’ü tak; üç 1 kΩ ile B1, B2, B+ yap; NTC yerine 10 kΩ. CHG_PRESENT’i GND’ye al | TP10, TP15 | ≈ 0,1 sn sonra CHG_P ≈ 12 V |
| 10b | aynı | potansiyometreyi 35 kΩ, 4,1 kΩ, açık, kısa yap | TP15 | dördünde de Q3AB_G kapanır. 32 kΩ ve 4,6 kΩ’da açık |
| 10c | aynı | B+ sabit, bir hücre bölmesini 4,40 V’a çıkar | TP11, TP16 | 1–2 sn sonra Q3C_G kapanır; Q3AB_G açık kalır |
| 10d | aynı | J_BAL’ı çek; sonra TCA P0 = 1; sonra CHG_PRESENT’i bırak | TP10, TP15, TP16, TP19 | her birinde CHG_P’ye akım kesilir |
| 10e | aynı | darbe varken CHG_PRESENT = GND | TP6, TP14, TP19 | ESC_P kesilir, Q2 kapanır |
| 11 | LiPo, seri 5 A sigorta | 5, 6, 7 ve 10a tekrar | aynı | aynı sonuçlar; takarken kıvılcım yok |
| 12 | LiPo | V3_ANA’yı ANA KART ile ver | TP17 | V3_ANA’nın gelişi < 300 ms (sınır 400 ms) |
| 13 | LiPo, F0 60 A | ESC takılı, tekerlek havada; Q2 açılışı | TP6 | ESC_P akım tepesi ≤ 10 A, süre ≤ 5 ms |
| 14 | – | 20 A yükte 10 dk, sonra 30 A 10 dk (25 °C, açık masa) | – | ısı kamerasında en sıcak yer 20 A’de ≈ 53 °C, 30 A’de ≈ 77 °C (hesap). 15 °C’den çok aşarsa dur |
| 15 | şarj cihazı | ≤ 1 A, gözetimli, LiPo torbasında | – | hücreler ESP32 ile multimetrede ± 10 mV |

Kapı pedleri (TP13–TP16) 1 kΩ ardındadır: 10 MΩ’luk uçla ölçü değişmez, uç kayarsa kapı kısa devre olmaz. Ağ adları: TP13 Q1B_G, TP14 Q2_G, TP15 Q3AB_G, TP16 Q3C_G, TP17 KILL̅, TP18 V6_S, TP19 CHG_PRESENT_N, TP20 U4_EN, TP21 PULS_OK (1 MΩ’luk düğüm: 10 MΩ uç %10 düşük okur).

10a–10d’de Q3’ün kesip kesmediğini gövde diyotları gizleyebilir: **CHG_P’den pile doğru** 0,1 A akım sınırlı ikinci bir kaynakla (pilden 0,5 V yüksek) bak ve akımın sıfırlandığını gör. İki kaynağı bağlarken birincinin çıkışına 10 Ω yük koy; çoğu kaynak ters akım çekemez.

## 8. Yerleşim notları

- `BAT_F` → RS1 → P → Q2 → ESC_P tek kısa bakır bölge, iki yüzde, bol geçiş deliği. RS1 ölçüm yolları padlerin içinden, çift olarak.
- U5’in giriş kapasitörleri 2/1 ve 14/15 bacaklarına bitişik; L1 altında I2C ve NTC geçmez.
- LM74800 alt padi ayrı ada. LM74502 GATE yolu dört MOSFET’e eşit uzunlukta.
- NTC, eşik dizisi ve U6 yan yana; SGND’ye bağlanır, Q2’den uzak.
- F1 ve F3 yatık yuvada (6.2); F1 klipslerinin üstüne yalıtkan kapak.

## 9. Çizimden önce kapanacaklar

1. Q3 için 3 MOSFET ve TLV7042 kabulü (çelişki 1, 2).
2. ~~F0’ın karta bağlanması~~: Würth 7461383. JLCPCB ve PCBWay pres geçme delikte ± 0,05 mm yazıyor [K41]; siparişte not olarak istenir, onay beklenir.
3. X0: pim başına ısı ölçülecek.
4. ~~DS3225 fişi~~: hat 5,4 V’a indirildi (6.1).
5. ESC: P5 / P6 yazılımının kartta denenmesi, kapalıyken çektiği akım (6.1).
6. ~~LM74800 OV bacağı~~: GND (2.3).
7. ~~451 serisinin 32 V DC kesme akımı~~: 300 A [K31].
8. ~~47 Ω 2512’nin aşırı yükü; polimerin sızıntısı~~: yeter (2.4; bölüm 6). Polimerin stoğu siparişte bakılacak.
9. Şarj fişi: kısa PRESENT pimi, ısı ve denge gerilim farkı (6.3, çelişki 14).

10. Kart 60 × 99 mm, 4 kat: 3D modele işlendi; yollar KiCad’de çizildi (6.2.2).

## Kaynaklar

Üretici belgeleri; parantezde sürüm.

- K1 LM7480-Q1 (SNOSD95C): <https://www.ti.com/lit/ds/symlink/lm7480-q1.pdf>
- K2 LTC2954 (Rev B): <https://www.analog.com/media/en/technical-documentation/data-sheets/2954fb.pdf>. PDF açılamadı; ADI’nin kendi metin sürümü okundu: <https://www.analog.com/media/en/knowledge-bundles/2954fb.md>. Çelişirse PDF geçerlidir.
- K3 LM74502 (SNOSDE5A): <https://www.ti.com/lit/ds/symlink/lm74502.pdf>
- K4 LM62460 (SNVSBZ4A): <https://www.ti.com/lit/ds/symlink/lm62460.pdf>
- K5 INA226 (SBOS547C): <https://www.ti.com/lit/ds/symlink/ina226.pdf>
- K6 BQ2947 (SLUSB15K): <https://www.ti.com/lit/ds/symlink/bq2947.pdf>
- K7 TLV7042 (SLVSE13J): <https://www.ti.com/lit/ds/symlink/tlv7042.pdf>
- K8 LM393 (SLCS005AH): <https://www.ti.com/lit/ds/symlink/lm393.pdf>
- K9 ADS1115 (SBAS444E): <https://www.ti.com/lit/ds/symlink/ads1115.pdf>
- K10 CSD18510Q5B (SLPS632): <https://www.ti.com/lit/ds/symlink/csd18510q5b.pdf>
- K11 TCA9534 (SCPS197D): <https://www.ti.com/lit/ds/symlink/tca9534.pdf>
- K12 TPS709 (SBVS186H): <https://www.ti.com/lit/ds/symlink/tps709.pdf>
- K13 DMP4015SPS: <https://www.diodes.com/assets/Datasheets/DMP4015SPS.pdf> · DMP4065S: <https://www.diodes.com/assets/Datasheets/DMP4065S.pdf> · DMG2305UX: <https://www.diodes.com/assets/Datasheets/DMG2305UX.pdf>
- K14 BSS8402DW: <https://www.diodes.com/assets/Datasheets/ds30380.pdf> · BAT54: <https://www.diodes.com/assets/Datasheets/ds11005.pdf>
- K15 BSS138: <https://www.onsemi.com/pdf/datasheet/bss138-d.pdf>
- K16 **Üretici belgesi okunamadı**, değerler LCSC listesinden: Littelfuse 297, 451, 498, 1812L ve SMBJ16A; Bourns CSS4J (güç: liste 5 W, belge metni 10 W); Coilcraft XAL7070; TDK B57861S; Murata ve Panasonic kapasitörler.
- K17 SMCJ16A: LCSC C1976569 listesi (kırpma 26 V, 57,7 A)
- K18 Hobbywing QuicRun WP 8BL150 G2 broşürü: <https://cdn.shopify.com/s/files/1/0109/9702/files/QuicRun_WP_8BL150_G2_system_EN.pdf>
- K19 Hobbywing kılavuzu: <https://www.hobbywing.com/en/uploads/file/20230724/9d79e9cb38d4c0b8f98e5359f53515eb.pdf>
- K20 Molex 42385 katalog sayfası (kopya): <https://datasheet.octopart.com/15-24-7060-Molex-datasheet-61196.pdf> · 15-24-7242 ürün sayfası (RS kopyası): <https://docs.rs-online.com/07ae/A700000015397420.pdf>
- K21 Molex 42440 katalog sayfası (Farnell kopyası): <https://www.farnell.com/datasheets/22448.pdf> · 15-24-6182: <https://www.farnell.com/datasheets/3578067.pdf>
- K22 Molex PS-5556-002 rev H1, 2020 (kopya): <https://datasheet.octopart.com/39000047-Molex-datasheet-141446428.pdf>
- K23 Adafruit 5470: <https://www.adafruit.com/product/5470>, çizimler o sayfada
- K24 DS3225 veri sayfası (Dsservo; satıcı kopyası): <https://cdn.shopify.com/s/files/1/0331/9994/7908/files/DS3225datasheet.pdf>
- K25 Hobbywing QuicRun WP 8BL150 G2 ürün sayfası: <https://www.hobbywing.com/en/products/quicrun-wp-8bl150-g2285>
- K26 Molex SDA-42440 rev Q5 çizimi: <https://www.molex.com/content/dam/molex/molex-dot-com/products/automated/en-us/salesdrawingpdf/424/42440/015286042_sd.pdf>
- K27 Molex SDA-42385 rev X5 çizimi (015247240_sd.pdf): <https://www.molex.com/content/dam/molex/molex-dot-com/products/automated/en-us/salesdrawingpdf/423/42385/015247240_sd.pdf>
- K28 Molex 424400001-AS rev A, Mini-Fit BMI uygulama belgesi: [ürün sayfasından](https://www.molex.com/en-us/products/part-detail/15246242)
- K29 Keystone otomotiv sigorta klipsleri ve yuvaları, s. 47 (3550, 3550-2): <https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/8438/Standard-Automotive-Blade-Fuse-Clips-Holders-Datasheet.pdf>
- K30 Littelfuse ATOF 287 (arama özeti): <https://www.littelfuse.com/assetdocs/littelfuse_datasheet_287_atof_r2.7.pdf?assetguid=43dcdce8-8ca2-426f-8998-7e566f048d40> · 297 MINI: <https://www.ficcorp.com/content/297-datasheet.pdf>
- K31 Littelfuse 451/453 (arama özeti): <https://www.mouser.com/datasheet/2/240/Littelfuse_Fuse_451_453_Datasheet_pdf-468354.pdf>
- K32 Littelfuse 0456020.ER (arama özeti): <https://www.lcsc.com/product-detail/C99552.html>
- K33 Panasonic GU SOP4 1 Form A (ASCTB464E, 2026.1), s. 3 ve 10: <https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/8522/semi_eng_gu_sop4_1a%20%282%29.pdf>
- K34 Würth 7461383 (rev 001.005): <https://we-online.com/components/products/datasheet/7461383.pdf> · Littelfuse MIDI 498: <https://assets.rs-online.com/v1698936350/Datasheets/c8a51198efa4b4342490f17758b40ad0.pdf>
- K35 Keystone K75 katalog s. 48 (3549, 3549-2): <https://www.keyelco.com/userAssets/file/K75p48.pdf>
- K36 XT60 akım sınırı, sürekli 30 A, 1 dakikadan kısa 60 A (arama özeti, ikinci elden): <https://docs.holybro.com/power-module-and-pdb/power-module/connector-and-wire-rating>. Temas 0,55 mΩ: Amass XT60-M belgesi (arama özeti)
- K37 Yageo RC serisi, kısa süreli aşırı yük sınaması (2,5 × anma gerilimi, 5 sn): <https://static.chipdip.ru/lib/458/DOC042458933.pdf>. Açılan sürüm standart 1 W içindir; 2 W’lık “7W” sürümde sınamanın aynı olduğu arama özetinden: <https://www.farnell.com/datasheets/3727334.pdf>
- K38 Littelfuse 1812L (2023-01): <https://sy-dep-epc-lpc.web.cern.ch/components/datasheets/epc-lpc%20(converters)/1812LSeries_Polyswitch_(Littelfuse).pdf>. 0,20 A tutar, 0,40 A atar; 60 °C’de 0,14 A tutar
- K39 Örnek cihaz: Turnigy 0620AC kılavuzu, hata tablosu (`CONNECT_REVERSE`, `DISCONNECT`, `CONNECT_ERRO`): <https://bluerobotics.com/wp-content/uploads/2017/05/BATTERY-CHARGER-0620AC-R1-Turnigy-Manual.pdf>
- K40 Bourns CSS4J-4026 veri sayfası: <https://www.bourns.com/docs/product-datasheets/css4j-4026.pdf>
- K41 Üretici sınırları: <https://jlcpcb.com/capabilities/pcb-capabilities>, <https://www.pcbway.com/capabilities.html>
