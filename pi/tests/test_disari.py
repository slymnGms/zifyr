# -*- coding: utf-8 -*-
"""Dışarıdan nöbet izleme (disari.py, tunel.py): tünel yerine bu bilgisayarın kendi adresi, WireGuard yerine sahte komut. aiohttp ister.
Çalıştır:  python3 -m unittest tests.test_disari"""
import asyncio
import ipaddress
import json
import logging
import os
import re
import socket
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as S
from unittest import mock

import aiohttp

from tests import test_misafir_web as taban

import disari  # noqa: E402
import gizlilik  # noqa: E402
import tunel  # noqa: E402

ANAHTAR = "YWJjZGVmZ2hpamtsbW5vcHFyc3R1dnd4eXowMTIzNDU="
AYAR = {"sunucu": ANAHTAR, "uc": "ev.ornek.com:51820", "adres": "10.9.0.5", "izin": ["10.9.0.2"], "onay": True}


def bos_kapi():
    with socket.create_server(("127.0.0.1", 0)) as s:
        return s.getsockname()[1]


class Web(taban.Web):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.d, self.isler = self.app["disari"], []
        self.dizin = tempfile.TemporaryDirectory()
        self.addCleanup(self.dizin.cleanup)
        self.d.dosya = disari.GizliDosya("disari.json", self.dizin.name)
        self.d.denetle = lambda d: {"sunucu": ANAHTAR, "uc": "x:1", "adres": "127.0.0.1", "izin": ["127.0.0.0/24"]}
        self.d.yardimci = lambda is_, girdi=None: (self.isler.append(is_), "ACIK=")[1]
        self.d.kapi = bos_kapi()
        self.dis = f"http://127.0.0.1:{self.d.kapi}"
        depo = self.p.nobet.depo
        depo.kok = Path(self.dizin.name) / "nobet"
        self.no = depo.yaz(1.8e9, "Araç sarsıldı", [("on-1.jpg", b"\xff\xd8bir")])

    async def tunel(self):
        """Ayarla, kod al, aç; dış sunucu dinleyene kadar bekle."""
        with mock.patch.object(disari.duyuru, "adres", return_value=None):
            self.d.kaydet(AYAR)
        self.assertFalse(self.d.c["acik"])                   # ayarlamak açmaz
        kod = self.d.kod_yarat()
        self.d.ayarla(True)
        await self.bekle(lambda: self.d.evre == "acik", 5)
        return kod

    async def iste(self, s, yontem, yol, d=None, kok=None, **h):
        async with s.request(yontem, (kok or self.dis) + yol, json=d, headers={"Origin": kok or self.dis, **h}, allow_redirects=False) as r:
            return r.status, await r.read()

    async def giren(self):
        kod, s = await self.tunel(), self.telefon()
        self.assertEqual((await self.iste(s, "POST", "/giris", {"kod": kod.upper().replace("-", " ")}))[0], 200)
        return s


for _ad in [a for a in dir(taban.Web) if a.startswith("test_")]:
    setattr(Web, _ad, None)


