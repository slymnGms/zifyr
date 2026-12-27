# Basma tepkisi ve basılı tutma

Bütün sayfalar aynı dosyayı kullanır: `pi/static/basma.js`. Yeni sayfa bunu `<head>` içinde, `dil.js`’in altında yükler. Düğmeye ayrıca bir şey yazılmaz.

## Ne olur
- **Basınca:** düğme 80 ms’de aydınlanır ve içeri girer. Zeminsiz küçük düğmede simge %84’e iner, dokunma alanı küçülmez. Büyük düğme kenardan birkaç piksel çekilir.
- **Bırakınca:** yaylanarak döner (300 ms). Çok kısa dokunuşta bile en az 110 ms görünür.
- **Vazgeçince:** parmak 28 px dışarı kayarsa ya da sayfa kaymaya başlarsa tepki söner.
- **Az hareket ayarında:** yalnız aydınlanma kalır.
- Kapalı düğme (`disabled`, `aria-disabled`) tepki vermez. Klavyede Enter ve boşluk aynı tepkiyi verir.

## Basılı tutma
`data-basili="800" data-basili-soz="Kapatmak için basılı tut"`: süre dolunca düğmeye `tutuldu` olayı gelir (şablonda `onTutuldu`). Parmağın üstünde yazı ve dolan çubuk çıkar; erken bırakınca çubuk boşalır, yazı biraz daha kalır. Bitince destekleyen telefon kısa titrer (iPhone’da tarayıcı titreşimi yoktur). Ekran okuyucunun tıklaması işi doğrudan yapar, çünkü o basılı tutamaz.

**Yalnız geri dönüşü zor iş için kullanılır; durdurmak için hiç kullanılmaz.** STOP her sayfada parmak değdiği an çalışır (`pointerdown`), animasyon beklemez. Ayrıntılı panelde Kilit de öyledir; Durdur motoru ilk dokunuşta kilitler, aracı basılı tutunca kapatır. Bunu `tests/test_stop.py` denetler; yeni bir basılı tutma düğmesi oradaki listeye yazılır.

Kullanan yerler: Araç sayfasındaki kapat, ayrıntılı panelde Durdur. START ile Takip ve Çizgi onayının kendi dolan göstergesi vardır.

## Özel durumlar
- `data-basma="yok"`: pedal, STOP ve START. Kendi tepkileri var.
- `data-basma="sekil"`: zemini çizim olan düğme (Sür). Kutu değil çizim aydınlanır.
