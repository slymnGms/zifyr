"""Park sensörünün kısa "bilinmiyor"u: gaz kesilir, kip kapanmaz; uzarsa ya da gerçek arızaysa kapanır (kip_ortak.Kip._kor)."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as N

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kip_ortak as K                                          # noqa: E402
from isaret_kip import IsaretMerkezi                           # noqa: E402


class Kor(unittest.TestCase):
    def setUp(self):
        cfg = {"geometry": {"max_steer_deg": 24, "wheelbase_m": .33, "v_full_mps": 8}, "modes": [{"limit": .1}]}
        self.p = N(yardim=N(h=N(yokus=0, yan=0)), dusme=N(acik=False), blind=[], sonar=N(units={"R1": {"st": "ok"}, "R2": {"st": "ok"}}))
        self.k = K.Kip(cfg, N(p=self.p))
        self.k.sur = lambda now, dt, v, engel: (0.3, 0.0)
        self.k._gaz = lambda dt, v, hedef: hedef
        self.k.ac(0.0)

    def adim(self, t, st=None):
        self.p.sonar.units["R2"]["st"] = st or "ok"
        self.p.blind = ["R2"] if st else []
        self.k.nabiz_t = t
        n = self.k.surerken(t, self.p)
        if n:
            self.k.kapat(n)
        return self.k.adim(t, .02, 0.2, 0)

    def test_kisa_belirsizlikte_gaz_kesik_kip_acik(self):
        self.assertEqual(self.adim(1.0), (0.3, 0.0))
        self.assertEqual(self.adim(1.02, "skip"), (0.0, 0.0))
        self.assertEqual(self.adim(1.2, "skip"), (0.0, 0.0))
        self.assertEqual(self.adim(1.22), (0.3, 0.0))
        self.assertEqual(self.adim(1.4, "skip"), (0.0, 0.0))   # süre baştan sayılır

    def test_uzayinca_kapanir(self):
        self.adim(1.0, "skip")
        self.assertIsNone(self.adim(1.0 + K.KOR_S, "skip"))
        self.assertEqual(self.k.neden, "Park sensörü ölçmüyor: R2")

    def test_ariza_hemen_kapatir(self):
        for st in ("fault", "lost", "absent", "kit"):
            self.k.ac(1.0)
            self.assertIsNone(self.adim(1.6, st), st)

    def test_kapaliyken_acilisa_engel(self):
        self.k.kapat("x")
        self.p.blind, self.p.sonar.units["R2"]["st"] = ["R2"], "skip"
        self.assertIn("R2", self.k.surerken(2.0, self.p))

    def test_merkez_de_bekler_ama_arizada_beklemez(self):
        """isaret_kip.engeller aynı sensörü kendisi de sorar: kısa belirsizliği kipten önce arıza saymamalı."""
        p, u = self.p, self.p.sonar.units
        p.dusme.kesik = {1: False, -1: False}
        p.__dict__.update(locked=False, engel_nedeni=lambda now: None, ilk=False, olculmemis=False, algisiz=None, assist=True, park=False, inp={"t": 0, "s": 0}, v=.2,
                          esp=N(wheel_speed=lambda: .2), kayip=N(kopuk=False), battery=N(state="ok", stop=False), yetki=None, _park_auto=False)
        p.sonar.available, p.sonar.unknown = True, lambda g: [i for i in u if u[i]["st"] != "ok"] if g == "front" else []
        self.k.sensorler = lambda p: p.sonar.unknown("front")
        self.k.kamerasiz, self.k.yon = True, 1
        m = N(p=p, takip=None, cizgi=None, aktif=self.k)
        sor = lambda t: IsaretMerkezi.engeller(m, t, self.k, acarken=False)      # noqa: E731
        self.assertEqual(sor(1.0), [])
        u["R2"]["st"] = "skip"
        self.assertEqual(sor(1.02), [])
        self.assertTrue(sor(1.02 + K.KOR_S))
        self.k.ac(2.0)
        u["R2"]["st"] = "fault"
        self.assertTrue(sor(2.0))


if __name__ == "__main__":
    unittest.main()
