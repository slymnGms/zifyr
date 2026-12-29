# -*- coding: utf-8 -*-
"""Garajla konuşma ve Garaj modu (garaj-sozlesme.md): imzalı hat, izin atışı, görev. Sürüş garaj_yanas.py'dedir.

Garaj aracı süremez: hattan gaz ve direksiyon gelmez, yalnız görev adı ve izin gelir. Sahip garajı bir kez eşleştirir; sonraki komutlar
araçta ayrıca onay istemez. İzin susarsa araç durur; duran görev kendiliğinden sürmez. Mod, sürücünün ayarlarına dokunmak zorunda bırakmaz:
kapalıysa asistanı açar, bitince eski hâline getirir."""
import asyncio
import collections
import copy
import hmac
import ipaddress
import json
import logging
import math
import re
import secrets
import time
from pathlib import Path

import garaj_yanas as gy
import garaj_yol
import isaret
import kalici
import yerler
from kip_ortak import DUSME_YOK
from konvoy import HARF, KOD_BOY, kod_duzelt

log = logging.getLogger("zifyr")
SURUM = 1
IZIN_S, YANKI_S, DIP_S = 0.5, 0.6, 0.5                      # izin geldikten sonra; aracın yankılanan durumu yolladığı andan beri; dip ölçümünün yaşı
YANLIS, BOY = 20, 1000
AD = re.compile(r"[A-Za-z0-9_-]{1,24}\Z")
YAZI = {"iptal": "Garaj vazgeçti", "izin_bayat": "Garajla bağlantı koptu"}


def denetle(v):
    """Kayıt: eşleşme kodu ve sahibin "yakında kenar yok" sözü (düşme sensörü yoksa)."""
    if kod_duzelt(v["kod"]) != v["kod"]:
        raise ValueError("kod")
    g = v.get("goz")                                         # aracın son oturduğu göz: açılınca yerini doğrulamak için
    goz = list(g) if isinstance(g, (list, tuple)) and len(g) == 2 and type(g[0]) is int and gy.ILK <= g[0] <= gy.SON and g[1] in tuple(gy.TIP) else None
    return {"kod": v["kod"], "kenar": v.get("kenar") is True, "goz": goz}


def imza(kod, oturum, yon, metin):
    return hmac.new(f"zifyr-garaj-1:{kod}".encode(), f"{oturum}|{yon}|{metin}".encode(), "sha256").hexdigest()[:32]


class Hat:
    """Bir bağlantının iki ucu da bununla yazılır: yon 'a' araç, 'g' garaj. Ağ bilmez."""

    def __init__(self, kod, yon="a", nonce=None):
        self.kod, self.yon, self.oteki = kod, yon, "g" if yon == "a" else "a"
        self.a = nonce or secrets.token_hex(16)
        self.giden = collections.deque(maxlen=40)            # araç: son durum iletilerinin (sayaç, yollandığı an)'ı
        self.oturum, self.n, self.gelen, self.yanlis, self.tamam, self.ad = self.a, 0, 0, 0, False, None

    def yaz(self, d):
        self.n += 1
        m = json.dumps({**d, "n": self.n}, ensure_ascii=False, separators=(",", ":"))
        return imza(self.kod, self.oturum, self.yon, m) + m

    def al(self, metin):
        """Doğrulanmış ileti ya da None (yanlış sayılır)."""
        try:
            if len(metin.encode("utf-8", "replace")) > BOY + 32 or not hmac.compare_digest(metin[:32].encode("utf-8", "replace"), imza(self.kod, self.oturum, self.oteki, metin[32:]).encode()):
                raise ValueError
            d = json.loads(metin[32:])
            n = d["n"]
            if not isinstance(n, int) or isinstance(n, bool) or n <= self.gelen:
                raise ValueError
        except (ValueError, TypeError, KeyError, RecursionError):
            self.yanlis += 1
            return None
        self.gelen, self.yanlis = n, 0
        return d

    def merhaba(self, d):
        """Araç tarafı: ilk doğru ileti."""
        g = d.get("g")
        if d.get("tur") != "merhaba" or not isinstance(g, str) or not re.fullmatch(r"[0-9a-f]{32}", g):
            return False
        self.oturum, self.tamam = self.a + g, True
        ad = d.get("ad")
        self.ad = "".join(c for c in ad if c.isprintable()).strip()[:24] or "Garaj" if isinstance(ad, str) else "Garaj"
        return True


