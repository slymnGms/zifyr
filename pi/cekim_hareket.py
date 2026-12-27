# -*- coding: utf-8 -*-
"""Tek dokunuşla çekim hareketleri ve evcil hayvan bakış turu (../cekimler.md). cekim_bag.py bağlar.

Yavaş geri çekilme, yaklaşma ve yay: araç kısa bir yolu kendi yürür, bu sırada ön kamerayı kaydeder. Bakış turu: kısa yay, dur, bak;
kıpırdayan bir şey görünce uzaktan bir fotoğraf çeker ve biter. Çıkış bir İSTEKTİR: Pilot.command'dan girer; STOP, kilit, park sensörü,
düşme algılama, çocuk modu ve hız sınırları onun üstündedir. geri_iz.py gibi yalnız düğme basılıyken gider; her durma nedeni kipi
KAPATIR, yeniden başlamak için yeniden basılır. Tur hiç geri gitmez. Gaz hiçbir zaman Garaj (Hız 1) sınırını aşmaz."""
import logging
import math
import time

import goruntu
from geri_iz import EN_AZ_GAZ, kis
from isaret_kip import expo_ters, ileri_tavan

log = logging.getLogger("zifyr")
KAYNAK = "cekim_hareket"
NABIZ_S, ONAY_S, KARE_BEKLE_S = 0.4, 0.5, 3.0
ONDE_M, ARKADA_M, YAKIN_M, YAN_M = 0.45, 0.40, 0.12, 0.05     # koridordaki engel (burundan, kuyruktan); arkada en yakın şey; iki yan
YAKLAS_DUR_M = 0.60                                            # yaklaşma öndeki şeye bu kadar kala biter
HAYVAN_M = 0.80                                                # turda önde bundan yakın bir şey varsa durur: korkutmasın, kuyruğa basmasın
HAYVAN_YAN_M = 0.25
YAKLASMA_M = 0.25                                              # araç dururken ön ölçüm bu kadar kısalırsa bir şey yaklaşıyordur
EGIM = 6.0
SON_S = 1.0                                                    # hareket bitince kayıt bu kadar daha sürer
# ad: (ekrandaki adı, yön, direksiyon −1…1 [+ sağ], yol m, hız m/sn)
HAREKET = {
    "geri": ("Geri çekilme", -1, 0.0, 2.0, 0.35),
    "yaklas": ("Yaklaşma", 1, 0.0, 2.5, 0.30),
    "yaysol": ("Sola yay", 1, -0.7, 1.6, 0.30),              # yarıçap ≈ 1,1 m, ≈ 85°
    "yaysag": ("Sağa yay", 1, 0.7, 1.6, 0.30),
    "hayvan": ("Bakış turu", 1, 0.7, 0.5, 0.25),              # yol: iki bakış arası
}
DURAK = 9                                                      # turda en çok bakış; 8 × 0,5 m ≈ dairenin üçte ikisi
BAK_S, OTUR_S, BAK_ARA_S = 3.0, 0.7, 0.35                      # duruşta bakma süresi; sallantı sönene kadar bekleme; iki kare arası
KIPIRTI = (0.02, 0.45)                                         # değişen görüntü payı: azı gürültü, çoğu ışık ya da aracın kendi sarsıntısı


class Bakis:
    """Dururken alınan karelerde kıpırtı. Kare çözme ayrı iş parçacığında (isci.ver), sürüş beklemez. Tür ayırmaz: insan da sayılır."""

    def __init__(self, isci, cam):
        self.isci, self.cam = isci, cam
        self.sifirla()

    def sifirla(self):
        self.onceki, self.ust, self.t, self.mesgul, self.tur = None, 0, -1e9, False, object()

    def adim(self, now):
        """Dönüş: kıpırtı kesinleşti mi (art arda iki karşılaştırma)."""
        if not self.mesgul and now - self.t >= BAK_ARA_S:
            f = self.cam.frame
            if f:
                self.t, self.mesgul = now, True
                self.isci.ver(self._bak, f, self.tur)
        return self.ust >= 2

    def _bak(self, jpeg, tur):
        g = goruntu.gri(jpeg)
        if tur is not self.tur:                              # araç bu arada yürüdü
            return
        b = g and goruntu.blok_ort(g)
        if b and self.onceki:
            self.ust = self.ust + 1 if KIPIRTI[0] <= goruntu.degisen(self.onceki, b) <= KIPIRTI[1] else 0
        self.onceki, self.mesgul = b or self.onceki, False


