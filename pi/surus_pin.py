# -*- coding: utf-8 -*-
"""PIN ile sürüş: sahibin telefonu açık kalsa bile araç, 4 haneli PIN girilmeden yürümez (../surus-pini.md).

  * PIN, deneme sayacı, uzayan bekleme ve sıfırlama çocuk modununkidir (cocuk.py). Burada yalnız "şu an PIN gerekiyor mu" sorusu durur.
  * Gaz tek yerden kesilir (koruma.kilitler → Pilot.engel_nedeni): telefon, oyun kolu, misafir, yarış, program ve kendi giden kipler aynı kapıdan
    geçer. START da açılmaz. STOP, fren, ışıklar ve kamera PIN istemez.
  * PIN girilince araç açılır (telefon değil). Araç kapanınca, yeniden başlayınca ya da seçilen süre boşta kalınca yeniden sorulur.
    Hareket hâlinde hiç kilitlenmez.
  * Çocuk modu açıkken sorulmaz: mod zaten PIN'le açılmıştır, kendi hız ve süre sınırı vardır, çocuğun ekranından sürüş PIN'i girilemez."""
import asyncio
import logging
import time

from yetki import Hata

log = logging.getLogger("zifyr")

DAKIKA = (5, 15, 30)
NEDEN = "sürüş PIN’i bekleniyor"
UYARI = "Önce sürüş PIN’ini yaz"


class SurusPin:
    def __init__(self, pilot, yetki, cocuk, saat=time.monotonic):
        self.p, self.y, self.c, self.saat = pilot, yetki, cocuk, saat
        self.girildi = False                                 # yalnız bellekte: yeniden başlayan araç PIN'i yeniden sorar
        self.son, self._guc, self._kapandi = 0.0, True, False
        self._tak()

    def gerek(self):
        return self.c.surus is not None and self.c.mod is None and not self.girildi

    def dogru(self):
        """Doğru PIN girildi (nerede girilirse girilsin: hepsi aynı PIN)."""
        if self.gerek():
            self.p.birak = True                              # basılı duran gaz aracı yürütmesin
        self.girildi, self.son, self._kapandi = True, self.saat(), False
        self._isle()

    def duruyor(self):
        return abs(self.p.v) <= 0.05 and abs(self.p.out_t) <= 0.02

    def kilitle(self):
        if self.c.surus is None:
            raise Hata("kapali", "Sürüş PIN’i kapalı.", 409)
        if not self.duruyor():
            raise Hata("hareket", "Önce aracı durdur.", 409)
        self.girildi = False
        self._isle()

    def ayarla(self, dk):
        """dk: boşta kalma süresi ya da None (kapalı). PIN'i çağıran doğrular."""
        if dk is not None and (type(dk) is not int or dk not in DAKIKA):
            raise Hata("istek", "Süreyi seç.", 400)
        self.c.surus = dk
        self.c.kaydet()
        self._isle()
        log.warning("Sürüş PIN'i %s", "kapandı" if dk is None else f"açık: {dk} dakika boşta kalınca sorulur")

    def _isle(self):
        k = self.p.koruma.kilitler
        if self.gerek():
            k["surus_pin"] = NEDEN
        else:
            k.pop("surus_pin", None)

    def adim(self):
        """Her sürüş turunda (Pilot.yardim.adim üstünden)."""
        now, p = self.saat(), self.p
        guc = p.power.drive_ok
        if self._guc and not guc:
            self._kapandi = True                             # araç kapatıldı; hâlâ gidiyorsa önce dursun
        self._guc = guc
        if not self.duruyor() or p.source and abs(p.inp["t"]) + abs(p.inp["s"]) > 0.02 and not p.engel:
            self.son = now
        elif self.girildi and self.c.surus is not None and (self._kapandi or now - self.son >= self.c.surus * 60):
            self.girildi = self._kapandi = False
            log.info("Sürüş PIN'i yeniden sorulacak")
        self._isle()

    def _tak(self):
        p, y, yr = self.p, self.y, self.p.yardim
        adim, kilit, basla, geri_ver = yr.adim, p.set_lock, y.basla, y.geri_ver

        def a(now, dt, p):
            adim(now, dt, p)
            self.adim()

        def set_lock(on):
            if not on and p.locked and self.gerek():         # oyun kolu, araçtaki düğme ya da eski panel
                p.notice = (UYARI, time.monotonic())
                return p.apply()
            return kilit(on)

        def ver(sahip):
            if self.gerek():
                raise Hata("surus_pin", "Önce sürüş PIN’ini yaz: araç ekranında START’a bas.", 409)
            return geri_ver(sahip)
        yr.adim, p.set_lock, y.geri_ver = a, set_lock, ver
        y.basla = lambda kim: False if self.gerek() else basla(kim)
        self.c.dogru = self.dogru

    def ozet(self):
        return None if self.c.surus is None else {"gerek": self.gerek(), "bekle": self.c.kilit_sn()}


def kur(app, pilot):
    """build_app'ten, cocuk.kur'dan sonra. Sürüş kartı olmayan araçta hiçbir şey eklemez."""
    c = app.get("cocuk")
    if c is None:
        return None
    kapi = app["kapi"]
    s = app["surus_pin"] = pilot.surus_pin = SurusPin(pilot, kapi.y, c)
    s._isle()                                                # ilk turdan önce de kilitli
    oku = pilot.telemetry
    pilot.telemetry = lambda: {**oku(), "surusPin": s.ozet()}

    def durum():
        return kapi._tamam(acik=c.surus is not None, dk=c.surus, sureler=DAKIKA, gerek=s.gerek(), pinVar=c.pin is not None, bekle=c.kilit_sn(), cocuk=c.mod is not None)

    async def yazildi():
        await asyncio.get_running_loop().run_in_executor(None, c.diske)
        return durum()

    async def oku_(request):
        return durum()

    async def ac(request):
        d = await kapi._json(request)
        await c.pin_sor(d.get("pin"))
        return await yazildi()

    async def ayar(request):
        d = await kapi._json(request)
        if "dk" not in d:
            raise Hata("istek", "Süreyi seç.", 400)
        await c.pin_sor(d.get("pin"))
        s.ayarla(d["dk"])
        return await yazildi()

    async def kilitle(request):
        await kapi._json(request)
        s.kilitle()
        return durum()

    async def sayfa(request):
        return kapi._sayfa("surus-pin.html")

    app.router.add_get("/surus-pin", sayfa)
    app.router.add_get("/api/surus-pin", oku_)
    for yol, f in {"ac": ac, "ayar": ayar, "kilitle": kilitle}.items():
        app.router.add_post("/api/surus-pin/" + yol, f)
    return s
