# -*- coding: utf-8 -*-
"""Aracın hayat defteri: toplam yol, ilkler, en iyi tur, çarpma ve onarımlar, her ay için tek kart (../karakter-ve-defter.md § 5).

Yeni ölçüm yapmaz, var olan kayıtları okur: yol ve süre kullanım sayacından, en yüksek hız sürüş özetinden, tur tur sayacından, çarpma ve onarım
çarpma kontrolünden, bakım bakım defterinden. Yalnız başka yerde durmayanı saklar: ilklerin günü, en iyi tur, ay toplamları.

  * Araçta kalır: hiçbir yere gönderilmez, konum ve ad içermez, yalnız sahibine açıktır.
  * Silinince defter sıfırdan başlar. Kullanım sayacı, bakım defteri ve çarpma kaydı kendi yerlerinde durur (bakım zamanı şaşmasın).
  * Saat ayarlı değilken geçen yol toplamda vardır, ay kartına saat öğrenilince işlenir; öğrenilmeden araç kapanırsa hiçbir aya yazılmaz."""
import logging
import re
import time

from kalici import Kalici

log = logging.getLogger("zifyr")

HIZ20 = 20 / 3.6
# kimlik: (ad, eşik türü, eşik)
ILK = (("surus", "İlk sürüş", "m", 10), ("km1", "İlk kilometre", "m", 1000), ("km10", "İlk 10 kilometre", "m", 10_000), ("km100", "İlk 100 kilometre", "m", 100_000),
       ("hiz20", "İlk kez 20 km/sa", "hiz", HIZ20), ("tur", "İlk tur", None, 0), ("carpma", "İlk çarpma", None, 0), ("onarim", "İlk onarım", None, 0))
AY = re.compile(r"\d{4}-(?:0[1-9]|1[0-2])")
SAYI = ("m", "sn", "surus", "tur", "carpma", "onarim")
EN_COK_AY, SURUS_M = 60, 10              # beş yıl; bundan kısa hareket sürüş sayılmaz
ADIM_SN, YAZ_SN = 1.0, 60.0


def bos():
    return {**dict.fromkeys(SAYI, 0), "hiz": 0.0, "enIyi": None}


def _t(x):
    return None if x is None else float(x)


def _ay_denetle(a):
    return {**{k: max(0, (float if k in ("m", "sn") else int)(a[k])) for k in SAYI}, "hiz": max(0.0, float(a["hiz"])), "enIyi": None if a["enIyi"] is None else int(a["enIyi"])}


def _denetle(v):
    return {"bas": _t(v["bas"]), "taban": {k: float(v["taban"][k]) for k in ("m", "sn")}, "bakim": int(v["bakim"]), "gorulen": v["gorulen"] if v["gorulen"] and AY.fullmatch(v["gorulen"]) else None,
            "ilk": {k: _t(v["ilk"][k]) for k, *_ in ILK if k in v["ilk"]}, "tur": None if v["tur"] is None else {"ms": int(v["tur"]["ms"]), "saat": _t(v["tur"]["saat"])},
            "hiz": max(0.0, float(v["hiz"])), "toplam": {k: max(0, int(v["toplam"][k])) for k in ("surus", "tur", "carpma", "onarim")},
            "ay": {k: _ay_denetle(a) for k, a in sorted(v["ay"].items()) if AY.fullmatch(k)}}


def ay_adi(t):
    """Aracın yerel saatine göre "2026-12"."""
    return time.strftime("%Y-%m", time.localtime(t))


