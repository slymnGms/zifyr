# -*- coding: utf-8 -*-
"""Aracın çevresindeki öbür araçlar ve kutular (../kapisma.md): araç haberi, trafik ışığı, hedef kutusu, bitiş kapısı, kızılötesi düello,
cepteki STOP düğmesinin ekranı, güç levhaları ve yarış oyunlarının kamera gözü. zifyr.py yalnız kur(), mesaj() ve ates()'i bilir.

Kural tektir ve _gaz'da denetlenir: buradaki hiçbir şey hızlandırmaz, fren eklemez, direksiyona dokunmaz; yalnız ilerleten gazı yumuşak
azaltır. STOP kararını bu dosya vermez: onu ön kart verir (bolge/src/radyo.h). Buradaki bir hata sürüşü durdurmaz, özellik kapanır.
Radyo olmayan araçta yalnız kamera gözü çalışır (yarış oyunları)."""
import logging
import math
import os
import secrets
import threading
import time
from pathlib import Path

import kalici
import radyo
import yerler

log = logging.getLogger("zifyr")
GUC_M = 3.0                                                  # güç levhası: pist kenarındaki levha 2 m'de kameranın yanından çıkmış olur (yatay görüş 68°)

INIS, CIKIS = 0.8, 0.6                   # gazın saniyedeki değişimi: kesilince araç kendi kendine yavaşlar, geri gelirken atılmaz
SERT_MPS2, FREN_MPS2 = 2.5, 1.0          # haber: bundan hızlı yavaşlayan "sert fren" der
KOMSU_S, KUTU_S = 1.0, 2.5               # bu kadar susan araç ve kutu listeden düşer
ONDE_M, ONDE_S = 5.0, 0.8                # öndeki araç: arka işareti bu kadar yakında ve bu kadar yakın zamanda görüldü
UYARI_S, UYARI_GAZ = 1.5, 0.35
CAN, VURUS_GAZ, VURUS_S, KORUMA_S = 5, 0.5, 2.5, 3.0
ATIS_S, TALIM_S = 0.25, 60
RA_DUELLO = 16                           # RT_ARAC bayrağı: düello açık (kart taşır, yorumlamaz)
GEZGIN = range(3, 10)
RENK = {radyo.IR_KIRMIZI: "kirmizi", radyo.IR_SARI: "sari", radyo.IR_YESIL: "yesil"}
KUTU = {radyo.KT_HEDEF: "hedef", radyo.KT_KAPI: "kapi", radyo.KT_ISIK: "isik", radyo.KT_STOP: "stop"}
DUR = "Önce aracı durdur"


def denetle(v):
    a = v.get("arka")
    return {"haber": v.get("haber") is not False, "isik": v.get("isik") is not False, "arka": a if a in GEZGIN else 0,
            "eniyi": max(0, int(v.get("eniyi", 0))), "kapi_eniyi": k if isinstance(k := v.get("kapi_eniyi"), int) and k > 0 else None}


class Zincir:
    """isaret_kip tek dinleyen tutar: öncekini de çağırır."""

    def __init__(self, once, yeni):
        self.l = [q for q in (once, yeni) if q]

    def gerekli(self, now):
        return any([q.gerekli(now) for q in self.l])

    def kare(self, t, bul, now):
        for q in self.l:
            q.kare(t, bul, now)


