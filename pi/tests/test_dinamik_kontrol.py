# -*- coding: utf-8 -*-
"""Kayma, kalkış ve kit davranışı (../surus-dinamigi.md § 8–14): g çemberi, kayma puanı, kalkış kipi, kayma kontrolü, kendi karakteri, kit.
Hepsi benzetimdir. Çalıştır:  python3 -m unittest tests.test_dinamik_kontrol"""
import math
import types

from tests.dinamik_ortak import Taban as OrtakTaban
from tests.gerial_ortak import bm
from olaylar import OLAYLAR
import kalkis_kipi
import kayma_kontrol
import kayma_puan
import kit_davranis


def sik(c):
    """Orta mile 8 mıknatıs: 1,2 cm'de bir darbe."""
    c["esp32"]["pulses_per_rev"] = 26.5


class Taban(OrtakTaban):
    """Darbeler gerçek anlarında gelir: ortak düzenek bir adımın (20 ms) darbelerini tek ana yığar ve 2,4 m/sn üstünü ölçemez.
    Saat geneldir (bm.time): iki araç aynı anda yürümez, karşılaştırmalar sırayla koşar."""

    def tak(self, d, dizin=None, app=None):
        super().tak(d, dizin, app)
        e, son = d.esp, [d.k.saat.t]

        def don(ds):
            t0, t1, y0 = son[0], d.k.saat.t, e.yol
            son[0] = t1
            e.yol += abs(ds)
            while e.yol >= (e.n + 1) * e.hall.step:
                e.n += 1
                e.hall.pulse(int((t0 + (t1 - t0) * (e.n * e.hall.step - y0) / max(1e-9, abs(ds))) * 1e9))
            e.d = {"odo": e.hall.odo, "ws": e.wheel_speed()} if e.teker else {}
        e.don = don


class GCember(Taban):
    def test_yumusak_surus_puani_korur(self):
        d = self.kur()
        d.sur(6, (0.4, 0.0))
        g = d.y.parca["gcember"]
        self.assertEqual((g.say, round(g.puan)), ({"sert": 0, "ani": 0}, 100))
        self.assertGreater(len(g.detay(0)["nokta"]), 10)

    def test_sert_fren_bir_kez_sayilir(self):
        d = self.kur()
        d.sur(3, (0.8, 0.0))
        d.sur(1.0, (-1.0, 0.0))
        d.sur(1.0)
        g = d.y.parca["gcember"]
        self.assertEqual(g.say["sert"], 1)
        self.assertLess(g.puan, 96)
        self.assertGreater(g.tepe["fren"], 0.35)

    def test_kurtaran_fren_surucuye_yazilmaz(self):
        """STOP da sert frenler ama ceza değildir."""
        d = self.kur()
        d.sur(3, (0.8, 0.0))
        d.p.set_lock(True)
        d.sur(1.5)
        self.assertEqual(d.y.parca["gcember"].say["sert"], 0)

    def test_ani_direksiyon(self):
        d = self.kur()
        d.sur(3, (0.5, 0.0))
        d.sur(0.6, (0.5, 0.9))
        g = d.y.parca["gcember"]
        self.assertEqual(g.say["ani"], 1)
        d.sur(2, lambda q: (0.5, 0.0))
        yavas = g.say["ani"]
        d.sur(2, lambda q: (0.5, min(0.9, 0.9 * (q.n % 100) / 100)))
        self.assertLessEqual(g.say["ani"] - yavas, 2)

    def test_hedef_yalniz_konuga_ya_da_istenince(self):
        d = self.kur()
        d.sur(1, (0.3, 0.0))
        self.assertIsNone(d.y.ozet()["gcember"]["gorev"])
        d.app["cocuk"] = types.SimpleNamespace(mod=True)
        d.sur(1, (0.3, 0.0))
        o = d.y.ozet()["gcember"]
        self.assertEqual((o["konuk"], o["gorev"]["durum"]), (True, "suruyor"))
        d.y.parca["gcember"].yol = 60.0
        self.assertEqual(d.y.ozet()["gcember"]["gorev"]["durum"], "tamam")
        d.y.parca["gcember"].puan = 70.0
        self.assertEqual(d.y.ozet()["gcember"]["gorev"]["durum"], "yumusat")
        d.app.clear()
        d.sur(5)
        self.ayarla(d, "gcember", hedef=True)
        self.assertIsNotNone(d.y.ozet()["gcember"]["gorev"])

    def test_sensor_susunca_deger_yok(self):
        d = self.kur()
        d.sur(1, (0.3, 0.0))
        d.esp.imu = False
        d.sur(1, (0.3, 0.0))
        self.assertIsNone(d.y.ozet()["gcember"]["g"])


