# -*- coding: utf-8 -*-
"""Çocuk modu: düşük hız, yumuşak gaz, süre sınırı ve sade ekran (cocuk-ve-ortak-surus.md).

  * Sınır araçtadır ve mod açıkken aracı kim sürerse sürsün geçerlidir (telefon, oyun kolu, kendi giden kipler). Yalnız kısar:
    asistandan ve duruşlardan sonra, son çıkışta uygulanır; fren hiç kısılmaz.
  * Çocuğa verilen telefon, mod bitene kadar sahip sayılmaz: isteği "gölge" bir misafir oturumuyla karşılanır. Misafirin bütün kuralları
    (yetki.py izin tablosu, yalnız kendi STOP'unu kaldırma, sahibin geri alması) kendiliğinden geçerli olur.
  * Çıkmak, süre eklemek PIN ister. PIN unutulursa araçtaki düğmeyle açılan eşleştirme kodu sıfırlar.
  * Mod ve kalan süre araçta saklanır: aracı kapatıp açmak çocuk modundan çıkarmaz. Kayıt okunamazsa mod süresi dolmuş olarak açılır.
  * PIN tektir: sürüş PIN'i (surus_pin.py) aynı kaydı, aynı deneme sayacını ve aynı sıfırlama yolunu kullanır."""
import asyncio
import hashlib
import hmac
import logging
import os
import secrets
import time

import yerler
from kalici import Kalici
from yetki import MISAFIR, SAHIP, Hata, Oturum

log = logging.getLogger("zifyr")

HIZ = (0.10, 0.15, 0.22)                 # güç payı (0…1). Aracın gerçekte kalktığı en düşük pay ölçülmedi: ilki yetmeyebilir
GAZ_SN = {"yumusak": 1.0, "cok": 2.0}    # sıfırdan tavana çıkış süresi
DAKIKA = (5, 10, 20)
HAK, BEKLE_SN = 5, (60, 120, 300, 900)   # her 5 yanlış PIN'de bekleme uzar
KOLAY = {"1234", "4321", "0123", "2580", *(str(i) * 4 for i in range(10))}
METIN = "çocuk sürüşünün süresi doldu"
UC = frozenset({("GET", "/api/cocuk"), ("POST", "/api/cocuk/bitir"), ("POST", "/api/cocuk/uzat"), ("POST", "/api/cocuk/sifirla")})      # çocuğun telefonuna da açık: hepsi PIN ya da kod ister


def pin_ozet(pin, tuz):
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(tuz), 200_000).hex()


def pin_oku(x):
    return x if isinstance(x, str) and len(x) == 4 and all(c in "0123456789" for c in x) else None


def denetle(d):
    p, m = d["pin"], d["mod"]
    if p is not None:
        bytes.fromhex(p["tuz"]), bytes.fromhex(p["ozet"])
    if m is not None and not (m["hiz"] in range(len(HIZ)) and m["gaz"] in GAZ_SN and isinstance(m["kalan"], int) and (m["telefon"] is None or isinstance(m["telefon"], str))):
        raise ValueError("geçersiz mod")
    surus = d.get("surus")                                    # sürüş PIN'i (surus_pin.py): boşta kalma süresi (dk) ya da None
    if surus is not None and (type(surus) is not int or not 0 < surus <= 60 or p is None):
        raise ValueError("geçersiz sürüş PIN'i ayarı")
    return {"pin": p, "mod": m, "yanlis": int(d["yanlis"]), "surus": surus}


