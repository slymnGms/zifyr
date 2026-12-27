# -*- coding: utf-8 -*-
"""Tek kartlı araçta sade ışık çıkışı (isik_sade.py, bolge/src/sade.h): kural, profil denetimi, özellik listesi, benzetim ve gerçek C++
çekirdeği. Gerçek kartta ve gerçek lambayla hiçbir şey denenmedi. Çalıştır:  python3 -m unittest tests.test_isik_sade"""
import copy
import os
import re
import shutil
import subprocess
import tempfile
import types
import unittest
from pathlib import Path

from tests.ortak import BOLGE, PI, Kurulum, Saat, ayar, zifyr
from tests.test_arac_profili import Klasor, Surus, oku
from tests.test_kopru import CXX, Kart

import isik_sade as S
import ozellik

bm = zifyr()
HEPSI = ["far", "fren", "sinyal", "geri"]


def durum(**k):
    return {"v": 0.0, "t": 0.0, "s": 0.0, "boost": False, "head": False, "locked": False, "stage": "free", "battery": "ok", "park": False,
            "brake": False, "beep": None, "dortlu": False, "sinyal": 0, "selam": None, "bul": None, **k}


SHOW = types.SimpleNamespace(flash_at=-10.0)


def duz(now=100.0, show=SHOW, nobet=False, uyari=None, **k):
    return dict(zip(S.KANAL, S.duzeyler(now, durum(**k), show, nobet, uyari)))


class Kural(unittest.TestCase):
    def test_kart_ile_ayni_sabitler(self):
        h = (Path(BOLGE) / "src" / "sade.h").read_text(encoding="utf-8")
        liste = lambda ad: tuple(int(x) for x in re.search(ad + r"\[\w*\] = \{([^}]+)\}", h).group(1).split(","))     # noqa: E731
        self.assertEqual((liste("SADE_PINLER"), liste("SADE_VARSAYILAN")), (S.PINLER, tuple(S.VARSAYILAN[k] for k in S.KANAL)))
        self.assertEqual(re.findall(r"SK_(\w+) = \d", h)[:5], ["FAR", "FREN", "SOL", "SAG", "GERI"])
        self.assertIn("FT_SADE_ISIK = %d" % S.FT_SADE, (Path(BOLGE) / "src" / "harita.h").read_text(encoding="utf-8"))
        self.assertEqual(bm.CAN_PI_TIMEOUT_S, S.SESSIZ_S)

    def test_pinler_baska_ise_ayrilmamis(self):
        """zone_m_ilk'in kullandığı hiçbir pin listede yok (pinler.h; ilk denemede −1 yapılanlar boştur)."""
        h = (Path(BOLGE) / "pinler.h").read_text(encoding="utf-8")
        orta = h[h.index("defined(ZONE_M)"):h.index("defined(ZONE_R)")]
        ilk = set(re.findall(r"#undef (PIN_\w+)", h))
        dolu = {int(p) for ad, p in re.findall(r"#define (PIN_\w+) (\d+)", orta) if ad not in ilk} | {1, 2}
        self.assertFalse(dolu & set(S.PINLER))
        self.assertFalse(set(S.PINLER) & {0, 3, 45, 46, 19, 20, 43, 44, 26, 33, 34, 35, 36, 37, 38, 48})

    def test_far_ve_park_lambasi(self):
        self.assertEqual(set(duz().values()), {0})
        d = duz(head=True)
        self.assertEqual((d["far"], d["sol"], d["sag"], d["geri"]), (255, 0, 0, 0))
        self.assertTrue(0 < d["fren"] < 64)                                          # aç-kapa stop bunu yakmaz, yalnız freni gösterir
        self.assertGreaterEqual(duz(head=True, battery="low")["far"], 64)            # düşük pilde kısılır, aç-kapa far yine yanar

    def test_fren_geri_sinyal(self):
        self.assertEqual(duz(brake=True)["fren"], 255)
        self.assertEqual((duz(t=-0.1)["geri"], duz(v=-0.2)["geri"], duz(t=0.1, v=1.0)["geri"]), (255, 255, 0))
        for yon, yanan, sonuk in ((-1, "sol", "sag"), (1, "sag", "sol")):
            g = [duz(now=100 + i * 0.01, sinyal=yon) for i in range(300)]
            self.assertEqual({x[yanan] for x in g}, {0, 255}); self.assertEqual({x[sonuk] for x in g}, {0})
        g = [duz(now=100 + i * 0.01, show=types.SimpleNamespace(flash_at=100.0))["fren"] for i in range(60)]
        self.assertEqual(sum(a == 0 and b == 255 for a, b in zip([0] + g, g)), 3)    # acil fren: üç çakış

    def test_kilitli_sonuk_dortlu_yanar(self):
        self.assertEqual(set(duz(locked=True, head=True, brake=True, t=-1.0, sinyal=1).values()), {0})
        g = [duz(now=100 + i * 0.01, locked=True, dortlu=True) for i in range(200)]
        self.assertEqual({(x["sol"], x["sag"]) for x in g}, {(0, 0), (255, 255)}); self.assertEqual({x["far"] for x in g}, {0})

    def test_bul_uyari_nobet(self):
        self.assertEqual({duz(bul=i * 0.05)["far"] for i in range(20)}, {0, 255})
        d = duz(uyari=1.0, locked=True)
        self.assertEqual((d["far"], d["fren"], d["sol"], d["sag"], d["geri"]), (255, 255, 255, 255, 0))
        self.assertEqual(set(duz(nobet=True, head=True, dortlu=True, uyari=1.0).values()), {0})


