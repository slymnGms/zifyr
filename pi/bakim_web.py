# -*- coding: utf-8 -*-
"""Zifyr bakım ekranının HTTP uçları ve TEK yetki sorusu (sahip_mi). Kurallar bakim.py ve ayar.py içindedir.

Yetki: misafir.py kuruluysa (app["kapi"]) oturumu o tanır, burada yalnız rolüne bakılır. Kurulu değilse bakım ekranı araçta KAPALIDIR;
yalnız --sim ile, bu bilgisayardan (127.0.0.1) açılır. Burada parola ya da oturum yoktur."""
import asyncio
import json
import logging
import time
from pathlib import Path
from urllib.parse import urlsplit

from aiohttp import web

from bakim import AyarHatasi, Hata

HERE = Path(__file__).resolve().parent
SAHIP = "sahip"                          # yetki.py SAHIP ile aynı
YEREL = {"127.0.0.1", "::1"}
YEREL_AD = {"localhost", "127.0.0.1", "::1"}
BASLIK = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
          "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; "
                                     "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"}
RET = "Bakım ekranı yalnız araç sahibine açık."
log = logging.getLogger("zifyr")


def _host(metin):
    try:
        return (urlsplit("//" + (metin or "")).hostname or "").lower()
    except ValueError:
        return ""


def _yerel(request):
    """Host da denetlenir: başka bir sitenin adı 127.0.0.1'e çözülse bile (DNS rebinding) kabul edilmez."""
    return request.remote in YEREL and _host(request.host) in YEREL_AD


def sahip_mi(request):
    """Bakım yetkisi. Bilinmeyen her durumda hayır."""
    app = request.app
    kapi = app.get("kapi")
    if kapi is not None:
        o = request.get("oturum")
        if o is None or getattr(o, "rol", None) != SAHIP or not kapi.y.gecerli(o):
            return False
        return o is not getattr(kapi, "acik", None) or _yerel(request)      # --yetkisiz oturumu: giriş yok, o yüzden yalnız bu bilgisayar
    return app.get("bakim_yerel") is True and _yerel(request)


def _kaynak(request):
    k = request.headers.get("Origin")
    return k is None or (bool(request.host) and urlsplit(k).netloc.lower() == request.host.lower())


def _json(d, kod=200, **ek):
    return web.json_response(d, status=kod, headers={**BASLIK, **ek})


def _uc(f, govde=False):
    async def isle(request):
        if not sahip_mi(request):
            return _json({"hata": "yetki", "metin": RET}, 403)
        b, d = request.app["bakim"], None
        if govde:
            if not _kaynak(request) or request.content_type != "application/json":
                return _json({"hata": "kaynak", "metin": "İstek başka bir sayfadan geldi ya da biçimi yanlış."}, 403)
            if request.content_length is None or request.content_length > 32768:
                return _json({"hata": "istek", "metin": "İstek çok büyük."}, 413)
            try:
                d = json.loads(await request.text())
            except (ValueError, RecursionError):
                d = None
            if not isinstance(d, dict):
                return _json({"hata": "istek", "metin": "İstek biçimi yanlış."}, 400)
        try:
            b.saat.telefon(float(request.headers["X-Zifyr-Saat"]))      # Pi'nin saat pili yok
        except (KeyError, ValueError):
            pass
        try:
            ek = await f(b, d) if asyncio.iscoroutinefunction(f) else f(b, d)
        except Hata as h:
            return _json({"hata": "ret", "metin": h.metin}, h.kod)
        except AyarHatasi as h:
            return _json({"hata": "ayar", "metin": str(h)}, 400)
        return ek if isinstance(ek, web.StreamResponse) else _json({**b.durum(), **(ek or {})})
    return isle


async def sayfa(request):
    if not sahip_mi(request):
        return web.FileResponse(HERE / "static" / "bakim-kapali.html", status=403, headers=BASLIK)
    return web.FileResponse(HERE / "static" / "bakim.html", headers=BASLIK)


def servis_mesaji(request, pilot):
    """Ayrıntılı paneldeki servis düğmesi (websocket "service"): aynı yetki, aynı kurallar."""
    try:
        if not sahip_mi(request):
            raise Hata(RET, 403)
        request.app["bakim"].mod(not pilot.service)
    except Hata as h:
        pilot.notice = (h.metin, time.monotonic())


def _mod(b, d):
    if not isinstance(d.get("on"), bool):
        raise Hata("Bakım modu açık ya da kapalı olmalı.", 400)
    b.mod(d["on"])


def _geri(b, d):
    if isinstance(d.get("no"), bool) or not isinstance(d.get("no"), int):
        raise Hata("Geri alınacak kaydı seç.", 400)
    b.takip.geri_al(d["no"])


async def _egim(b, d):
    b._modda()
    o = []
    for _ in range(12):
        o.append(b.egim_oku())
        await asyncio.sleep(0.1)
    return {"goster": b.egim_goster(o)}


def _tarih(b):
    t = b.saat.simdi()
    return time.strftime("%Y-%m-%d", time.localtime(t)) if t else "tarihsiz"


def _dosya(metin, tur, ad):
    return web.Response(body=metin.encode("utf-8"), headers={**BASLIK, "Content-Type": tur, "Content-Disposition": f'attachment; filename="{ad}"'})


def kur(app, bakim, yerel):
    """yerel: sunucu --sim ile mi başlatıldı (donanım açılamayınca kendiliğinden geçilen benzetim sayılmaz)."""
    app["bakim"], app["bakim_yerel"] = bakim, yerel is True
    r = app.router
    r.add_get("/bakim", sayfa)
    r.add_get("/api/bakim", _uc(lambda b, d: None))
    r.add_get("/api/bakim/kayit.csv", _uc(lambda b, d: _dosya(b.takip.csv(), "text/csv; charset=utf-8", f"zifyr-bakim-{_tarih(b)}.csv")))
    r.add_get("/api/bakim/yedek.json", _uc(lambda b, d: _dosya(json.dumps(b.yedek(), ensure_ascii=False, indent=1), "application/json", f"zifyr-ayar-{_tarih(b)}.json")))
    for yol, f in {"mod": _mod, "is/yapildi": lambda b, d: {"kayit": b.takip.yapildi(d.get("is"))["no"]}, "is/geri-al": _geri,
                   "ayar/goster": lambda b, d: {"goster": b.goster(d.get("degerler"))}, "ayar/uygula": lambda b, d: {"uygulanan": len(b.uygula(d.get("onay")))},
                   "ayar/geri-al": lambda b, d: {"uygulanan": len(b.ayar_geri())}, "yedek/goster": lambda b, d: {"goster": b.yedek_goster(d.get("yedek"))},
                   "fabrika/goster": lambda b, d: {"goster": b.fabrika()}, "egim/goster": _egim,
                   "sina": lambda b, d: b.sina(d.get("ne"), d), "sina/dur": lambda b, d: b.sina_dur()}.items():
        r.add_post("/api/bakim/" + yol, _uc(f, govde=True))

    async def gorev():
        while True:
            try:
                bakim.tik(time.monotonic())
            except Exception:                                # sayaç ya da kontrol hatası sürüşü etkilemez
                log.exception("bakım görevi hata verdi")
                await asyncio.sleep(5)
            await asyncio.sleep(0.1)

    async def basla(app):
        app["bakim_gorev"] = asyncio.create_task(gorev())

    async def bitir(app):
        app["bakim_gorev"].cancel()
        await asyncio.get_running_loop().run_in_executor(None, bakim.kapat)

    app.on_startup.append(basla)
    app.on_cleanup.append(bitir)