class Haber:
    """Öbür araçlar. Yavaşlatma için öndekinin arka işaretini GÖRMEK gerekir: radyo yön bilmez, arkadaki aracın freni bizi yavaşlatmasın."""

    def __init__(self):
        self.komsu, self.gorulen = {}, {}                    # kimlik → haber; işaret no → (an, ileri, yan)
        self.uyari = None                                    # (an, kimlik, önde mi)
        self.v, self.t, self.ivme = 0.0, None, 0.0

    def olc(self, now, v):
        """Kendi yavaşlaması (m/sn²): 0,1 sn'lik fark, yumuşatılmış."""
        if self.t is None or now - self.t > 1.0:
            self.t, self.v, self.ivme = now, abs(v), 0.0
        elif now - self.t >= 0.1:
            self.ivme += 0.6 * ((abs(v) - self.v) / (now - self.t) - self.ivme)
            self.t, self.v = now, abs(v)

    def yuk(self, p, isaret_no, kod, duello):
        fren = p.esc_fwd and p.out_t < -0.05 and p.v > 0.1 or -self.ivme > FREN_MPS2
        b = (radyo.RA_FREN * fren | radyo.RA_SERT * (-self.ivme > SERT_MPS2) | radyo.RA_STOP * bool(p.locked) | radyo.RA_GERI * (p.v < -0.05) | RA_DUELLO * duello)
        return bytes([min(255, int(abs(p.v) / 0.05 + 0.5)), b, min(255, int(max(0.0, -self.ivme) * 10)), isaret_no, kod])

    def onde(self, now, no, menzil=ONDE_M):
        g = self.gorulen.get(no)
        return g is not None and now - g[0] <= ONDE_S and 0 < g[1] <= menzil and abs(g[2]) <= 1.0

    def al(self, now, kim, y):
        once = self.komsu.get(kim)
        self.komsu[kim] = {"t": now, "v": y[0] * 0.05, "b": y[1], "yav": y[2] / 10, "isaret": y[3], "kod": y[4]}
        if y[1] & radyo.RA_SERT and not (once and once["b"] & radyo.RA_SERT):
            self.uyari = (now, kim, bool(y[3]) and self.onde(now, y[3]))

    def adim(self, now):
        for k in [k for k, q in self.komsu.items() if now - q["t"] > KOMSU_S]:
            del self.komsu[k]
        if self.uyari and now - self.uyari[0] > UYARI_S:
            self.uyari = None

    def carpan(self, v):
        return UYARI_GAZ if self.uyari and self.uyari[2] and v > 0.2 else 1.0


class Isik:
    """Masaüstü trafik ışığı. Yavaşlatma, ışığın altındaki işaret önümüzdeyken ve renk kırmızıyken: yalnız gaz bırakılır, araç frensiz durur."""
    DURUS_MPS2, PAY_M, GECTI_M = 0.7, 0.8, 2.5               # frensiz yavaşlama (tahmin; gerçek araçta ölçülecek)

    def __init__(self):
        self.kutu, self.tut, self.yol = {}, None, 0.0        # kimlik → son yayın; tut: (kimlik, uzaklık) gazı kesen ışık

    def al(self, now, kim, y):
        if y[0] in RENK:
            self.kutu[kim] = {"t": now, "renk": y[0], "kalan": y[1] / 10, "sonra": y[2], "isaret": y[3]}

    def adim(self, now, dt, v, haber):
        for k in [k for k, q in self.kutu.items() if now - q["t"] > KOMSU_S]:
            del self.kutu[k]
        self.yol += max(0.0, v) * dt
        if self.tut:
            q = self.kutu.get(self.tut[0])
            if q is None or q["renk"] != radyo.IR_KIRMIZI or self.yol > self.tut[1] + self.GECTI_M:      # sustu, değişti ya da geçildi
                self.tut = None
        if not self.tut and v > 0.05:
            for k, q in self.kutu.items():
                if q["renk"] == radyo.IR_KIRMIZI and q["isaret"] and haber.onde(now, q["isaret"]):
                    d = haber.gorulen[q["isaret"]][1]
                    if d <= v * v / (2 * self.DURUS_MPS2) + self.PAY_M:
                        self.tut, self.yol = (k, d), 0.0

    def ozet(self, now, haber):
        if not self.kutu:
            return None
        gor = [k for k, q in self.kutu.items() if q["isaret"] and haber.onde(now, q["isaret"])]
        k = self.tut[0] if self.tut else gor[0] if gor else next(iter(self.kutu)) if len(self.kutu) == 1 else None
        if k is None:                                        # iki ışık duyuluyor, hangisinin önünde olduğumuz belli değil
            return {"belirsiz": True, "sayi": len(self.kutu)}
        q = self.kutu[k]
        return {"renk": RENK[q["renk"]], "kalan": round(max(0.0, q["kalan"] - (now - q["t"])), 1), "sonra": RENK.get(q["sonra"]), "onde": k in gor, "yavas": bool(self.tut)}


