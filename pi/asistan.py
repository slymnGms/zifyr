# -*- coding: utf-8 -*-
"""Kendi giden sürüş ve algı özelliklerini Pilot'a bağlar (../kendi-surus.md): yasak bölge, hareketli engel, mesafe koruma ve konvoy,
gezinti, rota, yer bulup park etme, oda taslağı, pist mimarı, yanıma gel, sallanarak kurtulma, dar geçit, zemin tanıma, yokuş uyarısı, engelin yanından geçme. zifyr.py yalnız kur(), adim(), telemetri() ve mesaj()'ı bilir.

Aracı yürüten beş kip (KIP) isaret_kip'in kipidir ve komutları Pilot.command'dan girer. Buradaki bir hata sürüşü
durdurmaz: hata veren özellik kapanır, açık kip gazı keser."""
import logging
import math
import time
from pathlib import Path

import gecit
import gel
import gezinti
import hareketli
import kacis
import kalici
import konvoy
import mesafe_koru
import oda
import oda_izi
import ozellik
import pist_mimari
import rota
import sallan
import yasak
import yer_park
import yerler
import yokus_birak
import zemin_tani
from kip_ortak import DUSME_YOK, Olcer

log = logging.getLogger("zifyr")
VAR = ("yasak_bolge", "hareketli_engel", "mesafe_koruma", "konvoy", "gezinti", "rota", "yer_park", "oda_izi", "zemin_tani", "sallan", "gecit", "gel", "yokus_uyari", "pist_mimari", "engelden_gecme")
KIP = {"gezinti": "gezinti", "rota": "rota", "yerPark": "yer_park", "sallan": "sallan", "gel": "gel"}      # kipin ileti adı: özelliği


def denetle(v):
    b = v.get("gezinti")
    return {"mesafe": v.get("mesafe") is True, "gezinti": b if isinstance(b, str) and b in gezinti.BICIM else "kasif"}