class Profil(Klasor):
    def yaz(self, isik=HEPSI, **k):
        don = oku(self.d / "araclar" / "ornek-kamera.json")["donanim"]
        self.profil("isikli", donanim={**don, "isik": isik, **k.pop("don", {})}, **k)
        return "isikli"

    def test_kanallar(self):
        c = self.yukle(self.yaz())
        self.assertEqual({k: p for k, (p, _) in S.kanallar(c).items()}, S.VARSAYILAN)
        self.assertEqual(S.ayar_karesi(S.kanallar(c)), bytes([31, 3, 7, 8, 11, 13, 16]))
        c = self.yukle(self.yaz(["fren"], isik_cikis={"_not": "x", "fren": {"pin": 9, "pwm": False}}))
        self.assertEqual(S.ayar_karesi(S.kanallar(c)), bytes([2, 0, 0, 9, 0, 0, 0]))

    def test_isiksiz_ve_zifyr(self):
        for ad in ("zifyr", "ornek-kamera", "ornek-goz"):
            with self.subTest(ad):
                self.assertEqual(S.kanallar(self.yukle(ad)), {})

    def test_kotu(self):
        s = {"id": "F1", "zone": "M", "ch": 0, "f": 0.3, "r": 0.0, "a": 0.0}
        for parca, isik, k in (("serit üç kartlı", ["far", "serit"], {}), ("yalnız far, fren", ["sis"], {}), ("yalnız far", HEPSI, {"isik_cikis": {"sinyal": {}}}),
                               ("içinden seçilmeli", HEPSI, {"isik_cikis": {"far": {"pin": 47}}}), ("içinden seçilmeli", HEPSI, {"isik_cikis": {"far": {"pin": True}}}),
                               ("içinden seçilmeli", HEPSI, {"isik_cikis": {"far": {"pin": 19}}}), ("aynı pinde", HEPSI, {"isik_cikis": {"far": {"pin": 8}}}),
                               ("pwm (true", HEPSI, {"isik_cikis": {"far": {"pwm": 1}}}), ("pwm (true", HEPSI, {"isik_cikis": {"far": 7}}),
                               ("karşılığı yok", ["far"], {"isik_cikis": {"geri": {"pin": 21}}}), ("yalnız tek kartlı", [], {"isik_cikis": {"far": {"pin": 7}}}),
                               ("aynı pinleri", ["far"], {"sonars": [s]})):
            with self.subTest(parca, **k):
                self.ret(parca, self.yaz(isik, **k))
        self.profil("goz", "ornek-goz", donanim={**oku(self.d / "araclar" / "ornek-goz.json")["donanim"], "isik": ["far"]})
        self.ret("kartlar boş", "goz")

    def test_ozellikler_yalniz_takili_olan(self):
        for isik, acik in ((["far"], {"far", "otomatik_far"}), (["fren"], {"fren_isigi"}), (["sinyal"], {"sinyal", "dortlu"}), (["geri"], {"geri_isigi"}), ([], set())):
            o = ozellik.ozellikler(self.yukle(self.yaz(isik) if isik else "ornek-kamera"))
            self.assertEqual({k for k in ("far", "otomatik_far", "fren_isigi", "sinyal", "dortlu", "geri_isigi", "isik_efektleri", "karsilama_isigi") if o[k]["acik"]}, acik)
        o = ozellik.ozellikler(self.yukle(self.yaz(["far"])))
        self.assertIsNone(ozellik.ret(o, "head")); self.assertIn("ışık şeridi", ozellik.ret(o, "leds"))
        self.assertTrue(ozellik.ozellikler(self.yukle("zifyr"))["geri_isigi"]["acik"])


