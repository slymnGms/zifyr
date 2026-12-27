# -*- coding: utf-8 -*-
"""Telefondan sürücü tanıma: bağlanan telefon ya da kol kendi profilini seçer (../kumanda-ve-ekran.md).

  * Telefon, eşleşirken aldığı kimlikle tanınır (yetki.Oturum.kimlik). Tarama, kamera ya da yeni bir anahtar yoktur.
  * Öğrenme: telefonda seçilen, eklenen ya da kaydedilen profil o telefonun olur. Telefon silinip yeniden eşleşirse yeni bir telefondur.
  * Yetki vermez: yalnız profil.ALANLAR'daki tercihler değişir, izinlere (yetki.py) hiç dokunulmaz.
  * Ne zaman: bağlanınca (direksiyon başka telefonda değilse) ve direksiyonu alırken, ilk komuttan önce. Araç hareketliyken,
    misafir varken ve çocuk modunda hiçbir şey değişmez.
  * Bir telefonun eşlemesi başka telefona gönderilmez."""
import asyncio
import hashlib
import logging
import re
import weakref

from kalici import Kalici
from profil import Hata
from yetki import SAHIP

log = logging.getLogger("zifyr")

OGREN = ("profil_sec", "profil_ekle", "profil_kaydet")
BENZETIM = "benzetim"                                        # --yetkisiz: tek ortak oturum (misafir.py)
EN_COK_KOL = 8


def denetle(v):
    """Kayıt dosyası. Bozuk tek satır atılır, gerisi kalır."""
    def pid(x):
        return isinstance(x, str) and re.fullmatch(r"[0-9a-f]{8}", x) is not None
    t = {k: {"p": x["p"], "acik": x["acik"]} for k, x in v["telefon"].items()
         if isinstance(x, dict) and pid(x.get("p")) and isinstance(x.get("acik"), bool)}
    return {"telefon": t, "kol": {k: x for k, x in v["kol"].items() if re.fullmatch(r"[0-9a-f]{16}", k) and pid(x)}}


def kol_kimlik(dev):
    """Kolun seri adresi (yoksa adı) açık yazılmaz, özeti durur."""
    return hashlib.sha256((getattr(dev, "uniq", "") or getattr(dev, "name", "")).encode("utf-8", "replace")).hexdigest()[:16]


