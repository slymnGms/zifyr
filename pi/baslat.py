#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zifyr başlatıcısı: iki sürüm yuvasından doğru olanı açar, yeni sürümü sınar, sınavı geçemezse eskiye döner.

    <kök>/baslat.py       bu dosya (yuvaların dışında durur; güncelleme paketi onu değiştirmez)
    <kök>/durum.json      {"aktif": "a", "deneme": null | {"yuva", "surum", "hak", "tasindi", "kart"}, "sonuc": ...}
    <kök>/anahtar.pem     güvenilen imza anahtarı (açık anahtar; sahip SSH ile koyar)
    <kök>/a, <kök>/b      yuvalar: yazılım + ayarlar ve kayıtlar. dosyalar.json yazılımın listesi, onayli sınavı geçtiğinin işareti

Deneme hakkı yeni sürüm açılmadan ÖNCE düşülür ve diske yazılır: sürüm Pi'yi kilitlese ya da elektrik kesilse de araç en çok
HAK açılış sonra eski sürümüne döner. Yalnız standart kitaplık kullanır ve yuvadaki hiçbir kodu içe aktarmaz."""
import hashlib
import json
import os
import secrets
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

YUVALAR = ("a", "b")
HAK = 2
SAGLIK_SN = 75                                               # yeni sürüm bu sürede "sağlıklıyım" demeli
ATOLYE = ("--guc-kes", "--check", "--olc", "--yaz", "--center-servo", "--calibrate-esc")
LISTE, ONAY, DURUM, SAGLIK = "dosyalar.json", "onayli", "durum.json", "saglik.json"


def yaz(yol, veri):
    """Bütün ya da hiç: geçici dosya, fsync, yerine koyma, klasör fsync."""
    yol = Path(yol)
    ham = veri if isinstance(veri, bytes) else json.dumps(veri, ensure_ascii=False, indent=1).encode()
    g = yol.with_name(yol.name + ".yeni")
    with open(g, "wb") as f:
        f.write(ham)
        f.flush()
        os.fsync(f.fileno())
    os.replace(g, yol)
    klasor_esle(yol.parent)


def klasor_esle(d):
    fd = os.open(str(d), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def oku(yol):
    try:
        d = json.loads(Path(yol).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def ozet(yol):
    h = hashlib.sha256()
    with open(yol, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def liste(yuva):
    d = oku(Path(yuva) / LISTE) or {}
    return d if isinstance(d.get("dosyalar"), dict) and "zifyr.py" in d["dosyalar"] else None


def surum(yuva):
    return (liste(yuva) or {}).get("surum")


def bozuk(yuva, tam=True):
    """Yuva açılabilir mi? None: evet, yoksa neden. tam: her dosyanın özeti; değilse yalnız eksik dosya ve sözdizimi
    (sahibin SSH ile elle değiştirdiği onaylı sürüm açılmaya devam etsin)."""
    d = liste(yuva)
    if d is None:
        return "dosya listesi yok"
    for ad, h in d["dosyalar"].items():
        p = Path(yuva) / ad
        if not p.is_file():
            return f"{ad} eksik"
        if tam and ozet(p) != h:
            return f"{ad} bozuk"
        if ad.endswith(".py"):
            try:
                compile(p.read_bytes(), ad, "exec")
            except (SyntaxError, ValueError):
                return f"{ad} çalışmıyor"
    return None


def durum_oku(kok):
    d = oku(Path(kok) / DURUM)
    if d and d.get("aktif") in YUVALAR:
        t = d.get("deneme")
        if t is not None and not (isinstance(t, dict) and t.get("yuva") in YUVALAR and t["yuva"] != d["aktif"] and isinstance(t.get("hak"), int)):
            d["deneme"] = None
        return d
    # Kayıt yok ya da bozuk: sınavı geçmiş ve sağlam yuvalardan son onaylanan
    aday = []
    for y in YUVALAR:
        o = oku(Path(kok) / y / ONAY)
        if o and bozuk(Path(kok) / y) is None:
            aday.append((o.get("sira", 0), y))
    return {"aktif": max(aday)[1], "deneme": None, "sonuc": None} if aday else None


def veri_tasi(eski, yeni, ustune):
    """Ayarlar ve kayıtlar: yazılım listesinde olmayan her dosya. ustune=False: hedefte olana dokunma."""
    eski, yeni = Path(eski), Path(yeni)
    kod = {LISTE, ONAY} | set((liste(eski) or {}).get("dosyalar", ())) | set((liste(yeni) or {}).get("dosyalar", ()))
    n = 0
    for kls, alt, adlar in os.walk(eski):
        alt[:] = [a for a in alt if a != "__pycache__" and not os.path.islink(os.path.join(kls, a))]
        for ad in adlar:
            p = Path(kls) / ad
            g = p.relative_to(eski).as_posix()
            h = yeni / g
            if g in kod or p.is_symlink() or not p.is_file() or ad.endswith(".tasi") or (h.exists() and not ustune):
                continue
            h.parent.mkdir(parents=True, exist_ok=True)
            tmp = h.with_name(h.name + ".tasi")
            shutil.copy2(p, tmp)
            with open(tmp, "rb") as f:
                os.fsync(f.fileno())
            os.replace(tmp, h)
            n += 1
    return n


def onayla(kok, d):
    t, kok = d["deneme"], Path(kok)
    sira = 1 + max((o.get("sira", 0) for y in YUVALAR if (o := oku(kok / y / ONAY))), default=0)
    yaz(kok / t["yuva"] / ONAY, {"sira": sira})
    d.update(aktif=t["yuva"], deneme=None, sonuc={"ne": "kuruldu", "surum": t.get("surum")})
    yaz(kok / DURUM, d)


def geri_al(kok, d, neden):
    t, kok = d["deneme"], Path(kok)
    print(f"Yeni sürüm geri alındı: {neden}", flush=True)
    d.update(deneme=None, sonuc={"ne": "geri", "surum": t.get("surum"), "neden": neden})
    yaz(kok / DURUM, d)
    if t.get("tasindi"):                                     # deneme sırasında doğan kayıtlar kaybolmasın; eskiler ezilmez
        try:
            veri_tasi(kok / t["yuva"], kok / d["aktif"], ustune=False)
        except OSError as exc:
            print(f"Deneme kayıtları taşınamadı: {exc}", flush=True)


def ac(kok, yuva, args):
    """Onaylı sürüm: başlatıcının yerine geçer."""
    p = str(Path(kok) / yuva / "zifyr.py")
    os.environ.update(ZIFYR_KOK=str(kok), ZIFYR_YUVA=yuva)
    os.environ.pop("ZIFYR_DENEME", None)
    os.execv(sys.executable, [sys.executable, "-B", p, *args])


def dene(kok, d, args, saglik_sn=SAGLIK_SN):
    """Yeni sürümü gözetimde açar. Dönüş: (geçti mi | None: başlatıcı kapatılıyor, neden, süreç)."""
    kok, t, no = Path(kok), d["deneme"], secrets.token_hex(8)
    try:
        (kok / SAGLIK).unlink()
    except FileNotFoundError:
        pass
    ortam = {**os.environ, "ZIFYR_KOK": str(kok), "ZIFYR_YUVA": t["yuva"], "ZIFYR_DENEME": no, "ZIFYR_KART": "1" if t.get("kart") else ""}
    s = subprocess.Popen([sys.executable, "-B", str(kok / t["yuva"] / "zifyr.py"), *args], env=ortam)
    dur = []

    def kapan(sig, _):
        dur.append(sig)
        s.send_signal(signal.SIGTERM)
    signal.signal(signal.SIGTERM, kapan)
    signal.signal(signal.SIGINT, kapan)
    son = time.monotonic() + saglik_sn
    while True:
        if dur:
            return None, "", s
        if s.poll() is not None:
            return False, "yazılım açılırken kapandı", s
        r = oku(kok / SAGLIK)
        if r and r.get("no") == no:
            return bool(r.get("tamam")), str(r.get("neden") or ""), s
        if time.monotonic() > son:
            return False, "sağlık sınaması zamanında bitmedi", s
        time.sleep(0.1)


def bitir(s, sn=6):
    if s.poll() is None:
        s.terminate()
        try:
            s.wait(sn)
        except subprocess.TimeoutExpired:
            s.kill()
            s.wait()


def hazirla(kok):
    """Açılacak durumu diske yazar. Dönüş: (durum, deneme yapılacak mı)."""
    kok = Path(kok)
    d = durum_oku(kok)
    if d is None:
        return None, False
    t = d["deneme"]
    if t:
        neden = "iki açılışta da sınavı bitiremedi" if t["hak"] <= 0 else bozuk(kok / t["yuva"])
        if not neden:
            t["hak"] -= 1
            yaz(kok / DURUM, d)                              # önce hak düşer, sonra yeni sürüme dokunulur
            if not t.get("tasindi"):
                try:
                    veri_tasi(kok / d["aktif"], kok / t["yuva"], ustune=True)
                    t["tasindi"] = True
                    yaz(kok / DURUM, d)
                except OSError as exc:
                    neden = f"ayarlar taşınamadı ({exc.strerror})"
        if not neden:
            return d, True
        geri_al(kok, d, neden)
    if neden := bozuk(kok / d["aktif"], tam=False):
        obur = YUVALAR[1 - YUVALAR.index(d["aktif"])]
        if oku(kok / obur / ONAY) and bozuk(kok / obur) is None:
            print(f"Sürüm açılamıyor ({neden}): yedek yuvaya geçildi", flush=True)
            d.update(aktif=obur, deneme=None, sonuc={"ne": "yedek", "surum": surum(kok / obur), "neden": neden})
            yaz(kok / DURUM, d)
    return d, False


def main(args):
    kok = Path(__file__).resolve().parent
    if any(a.split("=")[0] in ATOLYE for a in args):         # atölye ve kapanış komutları deneme hakkı harcamaz
        d = durum_oku(kok)
        return ac(kok, d["aktif"], args) if d else 1
    d, deneme = hazirla(kok)
    if d is None:
        print("Açılabilecek sürüm yok. Bilgisayardan yeniden kur: ./install.sh --iki-surum", file=sys.stderr)
        return 1
    if deneme:
        gecti, neden, s = dene(kok, d, args)
        if gecti is None:
            bitir(s)
            return 0
        if gecti:
            onayla(kok, d)
            return s.wait()
        bitir(s)
        signal.signal(signal.SIGTERM, signal.SIG_DFL)
        signal.signal(signal.SIGINT, signal.default_int_handler)
        geri_al(kok, d, neden or "sağlık sınaması kaldı")
    ac(kok, d["aktif"], args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
