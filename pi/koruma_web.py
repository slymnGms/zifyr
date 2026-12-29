# -*- coding: utf-8 -*-
"""Zifyr korumanın web tarafı: bağlantı yoklaması, unutma ertelemesi, güncelleme uçları ve yeni sürümün sağlık sınaması.

Yetki: güncelleme uçları yalnız SAHİBE açıktır (yetki.py rolleri: "sahip", "misafir"). misafir.py kapısı takılı değilse
sahip bilinemez ve uçlar kapalıdır; tek istisna --sim ile bu bilgisayardan gelen istektir. Varsayılan ret."""
import asyncio
import json
import logging
import os
import re
import signal
import ssl
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

from aiohttp import ClientSession, ClientTimeout, web

import baslat
import guncelleme as g
import koruma_pil
from koruma import Koruma, Olcer

HERE = Path(__file__).resolve().parent
SAHIP = "sahip"
YOKLA_SN = 0.25
log = logging.getLogger("zifyr")


class Hata(Exception):
    def __init__(self, metin, kod=409):
        super().__init__(metin)
        self.metin, self.kod = metin, kod


class KorumaWeb:
    def __init__(self, app, pilot, cfg, port=8080, tls=False, kapat=None, kok=None):
        self.app, self.p, self.port, self.tls = app, pilot, port, tls
        self.k = Koruma(pilot, cfg, app["sim"], kapat)
        self.a = self.k.a["guncelleme"]
        self.k.kare_yasi = lambda kim, yon: pilot.kumanda.gecikme.son_kare(kim, yon)
        kok = kok or os.environ.get("ZIFYR_KOK")
        self.kok = Path(kok) if kok and (Path(kok) / baslat.DURUM).is_file() else None
        self.olcerler, self.gorevler = {}, []
        self.suren = None                                    # son sürüş komutunu yollayan websocket
        self.is_ = {"adim": "bos"}                           # bos | aliniyor | hazir | kuruluyor | yeniden
        self.kilit = None                                    # olay döngüsü açılınca (Python 3.9)
        self.yeniden = self._yeniden
        r = app.router
        r.add_get("/guncelleme", self._sayfa)
        r.add_get("/saklama.ics", self._takvim)
        r.add_get("/api/guncelleme", self._sahip(self._durum))
        r.add_put("/api/guncelleme/paket", self._sahip(self._yukle))
        for yol, f in (("bak", self._bak), ("kur", self._kur), ("don", self._don), ("vazgec", self._vazgec)):
            r.add_post("/api/guncelleme/" + yol, self._sahip(f))
        self.deneme = os.environ.get("ZIFYR_DENEME") if self.kok else None
        if self.deneme:
            self.k.kilitler["deneme"] = "yeni sürüm sınanıyor"
        app.on_startup.append(self._basla)
        app.on_cleanup.append(self._bitir)

    async def _basla(self, app):
        self.kilit = asyncio.Lock()
        if self.deneme:
            self.gorevler.append(asyncio.ensure_future(self._saglik()))

    async def _bitir(self, app):
        for t in [*self.gorevler, *(t for _, t in self.olcerler.values())]:
            t.cancel()

    # ---- websocket ----
    def baglandi(self, ws, adres=""):
        """Her sahip ekranına ayrı yoklama: tıkanan bir telefon öbürünün ölçümünü bozmaz."""
        o = Olcer(adres)

        async def yokla():
            try:
                while not ws.closed:
                    await asyncio.sleep(YOKLA_SN)
                    await ws.send_json({"type": "olc", "id": o.yokla(time.monotonic())})
            except (ConnectionError, RuntimeError):
                pass
        self.olcerler[ws] = (o, asyncio.ensure_future(yokla()))

    def ayrildi(self, ws):
        o = self.olcerler.pop(ws, None)
        if o:
            o[1].cancel()
        if self.suren is ws:
            self.suren = None
            self._bagla()

    def _bagla(self):
        o = self.olcerler.get(self.suren)
        self.k.olcer = o[0] if o else None

    def mesaj(self, ws, tur, d):
        """True: mesaj burada bitti."""
        now = time.monotonic()
        if tur == "yanki":
            if ws in self.olcerler:
                self.olcerler[ws][0].yanki(d.get("id"), now)
            return True
        if tur == "drive":
            # Birden çok ekran açıksa süren odur; hiçbiri sürmüyorsa göstergeyi son komut yollayan besler
            hareket = any(isinstance(d.get(x), (int, float)) and abs(d[x]) > 0.02 for x in "ts")
            if self.suren is None or hareket:
                self.suren = ws
                self._bagla()
            if self.suren is ws:
                self.k.goruntu.bak(now, self.olcerler[ws][0].kim if ws in self.olcerler else None, d.get("goz"))
            return False
        if tur == "unutmaErtele":
            if self.k.unutma.ertele(now):
                self.p.notice = (f"{self.k.a['unutma']['ertele_dk']} dakika daha açık kalacak", now)
            return True
        if tur == "korumaSim":                               # yalnız benzetim: sıcaklık ve unutma denemesi
            if self.app["sim"]:
                self._sim(d, now)
            return True
        if tur not in ("ping", "track"):                     # düğmeye basan biri var
            self.k.unutma.etkin(now)
        return False

    def _sim(self, d, now):
        for ad, i in self.k.isi.items():
            if ad in d:
                v = d[ad]
                i.c["takili"] = True
                self.k.sim_isi[ad] = v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
        for ad in ("pil", "volt"):                           # pil sıcaklığı (°C) ve paket gerilimi (V); null: ölçüm yok
            if ad in d:
                v = d[ad]
                self.k.sim_isi[ad] = v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
        if d.get("unutuldu"):
            self.k.unutma.erteli, self.k.unutma.son = 0.0, now - 60 * self.k.a["unutma"]["uyar_dk"]
        if isinstance(d.get("gecikme"), int):                # yoklamaları yapay geciktir
            for o, _ in self.olcerler.values():
                o.yanki = (lambda o, ms: lambda no, t: Olcer.yanki(o, no, t + ms / 1000))(o, d["gecikme"])

    # ---- yetki ----
    def _rol(self, request):
        if "kapi" in self.app:
            o = request.get("oturum")
            return o.rol if o else None
        return SAHIP if self.app["sim"] and request.remote in ("127.0.0.1", "::1") else None

    def _sahip(self, f):
        async def uc(request):
            try:
                if self._rol(request) != SAHIP:
                    raise Hata("Bunun için araç sahibi olman gerekir.", 403)
                if request.method != "GET" and urlsplit(request.headers.get("Origin", "")).netloc.lower() != (request.host or "?").lower():
                    raise Hata("İstek başka bir sayfadan geldi.", 403)
                return web.json_response(await f(request) or self._ozet(), headers={"Cache-Control": "no-store"})
            except (Hata, g.Ret) as h:
                return web.json_response({"metin": str(h), **self._ozet()} if getattr(h, "kod", 409) != 403 else {"metin": str(h)},
                                         status=getattr(h, "kod", 409), headers={"Cache-Control": "no-store"})
        return uc

    async def _sayfa(self, request):
        if self._rol(request) != SAHIP:
            raise web.HTTPFound("/")
        return web.FileResponse(HERE / "static" / "guncelleme.html", headers={
            "Cache-Control": "no-store", "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
            "manifest-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"})

    async def _takvim(self, request):
        """Sabit metinli hatırlatma; araçla ilgili bir şey açmaz. Zamanı telefon verir."""
        ne, t = request.query.get("ne"), request.query.get("t", "")
        if ne not in ("dolu", "bos") or not re.fullmatch(r"[1-9]\d{9}", t):
            raise web.HTTPBadRequest()
        return web.Response(text=koruma_pil.takvim(ne, int(t), request.query.get("dil")), content_type="text/calendar", charset="utf-8",
                            headers={"Content-Disposition": 'attachment; filename="zifyr-pil.ics"', "Cache-Control": "no-store"})

    # ---- koşullar ----
    def engeller(self):
        """Güncellemeye engel olanlar; boşsa kurulabilir."""
        p, b, c, out = self.p, self.p.battery, self.p.charge, []
        if abs(p.v) > 0.05 or abs(p.out_t) > 0.02 or (p.source and abs(p.inp["t"]) + abs(p.inp["s"]) > 0.02):
            out.append("Araç hareket ediyor. Durdur, sonra kur.")
        if not getattr(b, "takili", True):
            pass                                             # araçta pil ölçümü yok: arıza değil, engel de değil (güncelleme iki yuvalıdır)
        elif b.pct is None:
            out.append("Pil ölçülmüyor. Pil bilinmeden güncelleme yapılmaz.")
        elif b.pct < self.a["pil_en_az"] or b.state == "cutoff":
            out.append(f"Pil %{b.pct}. En az %{self.a['pil_en_az']} olunca kur.")
        if c and c["state"] == "fault":
            out.append("Şarj hatası var. Önce onu gider.")
        return out

    def _kartlar(self):
        z = self.p.zones
        return [] if z is None else [{"ad": {"F": "Ön kart", "M": "Ana kart", "R": "Arka kart"}[k], "surum": v["fw"] if v["online"] else None,
                                      "uyumsuz": bool(v["reject"])} for k, v in z.z.items() if k in getattr(z, "beklenen", z.z)]      # takılı olmayan kart "Yanıt yok" diye görünmesin

    def _kart_engel(self, b):
        """Paket daha yeni kart yazılımı istiyorsa ve bağlı kart eskiyse kurma: araç kurulumdan sonra kilitli kalırdı."""
        for k in self._kartlar():
            if k["surum"] and g.surum_no(k["surum"]) < g.surum_no(b["kart_en_az"]):
                return f"Bu sürüm {k['ad'].lower()} yazılımının en az {b['kart_en_az']} olmasını ister, takılı olan {k['surum']}. Önce kartı bilgisayardan güncelle."
        return None

    def _ozet(self):
        d = baslat.durum_oku(self.kok) if self.kok else None
        return {"destek": bool(self.kok), "anahtar": bool(self.kok) and (self.kok / "anahtar.pem").is_file(), "adres": bool(self.a["adres"]),
                "surum": (baslat.oku(HERE / "surum.json") or {}).get("surum"), "onceki": g.onceki(self.kok) if self.kok else None,
                "sonuc": d and d.get("sonuc"), "deneme": bool(self.deneme and "deneme" in self.k.kilitler), "is": self.is_, "engel": self.engeller(),
                "kartlar": self._kartlar(), "kartsiz": not self.app["cfg"]["donanim"]["kartlar"], "pilOlculmuyor": not getattr(self.p.battery, "takili", True), "sim": self.app["sim"]}

    async def _durum(self, request):
        return self._ozet()

    # ---- paket ----
    def _hazirlik(self):
        if not self.kok:
            raise Hata("Bu kurulum telefondan güncellenemez. Bilgisayardan ./install.sh --iki-surum çalıştır.")
        if not (self.kok / "anahtar.pem").is_file():
            raise Hata("Araçta imza anahtarı yok, güncelleme kapalı.")
        if self.deneme and "deneme" in self.k.kilitler:
            raise Hata("Yeni sürüm hâlâ sınanıyor. Bir dakika bekle.")
        if self.kilit.locked() or self.is_["adim"] in ("kuruluyor", "yeniden"):
            raise Hata("Başka bir güncelleme sürüyor.")

    @property
    def paket(self):
        return self.kok / "gelen.zfr"

    async def _al(self, parcalar, toplam):
        """Gelen baytları diske yazar, sonra imzayı ve özeti doğrular. Doğrulanmayan dosya silinir."""
        loop, gecici, n = asyncio.get_running_loop(), self.kok / "gelen.parca", 0
        self.is_ = {"adim": "aliniyor", "yuzde": 0}
        try:
            with open(gecici, "wb") as f:
                async for x in parcalar:
                    n += len(x)
                    if n > g.PAKET_EN + g.BILDIRIM_EN:
                        raise g.Ret("Dosya çok büyük.")
                    if abs(self.p.v) > 0.05:
                        raise g.Ret("Araç hareket etti, aktarma durdu. Araç dururken yeniden dene.")
                    await loop.run_in_executor(None, f.write, x)
                    if toplam:
                        self.is_["yuzde"] = min(99, 100 * n // toplam)
            b = await loop.run_in_executor(None, g.paket_oku, gecici, self.kok / "anahtar.pem")
            if g.surum_no(b["surum"]) <= g.surum_no(baslat.surum(self.kok / baslat.durum_oku(self.kok)["aktif"])):
                raise g.Ret(f"Bu dosya {b['surum']} sürümü. Araçtaki daha yeni ya da aynı.")
            if e := self._kart_engel(b):
                raise g.Ret(e)
            os.replace(gecici, self.paket)
            self.is_ = {"adim": "hazir", "surum": b["surum"], "not": b.get("not", "")[:600]}
        except BaseException:
            self.is_ = {"adim": "bos"}
            try:
                gecici.unlink()
            except OSError:
                pass
            raise

    async def _yukle(self, request):
        self._hazirlik()
        async with self.kilit:
            try:
                await self._al(request.content.iter_chunked(1 << 18), request.content_length)
            except (ConnectionError, asyncio.TimeoutError):
                raise Hata("Aktarma yarım kaldı. Araca yakın dur ve yeniden dene.") from None
            except OSError as exc:
                raise Hata(f"Dosya araca yazılamadı ({exc.strerror}).") from exc

    async def _bak(self, request):
        """Yalnız düğmeye basınca. Adres config.json'dan gelir, telefondan verilemez; yönlendirme de https kalmalı."""
        self._hazirlik()
        adres = self.a["adres"]
        if not re.match(r"https://[^\s]+$", adres):
            raise Hata("İnternet adresi ayarlı değil. Telefondan dosya seç.")
        loop = asyncio.get_running_loop()

        def ac():
            r = urllib.request.urlopen(urllib.request.Request(adres, headers={"User-Agent": "zifyr"}), timeout=15, context=ssl.create_default_context())
            if urlsplit(r.geturl()).scheme != "https":
                r.close()
                raise OSError("https değil")
            return r
        async with self.kilit:
            try:
                r = await loop.run_in_executor(None, ac)
                try:
                    async def oku():
                        while x := await loop.run_in_executor(None, r.read, 1 << 18):
                            yield x
                    await self._al(oku(), int(r.headers.get("Content-Length") or 0))
                finally:
                    r.close()
            except (OSError, ValueError):
                raise Hata("Araç internete ulaşamadı. Paketi telefonuna indirip dosyadan kur.") from None

    async def _vazgec(self, request):
        self._hazirlik()
        try:
            self.paket.unlink()
        except FileNotFoundError:
            pass
        self.is_ = {"adim": "bos"}

    async def _gecir(self, is_, f):
        """Ortak yol: koşullar, sürüş kilidi, iş, yeniden başlatma. Koşullar geçişten hemen önce bir daha sorulur."""
        self._hazirlik()
        if e := self.engeller():
            raise Hata(e[0])
        async with self.kilit:
            eski, self.is_ = self.is_, is_
            self.k.kilitler["guncelleme"] = "güncelleniyor"
            try:
                kart = self.p.zones is not None and self._kart_iyi()
                await asyncio.get_running_loop().run_in_executor(None, f, kart)
            except (g.Ret, OSError) as exc:
                self.k.kilitler.pop("guncelleme", None)
                self.is_ = eski
                raise exc if isinstance(exc, g.Ret) else Hata(f"Dosyalar yazılamadı ({exc.strerror}).") from exc
            self.is_ = {**is_, "adim": "yeniden"}
            asyncio.get_running_loop().call_later(1.0, self.yeniden)

    async def _kur(self, request):
        if self.is_["adim"] != "hazir":
            raise Hata("Önce bir paket seç.")
        await self._gecir({"adim": "kuruluyor", "surum": self.is_["surum"]}, lambda kart: (g.kur(self.kok, self.paket, kart), self.paket.unlink()))

    async def _don(self, request):
        await self._gecir({"adim": "kuruluyor", "surum": g.onceki(self.kok) if self.kok else None}, lambda kart: g.oncekine_don(self.kok, kart))

    @staticmethod
    def _yeniden():
        """Düzgün kapanış (gaz nötr, DRIVE_EN kapalı); systemd başlatıcıyı yeniden açar. Pi yeniden başlamaz."""
        log.warning("Yeni sürüme geçiliyor")
        os.kill(os.getpid(), signal.SIGTERM)

    # ---- yeni sürümün sınavı ----
    def _kart_iyi(self):
        """Araçta olması gereken kartların (ZoneLink.beklenen) hepsi yanıt veriyor ve uyumlu mu?"""
        z = self.p.zones
        if getattr(self.p, "surussuz", False):               # yalnız kamera: kart yok
            return True
        return z is not None and not z.error and all(z.z[k]["online"] and not z.z[k]["reject"] for k in z.beklenen)

    async def _sina(self, http):
        """Bir tur sınama. Dönüş: sorun ya da None."""
        n = self.k.sayac
        await asyncio.sleep(1.0)
        if self.k.sayac - n < 20:
            return "sürüş döngüsü yavaş ya da durmuş"
        try:
            async with http.get(f"{'https' if self.tls else 'http'}://127.0.0.1:{self.port}/", ssl=False) as r:
                if r.status != 200 or b"Zifyr" not in await r.read():
                    return "panel açılmıyor"
        except (OSError, asyncio.TimeoutError):
            return "panel açılmıyor"
        json.dumps(self.p.telemetry())
        if self.p.ariza:
            return "donanım açılmadı"
        if os.environ.get("ZIFYR_KART") and not self._kart_iyi():
            return "kartlarla konuşamıyor"
        return None

    async def _saglik(self, sn=baslat.SAGLIK_SN - 15, ust_uste=8):
        """Üst üste 8 iyi saniye geçerse onay; süre biterse son sorun başlatıcıya yazılır ve o geri döndürür."""
        son, iyi, sorun = time.monotonic() + sn, 0, "sınama bitmedi"
        async with ClientSession(timeout=ClientTimeout(total=3)) as http:
            while iyi < ust_uste and time.monotonic() < son:
                try:
                    sorun = await self._sina(http)
                except Exception as exc:
                    log.exception("sağlık sınaması")
                    sorun = f"iç hata ({type(exc).__name__})"
                    await asyncio.sleep(0.5)
                iyi = 0 if sorun else iyi + 1
        baslat.yaz(self.kok / baslat.SAGLIK, {"no": self.deneme, "tamam": iyi >= ust_uste, "neden": sorun})
        if iyi >= ust_uste:
            self.k.kilitler.pop("deneme", None)
            self.p.notice = ("Yeni sürüm çalışıyor", time.monotonic())
            log.warning("Yeni sürüm sınamayı geçti")


def kur(app, pilot, cfg, args):
    app["koruma"] = KorumaWeb(app, pilot, cfg, port=getattr(args, "port", 0), tls=bool(getattr(args, "cert", None) and getattr(args, "key", None)))
    return app["koruma"]
