# Üretilmiş dosya: yaris/arac/bag.py değişince python3 -B yaris/arac/pi_kopya.py. Elle düzenleme.
"""Yarış sınırının sürüş sunucusuna bağı: benzetimde (benzetim/arac.py) ve gerçek araçta (pi/yaris_bag.py) aynı kod.

  - tak: pilot.tavan (misafir tavanı) okunurken yarış payı da hesaba girer, en küçüğü geçerli; kısa fren sürücünün gazını o adımda eksiye çevirir.
    Yarış yalnız kısar: STOP, kilit, asistan ve korumalar sunucuda olduğu gibi üsttedir.
  - izle: araç olayları (STOP, kopan sürücü, devrilme, çarpma). Sunucu bunlarla sarı bayrak açar."""
import asyncio
import time


def tak(pilot, sinir, saat=time.monotonic):
    """Yarış sınırını sürüş sunucusunun pilotuna bağlar. Pilotun sınıfı, iki noktada araya giren bir alt sınıfla değişir."""
    asil = type(pilot)

    class YarisPilot(asil):
        @property
        def tavan(self):                                     # _limit, geri vites sınırı ve asistan buradan okur
            kendi = self.__dict__.get("_kendi_tavan")
            if not sinir.acik or sinir.tavan >= 1.0 and not sinir.dusuk_mod:
                return kendi
            # En düşük hız modu istenmişse pay, seçili modun değil en yavaş modun sınırından hesaplanır: yalnız kısar
            mod = min(m["limit"] for m in self.cfg["modes"]) if sinir.dusuk_mod else self.cfg["modes"][self.mode_i]["limit"]
            y = sinir.tavan * min(mod, self.cfg["modes"][self.mode_i]["limit"])
            return y if kendi is None else min(kendi, y)

        @tavan.setter
        def tavan(self, v):                                  # misafir tavanı (yetki.py) yerinde durur
            self.__dict__["_kendi_tavan"] = v

        def apply(self):
            d = self.inp
            if self.locked or getattr(self, "ariza", None) or getattr(self, "source", "") is None:
                sinir.durdu()                                # STOP, arıza ya da kopan sürücü: süren yarış gücü biter
            _, fren = sinir.uygula(saat(), d["t"], self.v)   # her adımda: tavan yumuşak iner çıkar, fren süresi sayılır
            self.yaris_fren = fren
            if fren <= 0.0 or not self.esc_fwd:
                return asil.apply(self)
            t0 = d["t"]
            d["t"] = min(t0, -min(1.0, fren / self.cfg["reverse_limit"]))      # ileri giderken eksi gaz frendir; çıkış −fren olur
            try:
                return asil.apply(self)
            finally:
                if d["t"] != t0 and self.inp is d:
                    d["t"] = t0

        def telemetry(self):
            d = asil.telemetry(self)
            d["yaris"] = ozet(self, sinir)
            return d

    pilot.__dict__["_kendi_tavan"] = pilot.__dict__.pop("tavan", None)
    pilot.yaris_fren, pilot.yaris_ajan = 0.0, None
    pilot.__class__ = YarisPilot


def ozet(pilot, sinir):
    a = pilot.yaris_ajan
    return {"acik": sinir.acik, "evre": sinir.evre, "tavan": round(sinir.tavan, 3), "fren": round(pilot.yaris_fren, 3), "isik": sinir.isik, "guc": sinir.guc.ozet(time.monotonic()) if sinir.acik else [], "bayrak": sinir.bayrak,
            "sunucu": bool(a and a.bagli), "gecerli": None if pilot.tavan is None else round(pilot.tavan, 3),
            "koruma": {"acik": bool(getattr(pilot, "assist", False)), "esik": s.son if (s := getattr(pilot, "yaris_secici", None)) else "normal"}}


async def izle(pilot, ajan, saat=time.monotonic, ara=0.05):
    kilit, kopuk, hareket, kesik = pilot.locked, True, -99.0, set()
    while True:
        await asyncio.sleep(ara)
        now = saat()
        if abs(pilot.v) > 0.05:
            hareket = now
        if pilot.locked != kilit:
            kilit = pilot.locked
            ajan.olay("stop", "basladi" if kilit else "bitti")
        k = pilot.source is None
        if k != kopuk:
            if not k:
                ajan.olay("kopma", "bitti")
            elif now - hareket < 3:
                ajan.olay("kopma", "basladi")
            kopuk = k
        yeni = set(getattr(getattr(getattr(pilot, "yardim", None), "h", None), "kesik", ()))      # hareket.py: motoru kesen durumlar
        if "carpma" in yeni - kesik:
            ajan.olay("carpma")
        if ("devrilme" in yeni) != ("devrilme" in kesik):
            ajan.olay("devrilme", "basladi" if "devrilme" in yeni else "bitti")
        kesik = yeni