class Talim:
    """Tek kişilik atış oyunu: 60 saniyede kaç isabet. Kutu aynı vuruşu birkaç kez yayımlar, numarasından bir kez sayılır."""

    def __init__(self):
        self.durum, self.bas, self.atis, self.isabet, self.rekor = "yok", 0.0, 0, 0, False
        self.son = {}

    def basla(self, now):
        self.durum, self.bas, self.atis, self.isabet, self.rekor = "suruyor", now, 0, 0, False

    def al(self, kim, y, kod):
        yeni = self.son.get(kim) != y[0]
        self.son[kim] = y[0]
        if not (yeni and y[1] == kod):
            return False
        if self.durum == "suruyor":
            self.isabet += 1
        return True

    def adim(self, now):
        if self.durum == "suruyor" and now - self.bas >= TALIM_S:
            self.durum = "bitti"
            return True
        return False


class Kapi:
    """Bitiş kapısı: süre, kapının kendi saatindeki iki geçişin farkıdır. Işın aracı tanımaz: yanımızda yürüyen başka araç varken geçişin bizim
    olduğu ancak başlangıç işaretinden (tur sayacı) anlaşılır; o da yoksa geçiş "belirsiz" kalır ve kimseye yazılmaz."""
    PENCERE_S, BEKLE_S, EN_AZ_MS = 0.5, 1.0, 2000

    def __init__(self):
        self.son, self.bekleyen = {}, []                     # kapı → (no, ms); [(an, kapı, ms, başka araç var mı)]
        self.sifirla()

    def sifirla(self):
        self.benim, self.turlar, self.belirsiz = None, [], 0

    def al(self, now, kim, y, v, baska):
        no, ms = y[0], int.from_bytes(y[1:5], "little")
        if (s := self.son.get(kim)) and s[0] == no:
            return None
        self.son[kim] = (no, ms)
        if abs(v) > 0.1:
            self.bekleyen.append((now, kim, ms, baska))
        return no, ms

    def adim(self, now, gecis_t):
        """gecis_t: başlangıç işaretinden son geçiş anı ya da None. Dönüş: yeni tur (ms) ya da None."""
        tur, kalan = None, []
        for t, kim, ms, baska in self.bekleyen:
            if baska and not (gecis_t is not None and abs(gecis_t - t) <= self.PENCERE_S):
                if now - t < self.BEKLE_S:                   # işaretten geçiş anı biraz sonra kestirilir
                    kalan.append((t, kim, ms, baska))
                else:
                    self.belirsiz, self.benim = self.belirsiz + 1, None      # eksik geçişten sonra süre iki turluk olurdu
                continue
            if self.benim and self.benim[0] == kim:
                fark = (ms - self.benim[1]) & 0xFFFFFFFF
                if fark < self.EN_AZ_MS:
                    continue
                if fark < 3600_000:                          # büyük fark: kapı yeniden açılmış, saati sıfırdan başlamış
                    tur = fark
                    self.turlar = (self.turlar + [fark])[-20:]
            self.benim = (kim, ms)
        self.bekleyen = kalan
        return tur


