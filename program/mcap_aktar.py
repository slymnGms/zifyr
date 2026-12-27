#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zifyr kaydını MCAP'e çevirir: görüntü, sensör ve olaylar tek dosyada, aynı zaman çizgisinde. Bilgisayarda çalışır, araca bağlanmaz. Belge: mcap_aktar.md

    python3 mcap_aktar.py zifyr-kayitlar.zip             her kayıt için bir .mcap
    python3 mcap_aktar.py kayit.zip --goruntusuz         yalnız ölçümler
    python3 mcap_aktar.py kayit.zip --konum              konumu da koy (paylaşacaksan koyma)

Kurulum istemez. Biçim: https://mcap.dev/spec (sıkıştırmasız, JSON ileti)."""
import argparse
import base64
import csv
import io
import json
import re
import struct
import sys
import zipfile
import zlib
from pathlib import Path

SIHIR = b"\x89MCAP0\r\n"
PARCA = 1 << 20                          # bu kadar veri birikince parça kapanır: açan program istediği ana atlayabilsin
SENSOR = ("F1", "F2", "F3", "F4", "SFL", "SRL", "SRR", "SFR", "R1", "R2", "R3", "R4")      # zifyr.py → sonars sırası
KONUM = {"enlem", "boylam"}
# konu: sütunlar. Bir konu aynı birimdeki değerleri taşır ki grafikte birlikte okunabilsin
KONULAR = {
    "/surus": ("hiz_mps", "gaz_istek", "gaz", "fren", "direksiyon_derece", "asistan", "kodlar"),
    "/hareket": ("ivme_x_g", "ivme_y_g", "ivme_z_g", "donme_x_dps", "donme_y_dps", "donme_z_dps", "egim_derece", "yatma_derece", "darbe_g"),
    "/guc": ("gerilim_v", "akim_a", "pil_yuzde", "hucre_1_v", "hucre_2_v", "hucre_3_v"),
    "/sicaklik": ("pi_c", "pil_c", "on_kart_c", "ana_kart_c", "arka_kart_c"),
}
METIN = {"asistan", "kodlar"}
ZAMAN = {"type": "object", "properties": {"sec": {"type": "integer"}, "nsec": {"type": "integer"}}}


def nesne(alanlar):
    return {"type": "object", "properties": alanlar}


GORUNTU = nesne({"timestamp": ZAMAN, "frame_id": {"type": "string"}, "data": {"type": "string", "contentEncoding": "base64"}, "format": {"type": "string"}})
OLAY = nesne({"timestamp": ZAMAN, "level": {"type": "integer"}, "message": {"type": "string"}, "name": {"type": "string"}, "file": {"type": "string"}, "line": {"type": "integer"}})
YER = nesne({"timestamp": ZAMAN, "frame_id": {"type": "string"}, "latitude": {"type": "number"}, "longitude": {"type": "number"}, "altitude": {"type": "number"},
             "position_covariance": {"type": "array", "items": {"type": "number"}}, "position_covariance_type": {"type": "integer"}})


# ---- MCAP ----
def _m(s):
    b = s.encode("utf-8")
    return struct.pack("<I", len(b)) + b


def _kayit(tur, b):
    return struct.pack("<BQ", tur, len(b)) + b


