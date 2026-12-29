"""Zifyr: işaret tanıma, tur sayacı, "beni takip et" ve çizgi takibini Pilot'a bağlar. zifyr.py yalnız bu dosyayı bilir.

Pilot'un çağırdıkları: adim() (50 Hz), komut_geldi(), limit(), telemetri(), mesaj() (telefondan). Hiçbiri beklemez.
Kurallar (../isaret-ve-takip.md): iki kip de açılışta her zaman KAPALI; telefon basılı onay verir; açık kaldığı sürece telefondan
nabız ister; sürücünün her komutu kipi hemen kapatır; asistan ve park sensörleri ikisinin de üstündedir; ikisi aynı anda açılamaz."""
import copy
import logging
import math
import threading
import time

import cizgi
import isaret
import takip
import tur
import tur_ek

log = logging.getLogger("zifyr")
NABIZ_S = 0.5                   # WS_TIMEOUT ile aynı: telefon bu kadar susarsa araç yumuşakça durur


def ayarla(cfg):
    """config.json → "isaret" bölümü, varsayılanların üstüne."""
    a = copy.deepcopy(isaret.VARSAYILAN)
    u = cfg.get("isaret") or {}
    for k, v in u.items():
        if k in ("tur", "takip") or k.startswith("_"):
            continue
        if isinstance(v, dict) and isinstance(a.get(k), dict):
            a[k].update(v)
        else:
            a[k] = v
    a["burun_m"] = cfg["geometry"]["front_m"]
    return a, u.get("tur") or {}, u.get("takip") or {}


def expo_ters(y, e, azalma):
    """Pilot.apply'daki direksiyon eğrisinin tersi: istenen açı oranını verecek çubuk değeri."""
    y = max(-1.0, min(1.0, y / max(0.2, azalma)))
    a, b = 0.0, 1.0
    for _ in range(20):
        m = (a + b) / 2
        a, b = (m, b) if (1 - e) * m + e * m ** 3 < abs(y) else (a, m)
    return math.copysign((a + b) / 2, y)


def ileri_tavan(p, tavan):
    """command(1)'in vereceği gaz: Pilot.apply'ın ileri tavanlarının en küçüğü, en çok tavan. Komut buna bölünür; yalnız _limit'e
    bölünürse kenar koruması (dusme.py) takılı araçta kip istediğinin üçte birini alır. Hiçbir sınırı değiştirmez."""
    t = min(tavan, p._limit(False), p.akim.tavan, p.cfg["park"]["forward_limit"] if p.park else 1.0)
    t = p.dusme.sinir(t, 1.0, p)[0]
    return min(t, p.koruma.sinir(t)) if p.koruma else t


