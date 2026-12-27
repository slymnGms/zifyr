"""Kara kutuyu araca bağlar: Pilot'tan ölçüm alır, olayı algılar, kamera karelerini tampona koyar, /kayit adreslerini sunar.
zifyr.py yalnız kur() ve KayitBag.adim() çağırır. Yazma ve dosya biçimi: kara_kutu.py."""
import asyncio
import collections
import copy
import csv
import io
import json
import logging
import math
import re
import tempfile
import threading
import time
import zipfile
from pathlib import Path

import kara_kutu as kk
import kayit_aktar
from olaylar import OLAYLAR

log = logging.getLogger("zifyr")
YON = {"on": "Önden", "arka": "Arkadan", "sol": "Soldan", "sag": "Sağdan"}
KIMLIK = re.compile(r"^(sd|usb)-(\d{1,6})$")


def ayarla(cfg):
    """config.json → kayit, varsayılanların üstüne."""
    c = copy.deepcopy(kk.VARSAYILAN)
    for k, v in (cfg.get("kayit") or {}).items():
        if isinstance(v, dict) and isinstance(c.get(k), dict):
            c[k].update({a: b for a, b in v.items() if not a.startswith("_")})
        elif not k.startswith("_"):
            c[k] = v
    return c


class OlayAlgila:
    """Ölçümden olay çıkarır. Her olay bir kez bildirilir; koşul bitince yeniden kurulur."""

    def __init__(self, c, t0):
        self.c, self.t0 = c, t0
        self.gecmis = []                                     # tekerlek hızı, son 0,15 sn
        self.carpma_t = -1e9
        self.aday, self.darbe = None, []                     # ani duran teker: (t, önceki hız, sonraki hız); son 0,3 sn'nin darbeleri
        self.yatik_t = None
        self.yatik = self.yol_yatik = self.acil = self.kilitli = False
        self.kodlar, self.kod_t = None, {}

    def adim(self, t, d, onem):
        """d: ornek_al çıktısı; onem: {kod: K | U | B}. Dönüş: [(tür, açıklama, kod)]"""
        c, out = self.c, []
        # Çarpma: yatay ivme tepesi ya da tekerleğin frenin yapabileceğinden hızlı durması
        g = d.get("gt")
        v = abs(d["v"]) if d.get("kay") == "wheel" else None
        self.gecmis = [x for x in self.gecmis if t - x[0] <= 0.15] + ([(t, v)] if v is not None else [])
        ivme = 0.0
        if len(self.gecmis) > 1 and t - self.gecmis[0][0] >= 0.09:
            ivme = (self.gecmis[0][1] - v) / (t - self.gecmis[0][0]) if v is not None else 0.0
        vurus = f"{g:.1f} g".replace(".", ",") if g is not None and g >= c["carpma_g"] else "Teker aniden durdu" if self._teker_durdu(t, v, g, ivme) else None
        if vurus:
            if t - self.carpma_t > 2.0:
                out.append(("carpma", vurus, None))
            self.carpma_t = t
        # Devrilme: eğim ya da yana yatma sınırın üstünde, bir süre
        egim = [abs(d[k]) for k in ("pitch", "roll") if d.get(k) is not None]
        if egim and max(egim) >= c["devrilme_deg"]:
            self.yatik_t = t if self.yatik_t is None else self.yatik_t
            if not self.yatik and t - self.yatik_t >= c["devrilme_s"]:
                self.yatik = True
                if not self.yol_yatik:
                    out.append(("devrilme", f"{max(egim):.0f}° yattı", None))
        elif not egim or max(egim) < c["devrilme_deg"] - 15:
            if self.yatik:
                self.yol_yatik = False
            self.yatik_t, self.yatik = None, False
        # Acil durdurma: kartların acil durdurması ya da araç giderken STOP
        if d.get("acil") and not self.acil:
            out.append(("acil", "Acil durdurma", None))
        elif d.get("kl") and not self.kilitli and abs(d["v"]) >= c["stop_mps"]:
            out.append(("acil", "Giderken STOP’a basıldı", None))
        self.acil, self.kilitli = bool(d.get("acil")), bool(d.get("kl"))
        # Yeni hata kodu: açılışta kartlar bağlanırken görünenler taban sayılır
        simdi = set(d.get("kod") or [])
        if self.kodlar is None or t - self.t0 < c["acilis_s"]:
            self.kodlar = simdi
        for k in sorted(simdi - self.kodlar):
            if onem.get(k, "U") in c["kod_onem"] and t - self.kod_t.get(k, -1e9) > c["kod_ara_s"]:
                out.append(("kod", None, k))
        for k in simdi:
            self.kod_t[k] = t
        self.kodlar = simdi
        return out

    def _teker_durdu(self, t, v, g, ivme):
        """Teker, frenin yapabileceğinden hızlı durdu mu? Tek başına hız düşüşü yetmez, ikisi de aranır:
          * hız düşük kalmalı: atlanan bir darbe ya da geç okunan sayaç hızı bir iki ölçüm düşürür, sonra eski değerine döner;
          * ivmeölçer varsa gövde de vurulmuş olmalı: tam frende kilitlenen teker de aniden durur ama gövde en çok ≈ 1 g yavaşlar."""
        c = self.c
        self.darbe = [x for x in self.darbe if t - x[0] <= 0.3] + ([(t, g)] if g is not None else [])
        if v is None:
            self.aday = None
        elif self.aday is None:
            if ivme >= c["ani_dur_mps2"]:
                self.aday = (t, self.gecmis[0][1], v)
        elif v > (self.aday[1] + self.aday[2]) / 2:
            self.aday = None                                 # hız geri geldi: teker hiç durmamış
        elif t - self.aday[0] >= c["teker_onay_s"] - 1e-6:
            self.aday = None
            return not self.darbe or max(x[1] for x in self.darbe) >= c["teker_g"]
        return False

    def yoldan(self, o):
        """Olay yolundan (olaylar.py) gelen çarpma ve devrilme. Kendi algılamasıyla aynı olay ikinci kez sayılmaz.
        Öbür adlar (patinaj, yokuş, sınır…) kayıt açmaz. Dönüş: (tür, açıklama, kod) ya da None"""
        ek = o.get("ek") or {}
        if o["ad"] == "carpma" and o["evre"] != "bitti":
            yeni = abs(o["t"] - self.carpma_t) > 2.0
            self.carpma_t = max(self.carpma_t, o["t"])
            yon, dv = YON.get(ek.get("yon")), ek.get("hiz_degisimi_mps")
            metin = ", ".join(x for x in (yon, f"hız değişimi {dv:.1f} m/sn".replace(".", ",") if isinstance(dv, (int, float)) else None) if x)
            return ("carpma", metin or None, None) if yeni else None
        if o["ad"] == "devrilme":
            yeni = o["evre"] != "bitti" and not (self.yatik or self.yol_yatik)
            self.yol_yatik = o["evre"] == "basladi"
            return ("devrilme", f"{o['siddet'] * 180:.0f}° yattı", None) if yeni else None
        return None