class Duello:
    """Araçtan araca: vurulan araç kendi alıcısından anlar, canını düşürür ve kimin vurduğunu yayımlar. Yalnız düelloya girmiş araçlar sayılır."""

    def __init__(self):
        self.acik, self.can, self.puan, self.no = False, CAN, 0, 0
        self.vurus = self.isabet = None                      # (an, kod)
        self.son = {}

    def ac(self, on):
        self.acik, self.can, self.puan, self.vurus, self.isabet = on, CAN, 0, None, None

    def vuruldu(self, now, kod, benim, rakipler):
        """Kızılötesi alıcı bir atış gördü. Dönüş: yayımlanacak yük ya da None."""
        if not self.acik or self.can == 0 or kod == benim or kod not in rakipler or self.vurus and now - self.vurus[0] < KORUMA_S:
            return None
        self.can, self.vurus, self.no = self.can - 1, (now, kod), self.no % 255 + 1
        return bytes([self.no, kod, self.can, 0, 0])

    def al(self, now, kim, y, benim):
        yeni = self.son.get(kim) != y[0]
        self.son[kim] = y[0]
        if self.acik and yeni and y[1] == benim:
            self.puan, self.isabet = self.puan + 1, (now, y[2])

    def carpan(self, now):
        return VURUS_GAZ if self.acik and self.vurus and now - self.vurus[0] < VURUS_S else 1.0


