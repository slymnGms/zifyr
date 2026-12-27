# -*- coding: utf-8 -*-
"""Engelin yanından geçme (../engelden-gecme.md): sürücü gaza basarken önüne engel çıkarsa direksiyonu araç çevirir, engelin yanından geçer, eski çizgisine döner.

Yolu yalnız mesafe sensörleri, teker sayacı ve jiroskopla bulur. Ön kamera (on_goz.py) kişi, hayvan, araç ya da bisiklet görürse geçiş başlamaz, sürüyorsa durur;
kameranın bir şey görmemesi hiçbir sınırı gevşetmez. Çıkışı üç şeydir: direksiyon, gazı KISAN bir tavan ve gerekirse fren.
Çarpışma asistanı (PathAssist) her adımda aracın o anki direksiyonuyla hesaplanır ve son sözü söyler: 25 cm durma payı, fren ve STOP burada değişmez.

Sensör yankının uzaklığını verir, genişliğini vermez: karşıdan bakınca 30 cm'lik kutu ile duvar aynı okunur. Bu yüzden iki adım vardır:
  yokla : araç yavaşlar ve açık görünen yana az döner. O yana bakan sensör boşluğu görürse geçiş başlar, görmezse durur.
  gec   : gövde + pay sığan en kısa yanal kayma seçilir ve bütün yol, gövdenin dikdörtgeniyle önceden denetlenir. Arkası geçilince kayma sıfıra iner.
Eksenler Olcer ile aynı: x ileri, y sağ, yön rad (+ sağa). Çizgi çerçevesi: kaçış başlarken aracın yeri ve yönü."""
import collections
import logging
import math

import ozellik
from kip_ortak import aci, kis, yol_bak

log = logging.getLogger("zifyr")

# ---- sınırlar (engelden-gecme.md § Hız; kacis_dene.py ile ölçülür) ----
EN_HIZLI = 1.0                                               # m/sn: engel bundan hızlıyken görülürse yalnız fren
YOKLA_HIZ, GEC_HIZ = 0.6, 0.8                                # m/sn: gaz tavanı; yalnız kısar
EN_YAVAS = 0.12
GOR_M, EN_AZ_M = 1.40, 0.62                                  # engel bu aralıktayken karar verilir; daha yakında dönüşe yer yok
PAY_M, PAY_ON = 0.08, 0.10                                   # gövdenin yanında ve önünde boş kalacak yer
YOKLA_ACI, YOKLA_M = math.radians(34), 0.70                  # yoklarken en çok dönüş ve yol
PAY_DON, DON_S = 0.12, 0.25                                  # eve dönüş ancak bu payla ve bu kadar süre boş görülünce başlar
UFUK_M, ADIM_M = 1.5, 0.075                                  # önceden denetlenen yol
YANLAR = tuple(0.25 + 0.05 * i for i in range(12))           # denenecek yanal kaymalar (m)
EN_UZUN_M, EN_UZUN_S = 5.0, 14.0
DIREK_HIZ = 5.0                                              # direksiyon en çok (tam sapma / sn)
KANIT, DOYUM, SILER = 1, 5, 2                                # hücre engel sayılsın diye gereken oy; en çok biriken oy; boş görülünce düşen oy
HUCRE = 0.05
UNUT_S, BOS_S = 4.0, 3.0                                     # yankı noktası ve görülen boşluk bundan eskiyse sayılmaz
GIREN_M, GIREN_A = 0.27, 0.12                                # hareketli engel: yankı, boş görülen dilimin en az bu kadar içinde (m, rad). Süzgeç yeni engeli 0,19 sn'ye dek geç bildirir
EL = 0.06                                                    # direksiyona dokunma eşiği
TUTUS_EN_AZ = 3.0                                            # m/sn²: ölçülen tutunma bundan azsa kaçılmaz
GORDU = {"kisi": "Kişi görüldü, duruyor", "hayvan": "Hayvan görüldü, duruyor", "arac": "Önde araç var, duruyor", "bisiklet": "Bisiklet görüldü, duruyor"}
YAZI = {"yokla": "Yol arıyor", "sol": "Soldan geçiyor", "sag": "Sağdan geçiyor", "don": "Çizgisine dönüyor"}