class Asistan:
    def __init__(self, pilot, cfg, merkez, dizin=None, saat=None, hat=konvoy.Hat):
        self.p, self.cfg, self.m, self._hata = pilot, cfg, merkez, set()
        self.saat = saat or time.monotonic
        dizin, g = Path(dizin or yerler.yol("~/.config/zifyr")), cfg["geometry"]
        oz = ozellik.ozellikler(cfg)
        self.var = {a: oz[a]["acik"] for a in VAR}
        self.kayit = kalici.Kalici(dizin, "asistan", denetle)
        self.v = self.kayit.veri or denetle({})
        e = cfg["esp32"]
        self.olcer = Olcer(math.pi * e["wheel_d_m"] / e["pulses_per_rev"], g["wheelbase_m"], math.radians(g["max_steer_deg"]))
        self.yasak = yasak.Yasak(dizin)
        self.hareketli = hareketli.Hareketli(cfg)
        self.konvoy = konvoy.Konvoy(dizin, hat)
        self.mesafe = mesafe_koru.MesafeKoru()
        self.mesafe.acik, self.mesafe.konvoy = self.v["mesafe"] and self.var["mesafe_koruma"], self.konvoy
        pilot.konfor.sabit.mesafe = self.mesafe
        self.iz = oda_izi.OdaIzi(dizin)
        self.pist = pist_mimari.PistMimari(cfg, merkez.ayar["kamera"])
        self.kipler = {"gezinti": gezinti.Gezinti(cfg, self), "rota": rota.Rota(cfg, self, dizin), "yerPark": yer_park.YerPark(cfg, self),
                       "sallan": sallan.Sallan(cfg, self), "gel": gel.Gel(cfg, self)}
        self.kipler["gezinti"].sec(self.v["gezinti"])
        self.zemin, self.yokus = zemin_tani.ZeminTani(dizin, pilot.yardim.h.ts), yokus_birak.YokusBirak()
        dinle = pilot.yardim.imu_dinle
        if self.var["zemin_tani"]:
            pilot.yardim.imu_dinle = lambda t, o: (dinle(t, o), self._koru("zemin", self.zemin.ornek, t, o, kipler=False))
        merkez.kipler.update(self.kipler)
        self.izle_ne, self.izle_t, self._yer = None, -1e9, None
        self.son_yol = 0.0, 0.0                              # bu turda gidilen yol ve dönüş; garaj_hat.py de okur
        gaz, dir_ = pilot.yardim.gaz, pilot.yardim.direksiyon
        self.kacis = kacis.Kacis(cfg, self)
        pilot.yardim.gaz = lambda out, p: self.kacis.gaz(self._gaz(gaz(out, p), p), p)
        pilot.yardim.direksiyon = lambda s: self._direksiyon(dir_, s)

    def _koru(self, ad, f, *a, kipler=True):
        """Hata bir kez yazılır ve özellik o andan sonra kapalıdır. kipler False: yalnız söyleyen özellik, süren kip durmaz."""
        if ad in self._hata:
            return None
        try:
            return f(*a)
        except Exception:
            self._hata.add(ad)
            log.exception("%s hata verdi, kapatıldı", ad)
            for K in self.kipler.values() if kipler else ():
                K.kapat("Sürüş yazılımı hata verdi")
            if ad == "iz":
                self.iz.vazgec()
            if ad == "kacis":                                # direksiyon hemen sürücüye döner
                self.kacis.ayarla(False)
            return None

    def _gaz(self, out, p):
        """Yasak bölgede çıkışı Hız 1 tavanına indirir; ileri giderken eksi gaz frendir ve kısılmaz."""
        if not self.yasak.kisik:
            return out
        t = self.cfg["modes"][0]["limit"]
        return min(out, t) if out > 0 or p.esc_fwd and p.v > 0.05 else max(out, -t)

    def _direksiyon(self, asil, s):
        """Engelin yanından geçerken direksiyon kacis.py'nindir: düz gitme desteği o sırada düzeltme eklemez, öğrenilmiş orta kalır."""
        k = self.kacis.direksiyon(s)
        r = asil(k)
        return r if k == s else max(-1.0, min(1.0, k + self.p.yardim.orta.uygulanan))

    # ---- yer ----
    def yer(self):
        """Aracın oda haritasındaki yeri (x, y, yön rad, hata m) ya da None. Turda bir kez hesaplanır."""
        return self._yer

    def _yer_bul(self):
        o = self.p.otonom
        k = o.oda.k if o and o.var["oda_konumu"] and o.oda.harita else None
        if k is None or k.ogren or not k.hazir:
            return None
        h = k.yayin[3]
        if h > oda.BELIRSIZ_M or k.gormeden + sum(abs(q[1]) for q in list(k.artim)) > oda.GORMEDEN_M:
            return None
        return (*k.simdi(), max(0.01, 2 * h))

    def yasak_yol(self, s, yon, en_cok):
        """Direksiyon s ile yasak bölgeye kadar kalan yol (m)."""
        g = self.cfg["geometry"]
        return self.yasak.yol(self._yer, math.tan(s * self.olcer.maks) / self.olcer.L, yon, en_cok, g["front_m"], g["rear_m"], g["body_half_m"])

    # ---- sürüş döngüsü ----
    def bakiyor(self, now, *ne):
        return now - self.izle_t < 3.0 and self.izle_ne in ne

    def adim(self, now, dt):
        """otonom.adim'den sonra, isaret_kip.adim'den önce, 50 Hz."""
        p = self.p
        ds_dth = self._koru("olcer", self.olcer.adim, now, dt, p)
        self.son_yol = ds_dth or (0.0, 0.0)
        if ds_dth is None:
            return
        self._koru("yer", self._yer_adim, now, p)
        if self.var["hareketli_engel"]:
            self._koru("hareketli", self.hareketli.adim, now, dt, p.sonar.units.values(), p.v if p.esc_fwd else -abs(p.v), ds_dth[1] / dt if dt > 0 else 0.0)
        if self.var["konvoy"]:
            self._koru("konvoy", self.konvoy.adim, now, p.v, p.locked or p.pa.brake > 0.05 or p.esc_fwd and p.out_t < -0.02)
        self._koru("rota", self.kipler["rota"].izle)
        if self.var["yer_park"]:
            self._koru("yerPark", self.kipler["yerPark"].tara, now, p)
        if self.var["gel"]:
            self._koru("gel", self.kipler["gel"].izle, now)
        if self.var["sallan"]:
            self._koru("sallan", self.kipler["sallan"].izle, now, dt, p)
        if self.var["zemin_tani"]:
            self._koru("zemin", self.zemin.adim, now, p, kipler=False)
        if self.var["yokus_uyari"]:
            self._koru("yokus", self.yokus.adim, now, dt, p, kipler=False)
        if self.var["engelden_gecme"]:
            self._koru("kacis", self.kacis.adim, now, dt, p, kipler=False)
        if self.iz.ciziyor:
            y = self._yer if self.iz.oda else (self.olcer.x, self.olcer.y, self.olcer.th)
            self._koru("iz", self.iz.adim, y and y[:3], p.sonar.units.values(), p.v)

    def _yer_adim(self, now, p):
        r = self.kipler["rota"]
        # Yasak bölge çizilmişse yer sürüşe hazır her an izlenir; öbürleri yalnız kullanılırken kamerayı çalıştırır
        ister = (self.yasak.var and self.var["yasak_bolge"] and not p.locked and p.power.drive_ok or r.acik or r.ogreniyor or self.iz.ciziyor and self.iz.oda
                 or self.bakiyor(now, "rota", "yasak", "iz", "pist"))
        if ister and p.otonom and p.otonom.var["oda_konumu"] and p.otonom.oda.harita:
            p.otonom.oda.izle(now)
        self._yer = self._yer_bul()
        if self.var["yasak_bolge"]:
            self.yasak.adim(self._yer, self.cfg["geometry"]["front_m"])

    # ---- telefondan ----
    def _bas(self, ad, d, kim, now, yanit):
        K, m = self.kipler[ad], self.m
        if K.acik:
            return None if kim == m.sahip else yanit("Başka ekrandan sürülüyor")
        if self._hata:
            return yanit("Sürüş yazılımı hata verdi, aracı yeniden başlat")
        if K is self.kipler["yerPark"]:
            K.is_ = d["tur"] if d.get("tur") in ("paralel", "dik", "donus") else "paralel"
        if n := m.engeller(now, K):
            return yanit(n[0])
        if not self.p.dusme.acik and d.get("onay") is not True:      # sensör takılı değil: her açılışta sürücü bilerek onaylar
            return {**yanit(DUSME_YOK), "onay": True}
        K.ac(now)
        m.sahip, m.nabiz_t = kim, now
        self.p.command(K.kaynak, 0.0, 0.0, False)            # sürüş hemen alınır: boşta duran ekranın sıfırları kipi kapatmasın
        m._yazan = K
        log.warning("%s AÇIK", K.ad)
        return yanit()

    def mesaj(self, d, kim):
        """{"type": "asistan", "is": …}. Dönüş: yalnız o telefona yanıt ya da None."""
        now, istek, var = self.saat(), d.get("is"), self.var
        yanit = lambda n=None: {"type": "asistanYanit", "is": istek, "tamam": n is None, "yazi": n}      # noqa: E731
        duran = abs(self.p.v) < 0.02 and abs(self.p.out_t) <= 0.02
        r = self.kipler["rota"]
        if istek == "izle":
            ne = d.get("ne")
            if ne in ("gezinti", "rota", "yerPark", "mesafe", "yasak", "iz", "sallan", "gel", "gecit", "zemin", "pist"):
                self.izle_ne, self.izle_t = ne, now
                if ne == "yerPark":
                    self.kipler["yerPark"].izle_t = now
                elif ne == "iz":
                    self.iz.izle_t = now
                elif ne == "pist":
                    self.iz.izle_t = self.pist.izle_t = now
                elif ne == "gel":
                    self.kipler["gel"].izle_t = now
        elif istek in ("gezintiBas", "rotaBas", "yerParkBas", "sallanBas", "gelBas"):
            if var[KIP[istek[:-3]]]:
                return self._bas(istek[:-3], d, kim, now, yanit)
        elif istek == "gezintiBicim" and var["gezinti"]:
            K = self.kipler["gezinti"]
            if (n := K.sec(d.get("bicim"))) is None:
                self.v["gezinti"] = K.bicim
                self.kayit.yaz(self.v)
            return yanit(n)
        elif istek == "tut":
            K = self.m.aktif
            if kim == self.m.sahip and K in self.kipler.values():
                self.m.nabiz_t = K.nabiz_t = now
        elif istek == "birak":                               # her telefon durdurabilir
            K = self.m.aktif
            if K in self.kipler.values():
                K.kapat("Düğmeyi bıraktın" if kim == self.m.sahip else "Telefondan durduruldu")
        elif istek == "rotaOgret" and var["rota"]:
            return yanit(r.ogret())
        elif istek == "rotaBitir":
            return yanit(r.bitir())
        elif istek == "rotaVazgec":
            r.vazgec()
        elif istek == "rotaSil":
            r.sil()
        elif istek == "yasakEkle" and var["yasak_bolge"]:
            return yanit(self.yasak.ekle(d.get("tur"), d.get("nokta")) if self.p.otonom.oda.harita else "Önce odayı öğret")
        elif istek == "yasakSil":
            self.yasak.sil(d.get("no"))
        elif istek == "mesafe" and var["mesafe_koruma"]:
            if self.p.konfor.sabit.acik:
                return yanit("Önce hız sabitlemeyi kapat")
            self.v["mesafe"] = self.mesafe.acik = d.get("acik") is True
            self.kayit.yaz(self.v)
        elif istek == "engelGec" and var["engelden_gecme"]:
            if d.get("acik") is True and not self.p.dusme.acik and d.get("onay") is not True:
                return {**yanit(DUSME_YOK), "onay": True}
            if "kacis" in self._hata:
                return yanit("Sürüş yazılımı hata verdi, aracı yeniden başlat")
            return yanit(self.kacis.ayarla(d.get("acik") is True))
        elif istek == "konvoy" and var["konvoy"]:
            if d.get("rol") is None or duran:
                return yanit(self.konvoy.sec(d.get("rol")))
            return yanit("Önce aracı durdur")
        elif istek == "konvoyKod" and var["konvoy"]:
            if d.get("kod") is None:
                self.konvoy.yeni_kod()
            elif n := self.konvoy.kod_yaz(d["kod"]):
                return yanit(n)
            return {**yanit(), "kod": self.konvoy.kod}
        elif istek == "konvoyGoster" and var["konvoy"]:
            return {**yanit(), "kod": self.konvoy.kod}
        elif istek == "gecitOlc" and var["gecit"]:
            if not duran:
                return yanit("Önce aracı durdur")
            return {**yanit(), "gecit": gecit.olc(self.m.ayar["kamera"], self.cfg["geometry"], self.p.sonar.units.values(), d.get("sol"), d.get("sag"), self.p.otonom.kamera.ayarli)}
        elif istek == "zeminOgren" and var["zemin_tani"]:
            return yanit(self.zemin.ogren(d.get("zemin"), now))
        elif istek == "zeminVazgec":
            self.zemin.ogrenen = None
        elif istek == "zeminSil":
            self.zemin.sil()
        elif istek == "zeminSus":                            # "şimdi değil": zemin değişene kadar yeniden önerme
            self.zemin.sustur = self.zemin.tur
        elif istek == "izBasla" and var["oda_izi"]:
            self.pist.sil()                                  # eski odanın pisti kalmasın
            self.iz.basla(self._yer is not None)
        elif istek == "izBitir":
            return yanit(self.iz.bitir())
        elif istek == "izVazgec":
            self.iz.vazgec()
        elif istek == "izSil":
            self.pist.sil()
            self.iz.sil()
        elif istek == "pistCiz" and var["pist_mimari"]:
            if not duran:
                return yanit("Önce aracı durdur")
            if self.iz.ciziyor:
                return yanit("Önce oda taslağını bitir")
            v = self.iz.v
            return yanit(self.pist.basla(v, self.yasak.v["bolge"] if v and v["oda"] else ()))
        elif istek == "pistSil":
            self.pist.sil()
        return None

    # ---- ekranlar ----
    def telemetri(self):
        now, o, var = self.saat(), {}, self.var
        try:
            for ad, K in self.kipler.items():
                if var[KIP[ad]]:
                    o[ad] = K.ozet(now, self.m.engeller(now, K)[:3] if not K.acik and self.bakiyor(now, ad) else [])
            if var["rota"] and self.bakiyor(now, "rota"):
                o["rota"]["cizim"] = self.kipler["rota"].cizim()
            if var["yasak_bolge"]:
                o["yasak"] = self.yasak.ozet()
            if var["hareketli_engel"]:
                o["hareketli"] = self.hareketli.ozet(now)
            if var["mesafe_koruma"]:
                o["mesafe"] = self.mesafe.ozet() if self.p.konfor.sabit.acik else {"acik": self.mesafe.acik, "izliyor": False, "d": None}
            if var["engelden_gecme"]:
                o["engelGec"] = self.kacis.ozet()
            if var["konvoy"]:
                o["konvoy"] = self.konvoy.ozet(now)
            if var["oda_izi"]:
                o["iz"] = self.iz.ozet(now)
            if var["pist_mimari"]:
                o["pist"] = self.pist.ozet(now)
            if var["zemin_tani"]:
                o["zemin"] = self.zemin.ozet(self.p.karakter.secili)
            if var["yokus_uyari"]:
                o["yokus"] = self.yokus.ozet()
            if var["gecit"]:
                o["gecit"] = {"ayarli": self.p.otonom.kamera.ayarli, "cizim": gecit.cizim(self.m.ayar["kamera"], self.cfg["geometry"])} if self.bakiyor(now, "gecit") else {}
            o["dusmeYok"] = not self.p.dusme.acik
            if self._yer and self.bakiyor(now, "rota", "yasak", "iz", "pist"):
                x, y, th, h = self._yer
                o["yer"] = [round(x, 2), round(y, 2), round(math.degrees(th)), round(h, 2)]
        except Exception:
            if "telemetri" not in self._hata:
                self._hata.add("telemetri")
                log.exception("kendi giden sürüş telemetrisi")
        return {"asistan": o}

    def close(self):
        self.konvoy.close()
        self.pist.sil()
        for k in (self.kayit, self.yasak.kayit, self.konvoy.kayit, self.iz.kayit, self.zemin.kayit, self.kipler["rota"].kayit):
            k.kapat(1.0)
