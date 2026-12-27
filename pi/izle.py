# -*- coding: utf-8 -*-
"""Kenarda canlı pit ekranı (../yaris/pit-ekrani.md): sahibin davet ettiği ikinci telefon ya da tablet aracı yalnız izler.

İzleyici ayrı bir roldür (yetki.py): açabildiği tek uç /ws/izle, gönderebildiği tek ileti STOP'tur. Sürüş komutu burada tanınmaz, Yetki.sur
da bu rolü reddeder. Kamera görüntüsü hiç gitmez; konum yalnız sahip açarsa ve ilk noktaya göre metre olarak gider, izin saklanmaz."""
import asyncio
import hmac
import json
import logging
import math
import secrets
import time

from yetki import DAVET_SN, IZLEYICI, SAHIP, Hata, Oturum, ozet

log = logging.getLogger("zifyr")
EN_COK, SURE_SN, HZ, IKIZ_HZ = 3, 4 * 3600, 5, 20                         # aynı anda izleyici; oturum süresi


class Izle:
    def __init__(self, pilot, yetki, saat=time.monotonic):
        self.p, self.y, self.saat = pilot, yetki, saat
        self.davet, self.konum, self.ilk = None, False, None

    def izleyenler(self):
        return [o for o in self.y.oturumlar.values() if o.rol == IZLEYICI and self.y.gecerli(o)]

    def _yer_var(self):
        if len(self.izleyenler()) >= EN_COK:
            raise Hata("dolu", f"En çok {EN_COK} ekran izleyebilir. Önce izleyenleri çıkar.", 409)

    def davet_yarat(self):
        self._yer_var()
        self.davet = {"anahtar": secrets.token_urlsafe(24), "bitis": self.saat() + DAVET_SN}

    def davet_gecerli(self):
        if self.davet and self.saat() >= self.davet["bitis"]:
            self.davet = None
        return self.davet

    def davet_kullan(self, anahtar, ip):
        s = self.y.sinir
        if s.dolu(ip):
            raise Hata("cok", "Çok fazla deneme oldu. Bir dakika bekle.", 429)
        d = self.davet_gecerli()
        if not (d and isinstance(anahtar, str) and len(anahtar) <= 128 and hmac.compare_digest(ozet(anahtar), ozet(d["anahtar"]))):
            s.yanlis(ip)
            raise Hata("gecersiz", "Bu davet kullanılmış ya da süresi dolmuş. Araç sahibinden yeni davet iste.", 403)
        self._yer_var()
        self.davet = None
        return self.y._ekle(o := Oturum(IZLEYICI, self.y.arac, ad="Pit ekranı", kamera=False, bitis=self.saat() + SURE_SN)), o

    def bitir(self):
        self.davet = None
        for o in self.izleyenler():
            self.y.bitir(o, "sahip")

    def konum_izni(self, acik):
        self.konum, self.ilk = acik is True, None

    # ---- izleyiciye giden ----
    def _konum(self, nav):
        """İlk noktaya göre (doğu, kuzey) metre; dünya üzerindeki yer gitmez."""
        if not self.konum:
            return None
        if not nav.get("ok") or not nav.get("fix") or nav.get("lat") is None or nav.get("lon") is None:
            return {"x": None, "y": None}
        self.ilk = self.ilk or (nav["lat"], nav["lon"])
        k = math.pi / 180 * 6371000
        return {"x": round((nav["lon"] - self.ilk[1]) * k * math.cos(math.radians(self.ilk[0])), 1), "y": round((nav["lat"] - self.ilk[0]) * k, 1)}

    def veri(self):
        """Süzülmüş telemetri: buraya yazılmayan hiçbir alan (konum, kayıt, nöbet, bakım) izleyiciye gitmez."""
        t, p = self.p.telemetry(), self.p
        b, isi = t.get("battery") or {}, (t.get("koruma") or {}).get("isi") or {}
        L, g = (t.get("isaret") or {}).get("tur") or {}, t.get("gun") or {}
        pit = g.get("pit") or {}
        return {"type": "izle", "kilitli": p.locked, "acik": p.power.drive_ok, "suren": self.y.surucu is not None or p.source is not None,
                "hiz": round(abs(p.v) * 3.6, 1) if p.oz["hiz_olcumu"]["acik"] else None, "gaz": round(100 * p.out_t),
                "asistan": t.get("stage"), "uyari": t.get("notice"), "engel": t.get("block"),
                "tur": {**{k: L.get(k) for k in ("sayi", "sure", "son", "en_iyi", "fark")}, "turlar": (L.get("turlar") or [])[-8:]} if L.get("acik") else None,
                "pil": {k: b.get(k) for k in ("pct", "v", "a", "minLeft", "state")} if b.get("takili") else None,
                "isi": {"motor": (isi.get("motor") or {}).get("c"), "esc": (isi.get("esc") or {}).get("c"), "pil": b.get("temp"), "pi": None if t.get("temp") is None else round(t["temp"])},
                "pit": {k: pit.get(k) for k in ("evre", "kalan", "sayi")} if pit.get("evre") else None,
                "rakip": (g.get("rakip") or {}).get("fark"), "konum": self._konum(t.get("nav") or {})}


    # ---- canlı ikize giden ----
    def ikiz_selam(self):
        p, g = self.p, self.p.cfg["geometry"]
        return {"type": "selam", "surum": 1, "ad": p.cfg["kimlik"]["ad"], "arac": p.cfg.get("arac", "zifyr"), "direksiyon_derece": g["max_steer_deg"], "aks_m": g["wheelbase_m"]}

    def ikiz_veri(self):
        """Yer (GPS), görüntü, kayıt ve arıza gitmez; yön yoktur, yalnız dönme hızı vardır. Ölçülmeyen değer null'dur."""
        p = self.p
        d = p.esp.d if p.esp is not None and p.esp.fresh else {}
        gz = d.get("gz")
        return {"type": "ikiz", "t": round(time.monotonic(), 3), "v": round(p.v, 3) if p.speed_src in ("wheel", "sim") else None,
                "donme": round(gz, 2) if isinstance(gz, (int, float)) and math.isfinite(gz) else None, "gaz": round(p.out_t, 3), "direksiyon": round(p.out_s, 3), "kilitli": bool(p.locked)}


