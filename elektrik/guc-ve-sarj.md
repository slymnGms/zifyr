# Güç bütçesi, koruma ve şarj (başlangıç sürümü)

Sayılar `python3 denetim.py --ayrinti` çıktısındandır; “hepsi” sütunu `--hepsi` (bütün opsiyonlar açık). (T) = tahmin; araçta ölçülmedi.

## Güç yolu

```mermaid
flowchart LR
  PIL[3S LiPo] -->|J_BAT XT60| F0[F0 60 A MIDI] --> RS1[Şönt 0,5 mΩ<br>INA226] --> P((P))
  P --> Q2[Q2 çekiş anahtarı] -->|J_ESC XT60| ESC --> MOTOR
  P --> F1[F1 20 A] --> Q1[Q1 LM74800<br>ters gerilim + yumuşak açma] --> VB((VBAT))
  VB --> F4[F4 4 A] --> R6[5,4 V] --> DS[Direksiyon]
  VB -->|X0, 4 pim| ANA[ANA KART]
  ANA --> F5[F5 5 A] -->|X1| ZF[ZONE_F]
  ANA --> F6[F6 5 A] -->|X2| ZR[ZONE_R]
  ANA --> F7[F7 5 A] --> M5K[hazır 5,2 V 6 A: kaput]
  ANA --> F10[F10 5 A] --> M5[hazır 5,2 V 6 A: yanlar, mantık]
  ANA --> F8[F8 5 A] --> P5[hazır 5,2 V 6 A, katta] --> PI[Pi 5, USB-C]
  ANA --> F9[F9 PTC 0,5 A] --> FAN[Fan]
  PORT[Manyetik port] -->|X5 → X0| Q3[Q3 şarj anahtarı] --> F3[F3 5 A] --> P
```

## Akım bütçesi

| Durum | Başlangıç | Hepsi | Not |
|---|---|---|---|
| Elektronik, olağan | 5,2 A | 5,6 A | yazılım sınırlı ışık, Pi + sensörler |
| Elektronik, en kötü (9,9 V) | 15,4 A | 18,8 A | 288 piksel tam beyaz (60 mA/piksel) + servolar kilitli + Pi 4 A |
| Sürerken (motor 20 A sürekli etkin (T) + olağan) | 25,2 A | 25,6 A | `J_BAT` pim sınırının %56’sı |
| Kuramsal toplam | 35,4 A | 38,8 A | `J_BAT` %79 / %86 (**hepsi: uyarı**). Süren araçta tam beyaz yasak kalmalı (yazılım sınırı) |
| Motor tepe | ≈ 100 A, ≤ 2 sn (T) | aynı | Sigorta eğrisi ve ESC sınırı ölçülecek; F0 atarsa ESC akım sınırı düşürülür, sigorta büyütülmez |

| Sigorta / düşürücü | Başlangıç yükü | Değer |
|---|---|---|
| X0 VBAT (4 pim) | 13,9 A (hepsi: 17,2) | 6 A / pim |
| F1 elektronik | 15,4 A (hepsi: 18,8) | 20 A |
| F5 → ZONE_F | 2,7 A | 5 A |
| F6 → ZONE_R | 3,7 A | **5 A**; servo opsiyonu açılınca 10 A |
| F7 kaput · F10 yan + mantık · F8 Pi | 2,1 · 2,9 · 2,4 A | 5 A |
| U_5K · U_5M (hazır modül) · Pi şeridi | 3,5 · 4,8 · 4,0 A | 6 A anma; **%90’dan fazla yükleme** |
| U_5F · U_5R | 4,8 · 6,5 A | 8 · 10 A |

