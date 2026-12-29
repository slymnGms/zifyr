# -*- coding: utf-8 -*-
"""Zifyr Yarış'ın araçtaki yarısı: etkinliğe kodla katılma, sürücü izni, yarış sınırı, konum bildirimi (../yaris/README.md).

Sürüş sunucusunun içinde çalışır. Kod girilmediyse ağa çıkmaz, sürüşü değiştirmez. Etkinlikteyken yalnız kısar: tavan ve kısa fren yaris/bag.py ile
girer; STOP, kilit, misafir tavanı, asistan ve korumalar üsttedir. Uçlar (/api/yaris…) yetki.py'den geçer: yalnız sahip oturumu.
İzin verilen sürücü eşleşmez, misafir girişi alır (izin): telefonu bir sır üretir, istekle yalnız sırrın özeti gelir; izinden sonra sırrı araca kendi
gösterir (POST /api/yaris/giris). Giriş, yarış sunucusu "bu aracın sürücüsü o" dedikçe sürer; bırakınca, çıkarılınca ya da araç yarıştan ayrılınca biter.
Gerçek araçta sürücü isteği sahibin iznini bekler, sunucu ağda aranır ve katılınca çarpışma koruması açılır (yaris/sorular.md 1, 8, 9).
Yarış kodu ../yaris klasöründedir; yaris/ onun üretilmiş kopyasıdır (yaris/arac/pi_kopya.py). GERÇEK ARAÇTA DENENMEDİ."""
import asyncio
import hmac
import json
import logging
import math
import re
import socket
import time
from urllib.parse import urlsplit

import yaris_guc
from garaj_hat import yerel
from yaris import bag, carpisma
from yaris.ajan import Ajan
from yaris.bul import bul
from yaris.katilim import Katilim
from yaris.konumcu import Konumcu
from yaris.sinir import Sinir
from yetki import YARISCI_SN, Hata, ozet

log = logging.getLogger("zifyr")


def kendi_adresim(sunucu, kapi):
    """Telefonun bağlanacağı "IP:kapı": yarış sunucusuna hangi ağdan ulaşıyorsak onun adresi. Paket yollanmaz."""
    u = urlsplit(sunucu or "")
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect((u.hostname or "192.0.2.1", u.port or 9))
            return f"{s.getsockname()[0]}:{kapi}"
    except OSError:
        return ""