class KaymaPuani(Taban):
    def kay(self, d, sn, wz=3.0, sur=(0.5, -0.3)):
        d.s.kayma_wz = wz
        d.sur(sn, sur)
        d.s.kayma_wz = 0.0

    def test_aci(self):
        L = 0.329
        self.assertEqual(kayma_puan.aci(0.0, 0.0, 3.0, L), 0.0)
        self.assertAlmostEqual(kayma_puan.aci(-3 * math.tan(0.2) / L, 0.2, 3.0, L), 0.0, places=6)      # tam istediği kadar dönüyor
        self.assertAlmostEqual(kayma_puan.aci(4.0, 0.0, 3.0, L), math.degrees(math.atan(4 * L / 3)), places=6)
        self.assertGreater(kayma_puan.aci(4.0, 0.2, 3.0, L), kayma_puan.aci(4.0, 0.0, 3.0, L))      # ters direksiyonla kayma daha büyük açı
        self.assertEqual(kayma_puan.aci(1.0, -0.3, 3.0, L), 0.0)      # önden kayma

    def test_kayma_puan_yazar_duz_surus_yazmaz(self):
        d = self.kur()
        d.sur(4, (0.5, 0.0))
        d.sur(2, (0.5, 0.5))
        q = d.y.parca["kaymapuani"]
        self.assertEqual((q.toplam, q.zincir), (0.0, 0.0))
        self.kay(d, 1.5)
        self.assertGreater(q.zincir, 10)
        d.sur(2, (0.4, 0.0))
        self.assertGreater(q.toplam, 10)
        self.assertEqual((q.zincir, q.kat, q.son["neden"], q.ayar["eniyi"]), (0.0, 1, "yazildi", round(q.toplam)))

    def test_seri_katlar_ve_duvar_siler(self):
        d = self.kur()
        d.sur(2, (0.5, 0.0))
        self.kay(d, 0.8)
        d.sur(0.6, (0.5, 0.0))
        self.kay(d, 0.8, -3.0, (0.5, 0.3))
        q = d.y.parca["kaymapuani"]
        self.assertGreaterEqual(q.kat, 2)
        self.assertGreater(q.zincir, 0)
        q.toplam = 50.0
        d.p.yardim.olaylar.yayinla("carpma", 0.5)
        d.sur(0.1, (0.5, 0.0))
        self.assertEqual((q.zincir, q.kat, q.toplam, q.son["neden"]), (0.0, 1, 50.0, "duvar"))

    def test_asistani_kapatmak_kazandirmaz(self):
        d = self.kur()
        d.p.assist = False
        d.sur(2, (0.5, 0.0))
        self.kay(d, 1.5)
        q = d.y.parca["kaymapuani"]
        self.assertEqual((q.zincir, q.toplam), (0.0, 0.0))
        self.assertIn("Asistan kapalı", d.y.ozet()["kaymapuani"]["engel"])

    def test_spin_ve_sessiz_sensor(self):
        d = self.kur()
        d.sur(2, (0.5, 0.0))
        self.kay(d, 0.5)
        self.kay(d, 0.6, 14.0)
        self.assertEqual(d.y.parca["kaymapuani"].son["neden"], "spin")
        d.esp.imu = False
        d.sur(1, (0.5, 0.0))
        self.assertEqual(d.y.ozet()["kaymapuani"]["engel"], "Hareket sensörü ölçmüyor")

    def test_abonelik_kapaninca_biter(self):
        d = self.kur()
        n = len(OLAYLAR._aboneler)
        d.y.kapat()
        self.assertEqual(len(OLAYLAR._aboneler), n - 1)


