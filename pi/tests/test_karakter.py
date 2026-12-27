# -*- coding: utf-8 -*-
"""Sürüş karakteri: sınırların yalnız altına inme, STOP / kilit / asistan freninin değişmemesi, geçiş, zemine göre durma, saklama.
Çalıştır:  python3 -m unittest tests.test_karakter"""
import json
import math
import os
import random
import tempfile
import unittest

from tests.ortak import PI, ayar, zifyr
from tests.test_park_asistan import SahteZaman, olc

bm = zifyr()
kr = bm.karakter
DT = 0.02


class Arac:
    """Pilot + ışın izleme. mu verilirse tekerleğin yere aktarabildiği ivme ± mu·g ile sınırlanır (kaygan zemin)."""

    def __init__(self, ad="normal", mod=2, bosluk=None, yon=1, mu=None, asistan=True):
        _, self.cfg = ayar()
        self.cfg["leds"]["transport"] = "esp32"
        self.cfg["park"]["auto"] = False
        self.dizi = bm.ParkArray(self.cfg, sim=True)
        self.p = bm.Pilot(self.cfg, bm.SimDrive(), bm.NullLights(), self.dizi, bm.Battery(None, self.cfg, True), bm.Turbine(self.cfg, enabled=False))
        p, g = self.p, self.cfg["geometry"]
        p.armed_at, p.assist, self.x = 0.0, asistan, 0.0
        p.set_mode(index=mod)
        p.bosta("ws")                                           # kumanda boş gazı gösterdi
        if ad != "normal":
            p.karakter.sec(ad, 0.0)
            p.karakter.adim(bm.time.t, DT, p)                    # geçiş araç dururken bitsin
            assert p.karakter._t0 is None
        self.duvar = None if bosluk is None else g["front_m"] + bosluk if yon > 0 else -g["rear_m"] - bosluk

        def olcum(v, dt):
            self.x += v * dt
            e = [] if self.duvar is None else [("d", self.duvar - self.x, -2.0, self.duvar - self.x, 2.0)]
            self.dizi.set({u["id"]: olc(u, e) for u in self.cfg["sonars"]} if e else {u["id"]: None for u in self.cfg["sonars"]})
        self.dizi.sim_step = olcum
        if mu:
            model = p._model_speed

            def kaygan(dt, once):
                return max(once - mu * 9.81 * dt, min(once + mu * 9.81 * dt, model(dt, once)))
            p._model_speed = kaygan

    def adim(self, t, s=0.0, boost=False):
        bm.time.t += DT
        self.p.command("ws", t, s, boost)
        self.p.tick(DT)
        self.p.apply()
        return self.p.out_t


class Taban(unittest.TestCase):
    def setUp(self):
        self.gercek, bm.time = bm.time, SahteZaman()
        self.addCleanup(lambda: setattr(bm, "time", self.gercek))


