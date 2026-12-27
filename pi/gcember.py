# -*- coding: utf-8 -*-
"""g çemberi ve sürüş puanı (../surus-dinamigi.md § 8): ivmeler bir dairede nokta olur, sert fren ve ani direksiyon sayılır.

Yalnız ölçer, sürüşe dokunmaz. Puan yarış değildir: 100'den başlar, sertlik düşürür, yumuşak geçen yol geri getirir; hız puan
kazandırmaz. Asistanın ya da STOP'un freni sürücüye yazılmaz: kurtaran fren ceza olsaydı asistanı kapatmak kazandırırdı.
Çocuk ve misafir sürerken ekranda "yumuşak sürüş" hedefi çıkar. Eşikler TAHMİNDİR."""
import collections

SERT_G, SERT_BIT, SERT_S = 0.35, 0.20, 0.12                  # sert fren: bu ivme bu kadar sürerse; bitince yeniden sayılır
ANI, ANI_S, ANI_MPS, ANI_ARA = 0.7, 0.2, 1.5, 0.8            # kol bu sürede bu kadar kayarsa ani direksiyon (tam sapma = 1)
CEZA = {"sert": 6, "ani": 4}
TOPLA_M = 10.0                                               # bu kadar yumuşak yol 1 puan geri getirir
HEDEF_M, HEDEF_PUAN = 50.0, 80                               # yumuşak sürüş hedefi
NOKTA_S, NOKTA = 0.2, 240


class GCember:
    ad, oz = "gcember", "g_cemberi"

    def __init__(self, d):
        self.d, self.ayar, self._acik, self._konuk, self.once = d, {"hedef": False}, False, False, None
        self._sifirla()

    def _sifirla(self):
        self.nokta, self.puan, self.yol = collections.deque(maxlen=NOKTA), 100.0, 0.0
        self.say, self.tepe = {"sert": 0, "ani": 0}, {"gaz": 0.0, "fren": 0.0, "viraj": 0.0}
        self.g = None
        self._nokta_t = self._ani_t = float("-inf")
        self._sert_s, self._sert, self._kol = 0.0, False, collections.deque()

    def ayarla(self, a):
        if not isinstance(a.get("hedef"), bool):
            return "Ayar kabul edilmedi"
        self.ayar = {"hedef": a["hedef"]}

    def _say(self, ne):
        self.say[ne] += 1
        self.puan = max(0.0, self.puan - CEZA[ne])

    def adim(self, p, now, dt):
        acik, konuk = p.power.state == "on", self.d.konuk()
        if acik and (not self._acik or konuk != self._konuk):      # yeni sürüş ya da kumanda el değiştirdi: kimse başkasının puanını almasın
            self._kapat()
            self._sifirla()
        self._acik, self._konuk = acik, konuk
        h = p.yardim.h
        if not acik or not h.taze(now) or h.kesik:                 # ölçüm yoksa eski değer yeniymiş gibi durmaz
            self.g, self._sert_s = None, 0.0
            return
        boy, yan = h.g_boy, h.g_yan
        self.g = (boy, yan)
        yuruyor = abs(p.v) > 0.1
        if yuruyor and abs(boy) < 1.5 and abs(yan) < 1.5:          # üstü lastikten gelmez, darbedir (hareket.py ile aynı sınır)
            for ad, x in (("gaz", boy), ("fren", -boy), ("viraj", abs(yan))):
                self.tepe[ad] = max(self.tepe[ad], x)
            if now - self._nokta_t >= NOKTA_S:
                self._nokta_t = now
                self.nokta.append((round(yan, 2) + 0.0, round(boy, 2) + 0.0))
        self._fren(p, boy, dt)
        self._direksiyon(p, now)
        if yuruyor and self.d.guvenilir():
            self.yol += abs(p.v) * dt
            if not self._sert:
                self.puan = min(100.0, self.puan + abs(p.v) * dt / TOPLA_M)

    def _fren(self, p, boy, dt):
        kendi = p.inp["t"] < -0.05 and p.pa.brake <= 0.02 and not (p.locked or p.yumusak or p.power.state == "stopping")
        self._sert_s = self._sert_s + dt if -boy > SERT_G and p.v > 0.1 and kendi else 0.0
        if not self._sert and self._sert_s >= SERT_S:
            self._sert = True
            self._say("sert")
        elif self._sert and -boy < SERT_BIT:
            self._sert = False

    def _direksiyon(self, p, now):
        k = self._kol
        k.append((now, p.inp["s"]))
        while now - k[0][0] > ANI_S + 1e-6:
            k.popleft()
        x = [s for _, s in k]
        if max(x) - min(x) >= ANI and abs(p.v) >= ANI_MPS and now - self._ani_t >= ANI_ARA:
            self._ani_t = now
            self._say("ani")

    def _kapat(self):
        if self.yol >= 5.0:
            self.once = {"puan": round(self.puan), "yol": round(self.yol), **self.say}

    def hedef(self):
        if not (self._konuk or self.ayar["hedef"]):
            return None
        return {"yol": round(min(self.yol, HEDEF_M)), "gerek": round(HEDEF_M), "puan": HEDEF_PUAN,
                "durum": "tamam" if self.yol >= HEDEF_M and self.puan >= HEDEF_PUAN else "yumusat" if self.puan < HEDEF_PUAN else "suruyor"}

    def ozet(self, now):
        return {**self.ayar, "g": None if self.g is None else [round(self.g[1], 2) + 0.0, round(self.g[0], 2) + 0.0], "puan": round(self.puan), "yol": round(self.yol),
                **self.say, "konuk": self._konuk, "gorev": self.hedef()}

    def detay(self, now):
        return {"nokta": list(self.nokta), "tepe": {k: round(x, 2) for k, x in self.tepe.items()}, "once": self.once}