class Yazici:
    """Sıkıştırmasız MCAP. f: baştan yazılan ikili dosya."""

    def __init__(self, f):
        self.f, self.yer = f, 0
        self.sema, self.kanal, self.sayi, self.parcalar = [], {}, {}, []
        self._bosalt()
        self._yaz(SIHIR + _kayit(1, _m("") + _m("zifyr")))

    def _yaz(self, b):
        self.f.write(b)
        self.yer += len(b)

    def _bosalt(self):
        self.p, self.dizin, self.aralik = bytearray(), {}, None

    def konu(self, ad, sema_adi, sema):
        """Dönüş: kanal numarası. Şema ve kanal hem parçada hem özet bölümünde durur."""
        n = len(self.kanal) + 1
        s = _kayit(3, struct.pack("<H", n) + _m(sema_adi) + _m("jsonschema") + _m(json.dumps(sema)))
        k = _kayit(4, struct.pack("<HH", n, n) + _m(ad) + _m("json") + struct.pack("<I", 0))
        self.sema.append(s)
        self.kanal[n], self.sayi[n] = k, 0
        self.p += s + k
        return n

    def ileti(self, kanal, ns, d):
        self.dizin.setdefault(kanal, []).append((ns, len(self.p)))
        self.p += _kayit(5, struct.pack("<HIQQ", kanal, self.sayi[kanal], ns, ns) + json.dumps(d, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode())
        self.sayi[kanal] += 1
        self.aralik = (ns, ns) if self.aralik is None else (min(self.aralik[0], ns), max(self.aralik[1], ns))
        if len(self.p) >= PARCA:
            self._parca()

    def _parca(self):
        if self.aralik is None:
            return
        bas, b = self.yer, bytes(self.p)
        self._yaz(_kayit(6, struct.pack("<QQQI", *self.aralik, len(b), zlib.crc32(b)) + _m("") + struct.pack("<Q", len(b)) + b))
        boy, yerler = self.yer - bas, b""
        for k, v in self.dizin.items():
            yerler += struct.pack("<HQ", k, self.yer)
            self._yaz(_kayit(7, struct.pack("<HI", k, 16 * len(v)) + b"".join(struct.pack("<QQ", *x) for x in v)))
        self.parcalar.append((self.aralik, _kayit(8, struct.pack("<QQQQI", *self.aralik, bas, boy, len(yerler)) + yerler + struct.pack("<Q", self.yer - bas - boy) + _m("") + struct.pack("<QQ", len(b), len(b)))))
        self._bosalt()

    def bitir(self):
        self._parca()
        self._yaz(_kayit(15, struct.pack("<I", 0)))
        bas, ozet, yerler = self.yer, b"", b""
        a = [x for x, _ in self.parcalar] or [(0, 0)]
        sayi = b"".join(struct.pack("<HQ", *x) for x in self.sayi.items())
        ist = _kayit(11, struct.pack("<QHIIIIQQI", sum(self.sayi.values()), len(self.sema), len(self.kanal), 0, 0, len(self.parcalar), min(x[0] for x in a), max(x[1] for x in a), len(sayi)) + sayi)
        for tur, g in ((3, b"".join(self.sema)), (4, b"".join(self.kanal.values())), (11, ist), (8, b"".join(x for _, x in self.parcalar))):
            if g:
                yerler += _kayit(14, struct.pack("<BQQ", tur, bas + len(ozet), len(g)))
                ozet += g
        son = struct.pack("<QQ", bas, bas + len(ozet))
        b = ozet + yerler + struct.pack("<BQ", 2, 20) + son
        self._yaz(b + struct.pack("<I", zlib.crc32(b)) + SIHIR)


# ---- kayıt zip'i ----
def sayi(x):
    x = (x or "").strip()
    return float(x.replace(",", ".")) if x else None


def kayitlar(z):
    """Zip'teki kayıtlar: [(ad, ön ek)]. Tek kayıt paketinde dosyalar köktedir."""
    return [(Path(x).parent.name, x[:-len("olcum.csv")]) for x in z.namelist() if x == "olcum.csv" or x.endswith("/olcum.csv")]


def olaylar(metin):
    """olaylar.txt → [(saniye, ad)]"""
    return [(float(m[1].replace(",", ".")), " ".join(m[2].split())) for m in re.finditer(r"^([+-]\d+[.,]\d+) sn  (.+?)\s*$", metin, re.M)]


def cevir(z, on, f, goruntu=True, konum=False):
    """Bir kaydı yazar. Dönüş: {"olcum", "kare", "olay", "sure"}. Zaman 0 kaydın başıdır; aracın saati dosyada olmadığından gerçek tarih yazılmaz."""
    satir = list(csv.DictReader(io.StringIO(z.read(on + "olcum.csv").decode("utf-8-sig")), delimiter=";"))
    if not satir or "saniye" not in satir[0]:
        raise ValueError("olcum.csv boş ya da tanınmıyor")
    kare = []
    for ad in z.namelist() if goruntu else ():
        if ad.startswith(on) and (m := re.fullmatch(r"goruntu/(on|arka)_(\d+\.\d+)\.jpg", ad[len(on):])):
            kare.append((float(m[2]) - 1000, m[1], ad))
    olay = olaylar(z.read(on + "olaylar.txt").decode("utf-8-sig")) if on + "olaylar.txt" in z.namelist() else []
    is_ = sorted([(sayi(s["saniye"]), 0, s) for s in satir] + [(t, 1, x) for t, *x in kare] + [(t, 2, x) for t, x in olay], key=lambda x: x[:2])
    t0, y, kanal = is_[0][0], Yazici(f), {}

    def yolla(konu, ad, sema, ns, d):
        if konu not in kanal:
            kanal[konu] = y.konu(konu, ad, sema)
        y.ileti(kanal[konu], ns, d)
    for t, tur, x in is_:
        ns = round((t - t0) * 1e9)
        damga = {"sec": ns // 10**9, "nsec": ns % 10**9}
        if tur == 0:
            for konu, sutun in KONULAR.items():
                d = {k: (x.get(k) or "") if k in METIN else sayi(x.get(k)) for k in sutun}
                if any(v is not None and v != "" for v in d.values()):
                    yolla(konu, "zifyr." + konu[1:], nesne({k: {"type": "string" if k in METIN else "number"} for k in sutun}), ns, {k: v for k, v in d.items() if v is not None})
            m = {k: sayi(x.get(f"mesafe_{i + 1}_m")) for i, k in enumerate(SENSOR)}
            if any(v not in (None, -1) for v in m.values()) or any(v is None for v in m.values()) and any(k.startswith("mesafe_") for k in x):
                # Ölçemeyen sensör ile önü açık sensör karışmasın: uzaklık yalnız ölçüldüyse yazılır, durum hep yazılır
                d = {**{k: v for k, v in m.items() if v not in (None, -1)}, "durum": {k: "engel yok" if v is None else "ölçüm yok" if v == -1 else "çok yakın" if v == 0 else "ölçüldü" for k, v in m.items()}}
                yolla("/mesafe", "zifyr.mesafe", nesne({**{k: {"type": "number"} for k in SENSOR}, "durum": nesne({k: {"type": "string"} for k in SENSOR})}), ns, d)
            e, b = sayi(x.get("enlem")), sayi(x.get("boylam"))
            if konum and e is not None and b is not None:
                yolla("/konum", "foxglove.LocationFix", YER, ns, {"timestamp": damga, "frame_id": "arac", "latitude": e, "longitude": b, "altitude": 0.0, "position_covariance": [0.0] * 9, "position_covariance_type": 0})
        elif tur == 1:
            yolla("/kamera/" + x[0], "foxglove.CompressedImage", GORUNTU, ns, {"timestamp": damga, "frame_id": "kamera_" + x[0], "data": base64.b64encode(z.read(x[1])).decode(), "format": "jpeg"})
        else:
            yolla("/olay", "foxglove.Log", OLAY, ns, {"timestamp": damga, "level": 3, "message": x, "name": "zifyr", "file": "", "line": 0})
    y.bitir()
    return {"olcum": len(satir), "kare": len(kare), "olay": len(olay), "sure": is_[-1][0] - t0}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("zip", type=Path, help="araçtan indirdiğin kayıt paketi")
    ap.add_argument("--klasor", type=Path, help="çıktı klasörü; boşsa zip'in yanı")
    ap.add_argument("--goruntusuz", action="store_true", help="kamera karelerini koyma")
    ap.add_argument("--konum", action="store_true", help="GPS konumunu da koy; dosyayı alan nerede sürdüğünü görür")
    a = ap.parse_args(argv)
    try:
        z = zipfile.ZipFile(a.zip)
    except (OSError, zipfile.BadZipFile):
        print(f"Açılamadı: {a.zip}. Araçtan inen zip dosyasını ver.", file=sys.stderr)
        return 2
    with z:
        ks, hata = kayitlar(z), 0
        if not ks:
            print("Bu zip'te Zifyr kaydı yok (olcum.csv bulunamadı).", file=sys.stderr)
            return 2
        klasor = a.klasor or a.zip.resolve().parent
        klasor.mkdir(parents=True, exist_ok=True)
        for ad, on in ks:
            hedef = klasor / ((re.sub(r"[^\w-]", "_", ad) or a.zip.stem) + ".mcap")
            gecici = hedef.with_suffix(".mcap.yaz")
            try:
                with open(gecici, "wb") as f:
                    o = cevir(z, on, f, not a.goruntusuz, a.konum)
                gecici.replace(hedef)                        # yarım dosya tam sanılmasın
                print(f"{hedef}: {o['sure']:.0f} sn, {o['olcum']} ölçüm, {o['kare']} kare, {o['olay']} olay")
            except (ValueError, KeyError, zipfile.BadZipFile) as h:
                gecici.unlink(missing_ok=True)
                hata += 1
                print(f"Çevrilemedi: {ad or a.zip.name} ({h})", file=sys.stderr)
    if not a.konum:
        print("Konum dosyaya konmadı" + ("." if a.goruntusuz else "; ama görüntüde ev, plaka ya da yüz görünebilir, paylaşmadan önce izle."))
    return 1 if hata else 0


if __name__ == "__main__":
    sys.exit(main())
