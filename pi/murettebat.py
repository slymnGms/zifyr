# -*- coding: utf-8 -*-
"""Mürettebat kipi (../operasyon.md): biri sürer, ikinci telefon enerjiyi, ışığı, radarı ve operasyonun hedefini yönetir.

Mürettebat ayrı bir roldür (yetki.py): açabildiği tek uç /ws/murettebat'tır. Sürüş iletisi burada tanınmaz, Yetki.sur da bu rolü reddeder;
STOP her zaman geçer, kaldıramaz. Kamera görüntüsü ve konum gitmez.

Enerji altı puandır. Sürüşe az puan vermek yalnız gazı kısar (en çok %30), yavaş yavaş; hiçbir zaman hızlandırmaz, durdurmaz, frene ve
direksiyona dokunmaz. Mürettebat ayrılırsa enerji başlangıca döner, araç durmaz: sürücü onun gözüne güvenerek sürmüyor."""
import asyncio
import hmac
import json
import logging
import math
import secrets
import time

from yetki import DAVET_SN, MURETTEBAT, SAHIP, Hata, Oturum, ozet

log = logging.getLogger("zifyr")

TOPLAM, SINIR = 6, {"surus": (1, 3), "isik": (0, 2), "radar": (0, 3)}
BASLANGIC = {"surus": 3, "isik": 1, "radar": 2}
GAZ = {1: 0.70, 2: 0.85, 3: 1.0}         # sürüş puanı → gaz payı. En azında da araç gider: puan bir sürüş komutu değildir
INIS, CIKIS = 0.5, 0.2                   # payın saniyedeki değişimi: kısılınca yumuşak, geri gelince araç atılmaz
RADAR_M = {0: 0.0, 1: 0.5, 2: 1.0, 3: 9.0}      # radar puanı → mürettebatın görebildiği uzaklık (sürücünün asistanı bundan etkilenmez)
SURE_SN, HZ, EN_COK_ILETI = 3600, 5, 20


def denetle(e):
    """Geçerli dağılım mı: her sistem kendi sınırında, toplam altıyı aşmıyor."""
    return isinstance(e, dict) and set(e) == set(SINIR) and all(type(e[k]) is int and a <= e[k] <= b for k, (a, b) in SINIR.items()) and sum(e.values()) <= TOPLAM


