#!/usr/bin/env python3
"""İmzalı güncelleme paketi üretir. Bilgisayarda çalışır, araca girmez.

    python3 pi/tools/paket.py --anahtar /yol/imza.pem --cikti zifyr-0.5.0.zfr --not "Kısa açıklama"

Gizli anahtar depoda DURAMAZ (betik reddeder) ve bu betik anahtar üretmez: nasıl üretilip saklanacağı koruma.md içinde.
Paket yalnız git'te kayıtlı dosyalardan yapılır; pi/ içinde kaydedilmemiş değişiklik varsa durur."""
import argparse
import gzip
import hashlib
import io
import json
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

PI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PI))
from guncelleme import IMZA_BOY, SIHIR, URUN, kod_mu, surum_no   # noqa: E402


def paketle(kaynak, dosyalar, anahtar, notu="", surum=None):
    """Paketin baytları. dosyalar: kaynak'a göre yollar."""
    icerik = {ad: (Path(kaynak) / ad).read_bytes() for ad in sorted(dosyalar) if kod_mu(ad)}
    if "config.json" in dosyalar:
        icerik["config.varsayilan.json"] = (Path(kaynak) / "config.json").read_bytes()
    s = json.loads(icerik["surum.json"])
    if surum:
        s["surum"] = surum
        icerik["surum.json"] = json.dumps(s).encode()
    surum_no(s["surum"])
    ham = io.BytesIO()
    with gzip.GzipFile(fileobj=ham, mode="wb", mtime=0) as g, tarfile.open(fileobj=g, mode="w", format=tarfile.PAX_FORMAT) as t:
        for ad, veri in icerik.items():
            m = tarfile.TarInfo(ad)
            m.size, m.mode = len(veri), 0o644
            t.addfile(m, io.BytesIO(veri))
    yuk = ham.getvalue()
    b = {"urun": URUN, "surum": s["surum"], "kart_en_az": s["kart_en_az"], "not": notu, "boy": len(yuk), "yuk": hashlib.sha256(yuk).hexdigest(),
         "dosyalar": {ad: hashlib.sha256(v).hexdigest() for ad, v in icerik.items()}}
    return sar(json.dumps(b, ensure_ascii=False).encode(), yuk, anahtar)


def sar(bildirim, yuk, anahtar):
    with tempfile.TemporaryDirectory() as g:
        v, i = Path(g) / "v", Path(g) / "i"
        v.write_bytes(SIHIR + bildirim)
        subprocess.run(["openssl", "pkeyutl", "-sign", "-inkey", str(anahtar), "-rawin", "-in", str(v), "-out", str(i)], check=True)
        imza = i.read_bytes()
    if len(imza) != IMZA_BOY:
        sys.exit("Anahtar Ed25519 değil.")
    return SIHIR + len(bildirim).to_bytes(4, "big") + bildirim + imza + yuk


def main():
    ap = argparse.ArgumentParser(description="Zifyr imzalı güncelleme paketi")
    ap.add_argument("--anahtar", required=True)
    ap.add_argument("--cikti", required=True)
    ap.add_argument("--not", dest="notu", default="")
    a = ap.parse_args()
    git = lambda *k: subprocess.run(["git", "-C", str(PI), *k], capture_output=True, text=True, check=True).stdout   # noqa: E731
    depo, anahtar = Path(git("rev-parse", "--show-toplevel").strip()).resolve(), Path(a.anahtar).expanduser().resolve()
    if depo in anahtar.parents:
        sys.exit("Gizli anahtar deponun içinde duramaz. Taşı ve yeni anahtar üret.")
    if git("status", "--porcelain", "--", ".").strip():
        sys.exit("pi/ içinde kaydedilmemiş değişiklik var. Önce commit et.")
    p = paketle(PI, git("ls-files", "-z").strip("\0").split("\0"), anahtar, a.notu)
    Path(a.cikti).write_bytes(p)
    print(f"{a.cikti}: {len(p) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