class HayatDefteri:
    def __init__(self, pilot, dizin, duvar=lambda: None):
        self.p, self.duvar = pilot, duvar
        self.kayit = Kalici(dizin, "hayat_defteri", _denetle)
        self.v = self.kayit.veri or self._yeni(ilk_kurulum=True)
        self.bekleyen = bos()                                # saat öğrenilene kadar
        self._son = self._yaz_t = None
        self._m = self._sn = self._no = None
        self._surus_m, self._surus_sayildi = 0.0, False
        self._tur_n, self._tur_oturum = 0, None
        self._kirli = self._hata = False

    def _sayac(self):
        k = getattr(self.p.bakim, "kullanim", None)
        return (k.d["yol_m"], k.d["surus_sn"]) if k else (0.0, 0.0)

    def _bakim(self):
        """Yapılan ve geri alınmayan bakım işleri."""
        t = getattr(self.p.bakim, "takip", None)
        return [x for x in t.gecmis if x["geri"] is None] if t else []

    def _yeni(self, ilk_kurulum=False):
        """Boş defter. İlk kurulumda o güne kadarki yol sayılır; günü bilinmeyen ilkler günsüz yazılır. Silince taban bugünkü sayaçtır."""
        m, sn = self._sayac()
        b = self._bakim()
        return {"bas": self.duvar(), "taban": {"m": 0.0, "sn": 0.0} if ilk_kurulum else {"m": m, "sn": sn}, "bakim": 0 if ilk_kurulum else max((x["no"] for x in b), default=0), "gorulen": None,
                "ilk": {k: None for k, _, tur, esik in ILK if ilk_kurulum and tur == "m" and m >= esik}, "tur": None, "hiz": 0.0, "toplam": dict.fromkeys(("surus", "tur", "carpma", "onarim"), 0), "ay": {}}

    # ---- yazma ----
    def _ay(self):
        """Olayların yazılacağı ay; saat bilinmiyorsa bekleyen kova."""
        t = self.duvar()
        if t is None:
            return self.bekleyen
        a = self.v["ay"].setdefault(ay_adi(t), bos())
        b, self.bekleyen = self.bekleyen, bos()
        for k in SAYI:
            a[k] += b[k]
        a["hiz"] = max(a["hiz"], b["hiz"])
        a["enIyi"] = min((x for x in (a["enIyi"], b["enIyi"]) if x is not None), default=None)
        while len(self.v["ay"]) > EN_COK_AY:
            del self.v["ay"][min(self.v["ay"])]
        return a

    def _ilk(self, k):
        if k not in self.v["ilk"]:
            self.v["ilk"][k] = self.duvar()

    def say(self, k):
        self._ay()[k] += 1
        self.v["toplam"][k] += 1
        self._kirli = True
        if k in ("tur", "carpma", "onarim"):
            self._ilk(k)

    def carpma(self, ad, x):
        """carpma_kontrol.dinleyen"""
        if ad == "carpma":
            self.say("carpma")
        else:
            for _ in x["onarilan"]:
                self.say("onarim")

    # ---- sürüş döngüsü ----
    def adim(self, now):
        """Sürüş döngüsünde; işi saniyede bir yapar. Hatası sürüşü durdurmaz."""
        if self._son is not None and now - self._son < ADIM_SN:
            return
        self._son = now
        try:
            self._adim()
            if self._kirli and (self._yaz_t is None or now - self._yaz_t >= YAZ_SN or abs(self.p.v) < 0.05 and now - self._yaz_t >= 10):
                self._yaz_t = now
                self.yaz()
        except Exception:
            if not self._hata:
                self._hata = True
                log.exception("Hayat defteri: kayıt tutulamadı")

    def yaz(self):
        self._kirli = False
        self.kayit.yaz(self.v)

    def _adim(self):
        m, sn = self._sayac()
        if self._m is not None and (m > self._m or sn > self._sn):
            a = self._ay()
            a["m"] += max(0.0, m - self._m)
            a["sn"] += max(0.0, sn - self._sn)
            self._surus_m += max(0.0, m - self._m)
            self._kirli = True
        self._m, self._sn = m, sn
        toplam = m - self.v["taban"]["m"]
        for k, _, tur, esik in ILK:
            if tur == "m" and toplam >= esik:
                self._ilk(k)
        s = self.p.surus
        if s:
            if s.n != self._no:                              # START: yeni sürüş
                self._no, self._surus_m, self._surus_sayildi = s.n, 0.0, False
            if s.hiz > 0 and not s.tahmin and abs(self.p.v) > 0.05:      # tahmin edilen hız rekor olmaz
                a = self._ay()
                if s.hiz > a["hiz"]:
                    a["hiz"], self._kirli = s.hiz, True
                self.v["hiz"] = max(self.v["hiz"], s.hiz)
                if s.hiz >= HIZ20:
                    self._ilk("hiz20")
        if not self._surus_sayildi and self._surus_m >= SURUS_M:
            self._surus_sayildi = True
            self.say("surus")
        self._turlar()
        b = [x for x in self._bakim() if x["no"] > self.v["bakim"]]
        if b:                                                # bakım işi "yapıldı" denmiş
            self.v["bakim"] = max(x["no"] for x in b)
            for _ in b:
                self.say("onarim")

    def _turlar(self):
        t = getattr(self.p.isaret, "tur", None) if self.p.isaret else None
        if t is None:
            return
        o, L = getattr(t, "oturum", None), list(t.turlar)
        if o != self._tur_oturum or len(L) < self._tur_n:
            self._tur_oturum, self._tur_n = o, 0
        for ms in L[self._tur_n:]:
            self.say("tur")
            a = self._ay()
            a["enIyi"] = ms if a["enIyi"] is None else min(a["enIyi"], ms)
            if self.v["tur"] is None or ms < self.v["tur"]["ms"]:
                self.v["tur"] = {"ms": ms, "saat": self.duvar()}
        self._tur_n = len(L)

    # ---- ekran ----
    def yeni_kart(self):
        """Biten ayın henüz bakılmamış kartı ("2026-11") ya da None."""
        t = self.duvar()
        if t is None:
            return None
        bu = ay_adi(t)
        son = max((k for k, a in self.v["ay"].items() if k < bu and self._dolu(a)), default=None)
        return son if son and son > (self.v["gorulen"] or "") else None

    @staticmethod
    def _dolu(a):
        return a["m"] >= SURUS_M or a["surus"] or a["tur"] or a["carpma"] or a["onarim"]

    def goruldu(self, ay):
        if isinstance(ay, str) and AY.fullmatch(ay) and ay > (self.v["gorulen"] or "") and ay in self.v["ay"]:
            self.v["gorulen"] = ay
            self.yaz()

    def telemetri(self):
        return {"kart": self.yeni_kart()}

    def ozet(self):
        m, sn = self._sayac()
        t, v = self.duvar(), self.v
        bu = None if t is None else ay_adi(t)
        olculur = bool(self.p.cfg["donanim"]["teker_hizi"])
        kart = lambda k, a: {"ay": k, "sureli": k == bu, **{x: a[x] for x in ("surus", "tur", "carpma", "onarim", "enIyi")}, "km": a["m"] / 1000 if olculur else None,      # noqa: E731
                             "sn": round(a["sn"]), "hiz": a["hiz"] * 3.6 if olculur and a["hiz"] else None}
        olay = [{"tur": "carpma", "saat": x["saat"], "hiz": x["hiz"], "yon": x["yon"], "sayi": x["sayi"], "onarilan": x["onarilan"]} for x in (self.p.carpma.v["gecmis"] if self.p.carpma else [])]
        olay += [{"tur": "bakim", "saat": x["zaman"], "ad": x["ad"]} for x in self._bakim()]
        olay = [x for x in olay if v["bas"] is None or x["saat"] is not None and x["saat"] >= v["bas"]] if v["taban"]["m"] or v["taban"]["sn"] else olay
        olay.sort(key=lambda x: -(x["saat"] or 0))
        return {"bas": v["bas"], "km": max(0.0, m - v["taban"]["m"]) / 1000 if olculur else None, "sn": round(max(0.0, sn - v["taban"]["sn"])), "hiz": v["hiz"] * 3.6 if olculur and v["hiz"] else None,
                "toplam": v["toplam"], "tur": v["tur"], "turVar": bool(self.p.oz["tur_sayaci"]["acik"]), "carpmaVar": self.p.carpma is not None,
                "ilk": [{"id": k, "ad": ad, "oldu": k in v["ilk"], "saat": v["ilk"].get(k)} for k, ad, tur, _ in ILK if (olculur or tur is None) and (k != "tur" or self.p.oz["tur_sayaci"]["acik"]) and (k != "carpma" or self.p.carpma)],
                "aylar": [kart(k, a) for k, a in sorted(v["ay"].items(), reverse=True) if self._dolu(a)], "yeni": self.yeni_kart(), "olaylar": olay[:20], "saatVar": t is not None,
                "yazHata": self.kayit.hata is not None, "bozuk": self.kayit.durum == "bozuk"}

    def sil(self):
        self.v, self.bekleyen, self._surus_m = self._yeni(), bos(), 0.0
        self.yaz()
        log.warning("Hayat defteri silindi, bugünden başlıyor")