class Murettebat:
    def __init__(self, pilot, yetki, saat=time.monotonic):
        self.p, self.y, self.saat = pilot, yetki, saat
        self.davet, self.bag, self.enerji = None, None, dict(BASLANGIC)
        self.k, self._t = 1.0, None
        gaz = pilot.yardim.gaz
        pilot.yardim.gaz = lambda out, p: self._gaz(gaz(out, p), p)

    # ---- bağlantı ----
    @property
    def bagli(self):
        return self.bag is not None and self.y.gecerli(self.bag.oturum)

    def al(self, bag):
        """Tek koltuk vardır. Sahibin telefonu her zaman oturur; davetli, sahibin ya da başkasının yerine geçemez."""
        if self.bagli and self.bag is not bag and bag.oturum.rol != SAHIP:
            raise Hata("mesgul", "Mürettebat koltuğu dolu.", 409)
        if self.bag is not bag:
            self.bag, self.enerji = bag, dict(BASLANGIC)
            self.p.notice = ("Mürettebat bağlandı", time.monotonic())

    def ayrildi(self, bag):
        if bag is self.bag:
            self.bag, self.enerji = None, dict(BASLANGIC)
            self.p.notice = ("Mürettebat ayrıldı", time.monotonic())

    def bitir(self):
        self.davet, self.bag, self.enerji = None, None, dict(BASLANGIC)
        for o in [x for x in self.y.oturumlar.values() if x.rol == MURETTEBAT]:
            self.y.bitir(o, "sahip")

    # ---- davet ----
    def davet_yarat(self):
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
        self.davet = None
        for o in [x for x in self.y.oturumlar.values() if x.rol == MURETTEBAT]:      # tek davetli
            self.y.bitir(o, "sahip")
        o = Oturum(MURETTEBAT, self.y.arac, ad="Mürettebat", kamera=False, bitis=self.saat() + SURE_SN)
        return self.y._ekle(o), o

    # ---- işler ----
    def mesaj(self, bag, d):
        """Koltuktakinin istekleri. Dönüş: None ya da ret metni. Sürüş, kilit ve güç burada yoktur."""
        if bag is not self.bag or not self.y.gecerli(bag.oturum):
            return "Mürettebat koltuğunda değilsin"
        i, op = d.get("is"), self.p.operasyon
        if i == "enerji":
            e = d.get("enerji")
            if not denetle(e):
                return "Enerji altı puanı aşamaz"
            self.enerji = dict(e)
        elif i == "far":
            return self._far(d.get("on"))
        elif i in ("sec", "isaretle", "hayir"):
            if op is None:
                return "Süren görev yok"
            if i == "isaretle" and self.enerji["isik"] < 2:
                return "İşaretlemek için ışığa iki puan ver"
            return op.sec(d.get("no")) if i == "sec" else op.isaretle() if i == "isaretle" else op.hayir()
        else:
            return "İstek anlaşılmadı"
        return None

    def _far(self, on):
        p = self.p
        if not isinstance(on, bool):
            return "İstek anlaşılmadı"
        if n := p.yok("head"):
            return n
        if on and self.enerji["isik"] < 1:
            return "Far için ışığa bir puan ver"
        if not on and abs(p.v) > 0.05:                       # sürücüyü karanlıkta bırakma
            return "Araç giderken far kapatılamaz"
        if p.head != on:
            p.toggle("head")
        return None

    def _gaz(self, out, p):
        now = self.saat()
        dt, self._t = 0.0 if self._t is None else max(0.0, min(0.1, now - self._t)), now
        hedef = GAZ[self.enerji["surus"]] if self.bagli else 1.0
        self.k = max(hedef, self.k - INIS * dt) if hedef < self.k else min(hedef, self.k + CIKIS * dt)
        if out < 0 and p.esc_fwd or out > 0 and p.v < -0.05:      # gidişin tersine gaz frendir: olduğu gibi geçer
            return out
        return out * self.k

    # ---- ekranlar ----
    def radar(self):
        """[ileri, sağ, uzaklık ya da None, durum]: yer sensörün ekseninde, başlangıç arka aks. Puanın yetmediği uzaklık gitmez."""
        en, out = RADAR_M[self.enerji["radar"]], []
        for u in self.p.sonar.units.values():
            d = 0.0 if u["st"] == "near" else u["d"] if u["st"] == "ok" else None
            st = "yok" if u["st"] in self.p.sonar.UNKNOWN else "bos" if d is None or d > en or not en else "var"
            t, m = math.radians(u["a"]), d if st == "var" else 0.0
            out.append([round(u["f"] + m * math.cos(t), 2), round(u["r"] + m * math.sin(t), 2), round(d, 2) if st == "var" else None, st])
        return out

    def gorev(self):
        o = self.p.operasyon and self.p.operasyon.ozet()
        if not o or o["durum"] == "kapali":
            return None
        g = {k: o[k] for k in ("durum", "neden", "ad", "sebep", "sirali", "isaretle", "sesli", "hedefler", "hedef", "okundu", "kalan", "gurultu", "iz", "puan", "telsiz")}
        g["uzak"] = o["uzak"] if self.enerji["radar"] >= 3 else None
        return g

    def veri(self, bag):
        """Süzülmüş veri: buraya yazılmayan hiçbir alan (konum, kamera, kayıt) gitmez."""
        p = self.p
        return {"type": "murettebat", "ben": bag is self.bag, "sahip": bag.oturum.rol == SAHIP, "kilitli": p.locked, "acik": p.power.drive_ok, "hiz": round(abs(p.v) * 3.6, 1) if p.oz["hiz_olcumu"]["acik"] else None,
                "geri": p.v < -0.05, "pil": p.battery.pct if p.battery.takili else None, "engel": p.pa.stage in ("slow", "brake", "stop"), "farVar": p.oz["far"]["acik"], "far": p.head,
                "enerji": self.enerji, "toplam": TOPLAM, "sinir": SINIR, "radar": self.radar(), "gorev": self.gorev()}

    def ozet(self):
        """Sürücü ekranına."""
        return {"bagli": self.bagli, "enerji": self.enerji if self.bagli else None, "gaz": round(self.k, 2)}