class Saha:
    def __init__(self, pilot, cfg, dizin=None, saat=None, baglanti=None, seri=None):
        self.p, self.cfg, self.saat = pilot, cfg, saat or time.monotonic
        self._kod = None                                     # başka araçla çakışınca seçilen atış numarası
        self.b, self.seri, self._hata, self.esle = baglanti, seri, set(), {"durum": "yok"}
        self.var = {a: pilot.oz[a]["acik"] for a in ("kablosuz_stop", "arac_haberi", "trafik_isigi", "atis_talimi", "bitis_kapisi", "duello", "pist_gucleri", "yakalamaca")}
        self.kayit = kalici.Kalici(Path(dizin or yerler.yol("~/.config/zifyr")), "saha", denetle)
        self.v = self.kayit.veri or denetle({})
        self.haber, self.isik, self.talim, self.kapi, self.duello = Haber(), Isik(), Talim(), Kapi(), Duello()
        self.kutu, self.olay, self.k = {}, None, 1.0         # kimlik → (an, tür, bayrak); olay: ekrandaki kısa bilgi
        self._olay_no = 0
        self._t = self._gaz_t = None
        self._yay_t = self._ates_t = self._isaret_t = -1e9
        self._bildir = {}
        self._kilit = threading.RLock()
        gor = {int(n): q["gorev"] for n, q in pilot.isaret.ayar["isaretler"].items()} if pilot.isaret else {}
        self.gorev = {n: g for n, g in gor.items() if g in ("arac", "guc", "isik")}
        if pilot.isaret:
            pilot.isaret.dinleyen = Zincir(pilot.isaret.dinleyen, self)
        gaz, adim = pilot.yardim.gaz, pilot.yardim.adim
        pilot.yardim.gaz = lambda out, p: self._gaz(gaz(out, p), p)

        def a(now, dt, p):
            adim(now, dt, p)
            self._koru("adim", self.adim, self.saat())
        pilot.yardim.adim = a

    # ---- ortak ----
    def _koru(self, ad, f, *x):
        if ad in self._hata:
            return None
        try:
            return f(*x)
        except Exception:
            self._hata.add(ad)
            log.exception("Saha: %s hata verdi, kapatıldı", ad)
            return None

    @property
    def kod(self):
        """Kızılötesi atışın numarası: 1…250. Radyosu olmayan araç eskisi gibi 1 atar."""
        return (self._kod or 1 + self.b.a.v["kimlik"] % 250) if self.b else 1

    def _kod_ayir(self, kim):
        """Yakındaki araç aynı numarayı kullanıyorsa kimliği büyük olan sıradaki boş numaraya geçer; öbürü yerinde kalır. Telsiz her
        araçta aynı haberi taşıdığı için iki taraf da konuşmadan aynı sonuca varır."""
        q, ben = self.haber.komsu.get(kim), self.b.a.v["kimlik"]
        if q is None or q["kod"] != self.kod or kim >= ben:
            return
        dolu, k = {x["kod"] for x in self.haber.komsu.values()}, self.kod
        while k in dolu and len(dolu) < 250:
            k = k % 250 + 1
        log.info("Saha: atış numarası %d başka araçta, yeni numara %d", self.kod, k)
        self._kod = k

    def _de(self, metin, tur="bilgi"):
        self._olay_no += 1
        self.olay = {"no": self._olay_no, "metin": metin, "tur": tur}

    def _yaris(self):
        a = getattr(self.p, "yaris_ajan", None)
        return a if a and a.bagli else None

    def _sakla(self, **k):
        self.v = denetle({**self.v, **k})
        self.kayit.yaz(self.v)

    # ---- kamera gözü (isaret_kip iş parçacığı) ----
    def gerekli(self, now):
        if self.p.locked:
            return False
        return bool(self._yaris()) or bool(self.v["haber"] and self.haber.komsu) or bool(self.v["isik"] and self.isik.kutu)

    def kare(self, t, bul, now):
        self._koru("kare", self._kare, t, bul)

    def _kare(self, t, bul):
        ajan = self._yaris()
        for q in bul or []:
            g = self.gorev.get(q["no"])
            if g is None or g == "guc" and not self.var["pist_gucleri"]:
                continue
            self.haber.gorulen[q["no"]] = (t, q["x"], q["y"])
            d = math.hypot(q["x"], q["y"])
            if ajan and g != "isik" and d <= (1.6 if g == "arac" else GUC_M) and t - self._bildir.get(q["no"], -1e9) >= 0.2:
                self._bildir[q["no"]] = t                    # yarış sunucusu karar verir: ebe değişti mi, güç alındı mı (yaris/sunucu/yakalamaca.py)
                ajan.bekleyen.append({"tip": "gordum", "no": q["no"], "uzak": round(d, 2), "x": round(q["x"], 2)})

    # ---- sürüş döngüsü ----
    def adim(self, now):
        dt, self._t = 0.0 if self._t is None else max(0.0, min(0.1, now - self._t)), now
        p, h = self.p, self.haber
        ajan = self._yaris()
        if ajan and self.v["arka"] and now - self._isaret_t >= 2.0:
            self._isaret_t = now
            ajan.bekleyen.append({"tip": "isaretim", "no": self.v["arka"]})
        if self.b is None:
            return
        while self.b.olay:
            t, tip, kim, y = self.b.olay.popleft()
            self._al(now, tip, kim, y)
        h.olc(now, p.v)
        h.adim(now)
        self.isik.adim(now, dt, p.v if self.v["isik"] and self.var["trafik_isigi"] else 0.0, h)
        if self.talim.adim(now):
            self.talim.rekor = self.talim.isabet > self.v["eniyi"]
            if self.talim.rekor:
                self._sakla(eniyi=self.talim.isabet)
        tur = getattr(p.isaret, "tur", None)
        g = tur.gecis.son if tur is not None and tur.acik else None
        if (ms := self.kapi.adim(now, g and g[0])) is not None:
            self._de(f"Kapı: {sure_yaz(ms)}", "tur")
            if self.v["kapi_eniyi"] is None or ms < self.v["kapi_eniyi"]:
                self._sakla(kapi_eniyi=ms)
        for k in [k for k, q in self.kutu.items() if now - q[0] > KUTU_S]:
            del self.kutu[k]
        if self.var["arac_haberi"] and now - self._yay_t >= 0.1 - 1e-6:
            self._yay_t = now
            self.b.yay(radyo.RT_ARAC, h.yuk(p, self.v["arka"], self.kod, self.duello.acik))

    def _al(self, now, tip, kim, y):
        if tip == "ir":
            rakip = {q["kod"] for q in self.haber.komsu.values() if q["b"] & RA_DUELLO}
            if self.var["duello"] and (yuk := self.duello.vuruldu(now, y, self.kod, rakip)):
                self.b.yay(radyo.RT_VURUS, yuk)
                self.p.show.flash_at = now                   # stop lambası üç kez çakar
                self._de("Vuruldun" if self.duello.can else "Vuruldun, canın bitti", "vuruldu")
        elif tip == radyo.RT_ARAC:
            self.haber.al(now, kim, y)
            self._kod_ayir(kim)
        elif tip == radyo.RT_ISIK:
            self.isik.al(now, kim, y)
        elif tip == radyo.RT_HEDEF:
            if self.talim.al(kim, y, self.kod):
                self._de("İsabet", "isabet")
        elif tip == radyo.RT_VURUS:
            self.duello.al(now, kim, y, self.kod)
            if self.duello.isabet and self.duello.isabet[0] == now:
                self._de("Rakibi vurdun" if y[2] else "Rakibin canı bitti", "isabet")
        elif tip == radyo.RT_KUTU:
            self.kutu[kim] = (now, KUTU.get(y[0] & 15), y[0] >> 4)
        elif tip == radyo.RT_KAPI:
            baska = any(q["v"] > 0.1 for q in self.haber.komsu.values())
            g = self.kapi.al(now, kim, y, self.p.v, baska)
            if g and (ajan := self._yaris()):                # sunucu aynı geçişi iki araçtan duyarsa bir kez sayar
                ajan.bekleyen.append({"tip": "kapi", "kapi": kim, "no": g[0], "ms": g[1], "t": round(now + ajan.fark, 4)})

    def carpan(self, now):
        k = 1.0
        if self.b is None:
            return k
        if self.v["haber"] and self.var["arac_haberi"]:
            k = min(k, self.haber.carpan(self.p.v))
        if self.isik.tut:
            k = 0.0
        return min(k, self.duello.carpan(now))

    def _gaz(self, out, p):
        now = self.saat()
        dt, self._gaz_t = 0.0 if self._gaz_t is None else max(0.0, min(0.1, now - self._gaz_t)), now
        hedef = self._koru("gaz", self.carpan, now)
        hedef = 1.0 if hedef is None or not math.isfinite(hedef) else max(0.0, min(1.0, hedef))
        self.k = max(hedef, self.k - INIS * dt) if hedef < self.k else min(hedef, self.k + CIKIS * dt)
        if out < 0 and p.esc_fwd:                            # ileri giderken eksi gaz frendir: olduğu gibi geçer
            return out
        return out * self.k

    # ---- telefon ----
    def ates(self):
        now = self.saat()
        if self.p.locked or now - self._ates_t < ATIS_S:
            return False
        self._ates_t = now
        if self.talim.durum == "suruyor":
            self.talim.atis += 1
        self.p.zones.ir(self.kod)
        return True

    def mesaj(self, d, kim=None):
        """Sahibin telefonundan. Dönüş: None ya da telefona yanıt."""
        hata = self._is(d.get("is"), d)
        return {"type": "saha", "hata": hata, "kod": self.b.a.v["saha"] if self.b and d.get("is") in ("kod", "kodYaz", "kodYeni") else None}

    def _is(self, i, d):
        now, a, on = self.saat(), self.b and self.b.a, d.get("on") is True
        if i in ("haber", "isik"):
            self._sakla(**{i: on})
        elif i == "arka":
            n = d.get("no")
            if n not in (0, *GEZGIN) or isinstance(n, bool):
                return "İşaret numarası 3 ile 9 arasında olmalı"
            self._sakla(arka=n)
        elif a is None:
            return "Ön kartta oyun yazılımı yok"
        elif i == "talimBasla":
            if not any(q[1] == "hedef" for q in self.kutu.values()):
                return "Hedef kutusu duyulmuyor. Kutuyu aç ve araca yaklaştır."
            self.talim.basla(now)
        elif i == "talimBitir":
            self.talim.durum = "yok"
        elif i == "duello":
            self.duello.ac(on)
        elif i == "kapiSil":
            self.kapi.sifirla()
        elif i == "stopKip":
            k = d.get("kip")
            if k not in (0, 1, 2) or isinstance(k, bool):
                return "Ayar kabul edilmedi"
            if k and not a.v["arac"]:
                return "Önce düğmeyi eşleştir"
            if not self.p.kumanda.hareketsiz():
                return DUR
            return self._yaz(kip=k)
        elif i in ("kodYaz", "kodYeni"):
            if not self.p.kumanda.hareketsiz():
                return DUR
            k = radyo.saha_kodu() if i == "kodYeni" else radyo.kod_duzelt(d.get("kod", ""))
            if k is None:
                return "Kod 16 harf ve rakamdır. Öbür aracın ekranındakini aynen yaz"
            return self._yaz(saha=k)
        elif i == "esle":
            if not self.p.kumanda.hareketsiz():
                return DUR
            if self.esle["durum"] != "araniyor":
                self.esle = {"durum": "araniyor"}
                threading.Thread(target=self._esle, name="kutu-esle", daemon=True).start()
        elif i != "kod":
            return "İstek anlaşılmadı"
        return None

    def _yaz(self, **k):
        try:
            with self._kilit:
                self.b.a.yaz(**k)
        except OSError as exc:
            log.error("Radyo ayarı yazılamadı: %s", exc)
            return "Ayar kaydedilemedi, hafıza kartı dolu ya da bozuk"
        return None

    def _esle(self):
        """USB ile takılan kutuya anahtar yazar. Yeni STOP düğmesi yeni araç anahtarı getirir: eski (kayıp) düğme o anda geçersizdir."""
        yeni = secrets.token_bytes(16)
        try:
            tur, no = radyo.kutu_esle(*self.seri(), self.b.a, yeni)
        except radyo.KutuYok as exc:
            self.esle = {"durum": "hata", "metin": str(exc)}
            return
        except Exception:
            log.exception("Kutu eşleme")
            self.esle = {"durum": "hata", "metin": "Kutuyla konuşulamadı. Kabloyu çıkarıp yeniden tak"}
            return
        if tur == "stop":
            if h := self._yaz(arac=yeni.hex(), kip=max(radyo.SK_DUGME, self.b.a.v["kip"])):
                self.esle = {"durum": "hata", "metin": h}
                return
        log.warning("Kutu eşleşti: %s %d", tur, no)
        self.esle = {"durum": "tamam", "tur": tur}

    def ozet(self):
        now, h, t = self.saat(), self.haber, self.talim
        d = {"arka": self.v["arka"], "haberAcik": self.v["haber"], "isikAcik": self.v["isik"], "olay": self.olay, "radyo": None}
        if self.b is None:
            return d
        u = h.uyari
        return {**d, "radyo": self.b.kurulu(now), "stop": self.b.dugme(now), "esle": self.esle, "gaz": round(self.k, 2),
                "komsu": [{"no": k, "kmh": round(q["v"] * 3.6, 1), "dur": bool(q["b"] & radyo.RA_STOP), "duello": bool(q["b"] & RA_DUELLO), "onde": bool(q["isaret"]) and h.onde(now, q["isaret"])}
                          for k, q in sorted(h.komsu.items())],
                "uyari": u and {"onde": u[2]}, "isik": self.isik.ozet(now, h),
                "kutular": [{"no": k, "tur": q[1], "pil": bool(q[2] & radyo.KB_PIL), "engel": bool(q[2] & radyo.KB_ENGEL)} for k, q in sorted(self.kutu.items()) if q[1]],
                "talim": {"durum": t.durum, "kalan": max(0, math.ceil(TALIM_S - (now - t.bas))) if t.durum == "suruyor" else 0, "isabet": t.isabet, "atis": t.atis, "eniyi": self.v["eniyi"], "rekor": t.rekor},
                "kapi": {"turlar": self.kapi.turlar[-10:], "eniyi": self.v["kapi_eniyi"], "belirsiz": self.kapi.belirsiz, "bekliyor": self.kapi.benim is not None},
                "duello": {"acik": self.duello.acik, "can": self.duello.can, "puan": self.duello.puan, "vuruldu": self.duello.carpan(now) < 1.0}}

    def kapat(self):
        self.kayit.kapat()


