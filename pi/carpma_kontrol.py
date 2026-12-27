# -*- coding: utf-8 -*-
"""Çarpma sonrası kontrol: araç durur, dörtlüler yanar, direksiyon, teker ve sensörler adım adım denetlenir (../karakter-ve-defter.md § 4).

  * Çarpma olayı (olaylar.py) gazı koruma.kilitler üstünden keser: telefon, kol, misafir, yarış ve kendi giden kipler aynı kapıdan geçer.
    STOP, fren, ışıklar ve kamera çalışır. Kilit yalnız üç adım temiz çıkınca açılır; aracı kapatıp açmak onu atlatmaz (kalici.py).
  * Burası motoru hiç döndürmez. Tek hareketi direksiyon adımıdır: yalnız duran, açık ve STOP'a basılmamış araçta, sahibi başlatınca.
  * Bulunan kusur silinmez: onarılıp yeniden denenen adım kayda "onarıldı" diye geçer.
  * Çarpmadan önce de ölçmeyen sensör adımı düşürmez, listede öyle yazar; onun sınırları (kör yön, düşük tavan) zaten ayrıca geçerlidir."""
import logging
import math
import time

from kalici import Kalici

log = logging.getLogger("zifyr")

NEDEN = "çarpma sonrası kontrol bekleniyor"
ANAHTAR = "carpma"                       # koruma.kilitler anahtarı; Koruma._engel bunu unutma korumasına saymaz
ADIM = (("direksiyon", "Direksiyon"), ("teker", "Tekerler"), ("sensor", "Sensörler"))
HAREKET = ((0.4, 0.0), (1.4, 0.4), (2.4, -0.4), (3.0, 0.0))      # direksiyon: (şu ana kadar sn, komut). Hasarlı kol zorlanmasın diye uca gidilmez
IT_M, IT_SN = 0.20, 45.0                 # elle itilince ölçülmesi gereken yol; bekleme süresi
OLC_SN, SENSOR_VAR = 2.0, 0.5            # sensör dinleme süresi; okumaların en az bu kadarı ölçüm olmalı
SORU = {"direksiyon": "Ön tekerler sağa, sola ve ortaya takılmadan döndü mü?", "teker": "Dört teker sürtmeden ve yalpalamadan döndü mü?"}
KUSUR = {"direksiyon": "Direksiyon takılıyor ya da eksik dönüyor", "teker": "Teker sürtüyor ya da yalpalıyor"}
YON = {"on": "önden", "arka": "arkadan", "sag": "sağdan", "sol": "soldan"}
EN_COK = 60
# Hasar sayılmayan kodlar. Pil, şarj, Pi'nin beslemesi ve kumanda: kendi kilitleri ve ekranları var. Kart, park, yan ve düşme sensörü: listeye adıyla girer
SAYILMAZ = ("P-01", "P-04", "P-07", "U-030", "U-031", "U-032", "U-033", "C-02", "C-03", "C-06", "C-07", "C-08")
SERVO = "C-010"


def _sayi(x):
    return None if x is None else float(x)


def _denetle(v):
    b = v["bekleyen"]
    if b is not None:
        b = {"saat": _sayi(b["saat"]), "yon": b["yon"] if b["yon"] in YON else None, "hiz": float(b["hiz"]), "sayi": max(1, int(b["sayi"])), "onceki": [str(x) for x in b["onceki"]]}
    adim = {a: {"durum": x["durum"] if x["durum"] in ("temiz", "kusur") else None, "metin": str(x["metin"] or ""), "kusurlu": x["kusurlu"] is True}
            for a, x in v["adim"].items() if a in dict(ADIM)}
    return {"bekleyen": b, "adim": adim, "gecmis": [{"saat": _sayi(x["saat"]), "bitis": _sayi(x["bitis"]), "yon": x["yon"] if x["yon"] in YON else None, "hiz": float(x["hiz"]),
                                                    "sayi": int(x["sayi"]), "onarilan": [a for a in x["onarilan"] if a in dict(ADIM)]} for x in v["gecmis"]][-EN_COK:]}


