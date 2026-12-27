# -*- coding: utf-8 -*-
"""Home Assistant bağlantısı (ev_bagi.py): bu bilgisayarda açılan sahte MQTT sunucusuyla. Çalıştır:  python3 -m unittest tests.test_ev_bagi"""
import json
import logging
import os
import socket
import struct
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as S
from unittest import mock

from tests.ortak import PI, zifyr

zifyr()
import ev_bagi as ev  # noqa: E402

PAROLA = "cok-gizli-7391"


class Sunucu:
    """Sahte MQTT sunucusu: kalıcı iletileri saklar, istemcinin yolladığı her paket türünü yazar. ret: CONNACK kodu. komut: bağlanınca araca yollanan ham bayt."""

    def __init__(self, ret=0, komut=b"", ad=("zifyr", PAROLA)):
        self.ret, self.komut, self.beklenen = ret, komut, ad
        self.s = socket.create_server(("127.0.0.1", 0))
        self.kapi = self.s.getsockname()[1]
        self.kalici, self.turler, self.vasiyet, self.gecmis, self.bag, self.kapaniyor = {}, [], None, [], [], False
        threading.Thread(target=self._kabul, daemon=True).start()

    def _kabul(self):
        while True:
            try:
                b, _ = self.s.accept()
            except OSError:
                return
            self.bag.append(b)
            threading.Thread(target=self._kos, args=(b,), daemon=True).start()

    def _kos(self, b):
        f, duzgun = b.makefile("rb"), False
        try:
            while h := f.read(1):
                n = k = 0
                while True:
                    x = f.read(1)[0]
                    n |= (x & 127) << k
                    k += 7
                    if not x & 128:
                        break
                g = f.read(n)
                tur = h[0] >> 4
                self.turler.append(tur)
                if tur == 1:
                    al, q = [], g[10:]
                    while q:
                        m = struct.unpack(">H", q[:2])[0]
                        al.append(q[2:2 + m].decode())
                        q = q[2 + m:]
                    self.kimlik, self.vasiyet, giris = al[0], (al[1], al[2]), tuple(al[3:])
                    ret = self.ret or (0 if giris == self.beklenen else 4)
                    b.sendall(bytes([0x20, 2, 0, ret]))
                    if ret:
                        return
                    b.sendall(self.komut)
                elif tur == 3:
                    m = struct.unpack(">H", g[:2])[0]
                    konu, ic = g[2:2 + m].decode(), g[2 + m:].decode()
                    self.gecmis.append((konu, ic))
                    self.kalici.pop(konu, None) if not ic else self.kalici.__setitem__(konu, ic)
                elif tur == 12:
                    b.sendall(b"\xd0\x00")
                elif tur == 14:
                    duzgun = True
        except (OSError, IndexError, struct.error):
            pass
        finally:
            if self.vasiyet and not duzgun:
                self.kalici[self.vasiyet[0]] = self.vasiyet[1]

    def kapat(self):
        self.s.close()
        for b in self.bag:
            try:
                b.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


