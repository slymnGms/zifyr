# -*- coding: utf-8 -*-
"""Pist levhaları (../isaretle-surus.md): 50 dur, 51 yavaş (3 km/sa), 52 orta (6 km/sa), 53 sınır bitti.

Yalnız kısar: gaz() çıkışı hiçbir zaman artırmaz, "sınır bitti" de yalnız levhanın koyduğu sınırı kaldırır, sürücünün hız kipi yerinde
kalır. Levha kaçırılabilir; güvenlik önlemi sayılmaz. Levha çizginin yanında durur ve araç oraya varmadan görüşten çıkar: çizginin yeri
son görülen karelerden, kalan yol tekerden hesaplanır."""
import collections
import math
import threading

DUR, BITTI = 50, 53
HIZ = {51: 3 / 3.6, 52: 6 / 3.6}                             # m/sn
KAPI_M = 1.5                                                 # levha bundan yandaysa başka yolun levhasıdır
YAVASLA, PAY_M = 0.6, 0.12                                   # m/sn²; dur çizgisinden önce bırakılan pay
BEKLE_S = 2.0                                                # kendi giden kip dur çizgisinde bu kadar bekler


class Levhalar:
    def __init__(self, acik=False):
        self.acik = bool(acik)
        self.kilit = threading.Lock()
        self.birak()

    def birak(self):
        """Bütün levhaları unut (kapatma ya da sürücünün "sınırı kaldır" düğmesi)."""
        with self.kilit:
            self.D, self.gecmis = 0.0, collections.deque(maxlen=200)
            self.aday = []                                   # {"no", "D": çizginin yolu, "n": kaç karede, "px"}
            self.gecilen = []                                # [(no, D)]: durulan ya da geçilen çizgiler yeniden sayılmasın
            self.tavan, self.durus = None, None              # m/sn; dur çizgisindeki bekleyişin başı
            self.sira, self.olay = getattr(self, "sira", 0), None

    def ayarla(self, acik):
        self.birak()
        self.acik = bool(acik)

    # ---- sürüş döngüsü ----
    def yol(self, t, ds):
        self.D += ds
        self.gecmis.append((t, self.D))

    def _D(self, t):
        for ti, d in reversed(list(self.gecmis)):
            if ti <= t:
                return d
        return self.D

    def kare(self, t, bul):
        """Tanıma iş parçacığından."""
        if not self.acik or not bul:
            return
        Dt = self._D(t)
        with self.kilit:
            for b in bul:
                no = b["no"]
                if not DUR <= no <= BITTI or b.get("kenarda") or b["px"] < 17:
                    continue
                f, r = -b["n"][0], -b["n"][1]                # doğru sürüş yönü: yüzün baktığının tersi
                L = math.hypot(f, r)
                if L < 0.7 or f / L < 0.5:                   # arkası, yanı ya da yere yatmış
                    continue
                s, y = (b["x"] * f + b["y"] * r) / L, abs(-b["x"] * r + b["y"] * f) / L
                if s <= 0 or y > KAPI_M:
                    continue
                D = Dt + s
                if any(n == no and abs(D - d) < 0.8 for n, d in self.gecilen):
                    continue
                a = next((a for a in self.aday if a["no"] == no and abs(a["D"] - D) < 0.8), None)
                if a is None:
                    self.aday.append({"no": no, "D": D, "n": 1, "px": b["px"]})
                else:                                        # yakından görülen daha kesindir
                    k = 0.5 if b["px"] >= a["px"] else 0.2
                    a.update(D=a["D"] + k * (D - a["D"]), n=a["n"] + 1, px=max(a["px"], b["px"]))

    def _gec(self, a, yazi):
        self.aday.remove(a)
        self.gecilen = [*self.gecilen, (a["no"], a["D"])][-8:]
        self.sira, self.olay = self.sira + 1, yazi

    def adim(self, now, v, surucu, basili=False):
        """surucu: aracı insan mı sürüyor; basili: gazı daha bırakmadı mı (Pilot.birak). Dönüş: gaz bırakılana kadar gitmesin mi (dur çizgisinde durdu)?"""
        if not self.acik:
            return False
        dur = False
        with self.kilit:
            self.gecilen = [g for g in self.gecilen if abs(self.D - g[1]) < 1.5]
            for a in list(self.aday):
                kalan = a["D"] - self.D
                if kalan > 5.0 or a["n"] < 2 and kalan < -0.1:       # geri çekildi ya da tek karelik okuma
                    self.aday.remove(a)
                elif a["n"] < 2:
                    continue
                elif a["no"] == DUR:
                    if self.durus is None and abs(v) < 0.03 and kalan < 0.35:
                        self.durus, dur = now, surucu
                    if self.durus is not None and (surucu and not basili or now - self.durus > BEKLE_S and not surucu) and now - self.durus > 0.5:
                        self.durus = None
                        self._gec(a, "Dur çizgisinde durdu")
                    elif kalan < -0.6:
                        self.durus = None
                        self._gec(a, "Dur çizgisi geçildi")
                elif kalan <= 0:
                    self.tavan = HIZ.get(a["no"])
                    self._gec(a, "Hız levhası geçildi" if self.tavan else "Levha sınırı bitti")
        return dur

    def izin(self):
        """Şu an izin verilen en yüksek hız (m/sn) ya da None: geçerli sınır ve yaklaşılan levhalar."""
        en = self.tavan
        for a in list(self.aday):
            if a["n"] < 2 or a["no"] == BITTI:
                continue
            v0 = HIZ.get(a["no"], 0.0)
            v = math.sqrt(v0 * v0 + 2 * YAVASLA * max(0.0, a["D"] - self.D - (PAY_M if a["no"] == DUR else 0.0)))
            en = v if en is None else min(en, v)
        return en

    def gaz(self, out, p):
        """Pilot'un çıkışından sonra (yardim.gaz zinciri). Hiçbir zaman artırmaz."""
        if not self.acik or not p.esc_fwd or p.v < -0.05:    # geri viteste ve sınama dışında dokunmaz
            return out
        izin = self.izin()
        if izin is None:
            return out
        if out > 0:
            out = 0.0 if p.v > izin + 0.08 else min(out, izin / p.cfg["geometry"]["v_full_mps"])
        if p.v > max(0.25, izin + 0.10) and not p.ariza and "esc_brake_mps2" not in p.olculmemis:
            out = min(out, -min(0.5, max(0.05, 0.6 * (p.v - izin))))
        return out

    def ozet(self):
        ad = [a for a in list(self.aday) if a["n"] >= 2]
        a = min(ad, key=lambda a: a["D"]) if ad else None
        kmsa = lambda v: None if v is None else round(v * 3.6)      # noqa: E731
        return {"acik": self.acik, "tavan": kmsa(self.tavan), "durus": self.durus is not None, "sira": self.sira, "olay": self.olay,
                "yaklasan": None if a is None else {"no": a["no"], "hiz": kmsa(HIZ.get(a["no"])), "kalan": round(max(0.0, a["D"] - self.D), 1)}}
