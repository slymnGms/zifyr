# -*- coding: utf-8 -*-
"""Düşme algılama (dusme.py): kenarda durma, ölçmeyen sensör, yalnız azaltma, protokol. Benzetim; gerçek araçta denenmedi."""
import json
import os
import unittest

from tests.ortak import ayar, zifyr
from tests.test_guvenlik import Temel

bm = zifyr()
import dusme  # noqa: E402


class KenarTaban(Temel):
    YER = None                                                       # dusme bölümü: None = VARSAYILAN

    def baslat(self, mod=0, acik=True, **olcum):
        def degis(cfg):
            cfg["opsiyon"]["dusme"] = acik
            if self.YER:
                cfg["dusme"] = dict(self.YER)
            cfg["assist"].update(olcum)
        p = self.hazir(degis=degis)
        p.set_mode(index=mod)
        self.zemin_x = {"F": None, "R": None}
        return p

    def yurut(self, sn, komut="ayni", kaynak="ws"):
        """Her turda aracın yolu izlenir; kenar noktası varsa sensör okuması ondan hesaplanır."""
        x = getattr(self, "x", 0.0)
        for _ in range(int(round(sn / 0.02))):
            super().yurut(0.02, komut, kaynak)
            x += self.p.v * 0.02
            for z, yon in (("F", 1), ("R", -1)):
                kenar = getattr(self, "zemin_x", {}).get(z)
                if kenar is not None:
                    c = self.p.dusme.c
                    onde = yon * (kenar - x) + 0.0            # yakın aksın kenara uzaklığı
                    gorur = dusme.gorus_m(c, yon) + c["on_pay_m" if yon > 0 else "arka_pay_m"]      # sensörün gerçekten gördüğü: pay yok
                    self.k.zones[z].dusme = None if onde < gorur else 0.07
            self.x = x


