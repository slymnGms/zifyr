# Kaydı robot araçlarında açma (MCAP)

> **Durum (25 Aralık 2026):** üretilen dosya MCAP belgesine göre ayrı yazılmış bir okuyucuyla denetlendi. **Foxglove ile henüz açılmadı.**

Araçtan inen kaydı tek dosyaya çevirir: iki kamera, sensörler, gaz, pil ve olaylar aynı zaman çizgisinde.

1. Panelden kaydı bilgisayara indir ([kayit-tekrar.md](../kayit-tekrar.md)).
2. Çevir:

```bash
python3 mcap_aktar.py zifyr-kayitlar.zip
```

3. Çıkan `.mcap` dosyasını [Foxglove](https://foxglove.dev)’da aç. Görüntü paneline `/kamera/on`, grafik paneline örneğin `/surus.hiz_mps` ver.

| Konu | İçinde |
|---|---|
| `/kamera/on`, `/kamera/arka` | JPEG kareler |
| `/surus` | hız, istenen ve verilen gaz, fren, direksiyon, asistan, arıza kodları |
| `/mesafe` | 12 park sensörü, metre; ölçemeyen ile önü açık olan `durum` içinde ayrı yazar |
| `/hareket`, `/guc`, `/sicaklik` | ivme ve dönme, pil, sıcaklıklar |
| `/olay` | kaydı başlatan olaylar |
| `/konum` | yalnız `--konum` ile |

- **Paylaşmadan önce:** konum kendiliğinden konmaz. Görüntüde ev, plaka ya da yüz görünebilir; gerekmiyorsa `--goruntusuz` ekle.
- Zaman kaydın başından sayılır. Zip’te gerçek saat yok, bu yüzden tarih 1970 görünür.
- **Rerun:** belgesinde MCAP içindeki JSON iletinin okunduğu yazmıyor; açılacağı söylenemez.
- Görüntü metne çevrilerek yazılır; dosya zip’ten ≈ üçte bir büyük olur.
