# -*- coding: utf-8 -*-
"""Ortak sürüş: bir sürücü, bir yardımcı (cocuk-ve-ortak-surus.md).

İki komut tek kuralla birleşir (gaz ve direksiyon işlevleri), asistandan ve duruşlardan sonra, son çıkışta:
  gaz        = sürücünün gazı × (1 − yardımcının freni). Fren tamsa gaz sıfır, ileri giden araçta hafif fren. Yardımcı gaz veremez.
  fren       = sürücünün, asistanın ya da STOP'un freni olduğu gibi kalır; yardımcı onu azaltamaz.
  direksiyon = sürücünün direksiyonu + yardımcının düzeltmesi. Düzeltme tam açının en çok beşte biridir, sürücü her zaman daha güçlüdür.

Yardımcı susarsa ya da bağlantısı koparsa araç yumuşakça durur ve "koptu" yazar: sürücü, artık olmayan birine güvenip gitmesin.
Yardımcı dönünce ya da sahip yardımı bitirince gaz önce bırakılıp yeniden basılır. Yardım tek sürücü kuralını değiştirmez:
yardımcı direksiyonu almaz, komutu Yetki.sur'a hiç ulaşmaz."""
import asyncio
import hmac
import json
import logging
import secrets
import time

from yetki import DAVET_SN, MISAFIR, SAHIP, YARDIMCI, Hata, Oturum, ozet

log = logging.getLogger("zifyr")

SUS_SN = 0.5                             # yardımcıdan bu kadar komut gelmezse kopmuş sayılır (misafirle aynı)
DUZELT, DUZELT_HIZ = 0.2, 1.0            # düzeltmenin üst sınırı (tam açının payı) ve değişme hızı (pay/sn)
FREN = 0.25                              # tam frende çıkış: misafirin yumuşak duruşuyla aynı
SURE_SN = 3600                           # davetli yardımcının girişi