class Kenar(KenarTaban):
    def test_kapaliyken_hic_etkisi_yok(self):
        p = self.baslat(acik=False)
        self.k.zones["F"].dusme = None
        self.yurut(1.0, (1.0, 0.0))
        self.assertAlmostEqual(p.out_t, 0.15, places=3)
        self.assertIsNone(p.telemetry()["dusme"])
        self.assertEqual(self.k.link.park_snapshot()["F"]["raw"][4], bm.PD_SKIP)

    def test_garajda_kenardan_once_durur(self):
        p = self.baslat()
        for yon, z in ((1, "F"), (-1, "R")):
            with self.subTest(yon=yon):
                self.yurut(1.5, (0.0, 0.0))
                self.x = 0.0
                self.zemin_x[z] = yon * 0.8
                en = 0.0
                for _ in range(400):
                    self.yurut(0.02, (1.0 * yon, 0.0))
                    en = max(en, abs(p.v))
                self.assertGreater(en, 0.1)                   # gerçekten yürüdü
                self.assertLess(yon * self.x, 0.8)            # aks kenarı geçmedi
                self.assertAlmostEqual(p.v, 0.0, places=2)
                self.assertEqual(p.out_t, 0.0)
                self.assertIn("zemin yok", p.telemetry()["cap"])
                self.yurut(0.5, (0.0, 0.0))
                self.yurut(1.5, (-1.0 * yon, 0.0))            # sürücü öbür yöne çekilebilir
                self.assertGreater(-yon * p.v, 0.05)
                self.zemin_x[z] = None
                self.k.zones[z].dusme = 0.07

    def test_fren_dortte_bire_dusse_de_kenarda_pay_kalir(self):
        """Fren tahmini aynı, pay büyük: gerçek fren beklenenden çok zayıf çıkarsa da ön aks kenarı geçmez."""
        for guc, en_az in ((1.0, 0.08), (0.5, 0.07), (0.25, 0.04)):
            with self.subTest(guc=guc):
                self.zemin_x, self.x = {}, 0.0
                p = self.baslat()
                p.cfg["geometry"]["v_full_mps"] = 8.0         # ölçülmüş araç: en hızlı izinli yaklaşma
                p.pa.a["esc_brake_mps2"], model = 9.0, p._model_speed

                def zayif(dt, v, model=model, p=p, guc=guc):
                    o = p.out_t
                    if o < -0.02 and p.esc_fwd:
                        p.out_t = o * guc
                    v = model(dt, v)
                    p.out_t = o
                    return v
                p._model_speed = zayif
                self.zemin_x["F"] = 0.8
                en = 0.0
                for _ in range(400):
                    self.yurut(0.02, (1.0, 0.0))
                    en = max(en, p.v)
                self.assertGreater(en, 0.35)
                self.assertGreater(0.8 - self.x, en_az)

    def test_olculmemis_aracta_da_durur(self):
        def degis(cfg):
            cfg["opsiyon"]["dusme"] = True
            cfg["olculdu"] = {}
        p = self.hazir(degis=degis)
        self.x, self.zemin_x = 0.0, {"F": 0.8, "R": None}
        self.yurut(8.0, (1.0, 0.0))
        self.assertLess(self.x, 0.8)
        self.assertEqual(p.out_t, 0.0)

    def test_hizli_modda_keser_ve_frenler(self):
        p = self.baslat(mod=2)
        self.yurut(1.5, (1.0, 0.0))
        self.assertGreater(p.v, 1.5)                          # hız modu serbest: söz yalnız Garaj'da
        self.assertFalse(p.telemetry()["dusme"]["tam"])
        self.k.zones["F"].dusme = None
        self.yurut(0.12)
        self.assertLess(p.out_t, -0.3)
        self.yurut(3.0)
        self.assertEqual(p.out_t, 0.0)                        # durunca geri vitese KAYMAZ
        self.assertTrue(p.esc_fwd)

    def test_gaz_birakilmadan_yeniden_yurumez(self):
        p = self.baslat()
        self.k.zones["F"].dusme = None
        self.yurut(1.0, (1.0, 0.0))
        self.k.zones["F"].dusme = 0.07
        self.yurut(1.0)
        self.assertEqual(p.out_t, 0.0)
        self.yurut(0.1, (0.0, 0.0))
        self.yurut(0.2, (1.0, 0.0))
        self.assertGreater(p.out_t, 0.0)

    def test_olcmeyen_sensor_hizi_dusurur_ve_nedenini_yazar(self):
        p = self.baslat(mod=2)
        self.k.zones["F"].dusme = "fault"
        self.yurut(4.0, (1.0, 0.0))
        self.assertLessEqual(p.v, p.dusme.hiz(1, p) + 0.02)
        t = p.telemetry()
        self.assertEqual(t["cap"], "ön düşme sensörü ölçmüyor")
        self.assertIn("C-081", [k["code"] for k in t["zones"]["dtc"]])
        self.assertNotIn("C-082", [k["code"] for k in t["zones"]["dtc"]])

    def test_kesikken_sensor_susarsa_acilmaz(self):
        p = self.baslat()
        self.k.zones["F"].dusme = None
        self.yurut(0.3, (0.0, 0.0))
        self.k.zones["F"].dusme = "fault"
        self.yurut(2.0, (0.0, 0.0))
        self.yurut(0.5, (1.0, 0.0))
        self.assertEqual(p.out_t, 0.0)

    def test_kaldirilan_arac_iki_yone_de_gitmez(self):
        p = self.baslat()
        self.k.zones["F"].dusme = self.k.zones["R"].dusme = None
        for t in (1.0, 0.0, -1.0):
            self.yurut(0.6, (t, 0.0))
            self.assertEqual(p.out_t, 0.0)
        self.assertEqual(p.dusme.neden(p), "altında zemin yok")

    def test_yalniz_azaltir(self):
        p = self.baslat()
        for kf in (0, 1):
            for ka in (0, 1):
                for v in (-1.0, 0.0, 1.0):
                    for ileri in (True, False):
                        for out in (-1.0, -0.3, 0.0, 0.15, 1.0):
                            p.dusme.kesik = {1: bool(kf), -1: bool(ka)}
                            p.v, p.esc_fwd = v, ileri
                            y = p.dusme.uygula(out, p)
                            self.assertLessEqual(y, max(out, 0.0))                       # ileri gaz hiç artmaz
                            if y < min(out, 0.0):
                                self.assertTrue(kf and ileri and v > 0.05)               # eksi yalnız ileri giderken fren
                            if ka and not (ileri and v > 0.05):
                                self.assertGreaterEqual(y, 0.0)

    def test_stop_ve_kilit_aynen_calisir(self):
        p = self.baslat(mod=2)
        self.yurut(1.5, (1.0, 0.0))
        p.set_lock(True)
        self.assertLessEqual(p.out_t, -0.5 + 1e-9)
        self.yurut(2.0, (0.0, 0.0))
        self.assertEqual(p.out_t, 0.0)

    def test_hiz_sabitleme_kenarda_kapanir(self):
        p = self.baslat()
        s = p.konfor.sabit
        now = self.k.saat.t
        self.assertNotEqual(s.engel(p, now), "Önde zemin yok")
        p.dusme.kesik[1] = True
        self.assertEqual(s.engel(p, now), "Önde zemin yok")

    def test_isaret_kipleri_kenarda_kapanir(self):
        import isaret_kip
        p = self.baslat()
        m = isaret_kip.IsaretMerkezi(p, None, p.cfg)
        self.addCleanup(m.close)
        now = self.k.saat.t
        self.assertNotIn("Önde zemin yok", m.engeller(now, None, acarken=False))
        p.dusme.kesik[1] = True
        self.assertIn("Önde zemin yok", m.engeller(now, None, acarken=False))