class Cocuk:
    def __init__(self, pilot, yetki, saat=time.monotonic):
        self.p, self.y, self.saat = pilot, yetki, saat
        self.pin, self.yanlis, self.kilit = None, 0, 0.0
        self.mod, self.bitis, self.golge = None, 0.0, None   # mod: {hiz, gaz, telefon, kalan}
        self.dosya, self._r, self._t, self._yazilan = None, 0.0, None, None
        self.surus, self.dogru = None, lambda: None          # sürüş PIN'i açık mı (surus_pin.py) ve doğru PIN girilince çağrılan
        self.doldu, self.acik = False, None                  # acik: girişsiz benzetimin sahip kimliği
        self._tak()

    # ---- kayıt ----
    def dosya_ac(self, dizin):
        self.dosya = Kalici(dizin, "cocuk", denetle)
        v = self.dosya.veri
        if self.dosya.durum == "bozuk":                      # mod açık mıydı bilinmiyor: kapalı say demek çocuğun telefonunu sahip yapabilirdi
            log.error("Çocuk modu kaydı okunamadı: süresi dolmuş olarak açıldı, araçtaki düğmeyle sıfırla")
            v = {"pin": None, "yanlis": 0, "mod": {"hiz": 0, "gaz": "cok", "telefon": None, "kalan": 0}}
        if v:
            self.pin, self.yanlis, self.surus = v["pin"], v["yanlis"], v.get("surus")
            if self.yanlis >= HAK:
                self._bekle()
            if v["mod"]:
                self._ac(v["mod"])

    def kaydet(self):
        if self.mod:
            self.mod["kalan"] = self._yazilan = max(0, (self.kalan() - 1) // 60 * 60)        # aşağı yuvarlanır: kapatıp açmak süre kazandırmaz
        if self.dosya:
            self.dosya.yaz({"pin": self.pin, "mod": self.mod, "yanlis": self.yanlis, "surus": self.surus})

    def diske(self):
        """Yazma bitene kadar bekler (iş parçacığında çağrılır)."""
        if self.dosya:
            self.dosya.bosalt()
            for y in self.dosya.yuva:
                try:
                    os.chmod(y, 0o600)
                except OSError:
                    pass

    # ---- PIN ----
    def kilit_sn(self):
        return max(0, int(self.kilit - self.saat() + 0.99))

    def _bekle(self):
        self.kilit = self.saat() + BEKLE_SN[min(len(BEKLE_SN), self.yanlis // HAK) - 1]

    def _hazir(self):
        if self.kilit_sn():
            raise Hata("cok", f"Çok fazla yanlış PIN girildi. {self.kilit_sn()} saniye bekle.", 429)

    async def pin_sor(self, pin):
        """Doğruysa döner, yanlışsa Hata. Deneme, özet hesaplanmadan önce sayılır: aynı anda gelen istekler hakkı aşamaz."""
        if self.pin is None:
            raise Hata("pin_yok", "Önce bir PIN belirle.", 409)
        self._hazir()
        kayit = self.pin
        self.yanlis += 1
        if self.yanlis % HAK == 0:
            self._bekle()
        self.kaydet()
        oz = await asyncio.get_running_loop().run_in_executor(None, pin_ozet, pin_oku(pin) or "", kayit["tuz"])
        if self.pin is not kayit or not hmac.compare_digest(oz, kayit["ozet"]):
            if self.kilit_sn():
                self._hazir()
            raise Hata("pin", f"PIN yanlış. {HAK - self.yanlis % HAK} deneme hakkın kaldı.", 403)
        self.yanlis, self.kilit = 0, 0.0
        self.dogru()
        self.kaydet()

    async def pin_yaz(self, yeni, eski=None):
        if self.mod:
            raise Hata("acik", "Çocuk modu açıkken PIN değişmez.", 409)
        if not pin_oku(yeni):
            raise Hata("bicim", "PIN 4 rakamdan oluşur.", 400)
        if yeni in KOLAY:
            raise Hata("kolay", "Bu PIN kolay tahmin edilir. Başka bir PIN seç.", 400)
        if self.pin is not None:
            await self.pin_sor(eski)
        tuz = secrets.token_hex(16)
        oz = await asyncio.get_running_loop().run_in_executor(None, pin_ozet, yeni, tuz)
        self.pin = {"tuz": tuz, "ozet": oz}
        self.kaydet()

    # ---- mod ----
    def kalan(self):
        return max(0, int(self.bitis - self.saat() + 0.99)) if self.mod else 0

    def _ac(self, mod):
        self.mod, self.bitis, self.doldu, self._r = mod, self.saat() + mod["kalan"], False, 0.0
        self.golge = None
        if mod["telefon"]:
            self._golge_ac()
        if not self.p.assist and self.p.oz["otomatik_fren"]["acik"]:
            self.p.toggle("assist")

    def _golge_ac(self):
        self.golge = Oturum(MISAFIR, self.y.arac, ad="Çocuk", tavan=HIZ[self.mod["hiz"]], sinir_ad="Çocuk", kamera=False)
        self.y.oturumlar["cocuk"] = self.golge               # anahtar özeti değil: çerezle ulaşılamaz, ama "tek misafir" sayılır

    def basla(self, hiz, gaz, dakika, telefon):
        """telefon: çocuğa verilen eşleşmiş telefonun kimliği; None: çocuk kendi telefonundan misafir olarak sürecek."""
        if self.mod:
            raise Hata("acik", "Çocuk modu zaten açık.", 409)
        if type(hiz) is not int or hiz not in range(len(HIZ)) or not isinstance(gaz, str) or gaz not in GAZ_SN or type(dakika) is not int or dakika not in DAKIKA:
            raise Hata("istek", "Hız, gaz ve süre seç.", 400)
        if telefon and self.y.misafir():
            raise Hata("dolu", "Araçta zaten bir misafir var. Önce onu çıkar.", 409)
        self.y.birak(neden="çocuk modu açıldı")
        self._ac({"hiz": hiz, "gaz": gaz, "telefon": telefon, "kalan": dakika * 60})
        self.kaydet()
        log.warning("Çocuk modu açıldı: güç %%%d, %d dakika", round(100 * HIZ[hiz]), dakika)

    def uzat(self, dakika):
        if not self.mod:
            raise Hata("yok", "Çocuk modu açık değil.", 409)
        if type(dakika) is not int or dakika not in DAKIKA:
            raise Hata("istek", "Hız, gaz ve süre seç.", 400)
        if self.golge and self.golge.bitti:                  # başka telefondan çıkarılmıştı: süre eklemek geri alır
            if self.y.misafir():
                raise Hata("dolu", "Araçta zaten bir misafir var. Önce onu çıkar.", 409)
            self._golge_ac()
        self.bitis = max(self.bitis, self.saat()) + dakika * 60
        self.doldu, self._r = False, 0.0
        self._engel(False)
        self.p.birak = True                                  # basılı kalmış gaz süre eklenince aracı yürütmesin
        self.kaydet()

    def bitir(self):
        self.y.birak(neden="çocuk modu kapandı")
        g, self.golge = self.golge, None
        self.mod, self.doldu = None, False
        if g:
            self.y.bitir(g, "cocuk")
        self._engel(False)
        self.p.birak = True
        self.kaydet()

    def sifirla(self):
        """Araçtaki düğmeyle açılan kod doğrulandı."""
        self.pin, self.yanlis, self.kilit, self.surus = None, 0, 0.0, None
        self.bitir()

    def _engel(self, on):
        k = self.p.koruma
        if k and on:
            k.kilitler["cocuk"] = METIN
        elif k:
            k.kilitler.pop("cocuk", None)

    def kim(self, o):
        """Çocuğa verilen telefonun çerezi sahibindir: mod açıkken yerine gölge misafir geçer (kapanmış olsa bile)."""
        return self.golge if self.golge and o is not None and o.rol == SAHIP and o.kimlik == self.mod["telefon"] else o

    def adim(self):
        """Her sürüş turunda (Pilot.yardim.adim üstünden)."""
        if not self.mod:
            return
        g, tel = self.golge, self.mod["telefon"]
        if g and not g.bitti and tel != self.acik and not any(o.kimlik == tel for o in self.y.sahipler()):
            self.y.bitir(g, "cikarildi")                     # telefon başka bir telefondan silindi
        k = self.kalan()
        if k <= 0 and not self.doldu:
            self.doldu = True
            if not self.y.birak(neden=METIN) and self.p.source:
                self.p.release(METIN, yumusak=True)
            self.p.yumusak = time.monotonic() + 4.0          # sahip ya da kol sürüyorsa da yumuşak duruş
            self.kaydet()
        self._engel(self.doldu)
        if not self.doldu and (k - 1) // 60 * 60 != self._yazilan:
            self.kaydet()

    # ---- sürüş çıkışı ----
    def gaz(self, out, p):
        now, once = self.saat(), self._t
        self._t = now
        if not self.mod or (out < 0 and p.esc_fwd and p.v > 0.05):       # ileri giderken eksi çıkış frendir
            self._r = 0.0
            return out
        tavan = 0.0 if self.doldu else HIZ[self.mod["hiz"]]
        if out * self._r < 0:
            self._r = 0.0
        ust = min(tavan, abs(self._r) + tavan * min(0.1, now - (once or now)) / GAZ_SN[self.mod["gaz"]])
        out = max(-ust, min(ust, out))
        self._r = out
        return out

    def _tak(self):
        yr = self.p.yardim
        gaz, adim = yr.gaz, yr.adim
        yr.gaz = lambda out, p: self.gaz(gaz(out, p), p)

        def a(now, dt, p):
            adim(now, dt, p)
            self.adim()
        yr.adim = a

    def ozet(self):
        return self.mod and {"kalan": self.kalan(), "doldu": self.doldu, "telefon": bool(self.golge)}


def kur(app, pilot, cfg):
    """build_app'ten, Kapi'dan sonra. Sürüş kartı olmayan araçta hiçbir şey eklemez."""
    if not pilot.oz["misafir"]["acik"]:
        return None
    kapi = app["kapi"]
    c = app["cocuk"] = kapi.cocuk = Cocuk(pilot, kapi.y)
    c.acik = kapi.acik and kapi.acik.kimlik
    c.dosya_ac(yerler.yol(cfg["kumanda"]["dizin"]))
    oku = pilot.telemetry
    pilot.telemetry = lambda: {**oku(), "cocuk": c.ozet()}

    def durum(request):
        o = request["oturum"]
        return kapi._tamam(pinVar=c.pin is not None, bekle=c.kilit_sn(), mod=c.ozet(), hizlar=[kapi._kmh(h) for h in HIZ], dakikalar=DAKIKA,
                           kmh=kapi._kmh(HIZ[c.mod["hiz"]]) if c.mod else None, cocuk=o is c.golge and o is not None,
                           misafir=kapi.y.misafir() is not None and not c.golge, kilitli=pilot.locked, acik=pilot.power.drive_ok,
                           suruyor=bool(c.mod and pilot.source and abs(pilot.v) > 0.05))

    async def yazildi(request):
        await asyncio.get_running_loop().run_in_executor(None, c.diske)
        return durum(request)

    async def oku_(request):
        return durum(request)

    async def pin(request):
        d = await kapi._json(request)
        await c.pin_yaz(d.get("pin"), d.get("eski"))
        return await yazildi(request)

    async def basla(request):
        d, o = await kapi._json(request), request["oturum"]
        await c.pin_sor(d.get("pin"))
        if d.get("yer") not in ("bu", "misafir"):
            raise Hata("istek", "Çocuğun hangi telefondan süreceğini seç.", 400)
        c.basla(d.get("hiz"), d.get("gaz"), d.get("dakika"), o.kimlik if d["yer"] == "bu" else None)
        if d["yer"] == "bu":
            if kapi.ortak and kapi.ortak.kim is o:
                kapi.ortak.bitir()
            kapi.kopar(o)                                    # açık sürüş ekranı ve kamera sahip yetkisiyle kalmasın
        return await yazildi(request)

    async def uzat(request):
        d = await kapi._json(request)
        await c.pin_sor(d.get("pin"))
        c.uzat(d.get("dakika"))
        return await yazildi(request)

    async def bitir(request):
        d = await kapi._json(request)
        await c.pin_sor(d.get("pin"))
        c.bitir()
        return await yazildi(request)

    async def sifirla(request):
        d = await kapi._json(request)
        kapi._istek_oku()
        kapi.y.kod_dogrula(d.get("kod", ""), request.remote or "?")
        c.sifirla()
        return await yazildi(request)

    async def sayfa(request):
        return kapi._sayfa("cocuk-ayar.html")

    app.router.add_get("/cocuk", sayfa)
    app.router.add_get("/api/cocuk", oku_)
    for yol, f in {"pin": pin, "basla": basla, "uzat": uzat, "bitir": bitir, "sifirla": sifirla}.items():
        app.router.add_post("/api/cocuk/" + yol, f)

    async def kapat(app):
        if c.mod:
            c.kaydet()
        if c.dosya:
            c.dosya.kapat()
    app.on_cleanup.append(kapat)
    return c