class CekimHareket:
    def __init__(self, pilot, cfg, bag, saat=None):
        """bag: cekim_bag.Cekim (video, gizli, kam, isci)."""
        self.p, self.cfg, self.bag, self.saat = pilot, cfg, bag, saat or time.monotonic
        g = cfg["geometry"]
        self.L, self.maks, self.vf = g["wheelbase_m"], math.radians(g["max_steer_deg"]), g["v_full_mps"]
        self.var = pilot.oz["cekim_hareketi"]["acik"]
        self.bakis = Bakis(bag.isci, bag.kam.get("on"))
        self.durum, self.ad, self.neden, self.tamam, self.sira = "kapali", None, None, False, 0      # kapali | hazir | gidiyor | bakiyor | cekiyor
        self.sahip, self._yazan, self._bitir_t, self._foto = None, False, None, None
        self._sifirla(-1e9)

    def _sifirla(self, now):
        self.nabiz_t = self.bas_t = self.dur_t = now
        self.yol = self.ref = self.I = self.takili = self.hizli = self.yavas = 0.0
        self.yurudu, self.durak, self.on_ref = False, 1, None

    @property
    def acik(self):
        return self.durum != "kapali"

    # ---- koşullar ----
    def tavan(self, yon):
        """Pilot.apply'ın bu yönde uygulayacağı gaz tavanı (oradaki sınırların en küçüğü), en çok Garaj."""
        p, c = self.p, self.p.cfg
        garaj = c["modes"][0]["limit"]
        if yon < 0:
            return min(garaj, p.geri_iz.geri_tavan())
        return ileri_tavan(p, garaj)

    def limit(self, x):
        """Pilot._limit: hareket sürerken geçerli mod ne olursa olsun gaz Garaj sınırını aşmaz."""
        return min(x, self.p.cfg["modes"][0]["limit"]) if self.acik and self.p.source == KAYNAK else x

    def hiz(self, ad):
        _, yon, _, _, v = HAREKET[ad]
        return min(v, 0.9 * self.tavan(yon) * self.vf)

    def _koridor(self, yon, s):
        """Gidilecek yayda ilk engele uzaklık (m) ya da None. Asistan dururken öne bakar: aynı hesap iki yön için burada."""
        pa = self.p.pa
        saklanan = pa.near, pa.hits, pa.points
        d = pa.path_dist(list(self.p.sonar.units.values()), s * self.maks, yon)
        pa.near, pa.hits, pa.points = saklanan
        return d

    def _engel_goruldu(self, ad):
        p, (_, yon, s, _, _) = self.p, HAREKET[ad]
        c = p.clearance
        for k, y in (("left", "Solda engel çok yakın"), ("right", "Sağda engel çok yakın")):
            d = c(k)
            if d is not None and d < (HAYVAN_YAN_M if ad == "hayvan" else YAN_M):
                return "Yanda bir şey var" if ad == "hayvan" else y
        d, asistan = self._koridor(yon, s), self._yazan and p.pa.stage in ("brake", "stop")
        if yon < 0:
            a = c("rear")
            return "Arkada engel var" if d is not None and d < ARKADA_M or a is not None and a < YAKIN_M or asistan and p.sonar.direction < 0 else None
        on = c("front")
        if ad == "hayvan" and on is not None and on < HAYVAN_M:
            return "Önde yakında bir şey var"
        if ad == "yaklas" and self.acik:                     # öndeki şeye yaklaşmak işin kendisi; bitişi _denetle söyler
            return "Önde engel var" if asistan else None
        return "Önde engel var" if d is not None and d < (YAKLAS_DUR_M + 0.3 if ad == "yaklas" else ONDE_M) or asistan and p.sonar.direction > 0 else None

    def _ortak(self, now, acarken):
        """Her harekette geçerli nedenler."""
        p, n = self.p, []
        if "on" not in self.bag.kam:
            n.append("Bunun için ön kamera gerekir")
        elif self.bag.gizli():
            n.append("Gizlilik açık, kameralar kapalı")
        if p.locked:
            n.append("Araç kilitli")
        elif e := p.engel_nedeni(now):
            n.append(("İ" if e[0] == "i" else e[0].upper()) + e[1:])
        if p.ilk:
            n.append("İlk deneme kipi açık")
        elif p.olculmemis:
            n.append("Aracın hızı ve freni ölçülmedi")
        if not p.sonar.available:
            n.append("Park sensörleri bağlı değil")
        if not p.assist:
            n.append("Sürüş asistanı kapalı")
        if p.esp is None or p.esp.wheel_speed() is None or p.kayip.kopuk:
            n.append("Tekerlek hız sensörü ölçmüyor")
        if p.battery.state in ("low", "cutoff") or p.battery.stop:
            n.append("Batarya zayıf")
        h = p.yardim.h
        if abs(h.yokus) > EGIM or abs(h.yan) > 2 * EGIM:
            n.append("Zemin eğimli")
        if acarken:
            if p.isaret and p.isaret.aktif:
                n.append(f"Önce şunu bitir: {p.isaret.aktif.ad}")
            elif p.geri_iz.acik:
                n.append("Önce şunu bitir: Geri çıkma")
            if p.konfor.sabit.acik:
                n.append("Hız sabitleme açık")
            if p.yetki and p.yetki.misafir():
                n.append("Araç misafirde")
            if not n:
                if abs(p.v) > 0.03:
                    n.append("Araç hareket ediyor")
                elif abs(p.inp["t"]) > 0.02 or abs(p.inp["s"]) > 0.05:
                    n.append("Gazı ve direksiyonu bırak")
        return n

    def _ozel(self, ad, acarken):
        """Yalnız bu hareketin nedenleri."""
        p, yon, n = self.p, HAREKET[ad][1], []
        if u := p.sonar.unknown("rear" if yon < 0 else "front"):
            n.append(f"Arka park sensörü ölçmüyor: {', '.join(u)}" if yon < 0 else f"Ön park sensörü ölçmüyor: {', '.join(u)}")
        if yon < 0:                                          # geri viteste ESC fren yapmaz ve sürücü arkayı görmez: geri_iz ile aynı şart
            if not p.dusme.acik:
                n.append("Düşme algılama kapalı")
            elif "yok" in p.dusme.durum.values():
                n.append("Düşme sensörü ölçmüyor")
            elif p.dusme.kesik[-1]:
                n.append("Arkada zemin yok")
        elif p.dusme.kesik[1]:
            n.append("Önde zemin yok")
        if yon > 0 and p.park and (acarken or not p._park_auto):
            n.append("Park modu açık")
        if not n and self.tavan(yon) < EN_AZ_GAZ:
            n.append("İzin verilen hız, motorun en düşük gazından az")
        if not n and (e := self._engel_goruldu(ad)):
            n.append(e)
        return n

    def engeller(self, now, ad, acarken=True):
        return self._ortak(now, acarken) or self._ozel(ad, acarken)

    # ---- aç / kapat ----
    def _kapat(self, neden, tamam=False):
        if not self.acik:
            return
        log.warning("%s durdu: %s", HAREKET[self.ad][0], neden)
        self.durum, self.neden, self.tamam, self.sahip = "kapali", neden, tamam, None
        self.sira += 1
        self._bitir_t = self.saat() + SON_S
        self.bakis.sifirla()

    def komut_geldi(self, kaynak):
        """Pilot.command: sürücüden gelen her komut hareketi o anda bitirir."""
        if kaynak != KAYNAK:
            self._kapat("Sürüşü sen aldın")

    def mesaj(self, d, kim):
        """{"type": "cekimHareket", "is": "bas" | "tut" | "birak", "hareket": ad}. Dönüş: yalnız o telefona yanıt ya da None."""
        now, istek, ad = self.saat(), d.get("is"), d.get("hareket")
        red = lambda y: {"type": "cekimHareketYanit", "tamam": False, "yazi": y}      # noqa: E731
        if istek == "bas" and self.var and isinstance(ad, str) and ad in HAREKET:
            if self.acik:
                return None if kim == self.sahip else red("Çekim hareketi başka ekrandan sürüyor")
            if n := self.engeller(now, ad):
                return red(n[0])
            p, v = self.p, self.bag.video
            if ad != "hayvan":
                if e := v.basla(now, p, "hareket"):          # kayıt başlamıyorsa araç da kıpırdamaz; açık video olduğu gibi sürer
                    return red(e)
            self._bitir_t = None
            if HAREKET[ad][1] < 0 and not p.park:            # düşük güç ve arka kamera; ileri sürünce kendiliğinden kapanır
                p.park, p._park_auto = True, True
            self._sifirla(now)
            self.bakis.sifirla()
            self.ad, self.durum, self.neden, self.tamam, self.sahip, self._foto = ad, "hazir", None, False, kim, None
            self._yazan = True                               # sürüş hemen alınır: boşta duran ekranın sıfırları araya girip kapatmasın
            p.command(KAYNAK, 0.0, 0.0, False)
            log.warning("%s AÇIK", HAREKET[ad][0])
            return {"type": "cekimHareketYanit", "tamam": True}
        if kim == self.sahip:
            if istek == "tut":
                self.nabiz_t = now
            elif istek == "birak":
                self._kapat("Düğmeyi bıraktın")
        return None

    # ---- çevrim ----
    def adim(self, now, dt):
        """Buradaki bir hata sürüşü durdurmasın: özellik kendini kapatır, gaz kesilir."""
        if not self.var:
            return
        try:
            self._adim(now, dt)
        except Exception:
            log.exception("Çekim hareketi hata verdi, kapatıldı")
            self.var = False
            self._kapat("Çekim hareketi yazılımı hata verdi")
            if self.p.source == KAYNAK:
                self.p.release(self.neden)

    def _adim(self, now, dt):
        p, v = self.p, self.bag.video
        if self.acik:
            self._denetle(now)
        gaz, s = self._sur(now, dt) if self.acik else (0.0, 0.0)
        if not self.acik:
            if self._yazan and p.source == KAYNAK:
                p.release(self.neden or "Çekim hareketi bitti")
            self._yazan = False
            if self._bitir_t is not None and now >= self._bitir_t:
                self._bitir_t = None
                if v.acik and v.kaynak == "hareket":
                    v.bitir()
            return
        yon = HAREKET[self.ad][1]
        p.command(KAYNAK, yon * kis(gaz / max(1e-3, self._komut_tavani(yon)), 0.0, 1.0), expo_ters(s, self.cfg["steer_expo"], p.dir_oran()), False)

    def _komut_tavani(self, yon):
        """command(±1)'in vereceği gaz. Kenar koruması (dusme.py) ileri tavanı da indirir: _limit'e bölünürse araca istenenin üçte biri gider."""
        return self.tavan(yon)

    def _denetle(self, now):
        p, v = self.p, abs(self.p.v)
        if n := self.engeller(now, self.ad, acarken=False):
            return self._kapat(n[0])
        if now - self.nabiz_t > NABIZ_S:
            return self._kapat("Telefon bağlantısı koptu")
        if HAREKET[self.ad][1] < 0 and not p.park:
            return self._kapat("Park modu kapatıldı")
        if self.ad != "hayvan" and not self.bag.video.acik:
            return self._kapat("Kayıt durdu")
        pay = 0.02 + v * 0.05 + v * v / (2 * p.pa.a["coast_mps2"])
        if self.ad == "yaklas" and (d := p.clearance("front")) is not None and d - pay <= YAKLAS_DUR_M:
            return self._kapat("Yaklaşma bitti", tamam=True)
        if self.ad != "hayvan" and self.yol + pay >= HAREKET[self.ad][3]:
            self._kapat(f"{HAREKET[self.ad][0]} bitti", tamam=True)

    def _sur(self, now, dt):
        """Dönüş: (gaz 0…1 [gerçek çıkış], direksiyon −1…1 [+ sağ])."""
        ad, v = self.ad, abs(self.p.v)
        _, _, s, yol, _ = HAREKET[ad]
        self.yol += v * dt
        if ad == "hayvan":
            if self.durum != "gidiyor":
                self._bak(now, v)
                return 0.0, s
            if self.yol + v * v / (2 * self.p.pa.a["coast_mps2"]) >= yol:
                self.durum, self.dur_t, self.ref, self.I = "hazir", now, 0.0, 0.0
                return 0.0, s
        elif now - self.bas_t < ONAY_S or not self.bag.video.kare_n:      # ilk kare yazılmadan araç yürümez
            if now - self.bas_t > KARE_BEKLE_S:
                self._kapat("Kameradan görüntü gelmiyor")
            return 0.0, s
        self.durum = "gidiyor"
        kalan = max(0.0, yol - self.yol)
        hedef = min(self.hiz(ad), max(0.12, math.sqrt(0.5 * kalan)))      # kalkış ve bitiş yumuşak: görüntü sarsılmasın
        self.ref += kis(hedef - self.ref, -0.3 * dt, 0.3 * dt)
        self.hizli = self.hizli + dt if v > self.hiz(ad) + 0.25 else 0.0
        self.takili = self.takili + dt if v < 0.02 else 0.0
        # Yürürken ölçülen hız birden düşerse tel kopmuş ya da araç takılmış olabilir: hız denetimi gazı açmadan bırak
        self.yurudu = self.yurudu or v > 0.1
        self.yavas = self.yavas + dt if self.yurudu and v < 0.5 * self.ref else 0.0
        neden = ("Araç hızlandı" if self.hizli > 0.2 else "Teker hızı kesildi, araç takılmış ya da sensör susmuş olabilir" if self.yavas > 0.4
                 else "Araç kıpırdamıyor, takılmış olabilir" if self.takili > 3.0 else None)
        if neden:
            self._kapat(neden)
            return 0.0, s
        fark = self.ref - v
        self.I = kis(self.I + 0.05 * fark * dt, -0.03, 0.05)
        return (0.0 if v > hedef + 0.08 else kis(self.ref / self.vf + 0.05 * fark + self.I, EN_AZ_GAZ, self.tavan(HAREKET[ad][1]))), s

    def _bak(self, now, v):
        """Bakış turu, araç dururken: kıpırtı ara, yaklaşan varsa bitir, süre dolunca sonraki durağa geç."""
        if self.durum == "cekiyor":
            if self._foto is not None:
                hata, self._foto = self._foto, None
                self._kapat(hata or "Kıpırtı görüldü, fotoğraf çekildi", tamam=not hata)
            return
        if v > 0.02 or now - self.dur_t < OTUR_S:
            self.dur_t = now if v > 0.02 else self.dur_t
            return
        if self.durum == "hazir":
            self.durum, self.on_ref = "bakiyor", self.p.clearance("front")
            self.bakis.sifirla()
        on = self.p.clearance("front")
        if on is not None and (self.on_ref is None or on < self.on_ref - YAKLASMA_M):      # menzile yeni giren de yaklaşandır
            return self._kapat("Önden bir şey yaklaşıyor")
        if self.bakis.adim(now):
            self.durum = "cekiyor"
            self.bag.isci.ver(self._cek)
        elif now - self.dur_t > OTUR_S + BAK_S:
            if self.durak >= DURAK:
                return self._kapat("Tur bitti, kıpırdayan bir şey görülmedi", tamam=True)
            self.durak += 1
            self.durum, self.yol, self.ref, self.I, self.yurudu, self.yavas, self.takili = "gidiyor", 0.0, 0.0, 0.0, False, 0.0, 0.0

    def _cek(self):                                          # iş parçacığı
        try:
            self.p.konfor.foto.cek()
            self._foto = ""
        except OSError as exc:
            self._foto = str(exc) if exc.errno is None else "Fotoğraf diske yazılamadı"

    # ---- panel ----
    def ozet(self):
        now, ad = self.saat(), self.ad
        ortak = [] if self.acik else self._ortak(now, True)
        return {"durum": self.durum, "ad": ad, "neden": self.neden, "tamam": self.tamam, "sira": self.sira, "durak": self.durak, "durakSayi": DURAK,
                "kalan": round(max(0.0, HAREKET[ad][3] - self.yol), 1) if self.acik else None,
                "engel": {} if self.acik else {a: (ortak or self._ozel(a, True) or [None])[0] for a in HAREKET}}
