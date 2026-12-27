# -*- coding: utf-8 -*-
"""Erişilebilir sürüş ve sesli komutun araca bağlandığı tek yer (../erisim.md): yavaş tepki desteği, anahtarla ve baş hareketiyle sürüş,
sesli komut, serbest cümle, hazır rutinler. zifyr.py yalnız kur()'u ve websocket iletisini bilir.

Yalnız sahibin telefonu girer (yetki.py: tabloda olmayan ileti misafire kapalıdır). Sürüş kipleri isaret_kip'in kipidir: aynı engeller,
aynı nabız. Buradan kilit açılmaz, araç başlatılmaz, sınır yükselmez."""
import logging
import math
import time

import komut
import rutin
import yerler
from anahtar import EN_UZUN, YON, Anahtar, Bas
from kalici import Kalici
from kip_ortak import DUSME_YOK
from tepki import KADEME, Tepki

log = logging.getLogger("zifyr")
ONAY_S = 15.0                                                # serbest cümleden çıkan öneri bu kadar geçerli
IZLE_S = 3.0                                                 # ekran bu kadar susarsa kapanmış sayılır; kenar onayı da düşer


def denetle(v):
    k, u = v.get("tepki"), v.get("enUzun")
    return {"tepki": k if type(k) is int and 0 <= k < len(KADEME) else 0, "enUzun": u if type(u) is int and u in EN_UZUN else EN_UZUN[1], "rutin": rutin.denetle(v.get("rutin"))}


