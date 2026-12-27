# -*- coding: utf-8 -*-
"""Çekimlerin araca bağlandığı tek yer: kameradan kareler, düğmeler, /cekim/… adresleri. Çekim ve video: cekim.py, belge: ../cekimler.md.

zifyr.py yalnız şunları çağırır: kur(...), Cekim.adim(now, pilot), ozet(). Yan iştir: hata sürüşü durdurmaz.
Adresler yalnız araç sahibine açıktır (yetki.py: tabloda olmayan uç misafire kapalı)."""
import asyncio
import logging
import shutil
import threading
import time
from pathlib import Path

import alt_bakis
import an_yakala
import bahce
import cekim
import cekim_hareket
import cekim_kip
import foto
import isaret_kip
import isik_yazi
import olcum_kaydi
import video
import yerler
from karakter import Saklama

log = logging.getLogger("zifyr")
AN_SN = (15, 30)


def yuruyor(p):
    return abs(p.v) > 0.05 or abs(p.out_t) > 0.02 or abs(p.inp["t"]) > 0.02


class Cekim:
    def __init__(self, c, pilot, on=None, arka=None, secim=None, thread=True, usb=None, gizli=lambda: False):
        """usb: kara kutunun USB deposu (kara_kutu.UsbDepo) ya da None; gizli(): gizlilik açık mı."""
        self.c, self.p, self.kam, self.secim = c, pilot, {k: v for k, v in (("on", on), ("arka", arka)) if v}, secim
        self.gizli, self._thread, self._usb_depo, self._usb_t = gizli, thread, usb, -1e9
        self.isci = cekim.Isci(c, lambda: yuruyor(pilot), thread, gizli)
        self.usb = None                                      # USB bellekteki videoların işçisi; bellek takılınca kurulur
        self.tampon = cekim.Tampon(c["an_s"], c["an_mb"])
        k = secim.oku() if secim else {}
        self.an_sn = k.get("an_sn") if k.get("an_sn") in AN_SN else AN_SN[-1]
        self._an_t = -1e9
        self.park, self.yol, self.video = cekim_kip.Park(self.isci), cekim_kip.Yol(self.isci), video.Video(self)
        r = k.get("rekor")
        self.yakala = an_yakala.Yakala(k.get("yakala") is True, float(r) if isinstance(r, (int, float)) and 0 < r < 40 else 0.0)
        self.takip_cek, self._takip = k.get("takip_cek") is True, False
        self.hareket = None                                  # cekim_hareket.CekimHareket; kur() takar
        self.yazi = isik_yazi.Yazi()
        self.yazi.ayarla((self.secim.oku().get("yazi") if self.secim else None) or {})
        self.bahce = bahce.Gunluk(bahce.Depo(Path(yerler.yol(c["klasor"])).parent / "bahce", bos_mb=c["bos_mb"]), self.isci, on)
        self.isci.ver(self.bahce.depo.ac)
        self.alt = alt_bakis.AltBakis()
        self._hata = self._ham = False
        if on and thread:
            ham = getattr(on, "ham", None)                   # kameranın kendi sıkıştırdığı 30 kare/sn (UsbCamera); yoksa canlı görüntünün kareleri
            self._ham = ham is not None
            threading.Thread(target=self._izle, args=(on, self.kare), name="cekim-kamera", daemon=True).start()
            if ham is not None:
                threading.Thread(target=self._izle, args=(ham, self.video.kare), name="cekim-ham", daemon=True).start()

    # ---- kamera iş parçacığı: her yeni kare RAM'e ----
    def _izle(self, cam, ver):
        son = None
        while not self.isci.bitti:
            f = cam.wait(1.0)
            if f is None or f is son:
                time.sleep(0.005)
                continue
            son = f
            ver(getattr(cam, "kare_t", None) or time.monotonic(), f)

    def kare(self, t, f):
        if self.gizli():
            return
        self.tampon.ekle(t, f)
        self.yol.kare(f)
        if not self._ham:
            self.video.kare(t, f)

    # ---- sürüş döngüsü ----
    def adim(self, now, p):
        try:
            self._adim(now, p)
        except Exception:
            if not self._hata:                               # 50 Hz: günlük dolmasın
                self._hata = True
                log.exception("Çekim adımı çalışmadı")

    def _adim(self, now, p):
        self.park.adim(now, p)
        self.yol.adim(now, p)
        self._usb(now)
        self._takip_adim(now, p)
        self.video.adim(now, p)
        self._yakala(now, p)
        if self.bahce.acik and p.isaret:
            self.bahce.adim(now, p, p.isaret.son)
        if n := self.alt.adim(now, p):
            self.isci.soyle(n)
        if self.yazi.acik:
            if n := self.yazi_engeli(True):
                self.yazi.bitir(f"Işıkla yazı kapandı: {n}")
            if self.yazi.adim(now, p.v) or not self.yazi.acik:
                self.isci.soyle(self.yazi.haber)

    # ---- USB bellek ----
    def _usb(self, now):
        """Bellek takılınca işçisini kurar, çekilince bırakır. Bağlama kara kutunun işidir."""
        d = self._usb_depo
        if d is None or now - self._usb_t < 1.0:
            return
        self._usb_t = now
        var = d.durum_adi == "hazir"
        if var and self.usb is None:
            self.usb = video.usb_isci(self.c, d, lambda: yuruyor(self.p), self.gizli, self._thread)
        elif not var and self.usb is not None:
            threading.Thread(target=self.usb_birak, daemon=True).start()

    def usb_birak(self):
        """Bellek ayrılacak ya da çekildi: süren video kapanır, açık dosya kalmaz. Yazıcı iş parçacığından; bekler."""
        i, self.usb = self.usb, None
        if i is None:
            return
        if self.video.acik and self.video.isci is i:
            self.video.bitir("USB bellek çıkarıldı")
        self._usb_t = time.monotonic() + 3.0                 # ayrılma sürerken yeniden kurulmasın
        i.kapat()

    def depolar(self):
        return [i.depo for i in (self.isci, self.usb) if i]

    def isci_of(self, ad):
        """Çekimin durduğu yerin işçisi ya da None (bellek takılı değil)."""
        return self.usb if ad.endswith("-vusb") else self.isci

    # ---- takip ederken çekim ----
    def _takip_adim(self, now, p):
        """Takip açılınca video başlar, bitince biter. Takibe karışmaz, yeni hareket yetkisi vermez."""
        t = getattr(p, "isaret", None)
        surer = bool(t) and t.takip.durum in ("takip", "kayip")
        if surer and not self._takip and self.takip_cek:
            if e := self.video.basla(now, p, "takip"):
                self.isci.soyle(f"Takip çekimi başlamadı: {e}")
        elif self._takip and not surer and self.video.acik and self.video.kaynak == "takip":
            self.video.bitir(t.takip.neden or "takip bitti")
        self._takip = surer

    # ---- olay anı ----
    def _yakala(self, now, p):
        y = self.yakala
        if not y.acik or not hasattr(p, "yardim"):
            return
        rekor = y.rekor
        o = y.adim(now, p, p.surus.n if p.surus else 0)
        if y.rekor != rekor:
            self._sec()
        if not o or self.gizli():
            return
        t, tur, metin = o
        k = [x for x in self.tampon.son(now, now - t + an_yakala.KLIP_S - an_yakala.SONRA_S)]
        if len(k) < 10:
            return
        ad = an_yakala.ADLAR[tur]

        def bitince(id_):
            y.liste.append({"id": id_, "tur": tur, "ad": ad, "metin": metin})
            self.isci.soyle(f"{ad}, fotoğraf ve klip saklandı")
        self.isci.ver(self.isci.an, k, {"olay": ad, "metin": metin}, "klip", min(k, key=lambda x: abs(x[0] - t))[1], bitince)

    def imu(self, t, o):
        """Hareket sensörünün her örneği (surucu_yardim.imu_dinle)."""
        self.yakala.imu(t, o)
        self.video.imu(t, o)

    # ---- gizlilik ----
    def gizlendi(self):
        """Perde indi: süren çekimler biter, bellekteki kareler silinir."""
        for k in (self.park, self.yol, self.video):
            k.bitir("gizlilik açıldı")
        self.yakala.bekleyen.clear()
        self.bahce.kapat()
        self.tampon.bosalt()

    def on_engeli(self):
        return "Bunun için ön kamera gerekir" if "on" not in self.kam else "Gizlilik açık, kameralar kapalı" if self.gizli() else None

    @property
    def kendi(self):
        """Araç kendi mi gidiyor (isik_merkez.kendi_mi)?"""
        return bool(self.hareket and self.hareket.acik)

    @property
    def uyanik(self):
        """Unutma koruması beklesin mi: parkta süren çekim aracı bilerek açık tutar (en çok 3 saat, pil payı bitince biter)."""
        return "Zaman atlama sürüyor" if self.park.acik else None

    def park_basla(self, kamera, aralik, now=None):
        cam = self.kam.get(kamera)
        if not cam:
            return "Bu kamera bağlı değil"
        if self.gizli():
            return "Gizlilik açık, kameralar kapalı"
        if self.park.acik:
            return None
        return self.park.basla(time.monotonic() if now is None else now, self.p, cam, kamera, aralik)

    # ---- altı bakış ----
    def alt_engeli(self):
        if e := self.on_engeli():
            return e
        return None if self.p.power.drive_ok else "Önce aracı başlat"

    def alt_ac(self):
        if e := self.alt_engeli():
            return e
        self.alt.basla(time.monotonic(), self.p)

    def alt_geometri(self):
        cfg = self.p.cfg
        return getattr(self.kam.get("on"), "geometri", None) or alt_bakis.geometri(isaret_kip.ayarla(cfg)[0]["kamera"], cfg["geometry"]["front_m"])

    def tek_kare(self):
        """Diske yazılmayan en büyük kare. İş parçacığında."""
        cam = self.kam.get("on")
        j = cam and (cam.foto() if hasattr(cam, "foto") else cam.frame)
        if not j:
            raise OSError("Kameradan görüntü gelmiyor")
        try:
            return foto.temizle(j)[0]
        except ValueError as exc:
            raise OSError(str(exc)) from exc

    # ---- bahçe günlüğü ----
    def bahce_engeli(self):
        m = self.p.isaret
        if e := self.on_engeli():
            return e
        if m is None or m.tanici.hata:
            return "İşaret tanıma bu araçta çalışmıyor"
        return None if self.p.power.drive_ok else "Önce aracı başlat"

    def bahce_ac(self):
        if e := self.bahce_engeli():
            return e
        self.bahce.ac(time.monotonic())

    # ---- ışıkla yazı ----
    def yazi_engeli(self, acikken=False):
        p = self.p
        if p.speed_src not in ("wheel", "sim"):
            return "Teker hızı ölçülmüyor"
        if p.locked or not p.power.drive_ok:
            return "Önce aracı başlat"
        if p.battery.state in ("low", "cutoff"):
            return "Pil az"
        if not p.show.user["power"]:
            return "Işıklar kapalı"
        if not acikken and (abs(p.v) > 0.05 or abs(p.inp["t"]) > 0.02):
            return "Önce aracı durdur"
        return None

    def yazi_basla(self, now=None):
        if e := self.yazi_engeli():
            return e
        self.yazi.basla(time.monotonic() if now is None else now)

    def yazi_sec(self, d):
        """Disk; olay döngüsünde çağrılmaz."""
        self.yazi.ayarla(d)
        self._sec()

    def limit(self, x):
        tam = self.p.cfg["geometry"]["v_full_mps"]
        if self.alt.acik:
            x = isik_yazi.yavas(x, self.alt.v, alt_bakis.HIZ_MPS, tam)
        if self.hareket:
            x = self.hareket.limit(x)
        return self.yazi.tavan(x, tam)

    def isik(self, out, show, p, now):
        if not self.yazi.acik:
            return out
        try:
            mesgul = bool(p["brake"] or p.get("dortlu") or p.get("sinyal") or p["park"] or p["stage"] in ("brake", "stop", "slow") or self.p.ariza)
            yeni = self.yazi.isik(out, show.px, mesgul, show.user["bright"])
            show._levels(yeni)                               # ekrandaki çizim de aynı ışığı göstersin
            return yeni
        except Exception:
            log.exception("Işıkla yazı çizilemedi")
            self.yazi.bitir("Işıkla yazı durdu")
            return out

    def yol_basla(self, now=None):
        if e := self.on_engeli():
            return e
        return None if self.yol.acik else self.yol.basla(time.monotonic() if now is None else now, self.p)

    def an(self, now=None):
        """Az önceki anı saklar. Dönüş: ekran cümlesi (olmadıysa) ya da None."""
        now = time.monotonic() if now is None else now
        if e := self.on_engeli():
            return e
        if now - self._an_t < 2.0:                           # çift dokunma aynı anı iki kez saklamasın
            return None
        k = self.tampon.son(now, self.an_sn)
        if len(k) < 10:
            return "Kameradan henüz yeterli görüntü gelmedi"
        self._an_t = now
        self.isci.ver(self.isci.an, k, {})
        return None

    def an_sec(self, sn):
        self.an_sn = sn
        self._sec()

    def _sec(self):
        if self.secim:
            self.secim.yaz({"an_sn": self.an_sn, "yazi": self.yazi.ayar, "yakala": self.yakala.acik, "rekor": round(self.yakala.rekor, 2), "takip_cek": self.takip_cek})

    def ozet(self):
        i, u, now = self.isci, self.usb, time.monotonic()
        y = i.yapilan or u and u.yapilan
        if u and u.haber[0]:                                 # iki işçinin sözü tek numarayla gider
            i.soyle(u.haber[1])
            u.haber = (0, "")
        return {"an": {"var": "on" in self.kam, "sn": self.an_sn, "dolu": round(min(self.tampon.saniye(), self.an_sn))},
                "park": {**self.park.ozet(now), "engel": None if self.park.acik else self.park.engel(self.p), "kameralar": list(self.kam)},
                "yol": {**self.yol.ozet(now), "engel": None if self.yol.acik else self.yol.engel(self.p)},
                "yazi": {**self.yazi.ozet(), "engel": None if self.yazi.acik else self.yazi_engeli()},
                "bahce": {**self.bahce.ozet(), "engel": None if self.bahce.acik else self.bahce_engeli()},
                "alt": {"acik": self.alt.acik, "engel": None if self.alt.acik else self.alt_engeli()},
                "akici": {**self.video.ozet(now), "engel": None if self.video.acik else self.video.engel(self.p), "usb": bool(u and u.sorun is None)},
                "yakala": {"acik": self.yakala.acik, "liste": list(self.yakala.liste)}, "takip": self.takip_cek, "hareket": self.hareket.ozet() if self.hareket and self.hareket.var else None,
                "video": dict(y) if y else None, "bekleyen": len(i.sira) + (len(u.sira) if u else 0), "sorun": i.sorun, "haber": {"no": i.haber[0], "yazi": i.haber[1]}}

    def kapat(self):
        for k in (self.park, self.yol, self.video):
            k.bitir()
        self.usb_birak()
        self.isci.kapat()


