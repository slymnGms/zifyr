# -*- coding: utf-8 -*-
"""Sağlık geçmişi: soğutma, servo ve lastik eğilimi, pil etiketi, arıza raporu, parça fotoğrafı ve web uçları.
Ölçümlerin hepsi benzetimdir; gerçek araçta hiçbiri denenmedi. Çalıştır:  python3 -m unittest tests.test_saglik_gecmisi"""
import csv
import io
import json
import random
import tempfile
import time
import types
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import tests.test_olcumler as to
from tests.ortak import ayar

bm, _ = ayar()
import ariza_raporu as ar                                    # noqa: E402
import egilim as eg                                          # noqa: E402
import kara_kutu as kk                                       # noqa: E402
import konum_sim                                             # noqa: E402
import lastik_asinma as la                                   # noqa: E402
import olcum_kaydi as ok                                     # noqa: E402
import ozellik                                               # noqa: E402
import parca_foto as pf                                      # noqa: E402
import pil_saglik as ps                                      # noqa: E402
import saglik_gecmisi as sg                                  # noqa: E402
import servo_saglik as sv                                    # noqa: E402
import sogutma as so                                         # noqa: E402

T0 = 1798205400.0


class Gecici(unittest.TestCase):
    def setUp(self):
        k = tempfile.TemporaryDirectory()
        self.addCleanup(k.cleanup)
        self.k, self.gun, self.t = Path(k.name), 0, 100.0

    def saat(self):
        return T0 + 86400 * self.gun

    def izle(self, o):
        self.addCleanup(o.kayit.kapat)
        return o


class Kiyas(unittest.TestCase):
    def test_az_kosul_ve_oran(self):
        s = [{"x": v, "h": h} for v, h in ((10, 20), (11, 20), (12, 20), (30, 5), (30, 5), (30, 5))]
        self.assertEqual(eg.kiyas(s[:4], lambda x: x["x"]), {"durum": "az", "kalan": 2})
        self.assertEqual(eg.kiyas(s, lambda x: x["x"], lambda x, son: abs(x["h"] - son[0]["h"]) < 5)["durum"], "kosul")
        k = eg.kiyas(s, lambda x: x["x"])
        self.assertEqual((k["ilk"], k["son"], k["fark"]), (11, 30, 19))


