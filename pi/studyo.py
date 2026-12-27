# -*- coding: utf-8 -*-
"""Stüdyo sayfası (../sanal-garaj.md): sanal garaj ve kaplama. Yalnız araç sahibi; araca komut göndermez, hiçbir ayar yazmaz.

Fotoğraf sekmesinin ucu burada yoktur: onu yalnız benzetim ekler, gerçek araçta sekme görünmez."""
import asyncio
import base64
import collections
import gzip
import hashlib
import json
import logging
import re
from pathlib import Path

import kaplama
import sanal_garaj

HERE = Path(__file__).resolve().parent
log = logging.getLogger("zifyr")
DUR = "Araç hareket ederken şablon hesaplanmaz. Önce dur."


def baslik(html):
    """Bakım sayfalarının güvenlik başlığı + 3B modelin gerektirdikleri: sayfadaki tek modül haritası (özetiyle) ve Draco çözücüsü (blob işçi, wasm)."""
    from bakim_web import BASLIK
    m = re.search(r'<script type="importmap">(.*?)</script>', html, re.S).group(1)
    oz = base64.b64encode(hashlib.sha256(m.encode()).digest()).decode()
    p = BASLIK["Content-Security-Policy"].replace("script-src 'self'", f"script-src 'self' 'sha256-{oz}' 'wasm-unsafe-eval' blob:").replace("img-src 'self'", "img-src 'self' blob:").replace("connect-src 'self'", "connect-src 'self' blob:")
    return {**BASLIK, "Content-Security-Policy": p + "; worker-src 'self' blob:"}


def kur(app, pilot, sim):
    """build_app'ten."""
    from aiohttp import web

    from bakim_web import BASLIK, _json, _kaynak, sahip_mi
    oz, kilit, hazir = pilot.oz, [], collections.OrderedDict()      # hazir: son önizlemeler (tasarım → sıkışmış JSON)
    kok = HERE / "static"
    ust = baslik((kok / "studyo.html").read_text(encoding="utf-8"))

    async def hesapla(f):
        """Hesap yan iş parçacığında ve teker teker; sürüş döngüsü beklemesin diye yalnız araç dururken."""
        if not pilot.kumanda.hareketsiz():
            raise ValueError(DUR)
        if not kilit:
            kilit.append(asyncio.Lock())                     # build_app olay döngüsünden önce çalışır; Python 3.9 kilidi orada kurdurmaz
        async with kilit[0]:
            return await asyncio.get_running_loop().run_in_executor(None, f)

    def kapi(f, anahtar):
        async def isle(request):
            if not sahip_mi(request):
                return _json({"hata": "yetki", "metin": "Bu sayfa yalnız araç sahibine açık."}, 403)
            if anahtar and not oz[anahtar]["acik"]:
                return _json({"hata": "yok", "metin": "Bu özellik bu araçta yok."}, 409)
            try:
                return await f(request)
            except ValueError as h:
                return _json({"hata": "ret", "metin": str(h)}, 409)
            except Exception:
                log.exception("Stüdyo hesabı hata verdi")
                return _json({"hata": "ic", "metin": "Hesaplanamadı. Yeniden dene."}, 500)
        return isle

    async def govde(request):
        if not _kaynak(request) or request.content_type != "application/json" or request.content_length is None or request.content_length > 4096:
            raise ValueError("İstek anlaşılmadı.")
        try:
            return json.loads(await request.text())
        except (ValueError, RecursionError):
            raise ValueError("İstek anlaşılmadı.") from None

    async def ozet(request):
        D = kaplama.DESEN
        return _json({"sim": bool(sim), "zifyr": pilot.cfg.get("arac", "zifyr") == "zifyr",
                      "garaj": {**sanal_garaj.secenekler(), "enCok": sanal_garaj.EN_COK - 1} if oz["sanal_garaj"]["acik"] else None,
                      "kaplama": {"desen": {k: {"ad": a, "yer": y, "ayar": s} for k, (a, y, s) in D.items()}, "renk": {k: {"ad": a, "hex": h} for k, (a, h) in kaplama.RENK.items()},
                                  "zemin": kaplama.ZEMIN, "yer": kaplama.YER, "ornek": kaplama.ORNEK, "enCok": kaplama.EN_COK_KATMAN} if oz["kaplama_studyosu"]["acik"] else None})

    async def garaj(request):
        d = await govde(request)
        return _json({"liste": sanal_garaj.kiyas(d.get("secim") if isinstance(d, dict) else None)})

    async def onizle(request):
        t = kaplama.oku(await govde(request))
        k = json.dumps(t, sort_keys=True)
        if k not in hazir:                                   # ≈ 1 MB üçgen; sıkıştırma da sürüş döngüsünün dışında
            hazir[k] = await hesapla(lambda: gzip.compress(json.dumps({"folyo": kaplama.onizleme(t)}, ensure_ascii=False, separators=(",", ":")).encode(), 5))
            while len(hazir) > 4:
                hazir.popitem(last=False)
        hazir.move_to_end(k)
        return web.Response(body=hazir[k], headers={**BASLIK, "Content-Encoding": "gzip"}, content_type="application/json", charset="utf-8")

    async def sablon(request):
        try:
            d = json.loads(request.query.get("t", "")[:4096])
        except (ValueError, RecursionError):
            d = None
        t, tur = kaplama.oku(d), request.match_info["tur"]
        veri = await hesapla(lambda: (kaplama.pdf if tur == "pdf" else kaplama.zipla)(kaplama.sayfalar(t)))
        return web.Response(body=veri, headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "Content-Type": "application/" + tur,
                                                "Content-Disposition": f'attachment; filename="zifyr-kaplama.{tur}"'})

    async def sayfa(request):
        if not sahip_mi(request):
            return web.FileResponse(kok / "bakim-kapali.html", status=403, headers=BASLIK)
        return web.FileResponse(kok / "studyo.html", headers=ust)
    r = app.router
    r.add_get("/studyo", sayfa)
    r.add_get("/api/studyo", kapi(ozet, None))
    r.add_post("/api/studyo/garaj", kapi(garaj, "sanal_garaj"))
    r.add_post("/api/studyo/kaplama", kapi(onizle, "kaplama_studyosu"))
    r.add_get("/api/studyo/sablon.{tur:pdf|zip}", kapi(sablon, "kaplama_studyosu"))