class KayitBag:
    def __init__(self, kutu, c, t0):
        self.kutu, self.c = kutu, c
        self.algi = OlayAlgila(c["olay"], t0)
        self.sonraki = self.yavas_t = 0.0
        self.yavas = {}
        self.metin, self.onem = {}, {}
        self.sakla_ek = None                                 # Sakla'ya basılınca ayrıca çağrılır (cekim_bag.py: akıcı video)
        self.yol = collections.deque(maxlen=50)              # olay yolundan gelenler; yayınlayanı bekletmez, adim() boşaltır

    # ---- sürüş döngüsü (50 Hz): dosya yok, bekleme yok ----
    def adim(self, now, p):
        if now < self.sonraki:
            return
        self.sonraki = now + 1.0 / self.c["olcum_hz"] - 0.005
        try:
            d = self.ornek_al(now, p)
            while self.yol:
                o = self.yol.popleft()
                e = self.algi.yoldan(o)
                if e:
                    self.kutu.olay(e[0], o["t"], e[1])
            self.kutu.ornek(now, d)
            for tur, metin, kod in self.algi.adim(now, d, self.onem):
                self.kutu.olay(tur, now, metin or self.metin.get(kod), kod)
        except Exception:                                    # kayıt yan iştir: hata sürüş döngüsünü durdurmaz
            log.exception("Kara kutu: ölçüm alınamadı")
            self.sonraki = now + 5.0

    def sakla(self, now=None):
        self.kutu.olay("elle", time.monotonic() if now is None else now, "Sen sakladın")
        if self.sakla_ek:
            self.sakla_ek(now)

    def _kodlar(self, p):
        """Etkin kodlar: kartlardan gelenler + Pi'nin ölçtükleri (surus-tani.js ile aynı kural)."""
        ks = list(p.zones.dtc_list()) if p.zones else []
        var = {k["code"] for k in ks}
        isi = self.yavas.get("sp")
        for kosul, kod, yazi, sev in ((p.battery.state == "cutoff", "P-011", "Batarya kritik", "K"), (p.battery.state == "low", "P-010", "Batarya düşük", "U"),
                                      (isi is not None and isi > 80, "P-041", "Pi sıcak (> 80 °C)", "U")):
            if kosul and kod not in var:
                ks.append({"code": kod, "text": yazi, "sev": sev})
        for k in ks:
            self.metin[k["code"]], self.onem[k["code"]] = k["text"], k["sev"]
        return sorted({k["code"] for k in ks})

    def ornek_al(self, now, p):
        r = lambda x, n=2: None if x is None or not math.isfinite(x) else round(x, n)   # noqa: E731
        b = p.battery
        if now - self.yavas_t >= 0.5:                        # yavaş değişenler saniyede iki kez
            self.yavas_t = now
            y = {"sp": _pi_isi()}
            t = b.ina.batt_temp() if hasattr(b.ina, "batt_temp") and not b.sim else None
            y["sb"] = r(t, 1)
            if p.zones:
                y["sk"] = [z["temp"] if z["online"] else None for z in p.zones.z.values()]
            self.yavas = y
            self.yavas["kod"] = self._kodlar(p)
        taze = b.v is not None and now - b._t_prev < 2.0      # INA susunca eski değer kaydedilmez
        fren = p.pa.brake if p.assist else 0.0
        if p.out_t < 0 and p.esc_fwd and p.v > 0.03:
            fren = max(fren, -p.out_t)
        d = {"v": r(p.v), "kay": p.speed_src, "gi": r(p.inp["t"]), "g": r(max(0.0, p.out_t) if p.esc_fwd else p.out_t, 3), "fr": r(fren),
             "d": r(math.degrees(p.out_s * math.radians(p.cfg["geometry"]["max_steer_deg"])), 1), "as": p.pa.stage, "mod": p.mode_i,
             "kl": p.locked, "acil": bool(p.zones and "acil durdurma" in " ".join(p.zone_hold)),
             "u": [r(u["d"]) if u["st"] == "ok" else 0 if u["st"] == "near" else None if u["st"] == "clear" else -1 for u in p.sonar.units.values()],
             "e": r(b.v) if taze else None, "i": r(b.a) if taze else None, "pc": b.pct if taze else None,
             "hc": [r(x) for x in b.cells] if taze and b.cells else None, **self.yavas}
        if p.on_goz and (gor := p.on_goz.etiket()) is not None:      # önde görülenler: yalnız tür ve yolda mı; görüntü değil
            d["gor"] = gor
        if p.asistan and (ka := p.asistan.kacis.kayit()):    # engelden geçme: [durum, yan, kayma, sol ve sağ boşluk, çizgiden sapma, yön, direksiyon]
            d["ka"] = ka
        if p.esp and p.esp.fresh:
            n = p.esp.d
            for k in ("ax", "ay", "az", "gx", "gy", "gz", "pitch", "roll", "gt"):
                if isinstance(n.get(k), (int, float)) and (k != "gt" or "ax" in n):
                    d[k] = r(n[k])
            if n.get("fix") and n.get("lat") is not None:
                d.update(lat=r(n["lat"], 7), lon=r(n["lon"], 7))
            d["sat"] = n.get("sats")
        return d

    # ---- kameralar: her biri kendi iş parçacığında, sürüşten bağımsız ----
    def kamera(self, yon, cam, hz):
        if cam is None or hz <= 0:
            return
        def kos():
            son, t_son = None, 0.0
            while not self.kutu.kapaniyor:
                f = cam.wait(1.0)
                now = time.monotonic()
                if f is None or f is son:
                    time.sleep(0.02)
                    continue
                son = f
                if now - t_son >= 1.0 / hz - 0.01:
                    t_son = now
                    self.kutu.goruntu(yon, now, f)
        threading.Thread(target=kos, name=f"kayit-{yon}", daemon=True).start()


