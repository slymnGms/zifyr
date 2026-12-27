# -*- coding: utf-8 -*-
"""Enerji bütçesi (butce.py), sürücüye göre denge (denge.py), madalyalı slalom (slalom.py)."""
import math
import types
import unittest

from tests.dinamik_ortak import Taban, bm
import butce
import isaret_kip
import slalom


class Tanici:
    hata, kamera, ms, cizgi = None, object(), 3.0, None

    def neden(self, now):
        return None

    def close(self):
        pass


def isaretli(d):
    """Pilot'a gerçek IsaretMerkezi takar; tanıma sonuçlarını dünya üretir."""
    d.p.isaret = isaret_kip.IsaretMerkezi(d.p, None, d.cfg, tanici=Tanici(), saat=d.k.saat)
    d.p.dinamik = d.y
    return d


def levhalar(d, yer, y=0.6):
    """Kameranın göreceği levhalar: {no: x}. Uzaklık burundan; yandan kaçan levha görüşten çıkar."""
    x0, y0, psi = d.yer
    out = []
    for no, x in yer.items():
        dx, dy = x - x0, y - y0
        f, r = dx * math.cos(psi) + dy * math.sin(psi) - d.g["front_m"], dx * math.sin(psi) - dy * math.cos(psi)
        if f > 0.05 and abs(r) < 0.62 * f and f < 5:
            out.append({"no": no, "x": f, "y": r, "n": [-math.cos(psi), -math.sin(psi), 0.0], "u": [0, 0, 0], "px": 200 / f})
    return out


class Ortak(Taban):
    def kur(self, **kw):
        d = super().kur(**kw)
        d.p.assist = False                                   # asistan sensörün gördüğü uzaklığa göre kısar; burada yalnız bizim tavan ölçülür
        adim = d.adim
        d.yer_levha, n = {}, [0]

        def yeni(surucu=None, dt=0.02):
            adim(surucu, dt)
            t = d.k.saat.t
            d.y.adim(d.p)
            n[0] += 1
            if d.p.isaret and n[0] % 4 == 0:
                d.p.isaret.kare(t, levhalar(d, d.yer_levha))
        d.adim = yeni
        return d


class Butce(Ortak):
    def test_hak_biter_kademe_iner_yumusak_suruste_dolar(self):
        d = self.kur()
        self.ayarla(d, "butce", hak="az")
        ust, alt = butce.Butce.kademe(d.p)
        d.sur(7.0, (1.0, 0.0))
        self.assertAlmostEqual(d.p.out_t, ust, 2)
        d.cikis.clear()
        d.sur(3.0, (1.0, 0.0))
        self.assertTrue(d.y.ozet()["butce"]["bitti"])
        self.assertAlmostEqual(d.p.out_t, alt, 2)
        c = [b for _, b in d.cikis]
        self.assertGreater(min(b - a for a, b in zip(c, c[1:])), -0.03)      # ani kesilmedi
        d.sur(12.0, (0.3, 0.0))
        self.assertFalse(d.y.ozet()["butce"]["bitti"])
        d.sur(1.5, (1.0, 0.0))
        self.assertAlmostEqual(d.p.out_t, ust, 2)

    def test_duran_arac_ve_olculmeyen_hiz_doldurmaz(self):
        d = self.kur()
        self.ayarla(d, "butce", hak="az")
        d.sur(5.0, (1.0, 0.0))
        d.sur(8.0, (0.0, 0.0))
        k = d.y.parca["butce"].kalan
        d.sur(5.0, (0.0, 0.0))
        self.assertEqual(d.y.parca["butce"].kalan, k)
        d.sur(1.0, (0.3, 0.0))
        self.teker_kopar(d)
        d.sur(2.0, (0.3, 0.0))
        self.assertTrue(d.p.kayip.kopuk)
        k = d.y.parca["butce"].kalan
        d.sur(3.0, (0.3, 0.0))
        self.assertEqual(d.y.parca["butce"].kalan, k)        # dolmadı
        d.sur(2.0, (1.0, 0.0))
        self.assertLessEqual(d.y.parca["butce"].kalan, k)

    def test_yeni_turda_dolar(self):
        d = isaretli(self.kur())
        self.ayarla(d, "butce", hak="az")
        T = d.p.isaret.tur
        T.acik, T.bas = True, 1.0
        d.sur(0.1, (0.0, 0.0))
        d.sur(10.0, (1.0, 0.0))
        self.assertTrue(d.y.ozet()["butce"]["bitti"])
        T.turlar.append({})
        d.sur(0.1, (1.0, 0.0))
        self.assertGreater(d.y.ozet()["butce"]["oran"], 0.9)
        T.acik = False

    def test_en_dusuk_modda_da_kademe_var(self):
        d = self.kur(mod=0)
        d.p.dusme.acik = False                               # kenar sensörü takılıysa bu mod zaten daha da yavaştır
        self.ayarla(d, "butce", hak="az")
        d.sur(12.0, (1.0, 0.0))
        self.assertAlmostEqual(d.p.out_t, 0.15 * butce.EN_ALT, 3)

    def test_geri_gidise_ve_frene_dokunmaz(self):
        d = self.kur()
        self.ayarla(d, "butce", hak="az")
        d.sur(12.0, (1.0, 0.0))
        d.cikis.clear()
        d.sur(6.0, (-1.0, 0.0))
        self.assertTrue(all(a == b for a, b in d.cikis if a < 0))