class Benzetim(Surus):
    for _ad in [a for a in dir(Surus) if a.startswith("test_")]:                     # üst sınıfın sınamaları yinelenmesin
        locals()[_ad] = None

    def ac(self, isik=HEPSI, **k):
        don = oku(self.d / "araclar" / "ornek-kamera.json")["donanim"]
        self.profil("isikli", donanim={**don, "isik": isik}, **k)
        p = self.kur("isikli")
        self.m = self.hw.lights.bus.zones[0]
        return p

    def yak(self, sn=0.4, **k):
        """yurut + sunucudaki gibi her turda ışık."""
        for _ in range(int(round(sn / 0.02))):
            self.yurut(0.02, **k)
            self.p.update_lights(self.saat.t)
        return self.m.lambalar(self.saat.t)

    def test_surus_isiklari(self):
        p = self.ac()
        d = self.yak(5.0)
        self.assertEqual((set(d), set(d.values())), (set(S.KANAL), {0}))
        p.head = True
        self.assertEqual(self.yak()["far"], 255)
        self.assertEqual(self.yak(2.0, t=-1.0)["geri"], 255)
        self.assertEqual([x["code"] for x in p.telemetry()["zones"]["dtc"]], [])
        self.assertIsNone(self.hw.lights.latest)                                     # şerit karesi hiç gönderilmez

    def test_pi_susunca_guvenli_desen(self):
        self.ac(); self.yak(3.0)
        z = self.hw.lights
        for _ in range(30):                                                          # Pilot durdu, bağlantı sürüyor: ışık komutu yinelenmez
            self.saat.t += 0.05; z.step(self.saat.t)
        self.assertEqual(self.m.state, bm.ZS_RUN)
        self.assertEqual(self.m.lambalar(self.saat.t)["fren"], 64)
        for _ in range(20):                                                          # Pi tümüyle sustu
            self.saat.t += 0.05; self.m.tick(self.saat.t)
        self.assertEqual(self.m.state, bm.ZS_SAFE)
        self.assertEqual({self.m.lambalar(self.saat.t + i * 0.1)["sol"] for i in range(20)}, {0, 255})

    def test_eski_yazilim_ve_reddedilen_pin(self):
        for boz in (lambda m: setattr(m, "sade", None), lambda m: m.sade.update(cfg=None)):
            p = self.ac(); boz(self.m)
            if self.m.sade: self.m._isik_ayar = lambda d: self.m.sade.update(cfg=b"\x1f\x03" + bytes(5), pin={}, takili=1, istenen=31, ozet=bm.crc16(d))
            self.yak(6.0)
            d = p.telemetry()["zones"]["dtc"]
            self.assertEqual([(x["code"], x["sev"]) for x in d], [("U-038", "U")])
            self.assertEqual(p.telemetry()["zones"]["lock"], [])                     # ışık yoksa sürüş kilitlenmez

    def test_isiksiz_arac_kart_yazmaz(self):
        self.kur("ornek-kamera"); self.m = self.hw.lights.bus.zones[0]
        self.hw.lights.bus.keep = True
        self.yak(3.0)
        self.assertIsNone(self.hw.lights.sade); self.assertIsNone(self.m.sade); self.assertEqual(self.m.lambalar(self.saat.t), {})
        self.assertFalse([c for c, _ in self.hw.lights.bus.sent if c & 0x7F8 in (bm.ID_ISIK_CMD, bm.ID_ISIK_CFG, bm.ID_LED_BEGIN)])

    def test_isik_sinamasi(self):
        from bakim import Bakim, Hata
        for isik in (HEPSI, []):
            if isik:
                p = self.ac(isik)
            else:
                p = self.kur("ornek-kamera"); self.m = self.hw.lights.bus.zones[0]
            self.cfg["bakim"] = {**copy.deepcopy(self.cfg["bakim"]), "dizin": str(self.d / "bakim")}
            self.yak(2.0)
            b = Bakim(self.cfg, True); b.bagla(p)
            p.service = True
            self.assertEqual((b.durum(self.saat.t)["isik"], b.durum(self.saat.t)["isikVar"]), ("lamba", True) if isik else ("yok", False))
            if isik:
                b.sina("isik", {"bolge": "M"}); self.assertEqual(b.sinama["ad"], "Işıklar"); b.sina_dur()
                with self.assertRaises(Hata):
                    b.sina("isik", {"bolge": "F"})
            else:
                with self.assertRaisesRegex(Hata, "ışık yok"):
                    b.sina("isik", {"bolge": "M"})


