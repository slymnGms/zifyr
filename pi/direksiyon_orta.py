# -*- coding: utf-8 -*-
"""Kendi ayarlanan direksiyon: düz giderken jiroskop ve teker hızından küçük orta kaçıklığını yavaşça öğrenir.

Kaçıklık = aracın gerçekten döndüğü açı − servoya giden komut. Sürücü direksiyonu tutarak düz gidiyorsa da doğru çıkar.
Bakımdaki elle orta ayarına (steer_center_us) DOKUNMAZ, onun üstüne ayrı bir pay ekler; elle ayar değişince pay sıfırlanır,
bakım / servis modunda pay hiç uygulanmaz. Varsayılan kapalı; kapatınca araç elle yapılan ayara döner."""
import json
import math
import os
from pathlib import Path

from hareket import Sure

import yerler

TAVAN = 0.10                     # tam direksiyonun payı; config bunu aşamaz (24° direksiyonda 2,4°)
VARSAYILAN = {"acik": False, "en_cok": 0.08, "tau_s": 20.0, "hiz": 0.004, "en_az_mps": 1.0, "en_cok_mps": 6.0, "kol": 0.12,
              "yan_derece": 3.0, "yokus_derece": 6.0, "dosya": "~/.config/zifyr/direksiyon-orta.json"}


def imza(cfg):
    """Elle yapılan servo ayarı: biri değişirse öğrenilen pay geçersizdir."""
    return [cfg.get(k) for k in ("steer_center_us", "steer_range_us", "steer_left_us", "steer_right_us", "steer_invert")]


class Orta:
    def __init__(self, a, cfg, dingil_m, maks_rad):
        self.a, self.cfg, self.L, self.maks = a, cfg, dingil_m, maks_rad
        self.sinir = max(0.0, min(TAVAN, a["en_cok"]))
        self.acik, self.deger, self.uygulanan, self.once = bool(a["acik"]), 0.0, 0.0, None
        self.ogreniyor, self.sinirda = False, False
        self._s = self._k = self._v = self._v2 = 0.0     # süzülmüş servo komutu, kol, teker hızı (hızlı, yavaş)
        self._sure, self._imza, self._yazilan = Sure(), imza(cfg), None

    def adim(self, dt, h, v, s_cikis, s_kol, servis, uygun):
        """h: hareket.Hareket; s_cikis: servoya giden son komut; uygun: sensörler taze, teker hızı gerçek, araç serbest."""
        if imza(self.cfg) != self._imza:
            self._imza, self.deger, self.uygulanan, self.once = imza(self.cfg), 0.0, 0.0, None
        a, k = self.a, min(1.0, dt / 0.12)
        oynak = abs(s_kol - self._k) > 0.03
        self._s += (s_cikis - self._s) * k
        self._k += (s_kol - self._k) * k
        self._v += (v - self._v) * min(1.0, dt / 0.3)    # teker darbeleri basamaklı (± 0,5 m/sn): türev yerine iki ortalamanın farkı
        self._v2 += (v - self._v2) * min(1.0, dt / 0.9)
        duz = (self.acik and uygun and not servis and not oynak and abs(s_kol) < a["kol"] and a["en_az_mps"] < self._v < a["en_cok_mps"]
               and h.sifir_tamam and not h.kesik and not h.m["patinaj"].on and not h.m["savrulma"].on and abs(self._v - self._v2) < 0.35
               and abs(h.yan) < a["yan_derece"] and abs(h.yokus) < a["yokus_derece"] and abs(h.wz) < math.radians(35))
        self.ogreniyor = self._sure(duz, dt, 0.6)
        if self.ogreniyor:
            kacik = math.atan(-h.wz * self.L * (1 + (self._v / 6.0) ** 2) / self._v) / self.maks - self._s
            if abs(kacik) < 0.25:                        # daha büyüğü orta ayarı değil: arıza, eğik zemin ya da itilme
                adim = (-kacik - self.deger) * dt / a["tau_s"]
                self.deger += max(-a["hiz"] * dt, min(a["hiz"] * dt, adim))
                self.deger = max(-self.sinir, min(self.sinir, self.deger))
        self.sinirda = self.sinir > 0 and abs(self.deger) > 0.97 * self.sinir
        if servis:
            self.uygulanan = 0.0
        else:
            q = (self.deger if self.acik else 0.0) - self.uygulanan
            self.uygulanan += max(-0.05 * dt, min(0.05 * dt, q))      # aç / kapa / sıfırla direksiyonu sıçratmasın

    def sifirla(self):
        self.once, self.deger = self.deger, 0.0

    def geri(self):
        if self.once is None:
            return False
        self.deger, self.once = self.once, None
        return True

    # ---- kalıcılık (dosya işi, ayrı iş parçacığında) ----
    def kayit(self):
        """Yazılması gereken içerik ya da None."""
        d = {"acik": self.acik, "deger": round(self.deger, 4), "servo": self._imza}
        y = self._yazilan
        if y and y["acik"] == d["acik"] and y["servo"] == d["servo"] and abs(y["deger"] - d["deger"]) < 0.002 and (d["deger"] or not y["deger"]):
            return None
        return d

    def yaz(self, d):
        yol = Path(yerler.yol(self.a["dosya"]))
        yol.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        gecici = yol.with_suffix(".yeni")
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(d, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(gecici, yol)
        self._yazilan = d

    def oku(self):
        """Bozuk ya da başka servo ayarına ait kayıt yok sayılır."""
        try:
            d = json.loads(Path(yerler.yol(self.a["dosya"])).read_text(encoding="utf-8"))
            q = float(d["deger"])
            if not isinstance(d["acik"], bool) or not math.isfinite(q):
                return
        except (OSError, ValueError, KeyError, TypeError):
            return
        self.acik = d["acik"]
        if d.get("servo") == self._imza:
            self.deger, self._yazilan = max(-self.sinir, min(self.sinir, q)), d
