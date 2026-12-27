# -*- coding: utf-8 -*-
"""Araç sağlığı ve güvenliği (/teshis): beş teşhis modülünü araca ve web'e bağlar. Yalnız sahibe açık. Belge: ../teshis.md."""
import asyncio
import json
import logging
import os
import time
from pathlib import Path

import guvenlik_gunlugu as gg
import kayit_saglik as ks
from kurulum_denet import Denetim
from park_sina import ParkSina, sapma_oku
from yuvarlanma import Yuvarlanma

HERE = Path(__file__).resolve().parent
log = logging.getLogger("zifyr")


class Teshis:
    def __init__(self, yuvarlanma, park, saglik, gunluk, denetim):
        self.yuvarlanma, self.park, self.saglik, self.gunluk, self.denetim = yuvarlanma, park, saglik, gunluk, denetim
        self.gecmis = None                                   # saglik_gecmisi.py takar
        self.sonuc, self._sustu = None, set()                # sonuc: son kurulum denetimi, yalnız bellekte

    def adim(self, now, p):
        """Pilot döngüsü (50 Hz). Buradaki hata sürüşü durdurmaz, bir kez yazılır."""
        for ad in ("yuvarlanma", "park", "saglik", "gunluk", "gecmis"):
            m = getattr(self, ad)
            if m is None:
                continue
            try:
                m.adim(now, p)
            except Exception:
                if ad not in self._sustu:
                    self._sustu.add(ad)
                    log.exception("Teşhis (%s) hata verdi, sürüş etkilenmez", ad)

    def kapat(self):
        for m in (self.gunluk, *((self.gecmis,) if self.gecmis else ()), *(x.kayit for x in (self.yuvarlanma, self.park, self.saglik) if x)):
            try:
                m.kapat()
            except Exception:
                log.exception("Teşhis kaydı kapatılamadı")


def _kaynaklar(app, pilot):
    """Araçtaki bütün yazıcılar: {ad: şu an hata veriyor mu}"""
    def topla():
        o, b, n = pilot.olcumler, pilot.bakim, pilot.nobet
        d = {"Sürüş kaydı": bool(o and o.kayit.y.hata == "disk")}
        for ad, m in (("Bakım kaydı", getattr(b, "takip", None)), ("Kullanım sayacı", getattr(b, "kullanim", None)), ("Ayar kaydı", getattr(b, "ayar", None))):
            d[ad] = bool(getattr(getattr(m, "kayit", None), "hata", None))
        d["Nöbet kaydı"] = bool(getattr(n, "hata", None))
        return d
    return topla


def uc_kur(app, ozet, is_=None):
    """/api/teshis ve /api/saglik uçlarının ortak kapısı: yalnız sahip, aynı sayfadan, küçük JSON. f(d, istek) → None ya da ret metni.
    is_: özeti hesaplayan iş parçacığı (dosya okuyan özetler için)."""
    from bakim_web import _json, _kaynak, sahip_mi

    async def ozetle(f):
        return await is_(f) if is_ else f()

    def uc(f, govde=True):
        async def isle(request):
            if not sahip_mi(request):
                return _json({"hata": "yetki", "metin": "Bu sayfa yalnız araç sahibine açık."}, 403)
            d = None
            if govde:
                if not _kaynak(request) or request.content_type != "application/json":
                    return _json({"hata": "kaynak", "metin": "İstek başka bir sayfadan geldi ya da biçimi yanlış."}, 403)
                if request.content_length is None or request.content_length > 2048:
                    return _json({"hata": "istek", "metin": "İstek çok büyük."}, 413)
                try:
                    d = json.loads(await request.text())
                except (ValueError, RecursionError):
                    d = None
                if not isinstance(d, dict):
                    return _json({"hata": "istek", "metin": "İstek biçimi yanlış."}, 400)
            try:
                app["bakim"].saat.telefon(float(request.headers["X-Zifyr-Saat"]))
            except (KeyError, ValueError):
                pass
            neden = await f(d, request) if f else None
            return _json({"hata": "ret", "metin": neden}, 409) if neden else _json(await ozetle(ozet))
        return isle
    return uc