class CanliBenzetim(unittest.TestCase):
    def test_kart_ozelligi_ilk_tanismada_bildirir(self):
        """--sim'deki gibi iş parçacığıyla: bağlantı hemen kurulur, ışık özelliği sonradan açılırsa Pi "eski yazılım" sanırdı."""
        cfg = bm.load_config(os.path.join(PI, "config.json"), "ornek-kamera")
        cfg["donanim"]["isik"] = list(HEPSI)
        hw = bm.Hardware(cfg, True)
        self.addCleanup(hw.lights.close)
        son = bm.time.monotonic() + 5
        while bm.time.monotonic() < son and not hw.lights.sade.kurulu(bm.crc16):
            bm.time.sleep(0.02)
        self.assertEqual((hw.lights.z["M"]["caps"]["features"], hw.lights.sade.durum[:3]), (S.FT_SADE, (31, 31, 0)))


class ZifyrDegismedi(Kurulum):
    def test_uc_kartli_arac_ayni(self):
        """Kendi aracımız: yeni kareler hiç gitmez, şerit akışı sürer, kartlar yeni özelliği bildirmez."""
        self.link.bus.keep = True
        for k in range(20):
            self.link.show(bytes([k, 2, 3]) * 288); self.link.isik(bytes([255] * 5)); self.ilerle(0.05)
        kim = {c & 0x7F8 for c, _ in self.link.bus.sent}
        self.assertIsNone(self.link.sade); self.assertTrue(self.link.isik_var)
        self.assertIn(bm.ID_LED_DATA, kim); self.assertFalse(kim & {bm.ID_ISIK_CMD, bm.ID_ISIK_CFG})
        self.assertEqual({z["caps"]["features"] & S.FT_SADE for z in self.link.z.values()}, {0})


