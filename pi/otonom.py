# -*- coding: utf-8 -*-
"""İşaretle sürüş özelliklerini Pilot'a bağlar (../isaretle-surus.md): işarete park, levhalar, oda konumu, kamera ayarı,
çıkış oku ve "aracın gördüğü". zifyr.py yalnız kur(), adim(), telemetri() ve mesaj()'ı bilir.

Aracı yalnız park kipi yürütür ve o da isaret_kip'in kipidir: komutu Pilot.command'dan girer. Levhalar yardim.gaz zincirinde yalnız
kısar. Ötekiler gösterir. Buradaki bir hata sürüşü durdurmaz: hata veren özellik kapanır, park kipi açıksa gaz kesilir."""
import logging
import math
import time
from pathlib import Path

import cikis_oku
import kalici
import kamera_ayar
import levha
import oda
import yanas
import yerler

log = logging.getLogger("zifyr")


def denetle(v):
    return {"levha": v.get("levha") is True, "dur": yanas.kis(float(v.get("dur", yanas.VARSAYILAN["dur_m"])), *yanas.DUR)}


class Otonom:
    def __init__(self, pilot, cfg, merkez, dizin=None, saat=None):
        self.p, self.cfg, self.m, self._hata = pilot, cfg, merkez, set()
        self.saat = saat or time.monotonic
        dizin = Path(dizin or yerler.yol("~/.config/zifyr"))
        self.kayit = kalici.Kalici(dizin, "otonom", denetle)
        self.v = self.kayit.veri or denetle({})
        g, oz = cfg["geometry"], pilot.oz
        self.var = {a: oz[a]["acik"] for a in ("isaret_park", "levha", "oda_konumu", "kamera_ayari", "arac_gorusu", "cikis_oku")}
        self.park = yanas.Yanas((cfg.get("isaret") or {}).get("park"), g, cfg["assist"], cfg["modes"][0]["limit"])
        self.park.dur = self.v["dur"]
        self.levha = levha.Levhalar(self.v["levha"] and self.var["levha"])
        self.oda = oda.Oda(dizin, g["front_m"])
        self.cikis = cikis_oku.CikisOku()
        self._L, self._maks, self._cizgi0 = g["wheelbase_m"], math.radians(g["max_steer_deg"]), dict(pilot.konfor.c["cizgi"]["on"])
        self.kamera = kamera_ayar.KameraAyar(dizin, merkez.ayar["kamera"], g["front_m"], self._kamera_uygula)
        self.gorus_t, self._don = -1e9, None
        merkez.kipler["yanas"], merkez.dinleyen = self.park, self
        gaz = pilot.yardim.gaz
        pilot.yardim.gaz = lambda out, p: self._gaz(gaz(out, p), p)

    def _koru(self, ad, f, *a):
        """Hata bir kez yazılır ve özellik o andan sonra kapalıdır."""
        if ad in self._hata:
            return None
        try:
            return f(*a)
        except Exception:
            self._hata.add(ad)
            log.exception("%s hata verdi, kapatıldı", ad)
            if ad == "park":
                self.park.kapat("Park yazılımı hata verdi")
            return None

    def _gaz(self, out, p):
        if not self.levha.acik:
            return out
        y = self._koru("levha", self.levha.gaz, out, p)
        return out if y is None else min(out, y) if p.esc_fwd else out      # ikinci kilit: levha gazı hiç artıramaz

    # ---- tanıma (isaret_kip.IsaretMerkezi.dinleyen) ----
    def gerekli(self, now):
        p = self.p
        return (self.levha.acik and not p.locked and p.power.drive_ok or self.park.gerekli(now) or self.oda.gerekli(now)
                or self.kamera.gerekli(now) or now - self.gorus_t < 3.0)

    def kare(self, t, bul, now):
        """Tanıma iş parçacığından."""
        self._koru("park", self.park.kare, t, bul)
        self._koru("levha", self.levha.kare, t, bul)
        self._koru("oda", self.oda.kare, t, bul)
        self._koru("kamera", self.kamera.kare, t, bul, now)

    def _kamera_uygula(self, k, olculdu=True):
        m, c = self.m, self.p.konfor.c["cizgi"]["on"]
        m.ayar["kamera"].update(k)
        if not olculdu:
            c.clear()
            c.update(self._cizgi0)
        else:
            c.update(kalibre=True, y=k["yukseklik_m"], egim=k["egim_deg"], z=round(m.ayar["kamera"]["ileri_m"] - self._L / 2, 4),
                     fov=round(2 * math.degrees(math.atan(m.ayar["kamera"]["en"] / 2 / k["fx"])), 1))
        if hasattr(m.tanici, "yenile"):
            m.tanici.yenile(m.ayar)

    # ---- sürüş döngüsü ----
    def duran(self):
        p = self.p
        return abs(p.v) < 0.02 and abs(p.out_t) <= 0.02

    def yol(self, now, dt):
        """Sürüş döngüsünün başında: bu turda gidilen yol ve dönüş."""
        p, h = self.p, self.p.yardim.h
        ds, don = p.v * dt, h.donus_top
        dth = -(don - self._don) if self._don is not None and not p.yardim.bozuk and h.taze(now) else ds * math.tan(p.out_s * self._maks) / self._L
        self._don = don
        for ad, x in (("park", self.park), ("oda", self.oda)):
            self._koru(ad, x.yol, now, ds, dth)
        self.levha.yol(now, ds)

    def adim(self, now, dt):
        """isaret_kip.adim'den önce, 50 Hz."""
        p = self.p
        self.yol(now, dt)
        surucu = p.source in (None, "ws", "pad")
        if self._koru("levha", self.levha.adim, now, p.v, surucu, p.birak):
            p.birak = True                                   # ekrandaki şerit nedeni söyler (surus-otonom.js)
        self._koru("kamera", self.kamera.adim, now, self.duran())
        if self.var["cikis_oku"]:
            self._koru("cikis", self.cikis.adim, now, dt, p)

    # ---- telefondan ----
    def mesaj(self, d, kim):
        """{"type": "otonom", "is": …}. Dönüş: yalnız o telefona yanıt ya da None."""
        now, istek = self.saat(), d.get("is")
        yanit = lambda n=None: {"type": "otonomYanit", "is": istek, "tamam": n is None, "yazi": n}      # noqa: E731
        if istek == "izle":
            ne = d.get("ne")
            if ne == "park" and self.var["isaret_park"]:
                self.park.izle_t = now
            elif ne == "oda" and self.var["oda_konumu"]:
                self.oda.izle(now)
            elif ne == "kamera" and self.var["kamera_ayari"]:
                self.kamera.izle_t = now
            elif ne == "gorus" and self.var["arac_gorusu"]:
                self.gorus_t = now
                if self.var["oda_konumu"]:
                    self.oda.izle(now)
        elif istek == "parkBas" and self.var["isaret_park"]:
            if self.park.acik:
                return None if kim == self.m.sahip else yanit("Park başka ekrandan sürüyor")
            if "park" in self._hata:
                return yanit("Park yazılımı hata verdi")
            self.park.izle_t = now
            if n := self.m.engeller(now, self.park):
                return yanit(n[0])
            self.park.ac(now)
            self.m.sahip, self.m.nabiz_t = kim, now
            self.p.command(self.park.kaynak, 0.0, 0.0, False)      # sürüş hemen alınır: boşta duran ekranın sıfırları kipi kapatmasın
            self.m._yazan = self.park
            log.warning("%s AÇIK", self.park.ad)
            return yanit()
        elif istek in ("parkTut", "parkBirak"):
            if kim == self.m.sahip and self.park.acik:
                if istek == "parkTut":
                    self.m.nabiz_t = self.park.nabiz_t = now
                else:
                    self.park.kapat("Düğmeyi bıraktın")
        elif istek == "parkDur":
            x = d.get("m")
            if not self.park.acik and isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x):
                self.v["dur"] = self.park.dur = round(yanas.kis(x, *yanas.DUR), 2)
                self.kayit.yaz(self.v)
        elif istek == "levha" and self.var["levha"]:
            if d.get("acik") is True and (n := self.m.tanici.neden(now)) and (self.m.tanici.hata or self.m.tanici.kamera is None):
                return yanit(n)
            self.levha.ayarla(d.get("acik") is True)
            self.v["levha"] = self.levha.acik
            self.kayit.yaz(self.v)
        elif istek == "levhaKaldir":
            self.levha.birak()
        elif istek == "odaOgren" and self.var["oda_konumu"]:
            return yanit(self.oda.ogren(self.duran()))
        elif istek == "odaBitir":
            return yanit(self.oda.bitir())
        elif istek == "odaVazgec":
            self.oda.vazgec()
        elif istek == "odaSil":
            self.oda.sil()
        elif istek == "kameraOlc" and self.var["kamera_ayari"]:
            return yanit(self.kamera.olc(now, self.duran()))
        elif istek == "kameraKaydet":
            return yanit(self.kamera.kaydet() if self.duran() else "Önce aracı durdur")
        elif istek == "kameraBastan":
            self.kamera.bastan()
        elif istek == "kameraFabrika" and self.duran():
            self.kamera.fabrikaya()
        return None

    # ---- ekranlar ----
    def karar(self):
        """Araç şu an neden böyle davranıyor: (durum, cümle). durum: serbest | uyari | dur"""
        p, pa, L = self.p, self.p.pa, self.levha.ozet()
        cm = "" if pa.d is None else f", {round(max(0.0, pa.d) * 100)} cm"
        if p.engel:
            return "dur", f"Gaz kapalı: {p.engel}"
        if L["durus"]:
            return "dur", "Dur levhasında bekliyor"
        if p.yumusak:
            return "dur", "Yumuşak duruyor"
        yer = "önde engel var" if p.sonar.direction > 0 else "arkada engel var"
        if p.assist and pa.stage in ("brake", "stop"):
            return "dur", f"Asistan durduruyor: {yer}{cm}"
        if p.assist and pa.stage == "slow":
            return "uyari", f"Asistan gazı kıstı: {yer}{cm}"
        if not p.assist:
            return "uyari", "Sürüş asistanı kapalı, engelde durmaz"
        if p.blind:
            return "uyari", "Ölçmeyen park sensörü var, araç yavaş gider"
        if L["yaklasan"] and L["yaklasan"]["no"] == levha.DUR:
            return "uyari", "Dur levhasına yavaşlıyor"
        if L["tavan"] is not None:
            return "uyari", f"Levha sınırı {L['tavan']} km/sa"
        if K := self.m.aktif:
            return "serbest", f"{K.ad} sürüyor"
        if pa.stage == "warn":
            return "uyari", "Yakında engel var, yolu kesmiyor"
        return "serbest", "Yol açık görünüyor"

    def _yol(self, yon):
        """Aracın gideceği yer: park ederken kipin yolu, yoksa şimdiki direksiyonla 1,5 m. [[ileri, sağ]], arka akstan."""
        if self.park.acik:
            return [[round(x, 2), round(y, 2)] for x, y in self.park.rota()[::3]]
        k, o = math.tan(self.p.out_s * self._maks) / self._L, []
        for i in range(16):
            s = yon * 0.1 * i
            o.append([round(math.sin(k * s) / k, 2), round((1 - math.cos(k * s)) / k, 2)] if abs(k) > 1e-3 else [round(s, 2), 0.0])
        return o

    def _gorus(self, now):
        p, (t, bul) = self.p, self.m.son
        d, y = self.karar()
        yon = p.sonar.direction
        return {"karar": y, "durum": d,
                "isaret": [[b["no"], b["x"], b["y"], b["z"], round(math.degrees(math.atan2(b["n"][1], b["n"][0]))), self.m.ayar["isaretler"][str(b["no"])]["olcu_m"]] for b in bul] if now - t < 0.6 else [],
                "halka": [[u["f"], u["r"], u["a"], None if u["d"] is None else round(u["d"], 2), u["st"]] for u in p.sonar.units.values()],
                "yol": self._yol(yon),
                "nokta": [[round(yon * q["x"], 2), round(q["y"], 2), q["id"] in p.pa.hits] for q in p.pa.points], "yon": yon}

    def telemetri(self):
        now, o = self.saat(), {}
        try:
            if self.var["isaret_park"]:
                bak = self.park.gerekli(now)
                o["park"] = self.park.ozet(now, [] if self.park.acik or not bak else self.m.engeller(now, self.park)[:3])
            if self.var["levha"]:
                o["levha"] = {**self.levha.ozet(), "neden": self.m.tanici.neden(now) if self.levha.acik and self.gerekli(now) else None}
            if self.var["oda_konumu"]:
                o["oda"] = self.oda.ozet(now)
            if self.var["kamera_ayari"]:
                o["kamera"] = {**self.kamera.ozet(now), "neden": self.m.tanici.neden(now) if self.kamera.gerekli(now) else None}
            if self.var["cikis_oku"]:
                o["cikis"] = self.cikis.ozet()
            if self.var["arac_gorusu"] and now - self.gorus_t < 3.0:
                o["gorus"] = self._gorus(now)
        except Exception:
            if "telemetri" not in self._hata:
                self._hata.add("telemetri")
                log.exception("işaretle sürüş telemetrisi")
        return {"otonom": o}

    def close(self):
        for k in (self.kayit, self.oda.kayit, self.kamera.kayit):
            k.kapat(1.0)