class IsaretMerkezi:
    def __init__(self, pilot, kamera, cfg, tanici=None, saat=None):
        self.p, self.cfg = pilot, cfg
        self.saat = saat or time.monotonic
        self.ayar, ct, ck = ayarla(cfg)
        k = self.ayar["kamera"]
        gorev = {int(n): q["gorev"] for n, q in self.ayar["isaretler"].items()}
        self.tur = tur.TurSayaci(ct, gorev, k["en"] / 2 / k["fx"], ust=tur.gorus_ust(k))
        self.ek = tur_ek.TurEk(self, self.ayar, ct)          # bölümler, kalkış ışığı, işaret avı
        self.takip = takip.Takip(ck, cfg["geometry"], cfg["modes"][0]["limit"])
        self.cizgi = cizgi.Cizgi(self.ayar.get("cizgi") or {}, cfg["geometry"], cfg["modes"][0]["limit"])
        self.kipler = {"takip": self.takip, "cizgi": self.cizgi}
        self.kilit = threading.Lock()
        self.son = (-1e9, [])                               # son işlenen kare: (zaman, işaretler)
        self.son_c = (-1e9, [])                             # son karedeki bant parçaları
        self.cizgi_t = -1e9                                 # çizgi ekranı en son ne zaman açıktı
        self.izle_t = self.nabiz_t = self.bas_t = -1e9
        self.sahip = self.basan = self.basilan = None       # kipi açan telefon, düğmeye basan telefon (ws kimliği), hangi kip
        self._yazan = None                                  # şu an araca komut veren kip
        self.dinleyen = None                                # otonom.py: aynı kareleri okuyan öbür özellikler; "yanas" kipini de o ekler
        self.tanici = tanici or isaret.Tanici(self.ayar, kamera, self.gerekli, self.kare)

    @property
    def aktif(self):
        return next((k for k in self.kipler.values() if k.acik), None)

    def gerekli(self):
        """Tanıma yalnız biri kullanırken çalışır: ekranı açık, tur oturumu sürüyor ya da kip açık. Dönüş: ISARET | CIZGI."""
        now = self.saat()
        c = self.cizgi.acik or now - self.cizgi_t < 3.0
        i = self.tur.acik or self.takip.acik or self.ek.av.acik or now - self.izle_t < 3.0 or self.dinleyen is not None and self.dinleyen.gerekli(now)
        i = i or bool(getattr(self.p, "cekim", None) and self.p.cekim.bahce.acik) or bool(self.p.dinamik and self.p.dinamik.isaret_ister())
        return (isaret.ISARET if i else 0) | (isaret.CIZGI if c else 0)

    # Tanıma iş parçacığından
    def kare(self, t, bul):
        now = self.saat()
        with self.kilit:
            if bul is not None:
                self.son = (t, bul)
            if self.tanici.cizgi is not None:
                self.son_c = (t, self.tanici.cizgi)
        self.ek.kare(t, bul, now)                            # turdan önce: bölüm levhası biten turda kalsın
        self.tur.kare(t, bul, now)
        if self.dinleyen:
            self.dinleyen.kare(t, bul, now)
        if self.p.dinamik:
            self.p.dinamik.kare(t, bul, now)                 # slalom: başlangıç ve bitiş levhası

    # Sürüş döngüsünden
    def hedef(self, now, eski=0.4):
        t, bul = self.son
        q = [b for b in bul if b["no"] == self.takip.c["isaret"]]
        if now - t > eski or not q:
            return None
        if self.takip.acik and self.takip.x is not None:    # aynı işaretten iki tane varsa izlediğimize yakın olan
            f = self.takip.x - self.cfg["geometry"]["front_m"]
            b = min(q, key=lambda b: math.hypot(b["x"] - f, b["y"] - self.takip.y))
        else:
            b = min(q, key=lambda b: b["x"])
        return t, b["x"], b["y"]

    def engeller(self, now, K, acarken=True):
        """K kipinin açılamama (ya da kapanma) nedenleri, telefonda gösterilecek cümlelerle. Boşsa açılabilir."""
        p, n = self.p, []
        yon, yer = (1, "Ön") if getattr(K, "yon", 1) > 0 else (-1, "Arka")      # yalnız asistan.py'nin kipleri geri de gider
        kamerasiz = getattr(K, "kamerasiz", False)
        if not kamerasiz and (t := self.tanici.neden(now)):
            n.append(t)
        if p.locked:
            n.append("Araç kilitli")
        elif e := p.engel_nedeni(now):
            n.append(("İ" if e[0] == "i" else e[0].upper()) + e[1:])
        if (d := getattr(p, "dusme", None)) and d.kesik[yon]:
            n.append("Önde zemin yok" if yon > 0 else "Arkada zemin yok")
        if p.ilk:
            n.append("İlk deneme kipi açık")
        elif p.olculmemis:                                   # fren ve hız ölçülmeden duruş mesafesi bilinmez
            n.append("Aracın hızı ve freni ölçülmedi")
        if acarken and self.aktif not in (None, K):
            n.append(f"Önce şunu bitir: {self.aktif.ad}")
        if acarken and p.konfor.sabit.acik:
            n.append("Hız sabitleme açık")
        ozel = K not in (None, self.takip, self.cizgi)
        e = K.surerken(now, p) if ozel else None             # aşağıdaki sensör satırından önce: kısa belirsizlikte beklemeyi o başlatır
        if not p.sonar.available:
            n.append("Park sensörleri bağlı değil")
        elif getattr(p, "algisiz", None) == "ön mesafe sensörü yok":
            n.append("Ön park sensörü yok")
        elif u := [i for i in p.sonar.unknown("front" if yon > 0 else "rear")
                   if getattr(K, "kor_t", None) is None or p.sonar.units[i]["st"] != "skip"]:      # kısa belirsizlikte kip gazı kendisi kesti, bekliyor
            n.append(("Ön park sensörü ölçmüyor: " if yon > 0 else "Arka park sensörü ölçmüyor: ") + ", ".join(u))
        if not p.assist:
            n.append("Sürüş asistanı kapalı")
        if p.esp is None or p.esp.wheel_speed() is None:     # hız ölçülmeden hız sınırı da tutulamaz
            n.append("Tekerlek hız sensörü ölçmüyor")
        elif p.kayip.kopuk and not getattr(K, "kopuk_olur", False):      # sürerken sustu (duyu_kaybi.py): hız yalnız tahmin. Ayrık kip: sallan.py
            n.append("Tekerlek hız sensörü ölçmüyor")
        if e:
            n.append(e)
        if ozel and acarken and p.yetki and p.yetki.misafir():
            n.append("Araç misafirde")
        if p.battery.state in ("low", "cutoff") or p.battery.stop:
            n.append("Batarya zayıf")
        if p.park and (acarken and not kamerasiz or not p._park_auto):
            n.append("Park modu açık")
        if acarken and not n:
            if abs(p.v) > 0.05 or abs(p.inp["t"]) > 0.02:
                n.append("Araç hareket ediyor")
            if ozel:
                return n + [e for e in [K.engel(now, p)] if e]
            if K is self.cizgi:
                t, ad = self.son_c
                return n + [e for e in [K.uygun(ad if now - t < 0.4 else [])] if e]
            h = self.hedef(now)
            if h is None:
                n.append("Takip işareti görünmüyor")
            elif h[1] < self.takip.c["ac_yakin_m"]:
                n.append("İşaret çok yakın, biraz uzaklaş")
            elif h[1] > self.takip.c["ac_uzak_m"]:
                n.append("İşaret çok uzak, yaklaş")
        return n

    def limit(self, limit):
        """Pilot._limit: kip sürerken geçerli mod ne olursa olsun gaz Garaj sınırını aşmaz."""
        K = self.aktif
        return min(limit, K.tavan) if K and self.p.source == K.kaynak else limit

    def komut_geldi(self, kaynak):
        """Pilot.command: sürücüden (telefon, oyun kolu) gelen her komut kipi o anda bitirir."""
        K = self.aktif
        if K and kaynak != K.kaynak:
            log.warning("%s kapandı: sürücü devraldı (%s)", K.ad, kaynak)
            K.kapat("Sürücü devraldı", hemen=True)

    def _birak(self, K):
        self._yazan = None
        if self.p.source == K.kaynak:
            self.p.release(K.neden or f"{K.ad} bitti")

    def adim(self, now, dt):
        p, K = self.p, self.aktif
        self.tur.yol(now, p.v)
        self.ek.adim(now)
        if self._yazan and self._yazan is not K:            # kip bir komutla kapandıysa kaynak zaten sürücünündür
            self._birak(self._yazan)
        if K is None:
            return
        if K.durum != "duruyor":
            n = self.engeller(now, K, acarken=False)
            if p.locked or not p.power.drive_ok:
                K.kapat(n[-1] if n else "Araç kilitli", hemen=True)
            elif n:
                K.kapat(n[0])
            elif now - self.nabiz_t > NABIZ_S:
                K.kapat("Telefon bağlantısı koptu")
        elif p.locked or not p.power.drive_ok:
            K.kapat(None, hemen=True)
        if K.durum in ("takip", "kayip"):
            if K is self.cizgi:
                t, ad = self.son_c
                if now - t < 1.0:
                    K.gor(t, ad)
            elif h := self.hedef(now, 1.0):
                K.gor(*h)
        K.ust = lim = max(0.01, ileri_tavan(p, K.tavan))      # komut da kipin kendi hız hedefi de aynı tavana göre (cekim_hareket.py gibi)
        delta = p.out_s * math.radians(self.cfg["geometry"]["max_steer_deg"])
        r = K.adim(now, dt, p.v, delta, engel=p.pa.stage in ("brake", "stop"))
        if r is None:
            log.info("%s kapandı: %s", K.ad, K.neden)
            self._birak(K)
            return
        gaz, s = r
        t = gaz / lim if gaz > 0 else gaz / (K.geri_tavan(p) if getattr(K, "yon", 1) < 0 else self.cfg["reverse_limit"])
        self._yazan = K
        p.command(K.kaynak, max(-1.0, min(1.0, t)), expo_ters(s, self.cfg["steer_expo"], p.dir_oran()), False)

    def _izle(self, kip, now):
        if kip == "cizgi":
            self.cizgi_t = now
        else:
            self.izle_t = now

    # Telefondan
    def mesaj(self, d, kim):
        """{"type": "isaret", "is": …} iletileri. Dönüş: yalnız o telefona yanıt ya da None."""
        now, istek = self.saat(), d.get("is")
        if istek == "izle":
            self._izle("cizgi" if d.get("kip") == "cizgi" else "takip", now)
        elif istek == "nabiz":
            if kim == self.sahip:
                self.nabiz_t = now
        elif istek in ("takipBas", "cizgiBas"):                # parmak düğmeye değdi: süreyi araç tutar, telefon değil
            self.basan, self.basilan, self.bas_t = kim, istek[:5], now
            self._izle(istek[:5], now)
        elif istek in ("takipBirak", "cizgiBirak"):
            if kim == self.basan:
                self.basan = None
        elif istek in ("takipAc", "cizgiAc"):
            ad = istek[:5]
            K, sure = self.kipler[ad], now - self.bas_t
            if self.basan != kim or self.basilan != ad or not K.c["onay_s"] - 0.15 <= sure <= 5.0:
                return {"type": "isaretYanit", "tamam": False, "yazi": "Açmak için düğmeyi basılı tut"}
            self.basan = None
            n = self.engeller(now, K)
            if K.acik or n:
                return {"type": "isaretYanit", "tamam": False, "yazi": n[0] if n else f"{K.ad} zaten açık"}
            K.ac(now, self.son_c[1]) if K is self.cizgi else K.ac(now, *self.hedef(now)[1:])
            self.sahip, self.nabiz_t = kim, now
            log.warning("%s AÇIK", K.ad)
            return {"type": "isaretYanit", "tamam": True}
        elif istek in ("takipKapat", "cizgiKapat"):            # her telefon kapatabilir
            self.kipler[istek[:5]].kapat("Telefondan durduruldu")
        elif istek == "turAc" and not self.tur.acik:
            if n := self.tanici.neden(now) if self.tanici.hata or self.tanici.kamera is None else None:
                return {"type": "isaretYanit", "tamam": False, "yazi": n}
            self.ek.birak()
            self.tur.ac()
            self.ek.bolum.sifirla()
        elif istek == "turKapat":
            self.tur.kapat()
        elif istek == "gecmis":
            return {"type": "isaretGecmis", "oturumlar": self.tur.gecmis}
        else:
            return self.ek.mesaj(istek, d, now)
        return None

    def telemetri(self):
        now, ne = self.saat(), self.gerekli()
        izle, cizgide = ne & isaret.ISARET, ne & isaret.CIZGI
        h = self.hedef(now, 0.5) if izle else None
        asistan = self.p.pa.stage in ("slow", "brake", "stop")
        return {"isaret": {
            "neden": self.tanici.neden(now), "ms": self.tanici.ms,
            "gorunen": sorted({b["no"] for b in self.son[1]}) if izle and now - self.son[0] < 0.5 else [],
            "tur": self.tur.ozet(now), **self.ek.telemetri(now),
            "takip": {**self.takip.ozet(), "engel": [] if self.takip.acik or not izle else self.engeller(now, self.takip),
                      "gorulen": None if h is None else round(h[1], 2), "asistan": asistan, "onay_s": self.takip.c["onay_s"]},
            "cizgi": {**self.cizgi.ozet(), "engel": [] if self.cizgi.acik or not cizgide else self.engeller(now, self.cizgi),
                      "asistan": asistan, "onay_s": self.cizgi.c["onay_s"]}}}

    def close(self):
        self.tur.kapat()
        self.tanici.close()
        self.ek.close()
