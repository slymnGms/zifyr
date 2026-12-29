# ANA KART: KiCad dosyaları

**Bu kartı henüz sipariş etme; bu dosyalar sipariş izni değildir.** KiCad kural denetimi hatasız, ama kart üretilmedi, ölçülmedi ve bir devre kartı uzmanı bakmadı.

Kart: 90 × 120 mm, 4 kat, 1,6 mm, dış 1 oz, iç 0,5 oz. En ince yol ve aralık 0,2 mm, delik 0,6 / 0,3 mm. SMD parçalar yalnız üst yüzde; altta yalnız X0.

Sipariş için kalan:

1. **Fiş altı yüksekliği:** X5, X6, X7 ve K_GPS fişlerinin altındaki boşluk 3D modelden (T); eldeki fişle ölçülecek.
2. **Kâğıt denemesi:** kart 1:1 basılıp eldeki fişler, ESP32, düşürücüler ve sigorta yuvaları üstüne konacak.
3. **X0’ın kilit pimleri:** kartta delikleri yok; takmadan önce pimler kesilir (adımlar: [7. bölüm](../../ana-kart-sema.md#siparişten-önce)). GY-521’in başlığı eldeki modülle ölçülecek. Öteki kılıflar üretici çizimiyle karşılaştırıldı.
4. **İkinci göz:** güç yolları, X0 bacak sırası, sigorta yuvaları ve acil durdurma zinciri ([uzman listesi](../../kicad/README.md#uzman-denetimi-esc-gücünün-kesilmesi)).
5. **Üretici:** 4 kat fiyatı; kurallar iki üreticinin sınırlarında. Gerber dosyası bilerek üretilmedi.
6. **Renk:** lehim maskesi **siyah** (mat siyah varsa mat), baskı **beyaz**, iki yüz. Renk dosyanın kat bilgisinde de yazılı; sipariş sayfasında ayrıca seçilir, yoksa kart yeşil gelir. Yalnız renk ve baskı seçimi: bakır, maske açıklığı ve delik değişmez.

Açıklama, akımlar ve sapmaların nedeni: [ana-kart-sema.md](../../ana-kart-sema.md), 7. bölüm.

## Yeniden üretme

KiCad 10 gerekir. `K` = `/…/KiCad.app/Contents`, `KP` = `$K/Frameworks/Python.framework/Versions/Current/bin/python3`.

| Sıra | Betik | Çıktı |
|---|---|---|
| 1 | `$KP ana_kilif.py $K/SharedSupport/footprints` | `ana.pretty/`, `kilif.json` |
| 2 | `python3 ana_yerlestir.py 5` (kurala uyan yerleri korur; `bastan` eklenirse hepsini yeniden dizer) | `yerles.json` |
| 3 | `python3 ana_yol.py 60 5` (≈ 15 dk) | `yollar.json` |
| 3b | Yalnız parça eklenecekse 2 ve 3 yerine: `../../kicad/ek_yer.py ana …`, sonra `../../kicad/ek_yol.py ana …` (başlarında yazılı) | eski parçalar kıpırdamaz |
| 4 | `python3 ana_hepsi.py $K` (≈ 3 dk) | `ana.kicad_pcb`, `drc.json`, `akim.json`, `kart.png`, `katlar.png` |
| 5 | `python3 -B ../../../blender/v3/src/gercek/kicad_cikar.py $K/MacOS/kicad-cli ana` | gerçekçi 3D kartın dokusu ve parça yerleri; ardından model yeniden kurulur |

- Güç alanları ve CAN çifti elle: `ana_bakir.py`. Baskı: `ana_tarz.py`; tek başına koşulursa (KiCad’in Python’uyla) yalnız baskıyı yeniler, bakıra dokunmaz.
- Çizici (`yol.c`) ve imza (`tarz.py`) GÜÇ KARTI’nınkiyle ortak: [`../../kicad/`](../../kicad/README.md).
- Sınama: `elektrik/test_ana_kart_pcb.py` (KiCad istemez).
- 48 küçük parçanın adı baskıya sığmadı; yerleri `ana.kicad_pcb` içinde.

![Katlar: üst, iç 1, iç 2, alt](katlar.png)
