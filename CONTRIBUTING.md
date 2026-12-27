# Katkı

Zifyr henüz kâğıt ve ekran üstünde: araç yapılmadı. Her türlü yardıma ve desteğe açığım; fikir ve eleştiri için de konu açabilirsiniz. En çok işe yarayan katkılar:

- **Elektrik incelemesi:** `elektrik/` altındaki güç, sigorta ve şarj tasarımına ikinci göz.
- **Kart yazılımı denemesi:** `pi/bolge/` yazılımını gerçek bir ESP32-S3’te derleyip çalıştırmak.
- **Baskı denemesi:** bir gövde parçasını basıp ölçüleri karşılaştırmak.
- **Metin düzeltmesi:** anlaşılmayan montaj adımı, yazım hatası.

Büyük bir değişiklikten önce konu açın. Göndermeden önce şu üçü geçmeli (testler için `pip install aiohttp pyserial numpy opencv-contrib-python`):

```bash
(cd pi && python3 -m unittest discover -s tests -t .)
```

```bash
python3 elektrik/denetim.py
```

```bash
python3 elektrik/test_denetim.py
```

`montaj.html` ve `assets/montaj.json` elle düzenlenmez, `tools/montaj_kilavuz.py` üretir.
