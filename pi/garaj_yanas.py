# -*- coding: utf-8 -*-
"""Garaja geri geri yanaşma ve çıkış (../garaj.md § 4, garaj-sozlesme.md). Arka kamera göz dibindeki işareti (100–119) görür.

Garaj modu: kip_ortak.Kip'ten türer, çıkışı bir İSTEKTİR; kilit, asistan, düşme, STOP ve hız sınırı üstündedir. Kapanmayan otomatik fren
yalnız gözün kendi ağzını ve duvarlarını engel saymaz (haric); beklenenden yakın yankıda, işaret ya da garajın dip ölçümü yoksa olduğu gibi
keser. Kip kapanınca süzgeç de yoktur. Garajın taze izni olmadan kıpırdamaz, `goz` izni
olmadan huniye girmez. Huninin önünde hata 7 cm ya da 6°'yi aşarsa ileri çıkıp yeniden hizalanır, en çok üç kez. Hata huninin içinde aşılır ve
fren keserse de öyle yapar, ama yalnız bütün yankılar gözün kendi yüzeyiyse (_kendi_yankisi); beklenmeyen cisimde görev biter.

Göz çerçevesi: x gözden dışarı (+), ağız x = 0; y aracın sağına (+); yön 0: burun dışarıda, eksende. Nokta arka aks ortası (m, rad)."""
import collections
import itertools
import logging
import math

import garaj_yol
import oda
from kip_ortak import EN_AZ_GAZ, Kip, aci, kis, yol_bak

log = logging.getLogger("zifyr")
ILK, SON = 100, 119                                          # göz işaretleri; siyah kare 8 cm
Tip = collections.namedtuple("tip", ("huni", "isaret", "dayanak", "agiz", "dip"))
# Ölçüler çizimden: blender/v3/src/garaj.py ve tools/garaj_pit_yol.py. huni: bordürün başladığı yer; isaret: (derinlik, yana);
# dayanak: oturan aracın arka aksının derinliği; agiz: ağzın yarı açıklığı;
# dip: garajın dip algılayıcısının derinliği (T)
TIP = {"tek": Tip(0.32, (0.7594, 0.13), 0.564, 0.24, 0.775), "pit": Tip(0.10, (0.825, 0.0), 0.574, 0.276, 0.819)}
KAMERA = {"en": 640, "boy": 480, "fx": 471.0, "fy": 471.0, "ileri_m": 0.07, "yukseklik_m": 0.085, "egim_deg": 0.0, "gecikme_s": 0.08}      # ileri_m: arka akstan GERİYE; hepsi modelden (T)
# Aracın gördüğü göz: yan duvarlar, dip, tek garajda şarj kolu. (x0, y0, x1, y1), aynı çizimden; her duvar iki yanda da vardır
GOZ = {"tek": ((0.0, 0.24, -0.775, 0.24), (0.0, 0.24, 0.0, 0.27), (-0.775, 0.0, -0.775, 0.24), (-0.64, 0.0, -0.64, 0.011), (-0.71, 0.0, -0.71, 0.046)),
       "pit": ((0.0, 0.276, -0.1, 0.267), (-0.1, 0.267, -0.239, 0.267), (-0.24, 0.248, -0.825, 0.248), (0.0, 0.276, 0.0, 0.324), (-0.1, 0.324, -0.1, 0.6), (-0.825, 0.0, -0.825, 0.248))}
KONI, YANKI_M, YANKI_PAY = math.radians(40), 0.40, 0.06      # sensörün gördüğü yarım açı (geniş say); bundan uzak yankı aranmaz; yer ve ölçüm hatası
KONI_DAR, KENDI_PAY = math.radians(15), 0.025               # kendiliğinden yeniden denemenin daha sıkı ölçüsü (_kendi_yankisi)
DIP_PAY, DIP_S = 0.10, 0.15                                  # garajın dip ölçümüyle aracın yeri arasındaki en büyük fark; susma süresi
GORUS = math.radians(31)                                     # kamera yanlara 34° görür
TEKER_R = 0.05
SINIR_M, SINIR_RAD = 0.07, math.radians(6)                   # huninin önündeki en büyük hata
IYI_M, IYI_RAD = 0.04, math.radians(4)                       # yolun baştan hedefi
HIZALA = 3                                                   # en çok bu kadar yeniden hizalanma
KAYIP_S, BEKLE_S, SURE_S, YOL_SURE_S = 0.6, 30.0, 120.0, 300.0
ARA_S, YOL_ARA_S, ISIN_S = 3.0, 10.0, 10.0                  # başlarken işareti kıpırdamadan bekleme; yol görevinde oda işaretlerinden yerini arama; tanıma sürecinin açılması için ek üst sınır
LAMDA = (0.22, 0.28, 0.35, 0.45, 0.6)
FREN = "Otomatik fren gözün önünde durdurdu"
CISIM = "Gözde beklenmeyen bir şey var"
DIP_YOK = "Garaj uzaklığı ölçmüyor, araç göze girmez"
DERIN_M = -0.25                                              # huniden geri çıkış: arka aks bundan derindeyse denenmez (burun ağza yakın, pit yolu başka araca verilebilir)
ELLE_HIZ, ELLE_BAK_M = 0.30, 0.18                           # sürücü gözden elle çıkarken en yüksek hız (m/sn); direksiyonun duvara götürüp götürmediğine bakılan yol
YAN_EN_AZ = 0.012                                            # gözün içinde yan duvara en az (m)
KITLER = {"hiz": "Hız", "gizlilik": "Gizlilik"}
KOD = (("Düğmeyi", "surucu"), ("Sürücü", "surucu"), ("Telefon", "izin_bayat"), ("Araç kilitli", "dur"), ("Kilitli", "dur"), ("Araç kapalı", "dur"),
       ("Arkada engel", "engel"), ("Önde engel", "engel"), ("Önce şunu", "mesgul"), ("Araç hareket", "mesgul"), ("Motor sürücüsü hazırlanıyor", "mesgul"), ("Araç misafirde", "mesgul"),
       ("Hız sabitleme", "mesgul"), (DIP_YOK, "dip_yok"), (CISIM, "engel"), ("Garaj yazılımı", "hata"), ("Sürüş yazılımı", "hata"))