def _pi_isi():
    try:
        return round(int(Path("/sys/class/thermal/thermal_zone0/temp").read_text()) / 1000, 1)
    except (OSError, ValueError):
        return None


# --- Okuma ---------------------------------------------------------------------
TEK = ["v", "gi", "g", "fr", "d", "e", "i", "pc", "sp", "sb", "ax", "ay", "az", "gx", "gy", "gz", "pitch", "roll", "gt", "lat", "lon", "sat"]
KACIS = ("kacis", "kacis_yan", "kacis_kayma_m", "kacis_bosluk_sol_m", "kacis_bosluk_sag_m", "kacis_sapma_m", "kacis_yon_derece", "kacis_direksiyon")
DIZI = {"u": 12, "hc": 3, "sk": 3}
CSV_AD = {"v": "hiz_mps", "gi": "gaz_istek", "g": "gaz", "fr": "fren", "d": "direksiyon_derece", "e": "gerilim_v", "i": "akim_a", "pc": "pil_yuzde", "sp": "pi_c",
          "sb": "pil_c", "ax": "ivme_x_g", "ay": "ivme_y_g", "az": "ivme_z_g", "gx": "donme_x_dps", "gy": "donme_y_dps", "gz": "donme_z_dps", "pitch": "egim_derece",
          "roll": "yatma_derece", "gt": "darbe_g", "lat": "enlem", "lon": "boylam", "sat": "uydu"}


