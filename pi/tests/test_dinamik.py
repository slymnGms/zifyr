# -*- coding: utf-8 -*-
"""Viraj hızı sınırı (viraj.py), gazı bırakınca yavaşlama (birakma.py) ve ikisinin araca bağlanışı (dinamik.py)."""
import math
import random
import types
import unittest

from tests.dinamik_ortak import Taban, bm, yanal
import birakma
import viraj
import yetki as yt


class Viraj(Taban):
    def viraj(self, seviye, gaz=1.0, mod=2, **kw):
        d = self.kur(mod, **kw)
        if seviye:
            self.ayarla(d, "viraj", seviye=seviye)
        d.sur(2.5, (gaz, 0.0))
        return d

    def test_sinirlayici_yanal_ivmeyi_tutar(self):
        """Fizik kaymayı bilmez; ölçüt hesaplanan yanal ivmedir. Oturduktan sonra sınırın en çok %15 üstü (teker ve servo gecikmesi)."""
        serbest = self.viraj(None)
        serbest.sur(3.0, (1.0, 0.6))
        self.assertGreater(yanal(serbest), 6.0)
        for s, a in (("sakin", 2.5), ("orta", 4.0)):
            d = self.viraj(s)
            d.sur(3.0, (1.0, 0.6))
            self.assertLess(yanal(d), a * 1.15, s)
            self.assertGreater(yanal(d), a * 0.4, s)         # gereğinden çok da kısmıyor
            self.assertTrue(d.y.ozet()["viraj"]["kisiyor"])

    def test_duz_yolda_dokunmaz(self):
        d = self.viraj("sakin")
        self.assertTrue(all(a == b for a, b in d.cikis))
        self.assertFalse(d.y.ozet()["viraj"]["kisiyor"])

    def test_viraj_ortasinda_ani_kesmez_fren_yapmaz(self):
        d = self.viraj("sakin")
        d.cikis.clear()
        d.sur(2.0, (1.0, 1.0))
        d.sur(2.0, (1.0, 0.0))
        c = [b for _, b in d.cikis]
        self.assertGreater(min(c), 0.0)
        self.assertGreaterEqual(min(b - a for a, b in zip(c, c[1:])), -1.2 * 0.02 - 1e-6)
        self.assertLessEqual(max(b - a for a, b in zip(c, c[1:])), 0.8 * 0.02 + 1e-6)
        self.assertAlmostEqual(c[-1], d.cikis[-1][0], 3)      # düzde tam geri açıldı

    def test_virajda_basilan_gaz_once_tavana_ziplamaz(self):
        d = self.kur()
        self.ayarla(d, "viraj", seviye="sakin")
        d.cikis.clear()
        d.sur(1.0, (1.0, 1.0))
        tavan = viraj.tavan_hiz(2.5, math.radians(24), d.g["wheelbase_m"]) / d.g["v_full_mps"]
        self.assertLessEqual(max(b for _, b in d.cikis), tavan / 0.6 + 0.01)

    def test_hiz_olculmezken_de_siniri_korur(self):
        """Tavan ölçülen hızdan değil direksiyondan çıkar: teker kablosu kopunca sınır gevşemez, sıkılaşır."""
        d = self.viraj("orta")
        d.sur(2.0, (1.0, 0.6))
        once = d.p.out_t
        self.teker_kopar(d)
        d.sur(3.0, (1.0, 0.6))
        self.assertTrue(d.p.kayip.kopuk)
        self.assertLessEqual(d.p.out_t, once + 1e-6)
        self.assertLess(yanal(d), 4.0 * 1.15)

    def test_zemin_olcumu_yalniz_indirir(self):
        d = self.kur()
        self.ayarla(d, "viraj", seviye="orta")
        self.assertEqual(d.y.parca["viraj"].sinir(), 4.0)
        self.zemin(d, 3.0, bel=0.5)
        self.assertAlmostEqual(d.y.parca["viraj"].sinir(), 0.8 * 2.5)
        self.assertTrue(d.y.ozet()["viraj"]["zeminden"])
        self.zemin(d, 12.0)
        self.assertEqual(d.y.parca["viraj"].sinir(), 4.0)
        self.zemin(d, 2.0, kaydi=False)                      # kaymadan bitti: sınır bilinmiyor, uydurulmaz
        self.assertEqual(d.y.parca["viraj"].sinir(), 4.0)

    def test_cocukta_ve_misafirde_kendiliginden_acik(self):
        app = {}
        d = self.kur(app=app)
        self.assertIsNone(d.y.parca["viraj"].sinir())
        app["cocuk"] = types.SimpleNamespace(mod={"hiz": 0})
        self.assertEqual(d.y.parca["viraj"].sinir(), 2.5)
        app["cocuk"].mod = None
        o = yt.Oturum(yt.MISAFIR, "zfr")
        d.p.yetki = types.SimpleNamespace(surucu=types.SimpleNamespace(oturum=o), kol_aldi=lambda: None)
        self.assertEqual(d.y.parca["viraj"].sinir(), 2.5)
        o.yaris = True
        self.assertIsNone(d.y.parca["viraj"].sinir())
        d.p.yetki = None

    def test_fren_hic_kisilmaz(self):
        d = self.viraj("sakin")
        d.cikis.clear()
        d.sur(0.3, (-1.0, 1.0))
        self.assertTrue(all(a == b for a, b in d.cikis if a < 0))
        self.assertLess(d.p.out_t, -0.3)


