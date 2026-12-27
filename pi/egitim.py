# -*- coding: utf-8 -*-
"""Kodlama ve ders (../egitim.md): Eğitim sayfası, sınıf uçları ve koşuyu yürüten döngü.

Kurallar parçalardadır: blok.py (dil), kosu.py (koşu ve yetki), kart.py (kartlar), sinif.py (sınıf), ders.py (ölçüm), ariza_oyunu.py (oyun).
Sayfa ve /ws/egitim yalnız sahibe açıktır; öğrencinin uçları yetki.OGRENCI_UC'dedir. Basılı düğmenin nabzı websocket'ten gelir."""
import asyncio
import json
import logging
import re
import time

import kosu
from ariza_oyunu import ArizaOyunu
from bakim_web import BASLIK, HERE, _json, sahip_mi
from blok import Kosucu, ProgramHatasi, denetle
from ders import DERS, Ders, liste
from karekod import svg
from kart import KART, KartKosucu
from program import Yon, yol_oku
from sinif import Sinif
from yetki import OGRENCI, SAHIP, Hata

log = logging.getLogger("zifyr")
ADIM_SN = 0.05
IZLE_SN = 3.0                            # kart ekranı kapanınca tanıma bu kadar sonra durur


class KartDinleyen:
    """isaret_kip.IsaretMerkezi.dinleyen: kareleri önce asıl dinleyene (otonom.py), sonra kart koşusuna verir."""

    def __init__(self, asil, eg):
        self.asil, self.eg = asil, eg

    def __getattr__(self, ad):
        return getattr(self.asil, ad)

    def gerekli(self, now):
        return self.eg.kart_gerekli() or self.asil is not None and self.asil.gerekli(now)

    def kare(self, t, bul, now):
        if self.asil is not None:
            self.asil.kare(t, bul, now)
        self.eg.kare(t, bul)


