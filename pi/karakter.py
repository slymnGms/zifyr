# -*- coding: utf-8 -*-
"""Sürüş karakteri: zemin ayarı ve eco (surus-karakteri.md).

Hız modu (Garaj / Sokak / Zifiri) gücün sınırıdır, karakter o sınırın İÇİNDE aracın nasıl davrandığıdır. Kurallar:
  * Karakter yalnız azaltır: çıkış, aynı komutta Normal'in vereceğinden büyük olamaz. Asistan sayıları config.json'daki
    değerden yalnız güvenli yana kayar. Normal, karaktersiz davranışın aynısıdır.
  * STOP, kilit ve gazı bırakmak hiçbir karakterde yumuşatılmaz. Asistan freni buradan geçmez; sürücü freni sonuna kadar
    basılırsa (TAM_FREN) olduğu gibi gider.

zifyr.py yalnız şunları çağırır: Karakter(cfg, pa), surus(...), sinir(limit), adim(now, dt, pilot), sec / kaydir, pay, ozet()."""
import json
import logging
import os
import threading

import yerler

log = logging.getLogger("zifyr")

# egri: gaz ve kısmi fren tepkisi, |kol|^egri (1: doğrusal). kalkis: en çok hızlanma isteği (m/sn²). fren: sürücü freninin
# artış hızı (çıkış / sn). direk: direksiyonun açılma hızı (tam sapma / sn; toplama serbest). ust: en yüksek hız (m/sn).
# None: sınır yok. asistan: zeminde güvenilecek değerler (config.json → assist ile karşılaştırılır, güvenli olan geçer).
# pay: park bipinin öne alındığı mesafe (m). Bütün sayılar TAHMİNDİR, gerçek zeminde ölçülecek (surus-karakteri.md).
KARAKTERLER = {
    "normal": {"ad": "Normal", "not": "Tam tepki", "egri": 1.0, "kalkis": None, "fren": None, "direk": None, "ust": None,
               "pay": 0.0, "asistan": {}},
    "eco": {"ad": "Eco", "not": "Yumuşak hızlanır", "egri": 1.5, "kalkis": 1.8, "fren": 2.5, "direk": None, "ust": 3.2,
            "pay": 0.0, "asistan": {}},
    "kaygan": {"ad": "Kaygan", "not": "Islak zemin, parke", "egri": 1.8, "kalkis": 1.0, "fren": 1.2, "direk": 3.5, "ust": 1.8,
               "pay": 0.2, "asistan": {"stop_m": 0.35, "soft_mps2": 0.8, "firm_mps2": 1.5, "warn_m": 1.4}},
    "hali": {"ad": "Halı", "not": "Yumuşak direksiyon", "egri": 1.0, "kalkis": 3.0, "fren": None, "direk": 5.0, "ust": 2.4,
             "pay": 0.0, "asistan": {"firm_mps2": 5.0}},
}
SIRA = tuple(KARAKTERLER)
BUYUK_GUVENLI = ("stop_m", "warn_m")        # büyüğü güvenli; öbür asistan sayılarında (ivme) küçüğü güvenli
KUCUK_GUVENLI = ("soft_mps2", "firm_mps2", "coast_mps2")
TAM_FREN = 0.9                              # kol bunun ötesinde: acil fren, yumuşatılmaz
GECIS_S, GECIS_IVME = 1.2, 2.0              # sürerken değişince geçiş süresi (sn) ve en çok hızlanma (m/sn²)
OLCUM_M = 200.0                             # bundan kısa yolda tüketim gösterilmez


