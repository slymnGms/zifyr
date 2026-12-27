# -*- coding: utf-8 -*-
"""Yarış günü, tek araç: pit durağı (pit.py), kamerada sanal pist (sanal_pist.py) ve kayıtlı rakip (tur_rakip.py). zifyr.py yalnız
kur()'u bilir; telemetrideki anahtar "gun". Buradaki bir hata sürüşü durdurmaz: hata veren özellik kapanır ve ekranda öyle yazar.

Aracı yalnız pit etkiler ve o da yalnız kısar. İşler yalnız sahibindir: yollar yetki.py'nin misafir tablosunda yoktur."""
import logging
import math
import time
from pathlib import Path

import kalici
from pit import Pit
from sanal_pist import SanalPist
from tur_rakip import Rakip, paketle
from yaris_yer import Yer

log = logging.getLogger("zifyr")
PARCA = {"pit_duragi": Pit, "sanal_pist": SanalPist, "tur_rakibi": Rakip}


def denetle(v):
    if not isinstance(v, dict):
        raise ValueError("sözlük değil")
    return {k: q for k, q in v.items() if isinstance(q, dict)}


class Gun:
    def __init__(self, pilot, cfg, merkez, dizin=None, saat=None):
        self.p, self.m, self.saat, self.bozuk = pilot, merkez, saat or time.monotonic, set()
        self.kayit = kalici.Kalici(Path(dizin), "yaris-gunu", denetle) if dizin else None
        v = (self.kayit and self.kayit.veri) or {}
        g = cfg["geometry"]
        self.yer, self._L, self._maks, self._don = Yer(g["front_m"]), g["wheelbase_m"], math.radians(g["max_steer_deg"]), None
        self.parca = {}
        for oz, S in PARCA.items():
            if pilot.oz[oz]["acik"]:
                try:
                    self.parca[S.ad] = S(pilot, self.yer, v.get(S.ad), self.saat)
                except Exception:                            # bozuk ayar: varsayılanla başla
                    self.parca[S.ad] = S(pilot, self.yer, None, self.saat)
        self.pit = self.parca.get("pit")
        self.oteki, merkez.dinleyen = merkez.dinleyen, self  # tanıma karelerini otonom.py ile birlikte okur
        yr = pilot.yardim
        gaz, adim = yr.gaz, yr.adim
        yr.gaz = lambda out, p: self.gaz(gaz(out, p), p)

        def a(now, dt, p):
            adim(now, dt, p)
            self.adim(self.saat(), dt)
        yr.adim = a

    def _dene(self, q, f, varsayilan, *a):
        if q.ad in self.bozuk:
            return varsayilan
        try:
            return f(*a)
        except Exception:
            self.bozuk.add(q.ad)
            log.exception("%s hata verdi, kapatıldı", q.ad)
            return varsayilan

    # ---- isaret_kip.IsaretMerkezi.dinleyen ----
    def gerekli(self, now):
        return bool(self.oteki and self.oteki.gerekli(now)) or any(q.gerekli(now) for q in self.parca.values() if hasattr(q, "gerekli") and q.ad not in self.bozuk)

    def kare(self, t, bul, now):
        if self.oteki:
            self.oteki.kare(t, bul, now)
        for q in self.parca.values():
            if hasattr(q, "kare"):
                self._dene(q, q.kare, None, t, bul or [], now)

    # ---- sürüş ----
    def adim(self, now, dt):
        p, h = self.p, self.p.yardim.h
        ds, don = p.v * dt, h.donus_top
        dth = -(don - self._don) if self._don is not None and not p.yardim.bozuk and h.taze(now) else ds * math.tan(p.out_s * self._maks) / self._L
        self._don = don
        self.yer.yol(now, ds, dth)
        for q in self.parca.values():
            self._dene(q, q.adim, None, now, dt)

    def gaz(self, out, p):
        if not self.pit:
            return out
        y = self._dene(self.pit, self.pit.gaz, out, out, p)
        return min(out, y) if p.esc_fwd else y if abs(y) <= abs(out) else out      # ikinci kilit: pit gazı hiç artıramaz

    # ---- sahibin işleri ----
    def is_(self, ad, ne, d):
        """Dönüş: None ya da ret metni."""
        q = self.parca.get(ad)
        if q is None or ad in self.bozuk:
            return "Bu araçta yok" if q is None else "Bu özellik hata verdi, aracı yeniden başlat"
        ayar = lambda: q.ayarla(d) or self.sakla()           # noqa: E731
        f = {"pit": {"cagir": lambda: q.cagir(), "vazgec": lambda: q.vazgec(), "ayar": ayar, "devret": lambda: q.devret(), "devirVazgec": lambda: q.devirden_vazgec()},
             "sanal": {"ac": lambda: self._tanima() or q.ac(), "kapat": lambda: q.birak(), "ayar": ayar},
             "rakip": {"yukle": lambda: q.sec(d.get("kayit") or {}) or self.sakla(), "birak": lambda: q.sec(None) or self.sakla()}}[ad].get(ne)
        return f() if f else "İstek anlaşılmadı"

    def _tanima(self):
        t = self.m.tanici
        return t.neden(self.saat()) if t.hata or t.kamera is None else None

    def sakla(self):
        if self.kayit:
            v = {}
            if "pit" in self.parca:
                v["pit"] = {"sure": self.parca["pit"].sure}
            if "sanal" in self.parca:
                v["sanal"] = {"engel": self.parca["sanal"].engel}
            if "rakip" in self.parca:
                v["rakip"] = {"kayit": self.parca["rakip"].kayit}
            self.kayit.yaz(v)

    def ozet(self):
        now = self.saat()
        return {ad: {"bozuk": True} if ad in self.bozuk else self._dene(q, q.ozet, {"bozuk": True}, now) for ad, q in self.parca.items()}