def olcum(b, fx=KAMERA["fx"]):
    """Arka kameranın gördüğü işaret → oda.olcum biçimi, aracın çerçevesinde. Kamera arkaya bakar: ileri ve sağ ters döner.
    Levhanın dönüklüğü sol ve sağ kenarın boy farkından çıkar: 8 cm'lik işaretin kare çözümü 1 m'den uzakta iki yönlüdür ve ters yanı
    seçebiliyor (yan hata 25 cm); kenar farkı yön değiştirmez, süzgeç ortalar. Köşeler isaret.Bulucu'nun kenar_uydur'uyla gelir."""
    f, r, _, sf, sr, _ = oda.olcum(b, 0.0)
    q, a = b["k"], None
    sol, sag = math.dist(q[0], q[3]), math.dist(q[1], q[2])
    if not b.get("kenarda") and min(sol, sag) > 8:
        a = aci(-math.asin(kis(fx * (1 / sag - 1 / sol), -0.9, 0.9)))
    return -f, -r, a, sf, sr, math.radians(1.0) + 0.07 * fx / max(8.0, min(sol, sag)) ** 2


class GarajYanas(Kip):
    kaynak, ad = "garaj", "Garaj modu"
    HIZ = 0.30

    def __init__(self, cfg, dizi, izin, tanici=lambda now: None):
        """izin(now): son geçerli {"yol", "goz", "dip"} ya da None (bayat). tanici(now): arka tanıma neden çalışmıyor ya da None."""
        super().__init__(cfg, dizi)
        self.izin, self.tanici = izin, tanici
        self.fx = ((cfg.get("isaret") or {}).get("arka_kamera") or KAMERA).get("fx", KAMERA["fx"])
        self.k_max = math.tan(self.maks) / self.L
        self.is_, self.no, self.tip, self.cik_yon = "gir", ILK, "tek", "duz"
        self.k = self.k_no = None
        self.goz_n = {t: [(x0 + (x1 - x0) * i / n, w * (y0 + (y1 - y0) * i / n)) for x0, y0, x1, y1 in L for w in (1, -1) for n in [max(1, round(math.hypot(x1 - x0, y1 - y0) / 0.03))]
                          for i in range(n + 1)] for t, L in GOZ.items()}
        self.konum, self.konum_yol, self.gor_t, self.gorunen = None, 0.0, -1e9, []
        self.evre, self.deneme, self.kod, self.bekliyor = None, 0, None, None
        self.lam, self.ref_s, self.kalan, self.oturdu = 0.35, 0.0, None, False
        self.disarida = False                                # çıkış hattı yolda duran araca verildi
        self.dip_t, self.sebep = -1e9, None                  # garajın son dip ölçümü; süzgecin neden kapalı olduğu
        self.hat, self.konum_m = None, None                  # garaj_yol.Hat: yarış alanına ya da oradan (yalnız görevde)

    # ---- yer ----
    def sec(self, is_, no, tip, yon="duz", hat=None):
        self.is_, self.no, self.tip, self.cik_yon, self.hat, self.konum_m, self.disarida = is_, no, tip, yon, hat, None, False
        if self.k_no != (no, tip):
            self.k, self.k_no, self.konum = None, (no, tip), None

    @property
    def t(self):
        return TIP[self.tip]

    def yol(self, now, ds, dth, bakiyor):
        """Her çevrimde: işaretten ve tekerden yer. bakiyor: arka tanıma çalışıyor."""
        if bakiyor and self.k is None:
            q = self.t.isaret
            self.k = oda.Kestirici({self.no: (-q[0], q[1], 0.0)})
        if self.k:
            self.k.yol(now, ds, dth)
        if self.k and self.k.hazir and now - self.gor_t < 1.0:
            self.konum, self.konum_yol = self.k.simdi(), 0.0
        elif self.konum:                                     # işaret görünmüyor: tekerle sürdür
            x, y, th = self.konum
            self.konum = x + ds * math.cos(th + dth / 2), y + ds * math.sin(th + dth / 2), aci(th + dth)
            self.konum_yol += abs(ds)
            if self.konum_yol > 3.0:
                self.konum = self.k = None                   # uzaktan dönünce baştan ölçülür
        if not bakiyor:
            self.k = None

    def kare(self, t, bul):
        k = self.k
        if bul is None:
            return
        self.gorunen = sorted(b["no"] for b in bul)
        if k is None:
            return
        en = [b for b in bul if b["no"] == self.no]
        if en:
            self.gor_t = t
        k.kare(t, [(self.no, olcum(min(en, key=lambda b: b["x"]), self.fx))] if en else [])

    def kesin(self, y_en=0.03, a_en=math.radians(2.5)):
        k = self.k
        return bool(k and k.hazir) and k.yayin[3] < y_en * 1.5 and k.P[2][2] < a_en ** 2

    # ---- hesap ----
    @property
    def esik(self):
        """Arka aksın izin beklediği yer: teker daha bordüre değmemiş."""
        return self.t.huni + TEKER_R + 0.02

    def _kappa(self, y, th, lam):
        return kis(-y / lam ** 2 + 2 * math.sin(th) / lam, -self.k_max, self.k_max)

    def _varis(self, x, y, th, lam):
        """Bu yerden geri gidilirse eşikteki (yan, yön) ya da None (işaret görüşten çıkar)."""
        mx, my = -self.t.isaret[0], self.t.isaret[1]
        n = 0
        while x > self.esik and n < 120:
            ds = min(0.04, max(0.01, x - self.esik))
            k = self._kappa(y, th, lam)
            th -= k * ds
            x -= ds * math.cos(th)
            y -= ds * math.sin(th)
            n += 1
            if abs(th) > 1.2 or abs(aci(math.atan2(my - y, mx - x) + math.pi - th)) > GORUS:
                return None
        return (y, th) if n < 120 else None

    def _en_iyi(self, yer):
        """(ceza, λ) ya da None."""
        en = None
        for lam in LAMDA:
            r = self._varis(*yer, lam)
            if r and (en is None or abs(r[0]) + 0.3 * abs(r[1]) < en[0]):
                en = abs(r[0]) + 0.3 * abs(r[1]), lam, abs(r[0]) < IYI_M and abs(r[1]) < IYI_RAD
        return en

    def _adaylar(self, p):
        """İleri çıkış denemeleri: (ceza, [(direksiyon, boy)]). Parça parça hesaplanır, sürüş döngüsünü bekletmez."""
        yer = self.konum
        if self.huniden:                                     # yanlar dar: girdiği düz çizgiden geri çıkar, direksiyon ancak bordürün önünde döner
            x, y, th = yer
            d = yol_bak(p, 0.0, 1)
            oda_ = 1.2 if d is None else min(1.2, d - 0.34)
            for i in range(9):
                boy = (self.esik + 0.10 + 0.08 * i - x) / math.cos(th)
                if boy > oda_ or x + boy * math.cos(th) > 1.8 - self.t.isaret[0]:
                    return
                r = self._en_iyi((x + boy * math.cos(th), y + boy * math.sin(th), th))
                yield (r[0] + 0.01 * boy, r[2], [(0.0, boy)]) if r else (1.0 + boy, False, [(0.0, boy)])
            return
        for s, cift in itertools.product((0.0, -0.25, 0.25, -0.5, 0.5, -0.75, 0.75, -1.0, 1.0), (False, True)):
            if cift and not s:
                continue
            d = yol_bak(p, s, 1)
            oda_ = 1.2 if d is None else min(1.2, d - 0.34)
            for boy in (0.08, 0.15, 0.22, 0.3, 0.38, 0.5, 0.65, 0.8, 1.0, 1.2):
                if boy > oda_:
                    break
                x, y, th = yer
                parca = [(s, boy / 2), (-s, boy / 2)] if cift else [(s, boy)]
                for q, b in parca:
                    n = max(1, int(b / 0.05))
                    for _ in range(n):
                        th += math.tan(q * self.maks) / self.L * b / n
                        x += b / n * math.cos(th)
                        y += b / n * math.sin(th)
                r = self._en_iyi((x, y, th)) if x < 1.8 - self.t.isaret[0] and x > self.esik + 0.05 else None
                yield (r[0] + 0.01 * boy, r[2], parca) if r else None

    # ---- koşullar ----
    def sensorler(self, p):
        return p.sonar.unknown("rear") + p.sonar.unknown("front")

    def ozel(self, now, p):
        if p.sonar.kapali:
            return f"{KITLER.get(p.kit, 'Bu')} kiti takılıyken kendiliğinden garaja girilmez: park sensörleri panelin arkasında"
        if self.geri_tavan(p) < EN_AZ_GAZ:
            return "Kenarda durabilecek hız, motorun en düşük gazından az"
        return self.tanici(now) if self.is_ == "gir" and self.evre in ("izin", "plan", "ileri", "geri", "yolgeri") and not self._yolda() else None

    def engel(self, now, p):
        return None if self.hat or self._ariyor(now) else self._yanlis_yer()      # yer daha bilinmiyorsa açılır ve kıpırdamadan arar

    def _yolda(self):
        """Görev yarış alanından başlıyor ve daha gözün önüne gelinmedi: göz işareti gerekmez."""
        return self.hat is not None and (self.is_ == "gir" or self.disarida) and self.evre in (None, "ara", "izin", "yol")

    def _yolda_mi(self, now, p):
        """Çıkış hattı yolun ortasında duran araca mı verildi? Yer göz işaretinden, o yoksa oda haritasından. Dönüş: neden sürülemiyor ya da None."""
        if self.konum is not None and self.konum_yol < 1.0:
            self.disarida = self.konum[0] > self.t.huni + 0.15
        elif now - self.evre_t > 1.0:                        # işarete kare gelecek kadar süre tanındı
            yan = [p.clearance(q) for q in ("left", "right")]
            if None not in yan and max(yan) < 0.15:          # iki yanda da duvar: gözdedir, oradan işaretsiz kalkmaz
                return "Araç gözün içinde ama göz işareti görünmüyor"
            self.disarida = True
        else:
            return "Göz işareti görünmüyor"
        return self._yol_engeli(ilk=True) if self.disarida else self._ariyor(now)

    def _ariyor(self, now):
        """Göz işareti neden hazır değil ya da None."""
        if self.is_ == "cik" and self.konum is not None and self.konum_yol < 1.0:      # az önce girdi: dipte işaret kameraya sığmaz
            return None
        if n := self.tanici(now):
            return n
        if now - self.gor_t > 0.5:
            return "Göz işareti görünmüyor, aracın arkasını göze çevir" if self.is_ == "gir" else "Göz işareti görünmüyor"
        if self.konum is None or not self.kesin(0.10, math.radians(8)):
            return "Göz işareti ölçülüyor, uzaksa biraz yaklaş"
        return None

    def _yol_engeli(self, ilk=False):
        """Oda haritasındaki yer hattı sürmeye yetiyor mu? Hattaki yeri de günceller."""
        y = self.a.yer()
        if y is None or y[3] > garaj_yol.HATA_M:
            return "Aracın yeri belirsiz, bir oda işaretine yaklaş"
        if not self.hat.yeri(y, ilk):
            return "Araç garajın verdiği hattın üstünde değil"
        return None

    def _yanlis_yer(self):
        x, y, th = self.konum
        if self.is_ == "gir":
            if x < self.esik - 0.05:
                return "Araç zaten huninin içinde, önce çıkar"
            if x > 1.0:
                return "Göz çok uzak, yaklaş"
            if abs(th) > math.radians(45) or abs(y) > 0.5:
                return "Aracın arkasını göze çevir"
        elif x > self.t.huni + 0.15:
            return "Araç gözün içinde değil"
        return None

    # ---- aç / kapat ----
    def ac(self, now):
        super().ac(now)
        self.evre, self.deneme, self.kod, self.bekliyor, self.oturdu = "ara", 1, None, "izin", False
        self.evre_t = self.ac_t = now
        self.dip_t, self.sebep, self.disarida, self.hat_kay, self.geri_kesik = -1e9, None, False, 0.0, False
        self.ref_s, self.parca, self.kalan, self.dur_t, self.geri_dene, self.bekle_t, self.kes = 0.0, [], None, None, True, None, None
        self.huniden, self.asti, self.yabanci = False, False, False      # huniden ileri çıkılıyor; fren keserken: sınır aşıldı mı, açıklanamayan yankı oldu mu
        self.yon = -1 if self.is_ == "gir" and not self.hat else 1

    def kapat(self, neden, hemen=False, tamam=False, kod=None):
        if self.acik:
            super().kapat(neden, hemen, tamam)
            n = self.neden
            self.kod = kod or self.kod_bul(n)
            self.evre = self.bekliyor = None

    @staticmethod
    def kod_bul(n):
        """Ortak koşulların cümlesinden sözleşmenin kodu."""
        return next((k for bas, k in KOD if n.startswith(bas)), None) or ("kit" if "kiti takılıyken" in n else "isaret_yok" if "şaret" in n or "kamera" in n.lower() else "sensor")

    def _gec(self, now, evre):
        self.evre, self.evre_t, self.dur_t, self.kes = evre, now, now, None
        self.yon = 1 if evre in ("ileri", "cik", "don", "yol") else -1
        self._hiz_sifirla()

    def _planla(self, now):
        self._gec(now, "plan")
        self.arama, self.aday, self.huniden = None, None, False

    # ---- sürüş ----
    @staticmethod
    def _hiz(kalan, en):
        return min(en, max(0.18, math.sqrt(0.5 * max(0.0, kalan))))

    def _kay(self, v):
        """Gaz kesilince gidilecek yol."""
        return 0.01 + abs(v) * 0.05 + v * v / (2 * self.a.p.pa.a["coast_mps2"])

    def _kesti(self, now, v, engel):
        """Otomatik fren aracı durdurdu mu. Tek karelik kesmeler ve yavaşlatma sayılmaz: 1,5 sn'dir yerinde ve o arada fren kesti."""
        yer = self.a.olcer.toplam
        if self.kes is None or yer - self.kes[1] > 0.01 or abs(v) > 0.03:
            self.kes = [now, yer, False]
        self.kes[2] = self.kes[2] or bool(engel) or self.a.p.pa.stage == "slow"
        return self.kes[2] and now - self.kes[0] > 1.5

    def sur(self, now, dt, v, engel):
        try:
            return self._sur(now, dt, v, engel)
        except Exception:                                    # kendi hatasında mod da fren süzgeci de o anda biter
            log.exception("garaj modu hata verdi")
            return self.kapat("Garaj yazılımı hata verdi, aracı yeniden başlat", kod="hata")

    def _sur(self, now, dt, v, engel):
        p, z = self.a.p, self.izin(now)
        engel = engel and p.sonar.direction == self.yon      # yön değişirken fren hâlâ öbür yönün engelini söyler
        if now - self.ac_t > (YOL_SURE_S if self.hat else SURE_S):
            return self.kapat("Süre doldu, görev bitmedi", kod="sure")
        if z and z["dip"] is not None:
            self.dip_t = now
        if self.evre == "ara":                               # yeri belli olana kadar kıpırdamadan bekler
            cikis = self.hat is not None and self.is_ == "cik"
            n = self._yolda_mi(now, p) if cikis else self._yol_engeli(ilk=True) if self._yolda() else self._ariyor(now)
            if n is None:
                if not self._yolda() and (n := self._yanlis_yer()):
                    return self.kapat(n, kod="isaret_yok")
                if cikis and not self.disarida and self._yol_engeli(ilk=True) is None:      # hat gözün dibinden değil, aracın durduğu yerden başlıyor olabilir
                    fark = self.hat.s - (self.konum[0] + self.t.dayanak)
                    self.hat_kay = fark if abs(fark) > 0.2 else 0.0
                self.evre, self.evre_t = "izin", now
            elif self.tanici(now) and now - self.ac_t < ISIN_S:
                self.evre_t = now                            # tanıma süreci daha açılıyor
            elif self.is_ == "gir" and not self._yolda() and z and not z["goz"]:      # kapı açılıyor: işaret daha arkasında
                if now - self.ac_t > BEKLE_S:
                    return self.kapat("Garajdan izin gelmedi", kod="izin_gelmedi")
                self.evre_t = now
            elif now - self.evre_t > (YOL_ARA_S if self._yolda() else ARA_S):
                if self._yolda():
                    log.info("Yer: %s", self.a.p.otonom.oda.neden())
                return self.kapat(n, kod="isaret_yok" if not self._yolda() else "konum" if "yeri" in n else "yoldan")
            return 0.0, 0.0
        if self.evre == "izin":                              # yol daha verilmedi: kıpırdamadan bekler (garaj kapıyı açıyor olabilir)
            if z and z["yol"] and self.is_ == "gir" and z["dip"] is None:
                self.bekle_t = self.bekle_t or now
                if now - self.bekle_t > ARA_S:               # dip ölçümü olmadan mod hiç yürümez
                    return self.kapat(DIP_YOK, kod="dip_yok")
            elif z and z["yol"]:
                self.bekliyor = self.bekle_t = None
                if self._yolda():
                    self._gec(now, "yol")
                elif self.is_ == "gir":
                    self._planla(now)
                else:
                    self._gec(now, "cik")
            elif now - self.evre_t > BEKLE_S:
                return self.kapat("Garajdan izin gelmedi", kod="izin_gelmedi")
            return 0.0, 0.0
        if z is None:
            return self.kapat("Garajın izni kesildi: bağlantı sustu", kod="izin_bayat")
        if not z["yol"]:
            return self.kapat("Garaj yolu kapattı", kod="izin_kesildi")
        if self.evre in ("yol", "yolgeri"):
            return self._yol_sur(now, p, v, engel, z)
        if self.konum is None:
            return self.kapat("Göz işareti kayboldu", kod="isaret_yok")
        x, y, th = self.konum
        if self.hat and self.is_ == "gir":                   # göze yanaşırken yalnız göze girince ilerler: yolu erken boşaltmasın
            kalan = x + self.t.dayanak if self.evre == "huni" else max(x, 0.12) + self.t.dayanak
            self.konum_m = max(self.konum_m or 0.0, self.hat.boy - max(0.0, kalan))
        elif self.hat:
            self.konum_m = max(self.konum_m or 0.0, x + self.t.dayanak + self.hat_kay)
        if self.is_ == "gir" and now - self.dip_t > DIP_S:
            return self.kapat(DIP_YOK, kod="dip_yok")
        if self.evre in ("huni", "don") or self.huniden or self.evre == "cik" and x < self.esik + 0.1:
            if not z["goz"] and x < self.t.huni + 0.15:
                if self.evre == "cik" and self.dur_t == self.evre_t and now - self.evre_t < BEKLE_S and abs(v) < 0.02:
                    self.bekliyor = "goz"                    # çıkışta kapı daha açılmadı
                    return 0.0, 0.0
                return self.kapat("Göz izni kesildi", kod="izin_kesildi") if self.bekliyor != "goz" else self.kapat("Göz açılmadı", kod="izin_gelmedi")
        if self.dur_t is not None:                           # yön değişirken dur, direksiyonu dururken çevir
            self.bekliyor = None
            if abs(v) > 0.03:
                self.dur_t = now
            elif now - self.dur_t > 0.45:
                self.dur_t, self.bas_yol, self.bas_th = None, self.a.olcer.toplam, self.a.olcer.th
            if self.evre != "plan":
                return 0.0, self.ref_s
        r = getattr(self, "_" + self.evre)(now, p, v, engel, z, x, y, th)
        return (0.0, r[1]) if r and engel else r             # fren kesiyor: gaz isteme, yoksa "teker hızı kesildi" sanılır

    def _plan(self, now, p, v, engel, z, x, y, th):
        """Dururken: buradan huniye ortalanarak girilebiliyor mu, değilse önce nereye ileri çıkmalı."""
        if self.dur_t is not None:
            return 0.0, 0.0
        if now - self.gor_t > KAYIP_S:
            return self.kapat("Göz işareti kayboldu", kod="isaret_yok")
        if self.arama is None:
            r = self._en_iyi((x, y, th)) if x > self.esik else None
            son = self.deneme > HIZALA and r and self._sigar(*self._varis(x, y, th, r[1]))      # deneme kalmadı: sınırın içi yeter
            if not self.geri_kesik and (r and r[2] or son or x <= self.esik and self._sigar(y, th)):
                self.lam = r[1] if r else 0.35
                self.ref_s = self._dir(self._kappa(y, th, self.lam))
                self._gec(now, "geri")
                return 0.0, self.ref_s
            if self.deneme > HIZALA:
                return self.kapat("Hizalanamadı, aracı gözün önüne düz koy", kod="hizalanamadi")
            self.arama = self._adaylar(p)
        for _ in range(4):
            try:
                q = next(self.arama)
            except StopIteration:
                a = self.aday
                if (a is None or not a[1]) and x > self.esik + 0.08 and self.geri_dene and not self.geri_kesik and (r := self._en_iyi((x, y, th))):
                    self.geri_dene, self.lam = False, r[1]   # önde yer yok: önce geri yanaş, oradan ileri çıkarken yeniden hizalan
                    self.ref_s = self._dir(self._kappa(y, th, self.lam))
                    self._gec(now, "geri")
                    return 0.0, self.ref_s
                if self.huniden and a is None:
                    return self.kapat(FREN, kod="engel")     # önü boş değil
                if a is None or a[0] > 0.12 and not self.huniden:
                    return self.kapat("Hizalanacak yer yok, aracı gözün önüne düz koy", kod="hizalanamadi")
                self.deneme += 1
                self.geri_dene, self.geri_kesik = True, False
                self.parca = list(a[2])
                self.ref_s = self.parca[0][0]
                self._gec(now, "ileri")
                return 0.0, self.ref_s
            if q and (self.aday is None or (not q[1], q[0]) < (not self.aday[1], self.aday[0])):
                self.aday = q
        return 0.0, 0.0

    @staticmethod
    def _sigar(y, th):
        return abs(y) <= SINIR_M and abs(th) <= SINIR_RAD

    def _dir(self, kappa):
        return kis(math.atan(kappa * self.L) / self.maks, -1.0, 1.0)

    def _ileri(self, now, p, v, engel, z, x, y, th):
        s, boy = self.parca[0]
        kalan = boy - (self.a.olcer.toplam - self.bas_yol)
        self.kalan = max(0.0, kalan)
        engel = self._kesti(now, v, engel)
        if engel and self.huniden:
            return self.kapat("Önde engel var", kod="engel")
        if engel or kalan <= (self._kay(v) if len(self.parca) == 1 else 0.0):
            self.parca.pop(0)
            if engel or not self.parca:
                self._planla(now)
                return 0.0, 0.0
            self.bas_yol, self.ref_s = self.a.olcer.toplam, self.parca[0][0]
            return self._hiz(self.parca[0][1], self.HIZ), self.ref_s
        return self._hiz(kalan + sum(b for _, b in self.parca[1:]), self.HIZ), s

    def _geri_kalan(self, x):
        return max(0.0, x + self.t.dayanak)

    def _geri(self, now, p, v, engel, z, x, y, th):
        self.kalan = self._geri_kalan(x)
        if now - self.gor_t > KAYIP_S:
            return self.kapat("Göz işareti kayboldu", kod="isaret_yok")
        esikte, engel = x - self.esik <= self._kay(v), self._kesti(now, v, engel)
        if esikte or engel:
            if not self._sigar(y, th) or not self.kesin():
                if self.deneme > HIZALA:
                    return self.kapat("Hizalanamadı, aracı gözün önüne düz koy", kod="hizalanamadi")
                self.geri_kesik = bool(engel)                # fren kesti: aynı yerden yine geri denemek boşuna, önce ileri çıkılır
                self._planla(now)                            # araç burada durur, sonra ileri çıkar
                return 0.0, 0.0
            if engel and not esikte:
                return self.kapat(self.sebep or FREN, kod="engel")
            if z["goz"]:
                self.bekliyor, self.evre, self.evre_t, self.ref_s = None, "huni", now, 0.0
                return self._hiz(1.0, 0.24), 0.0
            self.bekliyor = "goz"
            self.bekle_t = self.bekle_t or now
            if now - self.bekle_t > BEKLE_S:
                return self.kapat("Garaj gözü açmadı", kod="izin_gelmedi")
            return 0.0, 0.0
        self.bekle_t = None
        return self._hiz(x - self.esik + (0.1 if z["goz"] else 0.0), self.HIZ), self._dir(self._kappa(y, th, self.lam))

    def _huni(self, now, p, v, engel, z, x, y, th):
        """Direksiyon düz: bordür ortalar. Kalan yolu garajın dip ölçümü de verir, kısa olan geçer. Dayanağa sürünerek değer ve durur."""
        self.kalan = self._geri_kalan(x)
        if x < 0 and z["dip"] is not None:
            self.kalan = min(self.kalan, max(0.0, z["dip"] - (self.t.dip - self.t.dayanak - self.g["rear_m"])))
        if any((c := p.clearance(yan)) is not None and c < YAN_EN_AZ for yan in ("left", "right")) and x < 0:
            return self.kapat("Yanda duvar çok yakın", kod="engel")
        dip = z.get("dip")
        dur = self._kesti(now, v, engel)
        if abs(v) > 0.03:
            self.asti = self.yabanci = False
        else:
            self.asti = self.asti or not self._sigar(y, th)
            self.yabanci = self.yabanci or not self._kendi_yankisi(z, x, y, th)
        otur = dip is not None and dip < self.t.dip - self.t.dayanak - self.g["rear_m"] + 0.02      # oturan aracın kuyruğundan dip levhaya kalan
        temas = x < -self.t.dayanak + 0.06 and max(self.takili, self.yavas) > 0.4      # teker dayanakta: gaz var, yol yok
        if x <= -self.t.dayanak - 0.05 or otur or temas:
            self.oturdu = temas or otur
            return self.kapat("Araç gözde", tamam=True, kod="iceride")
        if dur:
            if self.asti and not self.yabanci and self.sebep is None and self.deneme <= HIZALA and x > DERIN_M and now - self.gor_t < KAYIP_S / 2 and self.kesin():
                self._planla(now)                            # sınırı içeride aştı, fren gözün kendisini gördü: ileri çık, yeniden hizalan
                self.huniden = self.geri_kesik = True
                return 0.0, 0.0
            return self.kapat(self.sebep or FREN, kod="engel")
        return self._hiz(self.kalan, 0.24), 0.0                # son santimlerde en yavaş yürüyüş

    def _cik(self, now, p, v, engel, z, x, y, th):
        """Düz ileri. Pitte arka aks ağızdan çıkınca istenen yana döner; tek garajda huniden kuyruk çıkana kadar sürer."""
        self.bekliyor = None
        doner = self.tip == "pit" and self.cik_yon != "duz" or self.hat is not None
        son = 0.02 if doner else self.t.huni + self.g["rear_m"] + 0.05
        self.kalan = max(0.0, son - x)
        if self._kesti(now, v, engel):
            return self.kapat("Önde engel var", kod="engel")
        if x >= son - (0.0 if doner else self._kay(v)):
            if not doner:
                return self.kapat("Araç gözden çıktı", tamam=True, kod="cikti")
            if self.hat:
                self.hat.s = max(self.konum_m, 0.0)
                self.evre, self.evre_t = "yol", now
                return self._yol_sur(now, p, v, engel, z)
            self.evre, self.bas_th = "don", self.a.olcer.th
            self.ref_s = 1.0 if self.cik_yon == "sag" else -1.0
        return self._hiz(self.kalan + (0.3 if doner else 0.0), 0.24), self.ref_s if self.evre == "don" else 0.0

    def _yol_sur(self, now, p, v, engel, z):
        """Garajın hattını oda haritasındaki yere göre izler; izin verilen metrede (ilerle_m) bekler. Geri parçada göz işareti görülünce yanaşma başlar."""
        h, geri = self.hat, self.evre == "yolgeri"
        if n := self._yol_engeli():
            log.info("Yer: %s; hat %.1f m", self.a.p.otonom.oda.neden(), h.s)
            return self.kapat(n, kod="konum" if "yeri" in n else "yoldan")
        self.konum_m = h.s
        if geri and self.konum and now - self.gor_t < 0.3 and self.kesin(0.05, math.radians(4)) and abs(self.konum[2]) < math.radians(35) and self.esik + 0.03 < self.konum[0] < 0.75:
            self._planla(now)
            return 0.0, 0.0
        if self.dur_t is not None:
            if abs(v) > 0.03:
                self.dur_t = now
            elif now - self.dur_t > 0.45:
                self.dur_t = None
            return 0.0, self.ref_s
        if self._kesti(now, v, engel):
            return self.kapat("Arkada engel var" if geri else "Önde engel var", kod="engel")
        uc = h.boy if geri or h.geri is None else h.geri
        yetki = min(uc, z["ilerle"] if z["ilerle"] is not None else 0.0)
        kalan = yetki - h.s
        self.kalan = h.boy - h.s
        self.bekliyor = "yol" if yetki < uc and kalan < 0.05 else None
        s = h.dir(self.L, self.maks, abs(v))
        if geri and kalan <= self._kay(v) + 0.02 and yetki >= uc or geri and h.boy - h.s < self.t.dayanak + self.esik - 0.05:
            return self.kapat("Göz işareti görünmüyor", kod="isaret_yok")      # işaretsiz göze girilmez
        if kalan <= self._kay(v):
            if yetki >= uc and not geri:
                if h.geri is None:
                    return self.kapat("Araç yerine vardı", tamam=True, kod="vardi")
                h.s = h.geri                                 # gözün önünü geçti: geri parçaya
                self._gec(now, "yolgeri")
                self.ref_s = h.dir(self.L, self.maks, 0.0)
                return 0.0, self.ref_s
            self.kes = None
            return 0.0, s
        en = 0.25 if geri else 0.30 if h.viraj() else 0.40
        return (0.0 if engel else self._hiz(kalan, en)), s

    def _don(self, now, p, v, engel, z, x, y, th):
        kalan = (math.pi / 2 - abs(aci(self.a.olcer.th - self.bas_th))) / self.k_max
        self.kalan = max(0.0, kalan)
        if self._kesti(now, v, engel):
            return self.kapat("Önde engel var", kod="engel")
        if kalan <= self._kay(v):
            return self.kapat("Araç gözden çıktı", tamam=True, kod="cikti")
        return self._hiz(kalan, 0.24), self.ref_s

    # ---- otomatik fren gözün kendisini tanır ----
    def _beklenen(self, u, x, y, th):
        """Park sensörünün bu yerden gözde göreceği en yakın yüzey (m); görecek yüzey yoksa sonsuz."""
        c, s = math.cos(th), math.sin(th)
        sx, sy, a, en = x + u["f"] * c - u["r"] * s, y + u["f"] * s + u["r"] * c, th + math.radians(u["a"]), math.inf
        for nx, ny in self.goz_n[self.tip]:
            d = math.hypot(nx - sx, ny - sy)
            if d < en and (d < 0.03 or abs(aci(math.atan2(ny - sy, nx - sx) - a)) < KONI):
                en = d
        return en

    def _cisim(self, x, y, th, yon=None):
        """Gidiş yönündeki sensörlerden biri gözün duvarından yakın bir şey duyuyor mu? Çok yakın yankının ölçüsü yoktur, 0 sayılır."""
        for u in self.a.p.sonar.units.values():
            if u["g"] != ("front" if (yon or self.yon) > 0 else "rear") or u["st"] not in ("ok", "near"):
                continue
            d = u["d"] if u["st"] == "ok" else 0.0
            if d < YANKI_M and d < self._beklenen(u, x, y, th) - (YANKI_PAY if u["st"] == "ok" else 0.20):
                return True
        return False

    def _kendi_yankisi(self, z, x, y, th, on=False):
        """Arka ve gözün içindeki yan sensörlerin BÜTÜN yankıları gözün bilinen bir yüzeyine mi denk geliyor, dip ölçümü de aracın yerini doğruluyor mu?
        Freni gevşetmez: aracın kendiliğinden yeniden deneyip denemeyeceğini ve açılışta gözde durduğunu (gozde_mi) seçer. on: ön sensörler de
        sayılır, ama yalnız YANKI_M'den yakın yankıları (gözün dışı bilinmez). Şüphede hayır."""
        kuyruk = min(x - self.g["rear_m"], 0.0)
        if z["dip"] is None or z["dip"] < self.t.dip + kuyruk - DIP_PAY or kuyruk < -0.05 and z["dip"] > self.t.dip + kuyruk + DIP_PAY:
            return False
        c, s = math.cos(th), math.sin(th)
        for u in self.a.p.sonar.units.values():
            sx, sy, a = x + u["f"] * c - u["r"] * s, y + u["f"] * s + u["r"] * c, th + math.radians(u["a"])
            if u["g"] == "front" and not (on and (u["st"] != "ok" or u["d"] < YANKI_M)) or u["g"] not in ("front", "rear") and sx > 0 or u["st"] == "clear":
                continue
            if u["st"] not in ("ok", "near"):
                return False
            genis = dar = math.inf                           # en yakın yüzey: görebileceği ve kesin gördüğü koninin içinde
            for nx, ny in self.goz_n[self.tip]:
                d = math.hypot(nx - sx, ny - sy)
                if d < dar:
                    f = 0.0 if d < 0.03 else abs(aci(math.atan2(ny - sy, nx - sx) - a))
                    genis, dar = min(genis, d) if f < KONI else genis, d if f < KONI_DAR else dar
            if u["st"] == "near":                            # çok yakın yankının ölçüsü yoktur
                if genis > 0.10:
                    return False
            elif not genis - KENDI_PAY <= u["d"] <= dar + KENDI_PAY:
                return False
        return True

    def haric(self, now):
        """Garaj modunun freni: gözün kendi ağzından ve içinden gelen yankıyı saymayan süzgeç ya da None (fren olduğu gibi). Her çevrimde baştan
        sorulur, bir yerde saklanmaz: mod nasıl biterse bitsin süzgeç de biter. Gözün dışındaki yankı hep sayılır."""
        self.sebep = None
        z = self.izin(now) if self.acik else None
        if not z or not z["yol"] or not z["goz"] or self.konum is None or self.konum_yol > 1.0 or abs(self.a.p.v) > 0.35:
            return None
        x, y, th = self.konum
        if self.evre in ("geri", "huni") and self._sigar(y, th) and x < 0.65:
            kuyruk = min(x - self.g["rear_m"], 0.0)          # ağızdan içeri giren boy (−). Dışarıdayken dip ışını ağızdan dışarı bakar
            if z["dip"] is None:
                return None
            if z["dip"] < self.t.dip + kuyruk - DIP_PAY:     # arada biri var
                self.sebep = CISIM
                return None
            if kuyruk < -0.05 and z["dip"] > self.t.dip + kuyruk + DIP_PAY:      # garaj aracı görmüyor: başka göz ya da kaçık algılayıcı
                self.sebep = "Garajın ölçümü aracın yeriyle uyuşmuyor"
                return None
            sinir = 0.10
        elif self.evre == "cik" and x < 0.10:
            sinir = 0.25                                     # iki ağız kenarı ortada bir hayalet verir, ağızdan en çok 24 cm dışarıda
        else:
            return None
        if self._cisim(x, y, th):
            self.sebep = CISIM
            return None
        yon, c, s = self.yon, math.cos(th), math.sin(th)
        return lambda q: x + yon * q["x"] * c - q["y"] * s < sinir

    # ---- sürücü elle çıkarken ----
    def _govde_sigar(self, x, y, th, s):
        """Direksiyon s ile ELLE_BAK_M gidilirse gövdenin ön yarısı gözün duvarlarına YAN_EN_AZ'dan çok yaklaşır mı? True: yaklaşmaz."""
        g, k, ds = self.g, math.tan(s * self.maks) / self.L, ELLE_BAK_M / 6
        for _ in range(7):
            co, si = math.cos(th), math.sin(th)
            for nx, ny in self.goz_n[self.tip]:
                f, r = (nx - x) * co + (ny - y) * si, -(nx - x) * si + (ny - y) * co
                if 0.0 < f < g["front_m"] + YAN_EN_AZ and abs(r) < g["body_half_m"] + YAN_EN_AZ:
                    return False
            x, y, th = x + ds * co, y + ds * si, th + k * ds
        return True

    def elle_haric(self):
        """Sürücü gözden elle, ileri çıkarken aynı süzgeç: yalnız yeri taze bilinen, eksende duran, yavaş araçta; çağıran hızı ELLE_HIZ'da tutar.
        Kapalı kapı ve ağızdaki cisim beklenenden yakın yankı verir (_cisim), o zaman fren olduğu gibidir. Geri viteste hiç çalışmaz."""
        p = self.a.p
        if self.acik or self.konum is None or self.konum_yol > 1.0 or p.blind or not -0.05 < p.v < 0.40:
            return None
        x, y, th = self.konum
        if not -self.t.dip < x < 0.10 or not self._sigar(y, th) or self._cisim(x, y, th, 1) or not self._govde_sigar(x, y, th, p.out_s):
            return None
        c, s = math.cos(th), math.sin(th)
        return lambda q: x + q["x"] * c - q["y"] * s < 0.25

    def gozde_mi(self, no, tip, z):
        """Araç gözde kapatılıp açıldı: yeri unutmuş. Son oturduğu yerde olduğunu bütün sensörler ve garajın dip ölçümü birlikte doğrularsa yer geri gelir."""
        self.sec("gir", no, tip)
        yer = -self.t.dayanak, 0.0, 0.0
        if abs(self.a.p.v) > 0.02 or self.a.p.blind or not self._kendi_yankisi(z, *yer, on=True):
            return False
        self.konum, self.konum_yol = yer, 0.0
        return True

    # ---- ekran ----
    def durum_adi(self):
        if self.acik:
            if self.evre in ("ara", "izin"):
                return "sirada"
            return "gidiyor" if self.evre == "yol" and self.is_ == "gir" else "cikiyor" if self.is_ == "cik" else "hizalaniyor" if self.evre == "ileri" or self.evre == "plan" and self.deneme > 1 else "yanasiyor"
        if self.kod is None:
            return "bosta"
        return {"iceride": "iceride", "cikti": "bosta", "vardi": "bosta"}.get(self.kod, "durdu")

    def yerlesim(self):
        """Durmuşken de geçerli: (hunide, gözde). Yer bilinmiyorsa (None, None)."""
        if self.konum is None:
            return None, None
        x = self.konum[0]
        return x < self.t.huni + TEKER_R, x < self.g["rear_m"]

    def tasma(self):
        """Burnun ağızdan dışarı çıktığı boy (m): kapı ya da pit yolu için. Yer bilinmiyorsa None."""
        return None if self.konum is None else max(0.0, self.konum[0] + self.g["front_m"])

