# -*- coding: utf-8 -*-
"""SD kart ve kayıt sağlığı: boş yer, yazma hataları, dosya sistemi hataları ve düşük gerilim olayları. Belge: ../teshis.md § 3.

Yalnız okur; kendi küçük sayacından başka bir şey yazmaz. Sıradan SD kart kalan ömrünü bildirmez: burada görülen, bozulmanın
belirtileridir. Tarama ayrı iş parçacığında yarım dakikada bir yapılır, sürüş çevrimi beklemez."""
import logging
import os
import subprocess
from pathlib import Path

from kalici import Kalici

log = logging.getLogger("zifyr")
ARA_S = 30.0
BOS_AZ_MB, BOS_DOLU_MB = 1500, 500                           # 500: ölçüm kaydının hep boş bıraktığı yer (olcum_kaydi.py); altında kayıt durur
GERILIM_COK, YAZMA_COK = 3, 3                                # son yedekten beri
YEDEK_GUN = 60
SIFIR = {"gerilim": 0, "gerilim_son": None, "yazma": 0, "yazma_son": None, "yazma_yer": None, "fs": 0, "fs_taban": None, "yedek": None, "boot": None}


def _denetle(v):
    o = dict(SIFIR)
    for k in o:
        x = v.get(k)
        if k in ("gerilim", "yazma", "fs"):
            o[k] = max(0, int(x or 0))
        elif k in ("yazma_yer", "boot"):
            o[k] = None if x is None else str(x)[:80]
        else:
            o[k] = None if x is None else float(x)
    return o


class Okuyucu:
    """Pi'nin dosyalarından okuma. kok: denemede sahte kök klasör."""

    def __init__(self, dizin, kok="/", calistir=None):
        self.dizin, self.kok = Path(dizin), Path(kok)
        self.calistir = calistir or self._calistir

    @staticmethod
    def _calistir(*k):
        try:
            r = subprocess.run(k, capture_output=True, text=True, timeout=5)
            return r.stdout if r.returncode == 0 else None
        except (OSError, subprocess.SubprocessError):
            return None

    def disk(self):
        """(boş MB, toplam MB, salt okunur mu) ya da None."""
        d = self.dizin
        while not d.exists() and d != d.parent:
            d = d.parent
        try:
            s = os.statvfs(d)
        except OSError:
            return None
        return round(s.f_bavail * s.f_frsize / 1e6), round(s.f_blocks * s.f_frsize / 1e6), bool(s.f_flag & os.ST_RDONLY)

    def fs_hata(self):
        """Çekirdeğin ext4 bölümlerinde saydığı hatalar (kartta kalıcıdır) ya da None."""
        n = None
        for f in self.kok.glob("sys/fs/ext4/*/errors_count"):
            try:
                n = (n or 0) + int(f.read_text())
            except (OSError, ValueError):
                pass
        return n

    def gerilim(self):
        """(şu an düşük, bu açılışta oldu) ya da None. Bit 0 ve 16: Raspberry Pi'nin get_throttled belgesi."""
        m = self.calistir("vcgencmd", "get_throttled")
        try:
            v = int(m.split("=")[1], 16)
            return bool(v & 1), bool(v & 0x10000)
        except (AttributeError, IndexError, ValueError):
            pass
        for f in self.kok.glob("sys/class/hwmon/hwmon*/in0_lcrit_alarm"):
            try:
                v = f.read_text().strip() == "1"
                return v, v
            except OSError:
                pass
        return None

    def boot(self):
        try:
            return (self.kok / "proc/sys/kernel/random/boot_id").read_text().strip() or None
        except OSError:
            return None


