# -*- coding: utf-8 -*-
"""Performans ölçümü (surus-konforu.md § 4): 0–20 km/sa süresi, fren mesafesi, en yüksek hız.

Kaynak yalnız teker sensörü (teker turunda 6,62 darbe, 4,7 cm'de bir) ve zaman damgasıdır. Araç HIZLANDIRILMAZ, sınırlar
DEĞİŞTİRİLMEZ: ölçüm yalnız sürücünün sürüşünü izler. Her sonuç en kötü durum belirsizliğiyle yazılır.
Patinaj ve kilitlenen teker, sonucu olduğundan İYİ gösterir (teker hızı ≠ araç hızı). İvmeölçerle karşılaştırılır;
kuşku varsa sonuç kaydedilir ama "en iyi" sayılmaz."""
import collections
import json
import logging
import math
import os
import threading
import time

from hiz_sabit import _kmsa, hiz_siniri, teker_olculuyor
import yerler

log = logging.getLogger("zifyr")
TURLER = {"hizlanma": "sn", "fren": "m", "tepe": "km/sa"}
G = 9.81


def yukari(x):
    """Belirsizlik hep yukarı yuvarlanır (0,1)."""
    return math.ceil(round(x * 10, 6)) / 10


class Performans:
    def __init__(self, c, wheel_d_m=0.1, darbe=6.62, clock=time.time):
        self.c, self.clock = c, clock
        self.adim_m = math.pi * wheel_d_m / darbe            # iki darbe arası yol
        self.durum, self.tur, self.yazi = "bos", None, ""    # bos | hazir | suruyor | bitti | gecersiz
        self.sonuc = None
        self.gecmis, self.silinen, self.dosya = [], None, None
        self._yazan = threading.Lock()
        self.son = collections.deque(maxlen=40)              # (t, teker hızı, yol, ax)
        self.dinlenme = collections.deque(maxlen=20)         # dururken (pitch, ax)
        self._t = None

    # ---- kayıt ----
    def dosya_ac(self, yol):
        self.dosya = yerler.yol(yol)
        try:
            with open(self.dosya, encoding="utf-8") as f:
                d = json.load(f)
            self.gecmis = [x for x in d if isinstance(x, dict) and x.get("tur") in TURLER
                           and all(isinstance(x.get(k), (int, float)) for k in ("deger", "belirsizlik"))][-self.c["gecmis"]:]
        except FileNotFoundError:
            pass
        except (OSError, ValueError, TypeError) as exc:
            log.warning("Ölçüm geçmişi okunamadı: %s", exc)

    def _kaydet(self):
        if not self.dosya:
            return
        m = json.dumps(self.gecmis, ensure_ascii=False)

        def yaz():
            with self._yazan:
                try:
                    os.makedirs(os.path.dirname(self.dosya) or ".", exist_ok=True)
                    with open(self.dosya + ".yeni", "w", encoding="utf-8") as f:
                        f.write(m)
                    os.replace(self.dosya + ".yeni", self.dosya)
                except OSError as exc:
                    log.warning("Ölçüm geçmişi yazılamadı: %s", exc)
        threading.Thread(target=yaz, daemon=False).start()   # SD kart yavaşsa sürüş çevrimi beklemez

    def sil(self):
        if self.gecmis:
            self.silinen, self.gecmis = self.gecmis, []
            self._kaydet()

    def geri_al(self):
        if self.silinen:
            self.gecmis, self.silinen = (self.silinen + self.gecmis)[-self.c["gecmis"]:], None
            self._kaydet()

    def en_iyi(self, tur):
        x = [k for k in self.gecmis if k["tur"] == tur and k.get("patinaj") != "olasi" and k.get("egim") is not None]
        if not x:
            return None
        if tur == "fren":                                    # farklı hızlardan frenler: ortalama yavaşlama karşılaştırılır
            return max(x, key=lambda k: k["v0"] ** 2 / max(0.05, k["deger"]))
        return (min if tur == "hizlanma" else max)(x, key=lambda k: k["deger"])

    # ---- koşullar ----
    def egim(self):
        x = [p for p, _ in self.dinlenme if p is not None]
        return sum(x) / len(x) if len(x) >= 5 else None

    def kosullar(self, tur, p, now):
        """Ekranda gösterilen koşul listesi: tamam False ise ölçüm başlamaz; None: ölçülemiyor, sonuç "en iyi" olamaz."""
        c, e, o = self.c, self.egim(), []
        o.append({"ad": "Teker sensörü", "tamam": teker_olculuyor(p, now, 0.3), "yazi": "Ölçüyor"})
        if not o[0]["tamam"]:
            o[0]["yazi"] = "Veri gelmiyor"
        ust, ad = hiz_siniri(p, p.inp["boost"])
        gerek = c["hedef_kmsa"] if tur == "hizlanma" else c["fren_en_az_kmsa"] if tur == "fren" else 0
        ok = ust * 3.6 >= gerek
        o.append({"ad": "Hız sınırı", "tamam": ok, "yazi": f"{_kmsa(round(ust * 3.6, 1))} ({ad})" + ("" if ok else f", en az {_kmsa(gerek)} gerekir")})
        o.append({"ad": "Düz zemin", "tamam": None if e is None else abs(e) <= c["egim_deg"],
                  "yazi": "Eğim ölçülemiyor" if e is None else f"Eğim {abs(e):.1f}°".replace(".", ",") + ("" if abs(e) <= c["egim_deg"] else f", en çok {c['egim_deg']:g}°")})
        o.append({"ad": "Araç duruyor", "tamam": abs(p.v) < 0.05, "yazi": "Evet" if abs(p.v) < 0.05 else "Önce dur"})
        k = ("STOP açık" if p.locked else "Araç kapalı" if not p.power.drive_ok else "Servis modu açık" if p.service
             else "Park modu açık" if p.park else "Sürüş kilitli" if p.zone_hold else "Batarya zayıf" if p.battery.state != "ok" else None)
        o.append({"ad": "Sürüşe hazır", "tamam": k is None, "yazi": k or "Evet"})
        return o

    def basla(self, tur, p, now):
        """Dönüş: None ya da başlamama nedeni."""
        if tur not in TURLER:
            return "Bilinmeyen ölçüm"
        for k in self.kosullar(tur, p, now):
            if k["tamam"] is False:
                return f"{k['ad']}: {k['yazi']}"
        self.tur, self.durum, self.sonuc, self._t = tur, "hazir", None, now
        self.yazi = {"hizlanma": "Gaz ver", "fren": "Hızlan, sonra tam frenle", "tepe": "Hızlan, durunca biter"}[tur]
        self.taban_egim = self.egim()
        ax = [a for _, a in self.dinlenme if a is not None]
        self.ax0 = sum(ax) / len(ax) if len(ax) >= 5 else None
        self.v_imu = self.t0 = self.o0 = self.v0 = None
        self.kayma, self.tepe, self.aday = False, 0.0, None
        self.kip = {"mod": p.cfg["modes"][p.mode_i]["name"], "asistan": bool(p.assist), "turbo": False}
        return None

    def iptal(self, neden=None):
        if self.durum in ("hazir", "suruyor"):
            self.durum, self.yazi = ("gecersiz", neden) if neden else ("bos", "")
        elif not neden:
            self.durum, self.yazi = "bos", ""

    # ---- izleme ----
    def adim(self, now, p):
        e = p.esp
        d = e.d if e is not None else {}
        yeni = e is not None and e.t != (self.son[-1][0] if self.son else None) and isinstance(d.get("ws"), (int, float))
        if yeni:
            f = lambda k: float(d[k]) if isinstance(d.get(k), (int, float)) else None   # noqa: E731
            self.son.append((e.t, float(d["ws"]), f("odo"), f("ax")))
            if d["ws"] < 0.05 and abs(p.out_t) < 0.02:
                self.dinlenme.append((f("pitch"), f("ax")))
        if self.durum not in ("hazir", "suruyor"):
            return
        if p.locked or not p.power.drive_ok:
            return self.iptal("STOP’a basıldı")
        if p.service or p.zone_hold:
            return self.iptal("Sürüş kilitlendi")
        if not teker_olculuyor(p, now, 0.3):
            return self.iptal("Teker hızı ölçülemiyor")
        if now - self._t > self.c["bekleme_s"]:
            return self.iptal("Süre doldu")
        self.kip["turbo"] |= bool(p.inp["boost"]) and p.out_t > 0.02
        getattr(self, "_" + self.tur)(now, p, yeni)

    def _patinaj(self, isaret):
        """Teker ile gövdenin ayrıştığına dair belirti var mı? isaret +1: kalkış (teker hızlı), −1: fren (teker yavaş)."""
        if len(self.son) < 2:
            return
        (tp, vp, _, _), (t, v, _, ax) = self.son[-2], self.son[-1]
        dt = t - tp
        if ax is None or self.ax0 is None or self.v_imu is None or not 0 < dt < 0.3:
            self.v_imu = None
        else:
            self.v_imu += (ax - self.ax0) * G * dt
            if isaret * (v - self.v_imu) > max(0.8, 0.2 * max(v, self.v_imu)):
                self.kayma = True
        eski = next((q for q in reversed(self.son) if t - q[0] >= 0.1 and q[0] >= (self.t0 or 0)), None)
        if eski and isaret * (v - eski[1]) / (t - eski[0]) > self.c["kayma_mps2"]:
            self.kayma = True                                # lastiğin veremeyeceği ivme

    def _kesinti(self, p):
        return "Asistan araya girdi" if p.pa.stage in ("slow", "brake", "stop") else None

    def _hizlanma(self, now, p, yeni):
        vt = self.c["hedef_kmsa"] / 3.6
        if self.durum == "hazir":
            if p.v < -0.05:
                return self.iptal("Araç geri gitti")
            if p.out_t > 0.02:
                self.durum, self.t0, self.yazi, self.v_imu = "suruyor", now, "Ölçülüyor", 0.0
            return
        if self._kesinti(p):
            return self.iptal(self._kesinti(p))
        if p.out_t <= 0.02:
            return self.iptal("Gaz kesildi")
        if now - self.t0 > self.c["sure_s"]:
            return self.iptal(f"{_kmsa(self.c['hedef_kmsa'])} hıza ulaşılamadı")
        if not yeni or self.son[-1][0] <= self.t0:
            return
        self._patinaj(1)
        t, v = self.son[-1][:2]
        if self.aday is not None:                            # tek örneklik sıçrama sonuç sayılmaz
            if v >= 0.95 * vt:
                return self._bitir(p, *self.aday)
            self.aday = None
        tp, vp = self.son[-2][:2]
        if v >= vt > vp:
            tc = tp + (vt - vp) / (v - vp) * (t - tp)
            eski = next((q for q in reversed(self.son) if t - q[0] >= 0.2), self.son[0])
            a = max(0.05, (v - eski[1]) / max(0.05, t - eski[0]))
            bel = (t - tp) + self.adim_m / vt + 0.02 + self.c["olcek"] * vt / a
            self.aday = (tc - self.t0, bel)

    def _fren(self, now, p, yeni):
        fren = p.inp["t"] <= -0.5 and p.esc_fwd
        if self.durum == "hazir":
            if not fren or p.v < 0.3:
                return
            if p.v * 3.6 < self.c["fren_en_az_kmsa"]:
                self.yazi = f"En az {_kmsa(self.c['fren_en_az_kmsa'])} hızdan frenle"
                return
            if self._kesinti(p):
                return self.iptal(self._kesinti(p))
            t, v, o, _ = self.son[-1]
            if o is None:
                return self.iptal("Yol ölçülemiyor")
            self.durum, self.t0, self.v0, self.v_imu, self.yazi = "suruyor", now, v, v, "Ölçülüyor"
            self.o0 = o + v * max(0.0, now - t)
            return
        if yeni:
            self._patinaj(-1)
            if self.son[-1][1] < 0.05:
                d = max(0.0, self.son[-1][2] - self.o0)
                return self._bitir(p, d, self.adim_m + 0.1 + 0.02 * self.v0 + self.c["olcek"] * d)
        if self._kesinti(p):
            return self.iptal(self._kesinti(p))
        if not fren:
            return self.iptal("Fren erken bırakıldı")

    def _tepe(self, now, p, yeni):
        if self.durum == "hazir":
            if p.out_t > 0.02:
                self.durum, self.t0, self.yazi, self.v_imu = "suruyor", now, "Ölçülüyor, durunca biter", 0.0
            return
        if not yeni:
            return
        if self.son[-1][0] - self.t0 < 3:                    # ivmeölçer hatası birikir: uzun sürüşte karşılaştırma anlamsız
            self._patinaj(1)
        if len(self.son) >= 3:
            self.tepe = max(self.tepe, sorted(q[1] for q in list(self.son)[-3:])[1])
        if self.tepe > 0.5 and self.son[-1][1] < 0.05:
            v = self.tepe * 3.6
            self._bitir(p, v, 0.05 + self.c["olcek"] * v)

    def _bitir(self, p, deger, bel):
        self.durum, self.yazi = "bitti", ""
        self.sonuc = {"no": max([x.get("no", 0) for x in self.gecmis] + [0]) + 1, "tur": self.tur, "birim": TURLER[self.tur],
                      "deger": round(deger, 1), "belirsizlik": yukari(bel), "saat": int(self.clock()), **self.kip,
                      "v0": round(self.v0 * 3.6, 1) if self.v0 else None, "hedef": self.c["hedef_kmsa"] if self.tur == "hizlanma" else None,
                      "egim": None if self.taban_egim is None else round(self.taban_egim, 1),
                      "patinaj": "olasi" if self.kayma else "bilinmiyor" if self.ax0 is None else "gorulmedi",
                      "pil": p.battery.summary().get("pct"), "benzetim": bool(p.esp.sim)}
        self.gecmis = (self.gecmis + [self.sonuc])[-self.c["gecmis"]:]
        self._kaydet()

    def ozet(self):
        return {"durum": self.durum, "tur": self.tur, "yazi": self.yazi, "sonuc": self.sonuc if self.durum == "bitti" else None}

    def liste(self, tur, p, now):
        return {"tur": tur, "kosul": self.kosullar(tur, p, now), "gecmis": [x for x in reversed(self.gecmis) if x["tur"] == tur],
                "eniyi": (self.en_iyi(tur) or {}).get("no"), "geri": bool(self.silinen)}
