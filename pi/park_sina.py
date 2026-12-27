# -*- coding: utf-8 -*-
"""Park sensörü öz sınaması: araç duvara 50 cm kala durur, o yöndeki sensörler birbiriyle ve beklenen uzaklıkla karşılaştırılır.
Belge: ../teshis.md § 2.

Motor dönmez: sınama yalnız STOP basılıyken ya da bakım modunda başlar. Ölçüm hiçbir ayarı değiştirmez; düzeltme gerekiyorsa sayısını
söyler, onu bakım ekranında sahibi girer. Oradaki +2 cm sınırı (engel uzak görünmesin) aynen geçerlidir."""
import logging
import math
import statistics

from kalici import Kalici

log = logging.getLogger("zifyr")
DUVAR_M, SURE_S, ARA_S = 0.50, 3.0, 0.1
YON = {"front": "Ön", "rear": "Arka", "left": "Sol", "right": "Sağ"}
SAP_M, SAP_EGIK_M, EGIK_DEG = 0.03, 0.05, 25.0               # duvara eğik bakan dış sensör daha çok oynar
OYNAK_M, VAR_ORAN = 0.015, 0.8                               # ölçüm saçılması; ölçümlerin en az bu kadarı sayı olmalı
YER_M = 0.10                                                 # bütün sensörler bu kadar kaymışsa araç yanlış yerde duruyordur
DURUM = ("iyi", "sapiyor", "oynak", "bos", "yakin", "yok", "kit")


def _denetle(v):
    return {k: {"saat": None if x["saat"] is None else float(x["saat"]), "ortak": float(x["ortak"]),
                "liste": [{"id": str(s["id"]), "durum": s["durum"], "olculen": None if s["olculen"] is None else float(s["olculen"]),
                           "fark": None if s["fark"] is None else float(s["fark"]), "duzelt": None if s["duzelt"] is None else float(s["duzelt"])}
                          for s in x["liste"] if s["durum"] in DURUM]} for k, x in v.items() if k in YON}


def beklenen(u, g):
    """Duvar o yandaki gövde ucundan 50 cm ötede ve düz: sensörün okuması gereken en kısa uzaklık (m)."""
    uc = {"front": g["front_m"] - u["f"], "rear": g["rear_m"] + u["f"]}
    return DUVAR_M + max(0.0, uc[u["g"]] if u["g"] in uc else g["body_half_m"] - abs(u["r"]))


def egiklik(u):
    """Sensör ekseninin duvarın dikine açısı (derece)."""
    a = abs(u["a"])
    return {"front": a, "rear": 180 - a}.get(u["g"], abs(90 - a))


def degerlendir(ornek, sensor, g, mevcut=None, sinir=(-0.05, 0.02)):
    """ornek: {id: [(d, st), …]}. mevcut: bakım ekranında şimdi yazan düzeltmeler {id: m}; önerilen değer onun yerine yazılacak toplamdır.
    sinir: bakım ekranının izin verdiği düzeltme (m).
    Dönüş: ({"ortak": m, "liste": […]}, None) ya da (None, neden)."""
    L = []
    for u in sensor:
        o = ornek.get(u["id"], [])
        d = [x for x, st in o if st == "ok" and x is not None]
        s = {"id": u["id"], "olculen": None, "fark": None, "duzelt": None, "_tol": SAP_EGIK_M if egiklik(u) > EGIK_DEG else SAP_M}
        if not o or len(d) < VAR_ORAN * len(o):
            st = [x for _, x in o if x != "ok"]
            en = max(set(st), key=st.count) if st else "lost"
            # Ölçüm bir var bir yoksa sensör yaşıyor ama zor görüyor: kirli ya da gevşek
            s["durum"] = "oynak" if len(d) > 0.2 * len(o) else {"clear": "bos", "near": "yakin", "kit": "kit"}.get(en, "yok")
        else:
            m = statistics.median(d)
            s.update(olculen=round(m, 3), fark=m - beklenen(u, g), durum="oynak" if statistics.pstdev(d) > OYNAK_M else "iyi")
        L.append(s)
    olcen = [s for s in L if s["fark"] is not None]
    ortak = statistics.median(s["fark"] for s in olcen) if len(olcen) >= 3 else 0.0
    if len(olcen) >= 2 and min(abs(s["fark"]) for s in olcen) > YER_M or abs(ortak) > YER_M:
        cm = round(100 * (DUVAR_M + (ortak or statistics.median(s["fark"] for s in olcen))))
        return None, f"Araç duvardan yaklaşık {cm} cm uzakta görünüyor. Arayı 50 cm yap ve yeniden dene."
    for s in L:
        tol = s.pop("_tol")
        if s["fark"] is None:
            continue
        if s["durum"] == "iyi" and abs(s["fark"] - ortak) > tol:
            s["durum"] = "sapiyor"
            y = round(200 * ((mevcut or {}).get(s["id"], 0.0) - (s["fark"] - ortak))) / 200         # yarım cm adım
            s["duzelt"] = y if sinir[0] <= y <= sinir[1] else None
        s["fark"] = round(s["fark"], 3)
    return {"ortak": round(ortak, 3), "liste": L}, None


