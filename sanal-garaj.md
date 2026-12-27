# Sanal garaj, kaplama stüdyosu, fotoğraf kipi

26 Aralık 2026. **Hiçbir parça alınmadı, hiçbir folyo kesilmedi, hiçbir şey gerçek araçta denenmedi.** Buradaki bütün sayılar hesaptır (tahmin).

Ekran: Zifyr’in sunucusunda `/studyo` (yalnız araç sahibi). Panelde **Bakım → Stüdyo**, iPhone’da **Tanılama → Stüdyo**.

## Sanal garaj

Şasi, lastik, motor, pinyon ve pil seçilir; şimdiki araçla en çok üç seçenek yan yana durur. Hız, dönüş çapı, motor ısısı, sert akım ve süre farkını gösterir. Aracın profiline ve sınırlarına hiçbir şey yazmaz.

| Sonuç | Hesap |
|---|---|
| Hız | kV × pil gerilimi ÷ dişli oranı (48 / pinyon × 43 / 13) × teker çevresi, %15 yük kaybı. 13 diş 34, 18 diş 47 km/sa yüksüz: [`alisveris-listesi.md`](alisveris-listesi.md) ile aynı |
| Dönüş çapı | Gövdenin ön dış köşesinin çizdiği çember; direksiyon 24° |
| Motor ısısı | Aynı itişte (yarıçap ÷ dişli oranı)² ile büyür; bugünkü değer [`havalandirma.md`](havalandirma.md) hesabından |
| Sert akım | Motor akımı + kartlar 7,7 A. 30 A’i aşarsa uyarır |
| Süre | Havalandırma hesabının seyir gücüyle, %5 dip kalır |

**Bilinmeyen uydurulmaz.** Remo’nun 3650 motorunun devri (kV) hiçbir belgede yok: o seçimde hız, ısı ve süre “bilinmiyor” yazar. Lastiklerin tutunma farkı ve şasilerin ağırlık farkı da bilinmez, hesap hepsini aynı sayar (5,5 kg). Seçenekler ve kaynakları `pi/sanal_garaj.json` içindedir.

İkizde yan yana sürmek (penceresiz, bir saniyeden kısa):

```bash
python3 simulasyon/garaj_dene.py pinyon=18 sasi=remo-8085,pil=3s-5400
```

Seçilen parçalarla telefondan sürmek: `calistir.py --garaj pinyon=18`. Araç yazılımı değişmez, 8 m/sn sanmayı sürdürür; dünyadaki araç değişir.

## Kaplama stüdyosu

Zemin (mat siyah, koyu gri ya da yok) ve en çok beş desen: üç eğik çizgi, boyuna şerit, alt kuşak, ZIFYR yazısı, numara. Desen 3B aracın üstünde görünür; aynı tasarım panellerin **1:1 kesim şablonu** olur (PDF ya da sayfa başına bir SVG).

- **Ağızlar kapanmaz.** 12 park sensörü, iki kamera, burun penceresi, bütün ışık çizgileri, hava ağızları ve STOP düğmesi panellerden önce çıkarılır, kenarlarına 2,5 mm pay kalır. Desen yalnız kalan yüzeyin üstünden kesilir. `tests/test_kaplama.py` en dolu tasarımı her ağızdan ışın geçirerek ayrıca sınar.
- **Kırmızı** yalnız bir desende kullanılır ve STOP düğmesine yaklaşmaz: düğme aracın tek kırmızı düğmesi olarak kalır. Başka marka ya da motif yok, yazı yalnız ZIFYR’dir.
- **Panel aralığı:** her panelin kenarında 1,5 mm boşluk var. Hafif bombeli yüzler düz açılırken kenarlar en çok 1,1 mm değişir. Köşeler ayrı parçadır.
- **Basım:** A4, %100 ölçek. Her sayfada yatay ve dikey 100 mm’lik çizgi var; ikisini cetvelle ölç, 100 mm değilse kesme. A4’e sığmayan yüz 4 mm bindirmeli iki parçadır.
- Metalik folyo kullanma: anten ve GPS gövdenin altındadır.
- Şablon Zifyr’in kendi gövdesi içindir, hazır araçlara uymaz.

Komutla örnek: `python3 pi/kaplama.py --cikti ornek`. Gövde modeli değişince paneller yeniden açılır: `/usr/bin/python3 -B tools/kaplama_panel.py`.

## Fotoğraf kipi

**Yalnız benzetimde ve yalnız Unity dünyasında vardır**; gerçek aracın sunucusunda bu yol açılmaz. Açı, yükseklik, uzaklık, mercek (18–200 mm, 35 mm filme göre), pozlama, günün saati ve hava seçilir; 4K, dik ya da kare PNG `simulasyon/fotolar/` klasörüne yazılır. Unity penceresinde **K** tuşu o an görünen kareyi 4K çeker.

```bash
python3 simulasyon/calistir.py --unity --alan otopark
```

## Kalanlar

- Stüdyo sayfası hiçbir tarayıcıda, telefonda açılmadı: 3B görünüm ve yerleşim gözle denetlenmedi.
- Pencerede **K** tuşu denenmedi; stüdyodan istenen kare Unity’de çekilip bakıldı.
- Alan derinliği (bulanık arka plan) yok.
- Kaplama Unity’deki araçta görünmez, yalnız stüdyo ekranındaki 3B modelde görünür.
- Basılı şablonun içi yalnız Türkçedir.
- Şablon gerçek gövdeye tutulmadı. İlk iş: tek bir düz paneli (hava freni paneli) kâğıda bas, kes, panele koy.