def pay(v, alt):
    """Geçerli sayı değilse None: bozuk ileti "fren yok" sayılmaz, hiç gelmemiş sayılır."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not alt <= v <= 1:
        return None
    return float(v)


class Ortak:
    def __init__(self, pilot, yetki, saat=time.monotonic):
        self.p, self.y, self.saat = pilot, yetki, saat
        self.cocuk = None
        self.durum, self.bag, self.kim = "yok", None, None   # yok | bagli | koptu
        self.fren = self.yon = self.duz = 0.0
        self.son = self._t = 0.0
        self.davet = None
        self._tak()

    # ---- bağlantı ----
    def al(self, bag):
        """Yardımcı olur. Sahip her zaman alır; davetli yardımcı, sahibin ya da başkasının yerine geçemez."""
        self.bak()
        o = bag.oturum
        if self.durum == "bagli" and self.bag is not bag and o.rol != SAHIP:
            raise Hata("mesgul", "Araçta zaten bir yardımcı var.", 409)
        if self.durum == "koptu":
            self.p.birak = True
        self.durum, self.bag, self.kim, self.son = "bagli", bag, o, self.saat()
        self.fren = self.yon = 0.0
        self.p.notice = ("Yardımcı bağlandı", time.monotonic())
        log.info("Ortak sürüş: yardımcı %s (%s)", o.kimlik, o.rol)

    def komut(self, bag, fren, yon):
        """Dönüş: işlendi mi. Yalnız geçerli yardımcının sözü geçer."""
        f, d = pay(fren, 0), pay(yon, -1)
        if self.durum != "bagli" or bag is not self.bag or not self.y.gecerli(bag.oturum) or f is None or d is None:
            return False
        self.fren, self.yon, self.son = f, d, self.saat()
        return True

    def _kop(self, neden):
        self.durum, self.bag = "koptu", None
        self.fren = self.yon = 0.0
        self.p.notice = ("Yardımcının bağlantısı koptu, araç durdu", time.monotonic())
        log.warning("Ortak sürüş: yardımcı koptu (%s)", neden)

    def ayrildi(self, bag):
        if self.durum == "bagli" and bag is self.bag:
            self._kop("ekran kapandı")

    def bitir(self):
        """Yardım biter: düzeltme ve fren kalkar, sürücü gazı bırakıp yeniden basınca tek başına sürer."""
        if self.durum == "yok":
            return
        self.durum, self.bag, k, self.kim = "yok", None, self.kim, None
        self.fren = self.yon = self.duz = 0.0
        self.p.birak = True
        self.p.notice = ("Yardım bitti, yalnız sürüyorsun", time.monotonic())
        if k and k.rol == YARDIMCI:
            self.y.bitir(k, "sahip")

    def bak(self):
        if self.durum == "bagli" and (self.saat() - self.son > SUS_SN or not self.y.gecerli(self.kim)):
            self._kop("komut gelmiyor")

    # ---- davet ----
    def davet_yarat(self):
        self.davet = {"anahtar": secrets.token_urlsafe(24), "bitis": self.saat() + DAVET_SN}
        return self.davet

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
        for o in [x for x in self.y.oturumlar.values() if x.rol == YARDIMCI]:      # tek davetli yardımcı
            self.y.bitir(o, "sahip")
        o = Oturum(YARDIMCI, self.y.arac, ad="Yardımcı", kamera=False, bitis=self.saat() + SURE_SN)
        return self.y._ekle(o), o

    # ---- birleşme kuralı ----
    def gaz(self, out, p):
        self.bak()
        if self.durum == "yok":
            return out
        k = 1.0 if self.durum == "koptu" else self.fren
        if self.durum == "koptu":
            p.birak = True
        ileri = p.esc_fwd and p.v > 0.05
        if not (ileri and out < 0):                          # ileri giderken eksi çıkış frendir, ona dokunulmaz
            out *= 1.0 - k
        if k >= 0.95 and ileri and not p.ariza and "esc_brake_mps2" not in p.olculmemis:
            out = min(out, -FREN)
        return out

    def direksiyon(self, s, p):
        now = self.saat()
        dt, self._t = min(0.1, max(0.0, now - self._t)), now
        serbest = self.durum == "bagli" and p.source in ("ws", "pad") and not p.engel      # araç kendi giderken (geri çıkma, takip, çizgi) direksiyona karışılmaz
        hedef = self.yon * DUZELT if serbest else 0.0
        adim = DUZELT_HIZ * dt
        self.duz += max(-adim, min(adim, hedef - self.duz))
        if p.locked or not self.duz:
            return s
        ust = max(abs(s), p.dir_oran())                      # hıza göre kısılan açı aşılmaz
        return max(-ust, min(ust, s + self.duz))

    def _tak(self):
        yr, p = self.p.yardim, self.p
        gaz, direksiyon = yr.gaz, yr.direksiyon
        yr.gaz = lambda out, p: self.gaz(gaz(out, p), p)
        yr.direksiyon = lambda s: self.direksiyon(direksiyon(s), p)

    # ---- ekranlar ----
    def suren(self):
        """Aracı şu an kim sürüyor: sahip | misafir | cocuk | kol | kendi (takip, çizgi) | None."""
        p, b = self.p, self.y.surucu
        if p.source is None:
            return None
        if p.source == "pad":
            return "kol"
        if p.source != "ws" or b is None:
            return "kendi"
        return "sahip" if b.oturum.rol == SAHIP else "cocuk" if self.cocuk and self.cocuk.mod else "misafir"

    def ozet(self):
        """Sürücü ekranlarına. Yardım yoksa None."""
        self.bak()
        if self.durum == "yok":
            return None
        return {"durum": self.durum, "yardimci": "sahip" if self.kim.rol == SAHIP else "yardimci", "surucu": self.suren(),
                "fren": round(100 * self.fren), "yon": 0 if abs(self.yon) < 0.05 else 1 if self.yon > 0 else -1}


def kur(app, pilot):
    from aiohttp import WSMsgType, web

    from karekod import svg
    if not pilot.oz["misafir"]["acik"]:
        return None
    kapi = app["kapi"]
    y = kapi.y
    k = app["ortak"] = kapi.ortak = Ortak(pilot, y)
    k.cocuk = kapi.cocuk                                     # çocuk modunda süren misafir, ekranda "çocuk" diye yazılır
    oku = pilot.telemetry
    pilot.telemetry = lambda: {**oku(), "ortak": k.ozet()}

    def davet_ozet(request):
        d = k.davet_gecerli()
        if not d:
            return None
        b = kapi._baglanti(request, d["anahtar"]).replace("#d=", "#y=")
        return {"baglanti": b, "kare": svg(b), "kalan": int(d["bitis"] - y.saat())}

    def durum(request):
        return kapi._tamam(davet=davet_ozet(request), yardim=k.ozet())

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
        if o and o.rol in (SAHIP, MISAFIR):
            raise Hata("zaten", "Bu telefon zaten araca bağlı. Daveti yardımcının telefonunda aç.", 403)
        anahtar, _ = k.davet_kullan(d.get("davet"), request.remote or "?")
        yanit = kapi._tamam()
        kapi._cerez(request, yanit, anahtar, SURE_SN + 60)
        return yanit

    async def sayfa(request):
        return kapi._sayfa("yardim.html")

    def veri(bag):
        p, o = pilot, bag.oturum
        k.bak()
        return {"type": "yardim", "ben": k.durum == "bagli" and k.bag is bag, "durum": k.durum, "sahip": o.rol == SAHIP, "surucu": k.suren(),
                "kilitli": p.locked, "acik": p.power.drive_ok, "hiz": round(abs(p.v) * 3.6, 1) if p.oz["hiz_olcumu"]["acik"] else None,
                "geri": p.v < -0.05, "geriAlinabilir": bool((m := y.misafir()) and not m.beklemede), "yon": 0 if abs(k.yon) < 0.05 else 1 if k.yon > 0 else -1}

    async def ws_yardim(request):
        """Yardımcı ekranı (sahip ya da davetli). Sürüş iletisi burada tanınmaz."""
        o = request["oturum"]
        if sum(b.oturum is o for b in kapi.baglar) >= 6:
            raise Hata("cok", "Bu sayfa çok fazla sekmede açık.", 429)
        ws = web.WebSocketResponse(heartbeat=5, max_msg_size=1024)
        await ws.prepare(request)
        bag = kapi.baglandi(request, ws)

        async def yolla():
            while not ws.closed:
                await ws.send_json(veri(bag))
                await asyncio.sleep(0.2)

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
                tur = d.get("type") if isinstance(d, dict) else None
                if tur == "stop":                            # sınırlardan önce: her zaman çalışır
                    y.dur(o)
                    continue
                if not y.gecerli(o) or kapi.kilitli_telefon(o):
                    continue
                now = time.monotonic()
                pencere, adet = (now, 1) if now - pencere > 1 else (pencere, adet + 1)
                if adet > 60:
                    continue
                if tur == "yardim":
                    k.komut(bag, d.get("fren"), d.get("yon"))
                elif tur == "al":
                    try:
                        k.al(bag)
                    except Hata as h:
                        await ws.send_json({"type": "uyari", "metin": h.metin})
                elif tur == "bitir" and (o.rol == SAHIP or k.bag is bag):
                    k.bitir()
                elif tur == "geriAl" and o.rol == SAHIP:
                    y.geri_al()
        finally:
            g.cancel()
            k.ayrildi(bag)
            kapi.ayrildi(bag)
        return ws

    app.router.add_get("/ortak", sayfa)
    app.router.add_get("/ws/yardim", ws_yardim)
    app.router.add_get("/api/ortak", oku_)
    for yol, f in {"davet": davet, "iptal": iptal, "bitir": bitir, "kullan": kullan}.items():
        app.router.add_post("/api/ortak/" + yol, f)
    return k
