# -*- coding: utf-8 -*-
"""Işıkla anlatma: hangi durum ışığının ne zaman çizileceği (../isik-paketleri.md). Çizim isik_anlam.py'de.

LightShow.frame'den sonra, kalkış ışığı, unutma uyarısı ve nöbetten önce çalışır: onlar bunun üstüne yazar. encode() akım sınırı en
sonda uygulanır, buradaki hiçbir ışık onu aşamaz. Hiçbir çıkışı sürmez; hata verirse kare olduğu gibi geçer, sürüş sürer.
Öncelik: arıza ve dörtlü > fren ve sinyal > "kendi gidiyor" > kısa ifadeler > gösteri."""
import asyncio
import functools
import json
import logging
import math
import time
from pathlib import Path

import arac_adi
import isik_anlam
import isik_ek
import isik_gosteri
import isik_karakter
import isik_paket
import isik_ruh
import kalici
import kamp
import muzik_isik
import yaris_isik
import yerler

log = logging.getLogger("zifyr")


def korumali(f):
    @functools.wraps(f)
    def g(self, *a, **k):
        try:
            return f(self, *a, **k)
        except Exception:
            if f.__name__ not in self._hata:
                self._hata.add(f.__name__)
                log.exception("ışık anlatımı: %s", f.__name__)
            return a[0] if f.__name__ == "isik" else {} if f.__name__ == "telemetri" else None
    return g


V_PAH = 0.69                                                 # zifyr.V_SPLIT: V bandının bundan dışı sinyalindir (test ikisini karşılaştırır)


class Dokunma:
    """Gövdeye parmakla vurma: sakin dururken tek, kısa bir sarsıntı ve ardından yine sakinlik. Kaldırma, taşıma ve itme uzun sürer,
    sayılmaz. Eşikler TAHMİNDİR; gerçek gövdede ölçülecek."""
    SAKIN_S, SAKIN_G, VURUS_G, KISA_S, SONRA_S = 1.0, 0.08, 0.35, 0.15, 0.4

    def __init__(self):
        self.lp = self.t = self.vurus = None
        self.sakin = 0.0

    def ornek(self, t, d):
        g = tuple(d.get(k) for k in ("ax", "ay", "az"))
        if any(not isinstance(x, (int, float)) or not math.isfinite(x) for x in g):
            return False
        dt = 0.01 if self.t is None else min(0.1, max(0.0, t - self.t)) or 0.01      # USB örnekleri toplu gelebilir
        self.t = t
        if self.lp is None:
            self.lp = g
        fark = math.dist(g, self.lp)
        self.lp = tuple(a + (b - a) * min(1.0, dt / 1.0) for a, b in zip(self.lp, g))
        if self.vurus is not None:
            if fark > self.SAKIN_G * 2 and t - self.vurus > self.KISA_S:
                self.vurus, self.sakin = None, 0.0           # sürüyor: dokunma değil
            elif t - self.vurus > self.SONRA_S:
                self.vurus, self.sakin = None, 0.0
                return True
            return False
        if fark > self.VURUS_G and self.sakin >= self.SAKIN_S:
            self.vurus = t
        elif fark > self.SAKIN_G:
            self.sakin = 0.0
        else:
            self.sakin += dt
        return False


AYARLAR = {"dokun": True, "ayirt": False, "ruh": True, "viraj": True}                                    # telefondan açılıp kapanan seçimler


def denetle(v):
    ad, hata = arac_adi.duzelt(v.get("ad", ""))
    return {**v, "ad": "" if hata else ad, "ayar": {k: v.get("ayar", {}).get(k, b) is True for k, b in AYARLAR.items()}}