# --- 1. Soğutma --------------------------------------------------------------
class Sogutma(Gecici):
    def ac(self, **k):
        return self.izle(so.Sogutma(self.k, self.saat, **k))

    def surus(self, s, hava=25.0, isinma=20.0, akim=5.0, guc=0.5, fan=1.0, sn=130, gurultu=0.2):
        r = random.Random(int(self.t))
        z = types.SimpleNamespace(ops={"sht40": hava is not None}, z={
            k: {"online": True, "air": hava if k == "M" else None, "temp": 0, "fan": round(255 * guc), "rpm": [round(5000 * guc * fan)] * n} for k, n in (("F", 1), ("M", 1), ("R", 2))})
        p = types.SimpleNamespace(zones=z, power=types.SimpleNamespace(state="on"), battery=types.SimpleNamespace(a_ham=akim))
        for _ in range(sn * 2):
            self.t += 0.5
            for v in z.z.values():
                v["temp"] = (hava or 25.0) + isinma + r.gauss(0, gurultu)
            s.adim(self.t, p)
        p.power.state = "off"
        s.adim(self.t, p)
        self.gun += 1

    def test_saglam_arac_uyarmaz(self):
        s = self.ac()
        for i in range(8):
            self.surus(s, hava=22 + i % 3, isinma=20 + i % 2)
        k = s.karne()
        self.assertFalse(k["uyari"])
        self.assertEqual({x["isi"]["sonuc"] for x in k["kartlar"]}, {"sabit"})

    def test_tikali_filtre_ve_sicak_gun_ayrilir(self):
        s = self.ac()
        for _ in range(4):
            self.surus(s, hava=22)
        for _ in range(3):
            self.surus(s, hava=28)                           # sıcak gün: kart da sıcak ama fark aynı
        self.assertFalse(s.karne()["uyari"])
        for _ in range(3):
            self.surus(s, hava=24, isinma=30)
        k = s.karne()
        self.assertTrue(k["uyari"])
        a = next(x for x in k["kartlar"] if x["ad"] == "Ana kart")["isi"]
        self.assertEqual(a["sonuc"], "sicak")
        self.assertAlmostEqual(a["fark"], 10, delta=1)

    def test_yuk_farkli_ise_karsilastirilmaz(self):
        s = self.ac()
        for _ in range(3):
            self.surus(s, akim=2.0, isinma=12)
        for _ in range(3):
            self.surus(s, akim=20.0, isinma=30)
        self.assertEqual({x["isi"]["durum"] for x in s.karne()["kartlar"]}, {"az"})

    def test_cok_farkli_hava_karsilastirilmaz(self):
        s = self.ac()
        for h in (5, 5, 5, 30, 30, 30):
            self.surus(s, hava=h, isinma=20 if h == 5 else 35)
        k = s.karne()
        self.assertEqual({x["isi"]["durum"] for x in k["kartlar"]}, {"kosul"})
        self.assertFalse(k["uyari"])

    def test_yavaslayan_fan_hava_sensoru_olmadan_gorulur(self):
        s = self.ac()
        for i in range(6):
            self.surus(s, hava=None, guc=0.5 if i < 3 else 0.7, fan=1.0 if i < 3 else 0.7)
        k = s.karne()
        self.assertEqual((k["hava"], k["uyari"]), (None, True))
        self.assertEqual({f["sonuc"] for x in k["kartlar"] for f in x["fan"]}, {"yavas"})
        self.assertTrue(all(x["isi"] is None for x in k["kartlar"]), "hava ölçülmüyorsa ısınma sonucu verilmez")

    def test_benzetim_kusuru_ve_bastan(self):
        s = self.ac(kusur={"filtre": 1.0})
        for i in range(6):
            s.kusur = {"filtre": 1.0 if i < 3 else 1.6}
            self.surus(s)
        self.assertTrue(s.karne()["uyari"])
        s.bastan()
        self.assertEqual((s.karne()["surus"], s.karne()["uyari"]), (0, False))

    def test_oturmamis_sicaklik_ve_fan_kapali_sayilmaz(self):
        s = self.ac()
        self.surus(s, gurultu=6.0, guc=0.1)
        self.assertEqual(s.karne()["surus"], 0)

    def test_kayit_okunur(self):
        s = self.ac()
        self.surus(s)
        s.kapat()
        self.assertEqual(self.ac().karne()["surus"], 1)


# --- 3. Servo ----------------------------------------------------------------
class Servo(Gecici):
    C = {"takili": True, "sont_ohm": 0.02, "kazanc": 20}

    def ac(self, **k):
        return self.izle(sv.ServoSaglik(self.k, self.saat, k.pop("c", self.C), **k))

    def surus(self, s, v=1.0, sn=40, kilit=False):
        p = types.SimpleNamespace(power=types.SimpleNamespace(state="on"), out_s=0.0, v=v, locked=kilit)
        for i in range(sn * 50):
            self.t += 0.02
            f = i % 100                                      # 1 sn: 0,3 sn'de sola, 0,2 sn bekle; sonra geri
            p.out_s = 0.5 * min(1.0, f / 15) if f < 50 else 0.5 * max(0.0, 1 - (f - 50) / 15)
            s.adim(self.t, p)
        p.power.state = "off"
        s.adim(self.t, p)
        self.gun += 1

    def dene(self, *cift):
        s = self.ac(sahte=sv.SahteServo())
        for surtunme, takilma in cift:
            s.sahte.s, s.sahte.t = surtunme, takilma
            self.surus(s)
        return s.karne()

    def test_saglam(self):
        k = self.dene(*[(1, 1)] * 7)
        self.assertEqual((k["sonuc"], k["uyari"]), ("sabit", False))
        self.assertAlmostEqual(k["don"]["son"], 0.7, delta=0.05)

    def test_artan_surtunme(self):
        self.assertEqual(self.dene(*[(1, 1)] * 3, *[(1.4, 1)] * 3)["sonuc"], "artti")
        k = self.dene(*[(1, 1)] * 3, *[(1.8, 1)] * 3)
        self.assertTrue(k["uyari"])

    def test_takilan_disli(self):
        self.assertEqual(self.dene(*[(1, 1)] * 3, *[(1, 2.2)] * 3)["sonuc"], "takilma")

    def test_dururken_hizliyken_ve_kilitliyken_olculmez(self):
        s = self.ac(sahte=sv.SahteServo())
        self.surus(s, v=0.0)
        self.surus(s, v=4.0)
        self.surus(s, kilit=True)
        self.assertEqual(s.karne()["surus"], 0)

    def test_takili_degilse_calismaz(self):
        s = self.ac(c={**self.C, "takili": False}, sahte=sv.SahteServo())
        self.surus(s)
        k = s.karne()
        self.assertEqual((k["takili"], k["surus"], k["sonuc"]), (False, 0, None))

    def test_kart_gerilimi_ampere_cevrilir(self):
        s = self.ac(volt=lambda: 0.28)
        self.surus(s)
        self.assertAlmostEqual(s.d["surus"][0]["don"], 0.7)
        for v in (None, 5.1, 0.0):                           # susan kart, yükselticinin üst ucu, kopuk tel
            s.volt = lambda v=v: v
            self.surus(s)
        self.assertEqual(s.karne()["surus"], 1)

    def test_ayar_denetlenir(self):
        import koruma
        for q in ({"sont_ohm": 0}, {"kazanc": 0}, {"takili": "evet"}, {"yok": 1}):
            with self.assertRaises(ValueError, msg=str(q)):
                koruma.ayar({"koruma": {"servo_akimi": q}})
        self.assertFalse(koruma.ayar({})["servo_akimi"]["takili"], "satın alınmamış parça takılı sayılmaz")