class ParkSina:
    def __init__(self, dizin, saat=lambda: None, sapma=None):
        """sapma: yalnız benzetim, {id: fazladan okuma m | durum adı}."""
        self.saat, self.sapma = saat, sapma or {}
        self.kayit = Kalici(dizin, "park_sina", _denetle)
        self.sonuc = self.kayit.veri or {}
        self.durum, self.neden, self.yon = "bos", None, None          # bos | olcuyor | gecersiz | bitti
        self._bas = self._son = 0.0
        self._sim = False
        self.ornek = {}

    @staticmethod
    def engel(p, benzetim=False):
        if abs(p.v) > 0.03 or abs(p.out_t) > 0.02:
            return "Araç hareket ediyor. Durunca başlat."
        if not (p.locked or p.service or not p.power.drive_ok):
            return "Önce STOP’a bas: sınama sırasında motor dönmemeli."
        if not p.sonar.available and not benzetim:
            return "Park sensörleri bağlı değil."
        return None

    def sensorler(self, p, yon):
        return [u for u in p.sonar.units.values() if u["g"] == yon]

    def basla(self, yon, p, now):
        """Dönüş: None ya da başlamama nedeni."""
        if yon not in YON or not self.sensorler(p, yon):
            return "Bu yönde sensör yok."
        if self.durum == "olcuyor":
            return "Sınama zaten sürüyor."
        if e := self.engel(p):
            return e
        self.durum, self.neden, self.yon, self._bas, self._son = "olcuyor", None, yon, now, 0.0
        self.ornek = {u["id"]: [] for u in self.sensorler(p, yon)}
        if p.sonar.sim:
            p.sonar.sim, self._sim = False, True             # benzetimin sanal duvarı susar; araç zaten kilitli
            self._duvar(p)
        return None

    def _duvar(self, p):
        g, v = p.cfg["geometry"], {}
        for u in self.sensorler(p, self.yon):
            s = self.sapma.get(u["id"], 0.0)
            v[u["id"]] = s if isinstance(s, str) else beklenen(u, g) + s - (0.0 if p.sonar.link else p.sonar.duzelt)      # kart varsa payı ParkArray düşer
        p.sonar.set({u: None for u in p.sonar.units} | v)

    def _dur(self, p, durum, neden=None):
        self.durum, self.neden = durum, neden
        if self._sim:                                        # benzetimin sanal duvarı geri gelsin
            p.sonar.sim, self._sim = True, False

    def adim(self, now, p):
        if self.durum != "olcuyor":
            return
        if e := self.engel(p, self._sim):
            return self._dur(p, "gecersiz", e)
        if now - self._bas < 0.5 or now - self._son < ARA_S:          # ilk yarım saniye: süzgeç otursun
            return
        self._son = now
        for u in self.sensorler(p, self.yon):
            # Genel pay (hareket hâlindeki gecikme için) duran araçta sapma gibi görünmesin diye geri eklenir
            self.ornek[u["id"]].append((None if u["d"] is None else u["d"] + p.sonar.duzelt, u["st"]))
        if now - self._bas < 0.5 + SURE_S:
            return
        s, neden = degerlendir(self.ornek, self.sensorler(p, self.yon), p.cfg["geometry"], p.sonar.duzelt_sensor)
        if s is None:
            return self._dur(p, "gecersiz", neden)
        self.sonuc = {**self.sonuc, self.yon: {"saat": self.saat(), **s}}
        self.kayit.yaz(self.sonuc)
        self._dur(p, "bitti")
        log.info("Park sensörü sınaması (%s): %s", YON[self.yon], ", ".join(f"{x['id']} {x['durum']}" for x in s["liste"]))

    def ozet(self, p, now):
        var = [y for y in YON if self.sensorler(p, y)]
        return {"durum": self.durum, "neden": self.neden, "yon": self.yon, "engel": self.engel(p, self._sim), "ilerleme": round(min(1.0, (now - self._bas) / (0.5 + SURE_S)), 2) if self.durum == "olcuyor" else None,
                "yonler": [{"id": y, "ad": YON[y], "sonuc": self.sonuc.get(y)} for y in var], "hata": bool(self.kayit.hata)}


def sapma_oku(metin):
    """Benzetim denemesi: "F3:0.06,R1:fault" → {"F3": 0.06, "R1": "fault"}"""
    o = {}
    for x in filter(None, (metin or "").split(",")):
        ad, _, v = x.partition(":")
        try:
            o[ad] = float(v) if math.isfinite(float(v)) else 0.0
        except ValueError:
            o[ad] = v
    return o
