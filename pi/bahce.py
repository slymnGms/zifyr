# -*- coding: utf-8 -*-
"""Bahçe günlüğü: saksının önündeki işareti görünce hep aynı yerden fotoğraf (../cekimler.md). cekim_bag.py bağlar.

Aracı kişi sürer; burada komut yok. İlk fotoğrafta işaretin araca göre yeri saklanır (referans), sonraki günler araç aynı yere
gelip durunca fotoğraf kendiliğinden çekilir. Her yer için günde bir fotoğraf; aynı gün yeniden çekilirse yenisi kalır.
adim() sürüş döngüsündendir: dosya yok. Disk işleri çağıranın iş parçacığındadır."""
import json
import logging
import math
import os
import re
import shutil
import threading
import time
from pathlib import Path

import foto

log = logging.getLogger("zifyr")
NOLAR = range(31, 43)                                        # basılı işaretler: isaretler/bahce-31 … 42 (kenarı 8 cm)
DUR_S, ILK_DUR_S = 0.8, 3.0                                  # araç bu kadar kıpırdamadan dursun; ilk fotoğraf yeri belirler, uğrarken çekilmesin
TAZE_S = 0.6
ILK = (0.25, 1.5)                                            # ilk fotoğrafta işaret burundan bu aralıkta olsun (m)
PAY_X, PAY_Y, PAY_ACI = 0.07, 0.05, 8.0                      # "aynı yer": ileri, yan (m) ve yüzün açısı (°)
AD_RE = re.compile(r"^(\d{2})-(\d{8})\.jpg$")
KOTA_MB, BOS_MB = 400, 1000


def yuz_acisi(b):
    """İşaretin yüzü araca göre ne kadar dönük (°): 0 tam karşıdan."""
    return math.degrees(math.atan2(b["n"][1], -b["n"][0]))


def yonlendir(ref, b):
    """Dönüş: (hazır mı, ekrandaki tarif). ref None: ilk fotoğraf."""
    if b.get("kenarda"):
        return False, "İşaret kenarda kalıyor, ortala"
    if ref is None:
        if b["x"] < ILK[0]:
            return False, "Çok yakın, biraz geri git"
        if b["x"] > ILK[1]:
            return False, "Biraz yaklaş"
        return True, "Beğendiğin yerde 3 saniye dur"
    dx, dy, da = b["x"] - ref["x"], b["y"] - ref["y"], yuz_acisi(b) - ref["aci"]
    if abs(dy) > PAY_Y or abs(da) > PAY_ACI:                 # yanal kayma ancak geri çekilip yeniden yanaşınca düzelir
        yon = dy if abs(dy) > PAY_Y else da                  # artı: işaret ölçüdekinden sağda ya da yüzü sağa dönük, araç solda kalmış
        return False, "Geri çekil, biraz daha sağdan yanaş" if yon > 0 else "Geri çekil, biraz daha soldan yanaş"
    if abs(dx) > PAY_X:
        return False, f"{round(dx * 100)} cm ileri git" if dx > 0 else f"{round(-dx * 100)} cm geri gel"
    return True, "Tam yerinde, dur"


