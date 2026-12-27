# FPV: aracın gözünden sürüş

Durum: araştırma, 27 Aralık 2026. FPV ekranı yazılmadı, hiçbir gecikme gerçek araçta ölçülmedi. (T) tahmin demektir.

**Karar:** önce bugünkü ön kamera ve telefon. Ayrı FPV takımı, gecikme yetmezse. Yan aynalar telefon yolunda aynı ekranda kalır.

| | Bugünkü kamera + telefon | Ayrı FPV takımı |
|---|---|---|
| Alınacak | elde: hiçbir şey. Başlıkta: telefon gözlüğü ve oyun kolu | kamera, verici, anten, gözlük |
| Bağlantı | değişmez | kendi regülatörü ve sigortası; Pi’ye bağlanmaz |
| Gecikme | 55–140 ms (T) | analog [10–20 ms](https://oscarliang.com/fpv-system/), DJI O4 ve N3 gözlükle [24 ms](https://www.dji.com/ae/o4-air-unit/specs) |
| Para | 0; başlıkla ≈ 750–950 TL, kol hariç | en az ≈ 5.660 TL (analog), DJI ≈ 17.400 TL; kargo ve gümrük hariç |
| Yan aynalar | aynı ekranda | gözlükte yok, yalnız telefonda |

## Sırası

1. Ön kamera takılınca uçtan uca gecikme ağır çekimle ölçülür. Ortanca 100 ms altı iyi, 150 ms’ye kadar olur, üstünde FPV yapılmaz.
2. Görüntü donarsa gazı kesen kural yazılır. **Bugün yok:** bağlantı kopunca gaz kesilir, yalnız görüntü gecikirse kesilmez.
3. Önce telefon elde, kamera tam ekran sürülür.
4. Beğenilirse aynı görüntüyü iki göze veren başlık ekranı eklenir. Tek kamera derinlik vermez; baş çevirmek yalnız görüntünün içinde kaydırır.
5. 150 ms aşılırsa ayrı FPV takımı. H.264’e geçmek tek başına kurtarmayabilir: Pi 5’te donanım kodlayıcı yok, gecikmenin çoğu kameradan gelir.

## Güvenlik

- Başlıkla yalnız kapalı alanda, düşük hızda, STOP’u elinde tutan bir gözcüyle.
- Ayrı takımda araç gözlükteki görüntünün gittiğini bilemez; tek önlem gözcüdür.
- 5,8 GHz vericide Türkiye sınırı 25 mW e.i.r.p. görünüyor; resmî belge satır satır doğrulanamadı. Almadan önce BTK’dan bakılacak.