class Denge(Ortak):
    def yarisli(self, tavan, gecikme):
        d = isaretli(self.kur())
        pr = d.p.kumanda.profil
        pr.liste = [{"id": "aaaaaaaa", "ad": "Ada"}, {"id": "bbbbbbbb", "ad": "Baba"}]
        pr.aktif = "bbbbbbbb"
        self.ayarla(d, "denge", kim="bbbbbbbb", tavan=tavan, gecikme=gecikme)
        return d

    def test_yaris_disinda_etkisi_yok_yarista_tavan_iner(self):
        d = self.yarisli(0.6, 0)
        d.sur(2.5, (1.0, 0.0))
        self.assertAlmostEqual(d.p.out_t, 0.55, 2)
        d.sur(6.0, (0.0, 0.0))
        d.p.isaret.tur.acik = True
        d.sur(2.5, (1.0, 0.0))
        self.assertAlmostEqual(d.p.out_t, 0.6 * 0.55, 3)
        self.assertEqual({k: d.y.ozet()["denge"][k] for k in ("yaris", "ad", "tavan")}, {"yaris": True, "ad": "Baba", "tavan": 0.6})
        d.cikis.clear()
        d.p.isaret.tur.acik = False                          # gaz basılıyken bitti: tavan bir anda açılmaz
        d.sur(1.0, (1.0, 0.0))
        c = [b for _, b in d.cikis]
        self.assertLess(max(b - a for a, b in zip(c, c[1:])), 0.03)

    def test_yaris_surerken_ayar_ve_profil_etkilemez(self):
        d = self.yarisli(0.6, 0)
        d.p.isaret.tur.acik = True
        d.sur(0.1, (0.0, 0.0))
        self.assertIn("Yarış", d.y.sec("denge", {"kim": "bbbbbbbb", "tavan": 1.0, "gecikme": 0}))
        d.p.kumanda.profil.aktif = "aaaaaaaa"
        d.sur(2.5, (1.0, 0.0))
        self.assertAlmostEqual(d.p.out_t, 0.6 * 0.55, 3)
        d.p.isaret.tur.acik = False
        d.sur(6.0, (0.0, 0.0))
        self.assertEqual(d.y.ozet()["denge"]["ad"], "Ada")

    def test_gec_kalkis(self):
        d = self.yarisli(1.0, 2)
        k = d.p.isaret.ek.kalkis
        k.baslat(d.k.saat.t)
        while d.k.saat.t < k.sonme:
            d.sur(0.02, (0.0, 0.0))
            k.adim(d.k.saat.t)
        d.p.isaret.ek.komut(d.k.saat.t + 0.2, "ws", 1.0)
        an = None
        while an is None:
            d.adim((1.0, 0.0))
            k.adim(d.k.saat.t, abs(d.p.v))
            if d.p.out_t > 0.02:
                an = d.k.saat.t - k.sonme
            self.assertLess(d.k.saat.t - k.sonme, 4.0)
        self.assertAlmostEqual(an, 2.0, delta=0.05)

    def test_gecersiz_degerler(self):
        d = self.yarisli(0.8, 1)
        for a in ({"kim": "bbbbbbbb", "tavan": 1.2, "gecikme": 0}, {"kim": "bbbbbbbb", "tavan": 0.3, "gecikme": 0}, {"kim": "../x", "tavan": 0.8, "gecikme": 0},
                  {"kim": "bbbbbbbb", "tavan": True, "gecikme": 0}, {"kim": "bbbbbbbb", "tavan": 0.8, "gecikme": 60}, {"kim": 3}):
            self.assertIsNotNone(d.y.sec("denge", a), a)
        self.assertEqual(d.y.parca["denge"].ayar, {"bbbbbbbb": {"tavan": 0.8, "gecikme": 1}})