# --- 4. Lastik ---------------------------------------------------------------
class Lastik(Gecici):
    def ac(self, kusur=1.0):
        return self.izle(la.LastikAsinma(self.k, self.saat, lambda: 0.100, kusur))

    def surus(self, s, oran=1.0, v=3.5, sn=130, viraj=False, uydu=11, patinaj=False, sapma=0.0):
        """oran: gerçek çapın ayardakine oranı. Teker v ölçer, gövde v × oran gider. GPS: konum_sim'in gürültülü hızı."""
        a = konum_sim.SahteArac(0.33, tohum=int(self.gun) + 1)
        a.uydu = uydu
        f = lambda on: types.SimpleNamespace(on=on)      # noqa: E731
        p = types.SimpleNamespace(power=types.SimpleNamespace(state="on"), speed_src="wheel", v=v,
                                  yardim=types.SimpleNamespace(bozuk=None, h=types.SimpleNamespace(wz=0.0, m={"patinaj": f(patinaj), "savrulma": f(False)})))
        for i in range(sn * 50):
            self.t += 0.02
            p.yardim.h.wz = 0.8 if viraj else 0.0
            a.imu(v * oran, 0.0, dt=0.02)
            if (g := a.gps()):
                g["gspd"] += sapma
                s.gps(self.t, g, p.v)
            s.adim(self.t, p)
        p.power.state = "off"
        s.adim(self.t, p)
        self.gun += 1

    def test_yeni_lastik_ve_gurultu(self):
        s = self.ac()
        for _ in range(8):
            self.surus(s)
        k = s.karne()
        self.assertEqual((k["sonuc"], k["uyari"], k["ayarKaymis"]), ("sabit", False, False))
        self.assertAlmostEqual(k["cap"], 100, delta=1)

    def test_asinma(self):
        for oran, sonuc in ((0.96, "azaldi"), (0.93, "degistir")):
            s = self.ac()
            s.bastan()
            for i in range(6):
                self.surus(s, 1.0 if i < 3 else oran)
            k = s.karne()
            self.assertEqual(k["sonuc"], sonuc)
            self.assertAlmostEqual(k["yuzde"], 100 * (1 - oran), delta=1)
            self.assertTrue(k["ayarKaymis"], "çevre ayarı da eskidi")

    def test_kotu_kosulda_olculmez(self):
        s = self.ac()
        for k in ({"viraj": True}, {"uydu": 5}, {"v": 1.0}, {"v": 7.0}, {"patinaj": True}, {"sn": 40}, {"sapma": 3.0}):
            self.surus(s, **k)
            self.assertEqual(s.karne()["surus"], 0, k)

    def test_ayari_degistirmez(self):
        s, cap = self.ac(0.93), [0.1]
        s.cap_m = lambda: cap[0]
        for _ in range(6):
            self.surus(s)
        self.assertEqual(cap, [0.1])
        self.assertAlmostEqual(s.karne()["cap"], 93, delta=1)
        cap[0] = 0.093                                       # kullanıcı çevreyi düzeltti; teker artık doğru ölçer
        s.kusur = 1.0
        for _ in range(3):
            self.surus(s)
        self.assertEqual(s.karne()["sonuc"], "sabit", "ayar değişince çap kıyası bozulmaz")


