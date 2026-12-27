# -*- coding: utf-8 -*-
"""Ölçümler: sürüş kaydı (olcum_kaydi.py), zemin tutuşu (zemin.py), pil karnesi (pil_saglik.py) ve titreşimin (mekanik.py) araca bağlandığı tek yer.

zifyr.py yalnız şunları çağırır: kur(...), Olcumler.adim(now, pilot), ozet(), kapat(). Hepsi yan iştir: hata sürüşü durdurmaz.
Adresler /olcumler/… altındadır ve yalnız araç sahibine açıktır (yetki.py: tabloda olmayan uç misafire kapalı)."""
import asyncio
import csv
import io
import logging
import math
import time

import olcum_kaydi as ok
import zemin as zm
from karakter import Saklama
from mekanik import Mekanik
from pil_saglik import PilSaglik

log = logging.getLogger("zifyr")


class Olcumler:
    def __init__(self, kayit, zemin, pil, secim=None, mekanik=None):
        self.kayit, self.zemin, self.pil, self.secim, self.mekanik = kayit, zemin, pil, secim, mekanik
        self._hata = set()
        self._guc = None
        if secim and isinstance(a := secim.oku().get("acik"), bool):
            kayit.acik = a

    def _dene(self, ad, f, *a):
        try:
            f(*a)
        except Exception:
            if ad not in self._hata:                         # 50 Hz: günlük dolmasın
                self._hata.add(ad)
                log.exception("Ölçümler: %s çalışmadı", ad)

    def adim(self, now, p):
        self._dene("kayıt", self._kayit_adim, now, p)
        self._dene("zemin", self.zemin.adim, now, p)
        if self.pil:
            self._dene("pil", self._pil_adim, now, p)
        if self.mekanik:
            self._dene("titreşim", self.mekanik.adim, now, p)

    def _kayit_adim(self, now, p):
        self.kayit.adim(now, p, tur=tur_no(p))

    def _pil_adim(self, now, p):
        g, self._guc = self._guc, p.power.state
        if g not in (None, "off") and self._guc == "off":
            self.pil.surus_bitti()
        self.pil.adim(now, p)

    def sec(self, acik):
        self.kayit.sec(acik)
        if self.secim:
            self.secim.yaz({"acik": acik})

    def ozet(self):
        return {"zemin": self.zemin.ozet(), "kayit": self.kayit.durum(), "titresim": bool(self.mekanik and self.mekanik.d["uyari"])}

    def kapat(self):
        for ad, f in (("kayıt", self.kayit.kapat), ("pil", self.pil.kapat if self.pil else lambda: None),
                      ("titreşim", self.mekanik.kapat if self.mekanik else lambda: None)):
            self._dene(ad, f)


def tur_no(p):
    """Tur sayacı açık ve tur başlamışsa süren turun numarası (1'den), değilse None."""
    s = p.isaret.tur if p.isaret else None
    return len(s.turlar) + 1 if s and s.acik and s.bas is not None else None


CSV_AD = {"t": "saniye", "v": "hiz_mps", "yol": "yol_m", "donme": "donme_dps", "ax": "ivme_ileri_mps2", "ay": "ivme_yan_mps2", "volt": "gerilim_v",
          "akim": "akim_a", "x": "iz_x_m", "y": "iz_y_m", "gor": "gorulen"}


def tablo(yol):
    """Kaydın Excel / Numbers'ta açılan hâli (; ayraç, virgüllü ondalık)."""
    b, s = ok.oku(yol)
    m = io.StringIO()
    w = csv.writer(m, delimiter=";")
    w.writerow([CSV_AD.get(a, a) for a in b["alan"]])
    for q in s:
        w.writerow(["" if x is None else x if isinstance(x, str) else str(x).replace(".", ",") for x in q])
    return ("\ufeff" + m.getvalue()).encode()