class Birakma(Taban):
    def birak(self, seviye, v0_sn=2.5, once=None):
        d = self.kur()
        if once:
            once(d)
        self.ayarla(d, "birakma", seviye=seviye)
        d.sur(v0_sn, (1.0, 0.0))
        d.v0, d.x0 = d.v, d.yer[0]
        d.cikis.clear()
        return d

    def dur(self, d, sn=12.0):
        v = []
        d.sur(sn, (0.0, 0.0), her=lambda d: v.append((d.v, d.p.out_t, d.p.esc_fwd)))
        self.assertGreaterEqual(min(x[0] for x in v), 0.0, "geri gitti")
        self.assertTrue(all(x[2] for x in v), "geri vitese geçti")
        self.assertEqual(d.p.out_t, 0.0)
        return d.yer[0] - d.x0

    def test_uc_secenek_farkli_mesafede_durur(self):
        m = {s: self.dur(self.birak(s)) for s in ("serbest", "orta", "tek")}
        self.assertGreater(m["serbest"], m["orta"] * 1.2)
        self.assertGreater(m["orta"], m["tek"] * 1.2)
        self.assertGreater(m["tek"], 0.5)                    # ani duruş değil

    def test_serbest_eskisiyle_ayni(self):
        d = self.birak("serbest")
        self.dur(d)
        self.assertTrue(all(a == b for a, b in d.cikis))

    def test_yavasta_biter_ve_yeniden_baslamaz(self):
        """ESC, nötrden sonra gelen eksiyi geri vites sayar: fren bitince hızı oynatsan da ikinci kez başlamaz."""
        d = self.birak("tek")
        while d.p.out_t >= 0 and d.v > 0.2:
            d.adim((0.0, 0.0))
        while d.p.out_t < 0:
            self.assertGreaterEqual(d.p.v, birakma.V_BIT - 0.02)
            d.adim((0.0, 0.0))
        d.v = 2.0                                            # yokuş aşağı hızlandı
        d.cikis.clear()
        d.sur(1.0, (0.0, 0.0))
        self.assertTrue(all(b == 0.0 for _, b in d.cikis))

    def test_surucunun_freninden_sonra_baslamaz(self):
        d = self.birak("tek")
        d.sur(0.2, (-0.5, 0.0))
        self.assertGreater(d.v, 0.5)
        d.cikis.clear()
        d.sur(1.0, (0.0, 0.0))
        self.assertTrue(all(b == 0.0 for _, b in d.cikis))

    def test_yavas_dokunusta_hic_baslamaz(self):
        d = self.kur(0)
        self.ayarla(d, "birakma", seviye="tek")
        d.sur(0.25, (0.6, 0.0))
        self.assertLess(d.v, 0.4)
        d.cikis.clear()
        d.sur(1.0, (0.0, 0.0))
        self.assertTrue(all(b == 0.0 for _, b in d.cikis))

    def test_fren_gucu_olculmemis_aracta_calismaz(self):
        d = self.kur()
        d.p.olculmemis = {"esc_brake_mps2"}
        self.assertIn("ölçülmedi", d.y.sec("birakma", {"seviye": "tek"}))
        self.assertEqual(d.y.parca["birakma"].ayar["seviye"], "serbest")
        d.y.parca["birakma"].ayar = {"seviye": "tek"}          # önceden kayıtlıydı, sonra ölçüm silindi
        d.sur(2.0, (1.0, 0.0))
        d.cikis.clear()
        self.dur_kontrol(d)

    def dur_kontrol(self, d):
        d.sur(3.0, (0.0, 0.0))
        self.assertTrue(all(b == 0.0 for _, b in d.cikis))
        self.assertGreaterEqual(d.v, 0.0)

    def test_hiz_guvenilmezse_calismaz(self):
        d = self.birak("tek")
        self.teker_kopar(d)
        d.sur(1.5, (1.0, 0.0))
        self.assertTrue(d.p.kayip.kopuk)
        d.cikis.clear()
        self.dur_kontrol(d)

    def test_yavaslarken_teker_koparsa_geri_kacmaz(self):
        """Kopuşun fark edilmesi gaz ister; gaz yokken darbe kesilirse okunan hız sıfıra iner ve fren kendiliğinden biter."""
        for an in (0.02, 0.1, 0.3, 0.6):
            d = self.birak("tek")
            d.sur(an, (0.0, 0.0))
            self.teker_kopar(d)
            self.dur(d, 6.0)

    def test_olcum_surerken_karismaz(self):
        d = self.birak("tek")
        d.p.olcumler = types.SimpleNamespace(zemin=types.SimpleNamespace(gecmis=[], durum="hazir"), adim=lambda *a: None)
        self.dur_kontrol(d)

    def test_geri_giderken_calismaz(self):
        d = self.kur()
        self.ayarla(d, "birakma", seviye="tek")
        d.sur(2.5, (-0.8, 0.0))
        self.assertLess(d.v, -0.1)
        d.cikis.clear()
        d.sur(2.0, (0.0, 0.0))
        self.assertTrue(all(b == 0.0 for _, b in d.cikis))

    def test_kaygan_zeminde_frenlemez(self):
        self.assertEqual(birakma.fren("tek", 1.0, 0.7, 9.0, 1.5), 0.0)
        self.assertGreater(birakma.fren("tek", 1.0, 0.7, 9.0, 6.0), 0.1)

    def test_rastgele_surucude_geri_vites_yalniz_istenince(self):
        """Yavaşlama açıkken ve kapalıyken aynı sürücü: araç yalnız sürücü eksi gaz verdiğinde geri vitese geçer."""
        r = random.Random(5)
        for _ in range(4):
            d = self.kur()
            self.ayarla(d, "birakma", seviye="tek")
            for _ in range(25):
                t = r.choice((1.0, 0.5, 0.2, 0.0, 0.0))
                d.sur(r.uniform(0.1, 1.2), (t, r.uniform(-1, 1)))
                self.assertTrue(d.p.esc_fwd)
                self.assertGreaterEqual(d.v, 0.0)


