# Üretilmiş dosya: yaris/sunucu/pist.py değişince python3 -B yaris/arac/pi_kopya.py. Elle düzenleme.
"""Gerçek pistin biçimi: orta çizgi, başlangıç, kapılar, güç kutuları. Biçimin belgesi: ../pist-bicimi.md.

Eksenler simülasyonla aynıdır: metre; x doğu (ileri), y kuzey (sol); yön radyan, saat yönünün tersine artar.
Pist kapalı bir halkadır. Orta çizgi `orta` noktalarından geçen yumuşak eğridir; başlangıç çizgisi ilk noktadadır (s = 0)
ve yarış yönü noktaların sırasıdır. Yalnız standart kütüphane: sunucuda da araçta da aynı dosya çalışır."""
import bisect
import math

SURUM = 1
ADIM = 0.2                               # m, istasyon aralığı
ARAC_EN, ARAC_BOY = 0.33, 0.58           # 1:8 Zifyr; uyarılar buna göre
EN = (0.8, 8.0)                          # pist genişliği sınırı
BOY = (8.0, 600.0)
SINIR_PAY = 1.0                          # pist kenarından bu kadar dışarısı "pist dışı"


KONI_DUZ_M, KONI_VIRAJ_M, KONI_VIRAJ_R_M = 2.0, 1.0, 4.0     # koni önerisi (T): sahada denenmedi

class Gecersiz(ValueError):
    """Biçime uymayan pist. Metni kullanıcıya gösterilir."""


def _sayi(x, alt, ust, ad):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or not alt <= x <= ust:
        raise Gecersiz(f"{ad}: {alt} ile {ust} arasında sayı olmalı")
    return float(x)


def _egri(p):
    """Kapalı Catmull-Rom: her nokta arasına 16 ara nokta."""
    n, out = len(p), []
    for i in range(n):
        a, b, c, d = p[i - 1], p[i], p[(i + 1) % n], p[(i + 2) % n]
        for j in range(16):
            t = j / 16
            out.append(tuple(0.5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t ** 3) for k in (0, 1)))
    return out


