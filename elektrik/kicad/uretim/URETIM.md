# GÜÇ KARTI: üretim notu

`uretim.py` yazar, elle düzenlenmez. **Sipariş izni değildir:** kalan engeller [README](../README.md)'de.

| | |
|---|---|
| Ölçü | 60 × 99 mm, 1,6 mm, 4 kat |
| Bakır | **dört katın hepsi 2 oz (70 µm)**, iç katlar dahil |
| Dizilim | F.Cu 0,07 · ön emprenye 0,20 · In1 0,07 · çekirdek 0,90 · In2 0,07 · ön emprenye 0,20 · B.Cu 0,07 mm |
| Malzeme | FR4, Tg ≥ 150 °C (kart 105 °C'ye kadar hesaplandı) |
| En küçük yol / aralık | 0,20 / 0,20 mm |
| Geçiş deliği | 0,6 / 0,3 mm, 509 adet; delik kaplaması ≥ 25 µm |
| Kart kenarına bakır | ≥ 0,3 mm |
| Yüzey | ENIG (0,5 mm aralıklı kılıflar) |
| Lehim maskesi | **siyah** (mat siyah varsa mat), iki yüz; pad dışındaki delikler kapalı |
| Baskı | **beyaz**, iki yüz; en ince çizgi ve ayrıntı 0,15 mm. Çıplak bakır, altın süs ya da ek maske açıklığı yok |

**Dolgulu ve kapaklı delik (IPC-4761 tip VII):** SMD pad içine ya da kenarına düşenler. D7 1, Q1A 16, Q1B 16, Q2A 8, Q2B 8, Q2C 8, Q2D 8, Q9 1, R161 1, R162 1, R177 1, U5 1, U9 1. Üretici yalnız hepsini birden yapıyorsa bütün 0,3 mm delikler dolgulu istenir.

**Pres geçme delikler:** F0'ın 32 deliği **bitmiş 1,475 ± 0,05 mm** (Würth 7461383; matkap 1,60 mm). Dosyadaki çap bitmiş ölçüdür. Bu tolerans siparişte ayrıca yazılır; üretici kabul etmezse saplama tutmaz.

**Dizgi sırası:** alt yüz SMD → üst yüz SMD → saplamalar preslenir (iğne başına en az 40 N, altı destekli) → delikli parçalar → köprü teli W1–W2 elle. Tel takılmadan yüksek akım verilmez.

**Dizgide bak:**
- LM74800 (U3) alt padi GND **değildir**; krem lehim yine sürülür.
- XT60: J_BAT erkek, J_ESC dişi; karttaki + işaretiyle karşılaştır.
- `dizgi.csv` açıları KiCad'indir. Dizgicinin önizlemesinde her tümdevrenin 1. bacağı, D1–D3, D5, D6, D8 ve C121, C123, C137'nin yönü tek tek bakılır.
- Alt yüzdeki ağır parça RS1 (3 mm): ikinci fırında düşmemesi dizgiciye sorulur.

| Dosya | |
|---|---|
| `guc-karti-gerber.zip` | gerber + delik (kaplamalı, kaplamasız ayrı) |
| `malzeme.csv` | 83 satır; parça numarası boş olanlar genel 0603 / 0805 değerleri ya da seçilecek |
| `dizgi.csv` | 183 SMD parça, mm |