def sure_yaz(ms):
    s = ms / 1000
    return (f"{int(s // 60)}:{s % 60:06.3f}" if s >= 60 else f"{s:.3f}").replace(".", ",") + ("" if s >= 60 else " sn")


def seri_kapilar(cfg, bos):
    """Gerçek araç: başka işte kullanılmayan USB seri kapıları. bos(): sahiplenilmemiş kapılar."""
    try:
        import serial
    except ImportError as exc:
        raise radyo.KutuYok("Araçta seri port yazılımı yok (python3-serial)") from exc
    dolu = {os.path.realpath(p) for p in (cfg["leds"].get("port"), (cfg.get("nav") or {}).get("gnss_port"), cfg["can"].get("bridge_port")) if p and p != "auto"}
    return [p for p in bos() if os.path.realpath(p) not in dolu], lambda y: serial.Serial(y, 115200, timeout=0.2, write_timeout=0.5, exclusive=True)


def kur(app, pilot, cfg, sim, crc16, bos, hava=None):
    """build_app'ten, en son: gaza en son o bakar."""
    import olcum_kaydi
    if cfg["drive"] == "yok":
        return None
    dizin, b, udp = olcum_kaydi.klasor(sim).parent, None, None
    z = pilot.zones
    if z is not None and cfg["kapisma"]["radyo"] and "F" in cfg["donanim"]["kartlar"]:
        b = z.radyo = radyo.Baglanti(radyo.Anahtarlar(dizin / "radyo.json"), crc16, cfg["kapisma"]["ir_alici"])
        on = next((q for q in getattr(z.bus, "zones", ()) if q.zone == "F"), None)
        if sim and on is not None:
            if hava is None:
                try:
                    udp = radyo.HavaUdp()
                except OSError as exc:
                    log.warning("Benzetim havası açılamadı: %s", exc)
            on.radyo = radyo.SimKart(1 + secrets.randbelow(1 << 30), udp.yay if udp else None)
            if hava is not None:
                on.radyo.hava_ = hava.bagla(on.radyo.havadan)
            for q in z.bus.zones:
                q.ir_alici = cfg["kapisma"]["ir_alici"] and q.zone in "FR"
                q.paired, q.t_hello = False, -1.0            # özellikleri yeniden bildirsin
    seri = (lambda: (radyo.SAHTE_KAPI, radyo.SahteKutu)) if sim else (lambda: seri_kapilar(cfg, bos))
    s = pilot.saha = Saha(pilot, cfg, dizin, baglanti=b, seri=seri)
    if udp:                                                  # benzetimde atış da havadan gider: nişan yoktur, duyan herkes vurulur
        arka = next(q for q in z.bus.zones if q.zone == "R")
        on.radyo.oku, on.radyo.ir = udp.oku, lambda kod: arka.ir_vurus(kod, z.bus.now)
        ir = z.ir
        z.ir = lambda kod: (udp.yay(bytes([0x49, kod & 255])), ir(kod))[1]
    oku = pilot.telemetry
    pilot.telemetry = lambda: {**oku(), "saha": s.ozet()}

    async def kapat(app):
        s.kapat()
        if udp:
            udp.kapat()
    app.on_cleanup.append(kapat)
    return s