# --- 2. Pil etiketi -----------------------------------------------------------
class PilEtiketi(Gecici):
    def ac(self):
        return self.izle(ps.PilSaglik(self.k, bm.cell_percent, 3, 5000, self.saat))

    def cek(self, s, mah, v=11.0, a=10.0):
        b = types.SimpleNamespace(sim=False, ina=types.SimpleNamespace(batt_temp=lambda: 31.0), v=v, v_ham=v, a_ham=a, cells=[v / 3, v / 3 - 0.05, v / 3], pct=60, mah=0.0, _t_prev=0.0)
        p = types.SimpleNamespace(battery=b, out_t=0.4)
        for _ in range(round(mah * 3.6 / a / 0.25) + 1):
            self.t += 0.25
            b._t_prev = self.t
            s.adim(self.t, p)

    def test_kullanim_takili_pile_yazilir(self):
        s = self.ac()
        self.cek(s, 1000)
        self.assertIsNone(s.yeni())
        self.cek(s, 2500, v=9.9)
        s.surus_bitti()
        a, b = s.kartlar()
        self.assertEqual((a["dongu"], b["dongu"], b["takili"]), (0.2, 0.5, True))
        self.assertAlmostEqual(a["dusuk"], 3.62, delta=0.01)
        self.assertAlmostEqual(b["dusuk"], 3.25, delta=0.01)
        self.assertEqual(b["sicak"], 31.0)
        s.kapat()
        self.assertEqual([x["dongu"] for x in self.ac().kartlar()], [0.2, 0.5], "kapanıp açılınca da durur")

    def test_etiket_kalici_ve_benzersiz(self):
        s = self.ac()
        kod = s.etiket(1)
        self.assertRegex(kod, "^[A-HJ-NP-Z2-9]{8}$")
        s.kapat()
        s = self.ac()
        self.assertEqual(s.bul(kod)["no"], 1)
        self.assertIsNone(s.bul("YANLISKO"))
        self.assertIsNone(s.bul(["x"]))
        self.assertIsNone(s.etiket(9))

    def test_etiketsiz_eski_kayit(self):
        """Etiketten önce yazılmış pil geçmişi silinmeden açılır."""
        from kalici import Kalici
        k = Kalici(self.k, "pil_saglik")
        k.yaz({"aktif": 2, "piller": [{"no": n, "saat": T0, "surus": [{"saat": T0, "r": 41.0, "n": 20, "fark": 5, "c": 24.0}], "kap": []} for n in (1, 2)]})
        k.kapat()
        s = self.ac()
        l = s.kartlar()
        self.assertEqual([(x["no"], x["surus"], x["dongu"]) for x in l], [(1, 1, 0.0), (2, 1, 0.0)])
        self.assertNotEqual(l[0]["kod"], l[1]["kod"])

    def test_ad(self):
        s = self.ac()
        s.adla(1, "  Mavi\n\u202e bant " + "x" * 40)
        self.assertEqual(s.kartlar()[0]["ad"], ("Mavi bant " + "x" * 40)[:ps.AD_BOY])
        s.kapat()
        self.assertEqual(self.ac().kayit.durum, "tamam")


# --- 5. Arıza raporu ----------------------------------------------------------
GIZLI = {"ssid": "EvAgi-Mavi", "parola": "cokgizli1234", "pin": "482913", "ad": "Denizin Arabasi", "ip": "192.168.1.37", "anahtar": "tok_9f8e7d6c5b4a",
         "pil": "Mavi bant", "lat": 41.0123456, "lon": 28.9765432, "kisi": "Nehir"}
JPEG = b"\xff\xd8\xff\xe1\x00\x0fExif\x00\x00GPS4101" + b"\xff\xc0\x00\x0b\x08\x03\x20\x04\x00\x01\x01\x11\x00" + b"\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00" + b"\x12\x34\xff\x00\x56" + b"\xff\xd9"


