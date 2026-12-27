# -*- coding: utf-8 -*-
"""Pilot ile hareket.py / konum.py arasındaki tek bağlantı ve /konum sayfasının uçları.

zifyr.py yalnız şunları çağırır: Yardim(cfg, esp), adim(now, dt, pilot), gaz(out, pilot), direksiyon(steer), ozet(now), web_kur(app, yardim).
Yardım çevrimi hata verirse kendini kapatır, sürüş sürer; o an gaz kesikse kesik kalır."""
import asyncio
import copy
import json
import logging
import math
import time
from pathlib import Path

import direksiyon_orta
import hareket
import konum
from dortlu import Dortlu
from konum_sim import SENARYOLAR, SahteArac
from olaylar import ADLAR, OLAYLAR

log = logging.getLogger("zifyr")
HERE = Path(__file__).resolve().parent
KESIK_YAZI = {"devrilme": "Araç devrildi, motor kesildi", "carpma": "Çarpma, motor kesildi. Gazı bırak"}
OLAY_YAZI = {"savrulma": "Araç kayıyor", "patinaj": "Teker boşa dönüyor", "dik_yokus": "Dik yokuş", "yan_egim": "Yan eğim fazla, devrilebilir",
             "yokusta_kayma": "Araç yokuşta kayıyor, tekere takoz koy", "kurcalama": "Araç hareket ettirildi", "sinir_uyari": "Sürüş sınırına yaklaştın", "sinir_asildi": "Sınırın dışındasın, hız düştü"}


def _birlestir(varsayilan, ust):
    o = copy.deepcopy(varsayilan)
    for k, v in (ust or {}).items():
        if k.startswith("_"):
            continue
        if k not in o:
            raise ValueError(f"config.json: bilinmeyen ayar {k!r}")
        o[k] = _birlestir(o[k], v) if isinstance(o[k], dict) else v
    return o