class Slalom(Ortak):
    def pist(self, dizin=None):
        d = isaretli(self.kur(dizin=dizin, mod=1))
        return d

    def kosu(self, d, gaz=1.0, once=None):
        """Kalkış yerine döner, 2,5 m sonra başlayan 6 m'lik parkuru sürer. Dönüş: gerçek süre."""
        d.sur(6.0, (0.0, 0.0))
        x = d.yer[0]
        self.assertIsNone(d.y.parca["slalom"].emir("basla", {}))
        d.yer_levha = {10: x + 3.0, 13: x + 9.0}
        an = {}
        for _ in range(900):
            d.adim((gaz, 0.0))
            b = d.yer[0] + d.g["front_m"]
            for k, c in (("bas", x + 3.0), ("bit", x + 9.0)):
                if b >= c:
                    an.setdefault(k, d.k.saat.t)
            if once:
                once(d, an)
            if not d.y.parca["slalom"].acik:
                break
        d.yer_levha = {}
        return an.get("bit", 0) - an.get("bas", 0)

    def test_sure_dogru_ilk_kosu_olcut_sonraki_madalyali(self):
        d = self.pist()
        t = self.kosu(d, 0.8)
        o = d.y.ozet()["slalom"]
        self.assertEqual((o["durum"], o["madalya"], o["hedef"]), ("bitti", "ilk", None))
        self.assertAlmostEqual(o["sure"], t, delta=0.12)
        self.kosu(d, 1.0)
        o = d.y.ozet()["slalom"]
        self.assertEqual(o["madalya"], "altin")
        ilk = o["en_iyi"]
        self.kosu(d, 0.75)
        o = d.y.ozet()["slalom"]
        self.assertEqual((o["madalya"], o["en_iyi"]), ("yok", ilk))

    def test_bosta_eskiyen_kare_yeni_kosuyu_engellemez(self):
        """Tanıma yalnız koşu sırasında kare okur: iki koşu arasında son kare eskir. Kamera hiç yoksa engel sürer."""
        d = self.pist()
        s, t = d.y.parca["slalom"], d.p.isaret.tanici
        t.neden = lambda now: "Kameradan yeni görüntü gelmiyor"
        t.kamera, t.hata = object(), None
        self.assertIsNone(s.engel(d.k.saat()))
        t.kamera, t.neden = None, lambda now: "Ön kamera yok"
        self.assertEqual(s.engel(d.k.saat()), "Ön kamera yok")

    def test_devrilen_koni_iki_saniye_ekler_ve_geri_alinir(self):
        d = self.pist()
        self.kosu(d, 0.8)
        s = d.y.parca["slalom"]
        self.kosu(d, 1.0)
        self.assertIsNone(s.emir("koni", {"ek": 1}))          # bittikten sonra da yazılır
        o = d.y.ozet()["slalom"]
        self.assertAlmostEqual(o["toplam"], o["sure"] + 2.0, 2)
        self.assertNotEqual(o["madalya"], "altin")
        self.assertAlmostEqual(o["en_iyi"], slalom.toplam(s.kosu[0]))
        s.emir("koni", {"ek": -1})
        s.emir("koni", {"ek": -1})
        self.assertEqual((d.y.ozet()["slalom"]["madalya"], s.koni), ("altin", 0))
        self.assertEqual(len(s.kosu), 2)

    def test_stop_ve_olculmeyen_hiz_kosuyu_gecersiz_yapar(self):
        for ne in ("stop", "teker"):
            d = self.pist()
            yapildi = []

            def once(d, an):
                if "bas" in an and not yapildi and d.k.saat.t > an["bas"] + 0.5:
                    yapildi.append(1)
                    if ne == "stop":
                        d.p.locked = True
                    else:
                        self.teker_kopar(d)
            self.kosu(d, 1.0, once)
            o = d.y.ozet()["slalom"]
            self.assertEqual((o["durum"], o["en_iyi"]), ("gecersiz", None), ne)
            self.assertEqual(o["neden"], "Araç kilitli" if ne == "stop" else "Tekerlek hız sensörü ölçmüyor")

    def test_baslamadan_once_engeller(self):
        d = self.pist()
        s = d.y.parca["slalom"]
        d.p.isaret.tur.acik = True
        self.assertEqual(s.emir("basla", {}), "Önce tur oturumunu bitir")
        d.p.isaret.tur.acik = False
        d.sur(1.0, (1.0, 0.0))
        self.assertIsNotNone(s.emir("basla", {}))
        self.assertIsNotNone(s.emir("koni", {"ek": 1}))
        self.assertFalse(d.p.isaret.gerekli())
        d.sur(6.0, (0.0, 0.0))
        self.assertIsNone(s.emir("basla", {}))
        self.assertTrue(d.p.isaret.gerekli())                 # kamera tanıması koşu boyunca çalışır

    def test_gecmis_saklanir_en_iyi_dusmez(self):
        yer = self.dizin()
        d = self.pist(yer)
        s = d.y.parca["slalom"]
        for i in range(30):
            s.sonuc = {"sure": 5.0 if i == 2 else 9.0 + i, "koni": 0, "saat": None}
            s._sakla()
        self.assertEqual((len(s.kosu), s.en_iyi()), (slalom.GECMIS, 5.0))
        self.assertIsNone(s.emir("sil", {}))
        self.assertIsNone(s.en_iyi())
        self.assertIsNone(s.emir("geri", {}))
        d.y.kapat()
        e = super().kur(dizin=yer, hazir=False)
        self.assertEqual(e.y.parca["slalom"].en_iyi(), 5.0)
        e.y.kapat()


if __name__ == "__main__":
    unittest.main()