def veri_oku(yol):
    """Ekran için: olaylar, sütun sütun ölçümler, kare zamanları. Zaman 0 = ilk olay."""
    b, z, _ = kk.ozet_oku(yol)
    t0 = z["olay"][0][0] if z["olay"] else z["t0"] or 0
    t, s, kare, son_kod = [], {k: [] for k in (*TEK, *DIZI, "kod", "as", "gor")}, [], None
    with open(yol, "rb") as f:
        for tip, tt, v, yer in kk.tara(f):
            if tip == "O":
                d = json.loads(v)
                t.append(round(tt - t0, 2))
                for k in s:
                    s[k].append(d.get(k))
            elif tip in "GA":
                kare.append([round(tt - t0, 2), "on" if tip == "G" else "arka", yer])
    kodlar = []                                              # kod değişimleri: [t, açılanlar, kapananlar]
    for tt, k in zip(t, s.pop("kod")):
        k = set(k or [])
        if son_kod is not None and k != son_kod:
            kodlar.append([tt, sorted(k - son_kod), sorted(son_kod - k)])
        elif son_kod is None:
            kodlar.append([tt, sorted(k), []])
        son_kod = k
    s = {k: x for k, x in s.items() if any(y is not None for y in x)}
    return {"t": t, "s": s, "kare": kare, "kodlar": kodlar, "olaylar": [{"t": round(tt - t0, 2), **e} for tt, e in z["olay"]]}


def kare_oku(yol, yer):
    with open(yol, "rb") as f:
        f.seek(yer)
        im, tip, n, _t, _crc = kk.BAS.unpack(f.read(kk.BAS.size))
        if im != b"ZK" or tip not in (b"G", b"A") or n > kk.EN_BUYUK:
            raise ValueError("kare yok")
        return f.read(n)


