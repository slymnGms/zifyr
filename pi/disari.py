# -*- coding: utf-8 -*-
"""Dışarıdan nöbet izleme (../ev.md): evdeki aracın nöbet fotoğrafına ve piline sahibin KENDİ WireGuard sunucusu üzerinden bakılır.

Kapalı gelir, sahibin açık onayı olmadan kurulmaz. Sürüş sunucusu tünele hiç açılmaz:
  1. İzleme ayrı bir sunucudur; yalnız tünel adresinde dinler ve aşağıdaki YOLLAR'dan başka ucu yoktur. Sürüş, STOP, START, ayar yoktur.
  2. Asıl sunucu (zifyr.py) tünelden gelen her isteği, daha hiçbir ucuna bakmadan geri çevirir (tunel_kapisi).
  3. Çekirdek de tünelden yalnız bu kapıyı geçirir (tunel.py, nftables).
Fotoğraf gizlilik perdesinden geçer: perde inikken eski kareler de verilmez. Canlı görüntü yoktur.
Dışarıdan yapılabilen tek iş tünelin anahtarını silmektir: araç çalınırsa kamera sahibin ağından düşer.
Gerçek WireGuard sunucusuyla ve gerçek araçta denenmedi."""
import asyncio
import hmac
import ipaddress
import json
import logging
import secrets
import subprocess
import time
from pathlib import Path

import duyuru
from ev_bagi import GizliDosya
from gizlilik import KAPALI
from tunel import KAPI, Hata, denetle
from yetki import Sinirla, ozet

log = logging.getLogger("zifyr")
HERE = Path(__file__).resolve().parent
YARDIMCI = "/usr/local/sbin/zifyr-tunel"
OTURUM_SN, OLAY_EN_COK, YENIDEN_S = 12 * 3600, 20, 10.0
YOLLAR = {("GET", "/"), ("GET", "/s/{ad}"), ("GET", "/durum"), ("GET", r"/foto/{no:\d{1,9}}/{ad}"), ("POST", "/giris"), ("POST", "/anahtari-sil")}
DOSYA = frozenset({"disari.js", "disari.css", "yetki.css", "dil.js", "dil-en.js", "basma.js"})
CEREZ = "zifyr_disari"
BASLIK = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
          "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"}