class Yardim:
    def __init__(self, cfg, esp=None, olaylar=OLAYLAR):
        self.cfg, self.esp, self.olaylar = cfg, esp, olaylar
        self.ha = _birlestir(hareket.VARSAYILAN, cfg.get("hareket"))
        self.ka = _birlestir(konum.VARSAYILAN, cfg.get("konum"))
        self.araba = cfg["drive"] == "car"               # tankta direksiyon yok: savrulma ve düz gitme anlamsız
        self.L, self.maks = cfg["geometry"]["wheelbase_m"], math.radians(cfg["geometry"]["max_steer_deg"])
        usb = type(esp).__name__ == "Esp32Link"
        don = cfg["donanim"]
        self.imu, self.gps = don["imu"], don["gps"]          # takılı olmayan sensör benzetilmez
        self.imu_dinle = lambda t, o: None                   # gövdeye dokunma (isik_merkez.py)
        self.gps_dinle = lambda t, d, v: None                # her yeni GPS ölçümünde bir kez (lastik_asinma.py)
        self.sahte = SahteArac(self.L) if esp is not None and esp.sim and (self.imu or self.gps) else None
        self.h = hareket.Hareket(self.ha, self.L, self._olay, ts=0.05 if usb and not self.sahte else 0.01, araba=self.araba, maks_rad=self.maks)
        self.orta = direksiyon_orta.Orta(_birlestir(direksiyon_orta.VARSAYILAN, cfg.get("direksiyon_orta")), cfg, self.L, self.maks)
        self.dortlu = Dortlu()
        self.k = konum.Kestirim(self.ka["gps"])
        self.sinir = konum.Sinir(self.ka["sinir"], self._olay)
        self.gecmis = konum.Gecmis(self.ka["gecmis"])
        self.ev = self.ev_uzak = self.ev_once = None
        self.iz, self.iz_no = [], 1                      # [x, y, iyi mi]; seyreltilince iz_no artar
        self.bitmis = []                                 # diske yazılacak sürüşler (web tarafı yazar)
        self.surucu_s, self.bozuk = 0.0, None
        self.titresim = None                             # mekanik.py bağlanırsa her IMU örneği o kuyruğa da girer
        self._gps, self._bildirim, self._notlar, self._art = None, -9e9, [], 0.0
        self._olay_v = 0.0

    def _olay(self, ad, siddet, evre="an", t=None, **ek):
        o = self.olaylar.yayinla(ad, siddet, evre=evre, t=t, **ek, hiz_mps=round(self._olay_v, 1))
        self.gecmis.olay(o)
        self.dortlu.olay(o)
        if evre != "bitti" and ad in OLAY_YAZI:
            self._notlar.append(OLAY_YAZI[ad])

    # ---- Pilot çevrimi ----
    def adim(self, now, dt, p):
        self.dortlu.adim(now, p, None if self.bozuk else self.h)      # hareket algılama dursa da kopmayı görsün
        if self.bozuk:
            return
        try:
            self._adim(now, dt, p)
        except Exception as exc:
            self.bozuk = f"{type(exc).__name__}: {exc}"
            self.h.ek = self.orta.uygulanan = 0.0
            log.exception("Konum ve hareket yardımı durdu, sürüş sürüyor")
            p.notice = ("Hareket algılama durdu", now)

    def _adim(self, now, dt, p):
        h, k = self.h, self.k
        self._olay_v = v = p.v
        delta = self.surucu_s * self.maks if self.araba else 0.0
        h.durum(dt, v, delta, p.inp["t"], p.locked or p.power.dark, p.out_t)
        d = {}
        if self.sahte:
            self._art += dt
            while self._art >= 0.01:
                self._art -= 0.01
                ya, yo = self.sahte.senaryo_adim(0.01)
                o = self.sahte.imu(v, p.out_s * self.maks, yatma=ya, yokus=yo)
                if self.imu:
                    h.ornek(now, o)
                    if self.titresim is not None:
                        self.titresim.append((now, o))
                    self.imu_dinle(now, o)
                g = self.sahte.gps()
                if g and self.gps:
                    self._gps_isle(now, g, now)
        elif self.esp is not None:
            while self.esp.ornekler:
                o = self.esp.ornekler.popleft()
                h.ornek(*o)
                if self.titresim is not None:
                    self.titresim.append(o)
                self.imu_dinle(*o)
            d = self.esp.d if self.esp.fresh else {}
            if d.get("fix"):
                self._gps_isle(now, d, d.get("gn") or (d.get("lat"), d.get("lon"), d.get("gspd")))
        taze = h.taze(now)
        dpsi = h.donus_al()
        if not taze:
            dpsi = -v * math.tan(delta) / self.L * dt    # jiroskop yok: direksiyondan
        kayma = h.m["patinaj"].on or h.m["savrulma"].on or not taze or p.speed_src == "model"
        k.tahmin(dt, h.vb if h.m["patinaj"].on else v, dpsi, kayma)
        k.sessiz(now)
        self._iz()
        if self.ev is None and k.durum == "iyi" and k.yaricap < k.a["taban_m"] * k.h + 1:      # ilk ölçüm değil, oturmuş konum
            self.baslangic()
        self.ev_uzak = math.hypot(self.ev[0] - k.x, self.ev[1] - k.y) if self.ev else None
        self.sinir.adim(dt, self.ev_uzak, k.durum)
        h.direksiyon(p.inp["s"], dt, now)
        if self.araba:
            self.orta.adim(dt, h, v, p.out_s, self.surucu_s, p.service, taze and p.speed_src != "model" and p.power.drive_ok and not p.locked)
        h.coz(now)
        s = self.gecmis.adim(now, v, k, math.hypot(h.g_boy, h.g_yan) if taze else 0.0)
        if s is None and p.power.dark:
            s = self.gecmis.bitir()
        if s:
            self.bitmis.append(s)
        self._bildir(now, p)

    def _gps_isle(self, now, d, damga):
        """damga değişmediyse aynı GPS satırıdır, ikinci kez sayılmaz."""
        if damga == self._gps or not d.get("fix") or not isinstance(d.get("lat"), (int, float)) or not isinstance(d.get("lon"), (int, float)):
            return
        self._gps = damga
        self.gps_dinle(now, d, self._olay_v)
        self.k.gps(now, d["lat"], d["lon"], d.get("sats"), d.get("hdop"), d.get("gspd"), d.get("course"), self._olay_v)

    def _iz(self):
        k = self.k
        if k.durum not in ("iyi", "zayif"):
            return
        s = self.iz[-1] if self.iz else None
        if s is None or math.hypot(k.x - s[0], k.y - s[1]) >= 0.5:
            self.iz.append([round(k.x, 1), round(k.y, 1), int(k.durum == "iyi")])
            if len(self.iz) > 3000:
                self.iz, self.iz_no = self.iz[::2], self.iz_no + 1

    def _bildir(self, now, p):
        """Sürüş ekranındaki bildirim satırı. Motor kesikken yinelenir ki sürücü nedenini bilsin."""
        if self.h.kesik:
            self._notlar.clear()
            if now - self._bildirim > 4.5:
                p.notice, self._bildirim = (KESIK_YAZI["devrilme" if "devrilme" in self.h.kesik else "carpma"], now), now
        elif self._notlar:
            p.notice, self._bildirim = (self._notlar[-1], now), -9e9
            self._notlar.clear()

    def gaz(self, out, p):
        out = self.sinir.gaz(out, self.cfg["modes"][0]["limit"], p.esc_fwd)
        return self.h.gaz(out, p.v, p.esc_fwd)

    def direksiyon(self, s):
        self.surucu_s = s
        return max(-1.0, min(1.0, s + self.h.ek + self.orta.uygulanan)) if self.araba and not self.bozuk else s

    # ---- komutlar ----
    def baslangic(self):
        """Şimdiki yer başlangıç olur. Dönüş: olmadıysa neden."""
        if self.k.durum != "iyi":
            return "Konum henüz yeterince kesin değil"
        self.ev_once, self.ev = self.ev, (self.k.x, self.k.y, self.k.yaricap)
        return None

    def komut(self, d):
        """Dönüş: hata metni ya da None."""
        ne, acik = d.get("ne"), d.get("acik")
        if ne == "baslangic":
            return self.baslangic()
        if ne == "baslangic_geri":
            if self.ev_once is None:
                return "Geri alınacak başlangıç yok"
            self.ev, self.ev_once = self.ev_once, None
        elif ne == "tepe":
            self.h.tepe = {"yan": 0.0, "boy": 0.0}
        elif ne == "sinir":
            r = d.get("yaricap", self.sinir.r)
            if not isinstance(acik, bool) or r not in self.ka["sinir"]["secenekler"]:
                return "Geçersiz sınır"
            self.sinir.acik, self.sinir.r = acik, float(r)
        elif ne in ("duz_gitme", "park_alarmi") and isinstance(acik, bool):
            setattr(self.h, ne, acik)
        elif ne == "orta_ogren" and isinstance(acik, bool) and self.araba:
            self.orta.acik = acik
        elif ne == "orta_sifirla":
            self.orta.sifirla()
        elif ne == "orta_geri":
            if not self.orta.geri():
                return "Geri alınacak ayar yok"
        elif ne == "dortlu_sondur":
            return self.dortlu.onay(None if self.bozuk else self.h)
        elif ne == "bitir":
            s = self.gecmis.bitir()
            if s:
                self.bitmis.append(s)
        elif ne == "dene" and self.sahte and d.get("olay") in SENARYOLAR:
            self.sahte.senaryo(d["olay"])
        else:
            return "Bilinmeyen komut"
        return None

    # ---- durum ----
    def ozet(self, now=None):
        now = time.monotonic() if now is None else now
        k, r = self.k, self.k.yaricap
        return {"hareket": {**self.h.ozet(now), **({"ok": False} if self.bozuk else {})},
                "konum": {"durum": k.durum, "r": None if r is None else round(r, 1),
                          "yon": round(math.degrees(k.psi)) if k.yon else None,
                          **({"x": round(k.x, 1), "y": round(k.y, 1)} if k.durum in ("iyi", "zayif") else {})},
                "dortlu": list(self.dortlu.neden), "ev": konum.eve_yon(k, self.ev), "sinir": {"hal": self.sinir.hal, "acik": self.sinir.acik, "r": self.sinir.r}}

    def ayrinti(self, p, iz_no=0, iz_n=0, olay=0):
        now = time.monotonic()
        o = self.ozet(now)
        o["oz"] = {k: p.oz[k]["acik"] for k in ("konum", "sinir", "egim", "duz_gitme", "park_alarmi", "surus")}      # sayfa yalnız takılı olanı çizer
        d = math.degrees(self.maks)
        n = iz_n if iz_no == self.iz_no and 0 <= iz_n <= len(self.iz) else 0
        o.update(iz={"no": self.iz_no, "bas": n, "p": self.iz[n:]}, evXY=None if self.ev is None else [round(q, 1) for q in self.ev],
                 anahtar={"duz_gitme": self.h.duz_gitme, "park_alarmi": self.h.park_alarmi, "orta_ogren": self.orta.acik, "kuruldu": self.h.kuruldu, "araba": self.araba,
                                                 "guc": round(100 * min(hareket.GUC_TAVAN, self.ha["duz_gitme"]["guc"]))},
                 orta={"acik": self.orta.acik, "derece": round(self.orta.deger * d, 1) + 0.0, "enCok": round(self.orta.sinir * d, 1),
                       "ogreniyor": self.orta.ogreniyor, "sinirda": self.orta.sinirda},
                 secenek=self.ka["sinir"]["secenekler"], sim=self.sahte is not None, bozuk=bool(self.bozuk),
                 hiz=round(p.v, 2), uydu=None if self.sahte or not self.esp else self.esp.d.get("sats"), surus=self.gecmis.s is not None,
                 olaylar=[{**e, "once": round(now - e["t"]), "yazi": ADLAR[e["ad"]][0]} for e in self.olaylar.sonrakiler(olay)][-30:])
        if self.sahte:
            o["uydu"] = self.sahte.uydu
        return o


