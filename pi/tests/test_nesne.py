# -*- coding: utf-8 -*-
"""Ortak tanıma işçisi (nesne.py): iki kamera tek süreç, sıra, süre payı, donmuş kare, model yokken neden."""
import json
import sys
import threading
import time
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nesne as N  # noqa: E402

# İşçinin dilini konuşan sahte süreç: her kareye SURE sn harcar, karedeki yazıyı tür diye geri verir
SAHTE = """
import json, struct, sys, time
B = struct.Struct(%r)
print(json.dumps({"hazir": "sahte"}), flush=True)
while True:
    h = sys.stdin.buffer.read(B.size)
    if len(h) < B.size: break
    t, n, ne = B.unpack(h)
    v = sys.stdin.buffer.read(n).decode()
    time.sleep(%s)
    print(json.dumps({"t": t, "ms": %s * 1000, "bul": [[v.split("-")[0], .4, .4, .2, .2, None]]}), flush=True)
"""


class Kam:
    gizli = False

    def __init__(self, ad, donuk=False):
        self.ad, self.i, self.donuk, self.son = ad, 0, donuk, None

    def wait(self, _):
        time.sleep(0.005)
        if self.donuk and self.son:
            return self.son
        self.i += 1
        self.son = f"{self.ad}-{self.i}".encode()
        return self.son


def ortak(sure=0.0, **ayar):
    return N.Ortak({"nesne": {"en_cok_hz": 30, **ayar}}, [sys.executable, "-c", SAHTE % (N.BAS.format, sure, sure)])


def bekle(kosul, sn=8):
    son = time.monotonic() + sn
    while time.monotonic() < son:
        if kosul():
            return True
        time.sleep(0.02)
    return False


class Paylasim(unittest.TestCase):
    def test_iki_kamera_tek_surec_yarisi_onun(self):
        o, on, arka = ortak(), [], []
        o.ekle(Kam("on"), lambda: 4, lambda t, b: on.append(b), on=True)
        ilk = o.tanici
        o.ekle(Kam("arka"), lambda: 1, lambda t, b: arka.append(b))
        self.assertIs(o.tanici, ilk)
        try:
            self.assertTrue(bekle(lambda: len(on) + len(arka) >= 30))
        finally:
            o.kapat()
        self.assertTrue(all(b[0][0] == "on" for b in on if b) and all(b[0][0] == "arka" for b in arka if b), "kareler karıştı")
        self.assertAlmostEqual(len(on) / (len(on) + len(arka)), 1 / 2, delta=0.12)

    def test_aynalarin_izi_kare_seyrekligine_uyar(self):
        """Ön kamera yarısını alınca yan aynaya saniyede bir kare düşebilir: çerçeve iki kare arasında sönmez."""
        import types
        import arka_goz
        k = types.SimpleNamespace(gizli=False, wait=lambda t: None)
        p = types.SimpleNamespace(v=1.5, out_s=0.0, sonar=types.SimpleNamespace(units={}), saha=None)
        s = [100.0]
        g = arka_goz.ArkaGoz(p, {"geometry": {"wheelbase_m": .329, "max_steer_deg": 24}}, k, lambda: False, lambda: s[0], ["yok"], {"sol": k})
        self.addCleanup(g.kapat)
        for ayna, ara in (("sol", 1.0), ("arka", 0.5)):
            g.goz.ayna = ayna
            for _ in range(8):
                s[0] += ara
                g.gordu(s[0], [["arac", .3, .4, .2, .2, None]])
            s[0] += 1.6 * ara
            self.assertEqual([q["ayna"] for q in g._ozet(s[0])["n"]], [ayna])
            s[0] += 3
            self.assertEqual(g._ozet(s[0])["n"], [])

    def test_isteyen_tekse_hepsi_onun(self):
        o, on, arka = ortak(), [], []
        o.ekle(Kam("on"), lambda: 4, lambda t, b: on.append(b), on=True)
        o.ekle(Kam("arka"), lambda: 0, lambda t, b: arka.append(b))
        try:
            self.assertTrue(bekle(lambda: len(on) >= 8))
        finally:
            o.kapat()
        self.assertEqual(arka, [])

    def test_kimse_istemezse_kare_okunmaz(self):
        o, k = ortak(), Kam("on")
        o.ekle(k, lambda: 0, lambda t, b: None, on=True)
        time.sleep(0.6)
        o.kapat()
        self.assertEqual(k.i, 0)

    def test_istek_hatasi_otekini_durdurmaz(self):
        o, on = ortak(), []
        o.ekle(Kam("arka"), lambda: 1 / 0, lambda t, b: None)
        o.ekle(Kam("on"), lambda: 4, lambda t, b: on.append(b), on=True)
        with self.assertLogs("zifyr", "WARNING"):
            self.assertTrue(bekle(lambda: len(on) >= 3))
            o.kapat()

    def test_islemci_payi_asilmaz(self):
        """Kare başına 60 ms, pay 0,3: saniyede en çok 5 kare, en_cok_hz 30 dese de."""
        o, on = ortak(0.06, pay=0.3), []
        o.ekle(Kam("on"), lambda: 4, lambda t, b: on.append(time.monotonic()), on=True)
        try:
            self.assertTrue(bekle(lambda: len(on) >= 2))
            n, t0 = len(on), time.monotonic()
            time.sleep(1.5)
            hiz = (len(on) - n) / (time.monotonic() - t0)
        finally:
            o.kapat()
        self.assertLessEqual(hiz, 6.0)
        self.assertGreater(hiz, 0.5)

    def test_donmus_kamera_yeni_kare_sayilmaz(self):
        o, on = ortak(), []
        o.ekle(Kam("on", donuk=True), lambda: 4, lambda t, b: on.append(b), on=True)
        o.ekle(Kam("arka"), lambda: 1, lambda t, b: None)
        try:
            bekle(lambda: any(on))
            time.sleep(0.6)
        finally:
            o.kapat()
        self.assertEqual(sum(1 for b in on if b), 1)

    def test_ekleyen_beklemez(self):
        """Kamera takılsa bile uç eklemek ve durumu okumak sürüş döngüsünü bekletmez."""
        kilit = threading.Event()
        o = ortak()
        t0 = time.monotonic()
        u = o.ekle(types.SimpleNamespace(gizli=False, wait=lambda s: kilit.wait(1.0) and None), lambda: 4, lambda t, b: None, on=True)
        u.taze(time.monotonic()), u.hata, u.yeniden
        self.assertLess(time.monotonic() - t0, 0.25)
        kilit.set()
        o.kapat()


class Ayar(unittest.TestCase):
    def test_model_yoksa_neden(self):
        a, neden = N.ayarla({"nesne": {"model": "modeller/yok.onnx"}})
        self.assertEqual(a["model"], "")
        self.assertIn(neden, (N.MODEL_YOK, N.CV_YOK))

    def test_eski_bolum_ve_bos_model(self):
        a, neden = N.ayarla({"arka_goz": {"model": "", "esik": .6}}, True)
        self.assertEqual((a["model"], a["esik"], neden), ("", .6, None))

    def test_modelin_bilmedigi_sinif_uydurulmaz(self):
        self.assertEqual(set(N.COCO.values()), {"kisi", "bisiklet", "arac", "top", "hayvan"})
        self.assertNotIn("koni", N.TURLER)
        json.dumps(N.VARSAYILAN)


if __name__ == "__main__":
    unittest.main()