class Sinirlar(Taban):
    def test_normal_eski_davranisin_aynisi(self):
        """Karakter kancaları hiç yokmuş gibi çalışan pilotla bire bir aynı çıkış."""
        r = random.Random(3)
        a, b = Arac(bosluk=9.0), Arac(bosluk=9.0)
        b.p.karakter.surus = lambda out, t, s, limit, now, p: (out, s)
        b.p.karakter.adim, b.p.karakter.sinir = lambda *_: None, lambda x: x
        t = s = 0.0
        for i in range(1500):
            if i % 25 == 0:
                t, s, boost = r.uniform(-1, 1), r.uniform(-1, 1), r.random() < 0.3
            a.adim(t, s, boost)
            bm.time.t -= DT
            b.adim(t, s, boost)
            self.assertEqual((a.p.out_t, a.p.out_s, a.p.v), (b.p.out_t, b.p.out_s, b.p.v))

    def test_hicbir_karakter_siniri_asmaz(self):
        """Rastgele komut, mod, turbo, park ve sürerken karakter değişimi: gaz, o anki sınır × komuttan büyük olamaz."""
        for tohum in range(6):
            r = random.Random(tohum)
            a = Arac(asistan=tohum % 2 == 0, mod=0)
            t = s = 0.0
            boost = False
            for i in range(2500):
                if r.random() < 0.05:
                    t, s, boost = r.uniform(-1, 1), r.uniform(-1, 1), r.random() < 0.3
                if r.random() < 0.01:
                    a.p.karakter.sec(r.choice(kr.SIRA), bm.time.t)
                if r.random() < 0.01:
                    a.p.set_mode(index=r.randrange(3))
                if r.random() < 0.005:
                    a.p.park = not a.p.park
                out = a.adim(t, s, boost)
                ust = a.p._limit(boost)
                rev = a.cfg["reverse_limit"]
                if a.p.park:
                    ust, rev = min(ust, a.cfg["park"]["forward_limit"]), min(rev, a.cfg["park"]["reverse_limit"])
                if a.p.esc_fwd and a.p.v > 0.3:                  # ileri giderken eksi gaz frendir: park tavanı freni zayıflatmaz
                    rev = a.cfg["reverse_limit"]
                self.assertLessEqual(out, max(0.0, t) * ust + 1e-9)
                self.assertGreaterEqual(out, min(0.0, t) * rev - 1e-9)
                self.assertLessEqual(abs(a.p.karakter._s), abs(s) + 1e-9)

    def test_her_karakter_her_modda_mod_sinirinin_altinda(self):
        for ad in kr.SIRA:
            for mod, m in enumerate(bm.DEFAULTS["modes"]):
                a = Arac(ad, mod=mod, asistan=False)
                hiz = 0.0
                for _ in range(400):
                    self.assertLessEqual(a.adim(1.0), m["limit"] + 1e-9)
                    hiz = max(hiz, a.p.v)
                ust = kr.KARAKTERLER[ad]["ust"]
                self.assertLessEqual(hiz, min(m["limit"] * 8.0, ust or 99) + 0.01, (ad, m["name"]))

    def test_ayar_siniri_gevsetemez(self):
        for d in ({"normal": {"ust": 2}}, {"eco": {"egri": 0.5}}, {"eco": {"egri": True}}, {"yaris": {}}, {"eco": {"hiz": 1}}, {"kaygan": {"asistan": {"brake_max": 0.1}}}):
            with self.assertRaises(ValueError):
                kr.tablo(d)
        self.assertEqual(kr.tablo({"kaygan": {"asistan": {"firm_mps2": 1.2}}})["kaygan"]["asistan"]["firm_mps2"], 1.2)
        # Zemin tablosu config'teki daha sıkı değeri gevşetmez
        a = kr.guvenli({"stop_m": 0.5, "firm_mps2": 1.0, "soft_mps2": 3.0, "warn_m": 1.2}, kr.KARAKTERLER["kaygan"]["asistan"])
        self.assertEqual((a["stop_m"], a["firm_mps2"], a["soft_mps2"], a["warn_m"]), (0.5, 1.0, 0.8, 1.4))


class Durdurma(Taban):
    def test_stop_ilk_cevrimde_keser(self):
        for ad in kr.SIRA:
            for t in (1.0, -1.0):
                a = Arac(ad, asistan=False)
                for _ in range(150):
                    a.adim(t, 1.0)
                self.assertGreater(abs(a.p.v), 0.5)
                a.p.toggle("lock")
                self.assertEqual((a.p.out_t, a.p.out_s), (-0.5 if t > 0 else 0.0, 0.0), ad)      # ileri giderken STOP fren yapar

    def test_gazi_birakma_ve_tam_fren_yumusamaz(self):
        for ad in kr.SIRA:
            a = Arac(ad, asistan=False)
            for _ in range(200):
                a.adim(1.0)
            self.assertEqual(a.adim(0.0), 0.0, ad)
            for _ in range(20):
                a.adim(1.0)
            self.assertAlmostEqual(a.adim(-1.0), -a.cfg["reverse_limit"], places=6, msg=ad)
            self.assertAlmostEqual(a.adim(-0.92), -0.92 * a.cfg["reverse_limit"], places=6, msg=ad)

    def test_stop_mesafesi_normalden_uzun_degil(self):
        """Aynı hızdan STOP: durma yolu dört karakterde de aynı; tam gazdan STOP'ta karakterler daha kısa yolda durur."""
        yollar = {}
        for ad in kr.SIRA:
            a = Arac(ad, asistan=False)
            for _ in range(500):
                a.adim(1.0)
            a.p.toggle("lock")
            x = a.x
            a.p.v = 1.5
            for _ in range(400):
                a.adim(1.0)
            self.assertEqual(a.p.v, 0.0)
            yollar[ad] = round(a.x - x, 4)
        self.assertEqual(len(set(yollar.values())), 1, yollar)

    def test_asistan_freni_karakterden_gecmez(self):
        for ad in kr.SIRA:
            a = Arac(ad)
            for _ in range(150):
                a.adim(1.0)
            a.p.pa.stage, a.p.pa.brake = "stop", 0.8
            a.p.apply()
            self.assertAlmostEqual(a.p.out_t, -0.8, places=6, msg=ad)

    def test_kapat_ayri_ve_ayni(self):
        for ad in kr.SIRA:
            a = Arac(ad, asistan=False)
            for _ in range(200):
                a.adim(1.0)
            self.assertEqual(a.p.power_press(), "stopping")
            self.assertEqual(a.p.out_t, -0.5, ad)

    def test_geri_vitese_her_karakterde_gecilir(self):
        for ad in kr.SIRA:
            a = Arac(ad)
            for _ in range(100):
                a.adim(-0.6)
            self.assertFalse(a.p.esc_fwd, ad)
            self.assertLess(a.p.v, -0.2, ad)
            for _ in range(150):
                a.adim(0.6)
            self.assertTrue(a.p.esc_fwd, ad)
            self.assertGreater(a.p.v, 0.2, ad)


