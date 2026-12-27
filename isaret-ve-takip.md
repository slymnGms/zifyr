# İşaret tanıma, tur sayacı, “beni takip et” ve çizgi takibi

Araç henüz yapılmadı. Buradaki sonuçların hepsi benzetimden ve bilgisayarda üretilmiş görüntülerden gelir; gerçek kamera, motor ve Raspberry Pi 5 ile ölçülmedi.

## Kısaca

| İşaret | Sayfa | Nereye |
|---|---|---|
| 1 | [`takip-1.pdf`](isaretler/takip-1.pdf) | Takip edilen kişinin arkasına, ortası yerden 30–35 cm |
| 10 | [`baslangic-10.pdf`](isaretler/baslangic-10.pdf) | Başlangıç levhası, pist kenarında dik, yüzü gelen araca |
| 11 | [`baslangic-ters-11.pdf`](isaretler/baslangic-ters-11.pdf) | Aynı levhanın arka yüzü: yanlış yönden gelen bunu görür |
| 12 | [`zemin-12.pdf`](isaretler/zemin-12.pdf) | Yere yapıştırılan başlangıç işareti (dik levha konamıyorsa) |
| 90–97 | `kart-90.pdf` … `kart-97.pdf` | Komut kartları: yolun kenarına dik ([egitim.md](egitim.md)) |

Sayfaları A4’e **%100 ölçekle** bas (“sayfaya sığdır” kapalı) ve siyah karenin kenarını cetvelle ölç: 160 mm olmalı. Mat kâğıt kullan, beyaz kenarı kesme, düz bir levhaya yapıştır. SVG kopyaları aynı klasörde; yeniden üretmek için `python3 pi/tools/isaret_bas.py`.

## Kütüphane

**OpenCV `cv2.aruco`, AprilTag 36h11 ailesi.** Apache 2.0 lisanslı, Raspberry Pi OS deposunda hazır (`sudo apt install python3-opencv`; `install.sh` listesine eklendi), derleme istemez. Bookworm 4.6, Trixie 4.10 verir. Kod iki sürümün farklı arayüzünü de tanır, ama burada yalnız 4.13 denendi; **4.6 yolu denenmedi**.

Yedek seçenek `python3-apriltag` (BSD-2, o da depoda). Tanıma hızı bu Mac’te kare başına 2–7 ms; Pi 5’te ölçülmedi.

## Kaç metreden okunur

Görüntüdeki kenar = odak × işaret kenarı ÷ uzaklık. OV4689’un 640 × 480 görüntüsü için odak 471 piksel **varsayıldı** (68° × 54° görüş).

| Uzaklık | 16 cm işaret | Net görüntü: okunma / uzaklık hatası | Hafif bulanık (σ 1,3 px) |
|---|---|---|---|
| 1,0 m | 75 px | %100 / 0,4 cm | %100 / 0,7 cm |
| 1,5 m (takip) | 50 px | %100 / 1,0 cm | %100 / 2,1 cm |
| 2,0 m | 38 px | %100 / 2,5 cm | %100 / 4,4 cm |
| 3,0 m | 25 px | %100 / 4,7 cm | %100 / 11,8 cm |
| 3,5 m | 22 px | %100 / 7,9 cm | %16 |
| 4,5 m | 17 px | %100 / 19 cm | %0 |
| 5,0 m | 15 px | %68 | %0 |

Kural: net görüntüde kenar en az 17 piksel, güvenli kullanımda 25 piksel. Yani **güvenilir menzil ≈ işaret kenarı × 19**: 16 cm → 3 m, 10 cm → 1,9 m, 25 cm → 4,7 m.

1,5 m’de öteki koşullar:

- **Açı:** 65°’ye kadar %100, 75°’de %68.
- **Hareket bulanıklığı:** 9 piksele kadar %100, 12 pikselde hiç okunmaz.
- **Işık:** normalin 0,15 katından 2,5 katına kadar %100, 0,1 katında %84, 0,05 katında hiç.
- **Kapanma:** tek kareciklik leke sorun değil; yarısı kapanan işaret okunmaz.
- **Yanlış okuma:** 300 rastgele desende sıfır.
- **Zemin işareti:** kamera yalnız 5,2 cm yüksekte olduğu için burnun 25–40 cm önünde okunur. Hızlı geçişte tek kareye bile girmeyebilir, bu yüzden dik levha önerilir.

## Tur sayacı

Levha pistin 50–60 cm yanında durur ya da kapının üstüne asılır (34–52 cm yüksekte denendi, yapay kamerayla) ve araç çizgiye gelmeden görüşten çıkar. Bu yüzden “gördüm” anı değil, burnun çizgiyi kestiği an hesaplanır: karelerdeki uzaklıklar tekerleğin ölçtüğü yola oturtulur, uzaklığın sıfırlandığı an karelerin arasından okunur.

- 3 metreden ya da 2 saniyeden kısa “tur” aynı geçiş sayılır.
- 11 numarayı gören ya da çizgiyi geri geri kesen araç tur kazanmaz, telefonda “ters yön” yazar.
- Benzetimde tur süresi hatası: 3 m/sn ve üstünde ≈ 26 ms. Yürüme hızında daha büyük: 1,2 m/sn’lik ekran denemesinde turlar beklenenden en çok 72 ms saptı.