class Egitim:
    def __init__(self, app, pilot, dtc):
        self.app, self.p, self.kapi = app, pilot, app["kapi"]
        self.sinif, self.oyun = Sinif(self.kapi.y), ArizaOyunu(dtc)
        self.kosu, self.kosan = None, None                   # Kosu, düğmeyi basılı tutan bağlantı
        self.son, self.isik_son = None, 0.0                  # son koşunun özeti; bitince kalan ışığın sönme anı
        self.ders, self.ders_yon, self.dersler = None, None, {}
        self.izle_t, self.kartlar = float("-inf"), (0.0, [])
        if pilot.isaret:
            pilot.isaret.dinleyen = KartDinleyen(pilot.isaret.dinleyen, self)

    # ---- kartlar ----
    def kart_gerekli(self):
        return bool(self.kosu and self.kosu.tur == "kart") or time.monotonic() - self.izle_t < IZLE_SN

    def kare(self, t, bul):
        if bul is not None:
            self.kartlar = (t, [b for b in bul if b["no"] in KART])
            k = self.kosu
            if k and k.tur == "kart":
                k.k.gor(t, self.kartlar[1])

    def gorunen(self):
        t, q = self.kartlar
        return [{"no": b["no"], "m": round(max(0.0, b["x"]), 1)} for b in sorted(q, key=lambda b: b["x"])] if time.monotonic() - t < 0.6 else []

    # ---- koşu ----
    def bas(self, bag, d):
        """Düğmeye basıldı → None ya da ekranda gösterilecek nedenler."""
        if self.kosu:
            return ["Araçta zaten bir program çalışıyor."]
        tur, kapi = d.get("tur"), self.kapi
        oz = {"blok": "blok_kodlama", "kart": "komut_kartlari", "sinif": "sinif_modu"}.get(tur) if isinstance(tur, str) else None
        if oz is None:
            return ["Program okunamadı."]
        if not self.p.oz[oz]["acik"]:
            return ["Bu araçta yok, eksik parça: " + ", ".join(self.p.oz[oz]["eksik"])]
        if n := kosu.engeller(kapi, kart=tur == "kart"):
            return n
        tavan = kapi.program.tavan() * self.p.cfg["geometry"]["v_full_mps"]
        if tur == "sinif":
            s = self.sinif.basla(d.get("id") if isinstance(d.get("id"), str) else None)
            if s is None:
                return ["Sırada program yok."]
            self.kosu = kosu.Kosu(kapi, Kosucu(s[1], tavan, self.sinif.hiz), tur, "Sınıf programı", self.sinif.sure, bilgi=s[0])
        elif tur == "kart":
            self.kosu = kosu.Kosu(kapi, KartKosucu(tavan, self.p.cfg["geometry"]["front_m"]), tur, "Kart programı")
        else:
            try:
                self.kosu = kosu.Kosu(kapi, Kosucu(denetle(d.get("program")), tavan), tur, "Blok programı")
            except ProgramHatasi as h:
                return [str(h)]
        self.kosan = bag
        return None

    def birak(self, neden="Düğme bırakıldı"):
        if self.kosu:
            self.kosu.bitir(neden)
            self._kapandi()

    def _kapandi(self):
        k, self.kosu, self.kosan = self.kosu, None, None
        self.son = k.ozet()
        self.isik_son = time.monotonic() + kosu.ISIK_SN if k.sonuc["tamam"] else 0.0
        if k.tur == "sinif":
            self.sinif.bitti(k.bilgi, k.sonuc)

    # ---- ders ----
    def ders_basla(self, ad):
        if not isinstance(ad, str) or ad not in DERS:
            return "Dersi listeden seç."
        if abs(self.p.v) > 0.05:
            return "Önce aracı durdur."
        if self.kosu:
            return "Önce çalışan programı bitir."
        self.ders, self.ders_yon = Ders(ad), Yon(self.p)
        self.p.notice = (f"{DERS[ad]['ad']} dersi başladı", time.monotonic())

    def _ders_adim(self, now):
        d, p = self.ders, self.p
        esp = p.esp if p.esp is not None and p.esp.fresh else None
        once = d.adim_no
        surer = d.adim({"v": p.v if esp else None, "yol": yol_oku(esp), "yon": self.ders_yon.oku() if esp else None, "arka": p.clearance("rear"), "asistan": p._shown}, now)
        if not surer:
            self.dersler[d.ad] = d.sonuc
            self.ders = None
            p.notice = ("Ders bitti: " + ("geçtin" if d.sonuc["gecti"] else "bir daha dene"), time.monotonic())
        elif d.adim_no != once and d.adim_no < len(DERS[d.ad]["adimlar"]):
            p.notice = (DERS[d.ad]["adimlar"][d.adim_no], time.monotonic())

    # ---- döngü ----
    def adim(self):
        now = time.monotonic()
        if self.kosu and not self.kosu.adim():
            self._kapandi()
        if self.isik_son and now > self.isik_son and not self.kosu:
            self.isik_son = 0.0
            m = self.kapi.y.misafir()
            if not (m and m.program):                        # arada bağlanan programın ışığına dokunma
                self.kapi.program.isik_al().birak()
        if self.ders:
            self._ders_adim(now)
        if self.oyun.acik and abs(self.p.v) > 0.05:
            self.oyun.kapat()                                # araç yürürken ekranda uydurma arıza kalmasın

    async def dongu(self):
        while True:
            try:
                self.adim()
            except Exception:                                # eğitim sürüş döngüsünü düşürmesin; koşu varsa araç durur
                log.exception("Eğitim döngüsü")
                if self.kosu:
                    self.birak("Program çalışırken hata oldu")
                self.ders = None
            await asyncio.sleep(ADIM_SN)

    # ---- ekran ----
    def ozet(self, request=None):
        s, sim = self.sinif.ozet(), bool(self.app["sim"])
        if s["acik"] and request is not None and re.fullmatch(r"[A-Za-z0-9.\-]+(:[0-9]+)?|\[[0-9A-Fa-f:.]+\](:[0-9]+)?", request.host or ""):
            s["adres"] = f"{'https' if request.secure else 'http'}://{request.host}/sinif"
            s["kare"] = svg(f"{s['adres']}#k={s['kod']}")
        m = self.kapi.y.misafir()
        return {"sim": sim, "kilitli": self.p.locked, "ozellik": {k: self.p.oz[k]["acik"] for k in ("blok_kodlama", "komut_kartlari", "sinif_modu", "surus_dersleri", "ros_koprusu")},
                "engeller": [] if self.kosu else kosu.engeller(self.kapi), "kosu": self.kosu.ozet() if self.kosu else None, "son": self.son,
                "kartlar": {"gorunen": self.gorunen(), "liste": [{"no": k, "ad": a} for k, (a, _) in KART.items()], "engel": self.p.isaret.tanici.neden(time.monotonic()) if self.p.isaret and time.monotonic() - self.izle_t < IZLE_SN else None},
                "dersler": liste(self.dersler), "ders": self.ders.ozet() if self.ders else None, "oyun": {**self.oyun.ozet(), "var": sim}, "sinif": s,
                "program": {"kamera": self.kapi.program.kamera, "bagli": bool(m and m.program and not self.kosu)}}

    def is_(self, d):
        """Düğme istekleri (koşu dışı) → None ya da ret metni."""
        ne, s, y = d.get("is"), self.sinif, self.oyun
        if ne == "ders":
            return self.ders_basla(d.get("id"))
        if ne == "dersBirak":
            self.ders = None
            return None
        if ne == "kamera":
            if not isinstance(d.get("on"), bool):
                return "Kamera izni açık ya da kapalı olmalı."
            return self.kapi.program.kamera_ayar(d["on"])
        if ne in ("arizaBasla", "arizaOlc", "arizaTahmin", "arizaGoster", "arizaKapat"):
            if not self.app["sim"]:
                return "Arıza oyunu yalnız benzetimde açılır."
            if ne == "arizaBasla":
                if abs(self.p.v) > 0.05 or self.kapi.y.surucu is not None:
                    return "Önce aracı durdur."
                return y.basla()
            return {"arizaOlc": lambda: y.olc(d.get("id")), "arizaTahmin": lambda: y.tahmin(d.get("id")), "arizaGoster": y.goster, "arizaKapat": y.kapat}[ne]()
        if ne == "sinifAc":
            if not self.p.oz["sinif_modu"]["acik"]:
                return "Bu araçta yok, eksik parça: " + ", ".join(self.p.oz["sinif_modu"]["eksik"])
            return s.ac()
        if ne == "sinifKapat":
            if self.kosu and self.kosu.tur == "sinif":
                self.birak("Sınıf kapatıldı")
            return s.kapat()
        if ne in ("sinifCikar", "sinifOne", "sinifSil"):
            k = d.get("id")
            if self.kosu and self.kosu.bilgi is not None and self.kosu.bilgi.kimlik == k:
                return "Bu öğrencinin programı şu an çalışıyor."
            return {"sinifCikar": s.cikar, "sinifOne": s.one_al, "sinifSil": s.siradan_al}[ne](k)
        if ne == "sinifAyar":
            return s.ayar(d.get("sure"), d.get("hiz"))
        return "İstek biçimi yanlış."

    async def ws(self, request):
        """Eğitim sayfasının canlı bağı: durum 5 Hz iner; basılı düğmenin nabzı ve istekler çıkar. Bağ kapanınca koşu biter."""
        from aiohttp import WSMsgType, web
        kapi, o = self.kapi, request["oturum"]
        if not sahip_mi(request) or o.rol != SAHIP:
            raise Hata("yetki", "Bu sayfa yalnız araç sahibine açık.")
        if sum(b.oturum is o for b in kapi.baglar) >= 8:
            raise Hata("cok", "Bu sayfa çok fazla sekmede açık.", 429)
        ws = web.WebSocketResponse(heartbeat=5, max_msg_size=32768)
        await ws.prepare(request)
        bag = kapi.baglandi(request, ws)

        async def yolla():
            while not ws.closed:
                await ws.send_json({"type": "egitim", **self.ozet(request)})
                await asyncio.sleep(0.2)
        g = asyncio.ensure_future(yolla())
        try:
            async for msg in ws:
                if msg.type != WSMsgType.TEXT:
                    continue
                try:
                    d = json.loads(msg.data)
                except (ValueError, RecursionError):
                    continue
                if not isinstance(d, dict):
                    continue
                ne = d.get("is")
                if ne == "stop":                             # her şeyden önce
                    kapi.y.dur(o)
                    continue
                if not kapi.y.gecerli(o) or kapi.kilitli_telefon(o):
                    continue
                if ne == "nabiz":
                    if self.kosan is bag and self.kosu:
                        self.kosu.bas_()
                elif ne == "birak":
                    if self.kosan is bag:
                        self.birak()
                elif ne == "izle":
                    self.izle_t = time.monotonic()
                elif ne == "bas":
                    n = self.bas(bag, d)
                    await ws.send_json({"type": "basildi", "neden": n})
                else:
                    try:
                        n = self.is_(d)
                    except Exception:
                        log.exception("Eğitim isteği")
                        n = "İşlem yapılamadı. Yeniden dene."
                    await ws.send_json({"type": "yanit", "is": ne if isinstance(ne, str) else None, "neden": n})
                    await ws.send_json({"type": "egitim", **self.ozet(request)})
        finally:
            g.cancel()
            if self.kosan is bag:
                self.birak("Telefonun bağlantısı koptu")
            kapi.ayrildi(bag)
        return ws


