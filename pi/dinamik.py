# -*- coding: utf-8 -*-
"""Sürüş dinamiği (../surus-dinamigi.md): viraj sınırı ve arkadaşlarının araca bağlandığı tek yer. zifyr.py yalnız kur() çağırır.

Her parça ayrı modüldedir ve şu yüzü taşır: ad, oz (ozellik.py anahtarı), ayar (saklanan sözlük), ayarla(d) → None ya da ret metni,
isteğe bağlı gaz(out, p, now, dt), adim(p, now, dt), emir(ne, d), ozet(now), detay(now), kapat().
Kurallar: parçalar gazı yalnız kısar ya da ileri giden aracı hafifçe frenler; direksiyona en çok ± savrulma.TAVAN eklenir; asistan, STOP, kilit ve korumalar olduğu gibi üsttedir.
Bir parça hata verirse yalnız o parça kapanır, sürüş sürer. Adresler (/dinamik…) yalnız sahibe açıktır (yetki.py: tabloda olmayan uç)."""
import logging
import math
import time

import birakma
import butce
import denge
import gcember
import kalkis_kipi
import kayma_kontrol
import kayma_puan
import kendi_karakter
import kit_davranis
import metre_enerji
import sarsinti
import savrulma
import slalom
import viraj
from kalici import Kalici
from olcumler import tur_no
from yetki import SAHIP

log = logging.getLogger("zifyr")
DUR = "Önce dur ve kumandayı bırak, sonra yeniden dene"
PARCALAR = (denge.Denge, butce.Butce, viraj.Viraj, kit_davranis.KitDavranis, kendi_karakter.KendiKarakter, kalkis_kipi.Kalkis, savrulma.Savrulma,
           kayma_kontrol.KaymaKontrol, birakma.Birakma, slalom.Slalom, metre_enerji.MetreEnerji, sarsinti.Sarsinti, gcember.GCember, kayma_puan.KaymaPuani)
# gaz bu sırayla geçer; fren ekleyen birakma hep sonda


def expo(x, e):
    return (1 - e) * x + e * x ** 3