def kur(app, pilot, cfg, args):
    """build_app'ten, bakım kurulduktan sonra."""
    from aiohttp import web

    import misafir
    from bakim_web import BASLIK, sahip_mi
    from olcum_kaydi import klasor
    sim = bool(app["sim"])
    dizin = klasor(sim).parent
    saat = lambda: s.simdi() if (s := getattr(getattr(pilot.bakim, "kullanim", None), "saat", None)) else None      # noqa: E731
    park = ParkSina(dizin, saat, sapma_oku(os.environ.get("ZIFYR_SIM_PARK")) if sim else None) if pilot.sonar.units else None
    yuv = Yuvarlanma(dizin, saat) if cfg["drive"] == "car" and pilot.oz["yuvarlanma"]["acik"] else None
    kapi = app["kapi"]
    try:
        surum = json.loads((HERE / "surum.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        surum = {}

    def kartlar():
        z = pilot.zones
        return [] if z is None else [{"ad": {"F": "Ön kart", "M": "Ana kart", "R": "Arka kart"}[k], "surum": v["fw"] if v["online"] else None}
                                     for k, v in z.z.items() if k in getattr(z, "beklenen", z.z)]
    t = pilot.teshis = app["teshis"] = Teshis(
        yuv, park, ks.KayitSaglik(dizin, _kaynaklar(app, pilot), saat), gg.Gunluk(dizin, saat),
        Denetim(bool(getattr(args, "cert", None)), [kapi.y.dosya, getattr(args, "key", None)], kartlar, surum.get("kart_en_az", "0.0.0"), surum.get("surum"), pi=not sim))
    app.middlewares.append(t.gunluk.katman(misafir.cihaz_adi))

    def ozet():
        now = time.monotonic()
        return {"sim": sim, "yuvarlanma": yuv and yuv.ozet(pilot, now), "park": park and park.ozet(pilot, now), "kayit": t.saglik.ozet(),
                "gunluk": t.gunluk.ozet(), "kurulum": t.sonuc}

    uc = uc_kur(app, ozet)

    async def yuvarlanma_(d, r):
        if yuv is None:
            return "Bu araçta teker hızı ölçülmüyor."
        if d.get("is") == "basla":
            return yuv.basla(d.get("zemin") if isinstance(d.get("zemin"), str) else None, d.get("onay"), pilot, time.monotonic())
        if d.get("is") not in ("iptal", "sil"):
            return "İstek anlaşılmadı."
        yuv.iptal() if d["is"] == "iptal" else yuv.sil()

    async def park_(d, r):
        if park is None:
            return "Bu araçta park sensörü yok."
        return park.basla(d.get("yon") if isinstance(d.get("yon"), str) else None, pilot, time.monotonic())

    async def yedek_(d, r):
        t.saglik.yedeklendi()

    async def gunluk_(d, r):
        t.gunluk.sil(gg.ad(r.get("oturum")))

    async def denetle_(d, r):
        t.sonuc = {"saat": saat(), "liste": await asyncio.get_running_loop().run_in_executor(None, t.denetim.calis)}

    async def sayfa(request):
        if not sahip_mi(request):
            return web.FileResponse(HERE / "static" / "bakim-kapali.html", status=403, headers=BASLIK)
        return web.FileResponse(HERE / "static" / "teshis.html", headers=BASLIK)
    r = app.router
    r.add_get("/teshis", sayfa)
    r.add_get("/api/teshis", uc(None, govde=False))
    for yol, f in {"yuvarlanma": yuvarlanma_, "park": park_, "yedek": yedek_, "gunluk-sil": gunluk_, "denetle": denetle_}.items():
        r.add_post("/api/teshis/" + yol, uc(f))

    async def gorev():
        while True:
            try:
                await asyncio.get_running_loop().run_in_executor(None, t.saglik.tara)
            except Exception:
                log.exception("Kayıt sağlığı taraması hata verdi")
            await asyncio.sleep(ks.ARA_S)

    async def basla(app):
        app["teshis_gorev"] = asyncio.create_task(gorev())

    async def bitir(app):
        app["teshis_gorev"].cancel()
        await asyncio.get_running_loop().run_in_executor(None, t.kapat)
    app.on_startup.append(basla)
    app.on_cleanup.append(bitir)                             # stop_all'dan sonra: önce motor nötre
    return t
