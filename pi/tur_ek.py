# -*- coding: utf-8 -*-
"""Zifyr tur araçları: bölümler, kalkış ışığı ve işaret avını IsaretMerkezi'ne ve Pilot'a bağlar (../tur-araclari.md).

Hiçbiri gaza, frene ya da direksiyona dokunmaz: yalnız ölçer, ışık bandının önünü boyar ve ekrana yazar. Kendi hatası sürüşü durdurmaz."""
import asyncio
import functools
import json
import logging
import threading
from pathlib import Path

import av
import bolum
import kalici
import kalkis
import tur_kiyas
import yerler

log = logging.getLogger("zifyr")


def korumali(f):
    """Sürüş döngüsünden çağrılanlar: hata bir kez yazılır, sürüş sürer."""
    @functools.wraps(f)
    def g(self, *a, **k):
        try:
            return f(self, *a, **k)
        except Exception:
            if f.__name__ not in self._hata:
                self._hata.add(f.__name__)
                log.exception("tur araçları: %s", f.__name__)
            return a[0] if f.__name__ == "isik" else None
    return g


class TurEk:
    def __init__(self, merkez, ayar, cfg_tur):
        self.m, self.p, self._hata = merkez, merkez.p, set()
        self.kilit = threading.RLock()                       # tanıma iş parçacığı ile sürüş döngüsü
        self.bolum = bolum.Bolumler(merkez.tur, ayar["isaretler"], cfg_tur.get("bolum_sayisi", 3))
        self.kalkis = kalkis.Kalkis(yolla=self._yay)
        self.av = av.Av(kayit=kalici.Kalici(Path(yerler.yol("~/.config/zifyr")), "isaret-avi"))
        self.ekranlar, self._isler = None, set()

    # ---- ekranlara hemen giden ileti ----
    def _yay(self, d):
        try:
            dongu = asyncio.get_running_loop()
        except RuntimeError:
            return                                           # sunucusuz sınama
        g = dongu.create_task(self._gonder(json.dumps({"type": "kalkis", **d})))
        self._isler.add(g)
        g.add_done_callback(self._isler.discard)

    async def _gonder(self, m):
        for ws in list(self.ekranlar or ()):
            try:
                await asyncio.wait_for(ws.send_str(m), 0.5)
            except (ConnectionResetError, RuntimeError, asyncio.TimeoutError):
                pass                                         # ayrılan ekranı ws_handler siler

    # ---- sürüş döngüsü ----
    def _surucu_degil(self):
        """Aracı şu an sürücü dışında biri mi sürüyor (takip, çizgi, hız sabitleme)?"""
        if self.m.aktif:
            return f"{self.m.aktif.ad} açık"
        return "Hız sabitleme açık" if self.p.konfor.sabit.acik else None

    def _isik_mesgul(self):
        p = self.p
        return bool(p.yardim.dortlu.neden) or p.battery.state in ("low", "cutoff") or p._shown in ("brake", "stop")

    def kalkis_engeli(self, now, acarken=False):
        p = self.p
        e = p.engel_nedeni(now)
        if e:
            return ("İ" if e[0] == "i" else e[0].upper()) + e[1:]
        if n := self._surucu_degil():
            return n
        if p.yardim.dortlu.neden:
            return "Önce dörtlüyü söndür"
        if self.av.acik:
            return "Önce işaret avını bitir"
        if acarken:
            if abs(p.v) > 0.05:
                return "Araç hareket ediyor"
            if abs(p.inp["t"]) > 0.02:
                return "Önce gazı bırak"
        return None

    def av_engeli(self, now):
        p = self.p
        if n := self.m.tanici.neden(now):
            if self.m.tanici.kamera is None or self.m.tanici.hata or "hazırlanıyor" not in n:
                return n
        if p.locked:
            return "Araç kilitli"
        if n := self._surucu_degil():
            return n
        if self.m.tur.acik:
            return "Önce tur oturumunu bitir"
        if self.kalkis.acik:
            return "Kalkış ışığı sürüyor"
        if p.oz["otomatik_fren"]["acik"] and not p.assist:
            return "Önce sürüş asistanını aç"                # sürücü ekrana bakarken çevreyi kaçırabilir
        return None

    @korumali
    def adim(self, now):
        p = self.p
        with self.kilit:
            self.bolum.yol(now, p.v, p.speed_src != "model")
            self.av.adim(now, self._surucu_degil())
        if self.kalkis.acik:
            self.kalkis.adim(now, abs(p.v) if p.speed_src != "model" else None, self.kalkis_engeli(now))

    @korumali
    def komut(self, now, kaynak, t):
        """Pilot.command: sürücünün gaz komutu araca ulaştı."""
        if self.kalkis.acik and kaynak in ("ws", "pad"):
            if n := self.kalkis_engeli(now):                 # STOP ile gaz aynı anda geldiyse ölçüm değil iptal
                return self.kalkis.iptal(n)
            k = self.p.koruma
            self.kalkis.gaz(now, t, kaynak, k.bag.gecikme if k else None)

    @korumali
    def kare(self, t, bul, simdi):
        with self.kilit:
            self.bolum.kare(t, bul, simdi)
            self.av.kare(t, bul)

    @korumali
    def isik(self, out, show, p, now):
        """LightShow.frame'den sonra, koruma ve nöbetten önce: onların ışığı bunun üstüne yazılır."""
        if self.kalkis.durum != "isik":
            return out
        u = show.user
        engel = p["locked"] or p.get("dortlu") or self._isik_mesgul() or not u["power"] or not u["zones"]["v"]["on"]
        yeni = self.kalkis.isik(out, show.px, now, engel, u["bright"], p.get("sinyal", 0))
        if yeni is not out:
            show._levels(yeni)                               # ekrandaki çizim de aynı ışığı göstersin
        return yeni

    # ---- telefondan ----
    def mesaj(self, istek, d, now):
        """Dönüş: yalnız o telefona yanıt ya da None."""
        ret = lambda n: {"type": "isaretYanit", "tamam": False, "yazi": n}      # noqa: E731
        with self.kilit:
            if istek == "kalkisBasla":
                if n := self.kalkis_engeli(now, True):
                    return ret(n)
                if self.kalkis.acik:
                    return None
                self.kalkis.baslat(now)
            elif istek == "kalkisGaz":                       # gazın 20 Hz'lik komuttan önce gelen haberi: yalnız ölçer, gaz vermez
                self.komut(now, "ws", 1.0)
            elif istek == "kalkisBirak":
                self.kalkis.iptal()
            elif istek == "avAyar":
                self.av.ayarla(d.get("adet"), d.get("karisik"), d.get("ipucu"))
            elif istek == "avBasla":
                if n := self.av_engeli(now):
                    return ret(n)
                if not self.av.acik:
                    self.av.baslat(now)
            elif istek == "avBirak":
                self.av.kapat()
            elif istek == "bolumAyar":
                if not self.bolum.ayarla(d.get("yontem"), d.get("sayi")):
                    return ret("Önce tur oturumunu bitir")
        return None

    def birak(self):
        """Tur oturumu açılıyor: av ile kalkış ışığı biter."""
        with self.kilit:
            self.av.birak("Tur oturumu açıldı")
            self.kalkis.iptal("Tur oturumu açıldı")

    def telemetri(self, now):
        with self.kilit:
            p = self.p
            a, k = self.av.ozet(now), self.kalkis.ozet(now)
            if not self.kalkis.acik:
                k["engel"] = self.kalkis_engeli(now, True)
            if not self.av.acik:
                a["engel"] = self.av_engeli(now)
            seridi = "serit" in p.cfg["donanim"]["isik"]
            k["bant"] = seridi and p.show.user["power"] and p.show.user["zones"]["v"]["on"] and not self._isik_mesgul()
            return {"bolum": self.bolum.ozet(), "kalkis": k, "av": a}

    def close(self):
        self.av.kayit.kapat(1.0)


def kur(app, pilot):
    """Sunucu açılırken: ekran listesi ve karşılaştırma adresleri."""
    ek = pilot.isaret.ek
    ek.ekranlar = app["clients"]
    tur_kiyas.web_kur(app, tur_kiyas.Depo(pilot.isaret.tur.klasor), pilot)