class Saklama:
    """Küçük JSON dosyası. Yazma ayrı iş parçacığında: SD kart yavaşlarsa sürüş çevrimi beklemez."""

    def __init__(self, yol):
        self.yol, self._veri, self._kilit, self._yazan = yerler.yol(yol), None, threading.Lock(), None

    def oku(self):
        try:
            with open(self.yol, encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def yaz(self, d):
        with self._kilit:
            self._veri = json.dumps(d, ensure_ascii=False)
            if self._yazan is None:
                self._yazan = threading.Thread(target=self._kos, daemon=True)
                self._yazan.start()

    def _kos(self):
        while True:
            with self._kilit:
                m, self._veri = self._veri, None
                if m is None:
                    self._yazan = None
                    return
            try:
                os.makedirs(os.path.dirname(self.yol) or ".", exist_ok=True)
                with open(self.yol + ".yeni", "w", encoding="utf-8") as f:
                    f.write(m)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(self.yol + ".yeni", self.yol)
            except OSError as exc:
                log.warning("%s yazılamadı: %s", os.path.basename(self.yol), exc)

    def bekle(self, sn=2.0):
        t = self._yazan
        if t:
            t.join(sn)


def tablo(ust=None):
    """KARAKTERLER + config.json → karakter.ayar (yalnız sayılar). Sınırları gevşeten ya da bilinmeyen ayar reddedilir."""
    o = {k: dict(v, asistan=dict(v["asistan"])) for k, v in KARAKTERLER.items()}

    def sayi(x, en_az, en_cok, yer):
        if isinstance(x, bool) or not isinstance(x, (int, float)) or not en_az <= x <= en_cok:
            raise ValueError(f"config.json → karakter.ayar.{yer}: {en_az} ile {en_cok} arasında sayı olmalı")
        return float(x)
    for ad, d in (ust or {}).items():
        if ad.startswith("_"):
            continue
        if ad not in o or ad == "normal":
            raise ValueError(f"config.json → karakter.ayar: {ad!r} değiştirilemez (eco, kaygan, hali)")
        for k, x in d.items():
            yer = f"{ad}.{k}"
            if k == "asistan":
                for a, y in x.items():
                    if a not in BUYUK_GUVENLI + KUCUK_GUVENLI:
                        raise ValueError(f"config.json → karakter.ayar.{yer}: bilinmeyen {a!r}")
                    o[ad][k][a] = sayi(y, 0.05, 20.0, f"{yer}.{a}")
            elif k in ("egri", "kalkis", "fren", "direk", "ust", "pay"):
                o[ad][k] = sayi(x, *{"egri": (1.0, 3.0), "pay": (0.0, 0.4), "ust": (0.5, 20.0)}.get(k, (0.2, 50.0)), yer)
            else:
                raise ValueError(f"config.json → karakter.ayar: bilinmeyen {yer!r}")
    return o


def guvenli(a, *ustler):
    """Asistan ayarının, verilen zeminlerin hepsinde güvenli kalan hâli."""
    o = dict(a)
    for u in ustler:
        for k, x in u.items():
            o[k] = max(o[k], x) if k in BUYUK_GUVENLI else min(o[k], x)
    return o


class Karakter:
    def __init__(self, cfg, pa):
        c = cfg.get("karakter") or {}
        self.pa, self.asis, self.vf = pa, cfg["assist"], cfg["geometry"]["v_full_mps"]
        self.t = tablo(c.get("ayar"))
        self.secili = "normal"
        self.dosya = None
        self.tuketim = {k: [0.0, 0.0] for k in SIRA}         # ölçülen Wh ve metre
        self._yazilan_m = 0.0
        self.egri, self.ust = 1.0, self.vf
        self._bas = (1.0, self.vf, pa.v_safe)                # geçişin başındaki eğri, üst hız, asistanın güvenli hızı
        self._t0, self._onceki = None, "normal"              # süren geçiş: başlangıç anı ve önceki karakter
        self._son = None
        self._gaz = self._fren = self._s = 0.0
        self._yon = 1
        self._limit = 1.0

    def dosya_ac(self, yol):
        """Kayıtlı seçim. Yalnız sunucu çağırır; testlerdeki ve araçlardaki Pilot hep Normal ile başlar."""
        self.dosya = Saklama(yol)
        d = self.dosya.oku()
        tk = d.get("tuketim") if isinstance(d.get("tuketim"), dict) else {}
        for k in SIRA:
            x = tk.get(k)
            if isinstance(x, list) and len(x) == 2 and all(type(q) in (int, float) and 0 <= q < 1e9 for q in x):
                self.tuketim[k] = [float(q) for q in x]
        if isinstance(d.get("secili"), str) and d["secili"] in self.t:
            self.secili = self._onceki = d["secili"]
            k = self.k
            self.egri, self.ust = k["egri"], self._ust(k)
            self.pa.zemin(guvenli(self.asis, k["asistan"]))
        log.info("Sürüş karakteri: %s", self.k["ad"])

    def kaydet(self):
        if self.dosya:
            self.dosya.yaz({"secili": self.secili, "tuketim": {k: [round(q, 3) for q in x] for k, x in self.tuketim.items()}})

    @property
    def k(self):
        return self.t[self.secili]

    def _ust(self, k):
        return self.vf if k["ust"] is None else min(self.vf, k["ust"])

    # ---- seçim ----
    def sec(self, ad, now):
        """Dönüş: ad geçerli mi. Hareket hâlinde de değişir; tepki GECIS_S içinde kayar."""
        if not isinstance(ad, str) or ad not in self.t:
            return False
        if ad == self.secili:
            return True
        # Üst hız, o an geçerli olan sınırdan başlar: 8 m/sn'den başlasaydı bütün düşüş geçişin sonuna yığılırdı
        self._bas = (self.egri, min(self.ust, self._limit * self.vf), self.pa.v_safe)
        self._onceki, self.secili, self._t0 = self.secili, ad, now
        # Asistan hemen iki zeminin güvenlisine geçer; gevşeme geçiş bitince olur. v_safe adim() içinde kayar.
        self.pa.zemin(guvenli(self.asis, self.t[self._onceki]["asistan"], self.k["asistan"]))
        self.pa.v_safe = self._bas[2]
        log.info("Sürüş karakteri: %s", self.k["ad"])
        self.kaydet()
        return True

    def kaydir(self, yon, now):
        self.sec(SIRA[(SIRA.index(self.secili) + (1 if yon > 0 else -1)) % len(SIRA)], now)
        return self.k["ad"]

    @property
    def pay(self):
        return max(self.k["pay"], self.t[self._onceki]["pay"] if self._t0 is not None else 0.0)

    # ---- sürüş ----
    def _hiz(self, ad):
        """Geçiş sürerken iki karakterin yavaş olanı; yoksa seçili karakterinki."""
        x = [self.k[ad]] + ([self.t[self._onceki][ad]] if self._t0 is not None else [])
        x = [q for q in x if q is not None]
        return min(x) if x else None

    def sinir(self, limit):
        """Asistanın karşılaştırdığı güç sınırı, karakterin üst hızıyla."""
        return min(limit, self.ust / self.vf)

    def surus(self, out, t, s, limit, now, p):
        """out: sınırlar uygulanmış çıkış, t / s: sürücü komutu. Dönüş: (çıkış, direksiyon). Hiçbir zaman büyütmez."""
        dt = 0.0 if self._son is None else max(0.0, min(0.1, now - self._son))
        self._son, self._limit = now, limit
        s = self._direksiyon(s, dt)
        if out == 0.0:                                       # STOP, kilit, gazı bırakma: hemen
            self._gaz = self._fren = 0.0
            return out, s
        m = abs(out) * abs(t) ** (self.egri - 1.0)
        if out < 0 and p.esc_fwd and p.v > 0.03:             # ileri giderken eksi sinyal frendir
            self._gaz, hiz = 0.0, self._hiz("fren")
            self._fren = abs(out) if abs(t) >= TAM_FREN else m if hiz is None else min(m, self._fren + hiz * dt)
            return -self._fren, s
        self._fren, yon = 0.0, 1 if out > 0 else -1
        if yon != self._yon:
            self._yon, self._gaz = yon, 0.0
        m, a = min(m, self.ust / self.vf), self._hiz("kalkis")
        if self._t0 is not None:
            a = GECIS_IVME if a is None else min(a, GECIS_IVME)
        if a is None:
            self._gaz = m
        else:
            if out > 0 or not p.esc_fwd:                     # asistan gazı kıstıysa rampa oradan sürer
                self._gaz = min(self._gaz, max(0.0, yon * p.out_t))
            self._gaz = min(m, self._gaz + a / self.vf * dt)
            if out < 0 and p.esc_fwd:                        # geri vites beklemesi −0,02'nin altını ister
                self._gaz = max(self._gaz, min(m, 0.03))
        return yon * self._gaz, s

    def _direksiyon(self, s, dt):
        hiz = self._hiz("direk")
        if hiz is not None and (abs(s) > abs(self._s) or s * self._s < 0):
            bas = self._s if s * self._s > 0 else 0.0        # toplama serbest, yalnız açılma yavaş
            s = max(bas - hiz * dt, min(bas + hiz * dt, s))
        self._s = s
        return s

    def adim(self, now, dt, p):
        """Çevrimde bir kez: süren geçiş ve ölçülen tüketim."""
        if self._t0 is not None:
            k, h = max(0.0, min(1.0, (now - self._t0) / GECIS_S)), self.k
            tam = self.pa.guvenli_hiz()
            self.egri = self._bas[0] + (h["egri"] - self._bas[0]) * k
            self.ust = self._bas[1] + (self._ust(h) - self._bas[1]) * k
            self.pa.v_safe = self._bas[2] + (tam - self._bas[2]) * k
            if k >= 1.0 and self._yetisti(p):
                self._t0 = None
                self.pa.zemin(guvenli(self.asis, h["asistan"]))
        b = p.battery
        if not b.sim and p.speed_src == "wheel" and b.a is not None and b.v and abs(p.v) > 0.2 and b.a > 0:
            x = self.tuketim[self.secili]
            x[0] += b.a * b.v * dt / 3600
            x[1] += abs(p.v) * dt
            self._yazilan_m += abs(p.v) * dt
            if self._yazilan_m > 250:
                self._yazilan_m = 0.0
                self.kaydet()

    def _yetisti(self, p):
        """Rampa isteğe ulaştı mı? Ulaşmadan bitseydi Normal'e dönüşte gaz sıçrardı."""
        ist = p.inp["t"]
        if abs(p.out_t) < 0.02 or ist * p.out_t <= 0:
            return True
        tavan = [p.pa.v_safe / self.vf, p.pa.cap] if p.assist else []
        return abs(p.out_t) >= min([abs(ist) ** self.egri * self._limit, self.ust / self.vf] + tavan) - 0.005

    # ---- durum ----
    def ozet(self):
        def wh(k):
            w, m = self.tuketim[k]
            return round(w / m * 1000, 2) if m >= OLCUM_M else None
        return {"secili": self.secili, "liste": [{"id": k, "ust": None if self.t[k]["ust"] is None else round(self._ust(self.t[k]) * 3.6, 1),
                                                  "wh": wh(k)} for k in SIRA]}