class Kalkis(Taban):
    def hazirla(self, d):
        self.assertIsNone(d.y.parca["kalkis"].emir("hazirla", {"bos": True}))
        return d.y.parca["kalkis"]

    def tut(self, d, q, sn, sur=(1.0, 0.0)):
        for _ in range(round(sn / 0.2)):
            q.emir("tut", {})
            d.sur(0.2, sur)

    def test_hazirlanir_bekler_kalkar_olcer(self):
        d = self.kur()
        q = self.hazirla(d)
        self.tut(d, q, 2.0)
        self.assertEqual((q.durum, round(d.v, 3), d.p.out_t), ("kurulu", 0.0, 0.0))
        q.emir("birak", {})
        self.assertEqual(q.durum, "kosu")
        ilk = []
        d.sur(0.3, (1.0, 0.0), her=lambda w: ilk.append(w.p.out_t))
        self.assertLess(max(ilk), 0.35)                       # tam gaz birden gitmedi
        d.sur(3, (1.0, 0.0))
        self.assertEqual(q.durum, "bitti")
        self.assertGreater(q.sonuc["sn"], 0.5)
        self.assertLess(q.sonuc["sn"], 3.0)
        self.assertEqual(d.y.ozet()["kalkis"]["eniyi"], q.sonuc["sn"])

    def test_tavan_ayni_kalir(self):
        d = self.kur()
        serbest = []
        d.sur(3, (1.0, 0.0), her=lambda w: serbest.append(w.p.out_t))
        d.sur(6)
        q = self.hazirla(d)
        self.tut(d, q, 1.0)
        q.emir("birak", {})
        kip = []
        d.sur(3, (1.0, 0.0), her=lambda w: kip.append(w.p.out_t))
        self.assertLessEqual(max(kip), max(serbest) + 1e-9)
        for once, y in d.cikis:                               # yalnız kısar
            self.assertTrue(y <= max(once, 0.0) + 1e-9)

    def test_sinyal_kesilirse_kalkmaz_gaz_birakilmadan_firlamaz(self):
        d = self.kur()
        q = self.hazirla(d)
        self.tut(d, q, 1.0)
        d.sur(3, (1.0, 0.0))                                  # tut sinyali kesildi, gaz hâlâ basılı
        self.assertEqual((q.durum, round(d.v, 3)), ("iptal", 0.0))
        self.assertIn("kesildi", q.neden)
        d.sur(0.2)
        d.sur(1, (0.5, 0.0))
        self.assertGreater(d.v, 0.5)                          # bırakıp yeniden basınca normal sürüş

    def test_vazgec_firlatmaz(self):
        d = self.kur()
        q = self.hazirla(d)
        self.tut(d, q, 1.0)
        q.emir("vazgec", {})
        d.sur(1, (1.0, 0.0))
        self.assertEqual(round(d.v, 3), 0.0)

    def test_tutmadan_gaz_gitmez(self):
        d = self.kur()
        q = self.hazirla(d)
        d.sur(1, (1.0, 0.0))
        self.assertEqual((q.durum, round(d.v, 3)), ("hazir", 0.0))

    def test_stop_ustundur(self):
        d = self.kur()
        q = self.hazirla(d)
        self.tut(d, q, 1.0)
        q.emir("birak", {})
        d.sur(0.6, (1.0, 0.0))
        d.p.set_lock(True)
        d.sur(1.5, (1.0, 0.0))
        self.assertEqual((q.durum, d.p.out_t), ("iptal", 0.0))
        self.assertLess(d.v, 0.4)

    def test_kosullar(self):
        d = self.kur()
        q = d.y.parca["kalkis"]
        self.assertIn("boş", q.emir("hazirla", {}))
        d.app["cocuk"] = types.SimpleNamespace(mod=True)
        self.assertIn("sahibi", q.emir("hazirla", {"bos": True}))
        d.app.clear()
        d.p.assist = False
        d.sur(0.2)
        self.assertIn("Asistan", q.emir("hazirla", {"bos": True}))
        d.p.assist = True
        d.sur(0.5)
        d.p.set_mode(index=0)
        n = q.emir("hazirla", {"bos": True})
        self.assertIn("Hız sınırı", n)
        d.p.set_mode(index=2)
        d.sur(1, (0.5, 0.0))
        self.assertEqual(q.emir("hazirla", {"bos": True}), "Önce dur")

    def test_onu_kapali(self):
        d = self.kur(duvarlar=[(1.5, -2, 1.5, 2)])
        self.assertEqual(d.y.parca["kalkis"].emir("hazirla", {"bos": True}), "Önünde engel var")

    def test_kol_tetikleri(self):
        d = self.kur()
        q = self.hazirla(d)
        p = d.p

        def pad(g, f, sn):
            for _ in range(round(sn / 0.02)):
                p.kol_tetik = (g, f)
                p.command("pad", g - f, 0.0, False)
                d.adim()
        pad(1.0, 1.0, 1.0)
        self.assertEqual((q.durum, round(d.v, 3)), ("kurulu", 0.0))
        pad(1.0, 0.0, 1.0)
        self.assertGreater(d.v, 1.0)
        self.assertIn(q.durum, ("kosu", "bitti"))

    def test_patinajda_egri_yatiklasir(self):
        d = self.kur()
        q = self.hazirla(d)
        self.tut(d, q, 1.0)
        q.emir("birak", {})
        d.sur(0.4, (1.0, 0.0))
        a = q.a
        d.patinaj = 2.5
        d.sur(0.5, (1.0, 0.0))
        self.assertTrue(q.kaydi)
        self.assertLess(q.a, a)

    def test_kayit_saklanir(self):
        yer = self.dizin()
        d = self.kur(dizin=yer)
        self.ayarla(d, "kalkis", zemin="kaygan")
        d.y.kapat()
        e = self.kur(dizin=yer)
        self.assertEqual(e.y.parca["kalkis"].ayar["zemin"], "kaygan")
        self.assertEqual(e.y.parca["kalkis"].durum, "kapali")