class Baglama(Taban):
    def test_stop_ustundur(self):
        d = self.kur()
        self.ayarla(d, "birakma", seviye="tek")
        self.ayarla(d, "viraj", seviye="sakin")
        d.sur(2.5, (1.0, 0.0))
        d.p.locked = True
        d.sur(0.1, (1.0, 1.0))
        self.assertEqual(d.p.out_t, -0.5)

    def test_yalniz_kisar(self):
        """Rastgele sürücü: birakma kapalıyken hiçbir parça çıkışı büyütmez, işaretini değiştirmez."""
        r, d = random.Random(2), self.kur()
        self.ayarla(d, "viraj", seviye="orta")
        for _ in range(60):
            d.sur(0.4, (r.uniform(-1, 1), r.uniform(-1, 1)))
        for a, b in d.cikis:
            self.assertTrue(min(a, 0.0) <= b <= max(a, 0.0), (a, b))

    def test_ayar_dururken_degisir_ve_saklanir(self):
        yer = self.dizin()
        d = self.kur(dizin=yer)
        d.sur(1.0, (1.0, 0.0))
        self.assertIsNotNone(d.y.sec("viraj", {"seviye": "orta"}))
        d.sur(6.0, (0.0, 0.0))
        self.ayarla(d, "viraj", seviye="orta")
        self.ayarla(d, "birakma", seviye="tek")
        self.assertIsNotNone(d.y.sec("viraj", {"seviye": "uydurma"}))
        d.y.kapat()
        e = self.kur(dizin=yer, hazir=False)
        self.assertEqual((e.y.parca["viraj"].ayar["seviye"], e.y.parca["birakma"].ayar["seviye"]), ("orta", "tek"))
        e.y.kapat()

    def test_bozulan_parca_surusu_durdurmaz(self):
        d = self.kur()
        d.y.parca["viraj"].gaz = lambda *a: 1 / 0
        d.sur(1.0, (1.0, 0.0))
        self.assertGreater(d.p.out_t, 0.3)
        self.assertEqual(d.y.ozet()["viraj"], {"bozuk": True})
        self.assertIn("seviye", d.y.ozet()["birakma"])


if __name__ == "__main__":
    unittest.main()
