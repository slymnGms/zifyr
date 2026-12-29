"""İşaretle sürüş: Pi'nin telemetrisini iPhone (Ileti.swift → Otonom) çözüyor mu, iPhone'un istekleri araçta var mı. Araç yanı: test_otonom.py. OpenCV (cv2) ister."""
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.otonom_ortak import ParkTaban, S

PI = Path(__file__).resolve().parents[1]
SIM = PI.parent / "simulasyon"
IOS = SIM / "uygulama/ios/Zifyr"
PARCA = ("Ozellik.swift", "Tani.swift", "Ileti.swift", "AynaKurali.swift", "YarisGunuVerisi.swift", "Hesap.swift", "Yol.swift")


@unittest.skipUnless(shutil.which("swiftc"), "swiftc yok")
class Ileti(ParkTaban):
    def test_telemetri_cozulur(self):
        satir, o = [], {}

        def al(ad, d):
            o[ad] = d.o.telemetri()["otonom"]
            satir.append(ad + "\t" + json.dumps(o[ad], ensure_ascii=False))
        d = self.garaj(uzak=1.2)
        for ne in ("gorus", "kamera"):
            d.bak = ne
            d.sur(0.3)
            al(ne, d)
        d = self.yanasan()
        al("yanasiyor", d)
        d.tut = False
        d.sur(1.0)
        al("birakti", d)
        d = self.kur()
        d.levhalar = lambda d: [S.levha(51, 2.0, 0.4, 0.16, 180)]
        d.o.mesaj({"is": "levha", "acik": True}, 7)
        d.sur(1.0, (0.3, 0.0))
        al("levha", d)
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "v").write_text("\n".join(satir), encoding="utf-8")
            c = subprocess.run(["swiftc", "-parse-as-library", *(str(IOS / a) for a in PARCA), str(SIM / "tests/isaretle_denetim.swift"), "-o", t + "/x"], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr[-1500:])
            r = subprocess.run([t + "/x", t + "/v"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        y = {a: dict(x.split("=", 1) for x in b.split(";")) if a != "yonler" else b for a, b in (s.split("\t") for s in r.stdout.splitlines())}
        for ad, v in o.items():                              # araçtaki her alan telefonda da var
            self.assertEqual(set(y[ad]), {k for k, x in v.items() if x is not None}, ad)
        self.assertEqual(y["yanasiyor"]["park"], f"true,-,{round(o['yanasiyor']['park']['kalan'] * 100)}")
        self.assertEqual(y["birakti"]["park"].split(",")[:2], ["false", o["birakti"]["park"]["neden"]])
        self.assertEqual(y["gorus"]["gorus"], f"{len(o['gorus']['gorus']['halka'])},{len(o['gorus']['gorus']['yol'])},{len(o['gorus']['gorus']['isaret'])},{o['gorus']['gorus']['karar']}")
        self.assertIn("3 km/sa levhası", y["levha"]["levha"])
        self.assertEqual(y["yonler"].split("|"), ["İleri, sola kır", "İleri, hafif sola", "İleri, düz", "İleri, hafif sağa", "İleri, sağa kır", "Geri, sola kır", "Geri, hafif sola", "Geri, düz", "Geri, hafif sağa", "Geri, sağa kır"])


class Istek(unittest.TestCase):
    def test_istekler_aracta_var(self):
        s, pi, web = (p.read_text(encoding="utf-8") for p in (IOS / "IsaretleSurus.swift", PI / "otonom.py", PI / "static/surus-otonom.js"))
        istek = set(re.findall(r'otonom\("(\w+)"', s)) | {"odaOgren", "odaSil"}
        self.assertEqual({i for i in istek if f'"{i}"' not in pi}, set())
        self.assertGreaterEqual(istek, {"parkBas", "parkTut", "parkBirak", "parkDur", "levha", "levhaKaldir", "odaBitir", "odaVazgec", "kameraOlc", "kameraKaydet", "kameraBastan", "kameraFabrika", "izle"})
        self.assertIn(re.search(r'static let anlat = "(.*)"', s)[1], web)      # iki ekran işaretle sürüşü aynı sözle anlatır
        self.assertIn("Levha gözden kaçabilir. Buna güvenip insanların arasında sürme.", s)


if __name__ == "__main__":
    unittest.main()
