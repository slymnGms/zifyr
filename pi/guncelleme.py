#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zifyr güncelleme paketi: biçim, imza, yuvaya kurma. Belge: ../koruma.md. Açılış ve geri dönüş: baslat.py.

Paket (.zfr):  SIHIR (16 bayt) | bildirim boyu (4 bayt, büyük uçlu) | bildirim (JSON) | imza (64 bayt, Ed25519) | dosyalar (tar.gz)
İmza SIHIR + bildirim üstünedir; bildirimde yükün SHA-256 özeti ve her dosyanın özeti vardır. Sıra: önce imza, sonra özet, sonra açma.
İmzası doğrulanmamış hiçbir bayt ayrıştırılmaz (bildirim boyu dışında).

    python3 guncelleme.py --kok ~/zifyr --yerel <klasör>     SSH ile ilk kurulum ya da yeniden kurulum (install.sh --iki-surum)"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path, PurePosixPath

import baslat
from baslat import LISTE, ONAY, YUVALAR, yaz

SIHIR = b"ZIFYR-PAKET-0001"
URUN = "zifyr-pi"
IMZA_BOY, BILDIRIM_EN, PAKET_EN, ACIK_EN = 64, 512 * 1024, 64 << 20, 200 << 20
DIS_KLASOR = {"bolge", "esp32", "tests", "tasarim", "panel", "tools", "certs", "__pycache__"}
VERI = re.compile(r"^(config\.json|leds_user\.json|yetki[^.]*\.json.*|eslestir\.json|.*\.(bozuk|log|zfr))$")
HERE = Path(__file__).resolve().parent


class Ret(Exception):
    """Kullanıcıya gösterilecek ret."""


def surum_no(s):
    m = re.fullmatch(r"(\d{1,4})\.(\d{1,4})\.(\d{1,4})", s) if isinstance(s, str) else None
    if not m:
        raise Ret("Sürüm numarası okunamadı.")
    return tuple(int(x) for x in m.groups())


def kod_mu(yol):
    """Paketin taşıdığı dosya mı (yazılım), yoksa araçta kalan ayar / kayıt mı?"""
    p = PurePosixPath(yol)
    if p.parts[0] in DIS_KLASOR or "__pycache__" in p.parts or VERI.match(p.name) and len(p.parts) == 1:
        return False
    return p.parts[0] == "static" or p.suffix in (".py", ".sh") or str(p) in ("surum.json", "config.varsayilan.json")


# ---- imza -------------------------------------------------------------------
def imza_dogru(veri, imza, anahtar):
    """Ed25519, openssl ile (install.sh kurar). Anahtar ya da openssl yoksa sonuç hep ret."""
    if len(imza) != IMZA_BOY or not Path(anahtar).is_file():
        return False
    with tempfile.TemporaryDirectory(prefix="zifyr-imza-") as g:
        v, i = Path(g) / "v", Path(g) / "i"
        v.write_bytes(veri)
        i.write_bytes(imza)
        try:
            tur = subprocess.run(["openssl", "pkey", "-pubin", "-in", str(anahtar), "-noout", "-text"], capture_output=True, timeout=20)
            if tur.returncode or b"ED25519" not in tur.stdout.upper():
                return False
            r = subprocess.run(["openssl", "pkeyutl", "-verify", "-pubin", "-inkey", str(anahtar), "-rawin", "-in", str(v), "-sigfile", str(i)],
                               capture_output=True, timeout=20)
        except (OSError, subprocess.SubprocessError):
            return False
    return r.returncode == 0


def _bildirim_dogrula(b):
    if not isinstance(b, dict) or b.get("urun") != URUN:
        raise Ret("Bu paket Zifyr’in Pi yazılımı değil.")
    surum_no(b.get("surum"))
    surum_no(b.get("kart_en_az"))
    d = b.get("dosyalar")
    if not isinstance(d, dict) or not 0 < len(d) <= 5000 or "zifyr.py" not in d or "surum.json" not in d:
        raise Ret("Paketin dosya listesi eksik.")
    for ad, h in d.items():
        p = PurePosixPath(ad)
        if p.is_absolute() or str(p) != ad or ".." in p.parts or "\\" in ad or "\0" in ad or not kod_mu(ad) or not re.fullmatch(r"[0-9a-f]{64}", str(h)):
            raise Ret("Paketin dosya listesi geçersiz.")
    if not re.fullmatch(r"[0-9a-f]{64}", str(b.get("yuk"))) or not isinstance(b.get("boy"), int) or not 0 < b["boy"] <= PAKET_EN:
        raise Ret("Paketin özeti geçersiz.")
    if not isinstance(b.get("not", ""), str):
        raise Ret("Paket notu geçersiz.")
    return b


