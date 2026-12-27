#!/usr/bin/env python3
"""Yaklaşık bir kare çizer: düz git, 90 derece dön, dört kez. En az 6 × 6 m boş düz yer ister."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from zifyr import Arac, ZifyrHatasi                           # noqa: E402

try:
    with Arac() as arac:
        for kenar in range(4):
            yol = arac.yol
            while arac.yol - yol < 1.5:
                arac.sur(0.4)
            yon = arac.yon
            while arac.yon - yon < 85:                        # dönüş gaz kesilince biraz sürer
                arac.sur(0.3, 1.0)
            print("köşe", kenar + 1)
        arac.dur()
except ZifyrHatasi as h:
    sys.exit(str(h))