class Disari(Web):
    async def test_kapali_gelir_ve_onay_ister(self):
        o = self.d.ozet()
        self.assertFalse(o["kurulu"] or o["acik"])
        s = await self.sahip()
        for g in ({k: v for k, v in AYAR.items() if k != "onay"}, {**AYAR, "onay": "evet"}):
            kod, y = await self.post(s, "/api/disari", g)
            self.assertEqual(kod, 409)
            self.assertIn("onayla", y["metin"])
        self.assertEqual((self.isler, self.d.c), ([], None))
        self.assertEqual((await self.post(s, "/api/disari/acik", {"acik": True}))[0], 409)
        for yol in ("", "/acik", "/kod", "/sil"):
            self.assertIn((await self.post(self.telefon(), "/api/disari" + yol, AYAR))[0], (401, 403))

    async def test_tunelden_asil_sunucunun_hicbir_ucuna_ulasilmaz(self):
        """Dışarıdan gelen istek, sahibin geçerli çerezi olsa bile sürüş uçlarına, STOP'a, sayfalara ve dosyalara ulaşamaz."""
        s = await self.sahip()
        self.assertEqual((await self.get(s, "/api/oturum"))[0], 200)      # tünel yokken aynı adres evdeki telefondur
        self.p.set_lock(False)
        await self.tunel()
        for r in self.app.router.resources():
            yol = r.canonical if "{" not in r.canonical else "/kayit/sd-1/x"
            for y in ("GET", "POST", "HEAD", "OPTIONS", "PUT", "DELETE"):
                kod, g = await self.iste(s, y, yol, {} if y in ("POST", "PUT") else None, kok=self.kok)
                self.assertEqual(kod, 403, (y, yol))
                if y == "GET":
                    self.assertEqual(json.loads(g)["hata"], "disari", yol)
        for yol in ("/ws", "/ws/izle", "/ws/yardim", "/ws/ikiz", "/ws/murettebat"):
            with self.assertRaises(aiohttp.WSServerHandshakeError) as h:
                await s.ws_connect(self.kok.replace("http", "ws", 1) + yol, headers={"Origin": self.kok})
            self.assertEqual(h.exception.status, 403)
        self.assertEqual((self.p.inp["t"], self.p.locked, self.y.surucu), (0.0, False, None))
        self.d.ayarla(False)                                 # izleme kapalıyken de ayar durdukça tünel kapısı kapalıdır
        self.assertEqual((await self.iste(s, "POST", "/api/dur", {}, kok=self.kok))[0], 403)

    async def test_acik_tema_degerleri_ortak(self):
        """Sayfa telefonun temasına uyar; açık renkler yetki.css'tekilerin aynısıdır."""
        kok = Path(disari.HERE) / "static"
        renk = re.search(r"\[data-tema=acik\]:root \{(.*?)\}", (kok / "yetki.css").read_text(encoding="utf-8")).group(1).strip()
        self.assertIn(".dis:root { " + renk + " }", (kok / "disari.css").read_text(encoding="utf-8"))
        self.assertIn('class="dis"', (kok / "disari.html").read_text(encoding="utf-8"))

    async def test_dis_sunucuda_surus_ucu_yok(self):
        s = await self.giren()
        app = self.d.uygulama()
        self.assertEqual({(r.method, r.resource.canonical if "{no" not in r.resource.canonical else r"/foto/{no:\d{1,9}}/{ad}") for r in app.router.routes() if r.method != "HEAD"}, disari.YOLLAR)
        self.p.set_lock(False)
        once = (self.p.locked, self.p.power.state, self.p.nobet.acik, self.p.mode_i)
        for yol in ("/ws", "/api/dur", "/api/esles", "/api/kisayol", "/api/disari", "/nobet/ac", "/nobet/kapat", "/nobet/sil", "/gizlilik", "/stream.mjpg", "/api/ev", "/s/surus.js", "/s/..%2f..%2fconfig.json"):
            for y in ("GET", "POST"):
                self.assertIn((await self.iste(s, y, yol, {"type": "drive", "t": 1, "is": "bul"} if y == "POST" else None))[0], (404, 405), yol)
        self.assertEqual(once, (self.p.locked, self.p.power.state, self.p.nobet.acik, self.p.mode_i))
        self.assertFalse(self.y.sahipler() and self.y.surucu)

    async def test_ayar_sayfasi_yalniz_sahibin(self):
        self.assertEqual((await self.iste(self.telefon(), "GET", "/ev", kok=self.kok))[0], 302)
        kod, g = await self.iste(await self.sahip(), "GET", "/ev", kok=self.kok)
        self.assertEqual((kod, b"/s/ev.js" in g), (200, True))

    async def test_sayfanin_butun_dosyalari_gelir(self):
        await self.tunel()
        t = self.telefon()
        html = (await self.iste(t, "GET", "/"))[1].decode()
        L = re.findall(r'(?:src|href)="(/s/[^"]+)"', html)
        self.assertGreater(len(L), 4)
        for yol in [*L, "/s/dil-en.js"]:
            self.assertEqual((await self.iste(t, "GET", yol))[0], 200, yol)

    async def test_kod_olmadan_gorulmez(self):
        await self.tunel()
        t = self.telefon()
        self.assertEqual((await self.iste(t, "GET", "/"))[0], 200)
        for yol in ("/durum", f"/foto/{self.no}/on-1.jpg"):
            self.assertEqual((await self.iste(t, "GET", yol))[0], 401)
        self.assertEqual((await self.iste(t, "POST", "/anahtari-sil", {"onay": True}))[0], 401)
        self.assertEqual((await self.iste(t, "GET", "/", Host="kotu.ornek"))[0], 403)
        self.assertEqual((await self.iste(t, "POST", "/giris", {"kod": "x"}, Origin="http://kotu.ornek"))[0], 400)
        for i in range(10):
            self.assertEqual((await self.iste(t, "POST", "/giris", {"kod": f"yanlis{i}"}))[0], 403)
        self.assertEqual((await self.iste(t, "POST", "/giris", {"kod": "yanlis"}))[0], 429)

    async def test_durum_ve_perde(self):
        s = await self.giren()
        kod, g = await self.iste(s, "GET", "/durum")
        d = json.loads(g)
        self.assertEqual((kod, d["olaylar"][0]["foto"], d["olaylar"][0]["neden"]), (200, ["on-1.jpg"], "Araç sarsıldı"))
        self.assertEqual(set(d), {"ad", "pil", "sarjda", "nobet", "nobet_kapanis", "gizli", "olaylar"})      # yer, ağ, telefon yok
        self.assertEqual(await self.iste(s, "GET", f"/foto/{self.no}/on-1.jpg"), (200, b"\xff\xd8bir"))
        self.assertEqual((await self.iste(s, "GET", f"/foto/{self.no}/olay.json"))[0], 404)
        self.p.gizlilik = gizlilik.Gizlilik(self.dizin.name)      # gerçek perde: sürüş döngüsü de onu okur
        self.p.gizlilik.acik = True
        self.assertEqual((await self.iste(s, "GET", f"/foto/{self.no}/on-1.jpg"))[0], 403)
        d = json.loads((await self.iste(s, "GET", "/durum"))[1])
        self.assertEqual((d["gizli"], d["olaylar"][0]["foto"], d["olaylar"][0]["fotosuz"]), (True, [], "gizlilik açık"))
        self.p.gizlilik.acik = False

    async def test_calinan_aractan_silme(self):
        s = await self.giren()
        self.assertEqual((await self.iste(s, "POST", "/anahtari-sil", {}))[0], 400)
        self.assertEqual((await self.iste(s, "POST", "/anahtari-sil", {"onay": True}))[0], 200)
        await self.bekle(lambda: self.d.c is None, 4)
        self.assertEqual(self.isler[-1], "sil")
        self.assertEqual(list(Path(self.dizin.name).glob("disari*")), [])
        await self.bekle(lambda: self.d.kosan is None, 4)

    async def test_silinemezse_kapi_kapali_kalir(self):
        await self.tunel()

        def olmaz(is_, girdi=None):
            raise disari.Hata("Tünel aracı hata verdi")
        self.d.yardimci = olmaz
        with self.assertRaises(disari.Hata):
            self.d.sil()
        self.assertEqual((await self.iste(self.telefon(), "GET", "/giris", kok=self.kok))[0], 403)

    async def test_yeni_kod_eski_oturumu_dusurur(self):
        s = await self.giren()
        kod = self.d.kod_yarat()
        self.assertEqual((await self.iste(s, "GET", "/durum"))[0], 401)
        metin = (Path(self.dizin.name) / "disari.json").read_text()
        self.assertNotIn(kod, metin)                         # araçta yalnız özeti durur
        self.assertEqual(os.stat(Path(self.dizin.name) / "disari.json").st_mode & 0o777, 0o600)

    async def test_kod_ve_ayar_gunluge_yazilmaz(self):
        logging.disable(logging.NOTSET)
        with self.assertLogs("zifyr", "INFO") as g:
            kod = await self.tunel()
        logging.disable(logging.CRITICAL)
        m = "\n".join(g.output)
        self.assertFalse([x for x in (kod, ANAHTAR, "ACIK=", "x:1") if x in m])

    async def test_ev_agiyla_cakisan_tunel_kurulmaz(self):
        self.d.denetle = tunel.denetle
        with mock.patch.object(disari.duyuru, "adres", return_value="10.9.0.44"), self.assertRaisesRegex(disari.Hata, "çakışıyor"):
            self.d.kaydet({**AYAR, "izin": ["10.9.0.0/24"]})

    async def test_kaynak_adresi(self):
        with mock.patch.object(disari.duyuru, "adres", return_value=None):
            self.d.denetle = tunel.denetle
            self.d.kaydet(AYAR)
        t = lambda ben, o: self.d.tunelden(S(transport=S(get_extra_info=lambda k: {"sockname": ben, "peername": o}[k])))      # noqa: E731
        self.assertFalse(t(("192.168.1.20", 8080), ("192.168.1.7", 5)))
        self.assertTrue(t(("10.9.0.5", 8080), ("192.168.1.7", 5)))
        self.assertTrue(t(("192.168.1.20", 8080), ("10.9.0.2", 5)))      # tünelden ev adresine sorulsa da
        self.assertTrue(t(("::ffff:192.168.1.20", 8080, 0, 0), ("::ffff:10.9.0.2", 5, 0, 0)))
        self.assertTrue(t(None, None))