def kur(app, pilot):
    from aiohttp import WSMsgType, web

    from karekod import svg
    kapi = app["kapi"]
    y = kapi.y
    k = app["izle"] = Izle(pilot, y)

    def davet_ozet(request):
        d = k.davet_gecerli()
        if not d:
            return None
        b = kapi._baglanti(request, d["anahtar"]).replace("#d=", "#i=")
        return {"baglanti": b, "kare": svg(b), "kalan": int(d["bitis"] - y.saat())}

    def durum(request):
        return kapi._tamam(davet=davet_ozet(request), izleyen=len(k.izleyenler()), enCok=EN_COK, konum=k.konum, konumVar=pilot.oz["konum"]["acik"])

    async def sayfa(request):
        return kapi._sayfa("izle-davet.html")

    async def oku_(request):
        return durum(request)

    async def davet(request):
        await kapi._json(request)
        kapi._baglanti(request, "")
        k.davet_yarat()
        return durum(request)

    async def iptal(request):
        k.davet = None
        return durum(request)

    async def bitir(request):
        k.bitir()
        return durum(request)

    async def konum(request):
        d = await kapi._json(request)
        if not isinstance(d.get("acik"), bool):
            raise Hata("istek", "İstek anlaşılmadı.", 400)
        k.konum_izni(d["acik"])
        return durum(request)

    async def kullan(request):
        d, o = await kapi._json(request), request["oturum"]
        if o and o.rol != IZLEYICI:
            raise Hata("zaten", "Bu telefon zaten araca bağlı. Daveti izleyecek telefonda aç.", 403)
        anahtar, _ = k.davet_kullan(d.get("davet"), request.remote or "?")
        yanit = kapi._tamam()
        kapi._cerez(request, yanit, anahtar, SURE_SN + 60)
        return yanit

    async def ws_izle(request):
        """İzleyici ekranı (sahip de açabilir). Yalnız STOP dinlenir."""
        o = request["oturum"]
        if sum(b.oturum is o for b in kapi.baglar) >= 6:
            raise Hata("cok", "Bu sayfa çok fazla sekmede açık.", 429)
        ws = web.WebSocketResponse(heartbeat=5, max_msg_size=1024)
        await ws.prepare(request)
        bag = kapi.baglandi(request, ws)

        async def yolla():
            while not ws.closed:
                await ws.send_json({**k.veri(), "sahip": o.rol == SAHIP})
                await asyncio.sleep(1 / HZ)

        g = asyncio.ensure_future(yolla())
        try:
            async for msg in ws:
                if msg.type != WSMsgType.TEXT:
                    continue
                try:
                    d = json.loads(msg.data)
                except (ValueError, RecursionError):
                    continue
                if isinstance(d, dict) and d.get("type") == "stop":
                    y.dur(o)
                    log.warning("STOP: pit ekranı %s", o.kimlik)
        finally:
            g.cancel()
            kapi.ayrildi(bag)
        return ws

    async def ws_ikiz(request):
        """Bilgisayardaki canlı ikiz (../ev.md): sürüşün ölçümleri. Gelen hiçbir ileti okunmaz; ikizin uyarısı araca dönemez."""
        if sum(b.oturum is request["oturum"] for b in kapi.baglar) >= 6:
            raise Hata("cok", "Bu sayfa çok fazla sekmede açık.", 429)
        ws = web.WebSocketResponse(heartbeat=5, max_msg_size=1024)
        await ws.prepare(request)
        bag = kapi.baglandi(request, ws)

        async def yolla():
            await ws.send_json(k.ikiz_selam())
            while not ws.closed:
                await ws.send_json(k.ikiz_veri())
                await asyncio.sleep(1 / IKIZ_HZ)

        g = asyncio.ensure_future(yolla())
        try:
            async for _ in ws:
                pass
        finally:
            g.cancel()
            kapi.ayrildi(bag)
        return ws

    app.router.add_get("/ws/ikiz", ws_ikiz)
    app.router.add_get("/izle", sayfa)                   # sahibin davet sayfası
    app.router.add_get("/ws/izle", ws_izle)
    app.router.add_get("/api/izle", oku_)
    for yol, f in {"davet": davet, "iptal": iptal, "bitir": bitir, "konum": konum, "kullan": kullan}.items():
        app.router.add_post("/api/izle/" + yol, f)
    return k