class KaymaKontrol(Taban):
    def kaygan(self, d, mu):
        """Tekerin gövdeden ayrı döndüğü fizik: lastik en çok mu·g iletir, kilitlenen ya da boşa dönen teker biraz daha az."""
        d.w = 0.0
        d.enkay, d.kaymalar = [0.0, 0.0], []

        def fizik(dt):
            o, vf = d.p.out_t, d.g["v_full_mps"]
            for _ in range(4):
                h = dt / 4
                kay = d.w - d.v
                f = mu * 9.81 * (max(-1.0, min(1.0, kay / 0.12)) if abs(kay) < 0.4 else math.copysign(0.75, kay))
                motor = (o * vf - d.w) / 0.12 if o > 0.012 else -math.copysign(min(abs(d.w) / h, 45.0 * -o), d.w) if o < -0.02 and d.w > 0 else -0.8 * d.w
                motor = max(-45.0, min(35.0, motor))
                d.w = max(0.0, d.w + (motor - 3.0 * f) * h)
                d.v = max(0.0, d.v + f * h)
            d.enkay = [max(d.enkay[0], d.w - d.v), max(d.enkay[1], d.v - d.w)]
            for _ in range(2):
                o = d.s.imu(d.v, 0.0, dt / 2)
                if d.esp.imu:
                    d.esp.ornekler.append((d.k.saat.t, o))
            d.kaymalar.append(d.w - d.v)
            d.esp.don(d.w * dt)
        d.fizik = fizik

    def kos(self, mu, ayar, sur, sn, mod=2):
        d = self.kur(degis=sik, app={"sim": True}, mod=mod)
        d.p.assist = False
        if ayar:
            self.ayarla(d, "kayma", **ayar)
        self.kaygan(d, mu)
        d.sur(sn, sur)
        return d

    def test_bugunku_sensorle_acilmaz_nedenini_soyler(self):
        d = self.kur(app={"sim": True})
        n = d.y.sec("kayma", {"cekis": True})
        self.assertIn("4,7 cm", n)
        self.assertIn("8–12 mıknatıs", n)
        self.assertEqual(d.y.parca["kayma"].ayar, {"cekis": False, "abs": False})
        self.assertEqual(d.y.ozet()["kayma"]["engel"], n)

    def test_gercek_aracta_sik_sensorle_de_acilmaz(self):
        d = self.kur(degis=sik)
        self.assertIn("yalnız benzetimde", d.y.sec("kayma", {"abs": True}))

    def test_cekis_patinaji_azaltir(self):
        a = self.kos(0.2, None, (1.0, 0.0), 2.0)
        b = self.kos(0.2, {"cekis": True}, (1.0, 0.0), 2.0)
        ort = lambda d: sum(d.kaymalar) / len(d.kaymalar)      # noqa: E731
        self.assertLess(ort(b), 0.7 * ort(a))
        self.assertGreater(b.v, 0.9 * a.v)                    # gazı kısmak hızlanmayı öldürmedi
        self.assertGreater(b.y.parca["kayma"].say["cekis"], 0)

    def test_iyi_zeminde_karismaz(self):
        a = self.kos(1.0, None, (0.6, 0.0), 2.0)
        b = self.kos(1.0, {"cekis": True, "abs": True}, (0.6, 0.0), 2.0)
        self.assertAlmostEqual(a.v, b.v, delta=0.1)

    def fren(self, mu, ayar, asistan=False):
        d = self.kos(mu, ayar, (0.6, 0.0), 6.0)
        d.enkay, v0, x0 = [0.0, 0.0], d.v, d.s.x
        d.kilit = 0
        if asistan:
            ham = d.p.pa.step
            d.p.assist = True

            def step(*a):
                r = ham(*a)
                d.p.pa.brake = 0.7 if d.v > 0.1 else 0.0
                return r
            d.p.pa.step = step
        cik = []

        def her(w):
            cik.append(w.p.out_t)
            w.kilit += w.v > 0.8 and w.w < 0.3 * w.v
        d.sur(4.0, (-1.0 if not asistan else 0.0, 0.0), her=her)
        return d, v0, d.s.x - x0, cik

    def test_abs_kilitlenmeyi_azaltir_yolu_belirgin_uzatmaz(self):
        a, v0, yol0, _ = self.fren(0.35, None)
        b, v1, yol1, cik = self.fren(0.35, {"abs": True})
        self.assertAlmostEqual(v0, v1, delta=0.1)
        self.assertGreater(a.kilit, 5)
        self.assertLess(b.kilit, 0.7 * a.kilit)
        self.assertLess(yol1, 1.15 * yol0, (yol0, yol1))
        self.assertGreater(b.y.parca["kayma"].say["abs"], 0)
        self.assertTrue(b.p.esc_fwd or b.v < 0.05)            # fren darbesi geri vitese dönmedi

    def test_asistan_freni_hic_azalmaz(self):
        a, _, yol0, c0 = self.fren(0.35, None, asistan=True)
        b, _, yol1, c1 = self.fren(0.35, {"abs": True}, asistan=True)
        self.assertEqual(b.y.parca["kayma"].say["abs"], 0)
        self.assertAlmostEqual(yol0, yol1, delta=0.02)

    def test_stop_freni_azalmaz(self):
        d = self.kos(0.35, {"abs": True}, (0.6, 0.0), 5.0)
        d.p.set_lock(True)
        c = []
        d.sur(1.0, her=lambda w: c.append((w.p.v, w.p.out_t)))
        self.assertTrue(all(o == -0.5 for v, o in c if v > 0.35))
        self.assertEqual(d.y.parca["kayma"].say["abs"], 0)

    def test_sensor_kopunca_cekilir(self):
        d = self.kos(0.2, {"cekis": True}, (1.0, 0.0), 0.5)
        d.esp.imu = False
        d.sur(1.0, (1.0, 0.0))
        self.assertEqual((d.y.parca["kayma"].kat, d.y.parca["kayma"].calisan), (1.0, None))