def yardimci(is_, girdi=None):
    """Yönetici yardımcısı. Dönüş: yazdığı satır (yalnız "kur": aracın açık anahtarı)."""
    if not Path(YARDIMCI).exists():
        raise Hata("Tünel araçları kurulu değil. Araçta bir kez: ./install.sh --disari")
    try:
        r = subprocess.run(["sudo", "-n", YARDIMCI, is_], input=girdi, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        raise Hata("Tünel aracı yanıt vermedi") from None
    if r.returncode:
        raise Hata(r.stderr.strip().splitlines()[-1] if r.returncode == 2 and r.stderr.strip() else "Tünel aracı hata verdi")
    return r.stdout.strip()


def _ip(yer):
    try:
        ip = ipaddress.ip_address(str(yer[0]).split("%")[0])
    except (ValueError, TypeError, IndexError):
        return None
    return getattr(ip, "ipv4_mapped", None) or ip


class Disari:
    def __init__(self, pilot, dizin=None, yardimci=yardimci, denetle=denetle, kapi=KAPI, saat=time.monotonic):
        self.p, self.yardimci, self.denetle, self.kapi, self.saat = pilot, yardimci, denetle, kapi, saat
        self.dosya, self.sinir, self.oturum = GizliDosya("disari.json", dizin), Sinirla(saat=saat), {}
        self.c = None                                        # {"acik", "sunucu", "uc", "adres", "izin", "acik_anahtar", "kod"}
        self.evre, self.neden, self.kosan = "kapali", None, None
        d = self.dosya.oku()
        if d:
            try:
                self.c = {**denetle(d), "acik": d.get("acik") is True, "acik_anahtar": str(d["acik_anahtar"]), "kod": str(d["kod"])}
            except (Hata, KeyError):
                log.error("Dışarıdan izleme ayarı okunamadı: kapalı")
        self._aglar()

    def _aglar(self):
        c = self.c
        self.adres = ipaddress.ip_address(c["adres"]) if c else None
        self.izin = [ipaddress.ip_network(x) for x in c["izin"]] if c else []

    def tunelden(self, request):
        """Bağlantı tünelden mi geldi. Ayar durdukça, izleme kapalıyken de bakılır: tünel elle açılmış olabilir.
        Karşı adrese güvenilir: WireGuard izin listesinde olmayan kaynak adresi içeri almaz."""
        if self.c is None:
            return False
        t = request.transport
        if t is None:
            return True
        ben, o = _ip(t.get_extra_info("sockname")), _ip(t.get_extra_info("peername"))
        return ben is None or o is None or ben == self.adres or any(o.version == n.version and o in n for n in self.izin)

    # ---- sahibin işleri (evdeyken, asıl sunucudan) ----
    def kaydet(self, d):
        if d.get("onay") is not True:
            raise Hata("Kameranın fotoğrafları evin dışından görülebilir olacak. Önce bunu onayla")
        c = self.denetle(d)
        ev = duyuru.adres()
        if ev and any(ipaddress.ip_address(ev) in ipaddress.ip_network(x) for x in [c["adres"], *c["izin"]] if ":" not in x):
            raise Hata("Bu adres ev ağınla çakışıyor. Tünele ayrı bir aralık seç, örneğin 10.9.0.")      # yoksa evdeki telefon da dışarıda sayılırdı
        if self.c:
            self.yardimci("kapat")                           # eski tünel, yeni ayar yazılmadan insin
        anahtar = self.yardimci("kur", json.dumps(c))
        self.c = {**c, "acik": False, "acik_anahtar": anahtar, "kod": self.c["kod"] if self.c else ""}
        self._aglar()
        self.dosya.yaz(self.c)
        log.warning("Dışarıdan izleme ayarlandı")

    def kod_yarat(self):
        """Yeni erişim kodu: bir kez gösterilir, araçta yalnız özeti durur. Açık oturumlar düşer."""
        if self.c is None:
            raise Hata("Önce tüneli ayarla")
        kod = "-".join("".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(5)) for _ in range(4))
        self.c = {**self.c, "kod": ozet(kod)}
        self.dosya.yaz(self.c)
        self.oturum.clear()
        return kod

    def ayarla(self, acik):
        if self.c is None:
            raise Hata("Önce tüneli ayarla")
        if acik and not self.c["kod"]:
            raise Hata("Önce erişim kodu oluştur")
        self.yardimci("ac" if acik else "kapat")
        self.c = {**self.c, "acik": acik}
        self.dosya.yaz(self.c)
        self.oturum.clear()
        log.warning("Dışarıdan izleme %s", "AÇIK" if acik else "kapalı")

    def sil(self):
        """Anahtar silinemezse ayar da durur: asıl sunucunun tünel kapısı o ayara bakar."""
        self.oturum.clear()
        self.yardimci("sil")
        self.dosya.sil()
        self.c = None
        self._aglar()
        log.warning("Dışarıdan izleme silindi, tünel anahtarı yok")

    def ozet(self):
        c = self.c
        return {"kurulu": c is not None, "acik": bool(c and c["acik"]), "evre": self.evre, "neden": self.neden, "kodVar": bool(c and c["kod"]), "kapi": self.kapi,
                **({k: c[k] for k in ("sunucu", "uc", "adres", "izin", "acik_anahtar")} if c else {})}

    # ---- dışarıya giden ----
    def durum(self):
        p, n = self.p, self.p.nobet
        gizli = bool(p.gizlilik and p.gizlilik.acik)
        b, c = p.battery, p.charge or {}
        return {"ad": p.cfg["kimlik"]["ad"], "pil": None if b.pct is None else round(b.pct), "sarjda": bool(c.get("plugged")), "nobet": bool(n and n.acik), "nobet_kapanis": n.kapanis if n else None,
                "gizli": gizli, "olaylar": [{"no": o["no"], "zaman": o["zaman"], "neden": o["neden"], "fotosuz": "gizlilik açık" if gizli and o["foto"] else o["fotosuz"], "foto": [] if gizli else o["foto"]}
                                            for o in (n.depo.olaylar[:-OLAY_EN_COK - 1:-1] if n else [])]}

    # ---- ayrı sunucu ----
    def uygulama(self):
        from aiohttp import web

        def ret(kod, metin):
            return web.json_response({"metin": metin}, status=kod, headers=BASLIK)

        def girdi(request):
            s = self.oturum.get(ozet(request.cookies.get(CEREZ, "")))
            return s is not None and self.saat() < s

        def ayni(request):
            """Yazan istekler: aynı sayfadan ve JSON."""
            return request.headers.get("Origin") == f"http://{request.host}" and request.content_type == "application/json" and 0 < (request.content_length or 0) <= 512

        async def govde(request):
            try:
                d = json.loads(await request.text())
            except (ValueError, RecursionError):
                d = None
            return d if isinstance(d, dict) else {}

        @web.middleware
        async def bekci(request, handler):
            # Yalnız tünel adresiyle sorulan istek: başka bir alan adı bu adrese yönlendirilip sayfayı okuyamasın
            host = (request.host or "").rsplit(":", 1)[0].strip("[]")
            if not self.tunelden(request) or host != str(self.adres) or not (self.c and self.c["acik"]):
                return ret(403, "Buradan izlenemez")
            return await handler(request)

        async def sayfa(request):
            return web.FileResponse(HERE / "static" / "disari.html", headers=BASLIK)

        async def dosya(request):
            ad = request.match_info["ad"]
            return web.FileResponse(HERE / "static" / ad, headers=BASLIK) if ad in DOSYA else ret(404, "Yok")

        async def giris(request):
            ip = request.remote or "?"
            if not ayni(request):
                return ret(400, "İstek biçimi yanlış")
            if self.sinir.dolu(ip):
                return ret(429, "Çok fazla deneme oldu. Bir dakika bekle")
            kod = (await govde(request)).get("kod")
            kod = "".join(x for x in kod.lower() if x.isalnum()) if isinstance(kod, str) and len(kod) <= 64 else ""
            kod = "-".join(kod[i:i + 5] for i in range(0, len(kod), 5))
            if not hmac.compare_digest(ozet(kod), self.c["kod"]):
                self.sinir.yanlis(ip)
                return ret(403, "Erişim kodu yanlış")
            now, a = self.saat(), secrets.token_urlsafe(32)
            self.oturum = {k: s for k, s in self.oturum.items() if s > now} if len(self.oturum) < 16 else {}
            self.oturum[ozet(a)] = now + OTURUM_SN
            y = web.json_response({"tamam": True}, headers=BASLIK)
            y.set_cookie(CEREZ, a, max_age=OTURUM_SN, httponly=True, samesite="Strict", path="/")
            return y

        async def durum(request):
            return web.json_response(self.durum(), headers=BASLIK) if girdi(request) else ret(401, "Erişim kodunu yaz")

        async def foto(request):
            if not girdi(request):
                return ret(401, "Erişim kodunu yaz")
            perde = lambda: bool(self.p.gizlilik and self.p.gizlilik.acik)      # noqa: E731
            if perde():
                return ret(403, KAPALI)
            try:
                v = await asyncio.get_running_loop().run_in_executor(None, self.p.nobet.depo.foto, int(request.match_info["no"]), request.match_info["ad"])
            except (OSError, AttributeError):
                return ret(404, "Fotoğraf bulunamadı")
            return ret(403, KAPALI) if perde() else web.Response(body=v, content_type="image/jpeg", headers=BASLIK)      # okurken inmiş olabilir

        async def anahtari_sil(request):
            if not girdi(request):
                return ret(401, "Erişim kodunu yaz")
            if not ayni(request) or (await govde(request)).get("onay") is not True:
                return ret(400, "İstek biçimi yanlış")
            asyncio.get_running_loop().call_later(0.5, lambda: asyncio.ensure_future(self.sil_disaridan()))      # yanıt gitsin, sonra tünel düşer
            return web.json_response({"tamam": True}, headers=BASLIK)

        app = web.Application(middlewares=[bekci], client_max_size=1024)
        r = app.router
        for (y, yol), f in {("GET", "/"): sayfa, ("GET", "/s/{ad}"): dosya, ("GET", "/durum"): durum, ("GET", r"/foto/{no:\d{1,9}}/{ad}"): foto,
                            ("POST", "/giris"): giris, ("POST", "/anahtari-sil"): anahtari_sil}.items():
            r.add_route(y, yol, f)
        return app

    async def sil_disaridan(self):
        for i in range(3):
            try:
                return await asyncio.get_running_loop().run_in_executor(None, self.sil)
            except (Hata, OSError) as h:
                log.error("Tünel anahtarı silinemedi (%d. deneme): %s", i + 1, h)
                await asyncio.sleep(2)

    async def dongu(self):
        """Tünel adresi varken dinler; tünel düşerse kapanır, dönünce yeniden açılır."""
        from aiohttp import web
        ilk = True
        try:
            while True:
                istenen = self.adres if self.c and self.c["acik"] else None
                if self.kosan and self.kosan[1] != istenen:
                    await self._durdur()
                if istenen and not self.kosan:
                    try:
                        if ilk:                              # araç yeni açıldı: tüneli biz kurarız, sistem kendiliğinden kurmaz
                            await asyncio.get_running_loop().run_in_executor(None, self.yardimci, "ac")
                        kosucu = web.AppRunner(self.uygulama(), access_log=None, shutdown_timeout=1.0)
                        await kosucu.setup()
                        try:
                            await web.TCPSite(kosucu, str(istenen), self.kapi).start()
                        except OSError:
                            await kosucu.cleanup()
                            raise Hata("Tünel kapalı, yeniden deneniyor") from None
                        self.kosan, self.evre, self.neden = (kosucu, istenen), "acik", None
                    except Hata as h:
                        self.evre, self.neden = "hata", str(h)
                elif not istenen:
                    self.evre, self.neden = "kapali", None
                ilk = False
                for _ in range(int(YENIDEN_S / 0.25)):
                    await asyncio.sleep(0.25)
                    if (self.adres if self.c and self.c["acik"] else None) != (self.kosan[1] if self.kosan else istenen):
                        break
        finally:
            await self._durdur()

    async def _durdur(self):
        k, self.kosan = self.kosan, None
        if k:
            await k[0].cleanup()


