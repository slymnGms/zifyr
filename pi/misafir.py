#!/usr/bin/env python3
"""Zifyr'in kapısı: sahip girişi, misafir daveti ve her HTTP ucunun / websocket mesajının izin denetimi.

Kurallar yetki.py içinde; burada yalnız aiohttp bağlantısı var. Kapı ara katmandır: yeni bir uç eklenirse kendiliğinden
yalnız sahibe açık olur. Misafirin websocket'i ayrı bir işleyicidir, sahibin mesajlarını işleyen koda hiç ulaşmaz."""
import asyncio
import json
import logging
import os
import re
import secrets
import time
from pathlib import Path
from urllib.parse import urlsplit

from aiohttp import WSMsgType, web

import cocuk
import program
from karekod import svg
from yetki import IZLEYICI, KOD_SN, MURETTEBAT, SAHIP, MISAFIR, OGRENCI, YARDIMCI, Baglanti, Hata, Oturum, Yetki

HERE = Path(__file__).resolve().parent
ISTEK = HERE / "eslestir.json"
CEREZ_SN = 400 * 86400                   # tarayıcıların izin verdiği en uzun süre; her açılışta yenilenir
SAYFA_BASLIK = {
    "Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; manifest-src 'self'; "
                               "connect-src 'self' ws: wss:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"}
MESGUL = "Misafir sürüyor. Direksiyonu almak için STOP’a bas ya da Misafir sayfasını aç."
log = logging.getLogger("zifyr")


