# Viraj farı, karşılama ışığı, gösterge, çarpma kontrolü ve hayat defteri

Beş özellik. Hepsi **benzetimde** denendi, araç henüz kurulmadı. Aşağıdaki eşikler (T) tahmindir. Hiçbiri bir güvenlik sınırını gevşetmez ve internete çıkmaz.

## 1. Viraj farı

Direksiyonun döndüğü yandaki V kolu ve solungaç beyaz parlar.

- Direksiyon %8’i geçince başlar, %35’te tam parlar (T); parlaklık en az 0,25 saniyede değişir, titreyen direksiyonda ışık titremez.
- Işığı yalnız parlatır. Sinyalin yandığı dış uca, fren, dörtlü, engel ve arıza ışığına dokunmaz.
- Kapatmak için: **Işıklar → Viraj farı** (panel) ya da **Daha fazla → Ayarlar** (iPhone).

## 2. Karşılama ve uğurlama ışığı

Telefon bağlanınca ışık burundan arkaya doğru uyanır ve 1,6 saniyede söner. Araç kapatılınca ön bant, yan çizgi ve arka bant 1,5 saniye yanık kalır, 2,5 saniyede söner.

- Son telefon ayrılalı 10 dakika geçmediyse karşılama yinelenmez (`konfor.selam.bekleme_s`).
- Sürüşte, park modunda, serviste ve uyarı varken çıkmaz. Burun altındaki uyarı ışığı dalgaya hiç katılmaz.
- **Uğurlama kapanmayı geciktirmez.** Kapanma sırası onu beklemez; güç daha önce kesilirse ışık yarıda söner.
- İkisi tek anahtardır: **Daha fazla → Ayarlar**.

## 3. Gösterge görünümleri

Seçim o telefonda saklanır: panelde **Ekran ve ses → Gösterge**, iPhone’da **Daha fazla → Ayarlar → Gösterge**.

| Görünüm | Ne gösterir |
|---|---|
| Sakin | İnce hız, kırık çizgi, vites. Varsayılan |
| Yarış | Kalın hız, 24 dilimli çubuk, en iyi tur ve fark. Tur sayacı kapalıyken bu sürüşün en yüksek hızı |
| Gece | Kısık hız, çubuk yok, araç karartılır. Panelin sürüş ekranı açık temada da koyu kalır |
| Neon | Yalnız kamera ekranını değiştirir, gösterge ve park ekranı Sakin’deki gibidir. Yolun kenarları ışık çizgisidir, çevresinden ince ışık çerçeveleri akar; sensör bir engel ölçünce yol orada kesilir, kilitliyken kırmızıdır. Köşedeki araç simgesi net hatlıdır. Benzetimde kamera yoksa ve iPhone’un demosunda yerine çizilmiş tünel ve üç aynası gelir; gerçek araçta gelmez |

**STOP, kumandalar, uyarı şeritleri, pil ve sensör çizimi dördünde de aynı yerdedir.** `pi/tests/test_gosterge.py` bunu panelde denetler. Renkler `pi/panel/renk.py` tablosundandır. Neon yalnız çizer: kamera görüntüsünü örtmez ve bozmaz, araca komut göndermez (panelde `surus-neon.js`, iPhone’da `Neon.swift`; eşliği `simulasyon/tests/test_neon.py`). Dönüş sinyali ve dörtlü her görünümde araç çizimlerinin köşelerinde amber yanar. Zifyr Yarış uygulaması kendi şeritlerini çizdiği için her zaman Sakin’i kullanır.

## 4. Çarpma sonrası kontrol

Araç çarpınca motor kilitlenir ve dörtlüler yanar. Üç adım temiz çıkmadan sürüş açılmaz. Şeritteki **Kontrol et** düğmesi sayfayı açar; sayfa **Bakım → Sınama**’da ya da iPhone’da **Tanılama**’da da durur.

1. **Direksiyon.** Motor çalışmadan sağa, sola ve ortaya döner. Tekerlerin takılmadan döndüğünü sen onaylarsın. Yalnız duran, açık ve STOP’a basılmamış araçta başlar.
2. **Tekerler.** Aracı elinle 30 cm itersin; teker sensörü en az 20 cm saymalıdır (T). Tekerlerin sürtmediğini sen onaylarsın.
3. **Sensörler.** Araç dururken park, hareket ve teker sensörleri iki saniye dinlenir.

- Kilit telefon, kol, misafir, yarış ve kendi giden kipler için aynıdır. STOP, fren, ışıklar ve kamera çalışır.
- Aracı kapatıp açmak kilidi kaldırmaz. İkinci bir çarpma adımları baştan başlatır.
- Kilit açılınca araç hemen yürümez, önce gaz bırakılmalıdır.
- Çarpmadan önce de ölçmeyen sensör listede öyle yazar, adımı düşürmez. Onun kendi sınırları sürer.
- Sorunlu çıkan adım onarılıp yeniden denenir ve kayda “onarıldı” diye geçer.
- Unutulan aracın kendini kapatması kilitliyken de çalışır.

**Kontrol gövde çatlağını, gevşek vidayı ve pil hasarını ölçemez.** Pile gözle bak; şişme ya da ezik varsa kullanma. Kayıt araçta, `carpma_kontrol.json` içindedir (son 60 çarpma).

## 5. Hayat defteri

Toplam yol ve süre, ilkler, en yüksek hız, en iyi tur, çarpma ve onarımlar ile her ay için tek kart. Yeri: **Bakım → Sınama → Hayat defteri** (panel), **Tanılama → Hayat defteri** (iPhone). Yalnız araç sahibi görür.

- Yeni ölçüm yapmaz: kullanım sayacını, sürüş özetini, tur sayacını, bakım defterini ve çarpma kaydını okur.
- 10 metreden kısa hareket sürüş sayılmaz. Tahmin edilen hız rekor olmaz.
- Ay bitince kart hazır olur ve panel bunu bir kez söyler. Son 60 ay saklanır.
- Aracın saati ayarlı değilken geçen yol toplama yazılır. Saat öğrenilmeden araç kapanırsa o yol hiçbir aya girmez.
- Defter yalnız araçta durur, konum ve isim içermez.
- **Defteri sil** ilkleri, en iyi turu ve ay kartlarını siler, geri alınamaz. Yol sayacı, bakım defteri ve çarpma kayıtları kalır.

## Gerçek araçta denenecekler

- Viraj farının ve karşılama dalgasının gerçek şeritte görünüşü; uğurlamanın güç kesilmeden bitip bitmediği.
- Çarpma eşiği (hız değişimi, `pi/olaylar.py`): kasisten ya da rampadan inişte yanlış kilitliyor mu?
- Direksiyon adımındaki dönüş payı (%40), 20 cm itme sınırı ve sensör dinleme süresi.
- Ay kartının uzun kullanımda doğruluğu.
