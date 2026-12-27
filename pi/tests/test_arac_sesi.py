# -*- coding: utf-8 -*-
"""Aracın sesi (arac_sesi.py, vites.py) ve müziği dinleyen ışık (muzik_isik.py): kararlar. Üretilen ses test_ses_uretim.py'de."""
import argparse
import asyncio
import base64
import collections
import copy
import math
import os
import tempfile
import types
import unittest
from unittest import mock

try:
    from aiohttp.test_utils import TestClient, TestServer
except ImportError:
    TestClient = None

from tests.dinamik_ortak import Taban as Arac
from tests.ortak import PI, zifyr
from tests.test_isik_merkez import Taban as Isik, bolge, parlama

bm = zifyr()
import arac_sesi     # noqa: E402
import ozellik       # noqa: E402
import vites         # noqa: E402


class Konusma:
    def __init__(self):
        self.d = b""

    def ekle(self, x):
        self.d += x

    def temizle(self):
        self.d = b""


def komut():
    """ses_uretim.Komut'un numpy istemeyen eşi."""
    return types.SimpleNamespace(duzey=0, paket="", motor=False, devir=0.0, yuk=0.0, turbo=False, yavas=None, bip=None, korna=False, alarm=0.0, kes=0,
                                 uyari=collections.deque(), kisa=collections.deque(), motor_tek=collections.deque(), konusma=Konusma())


class Taban(Arac):
    def arac(self, **ayar):
        d = self.kur(mod=2)
        d.p.nobet = d.p.nobet or types.SimpleNamespace(acik=False, _bildir=lambda *a: None)
        d.p.dinamik = d.y
        s = d.ses = arac_sesi.AracSesi(d.p, komut(), dizin=self.dizin(), saat=d.k.saat)
        self.addCleanup(s.kayit.kapat)
        s.v = arac_sesi.denetle({**s.v, **ayar}, s.v)
        d.ist = []
        ic = s.gaz

        def gaz(out):
            y = ic(out)
            d.ist.append((out, y, s.vites.carpan))
            return y
        s.gaz = gaz
        return d

    def sur(self, d, sn, t=0.0, s=0.0):
        d.sur(sn, (t, s))


class Vitesler(unittest.TestCase):
    def kos(self, paket="v8", hiz=lambda t: 0.9 * t, sn=5.0, kes=True, vmax=4.4):
        v, L = vites.Vites(), []
        for i in range(int(sn / 0.02)):
            v.adim(0.02, hiz(i * 0.02), 1.0, vmax, paket, True, kes)
            L.append((v.no, v.devir, v.carpan, v.gecti))
        return L

    def test_carpan_hicbir_paket_ve_hizda_biri_gecmez(self):
        for p in vites.PAKET:
            for h in (lambda t: 0.9 * t, lambda t: 4.4 * abs(math.sin(t)), lambda t: 9.0):
                L = self.kos(p, h)
                self.assertTrue(all(0.3 <= c <= 1.0 for _, _, c, _ in L), p)
                self.assertTrue(all(0 <= d <= x["sinir"] * 1.001 for _, d, _, _ in L for x in (vites.PAKET[p],)))

    def test_hizlanirken_sirayla_yukari_gecer_ve_gaz_kisacik_duser(self):
        L = self.kos()
        gecis = [i for i, x in enumerate(L) if x[3] == 1]
        self.assertEqual([L[i][0] for i in gecis], [2, 3, 4, 5])
        kisik = sum(x[2] < 1 for x in L) * 0.02
        self.assertLessEqual(kisik, 4 * (vites.PAKET["v8"]["kesinti"] + 0.021))
        self.assertGreater(kisik, 0)
        for i in gecis:                                      # yukarı geçince devir düşer
            self.assertLess(L[i + 8][1], L[i - 1][1])

    def test_kesilemiyorsa_yalniz_ses_degisir(self):
        L = self.kos(kes=False)
        self.assertEqual({x[2] for x in L}, {1.0})
        self.assertEqual(L[-1][0], 5)

    def test_iki_vites_arasinda_gidip_gelmez(self):
        L = self.kos(hiz=lambda t: 0.9 + 0.04 * math.sin(9 * t), sn=8.0)
        self.assertLessEqual(sum(x[3] != 0 for x in L), 1)

    def test_turbinde_vites_yok(self):
        self.assertEqual({x[0] for x in self.kos("turbin")}, {1})