def kayit_yaz(klasor, ek=None, tur="carpma"):
    y = Path(klasor) / f"000007-{tur}.zkk"
    d = kk.Dosya(y, {"surum": 1, "arac": GIZLI["ad"], "saat": T0, "ag": GIZLI["ssid"]}, 0.0, 2.0)
    for i in range(1000):
        t = i * 0.1
        d.yaz("O", t, {"v": 2.5, "g": 0.4, "e": 11.1, "i": 9.0, "u": [1.2] * 12, "hc": [3.7] * 3, "sk": [41.0, 42.0, None], "lat": GIZLI["lat"], "lon": GIZLI["lon"],
                       "sat": 11, "kod": ["P-041"] if t > 55 else [], "as": GIZLI["kisi"], **(ek or {})})
        if i == 500:
            d.yaz("E", t, {"tur": tur, "ad": GIZLI["ad"], "metin": f"Ağ: {GIZLI['ssid']} {GIZLI['ip']}", "kod": GIZLI["pin"]})
            d.yaz("G", t, JPEG)
    d.bitir(100.0)
    return next(Path(klasor).glob("000007-*"))


class Rapor(Gecici):
    DTC = bm.DTC_TABLE
    PARCA = {ad for ad, _ in ozellik.PARCA.values()}

    def yap(self, **k):
        a = dict(surum="0.4.0", kartlar={"F": "0.3.0", "M": "0.3.0", "R": None}, profil="zifyr", olcek="1/8", kodlar=[("P-041", None)], gecmis=[("C-062", "F")],
                 eksik=["düşme sensörü"], egilim={"sogutma": "sicak"}, olay=None, dtc=self.DTC, parca=self.PARCA)
        return ar.hazirla(**{**a, **k})

    def acik(self, veri):
        with zipfile.ZipFile(io.BytesIO(veri)) as z:
            return {n: z.read(n).decode("utf-8-sig") for n in z.namelist()}

    def test_son_olay_ve_icerik(self):
        o = ar.olay_ozeti("carpma", kayit_yaz(self.k))
        d = self.acik(ar.dosya(self.yap(olay=o)))
        self.assertEqual(set(d), {"rapor.txt", "report.txt", "rapor.json", "olcum.csv"})
        self.assertIn("P-041  Pi sıcak", d["rapor.txt"])
        self.assertIn("Çarpma", d["rapor.txt"])
        self.assertIn("Arka kart: yanıt vermiyor", d["rapor.txt"])
        s = list(csv.reader(io.StringIO(d["olcum.csv"]), delimiter=";"))
        self.assertEqual(len(s) - 1, 601)
        self.assertEqual((s[1][0], s[-1][0]), ("-30,0", "30,0"))
        self.assertEqual(s[1][s[0].index("hiz_mps")], "2,5")

    def test_ingilizcesi(self):
        o = ar.olay_ozeti("carpma", kayit_yaz(self.k))
        d = self.acik(ar.dosya(self.yap(olay=o)))
        for y in ("ZIFYR FAULT REPORT", "P-041  Pi hot (> 80 °C)", "Rear board: not responding", "Crash", "Board heating: Hotter than the first drives"):
            self.assertIn(y, d["report.txt"])
        self.assertEqual(d["report.txt"].count("\n"), d["rapor.txt"].count("\n"))

    def test_ingilizcede_cevrilmemis_ad_kalmaz(self):
        """Rapora girebilen her ad çevrilidir; adı aynı kalanlar burada sayılır."""
        S = ar.ingilizce()
        for x in (*(m[0] for m in self.DTC.values()), *self.PARCA, *kk.TURLER.values(), *ar.KONU.values(), *ar.EGILIM.values(), *ar.KART.values()):
            self.assertIn(x, S)
        r = self.yap(kodlar=[(k, "M") for k in self.DTC], eksik=sorted(self.PARCA), olay=ar.olay_ozeti("carpma", kayit_yaz(self.k)))
        self.assertNotRegex(ar.metin(r, "en"), "[çğıöşüÇĞİÖŞÜ]")

    def test_kisisel_bilgi_yok(self):
        """Kaynağın her serbest alanına kişisel bilgi konur; dosyanın hiçbir yerinde (adlar dâhil) görünmemeli."""
        o = ar.olay_ozeti("carpma", kayit_yaz(self.k))
        r = self.yap(olay=o, profil=GIZLI["ad"], olcek=GIZLI["ip"], surum=GIZLI["anahtar"], kodlar=[(GIZLI["pin"], GIZLI["ssid"]), ("P-041", GIZLI["ip"])],
                     eksik=[GIZLI["ad"], "GPS"], egilim={GIZLI["pil"]: "sicak", "pil": GIZLI["pil"]})
        ham = ar.dosya(r)
        hepsi = "\n".join([*self.acik(ham), *self.acik(ham).values()])
        for k, v in GIZLI.items():
            for y in ({str(v), str(v).replace(".", ","), f"{v:.3f}"} if isinstance(v, float) else {v}):
                self.assertNotIn(y, hepsi, k)
        for y in ("enlem", "boylam", "lat", "uydu", "goruntu", "Exif", "2026", "2027"):
            self.assertNotIn(y, hepsi)
        self.assertNotIn(b"\xff\xd8", ham)
        self.assertTrue(all(i.date_time[0] == 1980 for i in zipfile.ZipFile(io.BytesIO(ham)).infolist()), "dosya saati de tarih taşımaz")

    def test_izinsiz_metin_raporu_durdurur(self):
        r = self.yap()
        for yer in ("arac", "yazilim"):
            with self.assertRaises(ar.Sizinti):
                ar.denetle({**r, yer: GIZLI["ssid"]}, self.DTC, self.PARCA)
        with self.assertRaises(ar.Sizinti):
            ar.denetle({**r, "olay": {"olaylar": [{"ne": GIZLI["kisi"]}]}}, self.DTC, self.PARCA)
        with self.assertRaises(ar.Sizinti):
            ar.denetle({**r, "kodlar": [b"x"]}, self.DTC, self.PARCA)

    def test_olcum_yerine_metin_gelirse_atilir(self):
        o = ar.olay_ozeti("carpma", kayit_yaz(self.k, {"v": GIZLI["ssid"], "hc": [GIZLI["pin"], 3.7, True]}))
        d = self.acik(ar.dosya(self.yap(olay=o)))
        self.assertNotIn(GIZLI["ssid"], d["olcum.csv"])
        self.assertNotIn(GIZLI["pin"], d["olcum.csv"])

    def test_her_kod_ve_durum_raporlanir(self):
        z = [(k, "M") for k in self.DTC]
        r = self.yap(kodlar=z)
        self.assertEqual(len(r["kodlar"]), len(z))
        for k in ar.EGILIM:
            self.yap(egilim={a: k for a in ar.KONU})
        for t in kk.TURLER:
            self.assertEqual(ar.olay_ozeti(t, kayit_yaz(self.k, tur=t))["tur"], kk.TURLER[t])

    def test_olaysiz(self):
        d = self.acik(ar.dosya(self.yap()))
        self.assertNotIn("olcum.csv", d)
        self.assertIn("Kayıtlı olay yok", d["rapor.txt"])


