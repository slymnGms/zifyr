# -*- coding: utf-8 -*-
"""Güvenlik olay günlüğü: kim ne zaman eşleşti, sürdü, STOP'a bastı, ayar değiştirdi, yanlış kod girdi. Belge: ../teshis.md § 4.

Kurallar:
  * Parola, PIN, eşleştirme kodu, davet anahtarı ve çerez hiçbir zaman yazılmaz: kaydın alanları sabittir (ne, kim, adres, sayı, süre).
  * Kullanım kaydı kişisel veridir: 30 günden eskisi silinir, en çok 300 satır tutulur, yalnız sahibine açıktır.
  * Yalnız izler. HTTP olayları kapıdan sonraki ara katmandan, sürüş ve STOP pilot döngüsünden okunur; hata olursa istek ve sürüş etkilenmez."""
import contextlib
import logging
import re

from kalici import Kalici
from yetki import MISAFIR, SAHIP

log = logging.getLogger("zifyr")
EN_COK, GUN, BIRLES_S, SURUS_ARA_S = 300, 30, 60.0, 60.0
NE = frozenset({"eslesti", "yanlis_kod", "davet", "yanlis_davet", "misafir", "misafir_bitti", "telefon_cikti", "surdu", "stop", "start", "ayar",
                "guncelleme", "yanlis_pin", "pin", "cocuk", "silindi"})
SIRADAN = frozenset({"yanlis_kod", "yanlis_davet", "yanlis_pin", "stop", "start", "surdu"})      # yer kalmayınca önce bunlar düşer: deneme yağmuru eşleşmeyi silemesin
KOL, KIMSIZ, SAHIBI = "Araçtaki düğme ya da oyun kolu", "Giriş yapmamış telefon", "Araç sahibi"
# Başarılı isteğin olayı
UC = [(re.compile(d), ne) for d, ne in (
    (r"/api/esles", "eslesti"), (r"/api/davet", "davet"), (r"/api/davet/kullan|/api/ortak/kullan|/api/yaris/giris", "misafir"),
    (r"/api/misafir/bitir", "misafir_bitti"), (r"/api/telefon/cikar|/api/cikis", "telefon_cikti"), (r"/api/cocuk/(pin|sifirla)", "pin"),
    (r"/api/cocuk/basla", "cocuk"), (r"/api/surus-pin/ayar|/api/bakim/ayar/(uygula|geri-al)|/olcumler/zemin/araca-yaz", "ayar"), (r"/api/guncelleme/(kur|geri|don).*", "guncelleme"))]
YANLIS = {"yanlis": "yanlis_kod", "gecersiz": "yanlis_davet", "pin": "yanlis_pin"}      # yetki.Hata.ad → olay
KAPALI = ((re.compile(r"/api/esles|/api/cocuk/sifirla"), "yanlis_kod"), (re.compile(r"/api/(cocuk|surus-pin)/.*"), "yanlis_pin"),
          (re.compile(r"/api/davet/kullan|/api/ortak/kullan|/api/yaris/giris"), "yanlis_davet"))      # deneme hakkı bitince gelen "cok" / "kapali"


def ad(o):
    """Oturumun ekrandaki adı; anahtar ya da kimlik değil."""
    if o is None:
        return KIMSIZ
    if o.rol == "ogrenci":                                   # sınıf modunda takma ad da diske yazılmaz
        return "Öğrenci"
    return o.ad or (SAHIBI if o.rol == SAHIP else "Misafir" if o.rol == MISAFIR else "Mürettebat" if o.rol == "murettebat" else "Yardımcı")


def _denetle(v):
    return [{"no": int(x["no"]), "ne": x["ne"], "saat": None if x["saat"] is None else float(x["saat"]), "kim": str(x["kim"])[:40],
             "adres": None if x["adres"] is None else str(x["adres"])[:45], "n": int(x["n"]), "sn": None if x["sn"] is None else float(x["sn"])}
            for x in v["olaylar"] if x["ne"] in NE]


