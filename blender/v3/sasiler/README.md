# Şasi seçenekleri

Gövde Hobao HB-GTSE için çizildi. Buradaki dosyalar aynı modeli başka bir şasinin dingil, iz ve lastik ölçüsüyle derler (`BAT_SASI=<ad>`).

24 Aralık 2026 denemesi, `tools/sozlesme_test.py` (direksiyon, süspansiyon ve gövde uç konumlarda):

| Şasi | Dingil / iz (mm) | Sonuç |
|---|---|---|
| `hobao-gtse` | 329 / 265 | 0 hata |
| `buggy-1-8`, GT lastikle | 325 / 262 | **0 hata** |
| `remo-8085`, GT lastikle | 324 / 253 | teker ve taşıyıcı en çok 1,4 mm değiyor: küçük kabuk düzeltmesi |
| `remo-8085-kendi-lastigi` (109,5 mm) | 324 / 253 | teker 12,8 mm'ye kadar giriyor: çamurluk yeniden çizilir |
| `maverick-quantum-r` | 322 / 233 | teker 6,7 mm'ye kadar giriyor: ya iz genişletilir ya arka yuva yeniden çizilir |

Bizim 4074 motorun salıncağa değmesi sayılmadı; Remo ve Maverick kendi küçük motoruyla gelir.

**Bu deneme neyi göstermez:** `sasi.py` hep aynı genel GT şasisini çizer. Aracın gerçek plakası, amortisör kulesi, alt yüksekliği, motor ve pil yeri modelde yok. Araç eline geçince ölçülecekler: dingil, iz, lastik çapı ve eni, plaka eni, kule yüksekliği, alt yükseklik, boş vida delikleri. Gövde direkleri ve elektronik katının ayakları bunlara göre uyarlanır.

Yazılımda aynı ölçüler `pi/araclar/` profilinde (`wheelbase_m`) ayrıca değişir.