def sayi(v):
    """Pilot.clamp ile aynı: sayı değilse ya da NaN / sonsuzsa 0."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or v in (float("inf"), float("-inf")):
        return 0.0
    return max(-1.0, min(1.0, float(v)))


def kod_iste():
    """--eslestir: çalışan sunucuya kod bırakır. SSH ile girebilmek araca sahip olmaktır; dosyayı yalnız aynı kullanıcı okur."""
    kod = f"{secrets.randbelow(10 ** 6):06d}"
    try:
        ISTEK.unlink()
    except FileNotFoundError:
        pass
    with os.fdopen(os.open(ISTEK, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        json.dump({"kod": kod}, f)
    print(f"Eşleştirme kodu: {kod[:3]} {kod[3:]}  ({KOD_SN // 60} dakika, bir kez kullanılır)")
    return 0


class Kapi:
    def __init__(self, app, pilot, cfg, args, dosya=None):
        self.app, self.pilot, self.cfg = app, pilot, cfg
        sim = bool(app["sim"])
        self.y = Yetki(dosya or getattr(args, "yetki_dosyasi", None) or HERE / ("yetki-benzetim.json" if sim else "yetki.json"), pilot)
        self.y.kapat = self._kes
        pilot.yetki = self.y
        self.baglar, self.akislar = set(), {}            # Baglanti'lar; oturum → kamera görevleri
        self.cocuk = self.ortak = None                   # çocuk modu (cocuk.py) ve ortak sürüş (ortak.py); kur() takar
        # Yalnız benzetim: girişsiz sahip. zifyr.py bu seçenekle yalnız 127.0.0.1'i dinler.
        self.acik = Oturum(SAHIP, self.y.arac, "benzetim") if getattr(args, "yetkisiz", False) and getattr(args, "sim", False) else None

        @web.middleware
        async def kapi(request, handler):
            return await self._kapi(request, handler)

        app.middlewares.append(kapi)
        r = app.router
        r.add_get("/giris", self._giris)
        r.add_get("/misafir", self._davet_sayfasi)
        r.add_get("/api/oturum", self._oturum)
        r.add_get("/api/misafir", self._durum)
        for yol, f in {"/api/dur": self._dur, "/api/esles": self._esles, "/api/davet/kullan": self._kullan, "/api/cikis": self._cikis,
                       "/api/davet": self._davet, "/api/davet/iptal": self._davet_iptal, "/api/misafir/geri-al": self._geri_al,
                       "/api/misafir/geri-ver": self._geri_ver, "/api/misafir/bitir": self._bitir, "/api/telefon/cikar": self._cikar}.items():
            r.add_post(yol, f)
        self.program = program.kur(self)                 # Python kumandası
        if sim and not self.acik:
            k = self.y.kod_ac()
            log.info("Benzetim: eşleştirme kodu %s %s (araçta burun panelinin ekranında çıkar)", k[:3], k[3:])

    # ---- kapı ----
    def _cerez_adi(self, request):
        return ("__Host-" if request.secure else "") + "zifyr_" + self.y.arac

    def _kim(self, request):
        if self.acik:                                    # girişsiz benzetim: başka bir alan adı bu bilgisayara yönlenip araca ulaşamasın
            o = self.acik if urlsplit("//" + (request.host or "")).hostname in ("localhost", "127.0.0.1", "::1") else None
        else:
            o = self.y.bul(request.cookies.get(self._cerez_adi(request)))
        return self.cocuk.kim(o) if self.cocuk else o    # çocuğa verilen telefon sahip sayılmaz

    def kilitli_telefon(self, o):
        """Bu oturumun telefonu çocukta mı: önceden açılmış bağlantı sahip yetkisiyle iş göremesin."""
        return bool(self.cocuk) and self.cocuk.kim(o) is not o

    def kopar(self, o):
        """Oturumu bitirmeden bağlantılarını ve kamera akışlarını keser; ekran yeniden açılınca yetkisi yeniden bakılır."""
        for g in self.akislar.get(o, ()):
            g.cancel()
        for b in [x for x in self.baglar if x.oturum is o]:
            self.y.birak(bag=b, neden="telefon çocuğa verildi")
            asyncio.ensure_future(b.ws.close(code=4401, message=b"yetki degisti"))

    @staticmethod
    def _kaynak(request, zorunlu):
        """Başka bir sitenin sayfası telefondaki çerezle araca komut gönderemesin."""
        k = request.headers.get("Origin")
        if k is None:
            return not zorunlu
        return bool(request.host) and urlsplit(k).netloc.lower() == request.host.lower()

    async def _kapi(self, request, handler):
        yol, o = request.path, self._kim(request)
        request["oturum"] = o
        if (request.method == "POST" or yol.startswith("/ws")) and not self._kaynak(request, zorunlu=yol not in ("/api/dur", "/ws/garaj")):
            return self._ret(Hata("kaynak", "İstek başka bir sayfadan geldi.", 403))
        cocukta = self.cocuk and o is not None and o is self.cocuk.golge
        if cocukta and yol == "/api/cikis":
            return self._ret(Hata("cocuk", "Çocuk modundan çıkmak için PIN gerekir.", 403))
        if not self.y.uc_izinli(o, request.method, yol) and not (cocukta and (request.method, yol) in cocuk.UC):
            if request.method == "GET" and yol in ("/misafir", "/ayrintili", "/bakim", "/teshis", "/tani", "/saglik", "/carpma", "/defter", "/konum", "/guncelleme", "/kurulum", "/cocuk", "/ortak", "/surus-pin", "/izle", "/murettebat", "/egitim", "/studyo", "/erisim", "/ev"):
                raise web.HTTPFound("/")
            return self._ret(Hata("yetki", "Bunun için araç sahibi olman gerekir." if o else "Önce giriş yap.", 403 if o else 401))
        try:
            if yol == "/" and (o is None or o.rol != SAHIP):
                yanit = self._sayfa("giris.html" if o is None else "yardim.html" if o.rol == YARDIMCI else "ogrenci.html" if o.rol == OGRENCI else "izle.html" if o.rol == IZLEYICI else "murettebat.html" if o.rol == MURETTEBAT else
                                    "cocuk.html" if self.cocuk and self.cocuk.mod and not o.yaris else "misafir.html")
            elif yol == "/ws" and o.rol == MISAFIR:
                yanit = await self._misafir_ws(request)
            elif yol == "/stream.mjpg":
                yanit = await self._akis(request, handler, o)
            else:
                yanit = await handler(request)
        except Hata as h:
            yanit = self._ret(h)
        if not yanit.prepared:
            yanit.headers.setdefault("X-Content-Type-Options", "nosniff")
            yanit.headers.setdefault("X-Frame-Options", "DENY")
            if yol == "/" and o and o.rol == SAHIP and not self.acik:
                self._cerez(request, yanit, request.cookies[self._cerez_adi(request)], CEREZ_SN)
        return yanit

    @staticmethod
    def _ret(h):
        return web.json_response({"hata": h.ad, "metin": h.metin}, status=h.kod, headers={"Cache-Control": "no-store"})

    @staticmethod
    def _tamam(**k):
        return web.json_response({"tamam": True, **k}, headers={"Cache-Control": "no-store"})

    @staticmethod
    def _sayfa(ad):
        return web.FileResponse(HERE / "static" / ad, headers=SAYFA_BASLIK)

    def _cerez(self, request, yanit, anahtar, sn):
        yanit.set_cookie(self._cerez_adi(request), anahtar, max_age=sn, httponly=True, secure=request.secure, samesite="Lax", path="/")

    @staticmethod
    async def _json(request):
        if request.content_type != "application/json":
            raise Hata("istek", "İstek biçimi yanlış.", 415)
        if request.content_length is None or request.content_length > 4096:
            raise Hata("istek", "İstek çok büyük.", 413)
        try:
            d = json.loads(await request.text())
        except (ValueError, RecursionError):
            d = None
        if not isinstance(d, dict):
            raise Hata("istek", "İstek biçimi yanlış.", 400)
        return d

    async def _akis(self, request, handler, o):
        """Kamera akışı uzun sürer: oturum bitince görevi kesilir. Akış başına bir iş parçacığı gider, sayısı sınırlı."""
        gorevler = self.akislar.setdefault(o, set())
        if len(gorevler) >= (8 if o.rol == SAHIP else 2):
            raise Hata("cok", "Çok fazla kamera görüntüsü açık.", 429)
        g = asyncio.ensure_future(handler(request))
        gorevler.add(g)
        try:
            return await g
        finally:
            g.cancel()
            gorevler.discard(g)
            if not gorevler:
                self.akislar.pop(o, None)

    def _kes(self, o):
        for g in self.akislar.get(o, ()):
            g.cancel()
        for b in [x for x in self.baglar if x.oturum is o]:
            asyncio.ensure_future(self._veda(b, o.bitti))

    @staticmethod
    async def _veda(bag, neden):
        try:
            await asyncio.wait_for(bag.ws.send_json({"type": "bitti", "neden": neden}), 1)
        except (ConnectionError, RuntimeError, asyncio.TimeoutError):
            pass
        await bag.ws.close(code=4401, message=b"oturum bitti")

    # ---- sayfalar ve giriş ----
    async def _giris(self, request):
        return self._sayfa("giris.html")

    async def _davet_sayfasi(self, request):
        return self._sayfa("davet.html")

    def _istek_oku(self):
        """--eslestir ile bırakılan kod."""
        try:
            st = ISTEK.stat()
            d = json.loads(ISTEK.read_text())
            ISTEK.unlink()
        except (OSError, ValueError):
            return
        yas = time.time() - st.st_mtime                  # iki ayrı süreç: monotonik saatleri her sistemde ortak değildir
        if isinstance(d, dict) and st.st_uid == os.getuid() and not st.st_mode & 0o077 and -2 <= yas < KOD_SN and re.fullmatch(r"[0-9]{6}", str(d.get("kod"))):
            self.y.kod_ac(d["kod"])

    async def _oturum(self, request):
        o = request["oturum"]
        self._istek_oku()
        return self._tamam(rol=o.rol if o else None, cocuk=bool(o and self.cocuk and o is self.cocuk.golge), yaris=bool(o and o.yaris), sahipVar=bool(self.y.sahipler()), kodAcik=self.y.kod_acik())

    async def _esles(self, request):
        d = await self._json(request)
        self._istek_oku()
        if request["oturum"] and request["oturum"].rol == SAHIP:
            raise Hata("zaten", "Bu telefon zaten eşleşmiş.", 409)
        anahtar, _ = self.y.esles(d.get("kod", ""), request.remote or "?", cihaz_adi(request.headers.get("User-Agent", "")))
        yanit = self._tamam()
        self._cerez(request, yanit, anahtar, CEREZ_SN)
        return yanit

    async def _kullan(self, request):
        d = await self._json(request)
        if request["oturum"] and request["oturum"].rol == SAHIP:
            raise Hata("zaten", "Bu telefon aracın sahibi. Daveti misafirin telefonunda aç.", 409)
        anahtar, o = self.y.davet_kullan(d.get("davet"), request.remote or "?")
        yanit = self._tamam()
        self._cerez(request, yanit, anahtar, int(o.bitis - self.y.saat()) + 60)
        return yanit

    async def _cikis(self, request):
        o = request["oturum"]
        if o and o is not self.acik:
            if o.rol == SAHIP:
                self.y.sahip_cikar(o.kimlik)
            else:
                self.y.bitir(o, "cikti")
        yanit = self._tamam()
        yanit.del_cookie(self._cerez_adi(request), path="/")
        return yanit

    # ---- STOP: giriş istemez ----
    async def _dur(self, request):
        self.y.dur(request["oturum"])
        return self._tamam()

    # ---- sahip: misafir yönetimi ----
    def _kmh(self, pay):
        return round(pay * self.cfg["geometry"]["v_full_mps"] * 3.6)

    async def _durum(self, request):
        y, d, m, now = self.y, self.y.davet, self.y.misafir(), self.y.saat()
        baglanti = self._baglanti(request, d["anahtar"]) if d and now < d["bitis"] else None
        return self._tamam(
            ad=self.cfg["kimlik"]["ad"], sifreli=request.secure, kilitli=self.pilot.locked, acik=self.pilot.power.drive_ok, hiz=round(abs(self.pilot.v) * 3.6, 1),
            kamera=self.app["camera"] is not None or self.app["rear"] is not None,
            modlar=[{"ad": x["name"], "kmh": self._kmh(x["limit"])} for x in self.cfg["modes"]], mod=self.pilot.mode_i,
            davet=baglanti and {"baglanti": baglanti, "kare": svg(baglanti), "kalan": int(d["bitis"] - now), "dakika": d["sure"] // 60,
                                "kmh": self._kmh(d["tavan"]), "kamera": d["kamera"]},
            cocuk=self.cocuk and self.cocuk.ozet(), ortak=self.ortak and self.ortak.ozet(),
            misafir=m and {"kalan": self._kalan(m), "cocuk": bool(self.cocuk and self.cocuk.mod), "sinir": m.sinir_ad, "kmh": self._kmh(min(m.tavan, self.cfg["modes"][self.pilot.mode_i]["limit"])),
                           "kamera": m.kamera, "beklemede": m.beklemede, "bagli": any(b.oturum is m for b in self.baglar),
                           "suruyor": bool(y.surucu and y.surucu.oturum is m), "durdurdu": y.duran_benim(m)},
            telefonlar=[{"kimlik": o.kimlik, "ad": o.ad or "Telefon", "ben": o is request["oturum"]} for o in y.sahipler()])

    def _kalan(self, o):
        """Misafirin kalan süresi (sn): kendi süresi ve çocuk modunun süresi, hangisi önce biterse."""
        s = [] if o.bitis is None else [max(0, int(o.bitis - self.y.saat()))]
        return min(s + ([self.cocuk.kalan()] if self.cocuk and self.cocuk.mod else []), default=0)

    @staticmethod
    def _baglanti(request, anahtar):
        if not re.fullmatch(r"[A-Za-z0-9.\-]+(:[0-9]+)?|\[[0-9A-Fa-f:.]+\](:[0-9]+)?", request.host or ""):
            raise Hata("adres", "Araca bu adresten davet üretilemez.", 400)
        # Anahtar # işaretinden sonra: sunucu günlüğüne ve önizleme robotlarına gitmez, bağlantıyı önizlemek daveti harcamaz.
        return f"{'https' if request.secure else 'http'}://{request.host}/giris#d={anahtar}"

    async def _davet(self, request):
        d = await self._json(request)
        if neden := self.pilot.yok("davet"):
            raise Hata("yok", neden, 409)
        i, modlar = d.get("mod"), self.cfg["modes"]
        if isinstance(i, bool) or not isinstance(i, int) or not 0 <= i < len(modlar):
            raise Hata("istek", "Hız sınırını seç.", 400)
        self._baglanti(request, "")
        self.y.davet_yarat(modlar[i]["limit"], modlar[i]["name"], d.get("dakika"), d.get("kamera"))
        return await self._durum(request)

    async def _davet_iptal(self, request):
        self.y.davet = None
        return await self._durum(request)

    async def _geri_al(self, request):
        self.y.geri_al()
        return await self._durum(request)

    async def _geri_ver(self, request):
        self.y.geri_ver(request["oturum"])
        return await self._durum(request)

    async def _bitir(self, request):
        m = self.y.misafir()
        if m:
            self.y.bitir(m, "sahip")
        return await self._durum(request)

    async def _cikar(self, request):
        d = await self._json(request)
        self.y.sahip_cikar(d.get("kimlik"))
        return await self._durum(request)

    # ---- websocket ----
    def baglandi(self, request, ws):
        b = Baglanti(request["oturum"], ws)
        self.baglar.add(b)
        return b

    def ayrildi(self, bag):
        self.baglar.discard(bag)
        self.y.birak(bag=bag, neden="sürüş ekranı kapandı")

    async def sahip_mesaj(self, bag, tur, d):
        """Sahip websocket'inin her mesajı önce buradan geçer. True: işlendi ya da reddedildi."""
        if self.kilitli_telefon(bag.oturum):             # bağlantı kapanırken gelen son iletiler
            return True
        if not self.y.mesaj_izinli(bag.oturum, tur):
            return True
        if tur == "drive":
            ret, now = self.y.sur(bag, sayi(d.get("t")), sayi(d.get("s")), bool(d.get("boost"))), time.monotonic()
            if ret == "mesgul" and now - getattr(bag, "uyari", float("-inf")) > 2.5:
                bag.uyari = now
                b = self.y.surucu
                await bag.ws.send_json({"type": "uyari", "metin": MESGUL if b and b.oturum.rol == MISAFIR else "Araç başka bir ekrandan sürülüyor."})
            return True
        if tur == "lock":                                # on yoksa eski düğme: tersine çevir
            on = d.get("on")
            on = on if isinstance(on, bool) else not self.pilot.locked
            self.y.dur(bag.oturum) if on else self.y.basla(bag.oturum)
            return True
        return False

    def _misafir_veri(self, bag):
        o, p, y = bag.oturum, self.pilot, self.y
        if not p.power.drive_ok:
            durum = "kapali"
        elif o.beklemede:
            durum = "beklemede"
        elif p.locked:
            durum = "durdum" if y.duran_benim(o) else "durduruldu"
        elif self.cocuk and self.cocuk.doldu:
            durum = "doldu"
        elif p.service or p.zone_hold or p.surus_pin and p.surus_pin.gerek():
            durum = "engel"
        elif self.ortak and self.ortak.durum == "koptu":
            durum = "yardimsiz"
        elif y.surucu is not None and y.surucu is not bag:
            durum = "mesgul"
        else:
            durum = "hazir"
        b, on, arka = p.battery.summary(), p.clearance("front"), p.clearance("rear")
        sinir = min(o.tavan, self.cfg["modes"][p.mode_i]["limit"])
        return {"type": "durum", "durum": durum, "kalan": self._kalan(o), "cocuk": self.cocuk and self.cocuk.ozet(), "ortak": self.ortak and self.ortak.ozet(), "hiz": round(abs(p.v) * 3.6, 1) if p.oz["hiz_olcumu"]["acik"] else None, "geri": p.v < -0.05,
                "pil": None if b.get("pct") is None else round(b["pct"]), "sinir": self._kmh(sinir), "asistan": p._shown,
                "on": None if on is None else round(on, 2), "arka": None if arka is None else round(arka, 2),
                "korna": bool((s := self.pilot.arac_sesi) and s.k and s.v["misafir"] and not (self.cocuk and self.cocuk.mod)),
                "ad": self.cfg["kimlik"]["ad"], "kamera": o.kamera and self.app["camera"] is not None, "arkaKamera": o.kamera and self.app["rear"] is not None,
                "yumusak": self._yumusak(), "donuk": bool(p.koruma and p.koruma.goruntu.donuk)}

    def _yumusak(self):
        """Yumuşak sürüş hedefi (gcember.py): çocuk ve misafir ekranında tek satır; yarış ya da sıralama değildir."""
        q = getattr(getattr(self.pilot, "dinamik", None), "parca", {}).get("gcember")
        return q.hedef() if q else None

    async def _misafir_ws(self, request):
        o = request["oturum"]
        if o.yaris:
            return await self._yarisci_ws(request)
        if o.program:
            return await self.program.ws(request)
        if sum(b.oturum is o for b in self.baglar) >= 3:
            raise Hata("cok", "Bu davet çok fazla sekmede açık.", 429)
        ws = web.WebSocketResponse(heartbeat=5, max_msg_size=1024)
        await ws.prepare(request)
        bag = self.baglandi(request, ws)

        async def yolla():
            while not ws.closed:
                await ws.send_json(self._misafir_veri(bag))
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
                if tur == "stop":                        # sınırlardan önce: her zaman çalışır
                    self.y.dur(o)
                    continue
                if not self.y.mesaj_izinli(o, tur):
                    continue
                now = time.monotonic()
                pencere, adet = (now, 1) if now - pencere > 1 else (pencere, adet + 1)
                if adet > 60:
                    continue
                if tur == "drive":
                    self.y.sur(bag, sayi(d.get("t")), sayi(d.get("s")))
                    if self.y.surucu is bag and self.pilot.koruma:      # görüntü donarsa gaz kesilir (koruma.Goruntu)
                        self.pilot.koruma.goruntu.bak(now, request.remote or "", d.get("goz"))
                elif tur == "start":
                    self.y.basla(o)
                elif tur == "korna" and self.pilot.arac_sesi:
                    self.pilot.arac_sesi.korna(id(bag), o.rol, d.get("on") is True, now)
                elif tur == "ping":
                    await ws.send_json({"type": "pong"})
        finally:
            g.cancel()
            self.ayrildi(bag)
        return ws


    # ---- yarış sürücüsü (yaris_bag.py): yarış uygulamasının sürüş ekranı sahibin telemetrisini bekler, süzülmüş hâlini alır ----
    YARISCI_TEL = ("type", "speed", "speedSrc", "gear", "mode", "locked", "armed", "head", "assist", "assistState", "stage", "block", "release", "cap", "notice", "battery",
                   "frontDist", "rearDist", "pathDist", "pathHits", "sideWarn", "sonars", "sonarOk", "steer", "steerDeg", "steerScale", "throttle", "park", "power", "koruma",
                   "yardim", "dusme", "kameraTemiz", "karakter", "titresim", "missing", "firstRun")      # konum, kayıt, nöbet, bakım ve arızalar yok

    def _yarisci_veri(self, o):
        t = self.pilot.telemetry()
        y = {k: v for k, v in t.get("yaris", {}).items() if k not in ("istek", "misafir")}
        return {**{k: t[k] for k in self.YARISCI_TEL if k in t}, "yaris": {**y, "beklemede": o.beklemede}}

    async def _yarisci_ws(self, request):
        o, koruma = request["oturum"], self.app["koruma"]
        if sum(b.oturum is o for b in self.baglar) >= 3:
            raise Hata("cok", "Araç bu telefonda çok fazla kez açık.", 429)
        ws = web.WebSocketResponse(heartbeat=5, max_msg_size=1024)
        await ws.prepare(request)
        bag = self.baglandi(request, ws)
        koruma.baglandi(ws, request.remote or "")            # zayıf bağlantıda hız sınırı misafir için de geçerli
        son_uyari = float("-inf")

        async def uyar(metin):
            nonlocal son_uyari
            if time.monotonic() - son_uyari > 2.5:
                son_uyari = time.monotonic()
                await ws.send_json({"type": "uyari", "metin": metin})

        async def yolla():
            while not ws.closed:
                await ws.send_json(self._yarisci_veri(o))
                await asyncio.sleep(0.2)

        await ws.send_json(self.app["selam"]())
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
                if tur == "stop" or tur == "lock" and d.get("on") is True:      # sınırlardan önce: her zaman çalışır
                    self.y.dur(o)
                    continue
                now = time.monotonic()
                pencere, adet = (now, 1) if now - pencere > 1 else (pencere, adet + 1)
                if adet > 60:
                    continue
                if tur == "power" and d.get("on") is True:
                    await uyar("Aracı yalnız sahibi açabilir.")
                if not self.y.mesaj_izinli(o, tur):
                    continue
                if tur == "yanki":
                    koruma.mesaj(ws, tur, d)
                elif tur == "drive":
                    koruma.mesaj(ws, tur, d)
                    ret = self.y.sur(bag, sayi(d.get("t")), sayi(d.get("s")))
                    if ret == "beklemede" and abs(sayi(d.get("t"))) > 0.02:
                        await uyar("Aracın sahibi sürüşü durdurdu. Geri verince sürersin.")
                    elif ret == "mesgul":
                        await uyar("Araç başka bir ekrandan sürülüyor.")
                elif tur == "start" or tur == "lock" and d.get("on") is False:
                    if not self.y.basla(o):
                        await uyar("Aracı yalnız sahibi yeniden başlatabilir.")
                elif tur == "ping":
                    await ws.send_json({"type": "pong", "id": d.get("id"), "goruntu": self.pilot.kumanda.gecikme.ozet(request.remote)})
        finally:
            g.cancel()
            koruma.ayrildi(ws)
            self.ayrildi(bag)
        return ws


def cihaz_adi(ua):
    return next((ad for iz, ad in (("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android telefon"), ("Macintosh", "Mac"),
                                   ("Windows", "Windows bilgisayar")) if iz in ua), "Telefon")