def kur(app, pilot, cfg, sim):
    """build_app'ten, carpma_kontrol.kur'dan sonra."""
    import asyncio
    from pathlib import Path

    from aiohttp import web

    from arac_sagligi import uc_kur
    from bakim_web import BASLIK, sahip_mi
    from olcum_kaydi import klasor
    if not pilot.oz["hayat_defteri"]["acik"]:
        return None
    duvar = lambda: q.simdi() if (q := getattr(getattr(pilot.bakim, "kullanim", None), "saat", None)) else None      # noqa: E731
    h = pilot.defter = HayatDefteri(pilot, klasor(bool(sim)).parent, duvar)
    if pilot.carpma:
        pilot.carpma.dinleyen.append(h.carpma)
    oku, adim = pilot.telemetry, pilot.konfor.adim
    pilot.telemetry = lambda: {**oku(), "defter": h.telemetri()}

    def dongu(now):
        adim(now)
        h.adim(now)
    pilot.konfor.adim = dongu
    uc = uc_kur(app, h.ozet)

    async def is_(d, r):
        if d.get("is") == "sil":
            if d.get("onay") is not True:
                return "Silmek için onay gerekir."
            h.sil()
            return None
        if d.get("is") == "goruldu":
            h.goruldu(d.get("ay"))
            return None
        return "İstek anlaşılmadı."

    async def sayfa(request):
        kok = Path(__file__).resolve().parent / "static"
        if not sahip_mi(request):
            return web.FileResponse(kok / "bakim-kapali.html", status=403, headers=BASLIK)
        return web.FileResponse(kok / "defter.html", headers=BASLIK)

    def bitir():
        if h._kirli:
            h.yaz()
        h.kayit.kapat()

    async def kapat(app):
        await asyncio.get_running_loop().run_in_executor(None, bitir)
    app.router.add_get("/defter", sayfa)
    app.router.add_get("/api/defter", uc(None, govde=False))
    app.router.add_post("/api/defter", uc(is_))
    app.on_cleanup.append(kapat)
    return h