def fren_yolu(v, a=2.0, tepki=0.20):
    """Durma yolu (m): ölçüm ve karar gecikmesi + yumuşak fren."""
    return v * tepki + v * v / (2 * a)


class Goruntu:
    """Sensörlerin gördüğünün son birkaç saniyesi: dolu olabilecek hücreler ve boş görülen dilimler (Olcer çerçevesinde)."""

    def __init__(self, koni, menzil):
        self.koni, self.menzil = koni, menzil
        self.sifirla()

    def sifirla(self):
        self.h, self.dilim = {}, collections.deque(maxlen=160)      # hücre → [oy, son t, x, y]; dilim: (x, y, yön, yarıçap, t)

    def ekle(self, t, poz, birim, yeni_dilim):
        x, y, th = poz
        c, s, ka = math.cos(th), math.sin(th), self.koni - 0.06
        bos, yanki = [], []
        for u in birim:
            if u["g"] == "rear" or u["st"] not in ("ok", "clear", "near"):
                continue
            sx, sy, a = x + u["f"] * c - u["r"] * s, y + u["f"] * s + u["r"] * c, th + math.radians(u["a"])
            d = self.menzil if u["st"] == "clear" else 0.03 if u["st"] == "near" else u["d"]
            if d > 0.13:                                     # yankının kendisi ve ölçüm hatası (8 cm) boş sayılmaz
                bos.append((sx, sy, a, d - 0.08))
                if yeni_dilim:
                    self.dilim.append((sx, sy, a, d - 0.08, t))
            if u["st"] != "clear":
                yanki.append((sx, sy, a, d))

        def bosta(px, py):
            for sx, sy, a, r in bos:
                dx, dy = px - sx, py - sy
                if dx * dx + dy * dy < r * r and abs(aci(math.atan2(dy, dx) - a)) < ka:
                    return True
            return False
        for k, q in list(self.h.items()):
            if bosta(q[2], q[3]):
                q[0] -= SILER
                if q[0] <= 0:
                    del self.h[k]
        giren = False
        for sx, sy, a, d in yanki:                           # yankı yayın bir yerindendir: aynı çevrimde başka sensörün boş gördüğü yer değildir
            n, yay = max(2, int(math.ceil(2 * self.koni * d / HUCRE))), {}
            for i in range(n + 1):
                b = a - self.koni + 2 * self.koni * i / n
                px, py = sx + d * math.cos(b), sy + d * math.sin(b)
                yay.setdefault((round(px / HUCRE), round(py / HUCRE)), (px, py))
            kalan = {k: q for k, q in yay.items() if not bosta(*q)} or yay      # sensörler çelişirse yayın tümü engel sayılır
            if d < GOR_M and not giren:                      # yankının gelebileceği her yer az önce boş görülmüşse oraya bir şey girmiştir
                giren = all(self.bos_mu(px, py, t, GIREN_M, GIREN_A, 0.25, 1.5) for px, py in list(kalan.values())[::2])
            for k, (px, py) in kalan.items():
                q = self.h.setdefault(k, [0, t, px, py])
                q[0], q[1] = min(DOYUM, q[0] + 1), t
        for k in [k for k, q in self.h.items() if t - q[1] > UNUT_S]:
            del self.h[k]
        return giren

    def dolu(self):
        return [(q[2], q[3]) for q in self.h.values() if q[0] >= KANIT]

    def bos_mu(self, px, py, t, pay=0.0, pay_a=0.0, once=0.0, sure=BOS_S):
        """Bu nokta boş görüldü mü? pay, pay_a: sınırdan en az bu kadar içeride (m, rad); once ve sure: ne kadar önce (sn)."""
        ka = self.koni - pay_a
        for sx, sy, a, r, t0 in reversed(self.dilim):
            if t - t0 > sure:
                return False
            if t - t0 < once:
                continue
            dx, dy, r = px - sx, py - sy, r - pay
            if dx * dx + dy * dy <= r * r and abs(aci(math.atan2(dy, dx) - a)) <= ka:
                return True
        return False


