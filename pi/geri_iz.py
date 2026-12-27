# -*- coding: utf-8 -*-
"""Geldiği yoldan geri çıkma: araç son geçtiği yolu yavaşça geri izler (../geri-cikma.md).

İz yalnız teker sayacı ve jiroskopla tutulur; GPS hiç kullanılmaz. Çıkış bir İSTEKTİR: Pilot.command'dan girer; kilit, park sınırı,
düşme algılama, asistan ve STOP onun üstündedir. Telefondaki düğme basılı tutulduğu sürece sürer; her durma nedeni kipi KAPATIR,
yeniden başlamak için düğmeye yeniden basmak gerekir. Geri viteste ESC fren yapmaz: durmak yalnız gazı kesmektir, bu yüzden hız çok düşük.

zifyr.py yalnız şunları çağırır: adim() (50 Hz), komut_geldi(), mesaj() (telefondan), telemetri()."""
import collections
import logging
import math
import time

from isaret_kip import expo_ters

log = logging.getLogger("zifyr")
KAYNAK, AD = "geri_iz", "Geri çıkma"
ILERI, JIRO = "Önce biraz ileri sür", "Jiroskop ayarlanmadı, araç 8 saniye dursun"      # iz daha başlamadı; öbür nedenler izi siler

# config.json → "geri_iz" bu sayıları yalnız güvenli yana çekebilir (SIKI: hangi yan). Ölçümler ../geri-cikma.md'de; hepsi benzetimden.
VARSAYILAN = {
    "en_uzun_m": 4.0,        # tutulan iz; eskisi silinir. 4 m'de denemelerin %95'i yoldan 20 cm'den az sapar
    "en_kisa_m": 0.5,        # bundan kısa iz için kip açılmaz
    "hiz_mps": 0.40,         # geri hız; park ve düşme sınırları genellikle bundan da düşüktür
    "durus_s": 120.0,        # araç bu kadar beklediyse çevre değişmiş olabilir: iz silinir
    "sapma_m": 0.12,         # ölçülen konumun izden uzaklığı
    "sapma_derece": 15.0,
    "tahmin_m": 0.20,        # yolun başında beklenen hata bunu aşmayacak kadar iz tutulur (yavaş sürülen yol daha kısa kalır)
    "engel_m": 0.40,         # gidilen koridordaki engel, yüzgeç uçlarına
    "yakin_m": 0.12,         # koridor dışında da olsa arkadaki en yakın şey
    "yan_m": 0.05,           # iki yanda
    "egim_derece": 6.0,      # geri viteste fren yok: eğimde açılmaz
    "onay_s": 0.5,           # düğmeye basınca araç kıpırdamadan önce geçen süre (direksiyon bu arada yerine döner)
    "nabiz_s": 0.4,          # telefon bu kadar susarsa durur
}
BUYUK_SIKI = {"en_kisa_m", "engel_m", "yakin_m", "yan_m", "onay_s"}      # bunlarda büyük değer güvenli yandır
SIFIR_S = 5.0                                    # iz, jiroskop sıfırı en az bu kadar ölçülünce başlar (son 2 sn sayılmaz, ilk 1 sn beklenir)
# Tahmini hatanın payları: jiroskop gürültüsü (°/√sn), ısınma kayması (°/sn), teker kayması (oran), sayaç adımı (m), güven katsayısı
GURULTU, ISINMA, KAYMA, TABAN_M, KAT = 0.15, 0.04, 0.014, 0.04, 1.65
EN_AZ_GAZ = 0.022                                # Pilot 0,02 altını nötr sayar
LAMDA = 0.35                                     # izleme yasasının uzunluk sabiti (m)


def ayarla(cfg):
    c = dict(VARSAYILAN)
    for k, v in (cfg.get("geri_iz") or {}).items():
        if k.startswith("_"):
            continue
        if k not in c or isinstance(v, bool) or not isinstance(v, (int, float)) or not v > 0:
            raise ValueError("config.json → geri_iz: yalnız " + ", ".join(VARSAYILAN) + " (sıfırdan büyük sayı)")
        c[k] = max(c[k], float(v)) if k in BUYUK_SIKI else min(c[k], float(v))
    return c


def kis(x, a, b):
    return max(a, min(b, x))


def aci(x):
    return (x + math.pi) % (2 * math.pi) - math.pi