def yerel(adres):
    """Yalnız ev ağı ve aracın kendisi."""
    try:
        ip = ipaddress.ip_address((adres or "").split("%")[0])
    except ValueError:
        return False
    ip = getattr(ip, "ipv4_mapped", None) or ip
    return ip.is_loopback or ip.is_link_local or ip.is_private and not ip.is_unspecified


class ArkaGoz:
    """Arka kamerada göz işareti arayan ayrı tanıma süreci; yalnız gerekince çalışır."""

    def __init__(self, cfg, kamera, istek, sonuc):
        a = copy.deepcopy(isaret.VARSAYILAN)
        a["kamera"] = {**gy.KAMERA, **((cfg.get("isaret") or {}).get("arka_kamera") or {})}
        a["isaretler"] = {str(n): {"gorev": "garaj", "olcu_m": 0.08} for n in range(gy.ILK, gy.SON + 1)}
        a["burun_m"], a["en_cok_hz"], a["kenar_uydur"] = 0.0, 15, True
        self.t = isaret.Tanici(a, kamera, istek, sonuc)

    def neden(self, now):
        n = self.t.neden(now)
        return "Arka kamera yok" if n == "Ön kamera yok" else n

    def close(self):
        self.t.close()


class Garaj:
    def __init__(self, pilot, cfg, merkez, asistan, kamera=None, dizin=None, saat=None, goz=None):
        self.p, self.cfg, self.m, self.a = pilot, cfg, merkez, asistan
        self.saat, self.hata = saat or time.monotonic, None
        self.var = pilot.oz["garaj_yanas"]["acik"]
        self.kayit = kalici.Kalici(Path(dizin or yerler.yol("~/.config/zifyr")), "garaj", denetle)
        self.kod, self.kenar = (self.kayit.veri or {}).get("kod"), bool((self.kayit.veri or {}).get("kenar"))
        self.elle, self.goz_no, self.uyanis_t = False, (self.kayit.veri or {}).get("goz"), None      # elle: sürücü gözden kendisi çıkıyor
        if self.kod and self.kenar and pilot.dusme.acik:     # söz yalnız sensörsüz araç içindir; sensör sonra sökülürse yeniden sorulur
            self._kenar_yaz(False)
        self.hat = self.gorev = self.z = None                # doğrulanmış bağlantı; görev; son izin
        self.harita, self.esleme, self._oda, self.biten = None, None, None, None      # garajın verdiği oda işaretleri, pit → oda; son biten görevin adı
        self.garaj_dur = False                               # garajın bu STOP basışı aracı bir kez kilitledi
        self.eski, self.sonuc, self.sira = [], (None, None), 0      # görülen görev adları; kipsiz biten görevin (kod, yazı)'sı
        self.izle_t, self._ksira, self.eski_ayar = -1e9, 0, []     # eski_ayar: mod bitince geri verilecek sürücü ayarları
        self.K = gy.GarajYanas(cfg, asistan, self.izin, lambda now: self.goz.neden(now))      # önce kip: tanıma iş parçacığı açılır açılmaz bakiyor() sorar
        self.goz = goz or ArkaGoz(cfg, kamera if self.var else None, lambda: isaret.ISARET if self.bakiyor(self.saat()) else 0, self.kare)
        merkez.kipler["garaj"] = self.K
        gaz = pilot.yardim.gaz
        pilot.yardim.gaz = lambda out, p: self._elle_gaz(gaz(out, p), p)

    # ---- izin ----
    def izin(self, now):
        z, g = self.z, self.gorev
        if z is None or now - z["t"] > IZIN_S or z["no"] != self.K.no or z["gorev"] != (g and g["gorev"]):
            return None
        # Ağda biriken iletiler birden gelirse geliş anı tazedir, içi eskidir: aracın kendi sayacı kendi saatiyle ölçülür
        if z["yollandi"] is None or now - z["yollandi"] > YANKI_S:
            return None
        if z["dip"] is not None and z["dip_yas"] + now - z["t"] > DIP_S:
            return {**z, "dip": None}
        return z

    def durum_yaz(self, hat):
        """Garaja gidecek imzalı durum; ne zaman yazıldığını saklar, garaj sayacını izinde geri yollar (durum_n)."""
        m = hat.yaz(self.durum())
        hat.giden.append((hat.n, self.saat()))
        return m

    def fren_haric(self, now):
        """Pilot her çevrimde frenden önce sorar. None: fren olduğu gibi."""
        self.elle = False
        if not self.var or self.hata:
            return None
        try:
            if self.K.acik:
                return self.K.haric(now)
            p = self.p
            if not self.kod or p.locked or p.source is None or p.inp["t"] <= 0.02 or p.v < -0.05:
                return None
            f = self.K.elle_haric()
            self.elle = f is not None
            return f
        except Exception:
            self._patladi()
            return None

    def _elle_gaz(self, out, p):
        """Süzgeç açıkken sürücünün gazı ELLE_HIZ'ı aşırmaz; yalnız azaltır, freni kısmaz."""
        if not self.elle or out <= 0.0:
            return out
        return min(out, max(0.0, (gy.ELLE_HIZ + 2.0 * (gy.ELLE_HIZ - p.v)) / self.cfg["geometry"]["v_full_mps"]) if p.v < gy.ELLE_HIZ + 0.05 else 0.0)

    def _goz_hatirla(self, now):
        """Araç oturduğu gözde kapatıldıysa yerini açılışta bir kez, garaj bağlıyken ve ölçümler 1 sn boyunca uyuşunca geri alır."""
        K, z = self.K, self.z
        if self.goz_no is None or K.konum is not None or K.acik or self.gorev:
            self.uyanis_t = None
            return
        if self.a.olcer.toplam > 0.05:                       # açıldıktan sonra yürüdü: kayıtlı göz artık geçerli değil
            self.goz_no = None
            return
        if z is None or now - z["t"] > IZIN_S or z["no"] != self.goz_no[0] or z["dip"] is None or z["dip_yas"] + now - z["t"] > DIP_S:
            self.uyanis_t = None
            return
        if not K.gozde_mi(*self.goz_no, z):
            self.uyanis_t = None
            return
        self.uyanis_t = self.uyanis_t or now
        if now - self.uyanis_t < 1.0:
            K.konum = None

    # ---- yarış alanına yol ----
    def esle(self):
        """Pit → oda dönüşümü; oda yeniden öğretilirse kendiliğinden yenilenir."""
        o = self.p.otonom
        h = o.oda.harita if o and o.var["oda_konumu"] else None
        if (h, self.harita) != self._oda:
            self._oda = h, self.harita
            self.esleme = garaj_yol.eslestir(self.harita, h["isaret"]) if h and self.harita else None
        return self.esleme

    def yol_surer(self):
        return bool(self.var and not self.hata and not self.p.sonar.kapali and self.esle())

    def bagli(self):
        return self.hat is not None

    def bakiyor(self, now):
        return self.var and self.hata is None and (now - self.izle_t < 3.0 or self.gorev is not None or self.K.acik)

    def kare(self, t, bul):
        try:
            self.K.kare(t, bul)
        except Exception:
            self._patladi()

    def _patladi(self):
        if self.hata is None:
            self.hata = "Garaj yazılımı hata verdi, aracı yeniden başlat"
            log.exception("garaja yanaşma hata verdi, kapatıldı")
        self.K.kapat(self.hata, kod="hata")
        self._bitti()
        self.sonuc, self._ksira = ("hata", self.hata), self.K.sira
        self.sira += 1

    # ---- sürüş döngüsü: asistan.adim'den sonra, isaret_kip.adim'den önce ----
    def adim(self, now, dt):
        if not self.var:
            return
        if not self.hata:
            try:
                self._adim(now)
            except Exception:
                self._patladi()
        if self.eski_ayar and not self.K.acik and (abs(self.p.v) < 0.03 or self.p.source not in (None, self.K.kaynak)):
            self._ayar_geri()                                # araç durunca ya da sürücü devralınca; durana kadar asistan açık kalır

    def _adim(self, now):
        K, g = self.K, self.gorev
        if self.harita and self.hat or g and g["hat"]:       # yol görevi gelebilir: aracın yeri hazır dursun
            self.p.otonom.oda.izle(now)
        K.yol(now, *self.a.son_yol, self.bakiyor(now))
        self._goz_hatirla(now)
        if K.sira != self._ksira:                            # kip kapandı
            self._ksira = K.sira
            self.sira += 1
            self.sonuc = (K.kod, K.neden)
            if self.p.locked or not self.p.power.drive_ok:
                self.sonuc = K.kod, K.neden = "dur", K.neden
            log.info("Garaj: %s (%s)", K.neden, K.kod)
            if K.kod == "iceride" and K.oturdu and self.kod and self.goz_no != [K.no, K.tip]:
                self.goz_no = [K.no, K.tip]
                self._yaz()
            self._bitti()
        elif K.acik:                                         # kalp atışı garajın iznidir; ekran kapansa da mod sürer
            K.nabiz_t = self.m.nabiz_t = now

    # ---- sürücünün ayarları ----
    def _ayar_al(self):
        """Mod kendi ister: asistan kapalıysa açar, elle açılmış park modunu kapatır."""
        self._ayar_geri()
        p = self.p
        for ad, istenen in (("assist", True), ("park", False)):
            if getattr(p, ad) is not istenen and not (ad == "park" and p._park_auto):
                p.toggle(ad)
                if getattr(p, ad) is istenen:
                    self.eski_ayar.append((ad, not istenen))

    def _ayar_geri(self):
        L, self.eski_ayar = self.eski_ayar, []
        for ad, eski in L:
            if getattr(self.p, ad) is not eski:
                self.p.toggle(ad)

    def _bitti(self):
        self.biten, self.gorev = self.gorev and self.gorev["gorev"], None

    def _dus(self, kod, yazi=None):
        """Görev kip açılmadan bitti ya da dışarıdan kesildi."""
        yazi = yazi or YAZI[kod]
        if self.K.acik:
            return self.K.kapat(yazi, kod=kod)
        if self.gorev:
            self._bitti()
            self.sonuc = kod, yazi
            self.sira += 1

    # ---- garajdan ----
    def baglan(self, hat):
        self.koptu(self.hat)
        self.hat = hat
        log.warning("Garaj bağlandı: %s", hat.ad)

    def koptu(self, hat):
        if hat is None or hat is not self.hat:
            return
        self.hat = self.z = None
        self._dus("izin_bayat")

    def hat_mesaj(self, d, now):
        """Doğrulanmış ileti. Dönüş: yanıt ya da None."""
        tur, ad = d.get("tur"), d.get("gorev")
        if tur == "izin":
            dip, yas, yn = d.get("dip_m"), d.get("dip_yas_ms"), d.get("durum_n")
            sayi = garaj_yol.sayi(dip, 100) and garaj_yol.sayi(yas, 1e6) and dip >= 0 and yas >= 0
            giden = self.hat.giden if self.hat and isinstance(yn, int) and not isinstance(yn, bool) else ()
            self.z = {"t": now, "yol": d.get("yol") is True, "goz": d.get("goz") is True, "gorev": ad, "no": d.get("no"), "dip": dip if sayi else None, "dip_yas": yas / 1000 if sayi else None,
                      "yollandi": next((t for n, t in giden if n == yn), None),
                      "ilerle": d["ilerle_m"] if garaj_yol.sayi(d.get("ilerle_m"), 1e4) else None}
            self._garaj_stop(d.get("dur") is True)
        elif tur == "harita":
            self.harita = d.get("isaret")
        elif tur == "yaris":                                 # yarış alanındaki araç garajın yarışına katılır (yaris_bag.py); görev sürerken olmaz
            f = getattr(self.p, "yaris_garaj", None)
            if f and not self.gorev and not self.K.acik:
                f(d)
        elif tur == "iptal" and self.gorev and ad == self.gorev["gorev"]:
            self._dus("iptal")
        elif tur == "gorev":
            kod, yazi = self._gorev_al(d, ad, now) or (None, None)
            return {"tur": "yanit", "gorev": ad if isinstance(ad, str) else None, "tamam": kod is None, **({"kod": kod, "yazi": yazi} if kod else {})}
        return None

    def _garaj_stop(self, basili):
        """Garajın STOP'u görevi bitirir, elle sürülen aracı da kilitler. Kilit her basışta bir kez: START'a yeniden basmak sürücünün açık kararıdır."""
        if not basili:
            self.garaj_dur = False
        elif self.gorev:
            self._dus("dur", "Garajda STOP’a basıldı")
        elif not self.garaj_dur and (abs(self.p.v) > 0.02 or self.p.source is not None):
            self.garaj_dur = True
            log.warning("Garajda STOP’a basıldı: araç kilitleniyor")
            self.p.set_lock(True)

    def _gorev_al(self, d, ad, now):
        is_, no, tip, yon = d.get("is"), d.get("no"), d.get("tip"), d.get("yon", "duz")
        if not self.var:
            return "istek", "Bu araçta garaja yanaşma kapalı"
        if not (isinstance(ad, str) and AD.match(ad)) or ad in self.eski or not self._gecerli(is_, no, tip, yon):
            return "istek", "Görev anlaşılmadı"
        if self.hata:
            return "hata", self.hata
        if self.gorev or self.m.aktif:
            return "mesgul", "Araçta başka bir iş sürüyor"
        if self.p.sonar.kapali:
            return "kit", self.K.ozel(now, self.p)
        if not self.p.dusme.acik and not self.kenar:
            return "kenar", "Araçta düşme sensörü yok: araç panelinde yakında kenar olmadığını bir kez onayla"
        hat = None
        if "yer" in d:                                       # sürüm 2: gözle yarış alanı arası da bu görevin
            if not self.yol_surer():
                return "konum", "Araç yarış alanının yolunu bilmiyor: oda işaretleri garajınkiyle eşleşmedi"
            if tip != "pit":
                return "istek", "Görev anlaşılmadı"
            try:
                hat = garaj_yol.Hat(d.get("rota"), is_, self.K.k_max)
            except ValueError:
                return "istek", "Yol anlaşılmadı ya da araç bu kadar dar dönemez"
            hat.esleme = self.esle()
        self.eski = (self.eski + [ad])[-64:]
        self.gorev = {"gorev": ad, "is": is_, "no": no, "tip": tip, "yon": yon, "t": now, "hat": hat, "yer": d.get("yer")}
        self.sonuc, self.K.kod, self.K.neden = (None, None), None, None
        self.K.sec(is_, no, tip, yon, hat)
        if n := self._basla(now):
            self.gorev = None
            return self.K.kod_bul(n), n
        return None

    @staticmethod
    def _gecerli(is_, no, tip, yon):
        return is_ in ("gir", "cik") and isinstance(no, int) and not isinstance(no, bool) and gy.ILK <= no <= gy.SON and tip in tuple(gy.TIP) and yon in ("sol", "sag", "duz")

    def durum(self):
        """Garaja giden durum (garaj-sozlesme.md § 3)."""
        K, g = self.K, self.gorev
        kod, yazi = (None, None) if K.acik else (K.kod, K.neden) if K.sira != self._ksira else self.sonuc      # ortadaki: kapandı, döngü daha görmedi
        ad = K.durum_adi() if K.acik or not kod else {"iceride": "iceride", "cikti": "bosta", "vardi": "bosta"}.get(kod, "durdu")
        x = K.konum
        hunide, iceride = K.yerlesim()
        kalan = K.kalan if K.acik else None
        if ad == "iceride" and x:
            kalan = K._geri_kalan(x[0])
        tasma, surer, yer = K.tasma(), self.yol_surer(), self.a.yer()
        poz = None
        if surer and yer:
            a, b, c = garaj_yol.geri_al(self.esleme, yer)
            poz = [round(a, 3), round(-b, 3), round(-math.degrees(c), 1)]
        return {"tur": "durum", "garajModu": bool(self.kod), "durum": ad, "kod": kod, "yazi": yazi, "gorev": g and g["gorev"], "kaynak": "gorev" if g else "parmak",
                "is": K.is_, "no": K.no, "tip": K.tip, "onay": g is not None, "mod": K.acik, "bekliyor": K.bekliyor if K.acik else None,
                "kalan_m": None if kalan is None else round(kalan, 3), "yan_m": x and round(x[1], 3), "aci": x and round(math.degrees(x[2]), 1),
                "deneme": K.deneme if K.acik else 0, "hareket": abs(self.p.v) > 0.02, "hunide": hunide, "iceride": iceride,
                "oturdu": ad == "iceride" and K.oturdu, "tasma_m": None if tasma is None else round(tasma, 3),
                "istek": {"is": K.is_, "no": K.no, "tip": K.tip} if K.acik and g is None else None,
                "kit": self.p.kit, "kilitli": bool(self.p.locked), "sira": self.sira, "biten": None if g else self.biten,
                "yolSurer": surer, "konum_m": None if K.konum_m is None else round(K.konum_m, 3), "poz": poz, "pil": self.p.battery.pct}

    # ---- telefondan ----
    def _basla(self, now):
        """Garaj modunu açar. Dönüş: neden açılmadı ya da None."""
        self._ayar_al()
        if n := self.m.engeller(now, self.K):
            self._ayar_geri()
            return n[0]
        self.K.ac(now)
        self.m.sahip, self.m.nabiz_t = "garaj", now
        self.p.command(self.K.kaynak, 0.0, 0.0, False)
        self.m._yazan = self.K
        self.sonuc = (None, None)
        log.warning("%s AÇIK (%s, %s)", self.K.ad, self.K.is_, self.K.no)
        return None

    def mesaj(self, d, kim):
        """{"type": "garaj", "is": …}. Dönüş: yalnız o ekrana yanıt ya da None."""
        now, istek, K, g = self.saat(), d.get("is"), self.K, self.gorev
        yanit = lambda n=None: {"type": "garajYanit", "is": istek, "tamam": n is None, "yazi": n}      # noqa: E731
        if not self.var:
            return None
        if istek in ("izle", "girBas", "cikBas"):
            self.izle_t = now
            sec = "cik" if istek == "cikBas" or istek == "izle" and d.get("islem") == "cik" else "gir", d.get("no", gy.ILK), d.get("tip", "tek"), d.get("yon", "duz")
            if not self._gecerli(*sec):
                return yanit("Göz numarası 100 ile 119 arasında olmalı")
            if g is None and not K.acik:
                K.sec(*sec)
            if istek == "izle":
                return None
            if g is not None or K.acik:
                return yanit("Araçta başka bir iş sürüyor")
            if self.hata:
                return yanit(self.hata)
            if not self.bagli():
                return yanit("Garaj bağlı değil: izin gelmeden göze girilmez")
            if not self.p.dusme.acik and not self.kenar:
                if d.get("kenar") is not True:
                    return {**yanit(DUSME_YOK), "onay": True}
                self._kenar_yaz()
            return yanit(self._basla(now))
        if istek == "esles":
            if not self.p.dusme.acik and d.get("kenar") is not True:
                return {**yanit(DUSME_YOK), "onay": True}
            self.kod, self.kenar = "".join(secrets.choice(HARF) for _ in range(KOD_BOY)), not self.p.dusme.acik      # sensör takılıyken soru sorulmaz, gelen söz sayılmaz
            self._yaz()
            self.koptu(self.hat)
            return {**yanit(), "kod": self.kod}
        if istek == "eslesmeSil":
            self.kod, self.kenar = None, False
            self.koptu(self.hat)
            self.kayit.veri = None
            for y in self.kayit.yuva:
                y.unlink(missing_ok=True)
        elif istek == "kenar":                               # eşleşmeden sonra da bir kez verilebilir
            if self.kod and d.get("kenar") is True and not self.p.dusme.acik:
                self._kenar_yaz()
        elif istek in ("birak", "dur") and K.acik:           # her ekran durdurabilir
            K.kapat("Telefondan durduruldu", kod="surucu")
        return None

    def _kenar_yaz(self, soz=True):
        self.kenar = soz
        self._yaz()

    def _yaz(self):
        self.kayit.yaz({"kod": self.kod, "kenar": self.kenar, "goz": self.goz_no})

    def telemetri(self):
        if not self.var:
            return {}
        now, K, g = self.saat(), self.K, self.gorev
        try:
            o = self.durum()
            del o["tur"]
            bak = self.bakiyor(now)
            o.update(hat="bagli" if self.hat else "eslesti" if self.kod else "yok", ad=self.hat and self.hat.ad, gorunen=K.gorunen if bak and now - K.gor_t < 0.6 else [],
                     engel=(self.m.engeller(now, K) or [n for n in [K._ariyor(now)] if n and not K._yolda()])[:3] if bak and not K.acik else [], dusmeYok=not self.p.dusme.acik, kenar=self.kenar, yer=g and g["yer"])
            return {"garaj": o}
        except Exception:
            self._patladi()
            return {"garaj": {"durum": "durdu", "kod": "hata", "yazi": self.hata}}

    def close(self):
        self.goz.close()
        self.kayit.kapat(1.0)