class Kacis:
    """durum: kapali (ayar) | bekliyor | hizli (yalnız fren) | yokla | gec | don | dur (yer yok; gaz bırakılana dek)"""

    def __init__(self, cfg, dizi):
        self.cfg, self.a, self.g = cfg, dizi, cfg["geometry"]
        self.var = ozellik.ozellikler(cfg)["engelden_gecme"]["acik"]
        self.maks, self.L = math.radians(self.g["max_steer_deg"]), self.g["wheelbase_m"]
        self.goru = Goruntu(math.radians(cfg["assist"]["sensor_cone_deg"]), cfg["assist"]["range_m"] - 0.05)
        self.acik, self.durum, self.yazi, self.sira = False, "bekliyor" if self.var else "kapali", None, 0
        self.s, self.Y, self.yan, self.cizgi, self.yol_ciz = 0.0, 0.0, 0, None, []
        self.bosluk = {"sol": None, "sag": None}
        self._imza, self._olcum_t, self._plan_t, self._dilim_yol = None, -1e9, -1e9, -1e9
        self._yakin, self._izle, self._acik_t = collections.deque(), collections.deque(), None
        self._poz, self._kor = collections.deque(maxlen=12), 0
        self._fren, self._gorulen, self._dogru_t, self._sayi, self._dar = False, 0, -1e9, 0, False
        self.yol0 = self.t0 = self._yokla0 = self.d0 = 0.0
        self._giren = collections.deque(maxlen=6)            # son çevrimlerde boş yere giren yankı var mıydı
        self._simdi, self._uygun_t = (0.0, 0.0, 0.0), None

    # ---- dışarıdan sorulanlar ----
    @property
    def suruyor(self):
        """Direksiyon şu an araçta mı (dışarıdaki "kendi gidiyor" ışığı bunu izler)."""
        return self.durum in ("yokla", "gec", "don")

    def ayarla(self, acik, onay=False):
        """Dönüş: açılmadıysa neden, yoksa None."""
        if acik and not self.acik:
            if self.a.p.sonar.kapali:
                return "Takılı kit park sensörünü kapatıyor"
            if abs(self.a.p.v) > 0.05:
                return "Önce aracı durdur"
        self.acik = bool(acik)
        if not self.acik:
            self._bitir(None)
        return None

    def goz(self, now):
        """Ön kamera: (bakıyor mu, görülen tür ya da None). Kamera ya da tanıma yoksa (False, None): geçiş yalnız sensörlerle sürer."""
        g = getattr(self.a.p, "on_goz", None)
        return g.gecme(now) if hasattr(g, "gecme") else (False, None)

    def engel(self, p, now):
        """Kaçışa izin vermeyen ilk neden ya da None. Sürerken de her adımda sorulur."""
        h, d = p.yardim.h, p.dusme
        if not self.acik or not self.var:
            return "Kapalı"
        if p.locked or p.engel or not p.power.drive_ok or p.power.state == "stopping" or p.yumusak:
            return "Araç durduruluyor"
        if not p.assist or not p.sonar.available:
            return "Otomatik fren kapalı"
        if p.sonar.kapali:
            return "Takılı kit park sensörünü kapatıyor"
        if p.source not in ("ws", "pad") or p.isaret and p.isaret.aktif or p.geri_iz and p.geri_iz.acik or p.konfor.sabit.acik:
            return "Aracı sen sürmüyorsun"
        if (y := getattr(p, "yaris_ajan", None)) and (y.kod or y.bagli) or p.cfg.get("ilk_deneme", {}).get("acik") or p.ilk or p.algisiz:
            return "Bu sürüşte kullanılmaz"
        if p.olculmemis:
            return "Hız ve fren ölçülmedi"
        if p.speed_src == "model" or p.kayip.kopuk:
            return "Teker hızı ölçülmüyor"
        if p.yardim.bozuk or not h.taze(now):
            return "Hareket sensörü ölçmüyor"
        if tur := self.goz(now)[1]:
            return GORDU[tur]
        if d.acik and (d.kesik[1] or d.kesik[-1] or "yok" in d.durum.values()):
            return "Kenar var, durdu"
        if self._kor >= 5:                                   # tek çevrimlik "bilinmiyor" süzgeçtendir
            return "Park sensörü ölçmüyor"
        if h.m["patinaj"].on or h.m["savrulma"].on or p.karakter.secili == "kaygan":
            return "Zemin kaygan"
        t = p.dinamik.tutunma() if p.dinamik else None
        if t is not None and t < TUTUS_EN_AZ:
            return "Zemin kaygan"
        if abs(h.yokus) > 6.0 or abs(h.yan) > 6.0:
            return "Zemin eğimli"
        y = self.a.yasak
        if self.a.var["yasak_bolge"] and y.var and (y.kisik or self.a.yer() is None):
            return "Yasak bölge yakın"
        return None

    # ---- sürüş döngüsü (50 Hz) ----
    def adim(self, now, dt, p):
        if not self.var:
            return
        o = self.a.olcer
        poz = (o.x, o.y, o.th)
        self._poz.append((now, poz))
        neden = self.engel(p, now)
        birim = [u for u in p.sonar.units.values() if u["g"] != "rear"]
        imza = tuple((u["st"], u["d"]) for u in birim)
        yeni = imza != self._imza or now - self._olcum_t >= 0.045
        if not self.acik or neden == "Kapalı":
            self.durum = "bekliyor" if self.var else "kapali"
            return
        if yeni:
            self._imza, self._olcum_t = imza, now
            self._kor = self._kor + 1 if any(u["st"] in p.sonar.UNKNOWN for u in birim) else 0
            t = now - 0.06                                   # kartın süzgeci ve hat: ölçüm biraz eskidir
            eski = min(self._poz, key=lambda q: abs(q[0] - t))[1]
            ileri = o.toplam - self._dilim_yol >= 0.04
            self._giren.append(self.goru.ekle(now, eski, birim, ileri or self.suruyor))
            if ileri:
                self._dilim_yol = o.toplam
            self._oran(now, p, birim)
        gaz, el = p.inp["t"] > 0.05, abs(p.inp["s"]) > EL
        if self.durum == "dur":
            if not gaz or p.inp["t"] <= 0.05:
                self._bitir(None)
            return
        if self.suruyor:
            if not gaz:
                return self._bitir("Gazı bıraktın")
            if el:
                return self._bitir("Direksiyon sende")
            if neden:
                return self._dur(now, neden) if neden not in ("Araç durduruluyor", "Aracı sen sürmüyorsun") else self._bitir(neden)
            if self._hareketli() is True:
                return self._dur(now, "Engel hareket ediyor, duruyor")
            if o.toplam - self.yol0 > EN_UZUN_M or now - self.t0 > EN_UZUN_S:
                return self._dur(now, "Engel uzun, duruyor")
            return self._sur(now, dt, p, poz)
        d = self._onde(now, p, poz) if yeni else None
        if not gaz or el or p.v < EN_YAVAS:
            self._gorulen, self.durum = 0, "bekliyor"
            return
        if not yeni:
            return
        if self.durum == "hizli":                            # o engel yoldan çıkana dek yalnız fren
            self._acik_t = (self._acik_t or now) if d is None else None
            if self._acik_t and now - self._acik_t > 0.3:
                self.durum = "bekliyor"
            return
        self._gorulen = self._gorulen + 1 if d is not None else 0
        if self._gorulen < 2:
            return
        if p.v > EN_HIZLI:
            self._acik_t = None
            return self._yaz(now, "hizli", "Hızlı gidiyorsun, yalnız frenliyor", d)
        if self._gorulen < 4:                                # aynı engel dört çevrim: tek yankıyla direksiyon dönmez
            return
        if neden:
            if neden in GORDU.values():                      # önde engel, çevrede yürüyebilen biri var: asistanın durma yerini beklemeden durur
                self.s = p.out_s
                self._dur(now, neden)
            return
        if d < EN_AZ_M or self._hareketli() is not False:
            return                                           # asistan durdurur
        self._basla(now, p, poz, d)

    def _onde(self, now, p, poz):
        """Düz gidilirse gövdenin değeceği engele uzaklık (burundan, m) ya da None. Harita sürekli, asistanın koridoru doğrular:
        path_dist iki ön sensör birkaç cm ayrı okuyunca o çevrimde boş diyebiliyor, tek başına sayılmaz."""
        L = [u["d"] for u in p.sonar.units.values() if u["g"] == "front" and abs(u["a"]) < 20 and u["st"] == "ok"]
        if not L or min(L) > GOR_M:
            return None
        if yol_bak(p, 0.0, 1) is not None:
            self._dogru_t = now
        if now - self._dogru_t > 0.35:
            return None
        self.cizgi, on, yari = poz, self.g["front_m"], self.g["body_half_m"] + 0.03
        X = [x for x, y in self._dolu((0.0, 0.0, 0.0)) if x > on and abs(y) < yari]
        return min(L) if X else None

    def _oran(self, now, p, birim):
        """Önü gören iki sensörün yaklaşma hızı: duran engelden hızlı yaklaşan ya da araç giderken uzaklaşan şey hareketlidir."""
        L = sorted((u for u in birim if u["g"] == "front"), key=lambda u: abs(u["a"]))[:2]
        L = [u["d"] for u in L if u["st"] == "ok"]
        if not L:
            self._izle.clear()
            return
        self._izle.append((now, self.a.olcer.toplam, min(L)))
        while now - self._izle[0][0] > 0.40:
            self._izle.popleft()

    def _hareketli(self):
        """True: engel hareketli · False: duruyor · None: henüz bilinmiyor."""
        if self.durum in ("bekliyor", "yokla") and sum(self._giren) >= 3:      # tek sahte yankı yetmez; dönerken eğik yüzey de kaybolup belirir
            return True
        q = self._izle
        if len(q) < 5 or q[-1][0] - q[0][0] < 0.14:
            return None                                      # henüz bilinmiyor
        n = len(q) // 2
        ort = lambda L, i: sum(x[i] for x in L) / len(L)      # noqa: E731
        a, b = list(q)[:n], list(q)[-n:]
        yol, dd, sure = ort(b, 1) - ort(a, 1), ort(b, 2) - ort(a, 2), ort(b, 0) - ort(a, 0)
        if self.suruyor:                                     # dönerken sensör yana da kayar; yankı engelin üstünde gezinir
            return dd < -1.8 * yol - 0.30 * sure - 0.03
        return dd < -1.25 * yol - 0.12 * sure - 0.02 or dd > -0.45 * yol + 0.12 * sure + 0.02

    # ---- karar ----
    def _basla(self, now, p, poz, d):
        self.cizgi, self.yol0, self.t0 = poz, self.a.olcer.toplam, now
        self.s, self.Y, self.yan, self._fren, self._uygun_t, self._sayi, self._dar = p.out_s, 0.0, 0, False, None, 0, False
        self.d0 = d
        sec = self._sec(now, p, poz, (-1, 1))
        if sec:
            return self._gec(now, sec, d)
        self.yan = self._acik_yan(p)
        if not self.yan or not p.pa.a["stop_m"] + 0.10 < d:
            return self._dur(now, "Yer yok, duruyor")
        self._yokla0 = self.a.olcer.toplam
        self._yaz(now, "yokla", YAZI["yokla"], d)

    def _acik_yan(self, p):
        """Yoklanacak yan: o yana bakan ön ve yan sensörlerin gördüğü boşluk. İkisi de kapalıysa 0."""
        en = {}
        for yan in (-1, 1):
            L = [u for u in p.sonar.units.values() if u["r"] * yan > 0 and u["g"] != "rear"]
            dis = max((u for u in L if u["g"] == "front"), key=lambda u: abs(u["a"]))
            m = lambda u: self.goru.menzil if u["st"] == "clear" else 0.0 if u["d"] is None else u["d"]      # noqa: E731
            yanlar = min((m(u) for u in L if u["g"] != "front"), default=0.0)
            en[yan] = (m(dis) + 0.8 * min(yanlar, 1.0)) if yanlar > 0.35 else 0.0
        a, b = en[-1], en[1]
        if max(a, b) <= 0.0:
            return 0
        return 1 if b > a + 0.05 else -1

    def _cizgide(self, poz):
        x0, y0, t0 = self.cizgi
        dx, dy, c, s = poz[0] - x0, poz[1] - y0, math.cos(t0), math.sin(t0)
        return dx * c + dy * s, -dx * s + dy * c, aci(poz[2] - t0)

    def _direk(self, y, psi, Y, tavan):
        """Kaymayı Y'ye götüren direksiyon (−1…1). Hedef yön kalan yana kaymayla büyür, 40°'yi geçmez."""
        hedef = kis(2.6 * (Y - y), -0.70, 0.70)
        k = kis(4.2 * (hedef - psi), -9.0, 9.0)              # eğrilik (1/m)
        return kis(math.atan(k * self.L) / self.maks, -tavan, tavan)

    def _iz(self, bas, Y, tavan, v):
        """Y kaymasıyla gidilecek yol: [(x, y, yön)] çizgi çerçevesinde. Gerçek denetimin aynısı oynatılır."""
        x, y, psi = bas
        s, cok, L = self.s, DIREK_HIZ * ADIM_M / max(0.25, v), []
        for _ in range(int(UFUK_M / ADIM_M)):
            s += kis(self._direk(y, psi, Y, tavan) - s, -cok, cok)
            don = ADIM_M * math.tan(s * self.maks) / self.L
            x, y, psi = x + ADIM_M * math.cos(psi + don / 2), y + ADIM_M * math.sin(psi + don / 2), psi + don
            L.append((x, y, psi))
        return L

    def _sigar(self, iz, dolu, pay):
        """Gövde + pay bu yolda hiçbir dolu hücreye değmiyor mu?"""
        return self._bos_yol(iz, dolu, pay) is None

    def _bos_yol(self, iz, dolu, pay):
        """Yol üstünde ilk dolu hücreye değene dek gidilen yol (m); değmiyorsa None."""
        on, arka, yari = self.g["front_m"], self.g["rear_m"], self.g["body_half_m"]
        for i, (x, y, psi) in enumerate(iz):
            c, s = math.cos(psi), math.sin(psi)
            for px, py in dolu:
                dx, dy = px - x, py - y
                f = dx * c + dy * s
                if -arka - 0.02 < f < on + PAY_ON and abs(dy * c - dx * s) < yari + pay:
                    return i * ADIM_M
        return None

    def _gorulmus(self, iz, now, bas):
        """Yolun gövdeyle süpürülen köşeleri sensörlerce boş görülmüş mü?"""
        on, yari = self.g["front_m"], self.g["body_half_m"]
        x0, y0, t0 = self.cizgi
        c0, s0 = math.cos(t0), math.sin(t0)
        for x, y, psi in iz[1::2]:
            if x - bas[0] > 0.9:
                break
            c, s = math.cos(psi), math.sin(psi)
            for r in (-yari, yari):
                X, Y = x + on * c - r * s, y + on * s + r * c
                if not self.goru.bos_mu(x0 + X * c0 - Y * s0, y0 + X * s0 + Y * c0, now):
                    return False
        return True

    def _yasaksiz(self, iz):
        """Yol çizilmiş yasak bölgeye giriyor mu? Bölge yoksa sorulmaz."""
        ys, yer = self.a.yasak, self.a.yer()
        if not (self.a.var["yasak_bolge"] and ys.var):
            return True
        x, y, psi = self._simdi
        for X, Y, P in iz[::3]:
            c, s = math.cos(yer[2] - psi), math.sin(yer[2] - psi)
            q = (yer[0] + (X - x) * c - (Y - y) * s, yer[1] + (X - x) * s + (Y - y) * c, yer[2] + P - psi)
            if ys.yol(q, 0.0, 1, 0.05, self.g["front_m"], self.g["rear_m"], self.g["body_half_m"] + PAY_M) < 0.05:
                return False
        return True

    def _dolu(self, bas):
        """Yolun yakınındaki dolu hücreler, çizgi çerçevesinde."""
        x0, y0, t0 = self.cizgi
        c, s, out = math.cos(t0), math.sin(t0), []
        for px, py in self.goru.dolu():
            dx, dy = px - x0, py - y0
            X, Y = dx * c + dy * s, -dx * s + dy * c
            if bas[0] - 0.4 < X < bas[0] + UFUK_M + 0.6 and abs(Y) < 1.3:
                out.append((X, Y))
        return out

    def _sec(self, now, p, poz, yanlar, dar=False):
        """Sığılan yan ve kayma: (yan, Y, iz) ya da None. İki yanın boş genişliğini de yazar; açık olan kazanır."""
        bas = self._simdi = self._cizgide(poz)
        dolu, tavan, v = self._dolu(bas), p.dir_oran(), max(0.3, min(p.v, GEC_HIZ))
        en = []
        for yan in yanlar:
            uyan = []
            for Y in YANLAR:
                iz = self._iz(bas, yan * Y, tavan, v)
                if self._sigar(iz, dolu, PAY_M):
                    uyan.append((Y, iz))
                elif uyan:
                    break
            ad = "sol" if yan < 0 else "sag"
            self.bosluk[ad] = round(uyan[-1][0] - uyan[0][0] + 2 * (self.g["body_half_m"] + PAY_M), 2) if uyan else 0.0
            uyan = [q for q in uyan if self._gorulmus(q[1], now, bas) and self._yasaksiz(q[1])]
            if uyan:
                orta = uyan[min(1, len(uyan) - 1)]           # sığan en kısa kayma + bir adım
                en.append((round(self.bosluk[ad], 1), -orta[0], yan, orta))
        if not en:
            return None
        _, _, yan, (Y, iz) = max(en)
        return yan, yan * Y, iz

    # ---- geçiş ----
    def _gec(self, now, sec, d=None):
        self.yan, self.Y, iz = sec
        self._ciz(iz)
        self._yaz(now, "gec", YAZI["sol" if self.yan < 0 else "sag"], d)

    def _sur(self, now, dt, p, poz):
        bas = self._simdi = self._cizgide(poz)
        tavan = p.dir_oran()
        plan = now - self._plan_t >= 0.09
        if plan:
            self._plan_t = now
            if self.durum == "yokla":
                if sec := self._sec(now, p, poz, (self.yan,)):
                    self._gec(now, sec)
                elif abs(bas[2]) > YOKLA_ACI or self.a.olcer.toplam - self._yokla0 > YOKLA_M or p.pa.stage == "stop":
                    return self._dur(now, "Yer yok, duruyor")
            elif not self._yenile(now, p, bas, tavan):
                return
        if self.durum == "yokla":
            hedef = kis(self.yan * 1.0, -tavan, tavan)
        else:
            hedef = self._direk(bas[1], bas[2], self.Y, tavan)
        self.s += kis(hedef - self.s, -DIREK_HIZ * dt, DIREK_HIZ * dt)

    def _yenile(self, now, p, bas, tavan):
        """Saniyede ≈ 10 kez: önce eve dönüş denenir, olmazsa süren kayma, o da olmazsa aynı yanda başka kayma. Dönüş: sürüyor mu."""
        dolu, v, self._dar = self._dolu(bas), max(0.3, min(p.v, GEC_HIZ)), False
        if self.durum == "don" and abs(bas[1]) < 0.04 and abs(bas[2]) < 0.06:
            self._bitir(None)
            return False
        ev = self._iz(bas, 0.0, tavan, v)
        if self._sigar(ev, dolu, PAY_M if self.durum == "don" else PAY_DON) and self._gorulmus(ev, now, bas) and self._yasaksiz(ev):
            self._uygun_t = self._uygun_t or now
            if self.durum == "don" or now - self._uygun_t > DON_S:     # kısa boşluğa dönülmez: sağa sola titremez
                self.Y = 0.0
                self._ciz(ev)
                if self.durum != "don":
                    self._yaz(now, "don", YAZI["don"])
                return True
        else:
            self._uygun_t = None
        if self.durum == "don":                              # dönerken yeni engel: zincir
            if (self._bos_yol(ev, dolu, PAY_M - 0.02) or 9.0) > fren_yolu(p.v) + 0.15:
                self._dar = True                             # henüz uzak: yavaşlar, bakmayı sürdürür
                self._ciz(ev)
                return True
            self._sayi += 1
            if self._sayi > 3:
                self._dur(now, "Yer yok, duruyor")
                return False
            sec = self._sec(now, p, self._poz[-1][1], (self.yan,)) or self._sec(now, p, self._poz[-1][1], (-self.yan,))
            if not sec:
                self._dur(now, "Yer yok, duruyor")
                return False
            self._gec(now, sec)
            return True
        iz = self._iz(bas, self.Y, tavan, v)
        if self._sigar(iz, dolu, PAY_M - 0.02):
            self._ciz(iz)
            return True
        if sec := self._sec(now, p, self._poz[-1][1], (self.yan,)):
            self.Y = sec[1]
            self._ciz(sec[2])
            return True
        if self._bos_yol(iz, dolu, PAY_M - 0.02) > fren_yolu(p.v):       # çakışma uzakta: durmaya yer var, dönerken yankı netleşir
            self._ciz(iz)
            self._dar = True
            return True
        self._dur(now, "Yer yok, duruyor")
        return False

    # ---- bitiş ----
    def _yaz(self, now, durum, yazi, d=None):
        self.durum, self.yazi, self.sira = durum, yazi, self.sira + 1
        log.info("engelden geçme: %s · %s (engel %s m, hız %.2f, sol %s, sağ %s)", durum, yazi, "?" if d is None else round(d, 2), self.a.p.v, self.bosluk["sol"], self.bosluk["sag"])

    def _dur(self, now, neden):
        self._fren, self.yol_ciz = True, []
        self._yaz(now, "dur", neden)

    def _bitir(self, neden):
        if self.durum not in ("bekliyor", "kapali"):
            self.sira += 1
            log.info("engelden geçme bitti: %s", neden or "tamam")
        self.durum, self.yazi, self._fren, self.yol_ciz, self._gorulen = "bekliyor" if self.var else "kapali", neden, False, [], 0
        self._uygun_t = None

    def _ciz(self, iz):
        self.yol_ciz = iz[::2]

    # ---- çıkışlar (surucu_yardim'ın gaz ve direksiyonu) ----
    def direksiyon(self, s):
        return self.s if self.suruyor or self.durum == "dur" and abs(self.a.p.v) > 0.03 and abs(self.a.p.inp["s"]) <= EL else s

    def gaz(self, out, p):
        """Yalnız kısar ya da frenler."""
        if self.durum == "dur":
            return min(out, -0.35) if p.v > 0.08 and p.esc_fwd else min(out, 0.0)
        if not self.suruyor:
            return out
        hiz = YOKLA_HIZ if self.durum == "yokla" or self._dar else GEC_HIZ
        return min(out, hiz / self.g["v_full_mps"]) if out > 0 else out

    # ---- ekran ve kayıt ----
    def ozet(self):
        """yol: aracın şu anki çerçevesinde [ileri, sağ] cm; ekran çizgiyi bundan çizer."""
        yol = []
        if self.yol_ciz:
            x, y, psi = self._cizgide((self.a.olcer.x, self.a.olcer.y, self.a.olcer.th))
            c, s = math.cos(psi), math.sin(psi)
            yol = [[round(100 * ((X - x) * c + (Y - y) * s)), round(100 * (-(X - x) * s + (Y - y) * c))] for X, Y, _ in self.yol_ciz]
        return {"acik": self.acik, "durum": self.durum, "yazi": self.yazi, "sira": self.sira, "yan": self.yan if self.suruyor else 0, "yol": yol, "bosluk": self.bosluk, "enHizli": EN_HIZLI,
                "goz": self.goz(self.a.saat())[0]}

    def kayit(self):
        """Kara kutu satırı ya da None."""
        if not self.acik or self.durum in ("bekliyor", "kapali"):
            return None
        x, y, psi = self._cizgide((self.a.olcer.x, self.a.olcer.y, self.a.olcer.th)) if self.cizgi else (0, 0, 0)
        return [self.durum, self.yan, round(self.Y, 2), self.bosluk["sol"], self.bosluk["sag"], round(y, 2), round(math.degrees(psi)), round(self.s, 2)]