def sensor_adlari(birimler):
    """{kimlik: "Ön sol"}: ad yönünden çıkar, aynı addan birkaç tane varsa numaralanır (Ozellik.swift ile aynı kural)."""
    ad = {}
    for k, u in birimler.items():
        c = math.cos(math.radians(u["a"]))
        ad[k] = ("Ön" if c >= 0.499 else "Arka" if c <= -0.499 else "Yan") + (" orta" if abs(u["r"]) < 0.01 else " sol" if u["r"] < 0 else " sağ")
    L = list(ad.values())
    say = {}
    for k, a in ad.items():
        if L.count(a) > 1:
            say[a] = say.get(a, 0) + 1
            ad[k] = f"{a} {say[a]}"
    return ad


class CarpmaKontrol:
    def __init__(self, pilot, dizin, dtc=None, sim=False, saat=time.monotonic, duvar=lambda: None):
        self.p, self.dtc, self.sim, self.saat, self.duvar = pilot, dtc or {}, sim, saat, duvar
        self.kayit = Kalici(dizin, "carpma_kontrol", _denetle)
        self.v = self.kayit.veri or {"bekleyen": None, "adim": {}, "gecmis": []}
        self.asama = None                                    # sürmekte olan adım: {"ne", "evre", "t", …}
        self.notu = None                                     # son adım neden yarıda kaldı
        self.dinleyen = []                                   # f(ad, kayıt): "carpma" | "bitti" (hayat defteri)
        self._goruntu = (None, set())                        # (an, o an bozuk olanlar) ve bir önceki: çarpma anındaki bozulma "önceden" sayılmasın
        self._once = set()
        self._bozuldu = False
        self._tak()
        self._kilitle()

    # ---- kilit ----
    @property
    def bekliyor(self):
        return self.v["bekleyen"] is not None

    def _kilitle(self):
        k = self.p.koruma.kilitler
        if self.bekliyor:
            k[ANAHTAR] = NEDEN
        else:
            k.pop(ANAHTAR, None)

    def _yaz(self):
        self.kayit.yaz(self.v)

    def olay(self, o):
        """Olay yolu: sürüş döngüsünde çağrılır, kısa sürer. Kapalı araca değen darbe sayılmaz (dörtlü kuralıyla aynı)."""
        if o["ad"] != "carpma" or o["evre"] == "bitti" or self.p.power.dark:
            return
        b, e = self.v["bekleyen"], o["ek"]
        hiz = float(e.get("hiz_degisimi_mps") or 0.0)
        if b:                                                # kontrol bitmeden yeniden çarptı: baştan
            b = {**b, "sayi": b["sayi"] + 1, "hiz": max(b["hiz"], hiz), "yon": e.get("yon") if hiz >= b["hiz"] else b["yon"]}
        else:
            b = {"saat": self.duvar(), "yon": e.get("yon"), "hiz": hiz, "sayi": 1, "onceki": sorted(self._once)}
        adim = {a: {**x, "durum": None, "metin": ""} for a, x in self.v["adim"].items()} if self.bekliyor else {}
        self.v = {**self.v, "bekleyen": b, "adim": adim}
        self.asama = self.notu = None
        self._kilitle()
        self.p.yumusak = time.monotonic() + 4.0              # motor kesilmeyecek kadar hafif çarpmada da araç frenleyip dursun
        self._yaz()
        self._duyur("carpma", b)

    def _duyur(self, ad, x):
        for f in self.dinleyen:
            try:
                f(ad, x)
            except Exception:
                log.exception("çarpma kontrolü dinleyicisi")

    # ---- adımlar ----
    def var(self, a):
        return a != "direksiyon" or self.p.cfg["drive"] == "car"

    def sira(self):
        """Yapılacak ilk adım ya da None (hepsi temiz)."""
        return next((a for a, _ in ADIM if self.var(a) and (self.v["adim"].get(a) or {}).get("durum") != "temiz"), None)

    def teker_olculur(self):
        return bool(self.p.cfg["donanim"]["teker_hizi"])

    def _odo(self):
        e = self.p.esp
        o = e.d.get("odo") if e is not None and e.fresh else None
        return float(o) if isinstance(o, (int, float)) and not isinstance(o, bool) and math.isfinite(o) else None

    def engel(self, a=None):
        """Adım neden başlayamaz ya da sürmekte olan neden bırakılmalı."""
        p, a = self.p, a or self.sira()
        if p.ariza:
            return "Araç donanımı açılmadı. Önce Tanılama’ya bak."
        if p.yardim.h.m["devrilme"].on:
            return "Araç devrik. Önce düzelt."
        if p.service:
            return "Önce bakım modunu kapat."
        if p.nobet and p.nobet.acik:
            return "Nöbet açık, önce onu kapat."
        if a != "teker" and abs(p.v) > 0.05:
            return "Araç hareket ediyor. Durunca başlat."
        if a == "direksiyon":
            if p.locked:
                return "STOP basılı. Tekerlerin dönmesi için sürüş ekranında START’a bas; motor kilitli kalır."
            if not p.power.drive_ok:
                return "Araç kapalı. Önce aç; motor kilitli kalır."
        return None

    def basla(self):
        """Sıradaki adımı başlatır. Dönüş: neden başlamadı ya da None."""
        a = self.sira()
        if not self.bekliyor or a is None:
            return "Bekleyen kontrol yok."
        if self.asama:
            return "Bir adım zaten sürüyor."
        if neden := self.engel(a) or ("Araç hareket ediyor. Durunca başlat." if abs(self.p.v) > 0.05 else None):
            return neden
        now, self.notu = self.saat(), None
        if a == "direksiyon":
            self.asama = {"ne": a, "evre": "hareket", "t": now}
        elif a == "teker":
            self.asama = {"ne": a, "evre": "it" if self.teker_olculur() else "soru", "t": now, "odo": None, "yol": 0.0}
        else:
            self.asama = {"ne": a, "evre": "olcuyor", "t": now, "n": 0, "iyi": {}}
        return None

    def iptal(self, neden=None):
        self.asama, self.notu = None, neden

    def cevap(self, tamam):
        s = self.asama
        if not s or s["evre"] != "soru" or not isinstance(tamam, bool):
            return "Şu an bir soru yok."
        self._sonuc(s["ne"], tamam, "" if tamam else KUSUR[s["ne"]])
        return None

    def _sonuc(self, a, temiz, metin=""):
        eski = self.v["adim"].get(a) or {}
        self.v = {**self.v, "adim": {**self.v["adim"], a: {"durum": "temiz" if temiz else "kusur", "metin": metin, "kusurlu": bool(eski.get("kusurlu")) or not temiz}}}
        self.asama = None
        log.warning("Çarpma sonrası kontrol, %s: %s", dict(ADIM)[a], "temiz" if temiz else metin)
        if self.sira() is None:
            self._bitir()
        self._yaz()

    def _bitir(self):
        b = self.v["bekleyen"]
        k = {"saat": b["saat"], "bitis": self.duvar(), "yon": b["yon"], "hiz": b["hiz"], "sayi": b["sayi"], "onarilan": [a for a, _ in ADIM if self.v["adim"].get(a, {}).get("kusurlu")]}
        self.v = {"bekleyen": None, "adim": {}, "gecmis": (self.v["gecmis"] + [k])[-EN_COK:]}
        self.p.birak = True                                  # basılı duran gaz aracı yürütmesin
        self.p.yardim.dortlu.neden.pop("carpma", None)
        self._kilitle()
        self.p.notice = ("Kontrol temiz, sürüş açıldı", time.monotonic())
        self._duyur("bitti", k)

    # ---- sensörler ----
    def bozuklar(self):
        """Şu an ölçmesi gerekip ölçmeyen parçalar: {ad: ne oldu}. Takılı olmayan ve kitin kapattığı parça sayılmaz."""
        p, L = self.p, {}
        kart = {}
        if p.zones:
            kart = {k: z["online"] for k, z in p.zones.z.items() if k in p.zones.beklenen}
            for k, acik in kart.items():
                if not acik:
                    L[{"F": "Ön kart", "M": "Ana kart", "R": "Arka kart"}[k]] = "Yanıt vermiyor"
        ad = sensor_adlari(p.sonar.units)
        for k, u in p.sonar.units.items():
            if u["st"] in ("fault", "lost", "absent"):
                L[f"Park sensörü, {ad[k].lower()}"] = {"fault": "Yanıt vermiyor", "absent": "Kart sensörü görmüyor"}.get(u["st"], "Veri gelmiyor")
        if not p.yardim.h.taze(self._imu_now()):
            L["Hareket sensörü"] = "Veri gelmiyor"
        if self.teker_olculur() and self._odo() is None:
            L["Teker hızı"] = "Veri gelmiyor"
        d = p.dusme.ozet(p)
        for y, yad in (("on", "ön"), ("arka", "arka")):
            if d and d[y]["st"] in ("fault", "lost", "absent", "yok"):
                L[f"Düşme sensörü, {yad}"] = "Veri gelmiyor"
        for x in p.zones.dtc_list() if p.zones else ():
            metin, sev = self.dtc.get(x["code"], (x["code"], "U"))
            if sev in "KU" and not x["code"].startswith(SAYILMAZ):
                L[metin] = f"Arıza kodu {x['code']}"
        return L

    @staticmethod
    def _imu_now():
        return time.monotonic()

    # ---- sürüş döngüsü ----
    def adim(self):
        now = self.saat()
        if not self.bekliyor:
            if self._goruntu[0] is None or now - self._goruntu[0] >= 1.0:
                self._once, self._goruntu = self._goruntu[1], (now, set(self.bozuklar()))
            return
        self._kilitle()
        s = self.asama
        if s is None:
            return
        self.p.koruma.unutma.etkin(self.p.koruma.saat())     # kontrol sürerken araç unutulmuş sayılmaz
        if neden := self.engel(s["ne"]):
            return self.iptal(neden)
        gecen = now - s["t"]
        if s["evre"] == "hareket" and gecen >= HAREKET[-1][0]:
            if self.p.zones and any(x["code"] == SERVO for x in self.p.zones.dtc_list()):
                self._sonuc("direksiyon", False, "Direksiyon servosu yanıt vermiyor")
            else:
                self.asama = {**s, "evre": "soru"}
        elif s["evre"] == "it":
            o = self._odo()
            if o is not None:
                if s["odo"] is not None and 0 <= o - s["odo"] < 1.0:
                    s["yol"] += o - s["odo"]
                s["odo"] = o
            if s["yol"] >= IT_M:
                self.asama = {**s, "evre": "soru"}
            elif gecen >= IT_SN:
                self._sonuc("teker", False, "Teker sensörü yol ölçmedi. Aracı itmediysen yeniden dene.")
        elif s["evre"] == "olcuyor":
            s["n"] += 1
            for ad, ne in self.bozuklar().items():
                s["iyi"][ad] = (s["iyi"].get(ad, (0, ""))[0] + 1, ne)
            if gecen >= OLC_SN:
                bozuk = {ad: ne for ad, (n, ne) in s["iyi"].items() if n > s["n"] * (1 - SENSOR_VAR)}
                yeni = {ad: ne for ad, ne in bozuk.items() if ad not in self.v["bekleyen"]["onceki"]}
                self.eski = sorted(set(bozuk) - set(yeni))
                self._sonuc("sensor", not yeni, "; ".join(f"{ad}: {ne}" for ad, ne in yeni.items()))

    def direksiyon(self, s):
        """Pilot'un son direksiyon değeri; yalnız hareket evresinde değişir."""
        a, p = self.asama, self.p
        if not a or a["evre"] != "hareket" or p.locked or not p.power.drive_ok or p.ariza:
            return s
        t = self.saat() - a["t"]
        return next((v for son, v in HAREKET if t < son), 0.0)

    def it(self):
        """Yalnız benzetim: araç elle itilmiş gibi yürür."""
        if not self.sim or not self.asama or self.asama["evre"] != "it":
            return "İtme yalnız benzetimde ve teker adımında çalışır."
        self.p.v = 0.8
        return None

    eski = ()                                                # son sensör adımında çarpmadan önce de bozuk olanlar

    def _tak(self):
        """Pilot'un döngüsüne ve direksiyon çıkışına tek noktadan bağlanır (surus_pin.py ile aynı yol)."""
        yr = self.p.yardim
        adim, yon = yr.adim, yr.direksiyon

        def a(now, dt, p):
            adim(now, dt, p)
            try:
                self.adim()
            except Exception:                                # kilit durur: hata sürüşü açamaz
                if not self._bozuldu:
                    self._bozuldu = True
                    log.exception("Çarpma sonrası kontrol")
                self.asama = None
        yr.adim, yr.direksiyon = a, lambda s: self.direksiyon(yon(s))

    # ---- ekran ----
    def telemetri(self):
        b = self.v["bekleyen"]
        if not b:
            return None
        a = self.sira()
        return {"adim": a, "ad": dict(ADIM).get(a), "biten": sum(1 for x, _ in ADIM if (self.v["adim"].get(x) or {}).get("durum") == "temiz"), "toplam": sum(self.var(x) for x, _ in ADIM)}

    def ozet(self):
        b, s, now, sira = self.v["bekleyen"], self.asama, self.saat(), self.sira()
        adim = []
        for a, ad in ADIM if b else ():
            x = self.v["adim"].get(a) or {}
            durum = "yok" if not self.var(a) else "simdi" if s and s["ne"] == a else x.get("durum") or ("sirada" if a == sira else "bekliyor")
            adim.append({"id": a, "ad": ad, "durum": durum, "metin": x.get("metin") or "", "onceki": list(self.eski) if a == "sensor" and durum in ("temiz", "kusur") else []})
        return {"sim": bool(self.sim), "bekleyen": b and {**{k: b[k] for k in ("saat", "yon", "hiz", "sayi")}, "yonAd": YON.get(b["yon"])}, "adimlar": adim, "sira": sira if b else None,
                "asama": s and {"ne": s["ne"], "evre": s["evre"], "yol": round(min(1.0, s.get("yol", 0.0) / IT_M), 2), "soru": SORU.get(s["ne"]) if s["evre"] == "soru" else None,
                                "kalan": round(max(0.0, {"hareket": HAREKET[-1][0], "it": IT_SN, "olcuyor": OLC_SN}.get(s["evre"], 0.0) - (now - s["t"])), 1)},
                "engel": self.engel(sira) if b and not s else None, "notu": self.notu, "tekerVar": self.teker_olculur(),
                "gecmis": [{**x, "yonAd": YON.get(x["yon"])} for x in reversed(self.v["gecmis"])][:12], "yazHata": self.kayit.hata is not None, "bozuk": self.kayit.durum == "bozuk"}