class Kendi(Taban):
    A = {"ad": "Pazar", "hizlanma": 20, "direksiyon": 10, "savrulma": 0, "birakma": 50}

    def kaydet(self, d, **k):
        q = d.y.parca["kendi"]
        self.assertIsNone(q.emir("kaydet", {**self.A, **k}))
        return q

    def test_kaydedilir_secilir_saklanir(self):
        yer = self.dizin()
        d = self.kur(dizin=yer)
        q = self.kaydet(d)
        self.assertEqual(q.simdi["ad"], "Pazar")
        d.y.kapat()
        e = self.kur(dizin=yer)
        self.assertEqual(e.y.parca["kendi"].simdi["ad"], "Pazar")

    def test_normalden_hizli_olamaz(self):
        iz = {}
        for ad, k in (("n", None), ("b", {}), ("c", {"hizlanma": 100, "direksiyon": 100, "birakma": 0})):
            d, v = self.kur(), []
            iz[ad] = v
            if k is not None:
                self.kaydet(d, **k)
            d.sur(1.5, (0.8, 0.6), her=lambda w, v=v: v.append((w.v, abs(w.p.out_s))))
        self.assertTrue(all(y[0] <= x[0] + 1e-6 for x, y in zip(iz["n"], iz["b"])))
        self.assertLess(iz["b"][25][0], 0.8 * iz["n"][25][0])
        self.assertLess(iz["b"][3][1], iz["n"][3][1])         # direksiyon daha yavaş açılır
        for x, y in zip(iz["n"], iz["c"]):                    # varsayılan kaydırıcılar Normal'in kendisidir
            self.assertAlmostEqual(x[0], y[0], places=6)

    def test_direksiyon_toplama_serbest(self):
        d = self.kur()
        self.kaydet(d)
        d.sur(1.5, (0.3, 1.0))
        d.sur(0.02, (0.3, 0.0))
        self.assertAlmostEqual(d.p.out_s, 0.0, places=6)

    def test_birakma_freni(self):
        v = []
        for x in (0, 100):
            d = self.kur()
            self.kaydet(d, hizlanma=100, birakma=x)
            d.sur(3, (0.6, 0.0))
            d.sur(0.6)
            v.append(d.v)
        self.assertLess(v[1], v[0] - 0.5)

    def test_aralik_disi_ve_ad(self):
        d = self.kur()
        q = d.y.parca["kendi"]
        for k in ({"hizlanma": 101}, {"direksiyon": -1}, {"savrulma": 5.5}, {"birakma": True}):
            self.assertEqual(q.emir("kaydet", {**self.A, **k}), "Ayar kabul edilmedi")
        self.assertEqual(q.emir("kaydet", {**self.A, "ad": "  "}), "Karaktere bir ad ver")
        self.kaydet(d)
        self.assertEqual(q.emir("kaydet", {**self.A, "ad": "PAZAR"}), "Bu adda bir karakter var")
        for i in range(5):
            self.kaydet(d, ad=f"K{i}")
        self.assertIn("En çok 6", q.emir("kaydet", {**self.A, "ad": "Fazla"}))

    def test_giderken_degismez(self):
        d = self.kur()
        d.sur(1, (0.5, 0.0))
        self.assertEqual(d.y.parca["kendi"].emir("kaydet", self.A), d.y.DUR)

    def test_sil_ve_geri_al(self):
        d = self.kur()
        q = self.kaydet(d)
        kim = q.ayar["secili"]
        self.assertIsNone(q.emir("sil", {"id": kim}))
        self.assertEqual((q.ayar["liste"], q.simdi), ([], None))
        self.assertIsNone(q.emir("geri", {}))
        self.assertEqual(q.ayar["liste"][0]["id"], kim)

    def test_hazir_karakter_secilince_birakilir(self):
        d = self.kur()
        q = self.kaydet(d)
        d.p.karakter.sec("kaygan", d.k.saat())
        d.sur(0.1)
        self.assertIsNone(q.simdi)
        self.assertIsNone(d.y.sec("kendi", {"secili": q.ayar["liste"][0]["id"]}))
        self.assertEqual(d.p.karakter.secili, "normal")


