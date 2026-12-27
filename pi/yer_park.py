# -*- coding: utf-8 -*-
"""Boş yer bulup park etme ve dar yerde dönüş (../kendi-surus.md).

Tarama : araç yavaş geçerken ön yan sensör, iki engel arasındaki boşluğu ölçer. Koninin geniş oluşu kenarın yerini uzaklıktan hesaplayarak
         düzeltilir; yine de birkaç santim belirsizdir.
Plan   : ölçülen boşluk ve aracın gövdesiyle, yaylardan ve düzlerden oluşan hareketler. Bütün yol önceden gövdeyle denetlenir.
YerPark: planı hareket hareket sürer. Her hareketin sonunda durur, direksiyonu dururken çevirir. Dönüşte plan yoktur: sensörlerin gösterdiği
         yer bitene kadar bir ileri bir geri gider."""
import collections
import math

from kip_ortak import EN_AZ_GAZ, Kip, aci, kis, yol_bak

YAKIN_M = 0.60                                               # bundan yakın yüzey "park etmiş araç / kutu" sayılır
EN_HIZLI = 1.0                                               # taranırken aracın hızı
PAY_M = 0.04                                                 # planlanan yolda gövdenin çevresinde boş kalması gereken yer
KULLAN = 0.94                                                # planda direksiyonun kullanılan payı: kalanı düzeltmeye
ARKA_M, ON_M = 0.33, 0.30                                    # asistan arkada yaklaşık 30, önde 25 cm'de keser
OLCUM_M = 0.03                                               # kenarın yeri bu kadar şaşabilir: boşluk iki uçtan dar sayılır
DIK_EN_AZ, YAN_EN_AZ = 0.52, 0.21                            # YAN: bundan yakın yüzeyi asistan arka koridorda sayar


