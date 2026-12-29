"""Garaj modu ve dört gezinti: Pi'nin telemetrisini iPhone (Ileti.swift → Garaj, Asistan) çözüyor mu, iPhone'un yolladığı iletiyi araç alıyor mu. OpenCV (cv2) ister."""
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.asistan_ortak import As
from tests.garaj_ortak import KIM, Taban, garaj_hat

PI = Path(__file__).resolve().parents[1]
SIM = PI.parent / "simulasyon"
IOS = SIM / "uygulama/ios/Zifyr"
PARCA = ("Ozellik.swift", "Tani.swift", "Ileti.swift", "AynaKurali.swift", "YarisGunuVerisi.swift", "Hesap.swift", "Yol.swift")
SEC = {"islem": "gir", "tip": "tek", "no": 100}              # GarajModu.swift → secim


def bekle(d):
    """Sayfa açıkken göz işareti ölçülene dek (en çok 4 sn)."""
    for _ in range(20):
        d.G.mesaj({"is": "izle", **SEC}, KIM)
        d.sur(0.2)
        if not d.G.telemetri()["garaj"].get("engel"):
            return


def kaydet(kur):
    """Gerçek araç kodunun ürettiği hâller: [(ad, tür, telemetri)]."""
    o = []

    def al(ad, d):
        o.append((ad, "garaj", json.loads(json.dumps(d.G.telemetri()["garaj"]))))
    d = kur("tek", (0.8, 0.0, 0.0))
    hat, d.G.hat, d.G.kod, d.G.kenar = d.G.hat, None, None, False
    al("eslesmedi", d)
    d.G.kod = "ABCDEFGHJKLM"
    al("eslesti", d)
    d.G.hat = hat
    al("kenarsiz", d)
    d.G.mesaj({"is": "kenar", "kenar": True}, KIM)
    d.isaret_var = False
    d.sur(2.0)
    d.G.mesaj({"is": "izle", **SEC}, KIM)
    d.sur(0.3)
    al("isaretsiz", d)
    d.isaret_var = True
    bekle(d)
    al("hazir", d)
    y = d.G.mesaj({"is": "girBas", **SEC}, KIM)
    assert y["tamam"], y
    d.sur(2.6)
    al("yanasiyor", d)
    d.bitir()
    al("oturdu", d)
    d = kur("tek", (0.9, 0.0, 0.0))
    d.sur(2.0)
    bekle(d)
    assert d.G.mesaj({"is": "girBas", **SEC}, KIM)["tamam"]
    d.sur(2.4)
    d.yol_izin = False
    d.sur(1.5)
    al("kesildi", d)
    d.G._patladi()
    d.G.durum = lambda: 1 / 0
    al("patladi", d)
    return o


@unittest.skipUnless(shutil.which("swiftc"), "swiftc yok")
class Ileti(Taban):
    def test_telemetri_cozulur(self):
        o = kaydet(self.kur)
        d = As((1.0, 1.0, 0.0), duvar=[("d", 6, -6, 6, 6)])
        self.addCleanup(d.kapat)
        self.assertTrue(d.a.mesaj({"is": "gezintiBicim", "bicim": "devriye"}, KIM)["tamam"])
        d.a.mesaj({"is": "izle", "ne": "gezinti"}, KIM)
        d.sur(0.1)
        o.append(("gezinti", "gezinti", d.a.telemetri()["asistan"]))
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "v").write_text("\n".join(f"{a}\t{b}\t{json.dumps(v, ensure_ascii=False)}" for a, b, v in o), encoding="utf-8")
            c = subprocess.run(["swiftc", "-parse-as-library", *(str(IOS / a) for a in PARCA), str(SIM / "tests/garaj_denetim.swift"), "-o", t + "/x"], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr[-1500:])
            r = subprocess.run([t + "/x", t + "/v"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        y = {a: b.split("|") for a, b in (s.split("\t") for s in r.stdout.splitlines())}
        v = {a: b for a, _, b in o}
        # hat, eşleşti, sürüyor, kenar sorulur, hâl, sonuç, tamam, öneri var
        self.assertEqual(y["eslesmedi"][:4], ["yok", "false", "false", "true"])
        self.assertEqual(y["eslesti"][:4], ["eslesti", "true", "false", "true"])
        self.assertEqual(y["kenarsiz"][:4], ["bagli", "true", "false", "true"])
        self.assertEqual(y["hazir"][3], "false")
        self.assertEqual(y["isaretsiz"][8], v["isaretsiz"]["engel"][0])
        self.assertEqual(y["hazir"][8], "-", v["hazir"])
        self.assertEqual(y["yanasiyor"][2:5], ["true", "false", "Göze yanaşıyor"])
        self.assertAlmostEqual(float(y["yanasiyor"][9]), v["yanasiyor"]["kalan_m"])
        self.assertEqual(y["oturdu"][5:8], ["Araç gözde", "true", "false"])
        self.assertEqual(y["kesildi"][5:8], [v["kesildi"]["yazi"], "false", "true"])
        self.assertEqual((y["patladi"][0], y["patladi"][6]), ("-", "false"))
        self.assertEqual(y["gezinti"][0], "devriye")
        self.assertEqual(y["gezinti"][1], ",".join(b[1] for b in v["gezinti"]["gezinti"]["bicimler"]))
        self.assertEqual(y["gezinti"][2], v["gezinti"]["gezinti"]["geriNeden"])
        # Sözleşmedeki her durma kodunun telefonda "şimdi ne yap" cümlesi var. kenar ve istek görev başlamadan döner, öteki ikisi başarıdır
        belge = (PI / "garaj-sozlesme.md").read_text(encoding="utf-8").split("### `kod` değerleri")[1].split("\n## ")[0]
        kod = {k for s in re.findall(r"^\| (`.*?) \|", belge, re.M) for k in re.findall(r"`(\w+)`", s)}
        self.assertGreater(len(kod), 18)
        self.assertEqual(kod - set(y["oneri"]) - {"kenar", "istek", "cikti", "vardi"}, set())


class Istek(Taban):
    def test_kenar_sozu_sorulmadan_verilmez(self):
        d = self.kur()
        d.G.hat = d.G.kod = None
        d.G.kenar = False
        y = d.G.mesaj({"is": "esles"}, KIM)                  # telefon soruyu atlasaydı araç kod vermezdi
        self.assertEqual((y["tamam"], y.get("onay"), y.get("kod"), d.G.kenar), (False, True, None, False))
        y = d.G.mesaj({"is": "esles", "kenar": True}, KIM)
        self.assertEqual((len(y["kod"]), d.G.kenar), (garaj_hat.KOD_BOY, True))

    def test_ekran(self):
        s = (IOS / "GarajModu.swift").read_text(encoding="utf-8")
        pi = (PI / "garaj_hat.py").read_text(encoding="utf-8")
        istek = set(re.findall(r'"(izle|esles|eslesmeSil|kenar|girBas|cikBas)"', s))
        self.assertEqual(istek, {"izle", "esles", "eslesmeSil", "kenar", "girBas", "cikBas"})
        self.assertEqual({i for i in istek if f'"{i}"' not in pi}, set())
        self.assertIn("@State private var kenar: Bool? ", s)       # açık soru, önceden işaretsiz
        self.assertIn('kapali: sor && kenar != true) { arac.garaj("esles", sor ? ["kenar": true] : [:])', s)
        self.assertEqual(s.count("alt: {"), s.count("GarajStop("))      # sayfanın her hâlinde STOP var


if __name__ == "__main__":
    unittest.main()