# --- /konum sayfası -----------------------------------------------------------
def harita_oku(yol, duz):
    """Kullanıcının koyduğu GeoJSON'u (OpenStreetMap'ten küçük bir alan) sayfanın çizeceği yerel metreye çevirir."""
    if yol.stat().st_size > 8_000_000:
        raise ValueError("harita dosyası 8 MB'tan büyük")
    o = []
    for f in json.loads(yol.read_text(encoding="utf-8")).get("features", []):
        g, e = f.get("geometry") or {}, f.get("properties") or {}
        tur = "bina" if e.get("building") else "yol" if e.get("highway") else "su" if e.get("water") or e.get("waterway") or e.get("natural") == "water" else "alan"
        c = g.get("coordinates")
        yollar = {"LineString": lambda: [c], "Polygon": lambda: c[:1], "MultiLineString": lambda: c,
                  "MultiPolygon": lambda: [q[0] for q in c]}.get(g.get("type"), lambda: [])()
        for y in yollar:
            o.append({"t": tur, "p": [[round(q, 1) for q in duz.m(n[1], n[0])] for n in y]})
    return o


def web_kur(app, p):
    """Yalnız bu Pi'den dosya verir; sayfanın dışarı bağlanması CSP ile yasaktır (konum sızmasın)."""
    from aiohttp import web
    y = p.yardim
    bas = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff",
           "Content-Security-Policy": "default-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"}
    js = lambda d, s=200: web.json_response(d, status=s, headers=bas)      # noqa: E731
    ip = lambda fn, *a: asyncio.get_running_loop().run_in_executor(None, fn, *a)      # noqa: E731  (dosya işi sürüş çevrimini bekletmesin)

    async def sayfa(r):
        return web.FileResponse(HERE / "static" / "konum.html", headers=bas)

    async def durum(r):
        q = [int(x) if (x := r.query.get(k, "0")).isdigit() else 0 for k in ("no", "iz", "olay")]
        return js(y.ayrinti(p, *q))

    async def komut(r):
        if r.content_type != "application/json":         # başka sitedeki form buraya komut yollayamasın
            return js({"hata": "json bekleniyor"}, 415)
        try:
            d = await r.json()
        except ValueError:
            d = None
        if not isinstance(d, dict):
            return js({"hata": "Bilinmeyen komut"}, 400)
        if d.get("ne") == "sil":
            try:
                await ip(y.gecmis.sil, d.get("kimlik") if isinstance(d.get("kimlik"), str) else "")
            except KeyError:
                return js({"hata": "Sürüş bulunamadı"}, 404)
            return js({"tamam": True})
        hata = p.yok("konum", d) or y.komut(d)
        return js({"hata": hata}, 409) if hata else js({"tamam": True})

    async def surusler(r):
        return js(await ip(y.gecmis.liste))

    async def surus(r):
        try:
            d = await ip(y.gecmis.oku, r.match_info["kimlik"])
        except (KeyError, ValueError, OSError):
            return js({"hata": "Sürüş bulunamadı"}, 404)
        if d["iz"]:
            z = konum.Duzlem(d["iz"][0][0], d["iz"][0][1])
            d["iz"] = [[round(q, 1) for q in z.m(n[0], n[1])] + n[2:] for n in d["iz"]]
        return js(d)

    async def harita(r):
        yol, kimlik = HERE / y.ka["harita"], r.query.get("surus")
        try:
            if kimlik:
                iz = (await ip(y.gecmis.oku, kimlik))["iz"]
                duz = konum.Duzlem(iz[0][0], iz[0][1]) if iz else None
            else:
                duz = y.k.duz
            return js({"cizgi": await ip(harita_oku, yol, duz) if duz and yol.is_file() else [], "bekle": duz is None})
        except (KeyError, ValueError, TypeError, IndexError, AttributeError, OSError) as exc:
            log.warning("çevrimdışı harita okunamadı: %s", exc)
            return js({"cizgi": [], "hata": "Harita dosyası okunamadı"})

    async def orta_yaz():
        d = None if y.sahte or not y.araba else y.orta.kayit()      # benzetimde öğrenilen gerçek araca taşınmasın
        if d:
            try:
                await ip(y.orta.yaz, d)
            except OSError as exc:
                log.warning("direksiyon ortası yazılamadı: %s", exc)

    async def yazici():
        tur = 0
        while True:
            await asyncio.sleep(1)
            tur += 1
            if tur % 10 == 0:
                await orta_yaz()
            while y.bitmis:
                try:
                    await ip(y.gecmis.yaz, y.bitmis[0])
                except OSError as exc:
                    log.warning("sürüş kaydı yazılamadı: %s", exc)
                y.bitmis.pop(0)

    async def ac(app):
        if not y.sahte:
            await ip(y.orta.oku)
        app["konum_yazici"] = asyncio.create_task(yazici())

    async def kapa(app):
        app["konum_yazici"].cancel()
        await orta_yaz()
        s = y.gecmis.bitir()
        for d in y.bitmis + ([s] if s else []):
            try:
                y.gecmis.yaz(d)
            except OSError as exc:
                log.warning("sürüş kaydı yazılamadı: %s", exc)

    # Sayfa saniyede 4 kez sorar: erişim günlüğünü doldurmasın
    logging.getLogger("aiohttp.access").addFilter(lambda k: "/konum/durum" not in k.getMessage())
    app.router.add_get("/konum", sayfa)
    app.router.add_get("/konum/durum", durum)
    app.router.add_post("/konum/komut", komut)
    app.router.add_get("/konum/surusler", surusler)
    app.router.add_get("/konum/surusler/{kimlik}", surus)
    app.router.add_get("/konum/harita", harita)
    app.on_startup.append(ac)
    app.on_cleanup.append(kapa)