class Gaz(Taban):
    def test_yapay_vites_yalniz_azaltir_ve_fren_gecer(self):
        d = self.arac(vites=True, paket="v8", motor=True)
        self.sur(d, 6, t=1.0)
        self.assertTrue(any(y < o for o, y, _ in d.ist), "vites hiç gazı kesmedi")
        self.assertTrue(all(y <= o for o, y, _ in d.ist))
        self.assertTrue(all(y >= 0.021 for o, y, _ in d.ist if o > 0.021))
        d.ses.vites.carpan, d.ses._kes_izin = 0.35, True
        for o in (-0.5, -0.02, 0.0):
            self.assertEqual(d.ses.gaz(o), o)

    def test_kapaliyken_ve_engellerde_gaza_dokunmaz(self):
        d = self.arac(vites=False, paket="v8")
        self.sur(d, 5, t=1.0)
        self.assertTrue(all(y == o for o, y, _ in d.ist))
        d = self.arac(vites=True, paket="v8")
        self.assertTrue(d.ses.kesebilir())
        for ad, yap in {"park": lambda p: setattr(p, "park", True), "asistan": lambda p: setattr(p, "_shown", "brake"), "geri": lambda p: setattr(p, "esc_fwd", False),
                        "ses kapalı": lambda p: setattr(p.sound, "on", False), "kilit": lambda p: setattr(p, "locked", True)}.items():
            e = {k: getattr(d.p, k) for k in ("park", "_shown", "esc_fwd", "locked")}
            yap(d.p)
            self.assertFalse(d.ses.kesebilir(), ad)
            [setattr(d.p, k, v) for k, v in e.items()]
            d.p.sound.on = True
        with mock.patch.object(d.y, "konuk", return_value=True):
            self.assertFalse(d.ses.kesebilir())
        with mock.patch.object(d.y, "olcum_suruyor", return_value=True):
            self.assertFalse(d.ses.kesebilir())

    def test_hata_verirse_surus_surer(self):
        d = self.arac(vites=True, paket="v8")
        with mock.patch.object(d.ses.vites, "adim", side_effect=RuntimeError("deneme")), self.assertLogs("zifyr", "ERROR"):
            self.sur(d, 1, t=1.0)
        self.assertGreater(d.p.out_t, 0.1)

    def test_surerken_vites_ayari_degismez(self):
        d = self.arac()
        self.sur(d, 2, t=0.6)
        self.assertFalse(d.ses.mesaj({"is": "vites", "deger": True}, 1)["tamam"])
        self.assertFalse(d.ses.v["vites"])