class Pist:
    def __init__(self, veri):
        if not isinstance(veri, dict) or veri.get("surum") != SURUM:
            raise Gecersiz(f"pist sürümü {SURUM} olmalı")
        orta = veri.get("orta")
        if not isinstance(orta, list) or not 4 <= len(orta) <= 200:
            raise Gecersiz("orta: 4 ile 200 arasında nokta olmalı")
        p = []
        for q in orta:
            if not isinstance(q, (list, tuple)) or len(q) != 2:
                raise Gecersiz("orta: her nokta [x, y] olmalı")
            p.append((_sayi(q[0], -2000, 2000, "x"), _sayi(q[1], -2000, 2000, "y")))
        if min(math.dist(p[i - 1], p[i]) for i in range(len(p))) < 0.3:
            raise Gecersiz("orta: iki nokta birbirine 30 cm'den yakın")
        self.ad = str(veri.get("ad") or "Pist")[:40]
        self.en = _sayi(veri.get("en_m", 2.4), *EN, "en_m")
        self.sinir = self.en / 2 + _sayi(veri.get("sinir_pay_m", SINIR_PAY), 0.2, 10, "sinir_pay_m")
        self.orta = p
        h = _egri(p)
        u = [0.0]
        for a, b in zip(h, h[1:] + h[:1]):
            u.append(u[-1] + math.dist(a, b))
        self.boy = u[-1]
        if not BOY[0] <= self.boy <= BOY[1]:
            raise Gecersiz(f"pist {self.boy:.0f} m: {BOY[0]:.0f} ile {BOY[1]:.0f} m arasında olmalı")
        n = max(16, round(self.boy / ADIM))
        self.adim = self.boy / n
        self.x, self.y = [], []
        h.append(h[0])
        j = 0
        for i in range(n):                                   # eşit aralıklı istasyonlar
            s = i * self.adim
            while u[j + 1] < s:
                j += 1
            f = (s - u[j]) / max(1e-9, u[j + 1] - u[j])
            self.x.append(h[j][0] + (h[j + 1][0] - h[j][0]) * f)
            self.y.append(h[j][1] + (h[j + 1][1] - h[j][1]) * f)
        self.n = n
        self.yon = [math.atan2(self.y[(i + 1) % n] - self.y[i - 1], self.x[(i + 1) % n] - self.x[i - 1]) for i in range(n)]
        self.egri = [((self.yon[(i + 1) % n] - self.yon[i - 1] + math.pi) % (2 * math.pi) - math.pi) / (2 * self.adim) for i in range(n)]
        k = veri.get("kapilar", [])
        if not isinstance(k, list) or len(k) > 30:
            raise Gecersiz("kapilar: en çok 30 kapı")
        self.kapilar = sorted(_sayi(s, 0, self.boy, "kapı") for s in k)
        for a, b in zip([0.0] + self.kapilar, self.kapilar + [self.boy]):
            if b - a < 2.0:
                raise Gecersiz("kapılar birbirine ve başlangıca en az 2 m uzak olmalı")
        self.kutular = []
        ku = veri.get("kutular", [])
        if not isinstance(ku, list) or len(ku) > 20:
            raise Gecersiz("kutular: en çok 20 güç kutusu")
        for q in ku:
            if not isinstance(q, dict):
                raise Gecersiz("kutular: her kutu {s, yan} olmalı")
            self.kutular.append((_sayi(q.get("s"), 0, self.boy, "kutu s"), _sayi(q.get("yan", 0), -self.en / 2, self.en / 2, "kutu yan")))
        self.cizgiler = [0.0] + self.kapilar                 # sırayla geçilecek çizgiler: başlangıç, sonra kapılar

    # ---- geometri ----
    def nokta(self, s, yan=0.0):
        """Pist boyunca s metre, orta çizgiden yan metre solda: (x, y, yön)."""
        s %= self.boy
        i = min(self.n - 1, int(s / self.adim))
        j, f = (i + 1) % self.n, s / self.adim - i
        yon = self.yon[i] + ((self.yon[j] - self.yon[i] + math.pi) % (2 * math.pi) - math.pi) * f
        return (self.x[i] + (self.x[j] - self.x[i]) * f - math.sin(yon) * yan, self.y[i] + (self.y[j] - self.y[i]) * f + math.cos(yon) * yan, yon)

    def yer(self, x, y, ipucu=None):
        """(x, y) → (s, yan). ipucu: son bilinen s; verilirse yalnız yakını aranır (kesişen pistte doğru kolu tutar)."""
        n = self.n
        u = lambda i: (self.x[i % n] - x) ** 2 + (self.y[i % n] - y) ** 2
        i = None
        if ipucu is not None:
            k = int(ipucu / self.adim)
            i = min(range(k - 8, k + 25), key=u) % n
            if u(i) > (self.sinir + 2) ** 2:
                i = None
        if i is None:
            i = min(range(n), key=u)
        if u(i + 1) < u(i - 1):                              # en yakın parça: i → i+1 ya da i−1 → i
            a, b = i, (i + 1) % n
        else:
            a, b = (i - 1) % n, i
        dx, dy = self.x[b] - self.x[a], self.y[b] - self.y[a]
        f = max(0.0, min(1.0, ((x - self.x[a]) * dx + (y - self.y[a]) * dy) / max(1e-9, dx * dx + dy * dy)))
        yan = ((x - self.x[a]) * -dy + (y - self.y[a]) * dx) / max(1e-9, math.hypot(dx, dy))
        return (a + f) * self.adim % self.boy, yan

    def fark(self, a, b):
        """a'dan b'ye pist boyunca işaretli en kısa yol (−boy/2 … boy/2]."""
        return (b - a + self.boy / 2) % self.boy - self.boy / 2

    def en_dar(self):
        """En küçük viraj yarıçapı (m) ve yeri."""
        i = max(range(self.n), key=lambda i: abs(self.egri[i]))
        return (1 / abs(self.egri[i]) if abs(self.egri[i]) > 1e-6 else math.inf), i * self.adim

    def izgara(self, adet):
        """Kalkış yerleri: çizginin gerisinde, iki sıra (pist darsa tek sıra). [(s, yan, x, y, yön)]"""
        iki = self.en >= 4 * ARAC_EN + 0.4
        out = []
        for i in range(adet):
            s = -(0.5 + (1.3 * (i // 2) + 0.65 * (i % 2) if iki else 1.3 * i))
            yan = (self.en / 4 if i % 2 == 0 else -self.en / 4) if iki else 0.0
            out.append((s, yan, *self.nokta(s, yan)))
        return out

    def uyarilar(self):
        """Yarışı engellemeyen ama bilinmesi gereken şeyler: [{kod, metin, s}]"""
        u = []
        r, s = self.en_dar()
        if r < 1.2:
            u.append({"kod": "dar_viraj", "s": round(s, 1), "metin": f"En dar viraj {r:.1f} m yarıçaplı. 1,2 m'nin altını araç tek hamlede dönemeyebilir."})
        if self.en < 3 * ARAC_EN:
            u.append({"kod": "dar_pist", "s": 0, "metin": f"Pist {self.en:.1f} m. İki araç yan yana geçemez; en az {3 * ARAC_EN:.1f} m öneririz."})
        if r < self.en / 2:
            u.append({"kod": "ic_kenar", "s": round(s, 1), "metin": "Viraj pist genişliğine göre çok keskin: iç kenar kendi üstüne katlanıyor."})
        if self._kesisir():
            u.append({"kod": "kesisme", "s": 0, "metin": "Pist kendi üstünden geçiyor. Kesişmede araçlar çarpışabilir."})
        if len(self.kapilar) < 2:
            u.append({"kod": "az_kapi", "s": 0, "metin": "İkiden az kapı var. Kestirmeden giden araç ayırt edilemez."})
        return u

    def _kesisir(self):
        n, k = self.n, max(1, int(1.0 / self.adim))
        p = [(self.x[i], self.y[i]) for i in range(0, n, k)]
        m = len(p)

        def kes(a, b, c, d):
            o = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
            return o(a, b, c) * o(a, b, d) < 0 and o(c, d, a) * o(c, d, b) < 0
        return any(kes(p[i], p[(i + 1) % m], p[j], p[(j + 1) % m]) for i in range(m) for j in range(i + 2, m) if (i, j) != (0, m - 1))

    def koni(self):
        """Pisti yerde göstermek için koni önerisi: iki kenara karşılıklı çiftler. Düzde KONI_DUZ_M, virajda (yarıçap KONI_VIRAJ_R_M altı) KONI_VIRAJ_M arayla.
        İlk çift başlangıç çizgisinin iki ucudur. Aralıklar tahminidir, sahada denenmedi."""
        yer, s = [0.0], 0.0
        while True:
            i = min(self.n - 1, int(s / self.adim))
            s += KONI_VIRAJ_M if abs(self.egri[i]) > 1 / KONI_VIRAJ_R_M else KONI_DUZ_M
            if s > self.boy - KONI_VIRAJ_M / 2:
                break
            yer.append(s)
        return {"duz_m": KONI_DUZ_M, "viraj_m": KONI_VIRAJ_M, "adet": 2 * len(yer),
                "nokta": [[round(v, 2) for v in self.nokta(s, y)[:2]] for s in yer for y in (self.en / 2, -self.en / 2)]}

    def ozet(self):
        k = self.koni()
        return {"boy_m": round(self.boy, 1), "en_m": self.en, "kapi": len(self.kapilar), "kutu": len(self.kutular), "en_dar_m": round(min(self.en_dar()[0], 999), 1), "uyari": self.uyarilar(),
                "koni": {"adet": k["adet"], "duz_m": k["duz_m"], "viraj_m": k["viraj_m"]}}

    def cizim(self, aralik=0.5):
        """Ekranda çizmek için seyrek orta çizgi ve çizgilerin uçları."""
        k = max(1, round(aralik / self.adim))
        uc = lambda s: [[round(v, 2) for v in self.nokta(s, y)[:2]] for y in (self.en / 2, -self.en / 2)]
        return {"orta": [[round(self.x[i], 2), round(self.y[i], 2)] for i in range(0, self.n, k)], "cizgi": [uc(s) for s in self.cizgiler],
                "kutu": [[round(v, 2) for v in self.nokta(s, y)[:2]] for s, y in self.kutular], "koni": self.koni()["nokta"]}


class Izleyici:
    """Aracın pistteki ilerleyişi: çizgi geçişleri, ters yön, pist dışı. Araçta çalışır; konumu kimin verdiğine bakmaz.

    besle(t, x, y) → olay listesi:
      {"ad": "gecis", "cizgi": 0…, "t": geçiş anı}      sıradaki çizgi geçildi (0: başlangıç)
      {"ad": "kacti", "cizgi": beklenen}                beklenen çizgi atlandı; geri dönüp geçmeden tur sayılmaz
      {"ad": "ters" | "dis", "evre": "basladi" | "bitti"}"""
    TERS_M, DUZ_M, EN_COK_ADIM = 3.0, 1.0, 3.0

    def __init__(self, pist, sira=0):
        self.p, self.sira = pist, sira
        self.s = self.yan = self.t = None
        self.yol = 0.0                                       # pist boyunca toplam yol (geri giden azaltır)
        self.geri = self.ileri = 0.0
        self.ters = self.dis = self.kacti = False
        self.esik = 0.0                                      # son sayılan geçişteki yol: bunun gerisindeki çizgiler yeniden geçilirse kaçırma sayılmaz

    def besle(self, t, x, y):
        p, out = self.p, []
        s, yan = p.yer(x, y, self.s)
        if self.s is None:
            self.s, self.yan, self.t = s, yan, t
            return out
        d = p.fark(self.s, s)
        if abs(d) > self.EN_COK_ADIM:                        # konum sıçradı (araç elle taşındı, kestirim düzeltildi): geçiş sayılmaz
            self.s, self.yan, self.t = s, yan, t
            return out
        self.yol += d
        if d > 0:
            self.ileri += d
            if self.ileri > self.DUZ_M:
                self.geri = 0.0
                if self.ters:
                    self.ters = False
                    out.append({"ad": "ters", "evre": "bitti"})
            icerde = abs(yan) <= p.sinir and abs(self.yan) <= p.sinir
            for k in range(len(p.cizgiler)):
                i = (self.sira + k) % len(p.cizgiler)
                u = (p.cizgiler[i] - self.s) % p.boy
                if not 0 < u <= d:
                    continue
                if not icerde:
                    break
                if k == 0:
                    out.append({"ad": "gecis", "cizgi": i, "t": self.t + (t - self.t) * u / d})
                    self.sira, self.kacti, self.esik = (i + 1) % len(p.cizgiler), False, self.yol - d + u
                elif not self.kacti and self.yol - d + u > self.esik + 0.5:      # geri gidip geçilmiş çizgiyi yeniden geçmek kaçırma değildir
                    self.kacti = True
                    out.append({"ad": "kacti", "cizgi": self.sira})
                break
        elif d < 0:
            self.geri -= d
            self.ileri = 0.0
            if self.geri > self.TERS_M and not self.ters:
                self.ters = True
                out.append({"ad": "ters", "evre": "basladi"})
        dis = abs(yan) > p.sinir
        if dis != self.dis:
            self.dis = dis
            out.append({"ad": "dis", "evre": "basladi" if dis else "bitti"})
        self.s, self.yan, self.t = s, yan, t
        return out


def hazir_pist(ad="oval", olcek=1.0):
    """Hazır biçimler: düz bir alana hemen kurulur."""
    o = olcek
    b = {
        "oval": [(0, 0), (6, 0), (11, 1.5), (12.5, 5), (11, 8.5), (6, 10), (0, 10), (-5, 8.5), (-6.5, 5), (-5, 1.5)],
        "fasulye": [(0, 0), (7, 0), (11, 2), (11.5, 6), (8, 8.5), (4, 7), (0, 8.5), (-4.5, 9.5), (-7.5, 6.5), (-6.5, 2)],
        "sekiz": [(0, 0), (5, 2), (9, 6), (13, 7.5), (16.5, 5), (16.5, 1), (13, -1.5), (9, 0), (5, 4), (0, 6), (-4, 7), (-7, 4.5), (-7, 1.5), (-4, -0.5)],
        "uzun": [(0, 0), (10, 0), (16, 1), (19, 5), (17, 9), (12, 9.5), (8, 7), (4, 8), (1, 12), (-4, 13), (-8, 10), (-8.5, 5), (-6, 1.5)],
    }[ad]
    v = {"surum": SURUM, "ad": {"oval": "Oval", "fasulye": "Fasulye", "sekiz": "Sekiz", "uzun": "Uzun parkur"}[ad], "en_m": 2.4, "orta": [[x * o, y * o] for x, y in b], "kapilar": [], "kutular": []}
    return kapi_yerlestir(v)


def kapi_yerlestir(veri, adet=None, kutu=3):
    """Kapıları ve güç kutularını kendisi yerleştirir: kapılar eşit aralıkla ama viraj çıkışlarına çekilerek, kutular düzlüklerde."""
    v = dict(veri, kapilar=[], kutular=[])
    p = Pist(v)
    adet = adet or max(2, min(8, round(p.boy / 12)))
    kapi = []
    for i in range(1, adet + 1):
        s0 = p.boy * i / (adet + 1)
        pencere = [s0 + d * p.adim for d in range(-int(2.5 / p.adim), int(2.5 / p.adim) + 1)]
        s = max(pencere, key=lambda s: abs(p.egri[int(s / p.adim) % p.n]) - 0.05 * abs(s - s0))     # yakındaki en keskin yer: orayı kesen kapıyı kaçırır
        kapi.append(round(min(p.boy - 2.0, max(2.0, s)), 1))
    v["kapilar"] = sorted(set(kapi))
    duz = sorted(range(p.n), key=lambda i: max(abs(p.egri[(i + k) % p.n]) for k in range(-5, 6)))
    kutular = []
    for i in duz:
        s = i * p.adim
        if 3 < s < p.boy - 3 and all(abs(p.fark(s, q)) > p.boy / (kutu + 1) * 0.6 for q in kutular):
            kutular.append(round(s, 1))
        if len(kutular) == kutu:
            break
    v["kutular"] = [{"s": s, "yan": 0.0} for s in sorted(kutular)]
    try:
        Pist(v)
    except Gecersiz:
        v["kapilar"] = [round(p.boy * i / (adet + 1), 1) for i in range(1, adet + 1)]
    return v
