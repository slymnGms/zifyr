# -*- coding: utf-8 -*-
"""Zifyr sürüş özeti: START'tan Kapat'a kadar yol, süre, en yüksek hız, harcanan pil ve olaylar. Belge: kayit-tekrar.md.

Yalnız bellekte sayar, dosyaya ve araca dokunmaz. Yol ve süre kullanım sayacından (kullanim.py) okunur: iki ekranda iki ayrı yol yazmasın.
Ölçülmeyen değer None'dur, tahmin edilen hız ayrıca işaretlenir."""
import collections
import logging
import math
import secrets

from kara_kutu import TURLER

log = logging.getLogger("zifyr")
HIZ_ORNEK = 10                           # en yüksek hız: 50 Hz'te 0,2 sn boyunca korunan hız (tek hatalı darbe rekor olmasın)
EN_COK_OLAY = 12


class SurusOzet:
    def __init__(self):
        self.kok, self.n = secrets.token_hex(3), 0
        self._guc, self._hata = None, False
        self._yeni(None)

    def _yeni(self, now):
        self.n += 1
        self.t0, self.hiz, self.tahmin = now, 0.0, False
        self._son = collections.deque(maxlen=HIZ_ORNEK)
        self._mah = self._pct0 = self._pct = None
        self.mah, self.akim_var, self.sarj = 0.0, False, False
        self.olaylar, self.olay_n = [], 0
        self.donusler = [0, 0]                               # gerçek sürüş kipi: [sinyal verilen, hepsi]

    def olay(self, t, e):
        """Kara kutunun her olayı (KaraKutu.dinle)."""
        self.olay_n += 1
        self.olaylar = (self.olaylar + [{"t": round(t, 2), "sn": round(max(0.0, t - (self.t0 if self.t0 is not None else t))), "ad": e["ad"],
                                         "metin": e.get("metin"), "kod": e.get("kod")}])[-EN_COK_OLAY:]

    def donus(self, sinyalli):
        """Gerçek sürüş kipinde her dönüşte bir kez (konfor.Konfor._sinyal)."""
        self.donusler[0] += bool(sinyalli)
        self.donusler[1] += 1

    def yoldan(self, o):
        """Kara kutu kapalıyken olay yolu (olaylar.py)."""
        if o["ad"] in ("carpma", "devrilme") and o["evre"] != "bitti":
            self.olay(o["t"], {"ad": TURLER[o["ad"]]})

    def adim(self, now, p):
        """Sürüş döngüsünde, her turda. Hatası sürüşü durdurmaz."""
        try:
            self._adim(now, p)
        except Exception:
            if not self._hata:
                self._hata = True
                log.exception("Sürüş özeti: ölçüm alınamadı")

    def _adim(self, now, p):
        st = p.power.state
        if self.t0 is None:
            self.t0 = now
        elif self._guc == "off" and st != "off":             # START: yeni sürüş (kullanım sayacıyla aynı kural)
            self._yeni(now)
        self._guc = st
        v = abs(p.v)
        self._son.append(v if math.isfinite(v) else 0.0)
        if len(self._son) == HIZ_ORNEK and min(self._son) > self.hiz:
            self.hiz, self.tahmin = min(self._son), p.speed_src == "model"
        b = p.battery
        if b.a is not None:
            if self._mah is not None and b.mah > self._mah:
                self.mah += b.mah - self._mah
            self._mah, self.akim_var = b.mah, True
        if b.pct is not None:
            self._pct0, self._pct = b.pct if self._pct0 is None else self._pct0, b.pct
        if p.charge and p.charge.get("plugged"):
            self.sarj = True

    def ozet(self, p):
        """Telemetriye giden kısım."""
        k = p.bakim.kullanim if getattr(p, "bakim", None) else None
        y = k.ozet() if k else {}
        if self.akim_var:                                    # akım ölçülüyorsa mAh'ten: gerilimden okunan yüzde kısa sürüşte oynar
            yuzde = 100 * self.mah / p.cfg["battery_mah"]
        elif self._pct0 is not None and not self.sarj:
            yuzde = max(0, self._pct0 - self._pct)
        else:
            yuzde = None
        return {"no": f"{self.kok}-{self.n}", "km": k.d["yolculuk"]["m"] / 1000 if k and y["yolKm"] is not None else None, "sn": y.get("yolSn"),
                "hiz": round(self.hiz, 2), "tahmin": self.tahmin, "yuzde": None if yuzde is None else round(yuzde, 1),
                "mah": round(self.mah) if self.akim_var else None, "olay": self.olaylar, "olaySayi": self.olay_n,
                "donus": self.donusler if self.donusler[1] else None}


def kur(pilot, olaylar):
    """pilot.surus'u takar. Kara kutu varsa olaylar ondan, yoksa doğrudan olay yolundan gelir."""
    s = pilot.surus = SurusOzet()
    if pilot.kayit:
        pilot.kayit.kutu.dinle = s.olay
    else:
        olaylar.abone(s.yoldan)
    return s