class Sesler(Taban):
    def test_motor_yalniz_surulebilirken_calar(self):
        d = self.arac(motor=True)
        self.sur(d, 0.5)
        self.assertTrue(d.ses.k.motor)
        self.assertGreater(d.ses.k.devir, 0)
        self.assertFalse(d.ses.k.motor_tek)                  # V8'in marşı kendi devir modelindedir
        d.p.set_lock(True)
        self.assertFalse(d.ses.k.motor)
        self.sur(d, 0.2)
        self.assertFalse(d.ses.k.motor)

    def test_turbin_kontak_sesiyle_baslar(self):
        d = self.arac(motor=True, paket="turbin")
        self.sur(d, 0.5)
        self.assertEqual(d.ses.k.motor_tek[0], "kontak:turbin")

    def test_vites_sesi_gaza_dokunmaz(self):
        """Ses vites geçer, gaz birebir geçer: gazı kesen bölüm ayrıdır ve kapalı başlar."""
        d = self.arac(motor=True)
        self.assertEqual((d.ses.v["vitesSes"], d.ses.v["vites"]), (True, False))
        en = 1
        for _ in range(60):
            self.sur(d, 0.1, 1.0)
            en = max(en, d.ses.vites.no)
        self.assertGreater(en, 2)
        self.assertTrue(all(o == y for o, y, _ in d.ist))

    def test_gazi_kesen_vites_vites_sesi_ister(self):
        d = self.arac(vitesSes=False)
        d.ses.mesaj({"is": "vites", "deger": True}, 1)
        self.assertEqual((d.ses.v["vites"], d.ses.v["vitesSes"]), (True, True))
        d.ses.mesaj({"is": "vitesSes", "deger": False}, 1)
        self.assertEqual((d.ses.v["vites"], d.ses.v["vitesSes"]), (False, False))
        self.assertEqual(arac_sesi.denetle({"vites": True, "vitesSes": False})["vites"], False)

    def test_telemetri_devri_sesle_ayni(self):
        d = self.arac(motor=True)
        self.sur(d, 2.0)
        t = d.ses.telemetri()["arabaSesi"]
        self.assertLess(abs(t["devir"] - d.ses.k.devir), 26)
        d.p.set_lock(True)
        self.sur(d, 0.1)
        self.assertIsNone(d.ses.telemetri()["arabaSesi"]["devir"])

    def test_gaz_ver_yalniz_sesi_yukseltir(self):
        d = self.arac(motor=True)
        s = d.ses
        self.sur(d, 1.5)
        bas, out = s.k.devir, []
        for _ in range(8):
            self.assertIsNone(s.mesaj({"is": "gazVer", "on": True}, 7, d.k.saat()))
            self.sur(d, 0.25)
            out.append(d.p.out_t)
        self.assertGreater(s.k.devir, 4 * bas)
        self.assertEqual((set(out), d.p.v), ({0.0}, d.p.v))
        self.assertLess(abs(d.p.v), 0.05)
        self.sur(d, 1.0)                                     # telefon sustu: kendisi iner
        self.assertLess(s.k.yuk, 0.1)

    def test_gaz_ver_yururken_olmaz_stop_ve_sure_keser(self):
        d = self.arac(motor=True)
        s = d.ses
        self.sur(d, 2.0, 1.0)
        self.assertEqual(s.gaz_ver(7, True, d.k.saat()), "Önce dur, sonra dinle")
        d = self.arac(motor=True)
        s = d.ses
        d.p.set_lock(True)                                   # kilitli araçta da dinlenir
        s.gaz_ver(7, True, d.k.saat())
        self.sur(d, 0.2)
        self.assertTrue(s.k.motor)
        d.p.set_lock(True)
        self.assertEqual((s.k.motor, s._dinle), (False, None))
        s.gaz_ver(7, True, d.k.saat())                       # parmak hâlâ düğmede
        self.sur(d, 0.1)
        self.assertFalse(s.k.motor)
        s.gaz_ver(7, False, d.k.saat())
        for _ in range(60):
            s.gaz_ver(7, True, d.k.saat())
            self.sur(d, 0.25)
        self.assertFalse(s.k.motor)                          # en çok 10 saniye

    def test_kayma_lastik_sesine_gider(self):
        d = self.arac(motor=True, yol=50)
        self.assertEqual(d.ses.kayma(), 0.0)
        d.p.yardim.h.m["patinaj"].on = True
        self.assertGreater(d.ses.kayma(), 0.5)
        d.p.yardim.h.m["patinaj"].on = False
        self.sur(d, 1.0, 1.0)
        self.assertEqual(d.ses.k.yol[0], 0.5)
        d.p.set_lock(True)
        self.assertEqual(d.ses.k.yol, (0.0, 0.0, 0.0))

    def test_yavas_gidis_sesi_hizla_gider_geride_hep_var(self):
        d = self.arac()
        for v, bek in ((0.0, None), (0.03, None), (1.0, 1.0), (2.5, 0.5), (3.2, None), (-0.4, 1.0)):
            d.p.v = v
            y = d.ses._yavas(True)
            self.assertEqual(None if y is None else round(y[2], 2), bek, v)
            self.assertEqual(y is not None and y[1], v < 0)
        self.assertIsNone(d.ses._yavas(False))
        d.ses.v["yavas"] = False
        self.assertIsNone(d.ses._yavas(True))

    def test_stop_hepsini_keser_ve_uyari_calar(self):
        d = self.arac()
        s, now = d.ses, d.k.saat()
        s.korna(1, "sahip", True, now)
        s.konus(1, {"pcm": base64.b64encode(b"\0\1" * 100).decode()}, now)
        s.alarm_bitis = now + 9
        n = s.k.kes
        d.p.set_lock(True)
        self.assertEqual((s.k.korna, s.k.alarm, s.k.motor, s.k.kes, s._korna, s._konusan, s.alarm_bitis), (False, 0.0, False, n + 1, None, None, None))
        self.assertEqual(list(s.k.uyari), ["dur"])
        s.korna(1, "sahip", True, now + 0.2)                 # parmak hâlâ düğmede: STOP'tan sonra yeniden başlamaz
        s.konus(1, {"pcm": Konus.PCM}, now + 0.2)
        self.assertEqual((s.k.korna, s._konusan, s.k.konusma.d), (False, None, b""))
        s.korna(1, "sahip", False, now + 0.3)
        s.korna(1, "sahip", True, now + 0.4)
        self.assertTrue(s.k.korna)
        d.p.set_lock(True)                                   # kilitliyken yinelenen STOP: yine keser, sesi yinelemez
        self.assertEqual((s.k.kes, len(s.k.uyari)), (n + 2, 1))

    def test_koldan_kapatinca_saklanir(self):
        d = self.arac(motor=True)
        d.p.ops = {**d.p.ops, "ses": True}
        d.p.toggle("sound")
        self.sur(d, 0.1)
        self.assertFalse(d.ses.v["motor"])
        self.assertFalse(d.ses.k.motor)

    def test_ayar_denetlenir(self):
        d = self.arac()
        s = d.ses
        for is_, x in (("duzey", 400), ("duzey", True), ("duzey", float("nan")), ("paket", "ferrari"), ("paket", ["v8"]), ("yavas", 1), ("alarm", 3), ("yok", 1)):
            once = copy.deepcopy(s.v)
            s.mesaj({"is": is_, "deger": x}, 1)
            self.assertEqual(s.v, once, (is_, x))
        s.mesaj({"is": "alarm", "deger": {"sn": 9999, "duzey": 5, "acik": True}}, 1)
        self.assertEqual(s.v["alarm"], {"acik": True, "sn": 10, "duzey": 70})
        self.assertTrue(s.mesaj({"is": "duzey", "deger": 0}, 1)["tamam"])
        self.assertEqual(s.v["duzey"], 0)


