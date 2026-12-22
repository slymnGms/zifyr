# Gerçekçi kareler (Cycles)

Web filmindeki kareyi (kamera, her parçanın yeri, LED renkleri) alıp Blender Cycles ile gerçek malzemelerle çizer.

1. `python3 al.py` tarayıcıdan gelen `sahne.json`, `geo.bin` ve `yol.json` dosyalarını bulunduğu klasöre yazar (yalnız 127.0.0.1:3199).
2. Filmdeki plan tarayıcıdan bu alıcıya gönderilir (`window.__film.seek`, `SHOTS`, `WH`, `cam`).
3. `Blender -b -P sahne.py -- <plan> <genişlik> <örnek> <çıktı.png>`; ışıklar `isik.json` içinde. Kamera yolu için `YOL=yol.json ARA=1-72`.
4. `python3 parla.py <png>...` LED parıltısını ekler.

İşlemciyle çizilir: 22 Aralık 2026'da Blender 5.3 ve M4'te ekran kartı derlemesi 11 dakikada bitmedi. Sahne verisi depoda değildir, filmden yeniden alınır.

> Film sekmesi ve `window.__film` artık 3D sayfada yok. `aktar.js`, `ses.js` ve `logo.py`’nin sözünü ettiği `LOGO` için git geçmişinde `3d.html`’in 23 Aralık 2026 öncesi sürümü gerekir.

## Filmin tamamı

1. 3D sayfanın Film sekmesinde `aktar.js` (`__aktar()`) plan verisini, `ses.js` (`__ses()`) 72 saniyelik ses kaydını `al.py`'ye yollar. Veri `out/film/veri` içinde durur (depoda değil).
2. `VERI=out/film/veri bash film.sh <genişlik> <örnek> <kare klasörü> <çıktı.mp4>` planları (`film.py`), kapanış yazısını (`ad_film.py`, harfler `logo.py`), parıltıyı, yamaları ve sesi birleştirir. Yarıda kesilirse aynı komutla sürer.
3. Işıklar `film_isik.json` içinde: `*` ortak, plan adı o plana özel.
4. `pc/` Windows + NVIDIA için: `CIHAZ=NVIDIA` ekran kartını kullanır. Denenmedi.

`yama/`: karelerin yerine geçen hazır klipler. `kart_0650_0706.mp4` (27. saniye, elektronik kart) Blender karesinden Higgsfield / Seedance 2.6 ile üretildi; üstündeki yollar ve parçalar gerçek kart tasarımı değildir, teknik görselde kullanılmaz.

`use_persistent_data` kapalı kalmalı: açıkken arada bir karede ışık düşüyor.
