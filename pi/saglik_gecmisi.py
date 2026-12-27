# -*- coding: utf-8 -*-
"""Sağlık geçmişi (/saglik): soğutma, servo, lastik ölçerleri, pil etiketleri, parça fotoğrafları, arıza raporu ve viraj koçu.
arac_sagligi.kur() çağırır. Yalnız sahibe açık. Belge: ../saglik-gecmisi.md.

Pilot döngüsünde yalnız ölçerler ve koç çalışır; dosya işleri kendi iş parçacıklarındadır. Buradaki hata sürüşü durdurmaz."""
import asyncio
import json
import logging
import os
from pathlib import Path

import ariza_raporu as ar
import karekod
import ozellik
import parca_foto as pf
import pil_saglik as ps
from lastik_asinma import LastikAsinma
from servo_saglik import SahteServo, ServoSaglik
from sogutma import Sogutma
from viraj_koc import VirajKoc

HERE = Path(__file__).resolve().parent
log = logging.getLogger("zifyr")
KUSUR = ("filtre", "fan", "servo", "takilma", "teker")       # benzetim: ZIFYR_SIM_SAGLIK="filtre:1.6,servo:1.5,teker:0.95"


def kusur_oku(metin):
    """{ad: kat}; yanlış yazılan parça atılır (yalnız benzetim)."""
    d = {}
    for q in (metin or "").split(","):
        ad, _, k = q.partition(":")
        try:
            if ad.strip() in KUSUR and 0.2 <= float(k) <= 5:
                d[ad.strip()] = float(k)
        except ValueError:
            pass
    return d


class SaglikGecmisi:
    def __init__(self, sogutma=None, servo=None, lastik=None, koc=None):
        self.sogutma, self.servo, self.lastik, self.koc = sogutma, servo, lastik, koc
        self._sustu = set()

    def _dene(self, ad, f, *a):
        try:
            return f(*a)
        except Exception:
            if ad not in self._sustu:
                self._sustu.add(ad)
                log.exception("Sağlık geçmişi (%s) hata verdi, sürüş etkilenmez", ad)

    def adim(self, now, p):
        for ad in ("sogutma", "servo", "lastik", "koc"):
            m = getattr(self, ad)
            if m is not None:
                self._dene(ad, m.adim, now, p)

    def gps(self, now, d, v):
        self._dene("lastik", self.lastik.gps, now, d, v)

    def kapat(self):
        for ad in ("sogutma", "servo", "lastik"):
            if (m := getattr(self, ad)) is not None:
                self._dene(ad, m.kapat)


def rapor_yap(pilot, cfg, saglik, dtc, surum):
    """Dosya okur: web iş parçacığında çağrılır."""
    z, oz = pilot.zones, pilot.oz
    eksik = list(dict.fromkeys(p for v in oz.values() for p in v["eksik"]))
    e, pil = {}, getattr(pilot.olcumler, "pil", None)
    if saglik.sogutma:
        k = saglik.sogutma.karne()["kartlar"]
        isi, fan = [(x["isi"] or {}) for x in k], [f for x in k for f in x["fan"]]
        en = lambda l, kotu: next((kotu for x in l if x.get("sonuc") == kotu), None) or next((x["sonuc"] for x in l if x.get("sonuc")), None) or next((x["durum"] for x in l if x.get("durum")), None)      # noqa: E731
        e["sogutma"], e["fan"] = en(isi, "sicak"), en(fan, "yavas")
    if saglik.servo and saglik.servo.takili:
        k = saglik.servo.karne()
        e["servo"] = k["sonuc"] or k["don"]["durum"]
    if saglik.lastik:
        k = saglik.lastik.karne()
        e["lastik"] = k["sonuc"] or k["kiyas"]["durum"]
    if pil:
        e["pil"] = pil.egilim(pil.pil["surus"])["durum"]
    bag, olay = pilot.kayit, None
    if bag is not None and (son := ar.son_kayit(bag.kutu)):
        try:
            olay = ar.olay_ozeti(*son)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            log.warning("Arıza raporu: son olay okunamadı (%s)", type(exc).__name__)
    kod = lambda l: [(k["code"], k.get("zone")) for k in l]      # noqa: E731
    return ar.hazirla(surum, {k: v["fw"] if v["online"] else None for k, v in z.z.items() if k in getattr(z, "beklenen", z.z)} if z else {},
                      cfg.get("arac"), cfg["kimlik"].get("olcek"), kod(z.dtc_list()) if z else [], kod(z.dtc_past()) if z else [], eksik, e, olay, dtc,
                      {ad for ad, _ in ozellik.PARCA.values()})


