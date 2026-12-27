# Kirli kamera uyarısı

> **Durum (24 Aralık 2026): benzetimde, çizilmiş görüntüyle geçti.** Gerçek kamera ve gerçek lekeyle denenmedi; eşikler araçta ayarlanacak.

Mercekte leke, bulanıklık ya da kapanma varsa “camını sil” uyarısı çıkar. Yalnız uyarır; sürüşe, gaza ve kayda karışmaz.

| Kod | Kamera |
|---|---|
| `C-055` | ön kamera |
| `C-056` | park kamerası |

Tanılama’da koda dokununca kamera 3D modelde yanar. Sildikten sonra **Temizledim** ölçümü baştan başlatır. Basmasan da temiz görüntü gelince uyarı kendiliğinden kalkar.

## Nasıl karar verir

Her 3 saniyede bir kareye bakar (160 × 120, gri). Tek kareden karar vermez: araç yer değiştirince sahne değişir, leke değişmez. En az 8 ayrı sahne gerekir; duran araçta uyarı çıkmaz.

| Sonuç | Ölçüt |
|---|---|
| Leke | Bitişik en az 6 blok, daha önce ayrıntı göstermişken 8 sahnede de düz |
| Bulanık | Sahnelerin hepsinde kontrast var ama keskin kenar yok |
| Kapalı | Bu kamera 20 sn karanlık, aynı anda öbür kamera aydınlık |

**Yanlış uyarıya karşı:** ortalama parlaklık 45’in altındaysa, hız 0,6 m/sn’nin ya da dönüş 20 °/sn’nin üstündeyse kare sayılmaz. Düz duvar ve donmuş görüntü karar verdirmez.

**Sınırı:** ilk açılıştan beri duran leke, o blok hiç ayrıntı göstermediyse leke sayılmaz. Tek kameralı araçta “kapalı” sonucu çıkmaz. Hep hızlı sürülen araçta karar gecikir.

**Yük:** bu Mac’te kare başına ≈ 2 ms; kendi iş parçacığında, 3 saniyede bir. Pi 5’te ölçülmedi. Pillow kurulu değilse özellik kapalı kalır.

## Arıza kodundan çözüme

Tanılama → Arızalar’da bir koda dokununca ilgili parça 3D modelde kırmızı yanar, altında çözüm adımları yazar. Kod → parça → adım tablosu tek dosyadadır: `pi/static/ariza-cozum.json`. Yeni kod eklersen buraya da satır ekle; eksikse `pi/tests/test_ariza_cozum.py` geçmez.

Model `pi/static/ariza-model.bin`, araç modeli değişince yeniden üretilir: `sh tools/ariza_model.sh`. Blender ister, modele yazmaz.

## Benzetimde deneme

`--sim --kir-sahne` ile aç (Pillow ister), konsolda birkaç kez, ≈ 3 sn arayla:

```js
__zifyr.arka.gonder({ type: 'kameraSim', kam: 'on', kir: 'leke', sahne: 7 })   // temiz | leke | bulanik | kapali
```

Testler: `pi/tests/test_kamera_temiz.py`.