class Depo:
    """klasor/gunluk.json + 31-20261225.jpg …; kota dolunca ilk ve son fotoğraf kalır, aradan zamanı en sık olan silinir."""

    def __init__(self, klasor, kota_mb=KOTA_MB, bos_mb=BOS_MB):
        self.yer, self.kota, self.bos = Path(klasor), kota_mb * 1e6, bos_mb * 1e6
        self.kilit, self.d, self.cop = threading.RLock(), {}, None

    def ac(self):
        with self.kilit:
            self.yer.mkdir(parents=True, exist_ok=True)
            try:
                d = json.loads((self.yer / "gunluk.json").read_text())
            except (OSError, ValueError):
                d = {}
            self.d = {}
            for f in sorted(self.yer.glob("*.jpg")):         # gerçek olan dosyalardır; json bozulsa da fotoğraflar listede kalır
                if m := AD_RE.match(f.name):
                    q = d.get(m[1]) if isinstance(d.get(m[1]), dict) else {}
                    r = q.get("ref")
                    y = self.d.setdefault(m[1], {"ad": str(q.get("ad") or "")[:24], "ref": r if isinstance(r, dict) and all(isinstance(r.get(k), (int, float)) for k in ("x", "y", "aci")) else None, "foto": {}})
                    y["foto"][m[2]] = f.stat().st_size
            for f in self.yer.glob("*.yeni"):
                f.unlink()
            self._cop_bosalt()

    def _yaz(self):
        g = self.yer / "gunluk.json.yeni"
        g.write_text(json.dumps({n: {"ad": y["ad"], "ref": y["ref"]} for n, y in self.d.items()}, ensure_ascii=False))
        os.replace(g, self.yer / "gunluk.json")

    def boy(self):
        return sum(sum(y["foto"].values()) for y in self.d.values())

    def yer_ac(self, gerek):
        """Dönüş: yer var mı?"""
        while self.boy() + gerek > self.kota or shutil.disk_usage(self.yer).free < self.bos + gerek:
            aday = []
            for n, y in self.d.items():
                g = sorted(y["foto"])
                t = [time.mktime(time.strptime(x, "%Y%m%d")) for x in g]
                aday += [(t[i + 1] - t[i - 1], n, g[i]) for i in range(1, len(g) - 1)]
            if not aday:
                return False
            _, n, g = min(aday)
            (self.yer / f"{n}-{g}.jpg").unlink()
            del self.d[n]["foto"][g]
        return True

    def ekle(self, no, gun, jpeg, ref):
        with self.kilit:
            self.yer.mkdir(parents=True, exist_ok=True)
            if not self.yer_ac(len(jpeg)):
                raise OSError("Aracın diskinde yer kalmadı")
            f = self.yer / f"{no}-{gun}.jpg"
            g = f.with_suffix(".yeni")
            with open(g, "wb") as d:
                d.write(jpeg)
                d.flush()
                os.fsync(d.fileno())
            os.replace(g, f)
            y = self.d.setdefault(str(no), {"ad": "", "ref": None, "foto": {}})
            y["foto"][gun] = len(jpeg)
            if y["ref"] is None:
                y["ref"] = ref
            self._yaz()

    def adla(self, no, ad):
        with self.kilit:
            if no not in self.d:
                return False
            self.d[no]["ad"] = " ".join(ad.split())[:24]
            self._yaz()
            return True

    def sil(self, no, gun=None):
        """Tek fotoğrafı ya da yerin bütün günlüğünü çöpe taşır; son silme geri alınabilir."""
        with self.kilit:
            y = self.d.get(no)
            if not y or gun and gun not in y["foto"]:
                return False
            self._cop_bosalt()
            (self.yer / ".cop").mkdir(exist_ok=True)
            hep = [gun] if gun else list(y["foto"])
            self.cop = (no, {"ad": y["ad"], "ref": y["ref"]}, {g: y["foto"].pop(g) for g in hep})
            for g in hep:
                os.replace(self.yer / f"{no}-{g}.jpg", self.yer / ".cop" / f"{no}-{g}.jpg")
            if not y["foto"]:
                del self.d[no]
            self._yaz()
            return True

    def geri(self):
        with self.kilit:
            if not self.cop:
                return False
            no, y, fotolar = self.cop
            h = self.d.setdefault(no, {**y, "foto": {}})
            for g, b in fotolar.items():
                if g not in h["foto"]:                       # bu arada aynı gün yeniden çekildiyse yenisi kalır
                    os.replace(self.yer / ".cop" / f"{no}-{g}.jpg", self.yer / f"{no}-{g}.jpg")
                    h["foto"][g] = b
            self.cop = None
            self._yaz()
            return True

    def _cop_bosalt(self):
        for f in (self.yer / ".cop").glob("*.jpg"):
            f.unlink()
        self.cop = None

    def liste(self):
        with self.kilit:
            return [{"no": n, "ad": y["ad"], "foto": sorted(y["foto"])} for n, y in sorted(self.d.items())]

    def yol(self, no, gun):
        f = self.yer / f"{no}-{gun}.jpg"
        return f if AD_RE.match(f.name) and f.is_file() else None


