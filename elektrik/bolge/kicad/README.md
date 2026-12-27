# ZONE_F ve ZONE_R: KiCad dosyaları

**Bu kartları henüz sipariş etme; bu dosyalar sipariş izni değildir.** KiCad kural denetimi hatasız, ama kartlar üretilmedi, ölçülmedi ve bir devre kartı uzmanı bakmadı.

| | ZONE_F | ZONE_R |
|---|---|---|
| Ölçü | 70 × 45 mm | 80 × 47 mm |
| Kat | 4; dış 1 oz, iç 0,5 oz | 4; dış 2 oz, iç 1 oz |
| Dizgi | ön yüz | SMD ön yüzde, arkada yalnız 6 delikli fiş |
| Denetim | 0 hata, 0 bağlanmamış | 0 hata, 0 bağlanmamış, 12 baskı uyarısı |

En ince yol ve aralık 0,2 mm, delik 0,6 / 0,3 mm. Gerber dosyası bilerek üretilmedi.

Katlar, akımlar, modelden sapmalar ve siparişten önce yapılacaklar: [bolge-kartlari-sema.md](../../bolge-kartlari-sema.md), 9. bölüm.

## Yeniden üretme

KiCad 10 gerekir. `K` = `/…/KiCad.app/Contents`, `KP` = `$K/Frameworks/Python.framework/Versions/Current/bin/python3`, `Z` = `F` ya da `R`.

| Sıra | Betik | Çıktı |
|---|---|---|
| 1 | `$KP bolge_kilif.py $K/SharedSupport/footprints` | `bolge.pretty/`, `kilif.json` |
| 2 | `python3 -B bolge_yer.py $Z 3` | `zone_*_yerles.json` |
| 3 | `python3 -B bolge_yol.py $Z 100 3` (ZONE_F’de 60 yeter; ≈ 1 dk, 3 süreç) | `zone_*_yollar.json` |
| 4 | `python3 -B bolge_hepsi.py $K $Z` | `zone_*.kicad_pcb`, `_drc.json`, `_akim.json`, `_kart.png`, `_katlar.png`; ZONE_R’de `zone_r_arka.png` |

- **2. adım yerleşimi baştan arar;** eldeki yerleşim bozulur. Yalnız birkaç parça için: `python3 -B bolge_yer.py F 3 R28,R30`. Eldeki kart böyle son hâlini aldı.
- Son çizimler tek tohumla: ZONE_F `bolge_yol.py F 60 1 2`, ZONE_R `bolge_yol.py R 100 3 0` (üç tohumun en iyisi). Çizici KiCad denetimini bilmez; 0 çakışmalı çizim yine de kuraldan kalabilir, o zaman başka tohum denenir.
- `bolge_bakir.py` → `KAPALI`: iç kat 2’nin sinyale kapalı yerleri (ZONE_R’nin üst kenarındaki dar 3,3 V dili). `DELIK_BEDEL`: çizicinin SW alanına delik açma cezası; ZONE_R’de 600, yoksa araya giren sinyal deliği alanı daraltıyor. ZONE_F eski değerle (60) çizildi, yeniden çizilirse sonuç aynı kalır.
- `bolge_bakir.py` → `AYRILAN`: çiziciye “buradan sinyal geçirme” dediğimiz yerler (X2’nin toprak uçları, ZONE_F’nin 5 V şeridi).
- Fiş yerleri, sapmalar ve fiş kuralı: `bolge_yer.py`. Güç alanları: `bolge_bakir.py`. Baskı: `bolge_tarz.py`.
- Çizici (`yol.c`) ve imza (`tarz.py`) GÜÇ KARTI’nınkiyle ortak: [`../../kicad/`](../../kicad/README.md). Akım çözücü ANA KART’ınki.
- Sınama: `elektrik/test_bolge_kart_pcb.py` (KiCad istemez).
- Küçük parçaların bir kısmının adı baskıya sığmadı (`J_PROG` ve bazı tanı ışıkları da): yerleri `.kicad_pcb` içinde.

![ZONE_F katları: üst, iç 1, iç 2, alt](zone_f_katlar.png)

![ZONE_R katları: üst, iç 1, iç 2, alt](zone_r_katlar.png)
