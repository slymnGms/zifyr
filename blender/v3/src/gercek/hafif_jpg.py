#!/usr/bin/env python3
"""hafif_jpg.py - doku/hafif/*.jpg icindeki ust veriyi siler ve dosyayi sikilastirir. tools/web_model.sh her kosuda cagirir.
Blender cizdigi JPEG'e dosyanin tam yolunu yazar; gorsel GLB'ye oldugu gibi gomuldugu icin yol siteye cikardi.
Yalniz ust verisi olan dosyaya dokunur: ikinci kosu bir sey degistirmez. Pillow ister.
"""
from io import BytesIO
from pathlib import Path
from PIL import Image

for p in sorted((Path(__file__).resolve().parents[2] / 'doku' / 'hafif').glob('*.jpg')):
    im = Image.open(p)
    if not (im.info.get('comment') or im.info.get('exif') or im.info.get('xmp')):
        continue
    b = BytesIO()
    im.info = {}
    im.save(b, 'JPEG', quality='keep', optimize=True, progressive=True, exif=b'', comment=b'')
    print('HAFIF %s %d -> %d bayt' % (p.name, p.stat().st_size, b.tell()))
    p.write_bytes(b.getvalue())