class Gecis(Taban):
    def en_buyuk_adim(self, bas, son, t=1.0):
        a = Arac(bas, asistan=False)
        for _ in range(500):
            a.adim(t)
        v0, once, en = a.p.v, a.p.out_t, 0.0
        a.p.karakter.sec(son, bm.time.t)
        for _ in range(400):
            out = a.adim(t)
            en, once = max(en, abs(out - once)), out
        self.assertIsNone(a.p.karakter._t0, (bas, son))
        return en, v0, a.p.v

    def test_surerken_degisince_sicrama_yok(self):
        for bas in kr.SIRA:
            for son in kr.SIRA:
                if bas != son:
                    for t in (1.0, 0.5):
                        en, _, _ = self.en_buyuk_adim(bas, son, t)
                        self.assertLess(en, 0.012, (bas, son, t))        # çevrim başına ≤ %1,2 güç: tam gazdan geçiş ≈ 1 sn

    def test_hiz_yeni_ust_sinira_oturur(self):
        _, v0, v1 = self.en_buyuk_adim("normal", "kaygan")
        self.assertGreater(v0, 4.0)
        self.assertAlmostEqual(v1, 1.8, delta=0.05)

    def test_asistan_hemen_guvenliye_gevseme_sonra(self):
        a = Arac("normal", mod=0)
        for _ in range(100):
            a.adim(1.0)
        a.p.karakter.sec("kaygan", bm.time.t)
        self.assertEqual(a.p.pa.a["stop_m"], 0.35)
        for _ in range(100):
            a.adim(1.0)
        a.p.karakter.sec("normal", bm.time.t)
        self.assertEqual((a.p.pa.a["stop_m"], a.p.karakter.pay), (0.35, 0.2))
        for _ in range(100):
            a.adim(1.0)
        self.assertEqual((a.p.pa.a, a.p.karakter.pay), (a.cfg["assist"], 0.0))
        self.assertAlmostEqual(a.p.pa.v_safe, 3.55, delta=0.05)