def baslik_oku(f, anahtar):
    """İmzalı bildirim. f paketin başında; dönüşte yükün başındadır."""
    if not Path(anahtar).is_file():
        raise Ret("Araçta imza anahtarı yok, güncelleme kapalı.")
    if f.read(len(SIHIR)) != SIHIR:
        raise Ret("Bu dosya bir Zifyr güncellemesi değil.")
    n = int.from_bytes(f.read(4), "big")
    if not 0 < n <= BILDIRIM_EN:
        raise Ret("Paket bozuk.")
    ham, imza = f.read(n), f.read(IMZA_BOY)
    if len(ham) != n or len(imza) != IMZA_BOY:
        raise Ret("Paket yarım kalmış. Yeniden indir.")
    if not imza_dogru(SIHIR + ham, imza, anahtar):
        raise Ret("İmza doğrulanamadı. Paket kurulmadı.")
    try:
        return _bildirim_dogrula(json.loads(ham))
    except (ValueError, RecursionError):
        raise Ret("Paket bozuk.") from None


def paket_oku(yol, anahtar):
    """İmza + yükün boyu ve özeti. Dönüş: bildirim."""
    with open(yol, "rb") as f:
        b = baslik_oku(f, anahtar)
        h, n = hashlib.sha256(), 0
        for p in iter(lambda: f.read(1 << 20), b""):
            h.update(p)
            n += len(p)
        if n != b["boy"]:
            raise Ret("Paket yarım kalmış. Yeniden indir." if n < b["boy"] else "Paket bozuk.")
        if h.hexdigest() != b["yuk"]:
            raise Ret("Paket bozuk: özeti tutmuyor.")
    return b


# ---- kurma ------------------------------------------------------------------
def _ac(yol, anahtar, b, hedef):
    """Yalnız bildirimdeki düz dosyalar açılır; bağlantı, aygıt, fazladan ya da eksik dosya ret."""
    kalan, toplam = dict(b["dosyalar"]), 0
    with open(yol, "rb") as f:
        if baslik_oku(f, anahtar) != b:
            raise Ret("Paket kurulurken değişti.")
        try:
            with tarfile.open(fileobj=f, mode="r|gz") as t:
                for m in t:
                    if not m.isreg() or m.name not in kalan:
                        raise Ret("Pakette beklenmeyen dosya var.")
                    toplam += m.size
                    if toplam > ACIK_EN:
                        raise Ret("Paket çok büyük.")
                    p, h, k = hedef / m.name, hashlib.sha256(), t.extractfile(m)
                    p.parent.mkdir(parents=True, exist_ok=True)
                    with open(p, "xb") as c:
                        for x in iter(lambda: k.read(1 << 20), b""):
                            h.update(x)
                            c.write(x)
                        c.flush()
                        os.fsync(c.fileno())
                    if h.hexdigest() != kalan.pop(m.name):
                        raise Ret("Paket bozuk: dosya özeti tutmuyor.")
        except (tarfile.TarError, EOFError, OSError) as exc:
            if isinstance(exc, OSError) and exc.errno:       # disk dolu, izin yok
                raise Ret(f"Dosyalar yazılamadı ({exc.strerror}).") from exc
            raise Ret("Paket bozuk.") from exc
    if kalan:
        raise Ret("Pakette eksik dosya var.")


def _yerlestir(kok, gecici, bilgi, kart, adim):
    """Hazır klasörü boş yuvaya koyar ve denemeye alır. Durum en son yazılır: ondan önce kesilirse eski sürüm açılır."""
    d = baslat.durum_oku(kok)
    yuva = YUVALAR[1 - YUVALAR.index(d["aktif"])] if d else "a"
    if d and d["deneme"]:
        d["deneme"] = None
        yaz(kok / baslat.DURUM, d)
    yaz(gecici / LISTE, bilgi)
    for k, _, _ in os.walk(gecici):
        baslat.klasor_esle(k)
    if neden := baslat.bozuk(gecici):
        raise Ret(f"Yeni sürüm açılamıyor: {neden}.")
    adim("yazildi")
    hedef = kok / yuva
    if hedef.exists():
        shutil.rmtree(hedef)
    adim("silindi")
    os.replace(gecici, hedef)
    baslat.klasor_esle(kok)
    adim("yerlesti")
    if d is None:
        yaz(hedef / ONAY, {"sira": 1})
        d = {"aktif": yuva, "deneme": None, "sonuc": None}
    else:
        d["deneme"] = {"yuva": yuva, "surum": bilgi["surum"], "hak": baslat.HAK, "tasindi": False, "kart": bool(kart)}
        d["sonuc"] = None
    yaz(kok / baslat.DURUM, d)
    adim("bitti")
    return yuva


