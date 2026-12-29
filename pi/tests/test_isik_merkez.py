# -*- coding: utf-8 -*-
"""Durum ışıkları (isik_merkez.py, isik_anlam.py): ne zaman yanar, neye yol verir. Gerçek ışıkla denenmedi."""
import tempfile
import unittest

from tests.ortak import Kurulum, zifyr, surus
from tests import gerial_ortak

bm = zifyr()
import isik_anlam     # noqa: E402
import isik_merkez    # noqa: E402

DURUM = {"fren": {"brake": True, "v": 1.0}, "sinyal": {"sinyal": 1, "v": 1.0}, "dortlu": {"dortlu": True}, "geri": {"v": -0.3, "t": -0.1}, "far": {"head": True}}


def bolge(show, out, *ad):
    return [c for c, q in zip(out, show.px) if q[0] in ad]


def parlama(seri):
    """Bir parlaklık dizisindeki (saniye, değer) parlak çakmaların herhangi bir saniyedeki en çok sayısı.
    WCAG 2.3.1: karşıt iki değişim bir çakma; değişim en az %10 ve karanlık yanı 0,8'in altında."""
    don, son, yon = [], seri[0][1], 0
    for t, x in seri:
        if yon >= 0 and x < son - 0.1 or yon <= 0 and x > son + 0.1:
            yon = 1 if x > son else -1
            don.append((t, yon))
            son = x
        elif yon and (x - son) * yon > 0:
            son = x
    cik = [t for t, y in don if y < 0]
    return max((sum(t <= u < t + 1 for u in cik) for t in cik), default=0)


