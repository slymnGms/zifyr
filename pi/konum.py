# -*- coding: utf-8 -*-
"""Zifyr konum: GPS + jiroskop + teker hızı → düzgün iz, belirsizlik yarıçapı; başlangıca yön, sürüş sınırı, sürüş geçmişi.

Çerçeve: ilk GPS konumuna göre metre, x doğu, y kuzey; psi matematik açısı (0 doğu, + sola). Bağımlılık yok (numpy gerekmez).
Konum yalnız Pi'de kalır: hiçbir işlev ağa bir şey yollamaz."""
import json
import math
import os
import re
import time
from pathlib import Path

import yerler

VARSAYILAN = {
    # sigma_m: HDOP 1'de tek yönde GPS hatası (açık alan); taban_m: süzgeç ne derse desin yarıçapın HDOP 1'de inemeyeceği yer,
    # çünkü GPS hatası dakikalarca aynı yöne kayar, ortalama almakla düşmez (kayan hata 1,5 m/eksen varsayımı × 2,45 ≈ 3,7 m)
    "gps": {"sigma_m": 2.0, "taban_m": 4.0, "en_az_uydu": 5, "en_cok_hdop": 4.0, "iyi_m": 8.0, "kayip_m": 20.0},
    "sinir": {"acik": False, "yaricap_m": 50, "secenekler": [25, 50, 100], "uyari_oran": 0.8, "geri_m": 3.0, "sure_s": 1.0, "inis_s": 1.5},
    "gecmis": {"klasor": "~/.config/zifyr/surusler", "tut": 30, "ara_m": 1.0, "bitir_s": 120, "en_az_m": 10},
    "harita": "harita/alan.geojson",
}
R_DUNYA = 6371008.8


class Duzlem:
    """Enlem / boylam ↔ yerel metre. Birkaç km içinde hata santimetre düzeyinde."""

    def __init__(self, lat, lon):
        self.lat, self.lon, self.c = lat, lon, math.cos(math.radians(lat))

    def m(self, lat, lon):
        return math.radians(lon - self.lon) * R_DUNYA * self.c, math.radians(lat - self.lat) * R_DUNYA

    def derece(self, x, y):
        return self.lat + math.degrees(y / R_DUNYA), self.lon + math.degrees(x / (R_DUNYA * self.c))