class Tarama:
    """Bir yandaki boşluğu bulur. yer: {"u0", "u1", "v", "derin", "a"}: boşluk aracın yolu boyunca u0–u1 arasında, yüzü yoldan v uzakta."""

    def __init__(self, birim, g, koni):
        self.koni = koni                                     # yarı açı, rad
        self.b, self.g, self.yan = birim, g, 1 if birim["r"] > 0 else -1
        self.sifirla()

    def sifirla(self):
        self.durum, self.yer = "ara", None                   # ara (ilk engeli bekler) | dolu | bos
        self.iz = collections.deque(maxlen=60)               # dolu iken (u, d)
        self.bosluk, self.ilk = [], None
        self.dolu2 = []
        self.eksen = None                                    # taramanın başladığı yer: u ekseni

    def _ortanca(self, L):
        return sorted(L)[len(L) // 2]

    def adim(self, pose, d, st, v):
        """pose: Olcer'deki (x, y, yön). Yalnız ileri ve yavaş giderken."""
        if st not in ("ok", "clear", "near") or not 0.05 < v < EN_HIZLI:
            return
        x, y, th = pose
        if self.eksen is None:
            self.eksen = (x, y, th)
        ex, ey, eth = self.eksen
        if abs(aci(th - eth)) > math.radians(12):            # araç döndü: ölçü aynı yolda değil
            self.sifirla()
            return
        c, s, f, r = math.cos(eth), math.sin(eth), self.b["f"], self.b["r"]
        sx, sy = x + f * math.cos(th) - r * math.sin(th), y + f * math.sin(th) + r * math.cos(th)
        u, w = (sx - ex) * c + (sy - ey) * s, (-(sx - ex) * s + (sy - ey) * c) * self.yan      # w: sensörün yoldan yana uzaklığı
        d = 0.05 if st == "near" else d
        yakin = d is not None and d < YAKIN_M
        if self.durum in ("ara", "dolu"):
            if yakin:
                D = self._ortanca([q[1] for q in self.iz]) if len(self.iz) >= 5 else d
                if self.durum == "dolu" and d > D + 0.12:    # yüzey bitti, köşe uzaklaşıyor ya da gerideki duvar görünüyor
                    return self._bos(u, w, d)
                self.iz.append((u, d, w))
                if len(self.iz) >= 5 and self.iz[-1][0] - self.iz[0][0] > 0.10:
                    self.durum = "dolu"
            elif self.durum == "dolu":
                self._bos(u, w, d)
            else:
                self.iz.clear()
            return
        D = self.ilk["D"]
        if yakin and d < D + 0.14:
            self.dolu2.append((u, d, w))
            if u - self.dolu2[0][0] > 0.10:
                self._bitir()
            return
        self.dolu2 = []
        self.bosluk.append((u, d))
        if u - self.ilk["u0"] > 4.0:                         # ikinci engel hiç gelmedi: yer sayılmaz
            self.sifirla()

    def _bos(self, u, w, d):
        q = list(self.iz)
        D = self._ortanca([x[1] for x in q[:max(3, len(q) - 8)]])
        # Köşe: son görüldüğü yerde uzaklığı D'den büyükse sensör onu geçmiştir
        son_u, son_d = q[-1][0], q[-1][1]
        self.ilk = {"D": D, "u0": son_u - math.sqrt(max(0.0, son_d ** 2 - D ** 2)), "v": self._ortanca([x[2] for x in q]) + D}
        self.durum, self.bosluk, self.dolu2 = "bos", [(u, d)], []

    def _bitir(self):
        q = self.dolu2
        D = self._ortanca([x[1] for x in q[len(q) // 2:]])
        u1, v1 = q[0][0] + math.sqrt(max(0.0, q[0][1] ** 2 - D ** 2)), self._ortanca([x[2] for x in q]) + D
        u0 = self.ilk["u0"]
        orta, dip = [q for q in self.bosluk if u0 + (u1 - u0) / 3 < q[0] < u1 - (u1 - u0) / 3], []
        D0 = self.ilk["D"]
        for u, d in orta:                                    # köşeden ya da yan yüzden dönen yankı boşluğun dibi değildir
            bek = _yanki(u, 0.0, math.radians(abs(self.b["a"])), self.koni, _duvarlar(u0, u1, D0, 1, None))
            if d is not None and (bek is None or d < bek - 0.06):
                dip.append(d)
        derin = self._ortanca(dip) - D0 if len(dip) > len(orta) / 2 else None      # None: dibi görünmüyor
        if u1 - u0 > DIK_EN_AZ and orta:
            self.yer = {"u0": u0 + OLCUM_M, "u1": u1 - OLCUM_M, "v": min(self.ilk["v"], v1), "derin": derin, "eksen": self.eksen, "yan": self.yan}
        # İkinci engel, sıradaki boşluğun ilk engelidir
        self.durum, self.iz, self.bosluk, self.dolu2 = "dolu", collections.deque(q, maxlen=60), [], []


def _ilerle(x, y, th, ds, k):
    d = ds * k
    return x + ds * math.cos(th + d / 2), y + ds * math.sin(th + d / 2), th + d


def _govde(g, x, y, th, pay):
    """Gövdenin çevresindeki noktalar."""
    on, ar, h = g["front_m"] + pay, -g["rear_m"] - pay, g["body_half_m"] + pay
    c, s = math.cos(th), math.sin(th)
    o = [(f, r) for f in (ar, on) for r in (-h, -h / 2, 0.0, h / 2, h)] + [(ar + (on - ar) * i / 6, r) for i in range(1, 6) for r in (-h, h)]
    return [(x + f * c - r * s, y + f * s + r * c) for f, r in o]


def carpar(g, yer, x, y, th, pay):
    """Gövde, boşluğun iki yanındaki engellere ya da dibine değiyor mu. Eksenler: x yol boyunca, y boşluğun yanına +."""
    dip = 9.0 if yer["derin"] is None else yer["v"] + yer["derin"]
    return any(Y > dip or Y > yer["v"] and not yer["u0"] < X < yer["u1"] for X, Y in _govde(g, x, y, th, pay))


def sinanir(g, yer, bas, hamle, pay):
    """hamle: [(yön, direksiyon −1…1 [+ boşluğun yanına], uzunluk)]. Dönüş: varılan yer ya da None (çarpar)."""
    x, y, th = bas
    kap = math.tan(math.radians(g["max_steer_deg"])) / g["wheelbase_m"]
    for yon, s, boy in hamle:
        n = max(1, int(boy / 0.03))
        for _ in range(n):
            x, y, th = _ilerle(x, y, th, yon * boy / n, _kappa(s, kap, g))
            if carpar(g, yer, x, y, th, pay):
                return None
    return x, y, th


def _kappa(s, kap, g):
    return math.tan(s * math.radians(g["max_steer_deg"])) / g["wheelbase_m"] if s else 0.0


def _isin(x, y, a, duvar, menzil=1.5):
    """(x, y)'den a yönünde ilk duvara uzaklık ya da None. duvar: (x0, y0, x1, y1)"""
    dx, dy, en = math.cos(a), math.sin(a), menzil
    for x0, y0, x1, y1 in duvar:
        ex, ey = x1 - x0, y1 - y0
        det = ex * dy - ey * dx
        if abs(det) > 1e-9:
            s, t = ((x - x0) * dy - (y - y0) * dx) / det, ((x - x0) * ey - (y - y0) * ex) / det
            if 0.0 <= s <= 1.0 and 0.0 < t < en:
                en = t
    return en if en < menzil else None


def _yanki(x, y, a, koni, duvar):
    """(x, y)'deki, a yönüne bakan sensörün göreceği ilk yankı ya da None."""
    return min((d for k in range(-4, 5) if (d := _isin(x, y, a + k * koni / 4, duvar))), default=None)


def _duvarlar(u0, u1, v, w, derin):
    """Ölçülen boşluğun yüzeyleri. w: boşluğun yanı (+1 sağ)."""
    ic = v + 0.8 * w
    L = [(u0 - 1.5, v, u0, v), (u0, v, u0, ic), (u1, v, u1, ic), (u1, v, u1 + 1.5, v)]
    return L if derin is None else L + [(u0 - 0.5, v + derin * w, u1 + 0.5, v + derin * w)]


def asistan_gecirir(p, g, yer, bas, hamle):
    """Asistan bu yolu yarıda keser mi? Sensörlerin göreceği, ölçülen boşluktan hesaplanır ve asistanın kendi hesabına verilir: onun payı
    gövdeninkinden geniştir ve yankının yerini kabaca bilir. Son hareket sınanmaz (onu asistanın bitirmesi olağandır)."""
    w = yer["yan"]
    duvar = _duvarlar(yer["u0"], yer["u1"], yer["v"] * w, w, yer["derin"])
    pa, koni = p.pa, math.radians(p.cfg["assist"]["sensor_cone_deg"])
    x, y, th = bas[0], bas[1] * w, bas[2] * w
    saklanan = pa.near, pa.hits, pa.points
    try:
        for yon, s, boy in (h for i, h in enumerate(hamle) if h[1] or i < len(hamle) - 1):
            s *= w
            grup, n, dur = "front" if yon > 0 else "rear", max(1, round(boy / 0.07)), 0.26 if yon > 0 else 0.28      # asistan yaklaşırken yavaşlatır, ≈ 25 cm'de keser
            for j in range(n):
                c, q, U = math.cos(th), math.sin(th), []
                for u in p.sonar.units.values():
                    if u["g"] == grup:
                        e = _yanki(x + u["f"] * c - u["r"] * q, y + u["f"] * q + u["r"] * c, th + math.radians(u["a"]), koni, duvar)
                        U.append({**u, "d": e, "st": "clear" if e is None else "ok"})
                d = pa.path_dist(U, s * math.radians(g["max_steer_deg"]), yon)
                if d is not None and d < dur and d < (n - j) * boy / n + dur - 0.05:
                    return False
                x, y, th = _ilerle(x, y, th, yon * boy / n, _kappa(s, None, g))
        return True
    finally:
        pa.near, pa.hits, pa.points = saklanan


def paralel(g, yer, bas, uygun=lambda h: True):
    """S biçiminde geri giriş, sonra ortalama. Dönüş: hamleler ya da None (dar)."""
    x0, y0, th0 = bas
    boy, k = yer["u1"] - yer["u0"], _kappa(KULLAN, None, g)
    hedef_v = yer["v"] + g["body_half_m"] + 0.03             # gövde yüzden 3 cm içeride
    if yer["derin"] is not None and hedef_v + g["body_half_m"] + PAY_M > yer["v"] + yer["derin"]:
        return None
    en_geri, en_ileri = yer["u0"] + g["rear_m"] + ARKA_M, yer["u1"] - g["front_m"] - ON_M
    if en_geri > en_ileri + 0.02:
        return None
    # a: ilk yayda dönülen açı; iki yayın yana kayması hedefe eşit olana kadar aranır. Geri giderken direksiyon boşluğa kırılınca burun dışarı döner
    alt, ust = 0.0, math.radians(75)

    def yana(a):
        x, y, th = 0.0, y0, th0
        x, y, th = _ilerle_yay(x, y, th, -(a + th0) / k, k)
        return _ilerle_yay(x, y, th, -a / k, -k)
    for _ in range(30):
        a = (alt + ust) / 2
        alt, ust = (a, ust) if yana(a)[1] < hedef_v else (alt, a)
    dx, y, _ = yana(a)
    if abs(y - hedef_v) > 0.02:
        return None
    for u in (en_geri + (en_ileri - en_geri) * i / 3 for i in range(4)):
        d = u - dx - x0
        h = [(1 if d > 0 else -1, 0.0, abs(d))] if abs(d) > 0.03 else []
        h += [(-1, KULLAN, (a + th0) / k), (-1, -KULLAN, a / k)]
        orta = (yer["u0"] + yer["u1"] - g["front_m"] + g["rear_m"]) / 2 - u
        if abs(orta) > 0.05:
            h.append((1 if orta > 0 else -1, 0.0, abs(orta)))
        if sinanir(g, yer, bas, h, PAY_M) and uygun(h):
            return h
    return None


def dik(g, yer, bas, uygun=lambda h: True):
    """Geri geri, burnu yola bakacak biçimde. Dönüş: hamleler ya da None."""
    x0, y0, th0 = bas
    k = _kappa(KULLAN, None, g)
    orta, boy = (yer["u0"] + yer["u1"]) / 2, math.pi / 2 + th0
    x, y, _ = _ilerle_yay(0.0, y0, th0, -boy / k, k)
    # Burun yüzle aynı hizada: arka aks yüzden front_m içeride. Dibi görünmüyorsa arka sensör durdurur
    son = yer["v"] + g["front_m"] - y
    if yer["derin"] is not None and yer["derin"] > 1.0:
        son = min(son, yer["v"] + yer["derin"] - g["rear_m"] - ARKA_M - y)
    if son < -0.02:
        return None
    for kay in (0.0, 0.03, -0.03, 0.06, -0.06, 0.09, -0.09):  # ortadan biraz kaçık giriş, köşeye daha uzak dönebilir
        d = orta + kay - x - x0
        h = ([(1 if d > 0 else -1, 0.0, abs(d))] if abs(d) > 0.03 else []) + [(-1, KULLAN, boy / k)] + ([(-1, 0.0, son)] if son > 0.03 else [])
        if sinanir(g, {**yer, "derin": None}, bas, h, PAY_M) and uygun(h):
            return h
    return None


def _ilerle_yay(x, y, th, ds, k):
    t = th + ds * k
    return x + (math.sin(t) - math.sin(th)) / k, y - (math.cos(t) - math.cos(th)) / k, t


class YerPark(Kip):
    kaynak, ad = "yerPark", "Yer bulup park etme"
    HIZ = 0.28                                               # m/sn, ≈ 1 km/sa

    def __init__(self, cfg, dizi):
        super().__init__(cfg, dizi)
        s = {u["id"]: u for u in cfg["sonars"]}
        yan = [u for u in s.values() if abs(math.sin(math.radians(u["a"]))) > 0.86]
        self.tarama = []
        for w in (-1, 1):                                    # her yanda öndeki yan sensör
            L = [u for u in yan if u["r"] * w > 0]
            if L:
                self.tarama.append(Tarama(max(L, key=lambda u: u["f"]), self.g, math.radians(cfg["assist"]["sensor_cone_deg"])))
        self.is_, self.hamle, self.j, self.izle_t = "paralel", [], 0, -1e9
        self._plan_k = self._plan = None

    # ---- boşluk arama ----
    def tara(self, now, p):
        if self.acik:
            return
        if now - self.izle_t > 3.0:                          # ekranı kapalı: eski boşluk kalmasın
            for t in self.tarama:
                t.sifirla()
            return
        o = self.a.olcer
        for t in self.tarama:
            u = p.sonar.units[t.b["id"]]
            t.adim((o.x, o.y, o.th), u["d"] if u["st"] == "ok" else None, u["st"], p.v if p.esc_fwd else 0.0)

    def yerler(self):
        return [t for t in self.tarama if t.yer]

    def _bas(self, yer):
        """Aracın yeri boşluğun ekseninde (x yol boyunca, y boşluğun yanına +)."""
        ex, ey, eth = yer["eksen"]
        o = self.a.olcer
        dx, dy = o.x - ex, o.y - ey
        return dx * math.cos(eth) + dy * math.sin(eth), yer["yan"] * (-dx * math.sin(eth) + dy * math.cos(eth)), yer["yan"] * aci(o.th - eth)

    def plan(self, is_):
        """Dönüş: (hamleler [direksiyon + sağ], neden olmadı). Hesap birkaç ms sürer: araç kıpırdamadıysa yinelenmez."""
        o = self.a.olcer
        k = (is_, round(o.x, 2), round(o.y, 2), round(o.th, 2), tuple(id(t.yer) for t in self.tarama))
        if k != self._plan_k:
            self._plan_k, self._plan = k, self._planla(is_)
        return self._plan

    def _planla(self, is_):
        L = self.yerler()
        if not L:
            return None, "Boş yer bulunmadı, iki engelin yanından yavaşça geç"
        neden = "Boşluk dar"
        for t in L:
            y = t.yer
            bas = self._bas(y)
            if abs(bas[2]) > math.radians(12):
                neden = "Araç yola paralel değil, düzelt"
                continue
            if bas[0] - y["u1"] > 1.6 or bas[0] < y["u0"] - 0.5:
                neden = "Boşluktan uzaklaştın, yeniden geç"
                continue
            if y["v"] - bas[1] < self.g["body_half_m"] + YAN_EN_AZ:
                neden = "Yandaki engele çok yakınsın, en az 25 cm açık geç"
                continue
            h = (paralel if is_ == "paralel" else dik)(self.g, y, bas, lambda h: asistan_gecirir(self.a.p, self.g, y, bas, h))
            if h:
                return [(yon, s * y["yan"], boy) for yon, s, boy in h], None
        return None, neden

    # ---- kip ----
    def ozel(self, now, p):
        if self.yon < 0 and self.geri_tavan(p) < EN_AZ_GAZ:
            return "Kenarda durabilecek hız, motorun en düşük gazından az"
        return None

    def engel(self, now, p):
        if u := p.sonar.unknown("rear") + p.sonar.unknown("left") + p.sonar.unknown("right"):
            return "Park sensörü ölçmüyor: " + ", ".join(u)
        if p.dusme.kesik[-1]:
            return "Arkada zemin yok"
        if self.geri_tavan(p) < EN_AZ_GAZ:
            return "Kenarda durabilecek hız, motorun en düşük gazından az"
        if self.is_ == "donus":
            return "Dönmek için yer yok" if max(self._yer(p, y, s) for y in (1, -1) for s in (-1, 1)) < 0.12 else None
        return self.plan(self.is_)[1]

    def ac(self, now):
        self.hamle = [] if self.is_ == "donus" else self.plan(self.is_)[0]
        super().ac(now)
        self.j, self.dur_t, self.say = -1, now, len(self.hamle)
        self.donulen, self.hedef = 0.0, 0.0
        o = self.a.olcer
        self.th0 = o.th
        if self.is_ == "donus":                              # burnu, daha açık olan yana
            sol, sag = (yol_bak(self.a.p, s, 1) for s in (-1.0, 1.0))
            self.don_yan = 1 if (9 if sag is None else sag) >= (9 if sol is None else sol) else -1
        self._sirada()

    def _sirada(self):
        """Sıradaki hareketi hazırlar. Dönüş: var mı."""
        o = self.a.olcer
        self.j += 1
        if self.is_ == "donus":
            kalan = math.pi - abs(self._don())
            if kalan < math.radians(4) or self.j >= 9:
                return False
            self.yon = 1 if self.j % 2 == 0 else -1
            # İleri giderken don_yan'a, geri giderken öbür yana kır: burun hep aynı yana döner
            self.s = float(self.don_yan * self.yon)
            self.boy, self.aci = 9.0, min(kalan, math.radians(75 if self.yon > 0 else 60))
        else:
            if self.j >= len(self.hamle):
                return False
            self.yon, self.s, self.boy = self.hamle[self.j]
            self.aci = abs(self.boy * _kappa(self.s, None, self.g)) if self.s else None
        self.bas_yol, self.bas_th = o.toplam, o.th
        self._hiz_sifirla()
        return True

    def _don(self):
        return aci(self.a.olcer.th - self.th0) if abs(aci(self.a.olcer.th - self.th0)) < 3.0 or self.is_ != "donus" else math.pi

    def _yer(self, p, yon, s):
        d = yol_bak(p, s, yon)
        return 1.5 if d is None else d - (0.32 if yon > 0 else 0.36)

    def _hamle_bitti(self, v, engel):
        """(bitti mi, engelden mi)"""
        o, p, w = self.a.olcer, self.a.p, abs(v)
        kay = 0.02 + w * 0.05 + w * w / (2 * p.pa.a["coast_mps2"])      # gaz kesilince gidilecek yol
        git, don = o.toplam - self.bas_yol, abs(aci(o.th - self.bas_th))
        self.kalan = max(0.0, self.boy - git)
        if self.aci is not None:                             # yay, uzunlukla değil açıyla biter: gerçek yarıçap planınkinden farklı olabilir
            k = abs(_kappa(self.s, None, self.g))
            self.kalan = max(0.0, (self.aci - don) / k)
            if don >= self.aci - kay * k:
                return True, False
            if self.is_ != "donus" and git > 1.35 * self.boy + 0.1:
                return True, True
        elif git >= self.boy - kay:
            return True, False
        if engel or self.is_ == "donus" and self._yer(p, self.yon, self.s) < kay:
            return True, True
        return False, False

    def sur(self, now, dt, v, engel):
        if self.dur_t is not None:                           # hareketler arasında dur, direksiyonu dururken çevir
            if abs(v) > 0.03:
                self.dur_t = now
            elif now - self.dur_t > 0.45 and now - self.bas_t > 0.3:
                self.dur_t, self.bas_yol, self.bas_th = None, self.a.olcer.toplam, self.a.olcer.th
            return 0.0, self.s
        bitti, takildi = self._hamle_bitti(v, engel)
        if not bitti:
            return min(self.HIZ, max(0.16, math.sqrt(0.5 * self.kalan))), self.s
        don = abs(aci(self.a.olcer.th - self.bas_th))
        if self.is_ == "donus":
            if takildi and don < math.radians(5):
                return self.kapat("Dönmek için yer yetmedi, aracı elle çek")
        elif takildi and (self.j < len(self.hamle) - 2 or self.aci is not None and self.aci - don > math.radians(14)):
            # Son hareketi ya da ondan önceki dönüşün son derecelerini asistanın kesmesi olağandır: araç yerindedir
            return self.kapat("Önde engel var, park bitmedi" if self.yon > 0 else "Arkada engel var, park bitmedi")
        if not self._sirada():
            if self.is_ == "donus":
                tam = abs(self._don()) > math.radians(165)
                return self.kapat("Yönünü çevirdi" if tam else "Dönüş bitmedi, yer dar", tamam=tam)
            for t in self.tarama:
                t.sifirla()
            return self.kapat("Yerine park etti", tamam=True)
        self.dur_t = now
        return 0.0, self.s

    def ozet(self, now, engel):
        o = {**super().ozet(now, engel), "is": self.is_, "hamle": self.j + 1 if self.acik else 0, "say": self.say if self.acik and self.is_ != "donus" else None}
        L = self.yerler()
        o["yer"] = [{"yan": t.yan, "boy": round(t.yer["u1"] - t.yer["u0"], 2), "derin": None if t.yer["derin"] is None else round(t.yer["derin"], 2)} for t in L]
        o["ariyor"] = now - self.izle_t < 3.0 and not self.acik
        return o