**Düşüm:** sürekli en kötüde en büyük %2,78 (park sensörü R1), hepsi açıkken %2,88; anlık başlangıçta %3,54 (direksiyon kilitli), hepsi açıkken %4,24 (ZONE_R düşürücü girişi, sınır %6). Anlık sınır benim seçimim: düşürücü çıkışı girişteki bu düşümden etkilenmez.
**Yüzgeç kenarı (20 px, 1,20 A):** 10,8 cm X4 ile 88 mV, %1,7 (X4 46 mV, 2 A sigorta 42 mV); sınır %3. Pim payı %24. Servo açılınca LED yolu değişmez, 6 V ayrı pimden gider.
**Pi beslemesi (4 A):** Pi şeridinin üstündeki düşürücüden, 40 pinli başlıktan: Pi’ye 5,0–5,2 V hedeflenir ([hesap](pi-seridi-sema.md#3-güç)). `K_BEYIN` 12 V taşır. Eski kurulumda 8 cm `K_USBC` ile 109 mV, %2,1. İki yan ayna kamerası (`dikiz-ayna.md`) bu 4 A’nın içinden ≈ 0,35 A ister (T); kamera girişinden beslenir, USB’nin 1,6 A sınırına ve bölge kartlarına yük bindirmez.
**Kaput LED (56 px, 3,36 A):** `X7` doğrudan LED şeridine lehimlidir; arada kart ve ikinci kablo yok. Toplam düşüm 92 mV, **%1,77** (kartlı hâlinde %2,82), sınır %3.
**Pil ve ESC tellerinin bükülmesi:** `J_BAT` ve `J_ESC` ortak kılıfı olmayan iki ayrı 12 AWG silikon teldir. Her tel kendi başına büküldüğü için sınır tek telin dış çapından gelir: 5 × 4,5 = **22,5 mm (T)**; 7,3 mm’lik demetten çıkan 36,5 mm yalnız ortak kılıflı kabloda geçerlidir. Teller bükümde birbirine bağlanmaz, bağ düz bölüme atılır. 5 × çap kuralı ve 4,5 mm üretici belgesinden doğrulanmadı.
**Seçicilik:** F0 60 → F1 20 → 5 A’lik dallar (ya da F6 10); her basamakta oran ≥ 1,6. Gerçek seçicilik sigorta eğrilerinden (I²t) doğrulanmalı.

## Tuzaklar ve çözümleri

| Konu | Çözüm |
|---|---|
| **Kör geçmede ani akım, ark** | X0 yalnız **güç kapalıyken** takılır. `PWR_KILL_N`, ANA KART’tan gelen `V3_ANA` ile yukarı, GÜÇ KARTI’nda direnç ile aşağı çekili: gövde yoksa ya da çekilirse LTC2954 gücü keser, Q1 + Q2 kapanır. Gövde yokken düğme de yoktur, açılamaz. KILL’in açılıştaki bekleme süresi 3,3 V’un gelişinden uzun olmalı: **ölçülecek** |
| Kapasitör dolumu | Q1 kapısı yavaş açılır (hedef ≤ 5 A tepe). ESC’nin büyük kapasitörleri için Q2’den önce ön dolum direnci (47 Ω, 100 ms), sonra Q2: MOSFET’in güvenli çalışma alanı korunur |
| Ters gerilim | Pilin fişi yönlü (XT60). Elektronik dalı Q1 korur; **ESC dalı ters gerilime karşı korumasız**, yalnız fiş yönüne güvenir |
| Motor dönüş akımı | ESC eksi ucu doğrudan J_BAT yanındaki yıldıza; X0’daki GND’den yalnız elektronik akımı geçer. ESC sinyal toprağı 10 Ω ile bağlı |
| ESC’nin BEC’i | `J_ESCS` orta pimi GÜÇ KARTI’nda bağlı değil. Sınama: kart takılmadan ESC fişinin orta ucu yalıtılmış olmalı |
| Motor gürültüsü | P düğümünde 2 × 470 µF 25 V düşük ESR + SMCJ16A sınıfı TVS (≈ 26 V kırpma; yongalar ≥ 36 V seçildi) |
| Direksiyon 5,4 V | **GÜÇ KARTI’nda.** ANA KART’ta olsaydı 2,35 A gövdeye çıkıp inecekti (+ 2 X0 pimi). Eksisi: şasi kartı ısınır (≈ 1,5 W tepe) |
| Kapalı kart hatları düşürür | `PWR_BTN` ve `CHG_PRESENT_N` okuyan ESP32 pinlerinde seri Schottky (anot GPIO’da) |
| **Pi 5 beslemesi** | USB-C’den, hazır 5,2 V modülüyle: Pi’nin kendi giriş koruması devrede kalır. Modül PD konuşmaz: `usb_max_current_enable=1` install.sh’ta; yine de açılışta düşük güç uyarısı çıkarsa EEPROM’da `PSU_MAX_CURRENT=5000`. Modül çıkışını takmadan önce **5,2 V’a ayarla ve ölç** |
| **Pi kaçarsa / çökerse** | ESP32: 300 ms’de nötr, 600 ms’de `DRIVE_EN` kapalı; ESP32 takılırsa 500 ms bekçi sıfırlar, hat dirençle kapanır. Yeniden açılmak için 3 sn aralıksız nötr ister; darbe kesilince GÜÇ KARTI ESC’nin pilini de keser (en geç 0,3 sn) |

## Şarj

Harici 3S denge şarj cihazı, araçta şarj devresi yok. Sınır **3 A** (0,6 C): port pimi 5 A’in %60’ı.

| Kural | Nasıl |
|---|---|
| Açık uçlar | Port pimleri Q3 kapalıyken ölü; denge uçları kaynakta 1 A **hızlı sigortalı**. PTC değil: direnci hücre ölçümünü bozar ve ısındıkça değişir |
| Yan yana pimler | X5’te ve port fişinde her komşu çift arası ≤ 1 hücre; X0’da ≤ 2; denetim E12 bakar |
| Gövde ayrıkken | Canlı kalan tek şey GÜÇ KARTI’ndaki dişi X0’ın sigortalı 4 denge pimi. Yine de dişiye plastik kapak |
| Takılıyken sürüş | `CHG_PRESENT_N` üç yerden etkir: (1) GÜÇ KARTI’nda Q2’yi donanımla kapatır, (2) ANA KART’ta `DRIVE_EN`’i donanımla kapatır, (3) ESP32 ve Pi yazılımı kilitler. Yazılım çökse de ESC’de güç yoktur |
| Gerilim altında takma | Portta `CHG_PRESENT` pimi **kısa**: son değer, ilk ayrılır. Q3 100 ms gecikmeyle açılır. İstasyon tarafında güç uçları yaylı ve açıkta: şarj cihazını **fiş oturduktan sonra** başlat |
| Aşırı gerilim | BQ2947 (hücre başına 4,35 V) Q3’ü keser. İkinci kademe; birincisi şarj cihazı |
| Pil sıcaklığı | 0–45 °C dışında ya da NTC kopukken şarj donanımla kesilir (LM393, araç kapalıyken de); araç açıkken ESP32 de keser ve panele yazar. Sürüşte 55 °C üstünde `P-012` uyarısı |
| Hücre dengesi | ESP32 üç hücreyi ayrı ölçer: en zayıf hücre pil yüzdesini belirler; bir hücre > 4,25 V ise şarj fiş çekilene kadar kesilir |
| Akım ölçümü | INA226 şöntü pil ile P arasında, IN+ pil tarafında: deşarj **+**, şarj **−**; `current_sign: −1` doğru |

**Emin olunmayanlar (ilk şarjdan önce ölç):**

1. **Pi açıkken bitmeyen şarj.** Cihaz verdiği akımın C/10’a inmesini bekler; araç aynı hattan ≈ 1–2 A çeker, cihaz “doldu” demeyebilir ve pil 4,20 V’ta tutulur. Öneri: `full` görülünce Pi kendini kapatsın. Bu yazılım **yazılmadı**; şimdilik kural: şarjda aracı kapat.
2. **Denge doğruluğu.** Denge hattında sigorta (≈ 0,15 Ω (T)) + kablo + 3 fiş var. Port ile pil hücresi arasındaki fark: boşta ≤ 10 mV, denge akarken ≤ 20 mV olmalı. Aşarsa denge akımını düşür ya da pili araçtan çıkarıp doldur.
3. **Manyetik konnektör.** 5 A anma değerinin hangi pimlere ait olduğu satıcı sayfasında belli değil. 3 A’de 30 dk, pim ısısı ≤ 20 °C artmalı.
4. **Ters takma.** Manyetik fişin 180° dönük oturmadığı elle denenir; dönüyorsa **kullanma**.
5. **Sıra ölçümü.** Cihaz bağlanmadan portta: B− → B1 → B2 → B+ arası 3 × (3,0–4,2) V; başka değer varsa dur.
6. İlk beş şarj gözetimli, LiPo torbasında, ≤ 1 A ile başlayarak.