class Zemin(Taban):
    def sur(self, ad, mu, bosluk=6.0, mod=2, yon=1):
        a = Arac(ad, mod=mod, bosluk=bosluk, mu=mu, yon=yon)
        fren_basi = None
        for _ in range(900):
            a.adim(1.0 * yon)
            if fren_basi is None and a.p.pa.brake > 0.05:
                fren_basi = bosluk - abs(a.x)
        return bosluk - abs(a.x), fren_basi, a

    def test_kaygan_zeminde_normal_carpar_kaygan_durur(self):
        self.assertLess(self.sur("normal", 0.15)[0], 0.0)
        for mu in (0.15, 0.2, 0.3, None):
            kalan, _, a = self.sur("kaygan", mu)
            self.assertGreater(kalan, 0.10, mu)
            self.assertEqual(a.p.v, 0.0)

    def test_kaygan_ayni_hizda_daha_erken_yavaslar(self):
        """Aynı hız, aynı engel: asistan kaygan zeminde daha uzaktayken devreye girer."""
        ilk = {}
        for ad in ("normal", "kaygan", "hali"):
            a = Arac(ad)
            pa, basla = a.p.pa, None
            for i in range(150, 0, -1):
                dizi = [dict(u, g=bm.park_group(u), d=d, st="ok" if d else "clear") for u in a.cfg["sonars"]
                        for d in (olc(u, [("d", 0.455 + i / 100, -2, 0.455 + i / 100, 2)]),)]
                if pa.step(DT, dizi, 1.2, 0.0, 1, 0.55, True) in ("brake", "stop"):
                    basla = i / 100
                    break
            ilk[ad] = basla
        self.assertGreater(ilk["kaygan"], ilk["normal"] + 0.2, ilk)
        self.assertGreaterEqual(ilk["hali"], ilk["normal"], ilk)

    def test_park_ve_geri(self):
        for yon in (1, -1):
            for ad in kr.SIRA:
                kalan, _, a = self.sur(ad, 0.2 if ad == "kaygan" else None, bosluk=2.0, mod=0, yon=yon)
                self.assertGreater(kalan, 0.15, (ad, yon))
        a = Arac("kaygan")
        a.p.park = True
        a.dizi.set({u["id"]: None for u in a.cfg["sonars"]})
        a.dizi.set({"R2": 0.044 + 0.6, "R3": 0.044 + 0.6})
        self.assertIsNotNone(a.p._beep())                        # Normal'de 60 cm'de bip yok
        a.p.karakter.secili = "normal"
        self.assertIsNone(a.p._beep())


class Saklama(Taban):
    def test_secim_ve_tuketim_saklanir(self):
        with tempfile.TemporaryDirectory() as d:
            yol = os.path.join(d, "alt", "k.json")
            a = Arac()
            k = a.p.karakter
            k.dosya_ac(yol)
            self.assertEqual(k.secili, "normal")
            self.assertTrue(k.sec("eco", bm.time.t))
            k.dosya.bekle()
            b = Arac().p.karakter
            b.dosya_ac(yol)
            self.assertEqual((b.secili, b.ust, b.egri, b._t0), ("eco", 3.2, 1.5, None))
            for kotu in ("{", "[]", '{"secili": "yaris"}', '{"secili": ["eco"]}', '{"secili":"hali","tuketim":{"eco":["x",1]}}'):
                with open(yol, "w", encoding="utf-8") as f:
                    f.write(kotu)
                c = Arac().p.karakter
                c.dosya_ac(yol)
                self.assertEqual(c.secili, "hali" if "hali" in kotu else "normal")
                self.assertEqual(c.tuketim["eco"], [0.0, 0.0])

    def test_gecersiz_secim(self):
        k = Arac().p.karakter
        for x in (None, 3, "Eco", ["eco"], {"a": 1}):
            self.assertFalse(k.sec(x, 0.0))
        self.assertEqual(k.secili, "normal")

    def test_tuketim_yalniz_olculunce(self):
        a = Arac("eco")
        for _ in range(300):
            a.adim(0.5)
        self.assertEqual(a.p.karakter.tuketim["eco"], [0.0, 0.0])        # benzetim ölçüm değildir
        p = a.p
        p.battery.sim, p.battery.a, p.battery.v, p.v, p.speed_src = False, 5.0, 12.0, 2.0, "wheel"
        for _ in range(int(150 / 2 / DT)):
            p.karakter.adim(0.0, DT, p)
        self.assertIsNone(p.karakter.ozet()["liste"][1]["wh"])          # 150 m: henüz erken
        for _ in range(int(150 / 2 / DT)):
            p.karakter.adim(0.0, DT, p)
        self.assertAlmostEqual(p.karakter.ozet()["liste"][1]["wh"], 5 * 12 / 2 / 3.6, delta=0.02)
        json.dumps(p.telemetry()["karakter"])

    def test_config_json_gecerli(self):
        cfg = bm.load_config(os.path.join(PI, "config.json"))
        self.assertEqual(kr.tablo(cfg["karakter"]["ayar"]), kr.tablo())
        self.assertTrue(math.isfinite(cfg["geometry"]["v_full_mps"]))


if __name__ == "__main__":
    unittest.main()