def _aci(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


class Kestirim:
    """Genişletilmiş Kalman süzgeci, durum [x, y, psi]. Tahmin: teker hızı + jiroskop. Düzeltme: GPS konumu ve (hız > 1 m/sn) rotası.
    Yön ilk GPS rotasına kadar bilinmez: o zamana kadar konum GPS ortalamasıdır."""

    def __init__(self, a):
        self.a = a
        self.duz = None
        self.x = self.y = self.psi = 0.0
        self.yon = False
        self.P = [[0.0] * 3 for _ in range(3)]
        self.ret = 0                                     # üst üste reddedilen GPS sayısı
        self.gps_t = None
        self.zayif, self.h = True, 1.0
        self._duran = 0

    @property
    def yaricap(self):
        """Gerçek konumun yaklaşık %95 olasılıkla içinde olduğu daire (m)."""
        if self.duz is None:
            return None
        s2 = (self.P[0][0] + self.P[1][1]) / 2
        return math.sqrt(6.0 * s2 + (self.a["taban_m"] * self.h) ** 2)

    @property
    def durum(self):
        """yok: hiç konum alınmadı · iyi: nokta gösterilir · zayif: yalnız daire · kayip: konum söylenmez"""
        r = self.yaricap
        if r is None:
            return "yok"
        return "kayip" if r > self.a["kayip_m"] else "zayif" if self.zayif or r > self.a["iyi_m"] else "iyi"

    def tahmin(self, dt, v, dpsi, kayma=False):
        """v: gövde hızı (m/sn, geri −); dpsi: bu aralıktaki dönüş (rad)."""
        if self.duz is None:
            return
        d, P = v * dt, self.P
        if not self.yon:                                 # nereye gittiği bilinmiyor: daire yol kadar büyür
            for i in (0, 1):
                P[i][i] += 2 * abs(d) * math.sqrt(max(P[i][i], 0.01)) + d * d
            return
        o = self.psi + dpsi / 2
        self.x, self.y, self.psi = self.x + d * math.cos(o), self.y + d * math.sin(o), _aci(self.psi + dpsi)
        a, b = -d * math.sin(o), d * math.cos(o)         # F = I + [a, b] psi sütununda
        p02, p12, p22 = P[0][2], P[1][2], P[2][2]
        P[0][0] += 2 * a * p02 + a * a * p22
        P[1][1] += 2 * b * p12 + b * b * p22
        P[0][1] += a * p12 + b * p02 + a * b * p22
        P[1][0] = P[0][1]
        P[0][2] = P[2][0] = p02 + a * p22
        P[1][2] = P[2][1] = p12 + b * p22
        q = (0.5 if kayma else 0.1) ** 2 * abs(d)        # teker çapı, kayma: yol başına
        P[0][0] += q
        P[1][1] += q
        P[2][2] += (0.01 ** 2) * dt + (0.05 * dpsi) ** 2 * (4 if kayma else 1)

    def _duzelt(self, H, y, R):
        """Tek ölçümlü (skaler) düzeltme; H satır vektörü."""
        P = self.P
        PH = [sum(P[i][j] * H[j] for j in range(3)) for i in range(3)]
        S = sum(H[i] * PH[i] for i in range(3)) + R
        K = [p / S for p in PH]
        self.x, self.y, self.psi = self.x + K[0] * y, self.y + K[1] * y, _aci(self.psi + K[2] * y)
        self.P = [[P[i][j] - K[i] * PH[j] for j in range(3)] for i in range(3)]

    def gps(self, now, lat, lon, sats, hdop, hiz=None, rota=None, v=0.0):
        """Yeni bir GPS konumu. rota: derece (0 kuzey, saat yönü). Dönüş: kullanıldı mı."""
        a = self.a
        self.gps_t = now
        h = hdop if hdop else 2.0
        self.zayif = (sats or 0) < a["en_az_uydu"] or h > a["en_cok_hdop"]
        h = max(0.8, h)
        sg = a["sigma_m"] * h * (3.0 if self.zayif else 1.0)
        if self.duz is None:
            self.duz, self.h = Duzlem(lat, lon), h
            self.P = [[sg * sg, 0, 0], [0, sg * sg, 0], [0, 0, 0]]
            return True
        zx, zy = self.duz.m(lat, lon)
        # Dururken GPS gezinir, araç gezinmez: ilk 10 ölçümden sonra ağırlığı düşür
        self._duran = self._duran + 1 if abs(v) < 0.05 else 0
        R = sg * sg * (25.0 if self._duran > 10 else 1.0)
        dx, dy = zx - self.x, zy - self.y
        S = (self.P[0][0] + self.P[1][1]) / 2 + R
        if (dx * dx + dy * dy) / S > 13.8:               # 2 serbestlikte binde 1: bina yansıması, sıçrama
            self.ret += 1
            if self.ret < 5:
                return False
            self.P = [[4 * S, 0, 0], [0, 4 * S, 0], [0, 0, self.P[2][2] + 0.5]]     # ısrar ediyor: yanılan biziz
        self.ret = 0
        # Kayan hata konuma ancak süzgecin o ölçüme verdiği ağırlık kadar girer: uydu bozulunca daire sıçramaz, büyür
        self.h += (h - self.h) * self.P[0][0] / (self.P[0][0] + R)
        self._duzelt((1, 0, 0), zx - self.x, R)
        self._duzelt((0, 1, 0), zy - self.y, R)
        if rota is not None and hiz and hiz > 1.0 and v > 0.8 and not self.zayif:
            olc, s = math.radians(90 - rota), 0.05 + 0.4 / hiz
            if not self.yon:
                self.psi, self.yon = _aci(olc), True
                P = self.P
                P[2] = [0.0, 0.0, s * s]
                P[0][2] = P[1][2] = 0.0
            else:
                e = _aci(olc - self.psi)
                if abs(e) < 4 * math.sqrt(self.P[2][2] + s * s) or self.P[2][2] > 1:
                    self._duzelt((0, 0, 1), e, s * s)
                else:
                    self.P[2][2] += 0.02                 # uyuşmuyor: yöne güveni azalt, birkaç ölçümde kabul edilir
        return True

    def sessiz(self, now):
        """GPS 3 sn'dir yeni konum vermiyorsa nokta kesin sayılmaz."""
        if self.gps_t is not None and now - self.gps_t > 3.0:
            self.zayif = True


# --- Başlangıca yön -----------------------------------------------------------
YONLER = ("doğu", "kuzeydoğu", "kuzey", "kuzeybatı", "batı", "güneybatı", "güney", "güneydoğu")


def eve_yon(k, ev):
    """Başlangıca uzaklık ve yön; araç kendi gitmez. ev: (x, y, yarıçap) m.
    ok: aracın burnuna göre derece (+ sağ), yön bilinmiyorsa None. yakin: uzaklık belirsizlikten küçük, yön söylemek anlamsız."""
    if ev is None or k.durum in ("yok", "kayip"):
        return None
    dx, dy = ev[0] - k.x, ev[1] - k.y
    m, u = math.hypot(dx, dy), math.hypot(k.yaricap, ev[2])
    yon = math.atan2(dy, dx)
    yakin = m <= u
    return {"m": round(m), "hata": round(u), "yakin": yakin, "pusula": None if yakin else YONLER[round(yon / (math.pi / 4)) % 8],
            "ok": round(math.degrees(_aci(k.psi - yon))) if k.yon and k.P[2][2] < 0.12 and not yakin else None}


# --- Sürüş sınırı ---------------------------------------------------------------
class Sinir:
    """Başlangıç çevresinde daire. Önce uyarır (uyari_oran), dışarı çıkınca gaz tavanını Garaj sınırına yumuşakça indirir.
    Durdurmaz: araç geri dönebilmeli. Konum "iyi" değilken karar vermez. Güvenlik duvarı DEĞİLDİR (GPS metrelerce şaşar)."""

    def __init__(self, a, yayinla):
        self.a, self.yayinla = a, yayinla
        self.acik, self.r = bool(a["acik"]), float(a["yaricap_m"])
        self.hal, self._t, self.k = "kapali", 0.0, 0.0   # k: 0 serbest … 1 tam yavaşlatma

    def adim(self, dt, uzaklik, durum):
        a = self.a
        if not self.acik:
            self.hal, self._t = "kapali", 0.0
        elif uzaklik is None or durum != "iyi":
            self.hal = self.hal if self.hal == "disari" else "bilinmiyor"     # dışarıdayken uydu kaybı sınırı kaldırmaz
            self._t = 0.0
        else:
            hedef = ("disari" if uzaklik > self.r or (self.hal == "disari" and uzaklik > self.r - a["geri_m"])
                     else "yakin" if uzaklik > a["uyari_oran"] * self.r - (a["geri_m"] if self.hal == "yakin" else 0) else "icinde")
            self._t = self._t + dt if hedef != self.hal else 0.0
            if self._t >= a["sure_s"]:
                once, self.hal, self._t = self.hal, hedef, 0.0
                if hedef == "disari":
                    self.yayinla("sinir_asildi", 1.0, evre="basladi", uzaklik_m=round(uzaklik))
                elif once == "disari":
                    self.yayinla("sinir_asildi", 0.0, evre="bitti", uzaklik_m=round(uzaklik))
                elif hedef == "yakin":
                    self.yayinla("sinir_uyari", uzaklik / self.r, uzaklik_m=round(uzaklik))
        yon = 1 if self.hal == "disari" else -1
        self.k = max(0.0, min(1.0, self.k + yon * dt / a["inis_s"]))

    def gaz(self, out, tavan, fren_mi):
        """tavan: Garaj sınırı. Fren (ileri viteste eksi sinyal) kısılmaz."""
        if self.k <= 0 or (out < 0 and fren_mi):
            return out
        ust = tavan + (1 - self.k) * (1 - tavan)
        return max(-ust, min(ust, out))


# --- Sürüş geçmişi --------------------------------------------------------------
class Gecmis:
    """Her sürüş bir json (yalnız Pi'de, 0600). Dosya işleri ayrı iş parçacığında çağrılmalı: yaz(), liste(), oku(), sil()."""
    KIMLIK = re.compile(r"^\d{8}-\d{6}(-\d+)?$")

    def __init__(self, a):
        self.a, self.kl = a, Path(yerler.yol(a["klasor"]))
        self.s = None

    def adim(self, now, v, k, g):
        """Dönüş: yazılacak bitmiş sürüş ya da None. g: anlık toplam yatay ivme (g)."""
        s, av = self.s, abs(v)
        if s is None:
            if av < 0.3:
                return None
            s = self.s = {"kimlik": time.strftime("%Y%m%d-%H%M%S"), "basla": time.time(), "yol": 0.0, "hiz": 0.0, "g": 0.0,
                          "olay": {}, "iz": [], "_t0": now, "_son": now, "_t": now, "_xy": None}
        dt, s["_t"] = max(0.0, min(0.2, now - s["_t"])), now
        s["yol"] += av * dt
        s["hiz"], s["g"] = max(s["hiz"], av), max(s["g"], g)
        if av > 0.1:
            s["_son"] = now
        if k.durum in ("iyi", "zayif") and k.duz:
            p = s["_xy"]
            if p is None or math.hypot(k.x - p[0], k.y - p[1]) >= self.a["ara_m"]:
                s["_xy"] = (k.x, k.y)
                lat, lon = k.duz.derece(k.x, k.y)
                s["iz"].append([round(lat, 6), round(lon, 6), round(av, 1), round(k.yaricap, 1)])
                if len(s["iz"]) > 4000:                  # uzun sürüşte seyrelt, kes değil
                    s["iz"] = s["iz"][::2]
        return self.bitir() if now - s["_son"] > self.a["bitir_s"] else None

    def olay(self, o):
        if self.s is not None and o["evre"] != "bitti":
            self.s["olay"][o["ad"]] = self.s["olay"].get(o["ad"], 0) + 1

    def bitir(self):
        s, self.s = self.s, None
        if s is None or s["yol"] < self.a["en_az_m"]:
            return None
        d = {k: v for k, v in s.items() if not k.startswith("_")}
        d.update(sure=round(s["_son"] - s["_t0"]), yol=round(s["yol"]), hiz=round(s["hiz"], 1), g=round(s["g"], 1))
        return d

    def yaz(self, d):
        self.kl.mkdir(parents=True, exist_ok=True, mode=0o700)
        ad, n = d["kimlik"], 1
        while (self.kl / f"{ad}.json").exists():
            n += 1
            ad = f"{d['kimlik']}-{n}"
        gecici = self.kl / f".{ad}.tmp"
        with os.fdopen(os.open(gecici, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            json.dump({**d, "kimlik": ad}, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())                             # yoksa güç kesilince ad değişmiş, içerik boş kalabilir
        gecici.replace(self.kl / f"{ad}.json")           # yarım dosya kalmasın
        for eski in self._dosyalar()[self.a["tut"]:]:
            eski.unlink(missing_ok=True)

    def _dosyalar(self):
        return sorted((p for p in self.kl.glob("*.json") if self.KIMLIK.match(p.stem)), key=lambda p: p.stem, reverse=True) if self.kl.is_dir() else []

    def liste(self):
        o = []
        for p in self._dosyalar():
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                o.append({k: d[k] for k in ("kimlik", "basla", "sure", "yol", "hiz", "g", "olay")} | {"izVar": len(d["iz"]) > 1})
            except (ValueError, KeyError, TypeError, OSError):
                continue                                 # bozuk kayıt listeyi düşürmesin
        return o

    def _yol(self, kimlik):
        if not self.KIMLIK.match(kimlik or ""):
            raise KeyError(kimlik)
        p = self.kl / f"{kimlik}.json"
        if not p.is_file():
            raise KeyError(kimlik)
        return p

    def oku(self, kimlik):
        return json.loads(self._yol(kimlik).read_text(encoding="utf-8"))

    def sil(self, kimlik):
        self._yol(kimlik).unlink()