class Tunel(unittest.TestCase):
    def setUp(self):
        self.k = tempfile.TemporaryDirectory()
        self.addCleanup(self.k.cleanup)
        self.isler, self.acik = [], False

        def kos(k, girdi=None):
            self.isler.append(k)
            if k == ["wg", "genkey"]:
                return "GIZLI-ANAHTAR"
            if k == ["wg", "pubkey"]:
                self.assertEqual(girdi.strip(), "GIZLI-ANAHTAR")
                return "ACIK-ANAHTAR"
            return ""
        self.t = tunel.Tunel(self.k.name, kos)

    def test_kur_ac_sil(self):
        self.assertEqual(self.t.kur(AYAR), "ACIK-ANAHTAR")
        m = self.t.conf.read_text()
        self.assertNotIn("GIZLI", m)
        self.assertIn("AllowedIPs = 10.9.0.2/32", m)
        self.assertEqual([os.stat(y).st_mode & 0o777 for y in (self.t.key, self.t.conf)], [0o600] * 2)
        i = [x for x in m.splitlines() if x.startswith("PreUp")]
        self.assertIn("tcp dport 8181 accept", i[3])
        self.assertTrue(i[4].endswith("giris iifname %i drop") and i[5].endswith("gecis iifname %i drop"))      # kalan her şey düşer
        self.t.ac()
        self.assertEqual(self.isler[-1], ["wg-quick", "up", "zifyr"])
        self.t.sil()
        self.assertFalse(self.t.key.exists() or self.t.conf.exists())
        with self.assertRaises(tunel.Hata):
            self.t.ac()

    def test_kapanmasa_da_anahtar_silinir(self):
        self.t.kur(AYAR)

        def olmaz(k, girdi=None):
            if k[0] == "wg-quick":
                raise tunel.Hata("x")
            return "zifyr"
        self.t.kos = olmaz
        with self.assertRaises(tunel.Hata):
            self.t.sil()
        self.assertFalse(self.t.key.exists())

    def test_girdi_ayar_satiri_sokamaz(self):
        for k, v in (("sunucu", ANAHTAR + "\nPostUp = id"), ("sunucu", "kisa"), ("uc", "a.b:51820\nPostUp = id"), ("uc", "a.b"), ("uc", "a.b:99999"), ("adres", "10.9.0.5\nX = 1"),
                     ("adres", "8.8.8.8"), ("izin", ["0.0.0.0/0"]), ("izin", ["10.0.0.0/8"]), ("izin", []), ("izin", "10.9.0.2"), ("izin", ["10.9.0.2\nX"]), ("adres", None)):
            with self.assertRaises(tunel.Hata, msg=(k, v)):
                tunel.denetle({**AYAR, k: v})
        for x in tunel.denetle(AYAR)["izin"]:
            ipaddress.ip_network(x)

    def test_komut_satiri(self):
        for a in ([], ["ac", "x"], ["kur; id"], ["durum"]):
            with mock.patch("sys.stderr"):
                self.assertEqual(tunel.main(a, self.t), 2)


if __name__ == "__main__":
    unittest.main()
