# -*- coding: utf-8 -*-
"""Siri ve kestirmelerin aracı gördüğü tek kapı (../sesli-uyarilar.md § Siri ve kestirmeler).

Uygulama kilitli telefonda da çalışabildiği için sınır burada, araçtadır: durum okunur, nöbet AÇILIR, araç ışığıyla buldurulur, "Akşam sürüşü"
rutini çalışır (erisim.md). Sürmek, START, kilit açmak, nöbeti kapatmak ve hızı artırmak bu kapıdan yapılamaz; listede olmayan her iş reddedilir. Yalnız sahibin telefonu girer."""
import json
import time

RET = "Bunu yalnız aracın sahibi yapabilir."


def durum(p, cfg):
    b, s = p.battery, p.pil.ozet()
    c = p.charge or {}
    return {"ad": cfg["kimlik"]["ad"], "pil": None if b.pct is None else round(b.pct), "dk": s["minLeft"], "kademe": s["kademe"],
            "sarjda": bool(c.get("plugged")), "acik": not p.power.dark, "kilitli": bool(p.locked), "nobet": bool(p.nobet and p.nobet.acik)}


def nobet_ac(p):
    if p.nobet is None:
        return "Bu araçta nöbet yok"
    return p.yok("nobet") or p.nobet.ac(p)


def bul(p):
    k = p.konfor
    if k.bul_engeli():
        return "Araç hareket ediyor"
    k.bul.baslat(time.monotonic(), False)
    return None


ISLER = {"nobet": nobet_ac, "bul": bul}                      # tam liste: buraya sürüş, kilit ya da "kapat" eklenmez


def kur(app, pilot, cfg):
    from bakim_web import _json, _kaynak, sahip_mi

    async def oku(request):
        if not sahip_mi(request):
            return _json({"hata": "yetki", "metin": RET}, 403)
        return _json(durum(pilot, cfg))

    async def yap(request):
        if not sahip_mi(request):
            return _json({"hata": "yetki", "metin": RET}, 403)
        if not _kaynak(request) or request.content_type != "application/json" or not 0 < (request.content_length or 0) <= 256:
            return _json({"hata": "istek", "metin": "İstek biçimi yanlış."}, 400)
        try:
            d = json.loads(await request.text())
        except (ValueError, RecursionError):
            d = None
        if isinstance(d, dict) and d.get("is") == "rutin" and d.get("ad") == "aksam" and pilot.erisim:      # adımları kapalı listeden: rutin.py
            ok, yazi = pilot.erisim._rutin("aksam")
            return _json({**durum(pilot, cfg), "yazi": yazi} if ok else {"hata": "ret", "metin": yazi}, 200 if ok else 409)
        f = ISLER.get(d.get("is")) if isinstance(d, dict) and isinstance(d.get("is"), str) else None
        if f is None:
            return _json({"hata": "istek", "metin": "Bu iş kestirmeden yapılamaz."}, 400)
        neden = f(pilot)
        return _json({"hata": "ret", "metin": neden}, 409) if neden else _json(durum(pilot, cfg))
    app.router.add_get("/api/kisayol", oku)
    app.router.add_post("/api/kisayol", yap)