# --- 6. Parça fotoğrafı --------------------------------------------------------
class Foto(Gecici):
    def setUp(self):
        super().setUp()
        self.f = pf.ParcaFoto(self.k, self.saat)

    def test_yan_bilgi_atilir(self):
        t = pf.temizle(JPEG)
        self.assertNotIn(b"Exif", t)
        self.assertNotIn(b"GPS", t)
        self.assertEqual(t[:4], b"\xff\xd8\xff\xc0")
        self.assertTrue(t.endswith(b"\x12\x34\xff\x00\x56\xff\xd9"))
        self.assertEqual(pf.temizle(JPEG[:-2] + b"\xff\xd9GPS41.01\xff\xd9"), t, "dosyanın sonuna eklenen de atılır")
        arada = JPEG[:-2] + b"\xff\xe1\x00\x09GPS4101" + b"\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00\x77\xff\xd9"
        self.assertNotIn(b"GPS", pf.temizle(arada), "aşamalı JPEG'de taramalar arasındaki yan bilgi")

    def test_bozuk_dosya(self):
        dev = JPEG.replace(b"\x08\x03\x20\x04\x00", b"\x08\xff\xff\x04\x00")
        for b in (b"", b"\x89PNG\r\n", JPEG[:-2], JPEG[:20] + b"\xff\xd9", dev, b"\xff\xd8\xff\xd9", b"\xff\xd8" + b"\xff" * 50 + b"\xff\xd9"):
            self.assertEqual(self.f.ekle("disli", b), "Fotoğraf okunamadı. Yeniden çek")
        self.assertEqual(self.f.ekle("../x", JPEG), "Bu parça listede yok")
        self.assertEqual(list(self.k.rglob("*.*")), [])

    def test_ilk_ve_son_kalir(self):
        for i in range(20):
            self.gun = 30 * i
            self.assertIsNone(self.f.ekle("on_lastik", JPEG))
        self.f.ekle("disli", JPEG)
        l = {x["id"]: x for x in self.f.liste()}
        f = l["on_lastik"]["fotolar"]
        self.assertEqual((len(f), f[0]["no"], f[-1]["no"]), (pf.EN_COK, 1, 20))
        self.assertEqual(len(l["disli"]["fotolar"]), 1)

    def test_ay_dolunca_hatirlatir(self):
        self.f.ekle("disli", JPEG)
        g = lambda: next(x["geldi"] for x in self.f.liste() if x["id"] == "disli")      # noqa: E731
        self.gun = 29
        self.assertFalse(g())
        self.gun = 30
        self.assertTrue(g())
        self.assertIsNone(self.f.liste()[0]["geldi"])

    def test_yer_yoksa_ve_silme(self):
        with mock.patch.object(pf.shutil, "disk_usage", lambda y: types.SimpleNamespace(free=1e6)):
            self.assertIn("yer kalmadı", self.f.ekle("disli", JPEG))
        self.f.ekle("disli", JPEG)
        self.assertIsNone(self.f.sil(1))
        self.assertEqual(self.f.sil(1), "Bu fotoğraf bulunamadı")
        self.assertEqual(self.f.sil("1"), "Bu fotoğraf bulunamadı")