class Korna(Taban):
    def bas(self, d, kim, rol, sn):
        """Telefon basılı tutar (0,25 sn'de bir yineler). Dönüş: kaç saniye çaldı."""
        n = 0
        for i in range(int(sn * 50)):
            now = d.k.saat() + i * 0.02
            if i % 12 == 0:
                d.ses.korna(kim, rol, True, now)
            d.ses._korna_adim(now)
            n += d.ses.k.korna
        return n * 0.02

    def test_en_uzun_sure_ve_dinlenme(self):
        d = self.arac()
        self.assertLess(self.bas(d, 1, "sahip", 9.0), 3.1)       # parmak kalkmadan yeniden başlamaz
        d = self.arac()
        self.assertLess(self.bas(d, 1, "misafir", 9.0), 1.1)

    def test_telefon_susarsa_korna_susar(self):
        d = self.arac()
        t = d.k.saat()
        d.ses.korna(1, "sahip", True, t)
        d.ses._korna_adim(t + 0.5)
        self.assertTrue(d.ses.k.korna)
        d.ses._korna_adim(t + 0.7)
        self.assertFalse(d.ses.k.korna)

    def test_sahip_misafire_kapatabilir(self):
        d = self.arac(misafir=False)
        self.assertIn("kapattı", d.ses.korna(1, "misafir", True, d.k.saat()))
        self.assertFalse(d.ses.k.korna)
        self.assertIsNone(d.ses.korna(1, "sahip", True, d.k.saat()))

    def test_kisa_ses_ust_uste_binmez(self):
        d = self.arac()
        t = d.k.saat()
        for i in range(10):
            self.assertIsNone(d.ses.cal("selam", t + i * 0.05))
        self.assertEqual(len(d.ses.k.kisa), 1)
        self.assertTrue(d.ses.cal("siren", t))