def kur(app, pilot):
    from aiohttp import WSMsgType, web

    from karekod import svg
    if not pilot.oz["murettebat_kipi"]["acik"]:
        return None
    kapi = app["kapi"]
    y = kapi.y
    k = app["murettebat"] = pilot.murettebat = Murettebat(pilot, y)
    oku = pilot.telemetry
    pilot.telemetry = lambda: {**oku(), "murettebat": k.ozet()}

    def davet_ozet(request):
        d = k.davet_gecerli()
        if not d:
            return None
        b = kapi._baglanti(request, d["anahtar"]).replace("#d=", "#m=")
        return {"baglanti": b, "kare": svg(b), "kalan": int(d["bitis"] - y.saat())}

    def durum(request):
        return kapi._tamam(davet=davet_ozet(request), bagli=k.bagli)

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

    async def kullan(request):
        d, o = await kapi._json(request), request["oturum"]
        if o and o.rol != MURETTEBAT:
            raise Hata("zaten", "Bu telefon zaten araca bağlı. Daveti mürettebatın telefonunda aç.", 403)
        anahtar, _ = k.davet_kullan(d.get("davet"), request.remote or "?")
        yanit = kapi._tamam()
        kapi._cerez(request, yanit, anahtar, SURE_SN + 60)
        return yanit

    async def davet_sayfasi(request):
        return kapi._sayfa("murettebat-davet.html")

    async def ekran(request):
        return kapi._sayfa("murettebat.html")

    async def ws_murettebat(request):
        """Mürettebat ekranı (davetli ya da sahibin ikinci telefonu). Sürüş iletisi burada tanınmaz."""
        o = request["oturum"]
        if sum(b.oturum is o for b in kapi.baglar) >= 6:
            raise Hata("cok", "Bu sayfa çok fazla sekmede açık.", 429)
        ws = web.WebSocketResponse(heartbeat=5, max_msg_size=1024)
        await ws.prepare(request)
        bag = kapi.baglandi(request, ws)
        try:
            k.al(bag)
        except Hata as h:
            await ws.send_json({"type": "uyari", "metin": h.metin})

        async def yolla():
            while not ws.closed:
                await ws.send_json(k.veri(bag))
                await asyncio.sleep(1 / HZ)

        g = asyncio.ensure_future(yolla())
        pencere, adet = 0.0, 0
        try:
            async for msg in ws:
                if msg.type != WSMsgType.TEXT:
                    continue
                try:
                    d = json.loads(msg.data)
                except (ValueError, RecursionError):
                    continue
                if not isinstance(d, dict):
                    continue
                if d.get("type") == "stop":                  # sınırlardan önce: her zaman çalışır
                    y.dur(o)
                    log.warning("STOP: mürettebat %s", o.kimlik)
                    continue
                if not y.gecerli(o) or kapi.kilitli_telefon(o):
                    continue
                now = time.monotonic()
                pencere, adet = (now, 1) if now - pencere > 1 else (pencere, adet + 1)
                if adet > EN_COK_ILETI or d.get("type") != "murettebat":
                    continue
                if d.get("is") == "al":
                    try:
                        k.al(bag)
                        metin = None
                    except Hata as h:
                        metin = h.metin
                else:
                    metin = k.mesaj(bag, d)
                if metin:
                    await ws.send_json({"type": "uyari", "metin": metin})
        finally:
            g.cancel()
            k.ayrildi(bag)
            kapi.ayrildi(bag)
        return ws

    app.router.add_get("/murettebat", davet_sayfasi)         # sahibin davet sayfası
    app.router.add_get("/murettebat/ekran", ekran)           # sahibin ikinci telefonu: davet gerekmez
    app.router.add_get("/ws/murettebat", ws_murettebat)
    app.router.add_get("/api/murettebat", oku_)
    for yol, f in {"davet": davet, "iptal": iptal, "bitir": bitir, "kullan": kullan}.items():
        app.router.add_post("/api/murettebat/" + yol, f)
    return k