class Dinamik:
    expo, DUR = staticmethod(expo), DUR

    def __init__(self, pilot, dizin=None, saat=time.monotonic, duvar=lambda: None, app=None):
        self.p, self.saat, self.duvar, self.app, self.dizin = pilot, saat, duvar, {} if app is None else app, dizin
        self.parca = {q.ad: q for q in (S(self) for S in PARCALAR) if pilot.oz[q.oz]["acik"] and not (q.ad in ("viraj", "savrulma", "kaymapuani", "kayma") and pilot.cfg["drive"] != "car")}
        self.bozuk, self._gaz_t, self._adim_t, self._dir_t = set(), None, None, None
        self.kayit = Kalici(dizin, "dinamik", self._denetle) if dizin else None
        if self.kayit and self.kayit.veri:
            for ad, a in self.kayit.veri.items():
                if hasattr(self.parca.get(ad), "ayarla") and (n := self.parca[ad].ayarla(a)):
                    log.warning("Sürüş dinamiği: kayıtlı %s ayarı kullanılmadı (%s)", ad, n)
        self._tak()

    @staticmethod
    def _denetle(v):
        if not isinstance(v, dict) or not all(isinstance(x, dict) for x in v.values()):
            raise ValueError("dinamik")
        return v

    # ---- parçaların sorduğu ortak bilgiler ----
    def guvenilir(self):
        """Hız ölçülüyor mu? Kopan teker sensöründe (duyu_kaybi.py) ve gazdan kestirilen hızda hayır."""
        return self.p.speed_src in ("wheel", "sim") and not self.p.kayip.kopuk

    def konuk(self):
        """Aracı sahibi dışında biri mi sürüyor? Yarış sürücüsü misafir oturumu alır ama konuk sayılmaz: sınırı yarış koyar."""
        c = self.app.get("cocuk")
        if c and c.mod:
            return True
        b = getattr(self.p.yetki, "surucu", None)
        return bool(b and b.oturum.rol != SAHIP and not b.oturum.yaris)

    def firm(self):
        return self.p.pa.a["firm_mps2"]                      # karakter.py seçili zeminin güvenli değerini buraya yazar

    def tutunma(self):
        """Son zemin ölçümünde lastik kaydıysa bulunan sınırın alt ucu (m/sn²); kaymadıysa sınır bilinmez: None."""
        o = self.p.olcumler
        for x in reversed(o.zemin.gecmis if o else ()):
            if x["tur"] == "fren":
                return max(0.5, x["deger"] - (x.get("bel") or 0.0)) if x.get("kaydi") else None
        return None

    def tur_no(self):
        return tur_no(self.p)

    def olcum_suruyor(self):
        """Boşta yuvarlanmayı ölçen sınamalar: araca fazladan fren verilirse sonuç yanlış çıkar."""
        p = self.p
        y = getattr(p.teshis, "yuvarlanma", None)
        return bool(p.olcucu or p.konfor.olcum.durum in ("hazir", "suruyor") or p.olcumler and p.olcumler.zemin.durum == "hazir" or y and y.durum == "hazir")

    # ---- işaret tanıma (isaret_kip.py; ayrı iş parçacığı) ----
    def isaret_ister(self):
        q = self.parca.get("slalom")
        return bool(q and q.acik)

    def kare(self, t, bul, now):
        if q := self.parca.get("slalom"):
            self._dene(q, q.kare, None, t, bul, now)

    # ---- sürüş döngüsü ----
    def _dene(self, q, f, yoksa, *a):
        if q.ad in self.bozuk:
            return yoksa
        try:
            return f(*a)
        except Exception:
            self.bozuk.add(q.ad)
            log.exception("Sürüş dinamiği: %s kapandı, sürüş sürüyor", q.ad)
            return yoksa

    @staticmethod
    def _gecerli(q, once, y):
        """Kural burada denetlenir: çıkış yalnız sıfıra yaklaşır; fren (eksi) ekleyebilen tek parça birakma'dır."""
        return math.isfinite(y) and (min(once, 0.0) <= y <= max(once, 0.0) or q.ad == "birakma" and y <= max(once, 0.0))

    def gaz(self, out, p):
        now = self.saat()
        dt, self._gaz_t = 0.0 if self._gaz_t is None else max(0.0, min(0.1, now - self._gaz_t)), now
        for q in self.parca.values():
            if hasattr(q, "gaz"):
                y = self._dene(q, q.gaz, out, out, p, now, dt)
                if self._gecerli(q, out, y):
                    out = y
        return out

    def direksiyon(self, s, p):
        """Sürücünün direksiyonu, düz gitme desteğinden önce (kendi_karakter: açılmayı yavaşlatır) ve sonra (savrulma: yalnız benzetim)."""
        now = self.saat()
        dt, self._dir_t = 0.0 if self._dir_t is None else max(0.0, min(0.1, now - self._dir_t)), now
        k = self.parca.get("kendi")
        y = self._dene(k, k.direksiyon, s, s, p, now, dt) if k else s
        s = y if math.isfinite(y) and min(s, 0.0) <= y <= max(s, 0.0) else s      # yalnız azaltır
        s = self._dir_ham(s)
        k = self.parca.get("savrulma")
        y = self._dene(k, k.direksiyon, s, s, p, now, dt) if k else s
        return y if math.isfinite(y) and abs(y - s) <= savrulma.TAVAN + 1e-9 and abs(y) <= 1.0 else s

    def adim(self, p):
        now = self.saat()
        dt, self._adim_t = 0.0 if self._adim_t is None else max(0.0, min(0.1, now - self._adim_t)), now
        for q in self.parca.values():
            if hasattr(q, "adim"):
                self._dene(q, q.adim, None, p, now, dt)

    def _tak(self):
        """Çocuk modu ve ortak sürüşle aynı bağ: Pilot.apply asistandan ve duruşlardan sonra yardim.gaz'ı çağırır."""
        yr = self.p.yardim
        gaz, adim = yr.gaz, yr.adim
        yr.gaz = lambda out, p: self.gaz(gaz(out, p), p)

        def a(now, dt, p):
            adim(now, dt, p)
            self.adim(p)
        yr.adim = a
        self._dir_ham = yr.direksiyon
        yr.direksiyon = lambda s: self.direksiyon(s, self.p)

    # ---- sahibin işleri ----
    def sec(self, ad, a):
        """Ayar değiştirir. Dönüş: None ya da ret metni. Araç giderken davranışı değişmez."""
        q = self.parca.get(ad)
        if not hasattr(q, "ayarla"):
            return "Bu araçta yok"
        if set(a) - getattr(q, "EKRAN", set(a)):             # yalnız kayıttan gelebilecek alanlar (en iyi puan, süre geçmişi) ekrandan yazılamaz
            return "Ayar kabul edilmedi"
        if not self.p.kumanda.hareketsiz():
            return DUR
        if n := q.ayarla(a):
            return n
        self.sakla()

    def sakla(self):
        if self.kayit:
            self.kayit.yaz({ad: q.ayar for ad, q in self.parca.items() if getattr(q, "ayar", None) is not None})

    def ozet(self):
        now = self.saat()
        return {ad: {"bozuk": True} if ad in self.bozuk else self._dene(q, q.ozet, {"bozuk": True}, now) for ad, q in self.parca.items()}

    def detay(self):
        """Sayfanın istediği bütün bilgi: telemetriye sığmayan geçmişler de."""
        now = self.saat()
        return {ad: {**o, **(self._dene(self.parca[ad], self.parca[ad].detay, {}, now) if hasattr(self.parca[ad], "detay") else {})} for ad, o in self.ozet().items()}

    def kapat(self):
        for q in self.parca.values():
            if hasattr(q, "kapat"):
                self._dene(q, q.kapat, None)
        if self.kayit:
            self.kayit.kapat()