@unittest.skipUnless(CXX, "C++ derleyicisi yok")
class GercekCekirdek(unittest.TestCase):
    """EspBridge + ZoneLink'in baytları gerçek kart çekirdeğine gider; pin ve görev oradan okunur."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="sade")
        cls.yol = os.path.join(cls.tmp, "kopru_sim")
        subprocess.run([CXX, "-std=c++11", "-Wall", "-Wextra", "-Werror", "-O1", "-o", cls.yol, os.path.join(BOLGE, "masaustu", "kopru_sim.cpp")], check=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def kur(self, tek=True, isik=HEPSI, **cikis):
        cfg = bm.load_config(os.path.join(PI, "config.json"), "ornek-kamera")
        cfg["donanim"]["isik"], cfg["isik_cikis"] = list(isik), cikis
        self.saat = Saat(); self.kart = Kart(self.yol, self.saat); self.addCleanup(self.kart.close)
        self.b = bm.EspBridge(cfg, clock=self.saat, thread=False); self.b.ser = self.kart
        self.link = bm.ZoneLink(cfg, bm.LightShow(cfg).lens, bus=self.b, clock=self.saat, thread=False)
        self.link.set_state(armed=True)
        if tek: self.kart.cmd("L 1")
        self.duzey, self.pi = bytes(5), True
        self.ilerle(4.0)

    def ilerle(self, sn):
        for _ in range(int(round(sn / 0.01))):
            self.saat.t += 0.01
            if self.pi:
                self.link.isik(self.duzey); self.link.step(self.saat.t)
            self.kart.cmd(f"T {int(round((self.saat.t - self.kart.t0) * 1000))}")
            self.b.feed(self.kart.usb); self.kart.usb = b""

    def lamba(self):
        self.kart.p.stdin.write("L 0\n"); self.kart.p.stdin.flush()
        a = [int(x) for x in self.kart.p.stdout.readline().split()[1:]]
        while self.kart.p.stdout.readline().strip() != ".": pass
        return a[::2], a[1::2]

    def kod(self):
        return [d["code"] for d in self.link.dtc_list()]

    def test_uctan_uca(self):
        self.kur(geri={"pin": 21})
        self.duzey = bytes([200, 25, 255, 0, 30]); self.ilerle(0.3)
        self.assertEqual(self.lamba(), ([7, 8, 11, 13, 21], [200, 25, 255, 0, 0]))
        self.assertEqual((self.kod(), self.link.drive_lock()), ([], []))
        self.assertFalse([c for c, _ in self.kart.wire if c & 0x7F8 in (bm.ID_ISIK_CMD, bm.ID_ISIK_CFG)])      # CAN hattına çıkmaz
        self.pi = False; self.ilerle(0.5); self.assertEqual(self.lamba()[1][0], 200)
        self.ilerle(0.3); g = [self.lamba()[1]]
        for _ in range(20): self.ilerle(0.1); g.append(self.lamba()[1])
        self.assertEqual({(x[0], x[1], x[4]) for x in g}, {(38, 64, 0)}); self.assertEqual({(x[2], x[3]) for x in g}, {(0, 0), (255, 255)})
        self.pi = True; self.ilerle(1.0); self.assertEqual(self.lamba()[1], [200, 25, 255, 0, 0])

    def test_takili_olmayan_pin_bos(self):
        self.kur(isik=["fren"]); self.duzey = bytes([255] * 5); self.ilerle(0.3)
        self.assertEqual(self.lamba(), ([-1, 8, -1, -1, -1], [0, 255, 0, 0, 0]))

    def test_kart_yeniden_baslarsa_ayar_yeniden_gider(self):
        self.kur(); self.kart.close()
        self.kart = Kart(self.yol, self.saat); self.addCleanup(self.kart.close); self.b.ser = self.kart; self.kart.cmd("L 1")
        self.ilerle(3.0); self.assertEqual(self.lamba()[0], [7, 8, 11, 13, 16]); self.assertEqual(self.kod(), [])

    def test_eski_yazilim(self):
        self.kur(tek=False); self.duzey = bytes([255] * 5); self.ilerle(1.0)
        self.assertEqual(self.lamba(), ([-1] * 5, [0] * 5)); self.assertEqual(self.kod(), ["U-038"]); self.assertEqual(self.link.drive_lock(), [])

    def test_kart_pini_reddederse(self):
        self.kur(far={"pin": 47}); self.duzey = bytes([255] * 5); self.ilerle(1.0)     # profil denetimi atlansa bile DRIVE_EN pini sürülmez
        self.assertEqual(self.lamba()[0], [-1, 8, 11, 13, 16]); self.assertEqual(self.kod(), ["U-038"])


if __name__ == "__main__":
    unittest.main()