def tunel_kapisi(app, d):
    """Asıl sunucunun en dış katı: tünelden gelen hiçbir istek (sürüş, STOP, sayfa, dosya, websocket) içeri girmez."""
    from aiohttp import web

    @web.middleware
    async def kapi(request, handler):
        if d.tunelden(request):
            return web.json_response({"hata": "disari", "metin": "Araca dışarıdan bağlanılamaz."}, status=403, headers={"Cache-Control": "no-store"})
        return await handler(request)
    app.middlewares.insert(0, kapi)


def kur(app, pilot, **ek):
    from bakim_web import _json, _kaynak, sahip_mi
    d = app["disari"] = Disari(pilot, **ek)
    tunel_kapisi(app, d)
    yetki = {"hata": "yetki", "metin": "Bunun için araç sahibi olman gerekir."}

    async def sayfa(request):
        return app["kapi"]._sayfa("ev.html")

    async def oku(request):
        return _json(d.ozet()) if sahip_mi(request) else _json(yetki, 403)

    def uc(f):
        async def isle(request):
            if not sahip_mi(request):
                return _json(yetki, 403)
            g = None
            if _kaynak(request) and request.content_type == "application/json" and 0 < (request.content_length or 0) <= 2048:
                try:
                    g = json.loads(await request.text())
                except (ValueError, RecursionError):
                    pass
            if not isinstance(g, dict):
                return _json({"hata": "istek", "metin": "İstek biçimi yanlış."}, 400)
            try:
                ek = await asyncio.get_running_loop().run_in_executor(None, f, g)
            except Hata as h:
                return _json({"hata": "ayar", "metin": str(h)}, 409)
            except OSError:
                return _json({"hata": "disk", "metin": "Ayar saklanamadı, belleği kontrol et."}, 503)
            return _json({**d.ozet(), **(ek or {})})
        return isle

    def acik(g):
        if not isinstance(g.get("acik"), bool):
            raise Hata("İstek anlaşılmadı")
        d.ayarla(g["acik"])

    async def yasam(app):
        g = asyncio.ensure_future(d.dongu())
        yield
        g.cancel()
        await asyncio.gather(g, return_exceptions=True)
    app.router.add_get("/ev", sayfa)                     # iki ayar da bu sayfada (static/ev.html)
    app.router.add_get("/api/disari", oku)
    for yol, f in {"": lambda g: d.kaydet(g), "/acik": acik, "/kod": lambda g: {"kod": d.kod_yarat()}, "/sil": lambda g: d.sil()}.items():
        app.router.add_post("/api/disari" + yol, uc(f))
    app.cleanup_ctx.append(yasam)
    return d
