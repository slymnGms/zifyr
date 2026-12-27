#!/usr/bin/env python3
"""İlk program: önü açıkken yavaşça ilerle, engele 60 cm kala dur, ön ışığı uzaklığa göre boya."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from zifyr import Arac, ZifyrHatasi                           # noqa: E402

try:
    with Arac() as arac:
        print(f"Bağlandı: {arac.bilgi['ad']}, pil %{arac.pil}, programın hız sınırı {arac.bilgi['tavan_mps']} m/sn")
        arac.isik(on="#30ff60")
        while arac.on is None or arac.on > 0.60:
            arac.sur(0.4)
        arac.dur()
        arac.isik(on=("#ffb000", "nefes"))
        print("Durdum. Önümdeki engel:", arac.on, "m")
        arac.bekle(2)
except ZifyrHatasi as h:
    sys.exit(str(h))
