# Gerçekçi kareler (Cycles)

Web filmindeki kareyi (kamera, her parçanın yeri, LED renkleri) alıp Blender Cycles ile gerçek malzemelerle çizer.

1. `python3 al.py` tarayıcıdan gelen `sahne.json`, `geo.bin` ve `yol.json` dosyalarını bulunduğu klasöre yazar (yalnız 127.0.0.1:3199).
2. Filmdeki plan tarayıcıdan bu alıcıya gönderilir (`window.__film.seek`, `SHOTS`, `WH`, `cam`).
3. `Blender -b -P sahne.py -- <plan> <genişlik> <örnek> <çıktı.png>`; ışıklar `isik.json` içinde. Kamera yolu için `YOL=yol.json ARA=1-72`.
4. `python3 parla.py <png>...` LED parıltısını ekler.

İşlemciyle çizilir: 22 Aralık 2026'da Blender 5.3 ve M4'te ekran kartı derlemesi 11 dakikada bitmedi. Sahne verisi depoda değildir, filmden yeniden alınır.