class Yaris:
    def __init__(self, pilot, cfg, sim, kapi, sifreli=False, saat=time.monotonic):
        self.pilot, self.saat = pilot, saat
        d = cfg["donanim"]
        self.eksik = ("Araç şifreli bağlantıyla açılmış; yarış uygulaması ona bağlanamaz." if sifreli else
                      "Yarışa katılmak için teker hızı ve hareket sensörü gerekir: araç pistteki yerini onlarla bulur." if not (d["teker_hizi"] and d["imu"]) else None)
        self.sinir, self.secici, self.konumcu = Sinir(), carpisma.Secici(), Konumcu()
        self._t, self._donus = None, 0.0
        self.garajdan, self._asil_ad = False, None           # etkinliğe garaj mı soktu
        c = pilot.cfg
        azami = c["geometry"]["v_full_mps"] * max(m["limit"] for m in c["modes"])
        ad = cfg["kimlik"]["ad"]
        self.ajan = Ajan(None, None, ad, self.konum, self, {"azami_mps": round(azami, 2), "sinif": ad, "gercek": not sim, "benzetim": bool(sim)},
                         lambda sunucu: kendi_adresim(sunucu, kapi), adaylar=bul)
        self.katilim = Katilim(self.ajan, "sahip")
        self.katilim.izin = self.izin_ver
        self.izin, self.cikan, self._cikar_t = None, None, 0.0      # izin: {kim, ad, ozet, t, goruldu, oturum}; cikan: izni biten sürücü (sunucuya bildirilir)
        bag.tak(pilot, self.sinir)
        carpisma.tak(pilot.pa, self.secici, saat)
        pilot.yaris_ajan, pilot.yaris_secici, pilot.yaris_garaj = self.ajan, self.secici, self.garaj
        asil = pilot.apply

        def apply():
            self.adim()
            return asil()
        pilot.apply = apply
        yaris_guc.tak(pilot)                                 # süren gücün sesi; ışığı yaris_isik.py, ekranı telemetri
        oku = pilot.telemetry

        def telemetry():
            t = oku()
            t["yaris"].update(istek=self.katilim.durum()["istek"], misafir=self.misafir())      # sahibin telefonu izin sorusunu buradan gösterir
            return t
        pilot.telemetry = telemetry

    # ---- ajanın "sinir" dediği yüz: sunucunun komutu üç yere gider ----
    def komut(self, d, t):
        self.sinir.komut(d, t)
        self.secici.komut(d, t)
        self.konumcu.komut(d, self.ajan.pist)
        if "surucu" in d:
            self.izin_komut(d["surucu"])

    def baglandi(self):
        self.sinir.baglandi()

    def cik(self):
        self.sinir.cik()
        self.secici.cik()
        self.konumcu.cik()
        self.izin_bitir("yaris")
        self.cikan = None

    # ---- izin verilen sürücünün misafir girişi ----
    def izin_ver(self, kim, ad, oz):
        """Sahip izin verdi. Dönüş: None ya da izni engelleyen metin. Özet yollamayan eski uygulama için giriş açılmaz: o telefon eşleşir."""
        m = self.pilot.yetki.misafir()
        if m and not m.yaris:
            return "Araçta davetle gelen bir misafir var. Önce Misafir sayfasından onu çıkar."
        if self.izin and abs(self.pilot.v) > 0.05:           # kumanda yürüyen araçta el değiştirmez
            return "Önce araç dursun, sonra izin ver."
        self.izin_bitir("yaris")
        self.cikan = None
        if isinstance(oz, str) and re.fullmatch(r"[0-9a-f]{64}", oz):
            self.izin = {"kim": kim, "ad": ad, "ozet": oz, "t": self.saat(), "goruldu": False, "oturum": None}
        return None

    def izin_bitir(self, neden):
        i, self.izin = self.izin, None
        if i:
            self.ajan.surucu = None
        if i and i["oturum"]:
            self.pilot.yetki.bitir(i["oturum"], neden)

    def izin_komut(self, surucu):
        """Sunucunun her komutunda (5 Hz): aracın sürücüsü hâlâ izinli kişi mi."""
        i, now = self.izin, self.saat()
        self.izin_bak()
        if self.izin:
            if surucu == i["kim"]:
                i["goruldu"], i["t"] = True, now
                if i["oturum"]:
                    i["oturum"].bitis = self.pilot.yetki.saat() + YARISCI_SN
            elif i["goruldu"] or now - i["t"] > 10:          # bıraktı, çıkarıldı ya da araç başkasına geçti
                self.izin_bitir("yaris")
        if self.cikan and surucu == self.cikan and now - self._cikar_t > 2:
            self._cikar_t = now
            self.ajan.bekleyen.append({"tip": "surucu_cikar", "kim": self.cikan})

    def izin_bak(self):
        """Oturum araçta kapandıysa (sahip bitirdi, süre doldu, sürücü çıktı) izin de biter."""
        i = self.izin
        if i and (not self.pilot.yetki.gecerli(i["oturum"]) if i["oturum"] else self.saat() - i["t"] > YARISCI_SN):
            self.izin, self.cikan, self.ajan.surucu = None, i["kim"], None

    def misafir(self):
        self.izin_bak()
        i = self.izin
        return {"ad": i["ad"], "beklemede": i["oturum"].beklemede} if i and i["oturum"] else None

    async def giris(self, request):
        """Sürücünün telefonu sırrını gösterir, misafir çerezi alır. Uygulama yeniden bağlanırsa aynı sır eski oturumun yerine yenisini açar."""
        kapi = request.app["kapi"]
        y, ip, d = kapi.y, request.remote or "?", await kapi._json(request)
        if y.sinir.dolu(ip):
            raise Hata("cok", "Çok fazla deneme oldu. Bir dakika bekle.", 429)
        self.izin_bak()
        i, sir = self.izin, d.get("sir")
        if not (i and isinstance(sir, str) and 32 <= len(sir) <= 128 and hmac.compare_digest(ozet(sir), i["ozet"])):
            y.sinir.yanlis(ip)
            raise Hata("gecersiz", "Bu araç için sürüş iznin yok. Araç listesinden yeniden iste.", 403)
        eski, i["oturum"] = i["oturum"], None
        if eski:
            y.bitir(eski, "yenilendi")
        anahtar, i["oturum"] = y.yarisci_ekle(i["ad"])
        log.warning("Yarış sürücüsü bağlandı: %s (%s)", i["ad"], ip)
        yanit = kapi._tamam()
        kapi._cerez(request, yanit, anahtar, 12 * 3600)      # çerez uzun, oturum kısa: süreyi araç sayar
        return yanit

    # ---- garajdan katılma (garaj-sozlesme.md § 9) ----
    def garaj(self, d):
        """Eşleşmiş garajın imzalı iletisi: kodu ve sunucuyu sahibin yerine garaj yazar. Sürüş izni vermez: yalnız sahibin kendi telefonunun ya da
        araca zaten girmiş sürücünün turları o adla sayılır. Sahibin elle girdiği etkinliğe dokunmaz."""
        a, is_ = self.ajan, d.get("is")
        if is_ == "katil":
            kod, u = d.get("kod"), urlsplit("//" + str(d.get("sunucu") or ""))
            try:
                kapi = u.port
            except ValueError:
                return
            if self.eksik or not (isinstance(kod, str) and re.fullmatch(r"[0-9]{4}", kod)) or not kapi or not yerel(u.hostname):
                return
            url = f"ws://{u.hostname}:{kapi}/ws"
            if a.kod and (not self.garajdan or (a.kod, a.sabit) == (kod, url)):
                return
            if not self.garajdan:
                self._asil_ad = a.ad
            a.katil(kod)
            a.sabit = a.sunucu = url
            a.ad, self.garajdan, self.pilot.assist = str(d.get("ad") or a.ad)[:24], True, True
            self.katilim.istekler, self.katilim.benim = {}, {}
            log.info("Yarış: garajın etkinliğine katılıyor")
        elif is_ == "surucu" and self.garajdan:
            self.katilim.yanitla(d.get("kim"), True, benim=True)
        elif is_ == "ayril" and self.garajdan:
            a.sabit = None
            a.ayril()
            a.ad, self.garajdan = self._asil_ad, False
            self.katilim.istekler, self.katilim.benim = {}, {}

    # ---- konum ----
    def adim(self):
        """Sürüş çevriminde, çıkış yazılmadan önce. Burada çıkan hata sürüşü durdurmaz; konum bayatlar ve sunucu sarı bayrak açar."""
        now, p = self.saat(), self.pilot
        dt, self._t = 0.0 if self._t is None else min(0.1, max(0.0, now - self._t)), now
        try:
            h = p.yardim.h
            taze = not p.yardim.bozuk and h.taze(now) and p.speed_src != "model"
            donus, self._donus = h.donus_top - self._donus, h.donus_top
            if not taze:                                     # sensör sustu: direksiyondan kaba tahmin (artı direksiyon sağa)
                g = p.cfg["geometry"]
                donus = -p.v * math.tan(p.out_s * math.radians(g["max_steer_deg"])) / g["wheelbase_m"] * dt
            k = self.konumcu
            k.adim(now, dt, p.v, donus, taze, "devrilme" in h.kesik, abs(p.out_t) > 0.02)
            self.secici.konum(*((k.x, k.y, k.yon) if k.guvenilir else (None, None, None)), now)
        except Exception:
            self.secici.konum(None, None, None, now)
            if not getattr(self, "_yazildi", False):
                self._yazildi = True
                log.exception("Yarış konumu hesaplanamadı, sürüş sürüyor")

    def konum(self):
        k = self.konumcu.konum(self.pilot.battery.pct)
        return k if k and self.saat() - k[0] < 0.5 else None

    async def benzetim_koy(self, request):
        """Yalnız benzetim: aracı elle kalkış yerine koymanın karşılığı (yarış uygulamasındaki düğme)."""
        from aiohttp import web
        try:
            d = await request.json()
        except (ValueError, json.JSONDecodeError):
            d = None
        if not self.konumcu.duruyor:
            return web.json_response({"metin": "Önce araç dursun."}, status=409)
        if not (isinstance(d, dict) and self.konumcu.koy(self.ajan.pist, d)):
            return web.json_response({"metin": "Yer okunamadı."}, status=400)
        return web.json_response({"tamam": True})

    # ---- sunucu ----
    async def ajani_calistir(self):
        while not self.ajan.dur:
            try:
                await self.ajan.kos()
            except Exception:
                self.ajan.bagli = False
                log.exception("Yarış bağlantısı hata verdi, yeniden denenecek")
                await asyncio.sleep(2)

    async def http(self, request):
        from aiohttp import web
        d = {}
        if request.method == "POST" and request.can_read_body:
            try:
                d = await request.json()
            except (ValueError, json.JSONDecodeError):
                pass
        if request.path == "/api/yaris/izin":                # sahip: sürücünün iznini bitir ya da durdurduğu sürüşü geri ver
            kod, yanit = 200, None
            if d.get("ne") == "bitir" and self.izin:
                kim = self.izin["kim"]
                self.izin_bitir("sahip")
                self.cikan = kim
            elif d.get("ne") == "geri-ver" and self.misafir():
                self.pilot.yetki.geri_ver(request["oturum"])
            else:
                kod, yanit = 409, {"metin": "Araçta yarış sürücüsü yok."}
            yanit = yanit or self.katilim.durum()
        elif self.eksik and request.path == "/api/yaris/katil":
            kod, yanit = 400, {"metin": self.eksik}
        else:
            kod, yanit = self.katilim.http(request.method, request.path, d)
            if kod == 200 and request.path == "/api/yaris/katil":
                self.pilot.assist = True                     # gerçek yarışta koruma açık başlar; Asistan düğmesi sonra sürücünün seçimidir
                log.info("Yarış: etkinlik kodu girildi, sunucu aranıyor")
        if kod == 200:
            yanit = {**yanit, "misafir": self.misafir()}
        return web.json_response(yanit, status=kod, headers={"Cache-Control": "no-store"})


def kur(app, pilot, cfg, args):
    """build_app'ten. Sürüş çıkışı olmayan ya da yarışı kapalı araçta hiçbir şey eklemez: uç yoktur, uygulama Yarış satırını göstermez."""
    if not cfg["yaris"]["acik"] or cfg["drive"] != "car":
        return None
    y = app["yaris"] = Yaris(pilot, cfg, args.sim, getattr(args, "port", 8080), sifreli=bool(getattr(args, "cert", None)))
    app.router.add_get("/api/yaris", y.http)
    for uc in ("katil", "ayril", "onay", "izin"):
        app.router.add_post("/api/yaris/" + uc, y.http)
    if args.sim:                                             # gerçek araçta bu uç yoktur
        app.router.add_post("/benzetim/koy", y.benzetim_koy)
    app.router.add_post("/api/yaris/giris", y.giris)         # herkese açık uç: sırrı bilmeyen giremez (yetki.py → HERKES_UC)

    async def yasam(app):
        isler = [asyncio.ensure_future(y.ajani_calistir()), asyncio.ensure_future(bag.izle(pilot, y.ajan))]
        yield
        y.ajan.dur = True
        for i in isler:
            i.cancel()
    app.cleanup_ctx.append(yasam)
    return y