class Tanima:
    def __init__(self, pilot, kapi, cocuk=None, dizin=None):
        self.p, self.kapi, self.y, self.c, self.km = pilot, kapi, kapi.y, cocuk, pilot.kumanda
        self.telefon, self.kollar = {}, {}
        self.dosya = Kalici(dizin, "tanima", denetle) if dizin else None
        if self.dosya and self.dosya.veri:
            self.telefon, self.kollar = self.dosya.veri["telefon"], self.dosya.veri["kol"]
        self._kol = None                                     # bağlı kol: (kimlik, ad)
        self._ogrenen, self._gorulen, self._isler = None, weakref.WeakSet(), set()
        self._tak()

    def kaydet(self):
        var = {o.kimlik for o in self.y.sahipler()} | {BENZETIM}
        self.telefon = {k: x for k, x in self.telefon.items() if k in var}
        if self.dosya:
            self.dosya.yaz({"telefon": self.telefon, "kol": self.kollar})

    # ---- seçim ----
    def _profil(self, kimlik):
        return next((p for p in self.km.profil.liste if p["id"] == kimlik), None)

    def _uygun(self):
        return (self.km.hareketsiz() and self.p.source in (None, "ws", "pad") and self.y.misafir() is None
                and (self.c is None or self.c.mod is None) and not self.p.yok("surucu_tanima"))

    def _sec(self, kimlik, kol=False):
        """Dönüş: ekrana yazılacak haber ya da None (değişen bir şey yok)."""
        p = self._profil(kimlik)
        if p is None or self.km.profil.aktif == p["id"] or not self._uygun():
            return None
        self.km.uygula(p["ayar"])
        self.km.profil.aktif = p["id"]
        self.km.profil.kaydet()
        log.info("Sürücü tanındı, profil: %s", p["ad"])
        return f"Oyun kolu tanındı. Profil: {p['ad']}" if kol else f"Telefonun tanındı. Profil: {p['ad']}"

    def telefon_sec(self, o):
        x = self.telefon.get(o.kimlik) if o.rol == SAHIP else None
        return self._sec(x["p"]) if x and x["acik"] else None

    def kol_sec(self):
        return self._sec(self.kollar.get(self._kol[0]), kol=True) if self._kol else None

    def baglandi(self, o):
        """Yeni sürüş ekranı. Direksiyon başka bir ekrandaysa o sürücünün ayarına dokunulmaz."""
        s = self.y.surucu
        return self.telefon_sec(o) if (s is None or s.oturum is o) and self.p.source != "pad" else None

    # ---- istekler ----
    def istek(self, ne, d, o):
        if ne == "tani":
            x = self.telefon.get(o.kimlik)
            if not isinstance(d.get("on"), bool):
                raise ValueError
            if x is None or self._profil(x["p"]) is None:
                raise Hata("Önce bu telefonda bir profil seç")
            x["acik"] = d["on"]
        else:
            if not self.p.kol or self._kol is None:
                raise Hata("Oyun kolu bağlı değil")
            self.kollar.pop(self._kol[0], None)
            if d.get("id") is not None:
                self.kollar[self._kol[0]] = self.km.profil.bul(d["id"])["id"]
                self.kollar = dict(list(self.kollar.items())[-EN_COK_KOL:])
        self.kaydet()

    def ozet(self, o):
        """Yalnız soran telefonun kendi eşlemesi ve bağlı kol."""
        x = self.telefon.get(o.kimlik)
        kol = {"ad": self._kol[1], "profil": self.kollar.get(self._kol[0])} if self.p.kol and self._kol else None
        return {"type": "tani", "profil": x["p"] if x and self._profil(x["p"]) else None, "acik": bool(x and x["acik"]), "kol": kol}

    def _oturum(self, ws):
        o = next((b.oturum for b in self.kapi.baglar if b.ws is ws), None)
        return o if o is not None and o.rol == SAHIP else None

    async def _haber(self, ws=None, haber=None, durum=False):
        """Her sahip ekranına kendi özeti; haber yalnız ws'e (None: hepsine)."""
        for w in list(self.km._istemciler or ()):
            o = self._oturum(w)
            if o is None:
                continue
            try:
                if durum and w is not ws:
                    await w.send_json({"type": "kumanda", "durum": self.km.durum()})
                await w.send_json({**self.ozet(o), **({"haber": haber} if haber and ws in (None, w) else {})})
            except (ConnectionResetError, RuntimeError):
                pass

    def _yolla(self, *a, **k):
        """Sürüş yolundan: beklemez."""
        is_ = asyncio.ensure_future(self._haber(*a, **k))
        self._isler.add(is_)
        is_.add_done_callback(self._isler.discard)

    # ---- bağlantı yerleri ----
    def _tak(self):
        km, y, p = self.km, self.y, self.p
        mesaj, profil, kol, kapat, sur, komut = km.mesaj, km._profil, km.kol, km.kapat, y.sur, p.command

        def profil_(ne, d):
            o, self._ogrenen = self._ogrenen, None
            r = profil(ne, d)
            if o is not None and ne in OGREN:
                eski = self.telefon.get(o.kimlik)
                self.telefon[o.kimlik] = {"p": km.profil.aktif, "acik": eski["acik"] if eski else True}
                self.kaydet()
            return r

        async def mesaj_(d, ws):
            ne, o = d.get("ne"), self._oturum(ws)
            if o is None or ne == "yakala":
                return await mesaj(d, ws)
            haber = None
            if ne in ("tani", "tani_kol"):
                try:
                    self.istek(ne, d, o)
                    y_ = {"tamam": True}
                except Hata as exc:
                    y_ = {"tamam": False, "metin": str(exc)}
                except (ValueError, TypeError, KeyError):
                    y_ = {"tamam": False, "metin": "Ayar kabul edilmedi"}
                await ws.send_json({"type": "kumanda", "ne": ne, **y_, "durum": km.durum()})
            else:
                if ne == "oku" and ws not in self._gorulen:  # ekranın ilk isteği: yanıt yeni profille gider
                    self._gorulen.add(ws)
                    haber = self.baglandi(o)
                self._ogrenen = o if ne in OGREN else None   # mesaj ilk beklemesinden önce _profil'i çağırır
                await mesaj(d, ws)
            await self._haber(ws, haber, durum=haber is not None)

        def sur_(bag, t, s, boost=False):
            if y.surucu is not bag and bag.oturum.rol == SAHIP and abs(t) + abs(s) > 0.02 and y.gecerli(bag.oturum) and y._bos():
                haber = self.telefon_sec(bag.oturum)
                if haber:
                    self._yolla(bag.ws, haber, durum=True)
            return sur(bag, t, s, boost)

        def komut_(kaynak, t, s, *a, **k):
            if kaynak == "pad" and p.source != "pad" and abs(t) + abs(s) > 0.02 and self._kol:
                haber = self.kol_sec()
                if haber:
                    self._yolla(None, haber, durum=True)
            return komut(kaynak, t, s, *a, **k)

        def kol_(dev, e):
            self._kol = (kol_kimlik(dev), str(getattr(dev, "name", "") or "Oyun kolu")[:40])
            haber = self.kol_sec() if y.surucu is None else None
            self._yolla(None, haber, durum=haber is not None)
            return kol(dev, e)

        def kapat_():
            kapat()
            if self.dosya:
                self.dosya.kapat()
        km._profil, km.mesaj, km.kol, km.kapat, y.sur, p.command = profil_, mesaj_, kol_, kapat_, sur_, komut_


def kur(app, pilot, dizin):
    app["tanima"] = Tanima(pilot, app["kapi"], app.get("cocuk"), dizin)
    return app["tanima"]
