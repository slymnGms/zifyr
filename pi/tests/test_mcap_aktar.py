# -*- coding: utf-8 -*-
"""Kaydı MCAP'e çevirme (../program/mcap_aktar.py). Dosya, yazıcıdan bağımsız bir okuyucuyla https://mcap.dev/spec kurallarına göre çözülür.
Çalıştır:  python3 -m unittest tests.test_mcap_aktar"""
import base64
import contextlib
import io
import json
import struct
import sys
import unittest
import zipfile
import zlib
from pathlib import Path

import kara_kutu_bag as bag
import kayit_aktar as ka
from tests.test_kara_kutu import JPG, Ortam

sys.path.append(str(Path(__file__).resolve().parents[2] / "program"))
import mcap_aktar as ma                                       # noqa: E402

SIHIR = b"\x89MCAP0\r\n"


class Al:
    def __init__(self, b):
        self.b, self.i = b, 0

    def __call__(self, bicim):
        v = struct.unpack_from("<" + bicim, self.b, self.i)
        self.i += struct.calcsize("<" + bicim)
        return v[0] if len(v) == 1 else v

    def ham(self, n):
        self.i += n
        assert self.i <= len(self.b)
        return self.b[self.i - n:self.i]

    def metin(self):
        return self.ham(self("I")).decode("utf-8")


def bol(b, bas=0):
    """[(yer, tür, içerik)]"""
    out, i = [], bas
    while i < len(b):
        tur, n = struct.unpack_from("<BQ", b, i)
        assert i + 9 + n <= len(b), "kayıt dosyadan taşıyor"
        out.append((i, tur, b[i + 9:i + 9 + n]))
        i += 9 + n
    return out