class Erisim:
    def __init__(self, pilot, cfg, merkez, dizin=None, saat=None):
        self.p, self.m, self.saat = pilot, merkez, saat or time.monotonic
        self.kayit = Kalici(dizin, "erisim", denetle) if dizin else None
        self.v = denetle((self.kayit and self.kayit.veri) or {})
        self.tepki = Tepki(pilot, self.v["tepki"])
        self.rutin = rutin.Rutinler(pilot, self.v["rutin"])
        self.v["rutin"] = self.rutin.v
        self.kipler = {"anahtar": Anahtar(cfg, self), "bas": Bas(cfg, self)}
        merkez.kipler.update(self.kipler)
        self._sure()
        self.izleyen, self.izle_t, self.izle_ne = None, -1e9, None
        self.bos = self.kenar = None                         # anahtarı bırakık görülen telefon; kenar uyarısını onaylayan telefon
        self.oneri, self.no = None, 0                        # (no, telefon, komutlar, an)
        self.dur = lambda kim: pilot.set_lock(True)          # kur() yetki kuralıyla değiştirir
        adim = pilot.yardim.adim

        def a(now, dt, p):
            adim(now, dt, p)
            self.adim()
        pilot.yardim.adim = a

    def _sure(self):
        for K in self.kipler.values():
            K.en_uzun = self.v["enUzun"]

    def _sakla(self):
        self.v["tepki"] = self.tepki.kademe
        if self.kayit:
            self.kayit.yaz(self.v)

    def bakiyor(self, now, kim=None):
        return now - self.izle_t < IZLE_S and (kim is None or kim == self.izleyen)

    def adim(self):
        if not self.bakiyor(self.saat()):
            self.kenar = self.bos = None
        try:
            r = self.rutin.adim()
        except Exception:                                    # rutin sürüşü durdurmasın
            log.exception("rutin hata verdi")
            return
        if r:
            log.warning("Rutin: %s", rutin.RUTIN[r[0]]["ad"])
            self.p.notice = (rutin.ozetle(r[1]), time.monotonic())

    # ---- sürüş ----
    def _bas(self, ad, d, kim, now, yanit):
        K, m, p = self.kipler[ad], self.m, self.p
        if self.bos != kim:
            return yanit("Önce anahtarı bırak")
        self.bos = None                                      # her basış bir bırakış ister, reddedilse de
        if K.acik:
            return yanit("Başka ekrandan sürülüyor")
        if ad == "anahtar":
            if not isinstance(d.get("yon"), str) or d["yon"] not in YON:
                return yanit("Yön seçilmedi")
            K.sec(d["yon"])
        if n := m.engeller(now, K):
            return yanit(n[0])
        if not p.dusme.acik and self.kenar != kim:
            return {**yanit(DUSME_YOK), "onay": True}
        K.ac(now)
        m.sahip, m.nabiz_t = kim, now
        p.command(K.kaynak, 0.0, 0.0, False)                 # sürüş hemen alınır: boşta duran ekranın sıfırları kipi kapatmasın
        m._yazan = K
        log.info("%s", K.ad)
        return yanit()

    def _ornek(self, d, now):
        a = d.get("a")
        ok = isinstance(a, (int, float)) and not isinstance(a, bool) and math.isfinite(a)
        self.kipler["bas"].ornek(now, max(-90.0, min(90.0, float(a))) if ok else None)

    # ---- komut ----
    def _yap(self, ad):
        if ad == "rutin_aksam":
            return self._rutin("aksam")
        return komut.uygula(self.p, ad)

    def _rutin(self, ad):
        r = self.rutin.calistir(ad)
        return bool(r) and all(ok for _, ok, _ in r), rutin.ozetle(r)

    def _komut(self, d, kim, now, yanit):
        self.oneri = None
        ne, x = komut.coz(d.get("metin"))
        if ne == "dur":
            self.dur(kim)
            return {**yanit(), "yazi": "Araç durduruldu", "komut": "dur"}
        if ne == "ret":
            return yanit(x)
        if ne == "tam":
            ok, yazi = self._yap(x)
            return {**yanit(), "tamam": ok, "yazi": yazi, "komut": x}
        if n := self.p.yok("erisim", {"is": "serbest"}):
            return yanit(n)
        self.no += 1
        self.oneri = (self.no, kim, x, now)
        return {**yanit(), "no": self.no, "oneri": [{"id": k, "ad": komut.KOMUT[k][0]} for k in x]}

    # ---- telefondan ----
    def mesaj(self, d, kim):
        """{"type": "erisim", "is": …}. Dönüş: yalnız o telefona yanıt ya da None."""
        now, istek = self.saat(), d.get("is")
        yanit = lambda n=None: {"type": "erisimYanit", "is": istek, "tamam": n is None, "yazi": n}      # noqa: E731
        if istek == "izle":                                  # saniyede bir: ekran açık. basili: anahtar şu an basılı mı
            if self.izleyen != kim:
                self.kenar = self.bos = None
            self.izleyen, self.izle_t, self.izle_ne = kim, now, d.get("ne") if d.get("ne") in ("anahtar", "bas") else None
            if d.get("basili") is False and not (self.m.sahip == kim and self.m.aktif in self.kipler.values()):
                self.bos = kim
        elif istek == "kenarOnay":
            if self.bakiyor(now, kim):
                self.kenar = kim
        elif istek == "yuz":                                 # yüz ekranda: sürmeden önce de ortada mı görülsün
            if self.bakiyor(now, kim):
                self._ornek(d, now)
        elif istek in ("anahtarBas", "basBas"):
            if self.bakiyor(now, kim):
                return self._bas(istek[:-3], d, kim, now, yanit)
            return yanit("Sürüş ekranı kapalı")
        elif istek == "tut":
            K = self.m.aktif
            if kim == self.m.sahip and K in self.kipler.values():
                self.m.nabiz_t = K.nabiz_t = now
                if K is self.kipler["bas"]:
                    self._ornek(d, now)
        elif istek == "birak":                               # her telefon durdurabilir
            K = self.m.aktif
            if K in self.kipler.values():
                K.kapat("Bıraktın" if kim == self.m.sahip else "Telefondan durduruldu", hemen=True)
            if self.bakiyor(now, kim):
                self.bos = kim
        elif istek == "tepki":
            if (n := self.tepki.sec(d.get("kademe"))) is None:
                self._sakla()
            return yanit(n)
        elif istek == "enUzun":
            if type(d.get("sn")) is not int or d["sn"] not in EN_UZUN:
                return yanit("Ayar kabul edilmedi")
            self.v["enUzun"] = d["sn"]
            self._sure()
            self._sakla()
            return yanit()
        elif istek == "komut":
            return self._komut(d, kim, now, yanit)
        elif istek == "onay":
            o, self.oneri = self.oneri, None
            if not o or o[:2] != (d.get("no"), kim) or d.get("komut") not in o[2] or now - o[3] > ONAY_S:
                return yanit("Önerinin süresi doldu, yeniden söyle")
            ok, yazi = self._yap(d["komut"])
            return {**yanit(), "tamam": ok, "yazi": yazi, "komut": d["komut"]}
        elif istek == "vazgec":
            self.oneri = None
        elif istek == "rutin":
            if not isinstance(d.get("ad"), str) or d["ad"] not in rutin.RUTIN:
                return yanit("Ayar kabul edilmedi")
            ok, yazi = self._rutin(d["ad"])
            return {**yanit(), "tamam": ok, "yazi": yazi}
        elif istek in ("rutinAyar", "rutinProfil"):
            n = self.rutin.ayarla(d.get("ad"), d.get("adim"), d.get("acik")) if istek == "rutinAyar" and isinstance(d.get("ad"), str) else \
                self.rutin.profil(d.get("id")) if istek == "rutinProfil" else "Ayar kabul edilmedi"
            if n is None:
                self._sakla()
            return {**yanit(n), **self.durum()}
        elif istek == "oku":
            return {**yanit(), **self.durum()}
        return None

    def durum(self):
        """Ekranın bir kez aldığı tablolar ve seçimler."""
        ad = {**{k: v[0] for k, v in komut.KOMUT.items()}, "profil": "Sürücü profilini seç"}
        return {"kademeler": list(KADEME), "uzunlar": list(EN_UZUN), "yonler": list(YON), "komutlar": komut.liste(self.p),
                "rutinler": [{"id": k, "ad": r["ad"], "kendi": r["tetik"] is not None, "adim": [{"id": a, "ad": ad[a], "acik": a in self.v["rutin"][k]["adim"]} for a in r["adim"]]}
                             for k, r in rutin.RUTIN.items()],
                "profil": self.v["rutin"]["aksam"]["profil"], "profiller": [{"id": x["id"], "ad": x["ad"]} for x in self.p.kumanda.profil.liste]}

    def ozet(self):
        now, o = self.saat(), {"tepki": self.tepki.kademe, "enUzun": self.v["enUzun"], "kenarOnay": self.p.dusme.acik or self.kenar is not None}
        for ad, K in self.kipler.items():
            if ad == "anahtar" and not K.acik:
                K.sec("ileri")                               # engel sorusu ileri içindir; geri basınca yeniden sorulur
            o[ad] = K.ozet(now, self.m.engeller(now, K)[:3] if not K.acik and self.bakiyor(now) and self.izle_ne == ad else [])
        return o


def kur(app, pilot, cfg):
    """build_app'ten, isaret ve ışık merkezinden sonra."""
    from aiohttp import web
    from bakim_web import BASLIK, HERE, sahip_mi
    e = pilot.erisim = Erisim(pilot, cfg, pilot.isaret, yerler.yol(cfg["kumanda"]["dizin"]))
    kapi = app["kapi"]

    async def sayfa(request):                                # her şey /ws'ten gelir; bu yalnız ekran
        ad, kod = ("erisim.html", 200) if sahip_mi(request) else ("bakim-kapali.html", 403)
        return web.FileResponse(HERE / "static" / ad, status=kod, headers=BASLIK)
    app.router.add_get("/erisim", sayfa)
    e.dur = lambda kim: kapi.y.dur(next((b.oturum for b in kapi.baglar if id(b.ws) == kim), None))      # STOP: ekrandaki düğmeyle aynı yol
    oku = pilot.telemetry
    pilot.telemetry = lambda: {**oku(), "erisim": e.ozet()}

    async def kapat(app):
        if e.kayit:
            e.kayit.kapat()
    app.on_cleanup.append(kapat)
    return e