class IsikMerkez:
    def __init__(self, pilot, cfg, sim=False, saat=time.monotonic, dizin=None):
        self.p, self.cfg, self.sim, self.saat, self._hata = pilot, cfg, sim, saat, set()
        self.kayit = kalici.Kalici(Path(dizin or yerler.yol("~/.config/zifyr")), "isik", denetle)
        self.v = self.kayit.veri or denetle({})
        self.ekranlar, self._isler = None, set()
        s = pilot.show
        self.paketler = isik_paket.Paketler(s.temizle, s.HAZIR, s.RENK)
        self.v["paketler"] = self.paketler.denetle(self.v.get("paketler"))
        self.v["sarj"] = self.v.get("sarj") if self.v.get("sarj") in isik_paket.SARJ else "kapali"
        self.v["kamp"] = kamp.denetle(self.v.get("kamp"))
        self.kamp, self.gosteri, self.muzik = kamp.Kamp(), isik_gosteri.Gosteri(), muzik_isik.MuzikIsik()
        self.silinen = None                                  # (sıra, paket): geri alınabilir
        self.profil_ad = cfg["kimlik"]["ad"]
        self._ad_yaz()
        self._ekran_t, self._acikti = saat(), None           # burun ekranında ad ne zamandır yazıyor
        self.kendi_acik = False
        self.pil_t = None                                    # pil düzeyi gösterimi ne zaman başladı
        self.dokunma, self.ruh = Dokunma(), isik_ruh.Ruh()
        self.yaris_isik = yaris_isik.YarisIsik()             # yarış bayrağı, marşpiyelde
        self._duran = None                                   # araç ne zamandır duruyor
        self.viraj, self.veda = isik_karakter.Viraj(), isik_karakter.Veda()

    def _sakla(self):
        self.kayit.yaz(self.v)

    # ---- araç adı ----
    def _ad_yaz(self):
        """Karşılama iletisi, davet ve misafir ekranı adı cfg'den okur; profil dosyası değişmez."""
        for c in (self.cfg, self.p.cfg):                     # Pilot kendi kopyasını tutar
            c["kimlik"] = {**c["kimlik"], "ad": self.v["ad"] or self.profil_ad}

    @korumali
    def ekran(self, now):
        """Burun ekranı: açılışta ve araç açılıp kapanınca birkaç saniye yalnız ad. Arıza kodu, kilit nedeni ve sürüş bilgisi üstündür."""
        p, z = self.p, self.p.zones
        if p.power.dark != self._acikti:
            self._acikti, self._ekran_t = p.power.dark, now
        if (not self.v["ad"] or now - self._ekran_t > arac_adi.EKRAN_SN or self.yuruyor() or p.ariza or p.service or p.locked
                or z and (z.dtc_list() or z.drive_lock())):
            return None
        return [arac_adi.ekran_satiri(self.v["ad"]), "", "", ""]

    # ---- koşullar ----
    def kendi_mi(self):
        """Aracı şu an sürücü değil kendisi mi sürüyor: takip, çizgi takibi, işarete park, geldiği yoldan geri çıkma, çekim hareketi, engelin yanından geçme."""
        p = self.p
        K = p.isaret and p.isaret.aktif                      # anahtarla ve başla sürüşte süren sürücüdür (anahtar.py)
        return bool(K and not getattr(K, "surucu", False) or p.geri_iz and p.geri_iz.acik or p.cekim and p.cekim.kendi
                    or p.asistan and p.asistan.kacis.suruyor)

    def uyari_var(self):
        """Dörtlü, kilit, arıza, unutma uyarısı ya da nöbet: durum ışığı çizilmez."""
        p = self.p
        return bool(p.yardim.dortlu.neden or p.locked or p.ariza or p.power.dark or p.nobet and p.nobet.acik
                    or p.koruma and p.koruma.unutma.durum == "uyari")

    def isik_mesgul(self):
        """Marşpiyeli başka bir uyarı kullanıyor mu?"""
        p = self.p
        return bool(p.ariza or p.nobet and p.nobet.acik or p.koruma and p.koruma.unutma.durum == "uyari")

    def yuruyor(self):
        p = self.p
        return abs(p.v) > 0.05 or abs(p.out_t) > 0.02 or abs(p.inp["t"]) > 0.02

    def duran_engeli(self):
        """Yalnız duran araçta çalışan ışıklar neden başlayamaz (metin) ya da None."""
        p = self.p
        if self.yuruyor():
            return "Önce aracı durdur"
        if p.nobet and p.nobet.acik:
            return "Nöbet açık, önce onu kapat"
        if p.ariza or p.yardim.dortlu.neden or p.koruma and p.koruma.unutma.durum == "uyari":
            return "Uyarı ışığı yanıyor, önce onu kapat"
        if not p.show.user["power"]:
            return "Işıklar kapalı, önce onları aç"
        return None

    # ---- viraj farı, uğurlama ----
    def viraj_yanar(self, p):
        """p: LightShow.frame'in sözlüğü. Direksiyonu olmayan (tank) araçta viraj farı yoktur."""
        return bool(self.v["ayar"]["viraj"] and self.p.cfg["drive"] == "car" and not (p["locked"] or p.get("dortlu") or p.get("bul") is not None or self.uyari_var()
                                                                                     or self.kamp.acik or self.gosteri.acik or self.muzik.acik))

    def veda_engeli(self):
        """STOP, arıza, dörtlü, biten pil ve unutma kapanışı uğurlanmaz."""
        p = self.p
        return bool(not p.konfor.selam.acik or p.locked or p.ariza or p.yardim.dortlu.neden or p.battery.stop or p.battery.state in ("low", "cutoff") or p.zone_hold
                    or p.nobet and p.nobet.acik or p.koruma and p.koruma.unutma.durum != "bekliyor")

    # ---- pil düzeyi ----
    def pil_goster(self, now):
        """Dönüş: neden gösterilemedi (metin) ya da None."""
        neden = self.duran_engeli() or ("Pil ölçülmüyor" if self.p.battery.pct is None else None)
        if neden is None:
            self.pil_t = now
        return neden

    @korumali
    def imu(self, t, d):
        """surucu_yardim her IMU örneğinde çağırır."""
        if self.dokunma.ornek(t, d) and self.v["ayar"]["dokun"] and self._duran is not None and self.saat() - self._duran > 1.5:
            self.pil_goster(self.saat())

    # ---- paketler ----
    def secili_paket(self):
        u, k = self.p.show.user, self.p.konfor.selam.acik
        return next((x["id"] for x in self.paketler.hazir + self.v["paketler"] if x["selam"] == k and x["sarj"] == self.v["sarj"] and self.paketler.ayni(u, x)), None)

    def paket_sec(self, kimlik):
        x = self.paketler.bul(self.v["paketler"], kimlik)
        if x is None:
            return "Bu paket artık yok"
        self.yay({"type": "leds", "state": self.p.show.set_user(x["leds"])})
        self.p.konfor.selam_sec(x["selam"])
        self.v["sarj"] = x["sarj"]
        return None

    def _paket_mesaj(self, is_, d):
        """Dönüş: (hata, bilgi). Her değişiklik saklanır ve bütün ekranlara gider."""
        L, hata, bilgi = self.v["paketler"], None, None
        if is_ == "paket":
            hata = self.paket_sec(d.get("id"))
        elif is_ == "paketEkle":
            yeni, duzeltildi, hata = self.paketler.yeni(L, d.get("ad"), self.p.show.user, self.p.konfor.selam.acik, self.v["sarj"])
            if yeni:
                self.v["paketler"] = L + [yeni]
                self.paket_sec(yeni["id"])
                bilgi = "Uyarı ışığına benzeyen kısımlar düzeltilip saklandı" if duzeltildi else None
        elif is_ == "paketSil":
            i = next((i for i, x in enumerate(L) if x["id"] == d.get("id")), None)
            if i is None:
                hata = "Bu paket artık yok"
            else:
                self.silinen = (i, L[i])
                self.v["paketler"] = L[:i] + L[i + 1:]
        elif is_ == "paketGeri" and self.silinen:
            i, x = self.silinen
            self.silinen = None
            if len(L) < isik_paket.EN_COK and not any(y["id"] == x["id"] or y["ad"] == x["ad"] for y in L):
                self.v["paketler"] = L[:i] + [x] + L[i:]
        elif is_ == "sarjIsik" and d.get("renk") in isik_paket.SARJ:
            self.v["sarj"] = d["renk"]
        if hata is None:
            self._sakla()
            self.yay(self.durum())
        return hata, bilgi

    # ---- kamp lambası ----
    def _kamp_mesaj(self, d):
        c, a = self.v["kamp"], d.get("acik")
        if isinstance(a, bool):
            hata = self.kamp.engel(self.p, c, self.duran_engeli()) if a else None
            if hata:
                return hata
            self.gosteri.dur()
            self.muzik.dur()
            self.kamp.ac(self.saat()) if a else self.kamp.kapat()
        ek = {k: d[k] for k in ("parlak", "yaklas", "sinir") if k in d}
        if ek:
            self.v["kamp"] = kamp.denetle({**c, **ek})
            self._sakla()
        self.yay(self.durum())
        return None

    # ---- müzikli gösteri ----
    def gosteri_engeli(self):
        p = self.p
        return self.duran_engeli() or ("Önce kilidi aç" if p.locked else "Önce bakım modunu kapat" if p.service else "Önce kamp lambasını kapat" if self.kamp.acik else
                                       "Önde ya da arkada engel var" if p._shown in ("brake", "stop") else "Pil az, önce şarj et" if p.battery.state in ("low", "cutoff") else None)

    def _gosteri_mesaj(self, is_, d, now):
        """Dönüş: (hata, bilgi)."""
        g, kim = self.gosteri, d.get("kim")
        if not isinstance(kim, str) or not 4 <= len(kim) <= 40:
            return "Gösteri başlatılamadı, sayfayı yenile", None
        if is_ == "gosteriDur":
            if kim == g.kim:
                g.dur()
        elif g.acik and kim != g.kim:
            return "Başka bir telefonun gösterisi sürüyor", None
        elif is_ == "gosteriYukle":
            try:
                atilan = g.yukle(kim, d.get("dizi"))
            except ValueError:
                return "Işık dizisi okunamadı, parçayı yeniden seç", None
            return None, f"Hızlı çakan {atilan} ışık atlandı" if atilan else None
        else:
            hata = self.gosteri_engeli()
            if hata is None and not g.basla(kim, d["bas"] / 1000 if isik_gosteri._tam(d.get("bas")) else None, now):
                hata = "Gösteri başlatılamadı, yeniden dene"
            if hata:
                return hata, None
            self.muzik.dur()
            self.pil_t = self.ruh.ad = None
        self.yay(self.durum())
        return None, None

    # ---- müziği dinleyen ışık ----
    def _muzik_mesaj(self, d, now):
        m, kim, acik = self.muzik, d.get("kim"), d.get("acik")
        if not isinstance(kim, str) or not 4 <= len(kim) <= 40 or not isinstance(acik, bool):
            return "Müzik ışığı açılamadı, yeniden dene"
        if not acik:
            m.dur()                                          # hangi telefondan olursa olsun durdurulur
        elif m.acik and m.kim != kim:
            return "Başka bir telefon müziği dinliyor"
        else:
            hata = self.gosteri_engeli()
            if hata:
                return hata
            self.gosteri.dur()
            self.pil_t = self.ruh.ad = None
            m.ac(kim, now)
        self.yay(self.durum())
        return None

    def ruh_engeli(self, now):
        """İfade hiçbir uyarının, sürüşün ya da başka bir ışığın üstüne çıkmaz."""
        return bool(self.uyari_var() or self.kamp.acik or self.gosteri.acik or self.muzik.acik or self.pil_t is not None or self.p.konfor.selam_engeli(now))

    # ---- sürüş döngüsü ----
    @korumali
    def adim(self, now):
        self._duran = None if self.yuruyor() else now if self._duran is None else self._duran
        self.kendi_acik = self.kendi_mi() and not self.uyari_var()
        if self.pil_t is not None and (now - self.pil_t > isik_anlam.PIL_SN or self.duran_engeli() or self.p.battery.pct is None):
            self.pil_t = None
        acikti = self.kamp.acik
        self.kamp.adim(now, self.p, self.v["kamp"], self.yuruyor(), bool(self.p.ariza or self.p.yardim.dortlu.neden or self.p.nobet and self.p.nobet.acik))
        if self.kamp.acik and self.p.koruma:
            self.p.koruma.unutma.etkin(now)                  # yanan lamba unutulmuş araç sayılmaz; pil sınırı onu kendi kapatır
        elif acikti and self.kamp.neden:
            self.p.notice = (f"Kamp lambası kapandı: {self.kamp.neden}", now)
            self.yay(self.durum())
        if self.gosteri.acik:
            hata = self.gosteri_engeli()
            self.gosteri.adim(now, hata or ("araç kullanılıyor" if self.p.source is not None and abs(self.p.inp["s"]) > 0.3 else None))
            if not self.gosteri.acik:
                self.yay(self.durum())
            elif self.p.koruma:
                self.p.koruma.unutma.etkin(now)
        if self.muzik.acik:
            self.muzik.adim(now, self.gosteri_engeli())
            if not self.muzik.acik:
                self.yay(self.durum())
            elif self.p.koruma:
                self.p.koruma.unutma.etkin(now)
        self.ruh.adim(now, self.p, self.yuruyor(), self._duran, lambda: self.ruh_engeli(now), self.v["ayar"]["ruh"])

    @korumali
    def isik(self, out, show, p, now):
        """p: LightShow.frame'in aldığı sözlük."""
        veda = self.veda.adim(now, self.p.power.state, self.veda_engeli())
        donus = self.viraj.adim(now, p["s"] / max(0.2, self.p.dir_oran()), self.viraj_yanar(p))
        if not show.user["power"]:                           # ışıkların ana anahtarı kapalı
            return out
        yeni, acik = out, [z for z, c in show.user["zones"].items() if c["on"]]
        if donus:
            yeni = isik_karakter.viraj(yeni, show.px, donus, show.user["bright"] * (0.6 if p["battery"] in ("low", "cutoff") else 1.0), acik, V_PAH)
        if veda is not None:
            yeni = isik_karakter.veda(yeni, show.px, veda, show.user["bright"], acik)
        if self.kamp.acik and not (p.get("dortlu") or p["brake"] or p.get("sinyal") or p.get("bul") is not None):
            yeni = isik_anlam.kamp(show.px, self.kamp.duzey, self.v["kamp"]["parlak"])
        if self.gosteri.acik and not (p.get("dortlu") or p["brake"] or p.get("sinyal") or p.get("bul") is not None or p["stage"] in ("brake", "stop")):
            yeni = self.gosteri.ciz(out, show.px, now, show.user["bright"])
        if self.muzik.acik and not (p.get("dortlu") or p["brake"] or p.get("sinyal") or p.get("bul") is not None or p["stage"] in ("brake", "stop")):
            yeni = self.muzik.ciz(out, show.px, now, show.user["bright"])
        if self.kendi_acik:
            yeni = isik_anlam.kendi(yeni, show.px, now, show.user["bright"], self.v["ayar"]["ayirt"],
                                    p["stage"] in ("brake", "stop", "slow") or p["battery"] in ("low", "cutoff"))
            G = self.p.asistan and self.p.asistan.kipler.get("gezinti")
            if G and G.acik and G.bicim == "oyuncu" and p["stage"] == "free" and not (p.get("dortlu") or p["brake"] or p.get("sinyal") or p["battery"] in ("low", "cutoff")):
                yeni = isik_anlam.oyun(yeni, show.px, G.faz, show.user["bright"])
        c, renk = self.p.charge, isik_paket.SARJ[self.v["sarj"]]
        if renk and c and c["plugged"] and c["state"] != "fault" and self.p.battery.pct is not None and not self.kendi_acik and not self.yuruyor() and not self.gosteri.acik and not self.muzik.acik and not self.isik_mesgul():
            yeni = isik_anlam.sarj_cizgisi(yeni, show.px, now, self.p.battery.pct, c["state"] == "charging", renk, show.user["bright"])
        if p["park"] and not p.get("dortlu") and now - show.flash_at >= isik_ek.SUS_S:      # ani frenin üç çakışıyla birlikte de saniyede üçü geçmesin
            yeni = isik_anlam.park_deseni(yeni, show.px, now, p["rear_dist"])
        # stop bandının kendi işi varsa (fren, acil çakış, sinyal, geri, park) pil düzeyi çizilmez
        if self.pil_t is not None and not (p["brake"] or p["park"] or p.get("sinyal") or p.get("dortlu") or p["stage"] in ("brake", "stop")
                                           or now - show.flash_at < 0.6 or p["v"] < -0.05 or p["t"] < -0.05):
            yeni = isik_anlam.pil_bandi(yeni, show.px, now - self.pil_t, self.p.battery.pct, show.user["bright"])
        if self.ruh.ad and not (p["brake"] or p.get("sinyal") or p.get("dortlu") or p["stage"] != "free" or p["locked"]):
            yeni = isik_anlam.ruh(yeni, show.px, self.ruh.ad, now - self.ruh.t, show.user["bright"])
        yeni = yaris_isik.isik(self, yeni, show, p, now)
        if yeni is not out:
            show._levels(yeni)
        return yeni

    @korumali
    def telemetri(self):
        return {"isik": {"kendi": self.kendi_acik, "pil": self.pil_t is not None, "ad": self.v["ad"], "kamp": self.kamp.acik, "gosteri": self.gosteri.acik, "muzik": self.muzik.acik, "viraj": round(self.viraj.duzey, 2), "virajAcik": self.v["ayar"]["viraj"]}}

    # ---- telefon ----
    def durum(self):
        """Ayrıntı: sayfa açılınca ve bir şey değişince gider, telemetride taşınmaz."""
        return {"type": "isikDurum", "ayar": self.v["ayar"], "ad": self.v["ad"], "profilAd": self.profil_ad,
                "paket": self.secili_paket(), "sarj": self.v["sarj"], "geri": self.silinen and self.silinen[1]["ad"],
                "paketler": [{"id": x["id"], "ad": x["ad"], "alt": x.get("alt"), "renk": [x["leds"]["zones"][z]["color"] if x["leds"]["zones"][z]["on"] else None for z in ("v", "sill", "tail")]}
                             for x in self.paketler.hazir + self.v["paketler"]], "pct": self.p.battery.pct,
                "gosteri": {"acik": self.gosteri.acik, "kim": self.gosteri.kim, "neden": self.gosteri.neden, "engel": self.gosteri_engeli()},
                "muzik": {"acik": self.muzik.acik, "kim": self.muzik.kim, "neden": self.muzik.neden, "engel": self.gosteri_engeli()},
                "kamp": {**self.v["kamp"], "acik": self.kamp.acik, "saat": self.kamp.saat(self.p, self.v["kamp"], self._kamp_amper()), "sinirlar": kamp.SINIRLAR,
                         "engel": None if self.kamp.acik else self.kamp.engel(self.p, self.v["kamp"], self.duran_engeli())}}

    def _kamp_amper(self):
        """Lambanın çekeceği akım (hesap): kare çizilip akım sınırından geçirilir, ekrandaki değerlere dokunulmaz."""
        s, k = self.p.show, self.v["kamp"]
        onu = s.line_amps, s.amps
        s.encode(isik_anlam.kamp(s.px, kamp.KISIK if k["yaklas"] else 1.0, k["parlak"]))
        a, (s.line_amps, s.amps) = s.amps, onu
        return a

    def mesaj(self, d):
        """Dönüş: isteyen telefona gidecek ileti ya da None (yalnız herkese giden durum yeter)."""
        is_, now, neden, bilgi = d.get("is"), self.saat(), None, None
        if is_ == "oku":
            return self.durum()
        if is_ == "saat":                                    # eş zaman ölçümü: hemen döner
            return {"type": "isikSaat", "i": d.get("i"), "saat": round(now * 1000, 1)}
        if is_ == "gosteriZaman":
            self.gosteri.zaman(d.get("kim"), d["bas"] / 1000 if isik_gosteri._tam(d.get("bas")) else None, now)
            return None
        if is_ == "muzik":                                   # yalnız düzeyler; ses hiçbir zaman gelmez
            self.muzik.veri(d.get("kim"), d.get("v"), d.get("vur"), now)
            return None
        if is_ == "pil":
            neden = self.pil_goster(now)
        elif is_ == "ad":
            ad, neden = arac_adi.duzelt(d.get("ad"))
            if neden is None:
                self.v["ad"] = "" if ad == self.profil_ad else ad
                self._ad_yaz()
                self._ekran_t = now                          # yeni ad burun ekranında hemen görünsün
                self._sakla()
                self.yay(self.durum())
        elif is_ in ("paket", "paketEkle", "paketSil", "paketGeri", "sarjIsik"):
            neden, bilgi = self._paket_mesaj(is_, d)
        elif is_ in ("gosteriYukle", "gosteriBasla", "gosteriDur"):
            neden, bilgi = self._gosteri_mesaj(is_, d, now)
        elif is_ == "muzikAc":
            neden = self._muzik_mesaj(d, now)
        elif is_ == "kamp":
            neden = self._kamp_mesaj(d)
        elif is_ == "ruh" and d.get("ad") in isik_anlam.RUH:             # telefondan dene
            neden = self.duran_engeli() or ("Araç kilitli ya da uyarı var, şimdi gösterilemez" if self.ruh_engeli(now) else None)
            if neden is None:
                self.ruh.baslat(d["ad"], now)
        elif is_ == "ayar" and d.get("ad") in AYARLAR and isinstance(d.get("acik"), bool):
            self.v["ayar"] = {**self.v["ayar"], d["ad"]: d["acik"]}
            self._sakla()
            self.yay(self.durum())
        else:
            return None
        return {"type": "isikYanit", "is": is_, "tamam": neden is None, "yazi": neden or bilgi}

    def yay(self, d):
        try:
            dongu = asyncio.get_running_loop()
        except RuntimeError:
            return                                           # sunucusuz sınama
        g = dongu.create_task(self._gonder(json.dumps(d)))
        self._isler.add(g)
        g.add_done_callback(self._isler.discard)

    async def _gonder(self, m):
        for ws in list(self.ekranlar or ()):
            try:
                await asyncio.wait_for(ws.send_str(m), 0.5)
            except (ConnectionResetError, RuntimeError, asyncio.TimeoutError):
                pass                                         # ayrılan ekranı ws_handler siler


def kur(app, pilot, cfg, sim=False):
    if "serit" not in cfg["donanim"]["isik"]:
        return
    m = pilot.isik_merkez = IsikMerkez(pilot, cfg, sim)
    m.ekranlar = app["clients"]
    onceki = pilot.yardim.imu_dinle                          # sürüş videosu da dinler (video.py)
    pilot.yardim.imu_dinle = lambda t, o: (onceki(t, o), m.imu(t, o))

    async def kapat(app):
        await asyncio.get_running_loop().run_in_executor(None, m.kayit.kapat)
    app.on_cleanup.append(kapat)