# --- Bağlama --------------------------------------------------------------------
class Baglama(unittest.TestCase):
    def test_hata_surusu_durdurmaz(self):
        def patla(*a):
            raise RuntimeError("deneme")
        s = sg.SaglikGecmisi(lastik=types.SimpleNamespace(adim=patla, gps=patla, kapat=patla), koc=types.SimpleNamespace(adim=patla))
        with self.assertLogs("zifyr", "ERROR") as g:
            for i in range(50):
                s.adim(i, None)
                s.gps(i, {}, 0)
            s.kapat()
        self.assertEqual(len(g.records), 2, "her parça bir kez yazılır")

    def test_kusur_metni(self):
        self.assertEqual(sg.kusur_oku("filtre:1.6, teker:0.95,fan:x,yok:2,servo:99"), {"filtre": 1.6, "teker": 0.95})
        self.assertEqual(sg.kusur_oku(None), {})


@unittest.skipUnless(to.aiohttp, "aiohttp yok")
class Web(unittest.IsolatedAsyncioTestCase):
    asyncSetUp, asyncTearDown, iste, giris = to.Web.asyncSetUp, to.Web.asyncTearDown, to.Web.iste, to.Web.giris

    async def foto(self, veri, **h):
        async with self.s.post(self.kok + "/api/saglik/foto/disli", data=veri, headers={"Origin": self.kok, "Content-Type": "image/jpeg", **h}) as r:
            return r.status, await r.json()

    async def piller(self):
        return (await self.iste("GET", "/api/saglik"))[1]["piller"]

    async def test_sayfa_ve_ozet(self):
        await self.giris()
        self.assertEqual((await self.iste("GET", "/saglik"))[0], 200)
        k, d = await self.iste("GET", "/api/saglik")
        self.assertEqual((k, d["sim"], d["servo"]["takili"], d["piller"]["liste"][0]["no"]), (200, True, False, 1))
        self.assertEqual([x["id"] for x in d["foto"]], list(pf.PARCA))
        self.assertIn("koc", self.p.telemetry())
        for ne in ("sogutma", "servo", "lastik"):
            self.assertEqual((await self.iste("POST", "/api/saglik/bastan", {"ne": ne}))[0], 200, ne)
        self.assertEqual((await self.iste("POST", "/api/saglik/bastan", {"ne": "yok"}))[0], 409)

    async def test_girissiz_ve_misafire_kapali(self):
        uclar = [("GET", "/api/saglik"), ("GET", "/api/saglik/rapor.zip"), ("GET", "/api/saglik/rapor"), ("GET", "/api/saglik/foto/1.jpg"), ("GET", "/api/saglik/etiket/1.svg"),
                 ("POST", "/api/saglik/pil"), ("POST", "/api/saglik/foto/disli"), ("POST", "/api/saglik/foto-sil"), ("POST", "/api/saglik/bastan")]
        for y, u in uclar:
            self.assertEqual((await self.iste(y, u, {}))[0], 401, u)
        q = self.app["kapi"].y
        with mock.patch.object(q, "gecerli", lambda o: True):
            for y, u in uclar:
                self.assertFalse(q.uc_izinli(types.SimpleNamespace(rol="misafir", kamera=True), y, u), u)

    async def test_etiket_okutmak_pili_degistirmez(self):
        await self.giris()
        self.p.olcumler.pil.pil["surus"].append({"saat": None, "r": 40.0, "n": 20, "fark": 3, "c": None})      # birinci pil kullanılmış
        self.assertEqual((await self.iste("POST", "/api/saglik/pil", {"is": "yeni"}))[0], 200)
        p = await self.piller()
        self.assertEqual([x["takili"] for x in p["liste"]], [False, True])
        kod = p["liste"][0]["kod"]
        self.assertEqual((await self.iste("GET", f"/saglik?pil={kod}"))[0], 200)
        self.assertEqual([x["takili"] for x in (await self.piller())["liste"]], [False, True])
        d = (await self.iste("POST", "/api/saglik/pil", {"is": "takildi", "kod": kod}))[1]["piller"]
        self.assertEqual((d["liste"][0]["takili"], d["onayli"]), (True, True))
        self.assertEqual((await self.iste("POST", "/api/saglik/pil", {"is": "takildi", "kod": "AAAAAAAA"}))[0], 409)
        k, m = await self.iste("GET", "/api/saglik/etiket/1.svg")
        self.assertEqual((k, m[:4]), (200, b"<svg"))
        self.assertEqual((await self.iste("GET", "/api/saglik/etiket/9.svg"))[0], 404)

    async def test_rapor_kart_bilgisi(self):
        """Deneme aracında kartlar yok: ZoneBus'ın verdiği biçimle, sürüş döngüsünden ayrı bir pilotla sınanır."""
        z = types.SimpleNamespace(z={k: {"fw": "0.3.0", "online": k != "R"} for k in "FMR"}, dtc_past=lambda: [], dtc_list=lambda: [{"code": "C-062", "zone": "F", "text": GIZLI["ssid"]}])
        p = types.SimpleNamespace(zones=z, oz=self.p.oz, olcumler=self.p.olcumler, kayit=None)
        d = sg.rapor_yap(p, {"arac": "zifyr", "kimlik": {"olcek": "1/8"}}, self.p.teshis.gecmis, bm.DTC_TABLE, "0.4.0")
        self.assertEqual([x["surum"] for x in d["kartlar"]], ["0.3.0", "0.3.0", None])
        self.assertEqual((d["kodlar"][0]["kod"], d["kodlar"][0]["ne"]), ("C-062", bm.DTC_TABLE["C-062"][0]))

    async def test_foto_ve_rapor(self):
        await self.giris()
        k, d = await self.foto(JPEG)
        self.assertEqual((k, d["foto"][2]["fotolar"][0]["no"]), (200, 1))
        self.assertEqual((await self.foto(b"x" * (pf.EN_BUYUK + 1)))[0], 413)
        self.assertEqual((await self.foto(b"x" * 1_200_000))[0], 409, "1 MB'tan büyük gövde de okunur, içerik reddedilir")
        self.assertEqual((await self.foto(JPEG, Origin="http://kotu.example"))[0], 403)
        k, v = await self.iste("GET", "/api/saglik/foto/1.jpg")
        self.assertEqual((k, v), (200, pf.temizle(JPEG)))
        k, d = await self.iste("GET", "/api/saglik/rapor")
        self.assertEqual((k, d["arac"]), (200, "Zifyr"))
        k, v = await self.iste("GET", "/api/saglik/rapor.zip")
        self.assertEqual((k, v[:2]), (200, b"PK"))
        self.assertEqual((await self.iste("POST", "/api/saglik/foto-sil", {"no": 1}))[0], 200)
        self.assertEqual((await self.iste("GET", "/api/saglik/foto/1.jpg"))[0], 404)


if __name__ == "__main__":
    unittest.main()