class KayitSaglik:
    def __init__(self, dizin, kaynaklar, saat=lambda: None, okuyucu=None):
        """kaynaklar() → {kaydın adı: hata var mı}: bütün yazıcıların şimdiki durumu."""
        self.kaynaklar, self.saat, self.oku = kaynaklar, saat, okuyucu or Okuyucu(dizin)
        self.kayit = Kalici(dizin, "kayit_saglik", _denetle)
        self.d = self.kayit.veri or dict(SIFIR)
        self._hatali, self._dusuk = set(), False
        self.son = None                                      # son taramanın sonucu
        self.uyarildi = False

    def tara(self):
        d, once, t = self.d, dict(self.d), self.saat()
        disk, fs, g, boot = self.oku.disk(), self.oku.fs_hata(), self.oku.gerilim(), self.oku.boot()
        yeni = {ad for ad, h in self.kaynaklar().items() if h}
        if self.kayit.hata:
            yeni.add("Sağlık sayacı")
        if ilk := yeni - self._hatali:
            d.update(yazma=d["yazma"] + len(ilk), yazma_son=t, yazma_yer=sorted(ilk)[0])
        self._hatali = yeni
        if fs is not None:
            if d["fs_taban"] is None or fs < d["fs_taban"]:  # ilk tarama ya da başka kart: eski hata bugünün sayılmaz
                d["fs_taban"] = fs
            d["fs"] = int(fs - d["fs_taban"])
        if g is not None:
            simdi, oldu = g
            yeni_acilis = boot is not None and boot != d["boot"]
            if simdi and not self._dusuk or oldu and not simdi and yeni_acilis:
                d.update(gerilim=d["gerilim"] + 1, gerilim_son=t)
            self._dusuk = simdi
        if boot is not None:
            d["boot"] = boot
        if d != once:
            self.kayit.yaz(dict(d))
        self.son = {"disk": disk, "fs_var": fs is not None, "gerilim_var": g is not None, "dusuk": self._dusuk, "hatali": sorted(yeni)}
        return self.son

    def yedeklendi(self):
        """Sahibi yedek aldığını söyledi: sayaçlar buradan yeniden sayar."""
        self.d.update(gerilim=0, yazma=0, yazma_yer=None, fs=0, fs_taban=None, yedek=self.saat())
        self.uyarildi = False
        self.kayit.yaz(dict(self.d))

    def duzey(self):
        """(iyi | izle | yedek, [neden])"""
        s, d, kotu, izle = self.son, self.d, [], []
        if s is None:
            return "iyi", []
        if s["disk"] and s["disk"][2]:
            kotu.append("salt")
        if d["fs"]:
            kotu.append("fs")
        if s["hatali"] or d["yazma"] >= YAZMA_COK:
            kotu.append("yazma")
        elif d["yazma"]:
            izle.append("yazma")
        if s["disk"] and s["disk"][0] < BOS_AZ_MB:
            izle.append("dolu" if s["disk"][0] < BOS_DOLU_MB else "az")
        if s["dusuk"] or d["gerilim"] >= GERILIM_COK:
            izle.append("gerilim")
        return "yedek" if kotu else "izle" if izle else "iyi", kotu + izle

    def adim(self, now, p):
        """Sürüş ekranına bir kez haber: kart bozuluyor olabilir. Yalnız araç dururken."""
        if not self.uyarildi and self.son is not None and abs(p.v) < 0.05 and self.duzey()[0] == "yedek":
            self.uyarildi = True
            p.notice = ("Hafıza kartı sorunlu, yedek al (Bakım → Araç sağlığı)", now)

    def ozet(self):
        d, s = self.d, self.son
        dz, neden = self.duzey()
        t = self.saat()
        gun = None if d["yedek"] is None or t is None else max(0, int((t - d["yedek"]) / 86400))
        return {"hazir": s is not None, "duzey": dz, "neden": neden, "bos": s and s["disk"] and s["disk"][0], "toplam": s and s["disk"] and s["disk"][1],
                "hatali": s["hatali"] if s else [], "fs": d["fs"] if s and s["fs_var"] else None, "gerilim": d["gerilim"] if s and s["gerilim_var"] else None,
                "dusuk": bool(s and s["dusuk"]), "gerilimSon": d["gerilim_son"], "yazma": d["yazma"], "yazmaSon": d["yazma_son"], "yazmaYer": d["yazma_yer"],
                "yedek": d["yedek"], "yedekGun": gun, "yedekEski": gun is None or gun >= YEDEK_GUN}