class Taban(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d = d.name
        self.t = 100.0
        self.k = k = Kurulum()
        self.p = bm.Pilot(k.cfg, bm.SimDrive(), k.link, bm.ParkArray(k.cfg, link=k.link), bm.Battery(None, k.cfg, True), bm.Turbine(k.cfg, enabled=False), None)
        self.show = self.p.show
        self.m = self.p.isik_merkez = isik_merkez.IsikMerkez(self.p, self.k.cfg, sim=True, saat=lambda: self.t, dizin=self.d)
        self.addCleanup(self.m.kayit.kapat)

    def kare(self, now=None, **kw):
        """Çizilen kare ve olmasaydı ne çizileceği."""
        now = self.t if now is None else now
        q = {"v": 0.0, "t": 0.0, "s": 0.0, "boost": False, "head": False, "locked": False, "stage": "free", "battery": "ok", "park": False,
             "brake": False, "rear_dist": None, "beep": None, "vmax": 4.4, **kw}
        temel = surus(bm, self.show, now, **q)
        return temel, self.m.isik(temel, self.show, q, now)


class Kendi(Taban):
    def test_fren_sinyal_dortlu_geri_ve_far_oldugu_gibi_kalir(self):
        self.m.kendi_acik = True
        for ad, d in DURUM.items():
            for i in range(80):
                a, b = self.kare(self.t + i * 0.05, **d)
                self.assertTrue(bolge(self.show, a, "v", "hood", "tail", "gill") == bolge(self.show, b, "v", "hood", "tail", "gill"), ad)
                self.assertTrue(bolge(self.show, a, "sill", "fin") != bolge(self.show, b, "sill", "fin"))

    def test_kalkis_isigi_ust_yazar(self):
        import kalkis
        import random
        self.m.kendi_acik = True
        k = kalkis.Kalkis(rastgele=random.uniform)
        k.baslat(self.t)
        a, b = self.kare(self.t + 2.0)
        x, y = (k.isik(z, self.show.px, self.t + 2.0, False) for z in (a, b))
        self.assertTrue(x != a)
        self.assertTrue(bolge(self.show, x, "v") == bolge(self.show, y, "v"))

    def test_on_uyari_hava_girisinde_kalir(self):
        self.m.kendi_acik = True
        for d in ({"stage": "brake"}, {"stage": "stop"}, {"stage": "slow"}, {"battery": "low"}):
            a, b = self.kare(self.t + 0.3, **d)
            self.assertTrue(bolge(self.show, a, "intake") == bolge(self.show, b, "intake"), d)

    def test_uyarida_ve_kilitte_sonmus(self):
        self.p.isaret = type("I", (), {"aktif": object()})()
        self.p.locked = False
        self.p.power.state = "on"
        ver = lambda: (self.m.adim(self.t), self.m.kendi_acik)[1]      # noqa: E731
        self.assertTrue(ver())
        for ac, kapa in ((lambda: self.p.yardim.dortlu.neden.update(carpma=1), self.p.yardim.dortlu.neden.clear),
                         (lambda: setattr(self.p, "locked", True), lambda: setattr(self.p, "locked", False)),
                         (lambda: setattr(self.p, "ariza", "x"), lambda: setattr(self.p, "ariza", None))):
            ac()
            self.assertFalse(ver())
            kapa()
            self.assertTrue(ver())
        self.p.isaret.aktif = None
        self.assertFalse(ver())

    def test_ana_anahtar_kapaliysa_yanmaz(self):
        self.m.kendi_acik = True
        self.show.user = {**self.show.user, "power": False}
        a, b = self.kare()
        self.assertIs(a, b)

    def test_yanip_sonmez_ve_akim_siniri_asilmaz(self):
        self.m.kendi_acik = True
        seri = []
        for i in range(500):
            now = self.t + i * 0.02
            _, b = self.kare(now)
            seri.append((now, sum(map(sum, bolge(self.show, b, "sill", "fin"))) / len(bolge(self.show, b, "sill", "fin"))))
            self.show.encode(b)
            for h in self.show.line_amps:
                self.assertLessEqual(h["amps"], h["max"] + 0.01)
        self.assertLessEqual(parlama(seri), 1)

    def test_hata_surusu_durdurmaz(self):
        self.p.isaret = type("I", (), {"aktif": property(lambda s: 1 / 0)})()
        self.m.adim(self.t)
        self.m.kendi_acik = True
        self.assertEqual(self.m.isik([(0, 0, 0)], None, {}, 0.0), [(0, 0, 0)])


class KendiGercek(unittest.TestCase):
    """Gerçek kipler: geri çıkma, takip ve çizgi takibi sürerken ışık yanar, kip bitince söner."""

    def test_geri_cikma(self):
        d = gerial_ortak.Dunya()
        self.addCleanup(d.kapat)
        d.p.isik_merkez = isik_merkez.IsikMerkez(d.p, d.cfg, sim=True, saat=d.k.saat)
        bak = lambda: (d.p.isik_merkez.adim(d.k.saat.t), d.p.isik_merkez.kendi_acik)[1]      # noqa: E731
        d.sur(10)
        d.ileri(gerial_ortak.duz, 2.0)
        self.assertFalse(bak())
        d.bas()
        d.sur(3.0, None)
        self.assertLess(d.v, -0.1)
        self.assertTrue(bak())
        d.tut = False
        d.sur(2.0)
        self.assertFalse(bak())


class Pil(Taban):
    def setUp(self):
        super().setUp()
        self.p.battery.pct, self.p.battery.state = 60, "ok"

    def dolu(self, out):
        """Stop bandında soldan sağa yanan pikseller."""
        q = sorted((x[4], sum(c)) for c, x in zip(out, self.show.px) if x[0] == "tail")
        return [u for u, k in q if k > 0.3], [u for u, k in q if k <= 0.3]

    def goster(self, sn=1.0, **kw):
        self.assertIsNone(self.m.pil_goster(self.t))
        return self.kare(self.t + sn, **kw)

    def test_soldan_saga_oran_kadar(self):
        for pct in (100, 60, 35, 5):
            self.p.battery.pct = pct
            yan, son = self.dolu(self.goster(1.0)[1])
            self.assertAlmostEqual(len(yan) / (len(yan) + len(son)), pct / 100, delta=0.06)
            self.assertTrue(not yan or not son or max(yan) < min(son))

    def test_dort_saniyede_soner(self):
        self.goster()
        self.t += 3.9
        self.m.adim(self.t)
        self.assertIsNotNone(self.m.pil_t)
        self.t += 0.2
        self.m.adim(self.t)
        self.assertIsNone(self.m.pil_t)
        a, b = self.kare()
        self.assertIs(a, b)

    def test_stop_bandinin_isi_ustun(self):
        for ad, d in {**DURUM, "park": {"park": True}, "stage": {"stage": "stop"}}.items():
            if ad == "far":
                continue
            a, b = self.goster(1.0, **d)
            self.assertTrue(bolge(self.show, a, "tail") == bolge(self.show, b, "tail"), ad)
            self.t += 10

    def test_neden_gosterilmez(self):
        g = lambda: self.m.pil_goster(self.t)      # noqa: E731
        self.p.battery.pct = None
        self.assertEqual(g(), "Pil ölçülmüyor")
        self.p.battery.pct = 50
        self.p.v = 0.5
        self.assertEqual(g(), "Önce aracı durdur")
        self.p.v = 0.0
        self.p.yardim.dortlu.neden["carpma"] = 1
        self.assertIn("Uyarı ışığı", g())
        self.p.yardim.dortlu.neden.clear()
        self.assertIsNone(g())
        self.p.v = 0.5
        self.m.adim(self.t)
        self.assertIsNone(self.m.pil_t)

    def test_az_pil_yavas_soluklasir(self):
        for pct in (100, 15):
            self.p.battery.pct = pct
            self.t += 10
            self.assertIsNone(self.m.pil_goster(self.t))
            seri = [(self.t + i * 0.02, sum(map(sum, bolge(self.show, self.kare(self.t + i * 0.02)[1], "tail")))) for i in range(199)]
            en = max(x for _, x in seri)
            self.assertLessEqual(parlama([(t, x / en) for t, x in seri]), 2)

    def test_govdeye_dokunma(self):
        def ver(d, n=1):
            for _ in range(n):
                self.t += 0.01
                self.m.imu(self.t, {"ax": 0.0, "ay": 0.0, "az": 1.0, **d})
        self.m.adim(self.t)
        ver({}, 200)
        ver({"az": 1.6}, 2)
        ver({}, 20)
        self.assertIsNone(self.m.pil_t)
        ver({}, 30)
        self.assertIsNotNone(self.m.pil_t)
        self.m.pil_t = None
        ver({}, 200)
        for _ in range(30):                                  # kaldırıp taşıma: uzun süren sarsıntı
            ver({"az": 1.5}, 4)
            ver({"ax": 0.4}, 4)
        ver({}, 100)
        self.assertIsNone(self.m.pil_t)
        self.m.mesaj({"is": "ayar", "ad": "dokun", "acik": False})
        ver({}, 200)
        ver({"az": 1.6}, 2)
        ver({}, 60)
        self.assertIsNone(self.m.pil_t)
        self.m.kayit.bosalt()
        self.assertFalse(isik_merkez.IsikMerkez(self.p, self.k.cfg, dizin=self.d).v["ayar"]["dokun"])


class RenkGerekmez(Taban):
    """Anlamlar renksiz de ayrılır, uyarılar saniyede üçten çok çakmaz."""

    def seri(self, zone, sn=6.0, **kw):
        """Yalnız parlaklık: her piksel için zaman içindeki en büyük kanal."""
        return [[max(c) for c in bolge(self.show, self.kare(self.t + i * 0.02, **kw)[1], zone)] for i in range(int(sn / 0.02))]

    def bicim(self, zone, **kw):
        """Renksiz özet: aynı anda yanan oranın en küçüğü ve en büyüğü, saniyedeki çakma sayısı."""
        s = self.seri(zone, **kw)
        en = max(map(max, s)) or 1.0
        oran = [round(sum(x > 0.5 * en for x in k) / len(k), 2) for k in s]
        return min(oran), max(oran), parlama([(i * 0.02, sum(k) / len(k) / en) for i, k in enumerate(s)])

    def test_hava_girisi_uyarilari_bicimden_ayrilir(self):
        b = [self.bicim("intake", stage="stop"), self.bicim("intake", stage="slow"), self.bicim("intake", battery="low")]
        self.m.kendi_acik = True
        b.append(self.bicim("intake"))
        self.assertEqual(len(set(b)), 4, b)

    def test_kendi_cizgisi_kesik(self):
        self.m.kendi_acik = True
        lo, hi, n = self.bicim("sill")
        self.assertTrue(0.3 < hi < 0.75, hi)                 # hiçbir an boydan boya dolmaz
        self.assertLessEqual(n, 1)

    def test_park_en_yakinda_yanip_soner(self):
        uzak, yakin = self.bicim("hood", park=True, rear_dist=0.25), self.bicim("hood", park=True, rear_dist=0.12)
        self.assertEqual(uzak[2], 0)
        self.assertEqual(yakin[2], 2)

    def test_uyarilar_saniyede_ucten_cok_cakmaz(self):
        for zone, kw in (("intake", {"stage": "brake"}), ("intake", {"battery": "low"}), ("hood", {"park": True, "rear_dist": 0.1}),
                         *(("tail", {"park": True, "beep": b}) for b in (0, 0.12, 0.2, 0.4, 0.6)), ("tail", {"dortlu": True}), ("v", {"dortlu": True})):
            s = self.seri(zone, **kw)
            for n in range(len(s[0])):
                self.assertLessEqual(parlama([(i * 0.02, k[n]) for i, k in enumerate(s)]), 3, (zone, kw, n))

    def test_ayirt_secenegi_yalniz_kendi_rengini_degistirir(self):
        self.m.kendi_acik = True
        _, a = self.kare(brake=True, sinyal=1)
        self.m.mesaj({"is": "ayar", "ad": "ayirt", "acik": True})
        _, b = self.kare(brake=True, sinyal=1)
        self.assertTrue(bolge(self.show, a, "sill") != bolge(self.show, b, "sill"))
        self.assertTrue(bolge(self.show, a, "tail", "v", "hood") == bolge(self.show, b, "tail", "v", "hood"))


class Ad(Taban):
    def ver(self, ad):
        y = self.m.mesaj({"is": "ad", "ad": ad})
        return y["yazi"]

    def test_duzeltir_ve_her_yerde_gorunur(self):
        import ozellik
        self.assertIsNone(self.ver("  Gece \u200b  Kuşu\n "))
        self.assertEqual(self.m.v["ad"], "Gece Kuşu")
        self.assertEqual(ozellik.ozet(self.p.cfg)["ad"], "Gece Kuşu")
        self.assertEqual(self.m.telemetri()["isik"]["ad"], "Gece Kuşu")
        self.m.kayit.bosalt()
        k = Kurulum()
        yeni = isik_merkez.IsikMerkez(self.p, k.cfg, dizin=self.d)
        self.assertEqual((k.cfg["kimlik"]["ad"], yeni.profil_ad), ("Gece Kuşu", "Zifyr"))
        self.assertIsNone(self.ver(""))
        self.assertEqual(self.p.cfg["kimlik"]["ad"], "Zifyr")

    def test_gercek_plaka_ve_bozuk_ad_olmaz(self):
        for ad in ("34 ABC 123", "06-ab-1234", "34ABC12", "35 İZ 100"):
            self.assertIn("plakaya", self.ver(ad), ad)
        self.assertIn("20", self.ver("a" * 21))
        self.assertIn("harf", self.ver("123"))
        self.assertIn("okunamadı", self.ver(5))
        for ad in ("Deniz 34", "R2 D2", "Şimşek", "O'Neil-7"):
            self.assertIsNone(self.ver(ad), ad)

    def test_burun_ekrani(self):
        self.p.power.state, self.p.locked = "on", False
        self.k.ilerle(1.0)
        self.assertEqual((self.p.zones.drive_lock(), self.p.zones.dtc_list()), ([], []))
        self.assertIsNone(self.m.ekran(self.t))              # ad verilmemiş araçta ekran eskisi gibi
        self.ver("Üçgözlü Şimşekçığ öğ")
        s = self.m.ekran(self.t)
        self.assertEqual(len(s), 4)
        self.assertLessEqual(len(s[0].encode()), 28)
        self.assertTrue("Üçgözlü Şimşekçığ öğ".startswith(s[0]))
        self.p.locked = True
        self.assertIsNone(self.m.ekran(self.t))              # KİLİTLİ yazısı üstün
        self.p.locked = False
        self.p.v = 1.0
        self.assertIsNone(self.m.ekran(self.t))
        self.p.v = 0.0
        self.assertIsNone(self.m.ekran(self.t + 9))


class RuhHali(Taban):
    def setUp(self):
        super().setUp()
        p = self.p
        p.locked, p.power.state, p.battery.pct, p.battery.state, p.show.wake_at = False, "on", 80, "ok", 0.0
        p.zone_hold, p.zones = [], None
        self.tur = []
        p.isaret = type("I", (), {"aktif": None, "tur": type("T", (), {"turlar": self.tur})()})()
        self.assertFalse(p.konfor.selam_engeli(self.t))

    def yuru(self, sn, **kw):
        for k, v in kw.items():
            setattr(self.p, k, v)
        ad = []
        for _ in range(int(round(sn / 0.02))):
            self.t += 0.02
            self.m.adim(self.t)
            if self.m.ruh.ad and (not ad or ad[-1] != self.m.ruh.ad):
                ad.append(self.m.ruh.ad)
        return ad

    def test_engelde_durunca_saskin(self):
        self.yuru(1, v=1.0)
        self.assertEqual(self.yuru(0.5, _shown="stop"), [])
        self.assertEqual(self.yuru(2, v=0.0), [])            # uyarı sürerken susar
        self.assertEqual(self.yuru(2, _shown="free"), ["saskin"])
        self.assertIsNone(self.m.ruh.ad)

    def test_en_iyi_turda_mutlu_ve_seyrek(self):
        self.tur.append(10.0)
        self.yuru(1, v=1.0)
        self.tur.append(9.0)
        self.assertEqual(self.yuru(5), [])                   # yürürken yok
        self.assertEqual(self.yuru(5, v=0.0), ["mutlu"])
        self.tur.append(8.0)
        self.assertEqual(self.yuru(14), [])                  # 20 sn geçmedi
        self.assertEqual(self.yuru(8), ["mutlu"])
        self.tur.append(12.0)                                # yavaş tur
        self.assertEqual(self.yuru(40), [])

    def test_pil_azalinca_yorgun_bir_kez(self):
        self.p.battery.pct = 22
        self.assertEqual(self.yuru(5), [])                   # hiç sürülmedi
        self.yuru(1, v=1.0)
        self.assertEqual(self.yuru(60, v=0.0), ["yorgun"])

    def test_uyarida_yok_gelirse_kesilir(self):
        def ver():
            return self.m.mesaj({"is": "ruh", "ad": "mutlu"})["tamam"]
        for ad, v, eski in (("ariza", "x", None), ("locked", True, False), ("_shown", "brake", "free"), ("service", True, False)):
            self.assertTrue(ver())
            self.yuru(0.1)
            self.assertEqual(self.m.ruh.ad, "mutlu")
            self.yuru(0.04, **{ad: v})
            self.assertIsNone(self.m.ruh.ad, ad)
            self.assertFalse(ver(), ad)
            setattr(self.p, ad, eski)

    def test_kapaliyken_yok(self):
        self.m.mesaj({"is": "ayar", "ad": "ruh", "acik": False})
        self.yuru(0.5, v=1.0, _shown="stop")
        self.assertEqual(self.yuru(5, v=0.0, _shown="free"), [])

    def test_ifadeler_kisa_ayri_ve_cakmaz(self):
        import isik_anlam as A
        kare = set()
        for ad, sure in A.RUH.items():
            self.assertLessEqual(sure, 2.0)
            self.m.ruh.baslat(ad, self.t)
            s = [self.kare(self.t + i * 0.02) for i in range(int(sure / 0.02))]
            for a, b in s:
                self.assertTrue(bolge(self.show, a, "tail", "intake", "sill", "fin", "gill") == bolge(self.show, b, "tail", "intake", "sill", "fin", "gill"))
            for zone in ("v", "hood"):
                L = [bolge(self.show, b, zone) for _, b in s]
                for n in range(len(L[0])):
                    self.assertLessEqual(parlama([(i * 0.02, max(k[n])) for i, k in enumerate(L)]), 3, (ad, zone))
            kare.add(tuple(round(max(c), 1) for c in bolge(self.show, s[len(s) // 2][1], "v")))
            a, b = self.kare(self.t + 0.5, brake=True)
            self.assertTrue(a == b)
        self.assertEqual(len(kare), 3)


class Paket(Taban):
    def setUp(self):
        super().setUp()
        import json
        self.show.user_path = __import__("pathlib").Path(self.d) / "leds.json"
        self.addCleanup(bm.disk.bosalt)                       # yazma, klasör silinmeden bitsin
        self.json = json

    def ver(self, is_, **k):
        y = self.m.mesaj({"is": is_, **k})
        return y["yazi"] if not y["tamam"] else None

    def test_hazir_paketler_secilir_ve_uyarilari_degistirmez(self):
        temel = {}
        for ad, d in {**DURUM, "stage": {"stage": "stop"}, "acil": {"stage": "brake", "brake": True}}.items():
            a, _ = self.kare(self.t + 2.0, **d)
            temel[ad] = a
        for x in self.m.paketler.hazir:
            self.assertIsNone(self.ver("paket", id=x["id"]))
            self.assertEqual(self.m.durum()["paket"], x["id"])
            self.assertTrue(self.show.user["safety"])
            self.show.user = {**self.show.user, "bright": 1.0}         # yalnız renk ve biçim karşılaştırılır
            for ad, zone in (("fren", "tail"), ("dortlu", "v"), ("stage", "intake"), ("geri", "tail")):
                _, b = self.kare(self.t + 2.0, **{**DURUM, "stage": {"stage": "stop"}}[ad])
                for q, c, k in zip(self.show.px, temel[ad], b):
                    if q[0] == zone and (ad != "dortlu" or q[3] > bm.V_SPLIT) and (ad != "geri" or abs(q[4]) < 0.25):
                        self.assertEqual(c, k, (x["id"], ad))

    def test_uyariya_benzeyen_gorunum_duzeltilir(self):
        u = self.show.temizle({"safety": False, "zones": {"v": {"color": "#0020ff", "fx": "blink"}, "tail": {"color": "#00ff00", "fx": "cycle"},
                                                          "sill": {"color": "#1040ff", "fx": "chase"}, "fin": {"color": "#ff0000", "fx": "scan"}}, "px": {self.show.keys[0]: "#0000ff"}})
        self.show.user = u
        self.assertIsNone(self.ver("paketEkle", ad="Mavi"))
        z = self.show.user["zones"]
        self.assertEqual((z["v"]["color"], z["tail"]["color"], self.show.user["safety"], self.show.user["px"]), ("#fff1e0", "#ff1408", True, {}))
        self.assertFalse({q["fx"] for q in z.values()} & {"blink", "cycle", "chase", "scan"})

    def test_kaydet_sil_geri_al_ve_kalici(self):
        self.assertIsNone(self.ver("sarjIsik", renk="yesil"))
        self.assertIsNone(self.ver("paketEkle", ad="Deniz"))
        self.assertIn("var", self.ver("paketEkle", ad="deniz"))
        self.assertIn("ad ver", self.ver("paketEkle", ad=" "))
        self.assertEqual(self.m.durum()["paket"], "k1")
        self.assertIsNone(self.ver("paketSil", id="k1"))
        self.assertEqual((self.m.v["paketler"], self.m.durum()["geri"]), ([], "Deniz"))
        self.assertIsNone(self.ver("paketGeri"))
        self.m.kayit.bosalt()
        yeni = isik_merkez.IsikMerkez(self.p, self.k.cfg, dizin=self.d)
        self.assertEqual([(x["ad"], x["sarj"]) for x in yeni.v["paketler"]], [("Deniz", "yesil")])
        for i in range(isik_merkez.isik_paket.EN_COK - 1):
            self.assertIsNone(self.ver("paketEkle", ad=f"Ek {i}"))
        self.assertIn("önce birini sil", self.ver("paketEkle", ad="Fazla"))

    def test_sarj_cizgisi_dolar_uyariya_yol_verir(self):
        self.p.locked, self.p.battery.pct, self.p.battery.state = False, 50, "ok"
        self.ver("sarjIsik", renk="beyaz")
        a, b = self.kare()
        self.assertIs(a, b)
        self.p.charge = {"plugged": True, "state": "charging"}
        a, b = self.kare()
        yan = [q[3] for q, c in zip(self.show.px, b) if q[0] == "sill" and max(c) > 0.2]
        self.assertAlmostEqual(max(yan), 0.5, delta=0.08)
        self.assertTrue(bolge(self.show, a, "v", "tail") == bolge(self.show, b, "v", "tail"))
        self.p.charge["state"] = "fault"
        a, b = self.kare()
        self.assertIs(a, b)


class KampLambasi(Taban):
    def setUp(self):
        super().setUp()
        p = self.p
        p.locked, p.power.state, p.battery.pct, p.battery.state = False, "on", 60, "ok"
        self.uzak = {}
        p.sonar.list = lambda: [{"id": k, "d": d, "st": "ok"} for k, d in self.uzak.items()]

    def ver(self, **k):
        return self.m.mesaj({"is": "kamp", **k})["yazi"]

    def ilerle(self, sn):
        for _ in range(int(round(sn / 0.02))):
            self.t += 0.02
            self.m.adim(self.t)
        return self.m.kamp.duzey

    def test_yanar_kisilir_yaklasinca_parlar(self):
        self.uzak = {"duvar": 0.6}
        self.assertIsNone(self.ver(acik=True))
        self.assertAlmostEqual(self.ilerle(1), 1.0)
        _, b = self.kare()
        self.assertTrue(all(c[0] > c[1] > c[2] > 0 for c in bolge(self.show, b, "v", "hood", "gill", "sill")))      # sıcak beyaz
        self.assertAlmostEqual(self.ilerle(35), 0.3)         # duran duvar parlak tutmaz
        self.uzak["insan"] = 0.8
        self.assertAlmostEqual(self.ilerle(1), 1.0)
        self.assertAlmostEqual(self.ilerle(35), 0.3)
        self.uzak["insan"] = 0.5
        self.assertAlmostEqual(self.ilerle(1), 1.0)
        self.assertIsNone(self.ver(yaklas=False))
        self.assertAlmostEqual(self.ilerle(60), 1.0)

    def test_pil_siniri(self):
        self.assertIsNone(self.ver(sinir=30))
        self.p.battery.pct = 34
        self.assertIn("%35", self.ver(acik=True))
        self.p.battery.pct = 35
        self.assertIsNone(self.ver(acik=True))
        self.ilerle(1)
        self.p.battery.pct = 30
        self.ilerle(0.1)
        self.assertFalse(self.m.kamp.acik)
        self.assertIn("pil azaldı", self.p.notice[0])

    def test_kapatan_nedenler(self):
        for ad, ac, kapa in (("araç", lambda: self.p.inp.update(t=0.3), lambda: self.p.inp.update(t=0.0)),
                             ("şarj", lambda: setattr(self.p, "charge", {"plugged": True, "state": "charging"}), lambda: setattr(self.p, "charge", None)),
                             ("uyarı", lambda: self.p.yardim.dortlu.neden.update(carpma=1), self.p.yardim.dortlu.neden.clear),
                             ("bakım", lambda: setattr(self.p, "service", True), lambda: setattr(self.p, "service", False))):
            self.assertIsNone(self.ver(acik=True), ad)
            ac()
            self.assertIsNotNone(self.ver(acik=True), ad)
            self.ilerle(0.04)
            self.assertFalse(self.m.kamp.acik, ad)
            self.assertIn(ad, self.p.notice[0])
            kapa()
        self.p.battery.pct = None
        self.assertIn("ölçülmüyor", self.ver(acik=True))

    def test_fren_ve_dortlu_ustun(self):
        self.ver(acik=True)
        self.ilerle(1)
        for d in ({"brake": True}, {"dortlu": True}, {"sinyal": 1}):
            a, b = self.kare(**d)
            self.assertTrue(bolge(self.show, a, "v", "tail") == bolge(self.show, b, "v", "tail"))

    def test_unutma_kapatmaz_ve_sure_tahmini(self):
        son = []
        self.p.koruma = type("K", (), {"unutma": type("U", (), {"durum": "bekliyor", "etkin": staticmethod(son.append)})()})()
        self.ver(acik=True)
        self.ilerle(1)
        self.assertTrue(son)
        az = self.m.durum()["kamp"]["saat"]
        self.assertTrue(0.8 < az < 4, az)
        self.ver(parlak=1.0, yaklas=False)
        self.assertLess(self.m.durum()["kamp"]["saat"], az)
        self.show.encode(self.kare()[1])
        self.assertTrue(all(h["amps"] <= h["max"] + 0.01 for h in self.show.line_amps))


if __name__ == "__main__":
    unittest.main()