def kur(app, pilot, cfg, sim):
    """build_app'ten, dinamik.kur'dan sonra."""
    import asyncio

    from aiohttp import web

    import olcum_kaydi
    import tur_kiyas
    from yetki import MISAFIR, SAHIP, Hata
    if pilot.isaret is None:
        return None
    kapi, y = app["kapi"], app["kapi"].y
    g = app["yaris_gunu"] = pilot.yaris_gunu = Gun(pilot, cfg, pilot.isaret, olcum_kaydi.klasor(sim).parent)
    depo = tur_kiyas.Depo(pilot.isaret.tur.klasor)
    if g.pit:
        g.pit.y = y
        g.pit.ekranlar = lambda: [b for b in kapi.baglar if b.oturum.rol in (SAHIP, MISAFIR) and not (b.oturum.beklemede or b.oturum.yaris or b.oturum.program)]
        sur = y.sur
        y.sur = lambda bag, t, s, boost=False: "devir" if g.pit.sur(bag) else sur(bag, t, s, boost)
    oku = pilot.telemetry
    pilot.telemetry = lambda: {**oku(), "gun": g.ozet()}

    async def yap(request):
        d = await kapi._json(request)
        if request.match_info["ad"] not in ("pit", "sanal", "rakip"):
            raise Hata("istek", "İstek anlaşılmadı.", 404)
        if n := g.is_(request.match_info["ad"], request.match_info["ne"], d):
            raise Hata("olmadi", n, 409)
        return kapi._tamam(**g.ozet())

    async def tur(request):
        """Kendi turunun paylaşılacak kaydı."""
        if "rakip" not in g.parca:
            raise Hata("yok", "Bu araçta yok.", 409)
        if abs(pilot.v) > 0.05 or abs(pilot.out_t) > 0.02:
            raise Hata("suruyor", "Turlara araç dururken bakılır.", 409)
        kimlik, _, sira = request.query.get("tur", "").rpartition(":")

        def al():
            p = next((p for p in depo._dosyalar() if p.name == kimlik + ".jsonl.gz"), None)      # yol istekten kurulmaz
            if p is None or not (sira.isascii() and sira.isdigit()):
                raise Hata("yok", "Kayıt bulunamadı.", 404)
            return paketle(request.query.get("ad") or cfg["kimlik"]["ad"], depo.ac(p).ornekle(int(sira)))
        try:
            d = await asyncio.get_running_loop().run_in_executor(None, al)
        except (tur_kiyas.Hata, OSError, EOFError, ValueError, KeyError, TypeError, IndexError) as h:
            raise Hata("bozuk", str(h) if isinstance(h, tur_kiyas.Hata) else "Kayıt okunamadı.", 422) from h
        return web.json_response(d, headers={"Cache-Control": "no-store"})

    app.router.add_get("/api/yaris-gunu/tur", tur)
    app.router.add_post("/api/yaris-gunu/{ad}/{ne}", yap)

    async def kapat(app):
        if g.kayit:
            g.kayit.kapat()
    app.on_cleanup.append(kapat)
    return g