def geri_tavan(p):
    """Pilot.apply'ın geri gidişte uygulayacağı gaz tavanı (oradaki sınırların en küçüğü)."""
    c = p.cfg
    rev = min(c["reverse_limit"], c["park"]["reverse_limit"], p.akim.tavan, 1.0 if p.tavan is None else p.tavan)
    if p._garaj_nedeni():
        rev = min(rev, c["modes"][0]["limit"])
    rev = p.dusme.geri_tavan(rev, p)
    return min(rev, p.koruma.sinir(rev)) if p.koruma else rev


class Iz:
    """Arka aks ortasının geçtiği yol. Nokta: (s yol, x, y, psi, T hareketle geçen süre). psi + sola. Kaydırmayan araçta bu nokta
    aynı izden geri geçerse bütün gövde aynı yerden geçer."""
    ADIM = 0.05

    def __init__(self, en_uzun):
        self.en_uzun = en_uzun
        self.sifirla()

    def sifirla(self):
        self.x = self.y = self.psi = self.q = self.T = 0.0      # q: aracın iz üstündeki yeri
        self.n = [(0.0, 0.0, 0.0, 0.0, 0.0)]
        self.kesik = False                               # son hareket geriyeydi: ileride kalan noktalar düşecek

    @property
    def boy(self):
        return self.q - self.n[0][0]

    def _git(self, ds, dpsi, dt):
        self.x += ds * math.cos(self.psi + dpsi / 2)
        self.y += ds * math.sin(self.psi + dpsi / 2)
        self.psi += dpsi
        self.T += dt

    def ileri(self, ds, dpsi, dt):
        self._git(ds, dpsi, dt)
        if self.kesik:
            while len(self.n) > 1 and self.n[-1][0] >= self.q - 1e-9:
                self.n.pop()
            self.kesik = False
        self.q += ds
        if self.q - self.n[-1][0] >= self.ADIM:
            self.n.append((self.q, self.x, self.y, self.psi, self.T))
            while len(self.n) > 2 and self.boy > self.en_uzun - self.ADIM:
                self.n.pop(0)

    def geri(self, ds, dpsi, dt):
        """ds: gidilen yol (+). İz üstündeki yer izdüşümle bulunur, hiç ileri kaymaz."""
        if not self.kesik:
            self.n.append((self.q + 1e-6, self.x, self.y, self.psi, self.T))
            self.kesik = True
        self._git(-ds, dpsi, dt)
        for _ in range(2):
            _, xr, yr, pr, _ = self.yer(self.q)
            self.q = kis(self.q + (self.x - xr) * math.cos(pr) + (self.y - yr) * math.sin(pr), max(self.n[0][0], self.q - 2 * ds - 0.01), self.q)

    def _ara(self, q):
        a, b = 0, len(self.n) - 1
        while b - a > 1:
            m = (a + b) // 2
            a, b = (m, b) if self.n[m][0] <= q else (a, m)
        return a, b

    def yer(self, q):
        if len(self.n) == 1:
            return self.n[0]
        a, b = self._ara(q)
        p, r = self.n[a], self.n[b]
        o = kis((q - p[0]) / max(1e-9, r[0] - p[0]), 0.0, 1.0)
        return tuple(i + (j - i) * o for i, j in zip(p, r))

    def egrilik(self, q, en=0.10):
        """İzin q'daki eğriliği (1/m, + sola): iki yandaki yön farkından."""
        a, b = max(self.n[0][0], q - en), min(self.n[-1][0], q + en)
        return 0.0 if b - a < 0.04 else (self.yer(b)[3] - self.yer(a)[3]) / (b - a)

    def sapma(self):
        """(yana m [+ sola], yön rad): ölçülen konumun izden farkı."""
        _, xr, yr, pr, _ = self.yer(self.q)
        return -(self.x - xr) * math.sin(pr) + (self.y - yr) * math.cos(pr), aci(self.psi - pr)

    def beklenen(self, hiz, sifir_s):
        """Yolun başına varınca beklenen konum hatası (m; ≈ %90'ı bunun altında, ölçüm: ../geri-cikma.md). Bir noktadan ilk geçişle
        dönüş arasında jiroskop kayar; o açı hatası kalan yol boyunca yana sapmaya döner. sifir_s: jiroskop sıfırının ölçüldüğü süre."""
        s0, D, e = self.n[0][0], self.boy, 0.0
        b2, k = GURULTU ** 2 / max(1.0, sifir_s) + ISINMA ** 2, max(1, int(D / 0.25))
        for i in range(k):
            q = s0 + D * (i + 0.5) / k
            t = self.T - self.yer(q)[4] + (self.q - q) / max(0.05, hiz)
            e += math.radians(math.sqrt(b2 * t * t + GURULTU ** 2 * t)) * D / k
        return KAT * math.sqrt(TABAN_M ** 2 + e * e + (KAYMA * D) ** 2)


