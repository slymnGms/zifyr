# -*- coding: utf-8 -*-
"""Kirli kamera: mercekteki leke, bulanıklık ve kapanma. Anlatım: kamera-temizligi.md

Kendi iş parçacığında, birkaç saniyede bir tek kareye bakar (160 × 120 gri, saf Python). Yalnız uyarır; sürüşe, görüntüye ve kayda dokunmaz.
Tek kareden karar verilmez: düz duvar bulanık merceğe, gece karanlığı kapalı merceğe benzer. Araç yer değiştirdikçe sahne değişir, leke değişmez.
  leke      bir blok başka zaman ayrıntı göstermişken en az 8 ayrı sahnede hep düz kalıyor
  bulanık   8 sahnenin hepsinde kontrast var ama hiçbir yerde keskin kenar yok
  kapalı    bu kamera karanlık, aynı anda öbür kamera aydınlık
Karanlık, hızlı giden ya da dönen araçtaki kareler hiç sayılmaz."""
import collections
import logging
import threading
import time

import goruntu
from goruntu import BLOK, GEN, SATIR, SUTUN, YUK

log = logging.getLogger("zifyr")

SAHNE = 8                                # karar için gereken ayrı sahne
SAHNE_FARK = 0.25                        # blokların bu kadarı değişmişse yeni sahne
AYDINLIK = 45.0                          # ortalama parlaklık bunun altındaysa kare sayılmaz (gürültü ve bulanıklık yanıltır)
V_EN_COK, DONUS_EN_COK = 0.6, 20.0       # m/sn, °/sn: üstünde hareket bulanıklığı
CANLI, OLU = 5.0, 1.6                    # bloktaki ortalama komşu farkı (0…255): ayrıntı var / düz
OLU_ORAN = 0.22                          # leke yarı saydam olabilir: canlı blokların ortancasının bu kadarı da düz sayılır
LEKE_BLOK = 6                            # bitişik en az bu kadar düz blok (karenin %3'ü)
KENAR_ORAN = 0.40                        # en keskin kenarların ince / kaba farkı; keskin görüntüde 0,6 üstü
KONTRAST = 14.0                          # kaba fark bunun altındaysa sahnede kenar yok, bulanıklık ölçülemez
KAPALI_S = 20.0
AD = {"on": "Ön kamera", "arka": "Park kamerası"}
KOD = {"on": "C-055", "arka": "C-056"}
METIN = {"leke": "camında leke var", "bulanik": "bulanık görüyor", "kapali": "kapanmış görünüyor"}