def zip_doldur(zp, yol, on=""):
    """Bir kaydı açık zip'e yazar: olcum.csv (Excel / Numbers), olaylar.txt ve kare kare JPEG görüntüler. Üreteç: her çerçeveden sonra durur."""
    b, z, _ = kk.ozet_oku(yol)
    t0 = z["olay"][0][0] if z["olay"] else z["t0"] or 0
    with open(yol, "rb") as g:
        m = io.StringIO()
        w = csv.writer(m, delimiter=";")
        w.writerow(["saniye", *(CSV_AD[k] for k in TEK), *(f"mesafe_{i + 1}_m" for i in range(12)), *(f"hucre_{i + 1}_v" for i in range(3)),
                    "on_kart_c", "ana_kart_c", "arka_kart_c", "asistan", "kodlar", "gorulen", *KACIS])
        h = lambda x: "" if x is None else str(x).replace(".", ",")   # noqa: E731
        for tip, tt, v, _y in kk.tara(g, kare=True):
            if tip == "O":
                d = json.loads(v)
                w.writerow([h(round(tt - t0, 2)), *(h(d.get(k)) for k in TEK), *(h(x) for k, n in DIZI.items() for x in ((d.get(k) or []) + [None] * n)[:n]),
                            d.get("as"), " ".join(d.get("kod") or []), d.get("gor"), *(h(x) for x in d.get("ka") or [None] * len(KACIS))])
            elif tip in "GA":
                zp.writestr(f"{on}goruntu/{'on' if tip == 'G' else 'arka'}_{(tt - t0) + 1000:08.2f}.jpg", v)
            yield
        zp.writestr(on + "olcum.csv", "\ufeff" + m.getvalue(), zipfile.ZIP_DEFLATED)
        yaz = ["Zifyr sürüş kaydı", "Zaman 0, ilk olaydır. Görüntü adındaki sayı 1000 + saniyedir (1000 = olay anı).",
               "Mesafe: metre; boş = engel yok, 0 = çok yakın, -1 = ölçüm yok.", ""]
        yaz += [f"{tt - t0:+.1f} sn  {e['ad']}  {e.get('kod') or ''} {e.get('metin') or ''}".replace(".", ",") for tt, e in z["olay"]]
        zp.writestr(on + "olaylar.txt", "\ufeff" + "\r\n".join(yaz), zipfile.ZIP_DEFLATED)


def zip_yap(yol):
    """Tek kaydın telefonda açılan paketi. Dönüş: geçici dosya."""
    f = tempfile.TemporaryFile()
    with zipfile.ZipFile(f, "w", zipfile.ZIP_STORED) as zp:
        for _ in zip_doldur(zp, yol):
            pass
    return f