class Alarm(Taban):
    def test_nobet_olayinda_calar_sure_ve_stop_ile_susar(self):
        d = self.arac(alarm={"acik": True, "sn": 5, "duzey": 80})
        n, now = d.p.nobet, d.k.saat()
        n._bildir(now, d.p, "Araç eğildi")
        self.assertEqual(d.ses.alarm_bitis, now + 5)
        n.acik = True
        d.ses.adim(now + 1, 0.02)
        self.assertEqual(d.ses.k.alarm, 0.8)
        self.assertFalse(d.ses.k.motor)
        d.ses.adim(now + 5.1, 0.02)
        self.assertEqual(d.ses.k.alarm, 0.0)
        n._bildir(now + 30, d.p, "Araç eğildi")
        d.p.set_lock(True)
        self.assertIsNone(d.ses.alarm_bitis)
        n._bildir(now + 60, d.p, "Araç eğildi")
        n.acik = False                                       # nöbet kapandı
        d.ses.adim(now + 60.1, 0.02)
        self.assertIsNone(d.ses.alarm_bitis)

    def test_kapaliysa_calmaz(self):
        d = self.arac()
        d.p.nobet._bildir(d.k.saat(), d.p, "Araç eğildi")
        self.assertIsNone(d.ses.alarm_bitis)


class Konus(Taban):
    PCM = base64.b64encode(b"\1\0" * 640).decode()

    def test_tek_telefon_sure_ve_bitis(self):
        d = self.arac()
        s, t = d.ses, d.k.saat()
        self.assertIsNone(s.konus(1, {"pcm": self.PCM}, t))
        self.assertIn("Başka", s.konus(2, {"pcm": self.PCM}, t))
        s.konus(2, {"bit": True}, t)
        self.assertTrue(s._konusan)
        for i in range(1, 740):
            s.konus(1, {"pcm": self.PCM}, t + i * 0.04)
        self.assertTrue(s._konusan)
        s.konus(1, {"pcm": self.PCM}, t + 29.9)
        s.adim(t + 30.1, 0.02)
        self.assertIsNone(s._konusan)
        self.assertEqual(s.k.konusma.d, b"")
        s.konus(1, {"pcm": self.PCM}, t + 40)
        s.adim(t + 40.7, 0.02)                               # telefon sustu
        self.assertIsNone(s._konusan)

    def test_bozuk_ses_alinmaz(self):
        d = self.arac()
        for x in (None, 5, "", "%%%", base64.b64encode(b"\0" * 9000).decode(), base64.b64encode(b"abc").decode()):
            self.assertTrue(d.ses.konus(1, {"pcm": x}, d.k.saat()), x)
        self.assertEqual(d.ses.k.konusma.d, b"")

    def test_hicbir_dosyaya_yazilmaz(self):
        for ad in ("arac_sesi.py", "ses_uretim.py"):
            with open(os.path.join(PI, ad), encoding="utf-8") as f:
                m = f.read()
            i = m.index("bas konuş" if ad == "arac_sesi.py" else "class Konusma")
            self.assertNotRegex(m[i:i + 2600], r"open\(|write|kayit\.yaz")