class HizliArac(KenarTaban):
    """Tam gaz hızı yüksek ölçülünce kenar sınırı Pilot'un nötr eşiğinin (0,02) altına iner: geri vites yine çalışmalı, sınır aşılmamalı."""

    def hizli(self, vf, coast=0.7, mod=0):
        p = self.baslat(mod=mod, coast_mps2=coast)
        p.cfg["geometry"]["v_full_mps"] = vf
        return p

    def test_geri_gider_ve_guvenli_hizi_asmaz(self):
        for vf in (11.0, 11.9, 12.5, 13.2, 14.0, 15.0):
            for mod in (0, 2):
                with self.subTest(vf=vf, mod=mod):
                    p, self.x = self.hizli(vf, mod=mod), 0.0
                    en = 0.0
                    for _ in range(300):
                        self.yurut(0.02, (-1.0, 0.0))
                        en = max(en, -p.v)
                    self.assertLess(self.x, -0.25)
                    self.assertLessEqual(en, p.dusme.hiz(-1, p) + 1e-6)

    def test_hizli_aracta_arka_kenardan_once_durur(self):
        for vf in (13.2, 14.0):
            with self.subTest(vf=vf):
                self.zemin_x, self.x = {}, 0.0
                p = self.hizli(vf)
                self.zemin_x["R"] = -0.5
                self.yurut(12.0, (-1.0, 0.0))
                self.assertLess(self.x, -0.2)
                self.assertGreater(self.x, -0.5)
                self.assertEqual(p.out_t, 0.0)
                self.assertTrue(p.dusme.kesik[-1])


    def test_modelden_farkli_araclarda_da_guvenli_hizi_asmaz(self):
        """Kesik gaz tek bir benzetim ayarına dayanmasın: daha çevik, daha ağır, daha az yavaşlayan (ama ölçülen kadar) araçlar."""
        for vf in (12.0, 13.2, 14.0, 18.0, 25.0):
            for coast in (0.3, 0.5, 0.7, 1.5):
                guvenli = dusme.guvenli_hiz(dusme.VARSAYILAN, -1, 0.12, coast)
                for tau in (0.15, 0.3, 0.45, 1.0):
                    for dt in (0.01, 0.02, 0.04):
                        for gecikme in (0, 2):
                            d, v, en, t, gecmis = dusme.GeriDarbe(), 0.0, 0.0, 0.0, [False] * gecikme
                            while t < 8.0:
                                gecmis.append(d.adim(t, True, 0.0, guvenli, vf, coast))
                                v = d._ilerlet(v, False, 0, coast, dt) if not gecmis.pop(0) else \
                                    v + (dusme.EN_AZ_GAZ * vf - v) * (1 - 2.718281828 ** (-dt / tau))
                                en, t = max(en, v), t + dt
                            self.assertLessEqual(en, guvenli + 1e-6, (vf, coast, tau, dt, gecikme))

    def test_kesik_gaz_yalniz_geride_ve_yalniz_azaltir(self):
        p = self.hizli(13.2)
        self.yurut(1.0, (1.0, 0.0))
        self.assertGreater(p.out_t, 0.0)
        for ileri in (True, False):
            for out in (-1.0, -0.021, 0.0, 0.03, 1.0):
                for _ in range(30):
                    p.v, p.esc_fwd = 0.0, ileri
                    self.k.saat.t += 0.02
                    y = p.dusme.uygula(out, p, self.k.saat.t)
                    self.assertIn(y, (out, 0.0))
                    if ileri or out >= 0:
                        self.assertEqual(y, out)

    def test_stop_kesik_gazi_hemen_bitirir(self):
        p = self.hizli(13.2)
        self.yurut(2.0, (-1.0, 0.0))
        self.assertLess(p.v, -0.05)
        p.set_lock(True)
        self.assertEqual(p.out_t, 0.0)
        self.yurut(2.0, (-1.0, 0.0))
        self.assertEqual((p.out_t, round(p.v, 3)), (0.0, 0.0))