def olc(g):
    """Gri kare → (ortalama parlaklık, blokların ayrıntısı, ince/kaba kenar oranı ya da None)."""
    ay, ince, kaba = [0.0] * (SUTUN * SATIR), [], []
    for y in range(0, YUK - 4, 2):
        s = g[y * GEN:(y + 1) * GEN]
        alt = g[(y + 1) * GEN:(y + 2) * GEN]
        fx = [abs(a - b) for a, b in zip(s, s[1:])] + [0]
        fy = [abs(a - b) for a, b in zip(s, alt)]
        b = (y // BLOK) * SUTUN
        for x in range(SUTUN):
            k = x * BLOK
            ay[b + x] += (sum(fx[k:k + BLOK]) + sum(fy[k:k + BLOK])) / (BLOK * BLOK / 2)
        ince += fx[:-6]
        kaba += [abs(a - b) for a, b in zip(s, s[6:])]
    n = max(1, len(kaba) // 20)                              # en güçlü %5
    k, i = sum(sorted(kaba)[-n:]) / n, sum(sorted(ince)[-n:]) / n
    return sum(g[::7]) / len(g[::7]), ay, i / k if k >= KONTRAST else None


def bitisik(isaret):
    """İşaretli blokların en büyük bitişik öbeği."""
    kalan, en = {i for i, v in enumerate(isaret) if v}, []
    while kalan:
        yigin, obek = [kalan.pop()], []
        while yigin:
            i = yigin.pop()
            obek.append(i)
            x = i % SUTUN
            for j in (i - SUTUN, i + SUTUN, i - 1 if x else -1, i + 1 if x < SUTUN - 1 else -1):
                if j in kalan:
                    kalan.remove(j)
                    yigin.append(j)
        en = max(en, obek, key=len)
    return en


class Mercek:
    """Tek kameranın durumu."""

    def __init__(self):
        self.durum, self.canli = "bilinmiyor", [0.0] * (SUTUN * SATIR)      # canli: bloğun bugüne kadarki en iyi ayrıntısı
        self.sifirla()

    def sifirla(self):
        """Sahip camı sildi: eldeki sahneler bırakılır, bloğun geçmişte gösterdiği ayrıntı durur."""
        self.sahne, self.son = collections.deque(maxlen=SAHNE), None
        self.durum, self.karanlik_t = "bilinmiyor", None

    def kare(self, g):
        """Kullanılabilir bir kare. Dönüş: durum."""
        parlak, ay, oran = olc(g)
        if parlak < AYDINLIK:
            return self.durum
        self.karanlik_t = None
        if self.durum == "kapali":
            self.durum = "bilinmiyor"
        b = goruntu.blok_ort(g)
        if self.son is not None and goruntu.degisen(self.son, b) < SAHNE_FARK:
            return self.durum
        self.son = b
        self.sahne.append((ay, oran))
        self.canli = [max(c * 0.998, a) for c, a in zip(self.canli, ay)]
        if len(self.sahne) == SAHNE:
            self.durum = self._karar()
        return self.durum

    def _karar(self):
        oranlar = [o for _, o in self.sahne if o is not None]
        if len(oranlar) >= SAHNE - 2 and max(oranlar) < KENAR_ORAN:
            return "bulanik"
        en = [max(a[i] for a, _ in self.sahne) for i in range(SUTUN * SATIR)]
        canli = sorted(e for e in en if e > CANLI)
        if len(canli) < len(en) * 0.3:                       # sahneler zaten boş (düz duvar, gökyüzü): karar yok
            return "bilinmiyor"
        esik = max(OLU, OLU_ORAN * canli[len(canli) // 2])
        # Kenar satırlar zemin ve gökyüzüdür, düz olmaları doğal: orada leke ancak blok eskiden ayrıntı gösterdiyse sayılır
        olu = [e < esik and (self.canli[i] > CANLI or SUTUN * 2 <= i < SUTUN * (SATIR - 4)) for i, e in enumerate(en)]
        return "leke" if len(bitisik(olu)) >= LEKE_BLOK else "temiz"

    def karanlik(self, now, oburu_aydinlik):
        if not oburu_aydinlik:
            self.karanlik_t = None
            return
        self.karanlik_t = self.karanlik_t or now
        if now - self.karanlik_t >= KAPALI_S:
            self.durum = "kapali"


class KameraTemiz:
    """Çevrim: kur() ile başlar. Pilot yalnız okunur."""

    def __init__(self, kameralar, ara_s=3.0):
        self.kam, self.ara = {k: v for k, v in kameralar.items() if v}, ara_s
        self.m = {k: Mercek() for k in self.kam}
        self.calisir = bool(self.kam) and goruntu.var_mi()
        self.sure_ms, self._dur, self._son = 0.0, threading.Event(), {}
        self._kilit = threading.Lock()

    def basla(self, pilot):
        if self.kam and not self.calisir:
            log.warning("Kirli kamera uyarısı kapalı: Pillow yok (python3-pil)")
        if self.calisir:
            threading.Thread(target=self._dongu, args=(pilot,), daemon=True, name="kamera-temiz").start()

    def _dongu(self, pilot):
        while not self._dur.wait(self.ara):
            try:
                self.bak(time.monotonic(), pilot)
            except Exception:
                log.exception("kirli kamera denetimi durdu")     # yan iş: sürüşü ve kamerayı etkilemez
                self.calisir = False
                return

    def bak(self, now, pilot):
        d = pilot.esp.d if pilot.esp and pilot.esp.fresh else {}
        if abs(pilot.v) > V_EN_COK or abs(d.get("gz") or 0.0) > DONUS_EN_COK:
            return
        t0, g = time.perf_counter(), {}
        for k, kam in self.kam.items():
            f = kam.frame
            if f is None or f is self._son.get(k):               # donmuş akış: aynı kareye ikinci kez bakma
                continue
            self._son[k] = f
            if (x := goruntu.gri(f)) is not None:
                g[k] = x
        parlak = {k: sum(x[::7]) / len(x[::7]) for k, x in g.items()}
        with self._kilit:
            for k, x in g.items():
                once, m = self.m[k].durum, self.m[k]
                if parlak[k] >= AYDINLIK:
                    m.kare(x)
                else:
                    m.karanlik(now, parlak[k] < 20 and any(p > 80 for o, p in parlak.items() if o != k))
                if m.durum != once and m.durum in METIN:
                    pilot.notice = (f"{AD[k]} {METIN[m.durum]}: camını sil", now)
                    log.warning("%s %s", AD[k], METIN[m.durum])
        self.sure_ms = round((time.perf_counter() - t0) * 1000, 1)

    def silindi(self, kam):
        with self._kilit:
            self.m[kam].sifirla()

    def kodlar(self):
        return [KOD[k] for k, m in self.m.items() if m.durum in METIN]

    def ozet(self):
        return {k: m.durum for k, m in self.m.items()} if self.calisir else None

    def bitir(self):
        self._dur.set()


def web_kur(app, t):
    """POST /kamera/<on|arka>/silindi: sahip camı sildi. Uç misafir listesinde yok, yalnız sahibe açık."""
    from aiohttp import web

    async def silindi(req):
        if req.headers.get("X-Zifyr") != "1":
            raise web.HTTPForbidden(text="İzin yok")
        if req.match_info["kam"] not in t.m:
            raise web.HTTPNotFound(text="Kamera takılı değil")
        t.silindi(req.match_info["kam"])
        return web.json_response({"kamera": t.ozet()})
    app.router.add_post("/kamera/{kam:on|arka}/silindi", silindi)