class Gunluk:
    def __init__(self, dizin, saat=lambda: None):
        self.saat = saat
        self.kayit = Kalici(dizin, "guvenlik", _denetle)
        self.olaylar = self.kayit.veri or []
        self.no = max([x["no"] for x in self.olaylar] + [0])
        self.now = 0.0
        self._son = {}                                       # (ne, kim, adres) → (monotonik an, satır)
        self._kilit = None
        self._surus = None                                   # {"kim", "bas", "son", "sn"}

    def ekle(self, ne, kim, adres=None, sn=None, gecen=0.0):
        """Aynı olay bir dakika içinde yinelenirse aynı satırda sayılır. gecen: olay kaç saniye önce başladı."""
        if ne not in NE:
            raise ValueError(ne)
        k = (ne, kim, adres)
        t, satir = self._son.get(k, (-1e9, None))
        if satir is not None and self.now - t < BIRLES_S and ne != "surdu" and satir in self.olaylar:
            satir["n"] += 1
            satir["saat"] = self.saat()
        else:
            self.no += 1
            satir = {"no": self.no, "ne": ne, "saat": None if (t := self.saat()) is None else t - gecen, "kim": str(kim)[:40], "adres": None if adres is None else str(adres)[:45], "n": 1,
                     "sn": None if sn is None else round(sn)}
            self.olaylar.append(satir)
        self._son = {a: b for a, b in self._son.items() if self.now - b[0] < BIRLES_S}
        self._son[k] = (self.now, satir)
        self._buda()
        self._yaz()

    def _buda(self):
        t = self.saat()
        if t is not None:
            self.olaylar = [x for x in self.olaylar if x["saat"] is None or t - x["saat"] < GUN * 86400]
        while len(self.olaylar) > EN_COK:
            i = next((i for i, x in enumerate(self.olaylar[:-1]) if x["ne"] in SIRADAN), 0)
            del self.olaylar[i]

    def _yaz(self):
        self.kayit.yaz({"olaylar": self.olaylar})

    def sil(self, kim):
        self.olaylar, self._son = [], {}
        self.ekle("silindi", kim)

    # ---- pilot döngüsü ----
    def adim(self, now, p):
        self.now = now
        y, once, self._kilit = p.yetki, self._kilit, p.locked
        if once is not None and once != p.locked:
            alan = "son_dur" if p.locked else "son_basla"
            kim, t = getattr(y, alan, None) or (None, -1e9)
            yetkiden = y is not None and y.saat() - t < 1.0
            self.ekle("stop" if p.locked else "start", ad(kim) if yetkiden else KOL)
        self._surus_izle(now, p, y)

    def _surus_izle(self, now, p, y):
        kim = ad(y.surucu.oturum) if y and y.surucu else KOL if p.source == "pad" else None
        s = self._surus
        gidiyor = kim is not None and abs(p.v) > 0.05
        if s and (now - s["son"] > SURUS_ARA_S or gidiyor and kim != s["kim"]):
            self._surus = None
            self.ekle("surdu", s["kim"], sn=s["son"] - s["bas"], gecen=now - s["bas"])
            s = None
        if gidiyor:
            if s is None:
                s = self._surus = {"kim": kim, "bas": now}
            s["son"] = now

    def kapat(self):
        if self._surus:
            s, self._surus = self._surus, None
            self.ekle("surdu", s["kim"], sn=s["son"] - s["bas"], gecen=self.now - s["bas"])
        self.kayit.kapat()

    # ---- HTTP ----
    def istek(self, yol, yontem, oturum, adres, durum, hata=None, cihaz=None):
        """Biten istek. hata: yetki.Hata.ad ya da None. Gövde hiç okunmaz: içinde kod ya da PIN olabilir."""
        if yontem != "POST":
            return
        kim = ad(oturum)
        if hata is not None:
            ne = YANLIS.get(hata) or (hata in ("cok", "kapali") and next((n for r, n in KAPALI if r.fullmatch(yol)), None))
            if ne:
                self.ekle(ne, cihaz or kim if oturum is None else kim, adres)
            return
        if not 200 <= durum < 300:
            return
        ne = next((n for r, n in UC if r.fullmatch(yol)), None)
        if ne:
            yeni = ne in ("eslesti", "misafir")
            self.ekle(ne, cihaz or KIMSIZ if yeni else kim, adres if yeni else None)

    def katman(self, cihaz_adi):
        """aiohttp ara katmanı; kapıdan sonra eklenir (request["oturum"] hazırdır)."""
        from aiohttp import web

        @web.middleware
        async def gunluk(request, handler):
            def yaz(durum, hata=None):
                with contextlib.suppress(Exception):
                    self.istek(request.path, request.method, oturum, request.remote, durum, hata, cihaz_adi(request.headers.get("User-Agent", "")))
            oturum = request.get("oturum")
            try:
                yanit = await handler(request)
            except Exception as h:
                if isinstance(getattr(h, "ad", None), str):
                    yaz(getattr(h, "kod", 403), h.ad)
                raise
            yaz(yanit.status)
            return yanit
        return gunluk

    def ozet(self):
        self._buda()
        return {"olaylar": self.olaylar[::-1], "gun": GUN, "bozuk": self.kayit.durum == "bozuk", "hata": bool(self.kayit.hata)}