def kur(app, pilot, cfg, sim, olcer, yuzde, kaydet):
    """olcer: zifyr.SurusOlcer, yuzde: zifyr.cell_percent, kaydet(ad, değer): araç profiline yazar."""
    from aiohttp import web
    kl = ok.klasor(sim)
    kok = kl.parent
    saat = lambda: s.simdi() if (s := getattr(getattr(pilot.bakim, "kullanim", None), "saat", None)) else None      # noqa: E731  (telefonla düzeltilen saat)
    o = pilot.olcumler = Olcumler(
        ok.OlcumKaydi(ok.ayarla(cfg), kl, cfg.get("arac", ""), duvar=lambda: saat() or time.time()),
        zm.Zemin(cfg, olcer, None if sim else kaydet, str(kok / "zemin.json"), sim, duvar=lambda: saat() or time.time()),
        PilSaglik(kok, yuzde, cfg["battery_cells"], cfg["battery_mah"], saat) if pilot.oz["pil_sagligi"]["acik"] else None,
        Saklama(str(kok / "olcum_kaydi.json")),
        Mekanik(kok, math.pi * cfg["esp32"]["wheel_d_m"], 43 / 13 if cfg.get("arac", "zifyr") == "zifyr" else None, pilot.yardim.h.ts, saat)
        if pilot.oz["titresim_izi"]["acik"] else None)
    if o.mekanik:
        pilot.yardim.titresim = o.mekanik.kuyruk

    async def is_(f, *a):
        try:
            return await asyncio.get_running_loop().run_in_executor(None, f, *a)
        except (OSError, ValueError) as exc:
            log.warning("Ölçümler: %s", exc)
            raise web.HTTPServiceUnavailable(text="Kayıt okunamadı")

    def yanit(d):
        return web.json_response(d, headers={"Cache-Control": "no-store"})

    async def kayit_yaniti(**ek):
        l = await is_(o.kayit.y.liste)
        return yanit({**o.kayit.durum(), "kayitlar": l, "boy": sum(x["boy"] for x in l), "kota": o.kayit.c["kota_mb"] * 1e6, **ek})

    async def oku(req):
        ne = req.match_info["ne"]
        if ne == "kayit":
            return await kayit_yaniti()
        if ne == "zemin" and pilot.oz["zemin_olcumu"]["acik"]:
            return yanit(o.zemin.liste(req.query.get("tur"), pilot, time.monotonic()))
        if ne == "pil" and o.pil:
            return yanit(o.pil.karne())
        if ne == "titresim" and o.mekanik:
            return yanit(o.mekanik.karne())
        raise web.HTTPNotFound(text="Bu araçta yok")

    async def yaz(req):
        # Başka bir sitenin formu bu başlığı ekleyemez (kara_kutu_bag.py ile aynı kural)
        if req.headers.get("X-Zifyr") != "1":
            raise web.HTTPForbidden(text="İzin yok")
        ne, emir = req.match_info["ne"], req.match_info["emir"]
        try:
            d = await req.json() if req.can_read_body else {}
        except ValueError:
            d = None
        if not isinstance(d, dict):
            raise web.HTTPBadRequest(text="İstek anlaşılmadı")
        if ne == "kayit" and emir == "ayar" and isinstance(d.get("acik"), bool):
            o.sec(d["acik"])
            return await kayit_yaniti()
        if ne == "kayit" and emir == "sil" and (d.get("hepsi") is True or isinstance(d.get("id"), str)):
            n = await is_(o.kayit.y.sil, None if d.get("hepsi") is True else d["id"])
            return await kayit_yaniti(silinen=n)
        if ne == "zemin" and pilot.oz["zemin_olcumu"]["acik"]:
            z, tur, now, hata = o.zemin, d.get("tur"), time.monotonic(), None
            tur = tur if isinstance(tur, str) else "fren"
            if emir == "basla":
                hata = z.basla(tur, d.get("onay"), pilot, now)
            elif emir == "iptal":
                z.iptal(pilot)
            elif emir == "sil":
                z.sil()
            elif emir == "geri":
                z.geri_al()
            elif emir == "araca-yaz":
                hata = await is_(z.araca_yaz)
            else:
                raise web.HTTPBadRequest(text="İstek anlaşılmadı")
            return yanit({**z.liste(tur, pilot, now), "hata": hata})
        if ne == "pil" and o.pil and emir in ("yeni", "sec", "sil"):
            hata = o.pil.yeni() if emir == "yeni" else getattr(o.pil, emir)(d.get("no"))
            return yanit({**o.pil.karne(), "hata": hata})
        if ne == "titresim" and o.mekanik and emir in ("kontrol", "yeni"):
            (o.mekanik.kontrol if emir == "kontrol" else o.mekanik.yeni_iz)()
            return yanit({**o.mekanik.karne(), "hata": None})
        raise web.HTTPBadRequest(text="İstek anlaşılmadı")

    async def indir(req):
        ad = req.match_info["id"]
        yol = o.kayit.y.yol(ad)
        if not yol:
            raise web.HTTPNotFound(text="Kayıt bulunamadı")
        ham = req.query.get("bicim") == "ham"
        v = await is_(yol.read_bytes if ham else lambda: tablo(yol))
        return web.Response(body=v, content_type="application/gzip" if ham else "text/csv",
                            headers={"Content-Disposition": f'attachment; filename="zifyr-{ad}.{"jsonl.gz" if ham else "csv"}"', "Cache-Control": "no-store"})

    app.router.add_get("/olcumler/kayit/{id}/indir", indir)
    app.router.add_get("/olcumler/{ne:kayit|zemin|pil|titresim}", oku)
    app.router.add_post("/olcumler/{ne:kayit|zemin|pil|titresim}/{emir}", yaz)
    return o