class Kit(Taban):
    def tak_kit(self, d, ad, kilitli=True):
        d.cfg["kit"] = d.p.cfg["kit"] = "oto"
        d.p.zones.kit_okunan = lambda: ad
        if kilitli:
            d.p.set_lock(True)
        d.sur(0.3)

    def test_guc_olcu_ve_uyari(self):
        d = self.kur()
        p = d.p
        dev, gen = p.yardim.h.a["devrilme"]["ac_derece"], p.cfg["geometry"]["half_width_m"]
        self.tak_kit(d, "guc")
        o = d.y.detay()["kit"]
        self.assertEqual((o["uygulanan"], o["bekliyor"], o["devrilme"], p.karakter.secili), ("guc", False, dev - 6, "hali"))
        self.assertAlmostEqual(p.pa.g["half_width_m"], gen + 0.01)
        self.assertEqual(d.y.parca["viraj"].sinir(), 5.0)      # viraj sınırı kapalıyken de
        self.assertTrue(o["uyari"])
        self.tak_kit(d, "yok")
        self.assertEqual((p.yardim.h.a["devrilme"]["ac_derece"], p.cfg["geometry"]["half_width_m"], p.karakter.secili), (dev, gen, "normal"))
        self.assertIsNone(d.y.parca["viraj"].sinir())

    def test_yalniz_kilitliyken(self):
        d = self.kur()
        self.tak_kit(d, "guc", kilitli=False)
        o = d.y.ozet()["kit"]
        self.assertEqual((o["kit"], o["uygulanan"], o["bekliyor"], d.p.karakter.secili), ("guc", "yok", True, "normal"))
        d.p.set_lock(True)
        d.sur(0.1)
        self.assertFalse(d.y.ozet()["kit"]["bekliyor"])

    def test_giderken_okunan_kit_sensoru_kapatmaz(self):
        d = self.kur()
        self.tak_kit(d, "yok", kilitli=False)
        d.sur(2, (0.5, 0.0))
        d.p.zones.kit_okunan = lambda: "gizlilik"
        d.sur(0.5, (0.5, 0.0))
        self.assertEqual((d.p.kit, d.p.sonar.kapali), ("yok", ()))
        d.sur(5)
        self.assertEqual(d.p.kit, "gizlilik")

    def test_hiz_kiti_hizi_yukseltmez(self):
        v = []
        for ad in ("yok", "hiz"):
            d = self.kur()
            sinir = [m["limit"] for m in d.p.cfg["modes"]]
            self.tak_kit(d, ad)
            self.assertEqual((d.y.ozet()["kit"]["uygulanan"], [m["limit"] for m in d.p.cfg["modes"]], d.p.karakter.secili), (ad, sinir, "normal"))
            d.p.set_lock(False)
            d.sur(3)
            d.sur(4, (1.0, 0.0))
            v.append(d.v)
        self.assertGreater(v[0], 2.0)
        self.assertLessEqual(v[1], v[0] + 1e-3)

    def test_yavas_karakter_hizlanmaz(self):
        d = self.kur()
        d.p.karakter.sec("kaygan", d.k.saat())
        self.tak_kit(d, "guc")
        self.assertEqual(d.p.karakter.secili, "kaygan")
        self.tak_kit(d, "yok")
        self.assertEqual(d.p.karakter.secili, "kaygan")

    def test_sahibin_sonraki_secimi_kalir(self):
        d = self.kur()
        self.tak_kit(d, "guc")
        d.p.karakter.sec("eco", d.k.saat())
        self.tak_kit(d, "yok")
        self.assertEqual(d.p.karakter.secili, "eco")

    def test_teker_capi(self):
        d = self.kur()
        self.tak_kit(d, "yok")
        self.assertIsNone(d.y.sec("kit", {"cap": {"guc": 108}}))
        self.assertAlmostEqual(d.p.cfg["esp32"]["wheel_d_m"], 0.100)
        self.tak_kit(d, "guc")
        self.assertAlmostEqual(d.p.cfg["esp32"]["wheel_d_m"], 0.108)
        self.tak_kit(d, "yok")
        self.assertAlmostEqual(d.p.cfg["esp32"]["wheel_d_m"], 0.100)
        self.assertIn("80 ile 120", d.y.sec("kit", {"cap": {"guc": 60}}))

    def test_isik_paketleri_var(self):
        import isik_paket
        kimlik = {x["id"] for x in isik_paket.HAZIR}
        self.assertTrue({k["isik"] for k in kit_davranis.KIT.values() if k["isik"]} <= kimlik)


class Kurallar(Taban):
    def test_bozulan_parca_direksiyonu_birakir(self):
        d = self.kur()
        d.y.parca["kendi"].direksiyon = lambda *a: 1 / 0
        d.sur(0.5, (0.3, 0.5))
        self.assertIn("kendi", d.y.bozuk)
        self.assertNotAlmostEqual(d.p.out_s, 0.0)

    def test_direksiyona_buyuten_parca_yok_sayilir(self):
        s = []
        for boz in (False, True):
            d = self.kur()
            if boz:
                d.y.parca["kendi"].direksiyon = lambda s, *x: 1.0
                d.y.parca["savrulma"].direksiyon = lambda s, *x: s + 0.5
            d.sur(0.5, (0.3, 0.3))
            s.append(d.p.out_s)
        self.assertGreater(s[0], 0.05)
        self.assertAlmostEqual(s[0], s[1], places=6)

    def test_sabitler(self):
        self.assertLessEqual(math.pi * 0.1 / 26.5, kayma_kontrol.ADIM_COK)
        self.assertGreater(math.pi * 0.1 / 6.62, kayma_kontrol.ADIM_COK)
        self.assertGreater(kalkis_kipi.NABIZ_S, 0.2)
        self.assertTrue(bm)