# --- Web -------------------------------------------------------------------------
def web_kur(app, bag):
    """Adresler tek önek altında: /kayit/… (misafir kısıtı gibi kurallar öneke bakabilir)."""
    from aiohttp import web
    kutu = bag.kutu

    async def is_(f, *a):
        return await asyncio.get_running_loop().run_in_executor(None, f, *a)

    def bul(kimlik):
        m = KIMLIK.match(kimlik)
        depo = kutu.depo(m[1]) if m else None
        return (depo, int(m[2])) if depo and depo.hazir() else None

    def coz(req):
        c = bul(req.match_info["id"])
        if not c:
            raise web.HTTPNotFound(text="Kayıt bulunamadı")
        return c

    async def yol(req):
        depo, no = coz(req)
        d = await is_(depo.bul, no)
        if not d:
            raise web.HTTPNotFound(text="Kayıt bulunamadı")
        return d

    async def guvenli(f, *a):
        try:
            return await is_(f, *a)
        except (OSError, ValueError, KeyError) as exc:
            log.warning("Kara kutu: kayıt okunamadı (%s)", exc)
            raise web.HTTPServiceUnavailable(text="Kayıt okunamadı")

    def emir(req):
        # Başka bir sitenin formu bu başlığı ekleyemez: yerel ağdaki araca dışarıdan silme isteği gönderilemesin
        if req.headers.get("X-Zifyr") != "1":
            raise web.HTTPForbidden(text="İzin yok")

    async def liste(req):
        def f():
            return [x for d in (kutu.usb, kutu.sd) if d and d.hazir() for x in d.liste()]
        ks = await guvenli(f)
        ks.sort(key=lambda x: (x["zaman"] or 0, x["id"]), reverse=True)
        r = web.json_response({"durum": kutu.durum(), "kayitlar": ks, "once": bag.c["once_s"], "sonra": bag.c["sonra_s"]})
        r.headers["Cache-Control"] = "no-store"
        return r

    async def veri(req):
        d = await yol(req)
        r = web.json_response(await guvenli(veri_oku, d[2]))
        r.enable_compression()
        return r

    async def kare(req):
        d = await yol(req)
        v = await guvenli(kare_oku, d[2], int(req.match_info["yer"]))
        return web.Response(body=v, content_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})

    async def indir(req):
        d = await yol(req)
        f = await guvenli(zip_yap, d[2])
        try:
            boy = await is_(f.seek, 0, 2)
            f.seek(0)
            r = web.StreamResponse(headers={"Content-Type": "application/zip", "Content-Length": str(boy),
                                            "Content-Disposition": f'attachment; filename="zifyr-{d[0]:06d}-{d[1]}.zip"'})
            await r.prepare(req)
            while p := await is_(f.read, 1 << 18):
                await r.write(p)
            return r
        finally:
            f.close()

    async def islem(req):
        emir(req)
        ad = req.match_info["is"]
        depo, no = coz(req)
        kw = {"yer": depo.ad, "no": no}
        if ad == "yildiz":
            kw["acik"] = req.query.get("acik") == "1"
        return await yaptir(ad, kw)

    async def yaptir(ad, kw):
        try:
            tamam = await is_(lambda: kutu.iste(ad, 35.0 if ad == "cikar" else 10.0, **kw))
        except TimeoutError:
            raise web.HTTPServiceUnavailable(text="Bellek yanıt vermiyor")
        except OSError as exc:
            log.warning("Kara kutu: işlem olmadı (%s)", exc)
            raise web.HTTPServiceUnavailable(text="Belleğe yazılamadı")
        return web.json_response({"tamam": bool(tamam), "durum": kutu.durum()}, status=200 if tamam else 409)

    async def cikar(req):
        emir(req)
        return await yaptir("cikar", {})

    async def sakla(req):
        emir(req)
        bag.sakla()
        return web.json_response({"tamam": True})

    kayit_aktar.web_kur(app, bag, zip_doldur, bul)
    app.router.add_get("/kayit/liste", liste)
    app.router.add_post("/kayit/sakla", sakla)
    app.router.add_post("/kayit/bellek/cikar", cikar)
    app.router.add_get("/kayit/{id}/veri", veri)
    app.router.add_get(r"/kayit/{id}/kare/{yer:\d+}", kare)
    app.router.add_get("/kayit/{id}/indir", indir)
    app.router.add_post("/kayit/{id}/{is:sil|geri|yildiz}", islem)


def kur(cfg, sim=False, kok=None, olaylar=OLAYLAR):
    """KayitBag ya da None (config.json → kayit.acik: false). Benzetimde geçici klasör kullanılır; içinde usb/ klasörü varsa bellek takılı sayılır."""
    c = ayarla(cfg)
    if not c["acik"]:
        return None
    if sim:
        kok = Path(kok or Path(tempfile.gettempdir()) / "zifyr-benzetim-kayit")
        c["sd"]["klasor"] = kok / "sd"
    sd = kk.Depo("sd", c["sd"]["klasor"], c["sd"]["kota_mb"], c["sd"]["bos_birak_mb"])
    usb = kk.UsbDepo(c["usb"], klasor=kok / "usb" if sim else None) if c["usb"]["acik"] else None
    bag = KayitBag(kk.KaraKutu(c, sd, usb), c, time.monotonic())
    olaylar.abone(bag.yol.append)
    return bag
