# Videoyu bilgisayarda düzeltme

> **Durum (25 Aralık 2026):** yalnız yapay sarsıntıyla çizilmiş videoda denendi. **Gerçek araç videosuyla ve gerçek yüzle hiç denenmedi.**

Titrek sürüş videosunu aracın hareket sensörüyle düzeltir, istenen yeri ya da yüz sandığı yerleri kapatır. OpenCV ister:

```bash
python3 -m pip install opencv-python
```

## Titremeyi al
1. Panelde **Çekimler → sürüş videosu**: videoyu indir, **Hareket kaydı** düğmesiyle `.olcum` dosyasını indir. İkisi aynı klasörde ve aynı adda dursun. USB bellekte `zifyr-video` klasöründe zaten yan yanadırlar.
2. Çalıştır, yanına `…-duzgun.mp4` yazılır:

```bash
python3 video_duzelt.py zifyr-000001-video.mp4
```

- Kare anı ile sensör anı arasındaki kaymayı (en çok 0,15 sn) ve sensörün takılış yönünü videonun kendisinden bulur. Ayar istemez.
- Hareket kaydı görüntüyle uyuşmazsa ya da titreme en az %10 azalmazsa **video yazmaz**, nedenini söyler.
- Görüntü %12 büyütülür, kenarlar biraz kesilir. Yarım saniyeden yavaş dönüş sürüşün kendisidir, dokunulmaz.
- Düzeltemedikleri: karenin satır satır okunmasından gelen jöle görüntü, mercek eğriliği, zıplarken yükselip alçalma.
- Kameranın görüş açısı 92° sayılır. Araçta ölçünce `--gorus` ile ver.

## Yer ya da yüz kapat
```bash
python3 video_duzelt.py zifyr-000001-video.mp4 --kapat 60,20,25,30@3-8
```

Sayılar yüzdedir: soldan, üstten, en, boy. `@3-8` yalnız 3. ile 8. saniye arasını kapatır, yazılmazsa bütün videoyu. `--kapat` yinelenebilir. Titremeye dokunmadan kapatmak için `--yalniz-kapat` ekle.

`--yuz` ve `--plaka` OpenCV ile gelen eski tanıyıcıları kullanır, bir şey indirmez. **Kaçırabilir:** yandan, uzaktan, karanlıkta ya da maskeli yüzü görmeyebilir; plaka tanıyıcı Rus plakasıyla eğitilmiştir. Paylaşmadan önce videoyu baştan sona izle, kalan yeri `--kapat` ile kapat.

Daha iyi yüz tanıma için küçük bir model dosyası gerekir (örneğin OpenCV’nin YuNet modeli, `cv2.FaceDetectorYN`). İndirilmedi; dosya konursa `Bulucu` sınıfına bir seçenek olarak eklenir.

Test: [`pi/tests/test_video_duzelt.py`](../pi/tests/test_video_duzelt.py)