def kur(app, pilot, cfg, on, arka, sim=False):
    from aiohttp import web
    c = cekim.ayarla(cfg)
    kok = olcum_kaydi.klasor(sim).parent
    if sim:                                                  # benzetim gerçek çekimlere karışmasın
        c["klasor"] = str(kok / "cekim")
    g = pilot.gizlilik
    kutu = pilot.kayit.kutu if pilot.kayit else None
    k = pilot.cekim = Cekim(c, pilot, on, arka, Saklama(str(kok / "cekim.json")), usb=kutu.usb if kutu else None, gizli=(lambda: g.acik) if g else lambda: False)
    k.hareket = cekim_hareket.CekimHareket(pilot, cfg, k)
    onceki = pilot.yardim.imu_dinle
    pilot.yardim.imu_dinle = lambda t, o: (onceki(t, o), k.imu(t, o))
    if g:
        g.kapanirken.append(k.gizlendi)
    if kutu:
        kutu.cikarken = k.usb_birak
    if pilot.kayit:
        pilot.kayit.sakla_ek = k.an                          # sürüş ekranındaki ve koldaki Sakla düğmesi akıcı videoyu da saklar

    async def is_(f, *a):
        try:
            return await asyncio.get_running_loop().run_in_executor(None, f, *a)
        except OSError as exc:
            log.warning("Çekim: %s", exc)
            raise web.HTTPServiceUnavailable(text="Aracın diskine ulaşılamadı")

    async def liste_yaniti(**ek):
        ek["alt_kamera"] = k.alt_geometri() if "on" in k.kam else None
        ek["bahceler"] = k.bahce.depo.liste()
        ek["yazi_ayar"] = {**k.yazi.ayar, "resim": k.yazi.resim}
        l = [x for d in k.depolar() for x in await is_(d.liste)]
        l.sort(key=lambda x: (x.get("basla") or 0, x["id"]), reverse=True)
        return web.json_response({**k.ozet(), "cekimler": l, "boy": sum(x["boy"] for x in l if x["tur"] != "vusb"), "kota": c["kota_mb"] * 1e6, "hazirlik": not k.isci.hazir and not k.isci.sorun,
                                  "ffmpeg": bool(shutil.which("ffmpeg")), **ek}, headers={"Cache-Control": "no-store"})

    async def liste(req):
        return await liste_yaniti()

    async def govde(req):
        if req.headers.get("X-Zifyr") != "1":                # başka bir sitenin formu bu başlığı ekleyemez
            raise web.HTTPForbidden(text="İzin yok")
        try:
            d = await req.json() if req.can_read_body else {}
        except ValueError:
            d = None
        if not isinstance(d, dict):
            raise web.HTTPBadRequest(text="İstek anlaşılmadı")
        return d

    async def emir(req):
        d, ne = await govde(req), req.match_info["ne"]
        hata = None
        if ne == "an":
            hata = k.an()
        elif ne == "an-sure" and d.get("sn") in AN_SN:
            await is_(k.an_sec, d["sn"])
        elif ne == "park" and d.get("kamera") in ("on", "arka") and d.get("aralik") in cekim_kip.ARALIK:
            hata = k.park_basla(d["kamera"], d["aralik"])
        elif ne == "yol":
            hata = pilot.yok("cekim.yol") or k.yol_basla()
        elif ne in ("yazi", "yazi-ayar"):
            if ne == "yazi":
                hata = pilot.yok("cekim.yazi")
            if not hata and not k.yazi.acik and isinstance(d.get("tur"), str) and isinstance(d.get("yazi"), str) and isinstance(d.get("renk"), str):
                await is_(k.yazi_sec, d)
            if ne == "yazi" and not hata:
                hata = "Önce bir yazı yaz" if not k.yazi.resim[0] else k.yazi_basla()
        elif ne == "yazi-bitir":
            k.yazi.bitir()
        elif ne == "bahce":
            hata = pilot.yok("cekim.bahce") or k.bahce_ac()
        elif ne == "bahce-bitir":
            k.bahce.kapat()
        elif ne == "bahce-yine":
            hata = k.bahce.yine_de()
        elif ne == "bahce-ad" and isinstance(d.get("no"), str) and isinstance(d.get("ad"), str):
            hata = None if await is_(k.bahce.depo.adla, d["no"], d["ad"]) else "Kayıt bulunamadı"
        elif ne == "bahce-sil" and isinstance(d.get("no"), str) and isinstance(d.get("gun", ""), str):
            hata = None if await is_(k.bahce.depo.sil, d["no"], d.get("gun")) else "Kayıt bulunamadı"
        elif ne == "bahce-geri":
            hata = None if await is_(k.bahce.depo.geri) else "Geri alma süresi doldu"
        elif ne == "alt":
            hata = pilot.yok("cekim.alt") or k.alt_ac()
        elif ne == "alt-bitir":
            k.alt.bitir(pilot)
        elif ne == "video":
            hata = pilot.yok("cekim.video") or k.video.basla(time.monotonic(), pilot)
        elif ne in ("yakala", "takip") and isinstance(d.get("acik"), bool):
            hata = pilot.yok("cekim." + ne) if d["acik"] else None
            if not hata:
                if ne == "yakala":
                    k.yakala.ayarla(d["acik"])
                else:
                    k.takip_cek = d["acik"]
                k._sec()
        elif ne in ("park-bitir", "yol-bitir", "video-bitir"):
            {"park": k.park, "yol": k.yol, "video": k.video}[ne[:-6]].bitir()
        else:
            raise web.HTTPBadRequest(text="İstek anlaşılmadı")
        return await liste_yaniti(hata=hata)

    async def islem(req):
        d, ad, ne = await govde(req), req.match_info["id"], req.match_info["is"]
        if (i := k.isci_of(ad)) is None:
            return await liste_yaniti(hata="USB bellek takılı değil")
        D = i.depo
        if ne == "sil":
            tamam = await is_(D.sil, ad, time.monotonic())
        elif ne == "geri":
            tamam = await is_(D.geri, ad)
            if tamam and D.bilgi.get(ad, {}).get("durum") == "bekliyor" and ad not in i.sira:
                i.sira.append(ad)
        elif ne == "sakla":
            tamam = await is_(D.sakla, ad, d.get("acik") is True)
        else:
            tamam = await is_(i.yeniden, ad)
        return await liste_yaniti(hata=None if tamam else {"sil": "Bu çekim şu an kullanılıyor, biraz sonra sil", "geri": "Geri alma süresi doldu"}.get(ne, "Çekim bulunamadı"))

    async def ver(req):
        ad, ne = req.match_info["id"], req.match_info["dosya"]
        i = k.isci_of(ad)
        f = i and await is_(i.depo.yol, ad, {"video": ".mp4", "kapak": ".jpg", "olcum": ".olcum"}[ne])
        if f is None:
            raise web.HTTPNotFound(text="Çekim bulunamadı")
        if ne == "olcum":
            if "ham" in req.query:                           # bilgisayardaki sabitleme aracı
                return web.FileResponse(f, headers={"Cache-Control": "no-store", "Content-Type": "text/plain", "Content-Disposition": f'attachment; filename="zifyr-{ad}.olcum"'})
            return web.json_response(await is_(video.olcum_oku, f), headers={"Cache-Control": "no-store"})
        h = {"Cache-Control": "private, max-age=86400", "X-Content-Type-Options": "nosniff", "Content-Type": "video/mp4" if ne == "video" else "image/jpeg"}
        if "indir" in req.query:
            h["Content-Disposition"] = f'attachment; filename="zifyr-{ad}.mp4"'
        return web.FileResponse(f, headers=h)

    async def kare(req):
        try:
            j = await asyncio.get_running_loop().run_in_executor(None, k.tek_kare)
        except (OSError, RuntimeError) as exc:
            log.warning("altı bakış: %s", exc)
            raise web.HTTPServiceUnavailable(text="Kameradan görüntü gelmiyor")
        return web.Response(body=j, content_type="image/jpeg", headers={"Cache-Control": "no-store"})

    async def bahce_foto(req):
        f = await is_(k.bahce.depo.yol, req.match_info["no"], req.match_info["gun"])
        if f is None:
            raise web.HTTPNotFound(text="Fotoğraf bulunamadı")
        return web.FileResponse(f, headers={"Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff", "Content-Type": "image/jpeg"})

    async def kapat(app):
        await asyncio.get_running_loop().run_in_executor(None, k.kapat)
    kimlik = r"{id:\d{6}-[a-z]+}"
    app.router.add_get("/cekim/liste", liste)
    app.router.add_get("/cekim/kare", kare)
    app.router.add_get(r"/cekim/bahce/{no:\d{2}}/{gun:\d{8}}", bahce_foto)
    app.router.add_get(f"/cekim/{kimlik}/{{dosya:video|kapak|olcum}}", ver)
    app.router.add_post(f"/cekim/{kimlik}/{{is:sil|geri|sakla|yeniden}}", islem)
    app.router.add_post("/cekim/{ne}", emir)
    app.on_cleanup.append(kapat)
    return k