**Kayıt:** `~/.config/zifyr/turlar/` içinde oturum başına bir JSONL dosyası. Satırlar yalnız eklenir.

```json
{"v": 1, "olay": "gecis", "id": "3e10…", "arac": "zifyr-0c8e36ac", "oturum": "eee1…", "sira": 1, "isaret": 10,
 "yon": "dogru", "geri_vites": false, "zaman": "2026-12-23T19:54:47.769Z", "mono_ms": 95763, "belirsizlik_ms": 68}
{"v": 1, "olay": "tur", "arac": "zifyr-0c8e36ac", "oturum": "eee1…", "tur": 1, "sure_ms": 11729, "zaman": "…", "gecis": 2}
```

İleride ortak bir merkez kurulursa `gecis` satırları yeter: araç kimliği rastgele üretilir, her geçişin kendi `id`’si vardır (iki kez gönderilse de bir kez sayılır). Turlar aynı aracın saatiyle ölçülür; araçları birbirine göre sıralamak için saatlerin eşlenmesi gerekir. Merkez yazılmadı.

## Beni takip et

> **Trafikte ve kalabalıkta kullanma.** Boş bir alanda aç; telefon elinde, ekranı açık olsun.

Varsayılan **kapalı**. Kamera ekranı → Takip → düğmeyi 1,2 saniye basılı tut. Süreyi telefon da araç da tutar.

- Burundan işarete 1,5 m aralık, en çok 1,2 m/sn (4,3 km/sa). Gaz isteği Hız 1 sınırını (0,15) hiçbir modda aşmaz. Geri gitmez.
- Pedala ya da kola dokunan her sürücü o anda devralır. STOP ve Kapat eskisi gibi, ayrı ayrı çalışır.
- İşaret 0,3 sn görünmezse yumuşakça yavaşlar; 2 sn içinde dönmezse kip kapanır ve kendiliğinden açılmaz.
- Telefon bağlantısı kesilir ya da ekran kapanırsa yumuşakça durur.
- Çıkışı yalnız bir istektir: kilit, park sensörleri, asistan ve hız sınırı ondan sonra uygulanır.
- Kamera, OpenCV, ön park sensörleri, tekerlek hız sensörü ya da asistan yoksa açılmaz ve nedenini yazar.
- İlk deneme kipinde ya da aracın hızı ve freni ölçülmeden de açılmaz.

**Sınırı:** kişi keskin (90°) köşe dönerse işaret görüşten çıkar ve araç durur. Kişinin geçtiği yolu değil, işaretin yönünü izler; köşeyi içten alabilir.

## Çizgi takibi

> **Trafikte ve kalabalıkta kullanma.** Güvenlik kuralları “beni takip et” ile aynıdır: varsayılan kapalı, 1,2 sn basılı onay, telefon nabzı, park sensörleri, asistan ve STOP her zaman üstün, sürücü dokununca devralır. İki kip aynı anda açılamaz.

**Pist:** açık renk, mat zemine 25 mm **mat siyah** bant. Koyu zeminde beyaz bant için `"renk": "acik"`. Aracı bandın üstüne, bant yönünde koy; sonra Kamera ekranı → Çizgi → düğmeyi basılı tut.

**Hız:** düz yolda 0,5 m/sn (1,8 km/sa), virajda azalır. Ayarla en çok 0,8 m/sn olur.

### Kör bölge

Kamera yerden 5,2 cm yüksekte ve 5,3° aşağı bakar. Görüntünün alt kenarı 32,3° aşağıyı gösterir: 5,2 ÷ tan 32,3° = kameradan 8,2 cm, yani **burnun ilk 6,9 cm’si hiç görünmez**.

| Burnun önü | Görünen yarı genişlik | 25 mm bant | Bir satırın boyu |
|---|---|---|---|
| 7 cm | 6 cm | 134 px | 0,03 cm |
| 17 cm (bakış noktası) | 13 cm | 63 px | 0,14 cm |
| 30 cm | 22 cm | 37 px | 0,4 cm |
| 60 cm (kullanılan sınır) | 42 cm | 19 px | 1,6 cm |

Kör bölgedeki bant, az önce görülen noktalar aracın hareketiyle geri taşınarak hatırlanır.

### Viraj sınırı

Direksiyon tam kırıkken arka aksın döndüğü yarıçap 0,33 ÷ tan 24° = 0,74 m. Ama bant görüşten çıkmamalı ve direksiyonda pay kalmalı:

| Viraj yarıçapı | En büyük sapma | Direksiyon |
|---|---|---|
| 1,5 m | 0,2 cm | %57 |
| **1,2 m (önerilen en dar)** | 0,3 cm | %74 |
| 1,0 m (sınır) | 0,4 cm | %96 |
| 0,95 m ve altı | 6–7 cm | %100, güvenilmez |

Keskin (90°) köşe izlenmez: araç köşeye gelmeden durur.