class Hesap(unittest.TestCase):
    def test_esik_kasis_ve_basamak(self):
        c = dusme.VARSAYILAN
        e = dusme.esik_okuma(c)
        import math
        kos = math.cos(math.radians(c["egim_deg"]))
        self.assertGreater(e, (c["yukseklik_m"] + 0.03) / kos)       # 3 cm eşik / kapı eşiği durdurmaz
        self.assertLess(e, (c["yukseklik_m"] + 0.15) / kos)          # merdiven basamağı durdurur
        inis = c["on_aks_m"] + c["yukseklik_m"] * math.tan(math.radians(c["egim_deg"]))
        self.assertLess(inis * math.tan(math.radians(15)), c["esik_m"])   # 15° iniş rampası başlangıcı durdurmaz

    def test_belgedeki_sayilar(self):
        c = dusme.VARSAYILAN
        self.assertAlmostEqual(dusme.gorus_m(c, 1), 0.069, places=3)
        self.assertAlmostEqual(dusme.gorus_m(c, -1), 0.069, places=3)
        self.assertAlmostEqual(dusme.guvenli_hiz(c, 1, 0.12, 5.0), 0.42, places=2)
        self.assertAlmostEqual(dusme.guvenli_hiz(c, -1, 0.12, 0.5), 0.21, places=2)

    def test_ayar_denetimi(self):
        for k in ({"yukseklik_m": 0}, {"egim_deg": 5}, {"bilinmeyen": 1}, {"esik_m": "x"}):
            with self.assertRaises(ValueError):
                dusme.ayarla({"dusme": k})

    def test_config_dosyasi_ve_opsiyon_bayti(self):
        cfg = bm.load_config(os.path.join(os.path.dirname(dusme.__file__), "config.json"))
        self.assertIs(cfg["opsiyon"]["dusme"], False)                # varsayılan: kapalı
        self.assertEqual(bm.opsiyon_ek(cfg["opsiyon"]), [])          # kapalıyken PAIR eski boyunda
        self.assertEqual(bm.opsiyon_ek({"dusme": True}), [1])
        for k in dusme.KOD.values():
            self.assertIn(k, bm.DTC_TABLE)


with open(os.path.join(os.path.dirname(dusme.__file__), "araclar", "zifyr.json"), encoding="utf-8") as _f:
    ZIFYR = json.load(_f)["dusme"]


class KenarZifyr(Kenar):
    """Aynı kenar denemeleri, araçtaki gerçek sensör yeriyle (araclar/zifyr.json): sensör daha alçakta, görüş ≈ 1,5 cm kısa."""
    YER = ZIFYR

    def test_yer_ve_hiz(self):
        c = dusme.ayarla({"dusme": ZIFYR})
        v = dusme.VARSAYILAN
        for yon, a in ((1, 5.0), (-1, 0.5)):
            self.assertLess(dusme.gorus_m(c, yon), dusme.gorus_m(v, yon))                        # görüş kısaldı...
            self.assertLess(dusme.guvenli_hiz(c, yon, 0.12, a), dusme.guvenli_hiz(v, yon, 0.12, a))      # ...hız sınırı da indi
        self.assertAlmostEqual(dusme.guvenli_hiz(c, 1, 0.12, 5.0), 0.35, places=2)
        self.assertAlmostEqual(dusme.guvenli_hiz(c, -1, 0.12, 0.5), 0.18, places=2)
        self.assertLess(c["yukseklik_m"] / 0.866, dusme.esik_okuma(c))                            # düz zemin boşluk sayılmaz


if __name__ == "__main__":
    unittest.main()