def kur(app, pilot):
    """/ws/garaj: herkese açık uçtur (yetki.py → HERKES_UC), eşleştirme kodunu bilmeyen giremez."""
    from aiohttp import WSMsgType, web

    from yetki import Hata, Sinirla
    G, sinir = pilot.garaj, Sinirla()

    async def ws_garaj(request):
        ip = request.remote or ""
        if not yerel(ip):
            raise Hata("yerel", "Garaj yalnız yerel ağdan bağlanır.", 403)
        if not G.var or G.kod is None:
            raise Hata("eslesme", "Garaj bu araçla eşleştirilmedi.", 403)
        if sinir.dolu(ip):
            raise Hata("cok", "Çok fazla deneme. Bir dakika bekle.", 429)
        ws = web.WebSocketResponse(max_msg_size=2048, heartbeat=5.0)
        await ws.prepare(request)
        hat, yollayan = Hat(G.kod), None
        await ws.send_str(json.dumps({"tur": "sor", "surum": SURUM, "arac": app["kapi"].y.arac, "a": hat.a}))

        async def durum_yolla():
            son = None
            while not ws.closed and G.hat is hat:
                d = G.durum()
                await ws.send_str(G.durum_yaz(hat))
                son = (d["durum"], d["bekliyor"], d["sira"])
                for _ in range(5):                           # 10 Hz; durum değişince en geç 20 ms sonra
                    await asyncio.sleep(0.02)
                    q = G.durum()
                    if (q["durum"], q["bekliyor"], q["sira"]) != son:
                        break
            await ws.close()

        try:
            m = await ws.receive(timeout=5.0)
            d = hat.al(m.data) if m.type == WSMsgType.TEXT else None
            if d is None or not hat.merhaba(d) or hat.kod != G.kod:
                sinir.yanlis(ip)
                await ws.close(code=4401, message=b"kimlik")
                return ws
            G.baglan(hat)
            yollayan = asyncio.create_task(durum_yolla())
            async for m in ws:
                if m.type != WSMsgType.TEXT or G.hat is not hat:
                    break
                d = hat.al(m.data)
                if d is None:
                    if hat.yanlis >= YANLIS:
                        break
                    continue
                if (y := G.hat_mesaj(d, G.saat())) is not None:
                    await ws.send_str(hat.yaz(y))
        except (asyncio.TimeoutError, ConnectionResetError, RuntimeError):
            pass
        finally:
            G.koptu(hat)
            if yollayan:
                yollayan.cancel()
            if not ws.closed:
                await ws.close()
        return ws

    async def kapa(app):
        G.close()

    app.router.add_get("/ws/garaj", ws_garaj)
    app.on_cleanup.append(kapa)