def kur(app, pilot, cfg, sim, dtc):
    """build_app'ten, arac_sagligi.kur()'dan sonra. dtc: zifyr.DTC_TABLE."""
    from aiohttp import web

    from arac_sagligi import uc_kur
    from bakim_web import BASLIK, _json, _kaynak, sahip_mi
    from olcum_kaydi import klasor
    dizin = klasor(bool(sim)).parent
    saat = lambda: q.simdi() if (q := getattr(getattr(pilot.bakim, "kullanim", None), "saat", None)) else None      # noqa: E731
    try:
        surum = json.loads((HERE / "surum.json").read_text(encoding="utf-8")).get("surum")
    except (OSError, ValueError):
        surum = None
    oz, kusur = pilot.oz, kusur_oku(os.environ.get("ZIFYR_SIM_SAGLIK")) if sim else {}
    acik = lambda ad: oz[ad]["acik"]      # noqa: E731
    kart = lambda: getattr(pilot.battery, "ina", None)      # noqa: E731
    servo_c = pilot.koruma.a["servo_akimi"] if pilot.koruma else None
    s = pilot.teshis.gecmis = SaglikGecmisi(
        Sogutma(dizin, saat, pilot_pi_isi(pilot), kusur) if acik("sogutma_egilimi") else None,
        ServoSaglik(dizin, saat, servo_c, lambda: kart().servo_volt() if hasattr(kart(), "servo_volt") else None,
                    SahteServo(kusur.get("servo", 1.0), kusur.get("takilma", 1.0)) if sim else None) if servo_c and acik("surus") and cfg["drive"] == "car" else None,
        LastikAsinma(dizin, saat, lambda: cfg["esp32"]["wheel_d_m"], kusur.get("teker", 1.0)) if acik("lastik_asinmasi") else None,
        VirajKoc() if acik("viraj_kocu") else None)
    if s.lastik:
        pilot.yardim.gps_dinle = s.gps
    if s.koc:
        oku = pilot.telemetry
        pilot.telemetry = lambda: {**oku(), "koc": s.koc.ozet()}
    foto, pil = pf.ParcaFoto(dizin, saat), getattr(pilot.olcumler, "pil", None)

    async def is_(f, *a):
        return await asyncio.get_running_loop().run_in_executor(None, f, *a)

    def ozet():
        return {"sim": bool(sim), "sogutma": s.sogutma and s.sogutma.karne(), "servo": s.servo and s.servo.karne(), "lastik": s.lastik and s.lastik.karne(),
                "piller": pil and {"liste": pil.kartlar(), "onayli": pil.onayli, "enCok": ps.EN_COK_PIL, "bozuk": pil.kayit.durum == "bozuk", "yazHata": pil.kayit.hata is not None},
                "foto": foto.liste()}
    uc = uc_kur(app, ozet, is_)

    async def pil_(d, r):
        if pil is None:
            return "Bu araçta pil ölçülmüyor."
        ne = d.get("is")
        if ne == "takildi":                                  # yalnız düğmeyle: etiketi okutmak tek başına pili değiştirmez
            p = pil.bul(d.get("kod"))
            return pil.sec(p["no"]) if p else "Bu etiket listedeki pillerden birine ait değil. Pil silinmiş olabilir."
        if ne == "yeni":
            return pil.yeni()
        if ne == "ad":
            return pil.adla(d.get("no"), d.get("ad"))
        if ne == "sil":
            return pil.sil(d.get("no"))
        return "İstek anlaşılmadı."

    async def bastan_(d, r):
        m = {"sogutma": s.sogutma, "servo": s.servo, "lastik": s.lastik}.get(d.get("ne"))
        if m is None:
            return "Bu araçta yok."
        m.bastan()

    async def foto_sil(d, r):
        return await is_(foto.sil, d.get("no"))

    def yalniz_sahip(f):
        async def isle(request):
            if not sahip_mi(request):
                return _json({"hata": "yetki", "metin": "Bu sayfa yalnız araç sahibine açık."}, 403)
            return await f(request)
        return isle

    async def foto_ekle(request):
        if not _kaynak(request) or request.content_type != "image/jpeg":
            return _json({"hata": "kaynak", "metin": "İstek başka bir sayfadan geldi ya da biçimi yanlış."}, 403)
        if request.content_length is None or request.content_length > pf.EN_BUYUK:
            return _json({"hata": "istek", "metin": "Fotoğraf çok büyük."}, 413)
        try:
            veri = await request.content.readexactly(request.content_length)
        except asyncio.IncompleteReadError:
            return _json({"hata": "istek", "metin": "Fotoğraf yarıda kesildi. Yeniden dene."}, 400)
        try:
            neden = await is_(foto.ekle, request.match_info["parca"], veri)
        except OSError as exc:
            log.warning("Parça fotoğrafı yazılamadı: %s", exc)
            neden = "Fotoğraf hafıza kartına yazılamadı."
        return _json({"hata": "ret", "metin": neden}, 409) if neden else _json(await is_(ozet))

    async def foto_ver(request):
        y = await is_(foto.yol, int(request.match_info["no"]))
        if y is None:
            return _json({"hata": "yok", "metin": "Bu fotoğraf bulunamadı"}, 404)
        return web.FileResponse(y, headers={**BASLIK, "Content-Type": "image/jpeg", "Cache-Control": "private, max-age=86400"})

    async def etiket(request):
        """Pilin kare kodu (SVG). İçindeki adres, sayfanın açıldığı adrestir."""
        kod = pil and pil.etiket(int(request.match_info["no"]))
        if not kod:
            return _json({"hata": "yok", "metin": "Bu pil listede yok"}, 404)
        return web.Response(text=karekod.svg(f"{request.scheme}://{request.host}/saglik?pil={kod}#pil"), content_type="image/svg+xml", headers=BASLIK)

    async def rapor(request):
        try:
            r = await is_(rapor_yap, pilot, cfg, s, dtc, surum)
        except ar.Sizinti:
            log.error("Arıza raporu durduruldu: izin verilmeyen metin")
            return _json({"hata": "rapor", "metin": "Rapor hazırlanamadı: içine girmemesi gereken bir bilgi vardı."}, 500)
        if request.path.endswith(".zip"):
            return web.Response(body=await is_(ar.dosya, r), content_type="application/zip",
                                headers={**BASLIK, "Content-Disposition": 'attachment; filename="zifyr-ariza-raporu.zip"'})
        o = r["olay"]
        return _json({**r, "olay": o and {**{k: v for k, v in o.items() if k not in ("satir", "sutun")}, "satir": len(o["satir"]), "sutun": len(o["sutun"])}})

    async def sayfa(request):
        if not sahip_mi(request):
            return web.FileResponse(HERE / "static" / "bakim-kapali.html", status=403, headers=BASLIK)
        return web.FileResponse(HERE / "static" / "saglik.html", headers=BASLIK)
    r = app.router
    r.add_get("/saglik", sayfa)
    r.add_get("/api/saglik", uc(None, govde=False))
    for yol, f in {"pil": pil_, "bastan": bastan_, "foto-sil": foto_sil}.items():
        r.add_post("/api/saglik/" + yol, uc(f))
    r.add_post("/api/saglik/foto/{parca}", yalniz_sahip(foto_ekle))
    r.add_get(r"/api/saglik/foto/{no:\d{1,6}}.jpg", yalniz_sahip(foto_ver))
    r.add_get(r"/api/saglik/etiket/{no:\d{1,6}}.svg", yalniz_sahip(etiket))
    r.add_get("/api/saglik/rapor", yalniz_sahip(rapor))
    r.add_get("/api/saglik/rapor.zip", yalniz_sahip(rapor))
    return s


def pilot_pi_isi(pilot):
    """Raspberry Pi'nin sıcaklığı; benzetimde None (o, bu bilgisayarın sıcaklığı olurdu)."""
    from kara_kutu_bag import _pi_isi
    return lambda: None if pilot.battery.sim else _pi_isi()