def kur(app, pilot, cfg, sim, dtc):
    """build_app'ten, arac_sagligi.kur'dan sonra. Hareket sensörü ya da sürüş kartı olmayan araçta hiçbir şey eklemez."""
    import asyncio
    from pathlib import Path

    from aiohttp import web

    from arac_sagligi import uc_kur
    from bakim_web import BASLIK, sahip_mi
    from olcum_kaydi import klasor
    if not pilot.oz["carpma_kontrol"]["acik"] or pilot.koruma is None:
        return None
    duvar = lambda: q.simdi() if (q := getattr(getattr(pilot.bakim, "kullanim", None), "saat", None)) else None      # noqa: E731
    k = pilot.carpma = CarpmaKontrol(pilot, klasor(bool(sim)).parent, dtc, bool(sim), duvar=duvar)
    birak = pilot.yardim.olaylar.abone(k.olay)
    oku = pilot.telemetry
    pilot.telemetry = lambda: {**oku(), "carpma": k.telemetri()}
    uc = uc_kur(app, k.ozet)

    async def is_(d, r):
        ne = d.get("is")
        if ne == "basla":
            return k.basla()
        if ne == "cevap":
            return k.cevap(d.get("tamam"))
        if ne == "iptal":
            k.iptal()
            return None
        if ne == "it":
            return k.it()
        return "İstek anlaşılmadı."

    async def sayfa(request):
        if not sahip_mi(request):
            return web.FileResponse(Path(__file__).resolve().parent / "static" / "bakim-kapali.html", status=403, headers=BASLIK)
        return web.FileResponse(Path(__file__).resolve().parent / "static" / "carpma.html", headers=BASLIK)

    async def kapat(app):
        birak()
        await asyncio.get_running_loop().run_in_executor(None, k.kayit.kapat)
    app.router.add_get("/carpma", sayfa)
    app.router.add_get("/api/carpma", uc(None, govde=False))
    app.router.add_post("/api/carpma", uc(is_))
    app.on_cleanup.append(kapat)
    return k
