# -*- coding: utf-8 -*-
"""Belgede arama sayfası (/belge, ../sesli-uyarilar.md § Belgede arama). Arama telefonda yapılır (static/belge-ara.js): metin üretilmez, bulunur.
Burada yalnız sayfa ile arıza kodlarının adları verilir; kod tablosu tek yerdedir (zifyr.DTC_TABLE), çözüm adımları static/ariza-cozum.json. Yalnız sahibe açık."""
from pathlib import Path

HERE = Path(__file__).resolve().parent


def kart(p):
    """Ana kartın türü ("beyin", "serit") ya da None: bu kartlarda USB kablosu yoktur, bazı kodların çözüm adımları değişir (ariza-cozum.json)."""
    b = getattr(p.zones, "board", None)
    return b.kart.tur if b is not None and b.uart else None


def kur(app, kodlar):
    from aiohttp import web

    from bakim_web import BASLIK, _json, sahip_mi

    async def sayfa(request):
        if not sahip_mi(request):
            return web.FileResponse(HERE / "static" / "bakim-kapali.html", status=403, headers=BASLIK)
        return web.FileResponse(HERE / "static" / "belge.html", headers=BASLIK)

    async def kod(request):
        if not sahip_mi(request):
            return _json({"hata": "yetki", "metin": "Bu sayfa yalnız araç sahibine açık."}, 403)
        return _json({"kodlar": {k: list(v) for k, v in kodlar.items()}, "kart": kart(app["pilot"])})
    app.router.add_get("/belge", sayfa)
    app.router.add_get("/api/belge/kod", kod)
