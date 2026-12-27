# -*- coding: utf-8 -*-
"""Zifyr kullanım sayacı: toplam ve yolculuk yolu, sürüş süresi, açılış sayısı, pil çevrimi. Belge: bakim.md.

Kurallar:
  * Yol yalnız teker sensöründen sayılır; gazdan tahmin edilen hızla km yazılmaz. Sensör yokken sürülen süre ayrıca tutulur
    (toplam o zaman "en az" okunur).
  * Pil çevrimi = harcanan mAh / pil kapasitesi. Akım ölçülmüyorsa çevrim de ölçülmez.
  * SD kart: sürerken en çok dakikada bir, durunca bir kez yazılır. Elektrik aniden kesilirse en çok son dakika kaybolur."""
import logging
import math
import time
from pathlib import Path

from kalici import Kalici

log = logging.getLogger("zifyr")
SAAT_MIN = 1_796_083_200                 # 1 Aralık 2026: bundan eski saat "ayarlanmamış" demektir (Pi'nin saat pili yok)
YAZ_SN, DUR_SN = 60.0, 3.0               # sürerken yazma aralığı; durunca yazmadan önceki bekleme
GAZ_ESIK, SUPHE_SN = 0.1, 3.0            # bu kadar gaz bu kadar sürdü ve teker darbesi yok: sensör şüpheli
SAYILAR = ("yol_m", "surus_sn", "acilis", "mah", "eksik_sn")


class Saat:
    """Duvar saati. Araçta internet olmayabilir: bakım ekranı açılınca telefonun saatiyle düzeltilir (yalnız bellekte)."""

    def __init__(self, saat=time.time):
        self.saat, self.fark, self.en_son = saat, 0.0, SAAT_MIN

    def telefon(self, epoch):
        if isinstance(epoch, (int, float)) and not isinstance(epoch, bool) and SAAT_MIN <= epoch < SAAT_MIN + 40 * 365 * 86400:
            if abs(epoch - self.saat() - self.fark) > 120:
                self.fark = epoch - self.saat()

    def simdi(self):
        """Epoch (sn) ya da None: saat ayarlanmamış ya da son kayıttan geride."""
        t = self.saat() + self.fark
        return t if t >= self.en_son - 86400 else None


def _denetle(d):
    for k in SAYILAR:
        if isinstance(d[k], bool) or not isinstance(d[k], (int, float)) or not math.isfinite(d[k]) or d[k] < 0:
            raise ValueError(k)
    for k in ("yolculuk", "onceki"):
        if d[k] is not None:
            {"m": float(d[k]["m"]), "sn": float(d[k]["sn"])}
    for k in ("ilk_saat", "son_saat"):
        if d[k] is not None:
            float(d[k])
    return d


def _acilis_kimligi():
    """Pi'nin bu açılışa verdiği kimlik: sunucu yeniden başlayınca açılış sayısı artmasın."""
    try:
        return Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    except OSError:
        return None