def kur(app, pilot, dtc):
    """build_app'ten, en sonda: işaret tanıma ve kapı kurulmuş olmalı."""
    from aiohttp import web
    e = app["egitim"] = Egitim(app, pilot, dtc)
    kapi, r = e.kapi, app.router

    async def sayfa(request):
        if not sahip_mi(request):
            return web.FileResponse(HERE / "static" / "bakim-kapali.html", status=403, headers=BASLIK)
        return web.FileResponse(HERE / "static" / "egitim.html", headers=BASLIK)

    async def durum(request):
        if not sahip_mi(request):
            return _json({"hata": "yetki", "metin": "Bu sayfa yalnız araç sahibine açık."}, 403)
        return _json(e.ozet(request))

    async def katil_sayfa(request):
        return kapi._sayfa("ogrenci.html")

    async def katil(request):
        d, o = await kapi._json(request), request["oturum"]
        if o is not None and o.rol != OGRENCI:
            raise Hata("zaten", "Bu telefon araca zaten bağlı. Sınıfa öğrencinin telefonundan katılınır.", 403)
        anahtar, yeni = e.sinif.katil(d.get("kod", ""), request.remote or "?")
        if o is not None:                                    # aynı telefon yeniden katıldı: eski adı boşta kalmasın
            kapi.y.bitir(o, "yeniden")
        yanit = kapi._tamam(**e.sinif.ben(yeni))
        kapi._cerez(request, yanit, anahtar, int(yeni.bitis - kapi.y.saat()) + 60)
        return yanit

    async def ben(request):
        return kapi._tamam(**e.sinif.ben(request["oturum"]))

    async def gonder(request):
        if request.content_type != "application/json" or request.content_length is None or request.content_length > 16384:
            raise Hata("istek", "İstek çok büyük.", 413)
        try:
            d = json.loads(await request.text())
        except (ValueError, RecursionError):
            d = None
        try:
            e.sinif.gonder(request["oturum"], d)
        except ProgramHatasi as h:
            raise Hata("program", str(h), 400)
        return kapi._tamam(**e.sinif.ben(request["oturum"]))

    async def geri_cek(request):
        e.sinif.geri_cek(request["oturum"])
        return kapi._tamam(**e.sinif.ben(request["oturum"]))

    r.add_get("/egitim", sayfa)
    r.add_get("/api/egitim", durum)
    r.add_get("/ws/egitim", e.ws)
    r.add_get("/sinif", katil_sayfa)
    r.add_post("/api/sinif/katil", katil)
    r.add_get("/api/sinif/ben", ben)
    r.add_post("/api/sinif/gonder", gonder)
    r.add_post("/api/sinif/geri-cek", geri_cek)

    async def omur(app):
        g = asyncio.create_task(e.dongu())
        yield
        g.cancel()
        e.birak("Araç kapanıyor")
    app.cleanup_ctx.append(omur)
    return e