class Gunluk:
    def __init__(self, depo, isci, cam=None, saat=time.time):
        self.depo, self.isci, self.cam, self.saat = depo, isci, cam, saat
        self.acik = self.zorla = False
        self.no = self.tarif = None
        self.dur_t = self.cekiliyor = None
        self.n = 0                                           # bu açılışta çekilen

    def bugun(self):
        return time.strftime("%Y%m%d", time.localtime(self.saat()))

    def ac(self, now):
        self.acik, self.zorla, self.no, self.tarif, self.dur_t, self.n = True, False, None, None, now, 0

    def kapat(self):
        self.acik = False

    def yine_de(self):
        """Tarif tutmasa da şimdi çek (yer değişmiş olabilir): yeni yer bundan sonra ölçü olur."""
        if not self.acik or self.no is None:
            return "Önce işareti kameraya göster"
        self.zorla = True

    def adim(self, now, p, son):
        """son: IsaretMerkezi.son = (kare zamanı, işaretler)."""
        if not self.acik:
            return
        if not p.power.drive_ok:
            return self.kapat()
        if abs(p.v) > 0.02 or abs(p.out_t) > 0.02:
            self.dur_t = now
        t, bul = son
        q = [b for b in bul if b["no"] in NOLAR] if now - t < TAZE_S else []
        if not q:
            self.no = self.tarif = None
            self.zorla = False
            return
        b = min(q, key=lambda b: b["x"])
        no = str(b["no"])
        if no != self.no:
            self.no, self.zorla = no, False
        if self.cekiliyor:
            self.tarif = "Fotoğraf çekiliyor"
            return
        y = self.depo.d.get(no)
        if y and self.bugun() in y["foto"] and not self.zorla:
            self.tarif = "Bugünkü fotoğraf hazır, sıradakine geç"
            return
        ref = y["ref"] if y else None
        hazir, self.tarif = yonlendir(ref, b)
        if (hazir or self.zorla) and now - self.dur_t >= (DUR_S if ref or self.zorla else ILK_DUR_S):
            yeni = {"x": b["x"], "y": b["y"], "aci": round(yuz_acisi(b), 1)}
            self.cekiliyor = no
            self.isci.ver(self._cek, no, self.bugun(), yeni, self.zorla and ref is not None)
            self.zorla = False

    # iş parçacığı
    def _cek(self, no, gun, ref, degis):
        try:
            j = self.cam.foto() if hasattr(self.cam, "foto") else self.cam.frame
            if not j:
                raise OSError("Kameradan görüntü gelmiyor")
            try:
                j = foto.temizle(j)[0]
            except ValueError as exc:
                raise OSError("Kare bozuk geldi, yeniden dene") from exc
            if getattr(self.cam, "gizli", False):            # çekerken perde indi
                raise OSError("Gizlilik açık, kameralar kapalı")
            if degis and no in self.depo.d:
                self.depo.d[no]["ref"] = None
            self.depo.ekle(no, gun, j, ref)
            self.n += 1
            self.isci.soyle("Bahçe fotoğrafı çekildi")
        except OSError as exc:
            log.warning("bahçe: %s", exc)
            self.acik = False                                # her adımda yeniden denemesin
            self.isci.soyle(str(exc) if exc.errno is None else "Fotoğraf diske yazılamadı")
        finally:
            self.cekiliyor = None

    def ozet(self):
        y = self.depo.d.get(self.no) if self.no else None
        return {"acik": self.acik, "no": self.no, "ad": y["ad"] if y else "", "tarif": self.tarif, "n": self.n, "yeni": bool(self.no) and not y}