class Muzik(Isik):
    KIM = "telefon1"

    def ac(self):
        with mock.patch.object(self.m, "gosteri_engeli", return_value=None):
            y = self.m.mesaj({"is": "muzikAc", "kim": self.KIM, "acik": True})
        self.assertTrue(y["tamam"], y)

    def test_saniyede_uc_cakmayi_gecmez(self):
        """En kötü telefon: her iletide vuruş ve sıfırla yüz arasında sıçrayan düzey."""
        for q in range(40):                                  # eski ışığın her anında açılmış olsun
            with self.subTest(q=q):
                self.t += 0.0137
                self.m.muzik.dur()
                self.cakma()

    def cakma(self):
        self.ac()
        seri, m = [], self.m.muzik
        for i in range(150):
            t = self.t + i * 0.02
            m.veri(self.KIM, [100, 100, 100] if i % 2 else [0, 0, 0], True, t)
            m.adim(t, None)
            _, b = self.kare(t)
            seri.append((i * 0.02, max(max(c) for c in bolge(self.show, b, "tail", "v", "hood", "sill"))))
        self.t = t
        self.assertLessEqual(parlama(seri), 3)
        self.assertGreater(max(x for _, x in seri), 0.5)

    def test_kapatip_acmak_siniri_sifirlamaz(self):
        self.ac()
        m = self.m.muzik
        m.veri(self.KIM, [0, 0, 0], True, self.t + 0.9)      # ilk saniyede vuruş yok
        self.assertLess(m._vur, 0)
        m.veri(self.KIM, [0, 0, 0], True, self.t + 1.1)
        ilk = m._vur
        self.assertGreater(ilk, 0)
        m.dur()
        m.ac(self.KIM, self.t + 1.2)
        m.veri(self.KIM, [0, 0, 0], True, self.t + 1.5)
        self.assertEqual(m._vur, ilk)

    def test_fren_sinyal_dortlu_ve_kilit_ustun(self):
        self.ac()
        for ad, d in {"fren": {"brake": True}, "sinyal": {"sinyal": 1}, "dortlu": {"dortlu": True}, "asistan": {"stage": "stop"}}.items():
            a, b = self.kare(**d)
            self.assertTrue(a == b, ad)

    def test_telefon_susarsa_ve_arac_yururse_kapanir(self):
        self.ac()
        m = self.m.muzik
        m.adim(self.t + 1.9, None)
        self.assertTrue(m.acik)
        m.adim(self.t + 2.1, None)
        self.assertFalse(m.acik)
        self.ac()
        self.p.v = 0.5
        self.m.adim(self.t + 0.1)
        self.assertFalse(m.acik)
        self.assertEqual(m.neden, "Önce aracı durdur")

    def test_bozuk_ve_yabanci_veri(self):
        self.ac()
        m = self.m.muzik
        for v in (None, [1, 2], ["a", 1, 2], [float("nan"), 0, 0], [True, 0, 0]):
            self.assertFalse(m.veri(self.KIM, v, True, self.t))
        self.assertFalse(m.veri("baska", [1, 2, 3], True, self.t))
        self.assertTrue(m.veri(self.KIM, [1, 2, 3], False, self.t))


class Tablo(unittest.TestCase):
    def test_hoparlor_yoksa_istek_uygulanmaz(self):
        cfg = copy.deepcopy(bm.DEFAULTS)
        cfg["opsiyon"]["ses"] = False
        L = ozellik.ozellikler(cfg)
        for tur, d in (("korna", {}), *(("ses", {"is": x}) for x in ("duzey", "paket", "vites", "yavas", "cal", "alarm", "konus", "misafir"))):
            self.assertIn("eksik parça", ozellik.ret(L, tur, d) or "", (tur, d))
        cfg["opsiyon"]["ses"] = True
        L = ozellik.ozellikler(cfg)
        self.assertIsNone(ozellik.ret(L, "ses", {"is": "paket"}))