def coz(t, b):
    """Bütün dosyayı denetler. Dönüş: {konu: [(ns, ileti)]}, {konu: şema adı}"""
    t.assertEqual((b[:8], b[-8:]), (SIHIR, SIHIR))
    ks = bol(b[:-8], 8)
    t.assertEqual((ks[0][1], ks[-1][1]), (1, 2))
    ozet, yerler, crc = Al(ks[-1][2])("QQI")
    t.assertEqual(crc, zlib.crc32(b[ozet:len(b) - 8 - 4]))
    veri = [k for k in ks[1:-1] if k[0] < ozet]
    t.assertEqual(veri[-1][1], 15)
    sema, kanal, out, dizin, parca = {}, {}, {}, {}, {}

    def tanim(tur, g):
        a = Al(g)
        if tur == 3:
            n, ad, kod = a("H"), a.metin(), a.metin()
            d = (ad, kod, json.loads(a.ham(a("I"))))
            t.assertEqual(kod, "jsonschema")
            t.assertEqual(sema.setdefault(n, d), d)
        else:
            n, s = a("HH")
            d = (a.metin(), a.metin(), s)
            t.assertEqual((d[1], a("I")), ("json", 0))
            t.assertIn(s, sema)
            t.assertEqual(kanal.setdefault(n, d), d)
        t.assertEqual(a.i, len(g))
    for yer, tur, g in veri[:-1]:
        a = Al(g)
        if tur == 6:
            ilk, son, boy, c = a("QQQI")
            t.assertEqual(a.metin(), "")
            ic = a.ham(a("Q"))
            t.assertEqual((len(ic), zlib.crc32(ic), a.i), (boy, c, len(g)))
            zaman = []
            for y, tr, x in bol(ic):
                if tr != 5:
                    tanim(tr, x)
                    continue
                m = Al(x)
                k, sira, log, _ = m("HIQQ")
                out.setdefault(kanal[k][0], []).append((log, json.loads(x[m.i:])))
                t.assertEqual(sira, len(out[kanal[k][0]]) - 1)
                dizin.setdefault((yer, k), []).append((log, y))
                zaman.append(log)
            t.assertEqual((min(zaman), max(zaman)), (ilk, son))
            parca[yer] = son_parca = {"boy": 9 + len(g), "aralik": (ilk, son), "dizin": {}}
        else:
            t.assertEqual(tur, 7)
            k, n = a("HI")
            t.assertEqual([a("QQ") for _ in range(n // 16)], dizin[max(parca), k])
            son_parca["dizin"][k] = yer
    gorulen = 0
    for yer, tur, g in [k for k in ks if ozet <= k[0] < yerler]:
        a = Al(g)
        if tur == 8:
            ilk, son, bas, boy = a("QQQQ")
            p = parca[bas]
            t.assertEqual((p["aralik"], p["boy"]), ((ilk, son), boy))
            t.assertEqual(dict(a("HQ") for _ in range(a("I") // 10)), p["dizin"])
            a("Q"), a.metin()
            t.assertEqual(a.i + 16, len(g))
            gorulen += 1
        elif tur == 11:
            n, ns, nk, _, _, np, _, _ = a("QHIIIIQQ")
            t.assertEqual((n, ns, nk, np), (sum(map(len, out.values())), len(sema), len(kanal), len(parca)))
        else:
            tanim(tur, g)
    t.assertEqual(gorulen, len(parca))
    for _, tur, g in [k for k in ks[:-1] if k[0] >= yerler]:
        tr, bas, boy = Al(g)("BQQ")
        t.assertEqual((tur, {x[1] for x in bol(b[bas:bas + boy])}), (14, {tr}))
    return out, {v[0]: sema[v[2]][0] for v in kanal.values()}


class Mcap(Ortam):
    def zip_(self):
        k = self.kutu(once_s=1, sonra_s=1)
        self.sur(k, 2, lat=41.0123, lon=28.9876, e=11.5, u=[0.8, None, 0, -1] + [None] * 8)
        k.olay("elle", self.saat.t, "deneme")
        self.sur(k, 3, lat=41.0123, lon=28.9876)
        k.kapat()
        y = self.zkk()[0]
        yol = self.kok / "k.zip"
        yol.write_bytes(b"".join(ka.paket([("zifyr-sd-000001-elle", y)], bag.zip_doldur)))
        return yol

    def cevir(self, yol, **k):
        f = io.BytesIO()
        with zipfile.ZipFile(yol) as z:
            (ad, on), = ma.kayitlar(z)
            o = ma.cevir(z, on, f, **k)
        return o, f.getvalue()

    def test_gercek_kayit_ayni_zaman_cizgisinde(self):
        o, b = self.cevir(self.zip_())
        d, sema = coz(self, b)
        self.assertEqual(sema["/kamera/on"], "foxglove.CompressedImage")
        self.assertEqual((len(d["/surus"]), len(d["/kamera/on"]), len(d["/olay"])), (o["olcum"], o["kare"], 1))
        self.assertGreater(o["kare"], 3)
        self.assertEqual(base64.b64decode(d["/kamera/on"][0][1]["data"]), JPG)
        self.assertEqual(d["/surus"][0][1]["hiz_mps"], 2.0)
        self.assertAlmostEqual(d["/olay"][0][0] / 1e9, 1.0, delta=0.15)      # kayıt olaydan 1 sn önce başlar
        self.assertIn("deneme", d["/olay"][0][1]["message"])
        for v in d.values():
            self.assertEqual([t for t, _ in v], sorted(t for t, _ in v))
        for ns, m in d["/kamera/on"]:
            self.assertEqual(m["timestamp"]["sec"] * 10**9 + m["timestamp"]["nsec"], ns)

    def test_olcemeyen_sensor_acik_yol_sanilmaz(self):
        d, _ = coz(self, self.cevir(self.zip_())[1])
        m = d["/mesafe"][0][1]
        self.assertEqual((m["F1"], m["F3"]), (0.8, 0))
        self.assertNotIn("F2", m)
        self.assertNotIn("F4", m)
        self.assertEqual([m["durum"][k] for k in ("F1", "F2", "F3", "F4")], ["ölçüldü", "engel yok", "çok yakın", "ölçüm yok"])

    def test_konum_yalniz_istenince(self):
        yol = self.zip_()
        b = self.cevir(yol)[1]
        self.assertFalse(b"41.0123" in b or b"28.9876" in b or b"enlem" in b)
        d, _ = coz(self, self.cevir(yol, konum=True)[1])
        self.assertEqual(d["/konum"][0][1]["latitude"], 41.0123)

    def test_cok_parca(self):
        eski, ma.PARCA = ma.PARCA, 4000
        self.addCleanup(setattr, ma, "PARCA", eski)
        d, _ = coz(self, self.cevir(self.zip_())[1])
        self.assertGreater(len(d["/surus"]), 10)

    def test_komut(self):
        yol = self.zip_()
        with contextlib.redirect_stdout(io.StringIO()) as s, contextlib.redirect_stderr(io.StringIO()) as h:
            self.assertEqual(ma.main([str(yol), "--goruntusuz", "--klasor", str(self.kok / "c")]), 0)
            (self.kok / "bozuk.zip").write_bytes(b"x")
            self.assertEqual(ma.main([str(self.kok / "bozuk.zip")]), 2)
            with zipfile.ZipFile(self.kok / "eksik.zip", "w") as z:
                z.writestr("a/olcum.csv", "")
            self.assertEqual(ma.main([str(self.kok / "eksik.zip"), "--klasor", str(self.kok / "c")]), 1)
        (p,) = (self.kok / "c").iterdir()                    # çevrilemeyen kayıttan yarım dosya kalmaz
        self.assertEqual(p.name, "zifyr-sd-000001-elle.mcap")
        d, _ = coz(self, p.read_bytes())
        self.assertNotIn("/kamera/on", d)
        self.assertIn("Konum dosyaya konmadı", s.getvalue())
        self.assertIn("Çevrilemedi", h.getvalue())


if __name__ == "__main__":
    unittest.main()