class Ev(unittest.TestCase):
    def setUp(self):
        self.k = tempfile.TemporaryDirectory()
        self.addCleanup(self.k.cleanup)
        self.d = {"pil": 81, "sarj": "OFF", "nobet": "OFF", "olay": 0}
        logging.disable(logging.NOTSET)

    def ac(self, s=None, **k):
        e = ev.EvBagi(lambda: dict(self.d), "zifyr_deneme", lambda: "Zifyr", dizin=self.k.name, ara_s=0.02, **k)
        self.addCleanup(e.kapat)
        if s:
            self.addCleanup(s.kapat)
            e.kaydet({"acik": True, "adres": "127.0.0.1", "kapi": s.kapi, "kullanici": "zifyr", "parola": PAROLA})
        return e

    def bekle(self, f, sn=4):
        son = time.monotonic() + sn
        while not f():
            self.assertLess(time.monotonic(), son, "beklenen durum gelmedi")
            time.sleep(0.01)

    def test_kapali_gelir(self):
        with mock.patch.object(ev.socket, "socket", side_effect=AssertionError("bağlantı açıldı")):
            e = self.ac()
            time.sleep(0.05)
        self.assertFalse(e.ozet()["acik"] or e.is_)
        self.assertEqual(e.ozet()["evre"], "kapali")

    def test_cihaz_kendiliginden_gorunur_ve_durum_guncellenir(self):
        s = Sunucu()
        e = self.ac(s)
        self.bekle(lambda: e.evre == "bagli")
        ayar = {k: json.loads(v) for k, v in s.kalici.items() if k.startswith("homeassistant/")}
        self.assertEqual({k.split("/")[1] for k in ayar}, {"sensor", "binary_sensor"})      # düğme, anahtar, kilit yok
        self.assertEqual(len(ayar), 4)
        for a in ayar.values():
            self.assertFalse([x for x in a if "command" in x])
            self.assertEqual((a["expire_after"], a["availability_topic"], a["device"]["name"]), (180, "zifyr/zifyr_deneme/bagli", "Zifyr"))
        self.assertEqual(json.loads(s.kalici["zifyr/zifyr_deneme/durum"]), self.d)
        self.d.update(nobet="ON", olay=2)
        self.bekle(lambda: json.loads(s.kalici["zifyr/zifyr_deneme/durum"])["olay"] == 2)
        n = len(s.gecmis)
        time.sleep(0.2)
        self.assertEqual(len(s.gecmis), n)                   # değişmeyen durum her adımda yeniden yollanmaz

    def test_yalniz_yayimlar_gelen_ileti_atilir(self):
        komut = b"".join(ev.yayin_paketi(k, v) for k, v in (("zifyr/zifyr_deneme/set", '{"type":"drive","t":1}'), ("zifyr/zifyr_deneme/durum", "START")))
        s = Sunucu(komut=komut)
        e = self.ac(s)
        self.bekle(lambda: e.evre == "bagli")
        self.assertLessEqual(set(s.turler), {1, 3, 12, 14})      # 8 (SUBSCRIBE) hiç yok

    def test_kopunca_kullanilamiyor(self):
        s = Sunucu()
        e = self.ac(s)
        self.bekle(lambda: e.evre == "bagli")
        self.assertEqual(s.kalici["zifyr/zifyr_deneme/bagli"], "online")
        s.kapat()
        self.d["pil"] = 50
        self.bekle(lambda: e.evre == "hata")
        self.bekle(lambda: s.kalici["zifyr/zifyr_deneme/bagli"] == "offline")

    def test_yanlis_parola_ve_yanlis_sunucu(self):
        with self.assertLogs("zifyr", "WARNING") as g:
            e = self.ac(Sunucu(ad=("zifyr", "baska")))
            self.bekle(lambda: e.evre == "hata")
        self.assertEqual(e.neden, "Kullanıcı adı ya da parola yanlış")
        self.assertNotIn(PAROLA, "\n".join(g.output) + json.dumps(e.ozet()))

    def test_internet_adresine_baglanmaz(self):
        with mock.patch.object(ev.socket, "getaddrinfo", return_value=[(socket.AF_INET, 1, 6, "", ("93.184.216.34", 1883))]), \
                mock.patch.object(ev.socket, "socket", side_effect=AssertionError("bağlantı açıldı")):
            with self.assertRaisesRegex(ev.Hata, "ev ağında değil"):
                ev.Istemci({**ev.BOS, "adres": "ornek.com"}, "x", ("a", "b"))

    def test_parola_dosyasi_ve_silme(self):
        s = Sunucu()
        e = self.ac(s)
        self.bekle(lambda: e.evre == "bagli")
        y = Path(self.k.name) / "ev-bagi.json"
        self.assertEqual(os.stat(y).st_mode & 0o777, 0o600)
        self.assertEqual((e.ozet()["parolaVar"], "parola" in e.ozet()), (True, False))
        self.assertTrue(e.sil())
        self.assertEqual((s.kalici, list(Path(self.k.name).iterdir())), ({}, []))      # Home Assistant'taki cihaz da gider
        self.assertFalse(e.ozet()["parolaVar"] or e.ozet()["acik"])

    def test_eski_parola_yeni_sunucuya_gitmez(self):
        eski = {**ev.BOS, "adres": "ha.local", "parola": PAROLA}
        self.assertEqual(ev.denetle({"acik": True}, eski)["parola"], PAROLA)
        for d in ({"adres": "10.0.0.9"}, {"kapi": 1884}, {"kullanici": "b"}):
            with self.assertRaisesRegex(ev.Hata, "yeniden yaz"):
                ev.denetle(d, eski)
        self.assertEqual(ev.denetle({"adres": " 10.0.0.9 ", "kapi": "1884", "parola": ""}, eski)["kapi"], 1884)
        for d in ({}, {"adres": "a b"}, {"adres": "ha.local", "kapi": 0}, {"adres": "ha.local", "acik": 1}, {"adres": "ha.local", "parola": "a\nb"}):
            with self.assertRaises(ev.Hata):
                ev.denetle(d)

    def test_yeniden_acilinca_surer_bozuk_dosyada_kapali(self):
        s = Sunucu()
        e = self.ac(s)
        self.bekle(lambda: e.evre == "bagli")
        e.kapat()
        e2 = self.ac()
        self.bekle(lambda: e2.evre == "bagli")
        e2.kapat()
        (Path(self.k.name) / "ev-bagi.json").write_text("{")
        logging.disable(logging.CRITICAL)
        self.assertFalse(self.ac().c["acik"])

    def test_gonderilen_durum_sinirli(self):
        p = S(battery=S(pct=80.6), charge={"plugged": True}, nobet=S(acik=True, depo=S(yeni=lambda: 3)))
        self.assertEqual(ev.durum(p), {"pil": 81, "sarj": "ON", "nobet": "ON", "olay": 3})
        self.assertEqual(ev.durum(S(battery=S(pct=None), charge=None, nobet=None)), {"pil": None, "sarj": "OFF", "nobet": "OFF", "olay": 0})

    def test_kodda_abonelik_ve_surus_yok(self):
        t = (Path(PI) / "ev_bagi.py").read_text(encoding="utf-8")
        for x in ("0x82", "set_input", "set_lock", "y.sur(", "command_topic"):
            self.assertNotIn(x, t)


if __name__ == "__main__":
    unittest.main()