class GeriIz:
    def __init__(self, pilot, cfg, saat=None):
        self.p, self.cfg, self.c = pilot, cfg, ayarla(cfg)
        self.saat = saat or time.monotonic
        g = cfg["geometry"]
        self.L, self.maks, self.vf = g["wheelbase_m"], math.radians(g["max_steer_deg"]), pilot.cfg["geometry"]["v_full_mps"]
        self.var = pilot.oz["geri_iz"]["acik"]
        e = cfg["esp32"]
        self.darbe_m = math.pi * e["wheel_d_m"] / e["pulses_per_rev"]
        self.iz = Iz(self.c["en_uzun_m"])
        self.bozan = ILERI                                # iz neden yok ya da kısa
        self.durum, self.neden, self.tamam, self.sira = "kapali", None, False, 0      # kapali | hazir | geri
        self.sahip, self.nabiz_t, self.bas_t = None, -1e9, -1e9
        self._yazan = False
        self._t = self._odo = None
        self._don = pilot.yardim.h.donus_top
        self._pay, self._yon, self._duran = 0.0, 1, 0.0
        self._b, self._b_t = 0.0, 0.0                    # duran araçta ölçülen jiroskop sıfırı (rad/sn) ve ona giren süre
        self._ref, self._cevrik, self._oynadi, self._gazsiz = None, 0.0, 0.0, 0.0
        self._gaz_verildi = True
        self._ilk = collections.deque()        # dururken son 2 sn'nin (dönüş, dt)'si: ilk darbe gelene kadar araç 4,7 cm yürümüş ve dönmüştür
        self._ref_v = self._I = self._takili = self._hizli = 0.0

    @property
    def acik(self):
        return self.durum != "kapali"

    # ---- iz: teker sayacı + jiroskop ----
    def _sil(self, neden):
        self.iz.sifirla()
        self.bozan = neden

    def _kusur(self, now, ara):
        """İzi geçersiz kılan ilk neden ya da None."""
        p, h = self.p, self.p.yardim.h
        if ara > 0.4:
            return "Ölçüm kesildi"
        if p.yardim.bozuk or not h.taze(now):
            return "Hareket sensörü ölçmüyor"
        if p.esp is None or p.esp.wheel_speed() is None or p.speed_src == "model":
            return "Teker sayacı ölçmüyor"
        if h.kesik or h.m["devrilme"].on:
            return "Araç çarptı ya da devrildi"
        if h.m["patinaj"].on:
            return "Teker boşa döndü"
        if h.m["savrulma"].on:
            return "Araç kaydı"
        if h.m["yokusta_kayma"].on:
            return "Araç yokuşta kaydı"
        if p.service:
            return "Bakım modu açıldı"
        if not p.power.drive_ok:
            return "Araç kapatıldı"
        return None

    def _yol(self, dt):
        """Bu turda gidilen yol (m, işaretsiz). Darbeler arasını hız doldurur, sayacı bir adımdan çok geçemez. None: sayaç sıçradı."""
        dv, odo = abs(self.p.v) * dt, self.p.esp.d.get("odo") if hasattr(self.p.esp, "d") else None
        if not isinstance(odo, (int, float)):
            return dv
        once, self._odo = self._odo, odo
        if once is None:
            return 0.0
        d = odo - once
        if d < -1e-6 or d > 0.35 + 0.3 * abs(self.p.v):
            return None
        pay = kis(self._pay + dv - d, 0.0, self.darbe_m)
        ds, self._pay = d + pay - self._pay, pay
        return ds

    def _izle(self, now, dt):
        p, h = self.p, self.p.yardim.h
        ara, self._t = 0.0 if self._t is None else now - self._t, now
        ham, self._don = h.donus_top - self._don + h.bz * dt, h.donus_top
        n = self._kusur(now, ara)
        if n:
            self._odo, self._pay, self._duran, self._ref, self._gazsiz = None, 0.0, 0.0, None, 0.0
            self._ilk.clear()
            return self._sil(n)
        ds, v = self._yol(dt), abs(p.v)
        if ds is None:
            return self._sil("Teker sayacı sıçradı")
        yon = 1 if p.esc_fwd else -1
        if yon != self._yon:
            self._yon, self._pay = yon, self.darbe_m - self._pay      # mıknatıs aynı yerden geri geçer
            if v > 0.15:                                 # sayaç yönü bilmez: hangi darbenin hangi yöne olduğu belirsiz
                return self._sil("Yön araç durmadan değişti")
        if abs(p.out_t) > 0.02:
            self._gaz_verildi = True
        if v < 0.02 and ds < 1e-6:
            self._duran += dt
        else:
            if self._duran > 1.0 and abs(p.out_t) <= 0.02:
                self._gaz_verildi = False
            self._duran, self._ref = 0.0, None
        self._gazsiz = 0.0 if self._gaz_verildi else self._gazsiz + ds
        if self._gazsiz > 1.5 * self.darbe_m:
            self._gaz_verildi, self._gazsiz = True, 0.0
            return self._sil("Araç gaz verilmeden hareket etti")
        dpsi = ham - self._b * dt
        if self._duran > 0.5:
            self._dururken(dt, ham, h)
            if self._b_t < SIFIR_S:
                self._sil(JIRO)
            elif self.bozan == JIRO:
                self.bozan = ILERI
            return
        if self._ilk:
            dpsi += sum(x - self._b * t for x, t in self._ilk)
            self._ilk.clear()
        if self._b_t < SIFIR_S:
            return self._sil(JIRO)
        if yon > 0:
            k = len(self.iz.n)
            self.iz.ileri(ds, dpsi, dt)
            if len(self.iz.n) != k:
                self._kisalt()
        else:
            self.iz.geri(ds, dpsi, dt)
            e, a = self.iz.sapma()
            if not self.acik and (abs(e) > self.c["sapma_m"] or abs(a) > math.radians(self.c["sapma_derece"])):
                return self._sil("Geri giderken izden çıkıldı")

    def _kisalt(self):
        """İzin eski ucunu, beklenen hata sınıra inene kadar siler."""
        while len(self.iz.n) > 2 and self.iz.beklenen(self.hiz(), self._b_t) > self.c["tahmin_m"]:
            self.iz.n.pop(0)

    def _dururken(self, dt, ham, h):
        """Duran araç: yön ilerlemez, jiroskop sıfırı ölçülür, elle oynatma aranır."""
        self._ilk.append((ham, dt))
        if self._duran > self.c["durus_s"]:
            return self._sil("Araç uzun süre bekledi")
        if self._duran < 1.0 or h.u is None:
            return
        if self._ref is None:
            self._ref, self._cevrik, self._oynadi = (h.u, h.az_yav), 0.0, 0.0
            if self._b_t == 0.0:
                self._b = h.bz
        u, az = self._ref
        egik = math.degrees(math.acos(kis(sum(i * j for i, j in zip(u, h.u)), -1.0, 1.0)))
        self._cevrik += (ham - self._b * dt) - self._cevrik * dt / 10
        self._oynadi = self._oynadi + dt if egik > 4.0 or abs(h.az_yav - az) > 0.08 else 0.0
        if self._oynadi > 0.1 or abs(self._cevrik) > math.radians(4):
            self._ref = None
            self._ilk.clear()
            return self._sil("Araç elle oynatıldı")
        while sum(t for _, t in self._ilk) > 2.0:        # son 2 sn sıfıra girmez: araç yürümeye başlamış ama sayaç daha görmemiş olabilir
            w, t = self._ilk.popleft()
            self._b_t = min(60.0, self._b_t + t)         # uzun ortalama: hareket.py'nin 2 sn'lik süzgecinden daha az gürültülü
            self._b += (w / max(t, 1e-3) - self._b) * t / self._b_t

    # ---- koşullar ----
    def geri_tavan(self):
        return geri_tavan(self.p)

    def hiz(self):
        return min(self.c["hiz_mps"], 0.9 * self.geri_tavan() * self.vf)

    def _yol_acik(self):
        """Geri gidilecek koridorda ilk engele uzaklık (m) ya da None. Asistan dururken öne bakar: aynı hesap arka için burada."""
        p, pa = self.p, self.p.pa
        if self.acik and p.sonar.direction < 0:
            return pa.d
        saklanan = pa.near, pa.hits, pa.points
        d = pa.path_dist(list(p.sonar.units.values()), math.atan(-self.iz.egrilik(self.iz.q) * self.L), -1)
        pa.near, pa.hits, pa.points = saklanan
        return d

    def _engel_goruldu(self):
        """Görülen engel (metin) ya da None."""
        p, c = self.p, self.c
        for yon, ad in (("left", "Solda engel çok yakın"), ("right", "Sağda engel çok yakın")):
            d = p.clearance(yon)
            if d is not None and d < c["yan_m"]:
                return ad
        yol, arka = self._yol_acik(), p.clearance("rear")
        if yol is not None and yol < c["engel_m"] or arka is not None and arka < c["yakin_m"] or self._yazan and p.sonar.direction < 0 and p.pa.stage in ("brake", "stop"):     # öndeki duvar geri çıkmayı durdurmaz
            return "Arkada engel var"
        return None

    def engeller(self, now, acarken=True):
        """Kipin açılamama ya da kapanma nedenleri, ekranda gösterilecek cümlelerle. Boşsa sürebilir."""
        p, c, n = self.p, self.c, []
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
        elif u := p.sonar.unknown("rear"):
            n.append("Arka park sensörü ölçmüyor: " + ", ".join(u))
        if not p.assist:
            n.append("Sürüş asistanı kapalı")
        if not p.dusme.acik:
            n.append("Düşme algılama kapalı")
        elif "yok" in p.dusme.durum.values():
            n.append("Düşme sensörü ölçmüyor")
        elif p.dusme.kesik[-1]:
            n.append("Arkada zemin yok")
        if p.battery.state in ("low", "cutoff") or p.battery.stop:
            n.append("Batarya zayıf")
        if acarken and p.isaret and p.isaret.aktif:
            n.append(f"Önce şunu bitir: {p.isaret.aktif.ad}")
        if acarken and p.konfor.sabit.acik:
            n.append("Hız sabitleme açık")
        if acarken and p.yetki and p.yetki.misafir():
            n.append("Araç misafirde")
        if abs(p.yardim.h.yokus) > c["egim_derece"] or abs(p.yardim.h.yan) > 2 * c["egim_derece"]:
            n.append("Zemin eğimli")
        if self.iz.boy < c["en_kisa_m"] and acarken or self.iz.boy <= 0:
            n.append(self.bozan if self.bozan in (ILERI, JIRO) else "İz silindi. " + self.bozan)
        if not n and self.geri_tavan() < EN_AZ_GAZ:
            n.append("Kenarda durabilecek hız, motorun en düşük gazından az")
        if not n and (e := self._engel_goruldu()):
            n.append(e)
        if not n and acarken:
            if abs(p.v) > 0.03:
                n.append("Araç hareket ediyor")
            elif abs(p.inp["t"]) > 0.02 or abs(p.inp["s"]) > 0.05:
                n.append("Gazı ve direksiyonu bırak")
        return n

    # ---- aç / kapat ----
    def _kapat(self, neden, tamam=False):
        if not self.acik:
            return
        log.warning("%s durdu: %s", AD, neden)
        self.durum, self.neden, self.tamam, self.sahip = "kapali", neden, tamam, None
        self.sira += 1

    def komut_geldi(self, kaynak):
        """Pilot.command: sürücüden gelen her komut kipi o anda bitirir."""
        if kaynak != KAYNAK:
            self._kapat("Sürüşü sen aldın")

    def mesaj(self, d, kim):
        """{"type": "geriIz", "is": "bas" | "tut" | "birak"}. Dönüş: yalnız o telefona yanıt ya da None.
        "tut" yalnız süren kipi yaşatır: durmuş kip basılı kalan düğmeyle yeniden başlamaz."""
        now, istek = self.saat(), d.get("is")
        if istek == "bas" and self.var:
            if self.acik:
                return None if kim == self.sahip else {"type": "geriIzYanit", "tamam": False, "yazi": "Geri çıkma başka ekrandan sürüyor"}
            self._kisalt()
            n = self.engeller(now)
            if n:
                return {"type": "geriIzYanit", "tamam": False, "yazi": n[0]}
            p = self.p
            if not p.park:                               # düşük güç, bip ve arka kamera; ileri sürünce kendiliğinden kapanır
                p.park, p._park_auto = True, True
            self.durum, self.neden, self.tamam, self.sahip, self.nabiz_t, self.bas_t = "hazir", None, False, kim, now, now
            self._ref_v = self._I = self._takili = self._hizli = 0.0
            self._yazan = True                           # sürüş hemen alınır: boşta duran ekranın sıfırları araya girip kipi kapatmasın (yetki._esitle)
            p.command(KAYNAK, 0.0, 0.0, False)
            log.warning("%s AÇIK: %.1f m", AD, self.iz.boy)
            return {"type": "geriIzYanit", "tamam": True}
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
            log.exception("%s hata verdi, kapatıldı", AD)
            self.var = False
            self._kapat("Geri çıkma yazılımı hata verdi")
            if self.p.source == KAYNAK:
                self.p.release(self.neden)

    def _adim(self, now, dt):
        self._izle(now, dt)
        if self.acik:
            self._denetle(now)
        if not self.acik:
            if self._yazan and self.p.source == KAYNAK:
                self.p.release(self.neden or f"{AD} bitti")
            self._yazan = False
            return
        gaz, s = self._sur(now, dt)
        if not self.acik:
            return self.p.release(self.neden)
        self._yazan = True
        p = self.p
        p.command(KAYNAK, -kis(gaz / max(1e-3, self.geri_tavan()), 0.0, 1.0), expo_ters(s, self.cfg["steer_expo"], p.dir_oran()), False)

    def _denetle(self, now):
        p, c = self.p, self.c
        n = self.engeller(now, acarken=False)
        if n:
            return self._kapat(n[0])
        if now - self.nabiz_t > c["nabiz_s"]:
            return self._kapat("Telefon bağlantısı koptu")
        if not p.park:
            return self._kapat("Park modu kapatıldı")
        e, a = self.iz.sapma()
        if abs(e) > c["sapma_m"] or abs(a) > math.radians(c["sapma_derece"]):
            self._kapat("Araç yoldan saptı")
            return self._sil("Araç yoldan saptı")
        kalan, v = self.iz.boy, abs(p.v)
        if v <= self.hiz() + 0.25 and kalan <= 0.02 + v * 0.05 + v * v / (2 * p.pa.a["coast_mps2"]):
            self._kapat("Yolun başına gelindi", tamam=True)

    def _sur(self, now, dt):
        """Dönüş: (geri gaz 0…1 [gerçek çıkış], direksiyon −1…1 [+ sağ])."""
        p, z, v = self.p, self.iz, abs(self.p.v)
        # Direksiyon: ileri giderkenki açı + sapmayı LAMDA uzunluğunda sönümleyen düzeltme (arka aks geri gidişte öncü noktadır)
        e, a = z.sapma()
        k = -z.egrilik(z.q - 0.15 * v) + e / LAMDA ** 2 - 2 * a / LAMDA
        s = kis(math.atan(k * self.L) / self.maks, -1.0, 1.0)
        if now - self.bas_t < self.c["onay_s"]:
            return 0.0, s
        self.durum = "geri"
        hedef = min(self.hiz(), max(0.10, math.sqrt(0.5 * z.boy)))
        self._ref_v += kis(hedef - self._ref_v, -0.5 * dt, 0.5 * dt)
        self._hizli = self._hizli + dt if v > self.hiz() + 0.25 else 0.0
        self._takili = self._takili + dt if v < 0.02 else 0.0
        if self._hizli > 0.2:
            self._kapat("Araç hızlandı")
            self._sil("Araç geri giderken hızlandı")     # teker boşa dönmüş ya da araç kaymış olabilir: sayılan yol güvenilmez
        elif self._takili > 3.0:
            self._kapat("Araç kıpırdamıyor, takılmış olabilir")
        fark = self._ref_v - v
        self._I = kis(self._I + 0.05 * fark * dt, -0.03, 0.05)
        gaz = 0.0 if v > hedef + 0.08 else kis(self._ref_v / self.vf + 0.05 * fark + self._I, EN_AZ_GAZ, self.geri_tavan())
        return gaz, s

    # ---- panel ----
    def telemetri(self):
        if not self.var:
            return {}
        now, z = self.saat(), self.iz
        hiz = self.hiz()
        e = abs(z.sapma()[0])
        return {"geriIz": {"durum": self.durum, "kalan": round(max(0.0, z.boy), 1), "enUzun": self.c["en_uzun_m"],
                           "hata": round(z.beklenen(hiz, self._b_t) + (e if self.acik else 0.0), 2), "hiz": round(hiz, 2),
                           "engel": [] if self.acik else self.engeller(now)[:3], "neden": self.neden, "tamam": self.tamam, "sira": self.sira}}