def kur(kok, paket, kart=False, adim=lambda ad: None):
    """Doğrulanmış paketi boş yuvaya kurar; açılışta denenir. adim: arıza denemeleri için kesme noktası."""
    kok = Path(kok)
    anahtar = kok / "anahtar.pem"
    b = paket_oku(paket, anahtar)
    d = baslat.durum_oku(kok)
    if d is None:
        raise Ret("Araçta iki sürümlü kurulum yok.")
    simdiki = baslat.surum(kok / d["aktif"])
    if surum_no(b["surum"]) <= surum_no(simdiki):
        raise Ret(f"Bu paket {b['surum']}, araçta {simdiki} var. Yalnız daha yeni sürüm kurulur.")
    if shutil.disk_usage(kok).free < 4 * b["boy"] + (100 << 20):
        raise Ret("Kartta yer yok. Eski kayıtları sil.")
    gecici = kok / "hazirlanan"
    shutil.rmtree(gecici, ignore_errors=True)
    gecici.mkdir()
    adim("basladi")
    try:
        _ac(paket, anahtar, b, gecici)
        adim("acildi")
        ic = baslat.oku(gecici / "surum.json") or {}
        if ic.get("surum") != b["surum"] or ic.get("kart_en_az") != b["kart_en_az"]:
            raise Ret("Paketin sürüm bilgisi tutmuyor.")
        return _yerlestir(kok, gecici, {"surum": b["surum"], "dosyalar": b["dosyalar"]}, kart, adim)
    except Ret:
        shutil.rmtree(gecici, ignore_errors=True)
        raise


def onceki(kok):
    """Geri dönülebilecek sürüm (öbür yuvada, sınavı geçmiş) ya da None."""
    d = baslat.durum_oku(kok)
    if d is None or d["deneme"]:
        return None
    y = Path(kok) / YUVALAR[1 - YUVALAR.index(d["aktif"])]
    return baslat.surum(y) if baslat.oku(y / ONAY) else None


def oncekine_don(kok, kart=False):
    s, d = onceki(kok), baslat.durum_oku(kok)
    y = d and YUVALAR[1 - YUVALAR.index(d["aktif"])]
    if s is None or baslat.bozuk(Path(kok) / y):
        raise Ret("Dönülecek sağlam bir eski sürüm yok.")
    d["deneme"] = {"yuva": y, "surum": s, "hak": baslat.HAK, "tasindi": False, "kart": bool(kart)}
    d["sonuc"] = None
    yaz(Path(kok) / baslat.DURUM, d)
    return s


def yerel_kur(kok, kaynak):
    """SSH ile kurulum: kaynak klasörden (imza istemez, SSH'a girebilen zaten sahiptir). Var olan kurulumda sınavdan geçer."""
    kok, kaynak = Path(kok), Path(kaynak).resolve()
    kok.mkdir(parents=True, exist_ok=True)
    ilk = baslat.durum_oku(kok) is None
    gecici = kok / "hazirlanan"
    shutil.rmtree(gecici, ignore_errors=True)
    gecici.mkdir()
    ad = {}
    for kls, alt, adlar in os.walk(kaynak):
        alt[:] = [a for a in alt if a not in DIS_KLASOR and not (Path(kls) / a).is_symlink()]
        for x in adlar:
            p = Path(kls) / x
            g = p.relative_to(kaynak).as_posix()
            kod = kod_mu(g)
            if p.is_symlink() or not (kod or ilk):           # ilk kurulumda ayarlar da gelir; sonrakilerde araçtakiler kalır
                continue
            (gecici / g).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, gecici / g)
            with open(gecici / g, "rb") as f:
                os.fsync(f.fileno())
            if kod:
                ad[g] = baslat.ozet(gecici / g)
    s = (baslat.oku(gecici / "surum.json") or {}).get("surum")
    surum_no(s)
    yaz(kok / "baslat.py", (kaynak / "baslat.py").read_bytes())
    if not (kok / "anahtar.pem").exists() and (kaynak / "guncelleme_anahtar.pem").is_file():
        yaz(kok / "anahtar.pem", (kaynak / "guncelleme_anahtar.pem").read_bytes())
    y = _yerlestir(kok, gecici, {"surum": s, "dosyalar": ad}, False, lambda ad: None)
    return y, s


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Zifyr: iki sürümlü kurulum")
    ap.add_argument("--kok", required=True)
    ap.add_argument("--yerel", default=str(HERE))
    a = ap.parse_args()
    try:
        yuva, s = yerel_kur(Path(a.kok).expanduser(), a.yerel)
    except Ret as exc:
        sys.exit(str(exc))
    print(f"Sürüm {s} hazır (yuva {yuva}). İmza anahtarı: {'var' if (Path(a.kok).expanduser() / 'anahtar.pem').exists() else 'yok, telefondan güncelleme kapalı'}")