### Zor durumlar

- **Kesişme:** 30° ve daha geniş açılarda düz devam eder. İki kolu da düze yakın çatalda hangisini seçeceği garanti değil; çatal yapma.
- **Kopma:** 18 cm’ye kadar boşluk atlanabilir (10 cm denendi). 25 cm boşluk “çizgi bitti” sayılır.
- **Gölge:** yolu kesen, kenarı bandın üstünden geçen ve yanında uzanan gölge denendi, bant izlendi. Tek başına gölge ve karo derzi çizgi sayılmadı.
- **Parlama:** orta parlama etkilemez. Çok güçlü parlama bandı örter; araç bunu kopma sayar ve gerekirse durur, başka yöne sapmaz.
- **Kamera eğimi 1,5° yanlışsa:** 1,5 m yarıçaplı viraj yine izlendi.

### Durma (0,5 m/sn’den, benzetim)

| Durum | Yol |
|---|---|
| Bant birden kaybolur | 41 cm |
| Telefon susar | 51 cm |
| STOP (fren çalışıyorsa) | 7 cm |
| Bandın sonu | Burun, bandın bitimine 6 cm kala durur |

2 saniye içinde bant geri gelmezse kip kapanır ve kendiliğinden açılmaz.

## Sürüş döngüsü

Tanıma ayrı bir süreçte çalışır, yalnız ilgili ekran, tur oturumu ya da kiplerden biri açıkken. Bir kareye 0,4 saniyede yanıt gelmezse süreç öldürülüp yeniden açılır. Sürüş döngüsü beklemez, son sonucu okur; kayıt da ayrı iş parçacığında yazılır.

## Deneme

```bash
cd pi && python3 -m unittest tests.test_isaret tests.test_tur tests.test_takip tests.test_cizgi
```

```bash
cd pi && python3 -m tests.test_isaret
```

İkincisi işaret tablosunu yeniden ölçer; viraj tablosu için `tests.test_cizgi` yaz. Telefonda görmek için `python3 pi/zifyr.py --sim --port 8141 --isaret-sahne takip` (ya da `tur`, `cizgi`).

| | | | |
|---|---|---|---|
| ![Takip onayı](isaretler/ekran/1-takip-onay.jpg) | ![Takip sürüyor](isaretler/ekran/2-takip-suruyor.jpg) | ![İşaret kayboldu](isaretler/ekran/3-isaret-kayip.jpg) | ![Kamera yok](isaretler/ekran/4-kamera-yok.jpg) |
| ![Tur çubuğu](isaretler/ekran/5-tur-cubugu.jpg) | ![Tur listesi](isaretler/ekran/6-tur-listesi.jpg) | ![Önceki oturumlar](isaretler/ekran/7-tur-gecmisi.jpg) | ![Yatay ekran](isaretler/ekran/8-takip-yatay.jpg) |
| ![Çizgi takibi onayı](isaretler/ekran/9-cizgi-onay.jpg) | ![Çizgi izleniyor](isaretler/ekran/10-cizgi-suruyor.jpg) | ![Çizgi, yatay](isaretler/ekran/11-cizgi-yatay.jpg) | |

## Araç yapılınca ayarlanacaklar

Varsayılanlar `isaret.py`, `tur.py`, `takip.py` ve `cizgi.py` içinde. Değiştirmek için `config.json`’a `"isaret"` bölümü eklenir, örneğin `{"isaret": {"kamera": {"fx": 480, "fy": 480}, "takip": {"mesafe_m": 1.8}}}`.

1. **Odak (`fx`, `fy`):** işareti tam 1 m öne koy, fotoğraf çek, `python3 pi/isaret.py --odak 1.00 foto.jpg`. Yanlışsa bütün uzaklıklar aynı oranda kayar.
2. **Kamera gecikmesi ve pozlama:** `gecikme_s` 0,08 varsayıldı. Bulanıklık 9 pikseli geçmesin diye pozlama kısa tutulmalı.
3. **Kamera yüksekliği ve eğimi:** 5,2 cm ve 5,3° 3D modelden alındı. Çizgi takibi bu ikisine en duyarlı kip; kaputun ya da ön dudağın görüşün altını kapatmadığına da bak.
4. **Füme cam:** ışık kaybı ve parlama yalnız kabaca denendi.
5. **ESC:** aracın kalkabildiği en küçük gaz ve yavaş hızda frenin geri vitese geçip geçmediği.
6. **Tekerlek hız sensörü:** yol ölçeği. Tur sayacı bunu kendisi öğrenir, takip öğrenmez.
7. **Çok yavaş sürüş:** çizgi takibi yaklaşık %6 gazla gider. ESC bu kadar az gazda motoru titretiyorsa hızı artırmak gerekir.
8. **Gerçek bant ve zemin:** bandın parlaklığı, zeminin deseni.
9. **Pi 5 hızı:** tanıma süresi ve sürüş döngüsünün 50 Hz’i koruduğu.

İki kipin de ilk denemesini tekerlekler havadayken, ikincisini boş alanda, STOP elinin altındayken yap.