@unittest.skipUnless(TestClient, "aiohttp yok")
class Web(unittest.TestCase):
    def calistir(self, is_, ses=True):
        async def ana(dizin):
            cfg = copy.deepcopy(bm.DEFAULTS)
            cfg["leds"]["user_file"], cfg["opsiyon"]["ses"] = "/yok/yok.json", ses
            with mock.patch.dict(os.environ, {"ZIFYR_VERI": dizin}):
                app = bm.build_app(argparse.Namespace(sim=True, no_camera=True, no_gamepad=True, no_sound=True, debug_gamepad=False, size="640x480",
                                                      fps=24, flip=False, port=0, cert=None, key=None, yetkisiz=True), cfg)
                if app["pilot"].arac_sesi:
                    app["pilot"].arac_sesi.k = komut()
                async with TestClient(TestServer(app)) as c:
                    await is_(c, app)
        with tempfile.TemporaryDirectory() as dizin:
            asyncio.run(ana(dizin))

    async def bekle(self, ws, tur, sn=3.0):
        async def f():
            while True:
                d = await ws.receive_json()
                if d.get("type") == tur:
                    return d
        return await asyncio.wait_for(f(), sn)

    def test_sahip_sesi_yonetir(self):
        async def f(c, app):
            s, o = app["pilot"].arac_sesi, {"Origin": f"http://{c.server.host}:{c.server.port}"}
            ws = await c.ws_connect("/ws", headers=o)
            await ws.send_json({"type": "ses", "is": "oku"})
            d = await self.bekle(ws, "sesDurum")
            self.assertEqual([p["id"] for p in d["paketler"]], list(vites.PAKET))
            await ws.send_json({"type": "ses", "is": "paket", "deger": "dizel"})
            self.assertTrue((await self.bekle(ws, "sesYanit"))["tamam"])
            self.assertEqual(s.v["paket"], "dizel")
            await ws.send_json({"type": "korna", "on": True})
            await ws.send_json({"type": "ses", "is": "konus", "pcm": Konus.PCM})
            while not (await self.bekle(ws, "sesDurum"))["konusan"]:
                pass
            self.assertTrue(s.k.korna)
            t = await self.bekle(ws, "telemetry")
            self.assertIn("arabaSesi", t)
            await ws.close()
        self.calistir(f)

    def test_hoparlor_yokken_telemetri_ve_istek(self):
        async def f(c, app):
            self.assertIsNone(app["pilot"].arac_sesi)
            self.assertNotIn("arabaSesi", app["pilot"].telemetry())
            ws = await c.ws_connect("/ws", headers={"Origin": f"http://{c.server.host}:{c.server.port}"})
            await ws.send_json({"type": "korna", "on": True})
            self.assertIn("hoparlör", (await self.bekle(ws, "uyari"))["metin"])
            await ws.close()
        self.calistir(f, ses=False)

    def test_misafir_yalniz_kornaya_basar(self):
        from yetki import Oturum
        async def f(c, app):
            k, s = app["kapi"], app["pilot"].arac_sesi
            k.acik = Oturum("misafir", k.y.arac, tavan=0.15, sinir_ad="Garaj", kamera=False, bitis=k.y.saat() + 60)
            ws = await c.ws_connect("/ws", headers={"Origin": f"http://{c.server.host}:{c.server.port}"})
            self.assertTrue((await self.bekle(ws, "durum"))["korna"])
            await ws.send_json({"type": "ses", "is": "konus", "pcm": Konus.PCM[:400]})
            await ws.send_json({"type": "ses", "is": "duzey", "deger": 100})
            await ws.send_json({"type": "korna", "on": True})
            await self.bekle(ws, "durum")
            self.assertTrue(s.k.korna)
            self.assertIsNone(s._konusan)
            self.assertNotEqual(s.v["duzey"], 100)
            s.v["misafir"] = False
            self.assertFalse((await self.bekle(ws, "durum"))["korna"])
            await ws.close()
        self.calistir(f)


if __name__ == "__main__":
    unittest.main()