class Kullanim:
    def __init__(self, dizin, kapasite_mah, saat=None, acilis_kimligi=_acilis_kimligi):
        self.kap, self.saat = max(1.0, float(kapasite_mah)), saat or Saat()
        self.kayit = Kalici(dizin, "kullanim", _denetle)
        self.d = self.kayit.veri or {**{k: 0 for k in SAYILAR}, "yolculuk": None, "onceki": None, "ilk_saat": None,
                                     "son_saat": None, "boot": None}
        self.saat.en_son = max(self.saat.en_son, self.d["son_saat"] or 0)
        self.say = True                                      # False: donanım açılamadı, benzetim yolu gerçek sayaca yazılmaz
        self._odo = self._mah = self._t = None
        self._gazda = 0.0                                    # son darbeden beri gazlı geçen süre
        self.darbe = False                                   # bu açılışta teker darbesi görüldü mü
        self.veri_var = self.akim_var = False
        self._guc = None
        self._yazilan, self._yaz_at, self._dur_at = dict(self.d), None, None
        kim = acilis_kimligi()
        if kim is None or kim != self.d.get("boot"):
            self.d["acilis"] += 1
            self.d["boot"] = kim
        self._yolculuk_baslat()

    def _yolculuk_baslat(self):
        y = self.d["yolculuk"]
        if y and y["sn"] >= 1:
            self.d["onceki"] = y
        self.d["yolculuk"] = {"m": 0.0, "sn": 0.0}

    # ---- sayma (10 Hz, sürüş çevriminin dışında) ----
    def tik(self, p, now):
        dt = 0.0 if self._t is None else max(0.0, min(1.0, now - self._t))
        self._t = now
        if not self.say:
            return
        d, y = self.d, self.d["yolculuk"]
        if self._guc == "off" and p.power.state != "off":    # START: yeni yolculuk
            self._yolculuk_baslat()
            y = d["yolculuk"]
        self._guc = p.power.state

        gaz = p.out_t > GAZ_ESIK or (p.out_t < -GAZ_ESIK and not p.esc_fwd)
        esp = p.esp
        odo = esp.d.get("odo") if esp is not None and esp.fresh else None
        self.veri_var = isinstance(odo, (int, float)) and not isinstance(odo, bool) and math.isfinite(odo)
        yol = 0.0
        if self.veri_var:
            if self._odo is not None:
                yol = odo - self._odo
                en_cok = 2.0 * p.cfg["geometry"]["v_full_mps"] * max(dt, 0.1) + 0.5
                if yol < 0 or yol > en_cok:                  # kart yeniden başladı ya da bozuk okuma: yol sayılmaz
                    yol = 0.0
            self._odo = odo
        else:
            self._odo = None
        if yol > 0:
            self.darbe, self._gazda = True, 0.0
            d["yol_m"] += yol
            y["m"] += yol
        elif gaz:
            self._gazda += dt

        suruyor = abs(p.v) > 0.05 or gaz
        if suruyor:
            d["surus_sn"] += dt
            y["sn"] += dt
            if self.teker() in ("yok", "supheli"):
                d["eksik_sn"] += dt

        b = p.battery
        self.akim_var = b.a is not None
        if self.akim_var:
            if self._mah is not None and b.mah > self._mah:
                d["mah"] += b.mah - self._mah
            self._mah = b.mah
        simdi = self.saat.simdi()
        if simdi is not None:
            d["ilk_saat"] = d["ilk_saat"] or simdi
        self._belki_yaz(now, suruyor, simdi)

    def _belki_yaz(self, now, suruyor, simdi):
        e = self._yazilan
        degisti = (self.d["acilis"] != e["acilis"] or self.d["yol_m"] - e["yol_m"] >= 1 or self.d["surus_sn"] - e["surus_sn"] >= 1
                   or self.d["mah"] - e["mah"] >= self.kap / 100 or (self.d["ilk_saat"] is not None and e["ilk_saat"] is None))
        self._dur_at = None if suruyor else self._dur_at or now
        if not degisti:
            return
        durdu = self._dur_at is not None and now - self._dur_at >= DUR_SN
        if self._yaz_at is None or now - self._yaz_at >= YAZ_SN or (durdu and now - self._yaz_at >= 10):
            self.yaz(now, simdi)

    def yaz(self, now=None, simdi=None):
        simdi = simdi if simdi is not None else self.saat.simdi()
        if simdi is not None:
            self.d["son_saat"] = simdi
        self._yaz_at, self._yazilan = now if now is not None else self._t, dict(self.d)
        self.kayit.yaz({**self.d, **{k: round(self.d[k], 2) for k in SAYILAR}})

    def kapat(self):
        if self.say:
            self.yaz()
        return self.kayit.kapat()

    # ---- okuma ----
    def teker(self):
        """yok (veri gelmiyor) | supheli (gaz var, darbe yok) | bekliyor (araç daha kıpırdamadı, sınanamaz) | olcuyor"""
        if not self.veri_var:
            return "yok"
        if self._gazda >= SUPHE_SN:
            return "supheli"
        return "olcuyor" if self.darbe else "bekliyor"

    def ham(self):
        """Bakım kayıtlarının taban aldığı sayılar."""
        return {"km": self.d["yol_m"] / 1000, "saat": self.d["surus_sn"] / 3600, "cevrim": self.d["mah"] / self.kap}

    def olculen(self):
        """Şu an ya da daha önce ölçülmüş birimler."""
        return {"km": self.teker() in ("olcuyor", "bekliyor") or self.d["yol_m"] > 0, "saat": True, "cevrim": self.akim_var or self.d["mah"] > 0}

    def ozet(self):
        h, var_, t, y = self.ham(), self.olculen(), self.teker(), self.d["yolculuk"]
        notu = {"yok": "Teker sensöründen veri yok, yol sayılmıyor", "supheli": "Gaz var ama teker darbesi yok, yol sayılmıyor",
                "bekliyor": "Teker sensörü araç yürüyünce sınanır", "olcuyor": ""}[t]
        if not self.say:
            notu = "Donanım açılamadı, sayaç durdu"
        elif self.d["eksik_sn"] >= 60 and var_["km"]:
            notu = f"En az: {round(self.d['eksik_sn'] / 60)} dk sensörsüz sürüldü" + (". " + notu if notu else "")
        o = self.d["onceki"]
        return {"km": round(h["km"], 2) if var_["km"] else None, "kmNot": notu, "teker": t,
                "yolKm": round(y["m"] / 1000, 2) if t in ("olcuyor", "bekliyor") or y["m"] > 0 else None, "yolSn": round(y["sn"]),
                "onceki": o and {"km": round(o["m"] / 1000, 2) if o["m"] > 0 else None, "sn": round(o["sn"])},
                "saat": round(h["saat"], 2), "acilis": self.d["acilis"], "cevrim": round(h["cevrim"], 1) if var_["cevrim"] else None,
                "kayit": self.kayit.durum, "yazHata": self.kayit.hata is not None}