def kur(app, pilot, cfg, sim):
    """build_app'ten, çocuk modu ve ortak sürüşten sonra."""
    from aiohttp import web

    import olcum_kaydi
    saat = lambda: s.simdi() if (s := getattr(getattr(pilot.bakim, "kullanim", None), "saat", None)) else None      # noqa: E731
    d = pilot.dinamik = Dinamik(pilot, olcum_kaydi.klasor(sim).parent, duvar=saat, app=app)
    if sim and getattr(pilot.yardim, "sahte", None):          # benzetimde haritada görülecek birkaç bozuk yer
        pilot.yardim.sahte.puruz = lambda x, y: 2.5 if (x // 2 + y // 2) % 5 == 0 else 0.8 if (x // 2 - y // 2) % 4 == 0 else 0.0
    oku = pilot.telemetry
    pilot.telemetry = lambda: {**oku(), "dinamik": d.ozet()}

    def yanit(hata=None):
        return web.json_response({**d.detay(), "hata": hata}, headers={"Cache-Control": "no-store"})

    async def oku_(request):
        return yanit()

    async def yaz(request):
        if request.headers.get("X-Zifyr") != "1":            # başka bir sitenin formu bu başlığı ekleyemez (olcumler.py ile aynı)
            raise web.HTTPForbidden(text="İzin yok")
        try:
            g = await request.json() if request.can_read_body else {}
        except ValueError:
            g = None
        q = d.parca.get(request.match_info["ad"])
        if not isinstance(g, dict) or q is None:
            raise web.HTTPBadRequest(text="İstek anlaşılmadı")
        ne = request.match_info["ne"]
        if ne == "ayar":
            return yanit(d.sec(q.ad, g))
        if not hasattr(q, "emir"):
            raise web.HTTPBadRequest(text="İstek anlaşılmadı")
        if ne == "tut":                                      # saniyede birkaç kez gelir: bütün sayfa yollanmaz
            return web.json_response({"hata": q.emir(ne, g)})
        return yanit(q.emir(ne, g))

    app.router.add_get("/dinamik", oku_)
    app.router.add_post("/dinamik/{ad}/{ne}", yaz)

    async def kapat(app):
        d.kapat()
    app.on_cleanup.append(kapat)
    return d
