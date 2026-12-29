# -*- coding: utf-8 -*-
"""Engelden kaçan gezinti (../kendi-surus.md): araç boş yerde yavaşça dolaşır, en açık görünen yöne döner. Sıkışınca durur, kısa bir geri
çıkar ve başka yöne döner; dar yerde birkaç ileri-geri hamleyi baştan hesaplar (dar_yol.py). Arkayı gören sensörler (park ve düşme) ölçmüyorsa geri çıkmaz, durup nedenini söyler.

Yön, park sensörlerinin gördüğü yerlerden seçilir; ince sandalye ayağı ve kumaş ultrasonikte görünmeyebilir. Dört gezinti biçimi (BICIM)
yalnız yönü ve yavaşlığı değiştirir: hız sınırı, otomatik fren ve kenar koruması hepsinde aynıdır."""
import math

import dar_yol
from kip_ortak import EN_AZ_GAZ, Kip, aci, kis, yol_bak

YONLER = (0.0, -0.35, 0.35, -0.7, 0.7, -1.0, 1.0)
GORUR_M = 1.5
SIKISTI_M = 0.42                                             # asistan 25 cm'de keser; ondan önce söyleyip dur
DON_M, DUZ_M = 1.30, 1.42                                    # önü bundan yakınsa dönmeye başlar, bundan açık olunca düzelir
YAN_M = 0.10
ELLE = ". Aracı elle açık yöne çevir"
DONER_M = 1.2                                                # geçitte bundan kısa dönebilecekse (≈ 90°) hiç başlamaz
UNUT_M, HUCRE_M = 4.0, 0.08                                  # görülen yüzeyler bu kadar yol gidene dek akılda kalır
KACIS_M, PAY_M, ADIM_M = 2.2, 0.27, 0.15                     # dönüşün açık olması istenen boyu (≈ 170°), gövdeyle yüzey arası, deneme adımı

GERI_M, GERI_EN_AZ, GERI_PAY = 0.8, 0.12, 0.30               # bir geri çıkışın boyu; asistanın 25 cm'si ve gaz kesilince gidilen yol
GERI_YAN, GERI_SAY, ILERLE_M = 0.09, 6, 1.2                  # geri dönerken burnun ve kuyruğun yüzeye payı; bu kadar yol gitmeden en çok bu kadar geri çıkış
UC_M = 0.12                                                  # hamlede burnun ya da kuyruğun duyduğu en yakın yankıya en az
PLAN_SAY, ARA_N = 6, 6                                       # ILERLE_M gitmeden en çok bu kadar hamle dizisi; aramada bir çevrimde denenen duruş
GERI_YON = (0.0, -0.5, 0.5, -1.0, 1.0)
ALAN_M = 0.5                                                 # Kaşif: gezilen yerin karesi
# ad, panelde gösterilen cümle, en yüksek hız (m/sn; HIZ'ı geçemez), önü bundan yakınsa döner (m), direksiyonun dönme hızı
BICIM = {"kasif": ("Kaşif", "Gitmediği yere öncelik verir, odanın her yanına uğramaya çalışır.", 0.35, DON_M, 4.0),
         "sakin": ("Sakin", "En yavaş gezer; erken ve yumuşak döner.", 0.22, 1.40, 2.0),
         "devriye": ("Devriye", "Duvarı bir yanına alıp odanın çevresini dolaşır ve turları sayar.", 0.35, 1.15, 4.0),
         "oyuncu": ("Oyuncu", "Açık yerde kıvrılarak gider, ışıkları oynatır; ötekilerden hızlı değildir.", 0.35, DON_M, 4.0)}


class Gezinti(Kip):
    kaynak, ad = "gezinti", "Gezinti"
    HIZ = 0.35

    def __init__(self, cfg, dizi):
        super().__init__(cfg, dizi)
        self.bicim, self.harita, self.geri_say, self.geri = "kasif", {}, 0, None
        self.plan = None
        self.alan, self.duvar, self.donme, self.yeni_t, self.faz = {}, 1, 0.0, 0.0, 0.0
        self.geri_yan, self.ara = 0, None
        self.denenen, self.geri_th = {}, None                # (direksiyon, yan): kaç kez denendi; son geri çıkışın yönü

    @property
    def b(self):
        return BICIM[self.bicim]

    def geri_neden(self, p):
        """Kendiliğinden geri neden çıkamaz (geri_iz.py'nin koşulları): arkayı ve arkadaki zemini gören sensör şart. Yoksa None."""
        if u := p.sonar.unknown("rear"):
            return "arka park sensörü ölçmüyor: " + ", ".join(u) if not p.sonar.kapali else "takılı kit arka park sensörlerini kapatıyor"
        if not p.dusme.acik:
            return "arka düşme sensörü takılı değil"
        if p.dusme.durum[-1] == "yok":
            return "arka düşme sensörü ölçmüyor"
        if p.dusme.kesik[-1]:
            return "arkada zemin yok"
        if p.yardim.bozuk:
            return "jiroskop ölçmüyor"
        if self.geri_tavan(p) < EN_AZ_GAZ:
            return "kenarda durabilecek hız, motorun en düşük gazından az"
        return None

    def ac(self, now):
        super().ac(now)
        self.geri, self.ara, self.geri_say, self.geri_yan, self.geri_yer, self.en_az_aci, self.faz = None, None, 0, 0, None, 0.0, 0.0
        self.alan, self.donme, self._th = {}, 0.0, self.a.olcer.th
        self.denenen, self.geri_th = {}, None
        sol, sag = self.a.p.clearance("left"), self.a.p.clearance("right")
        self.duvar = -1 if (9 if sol is None else sol) < (9 if sag is None else sag) else 1      # Devriye: yakın duvar hep o yanda
        self.s, self.sec_t, self.yer, self.yan, self.yol0 = 0.0, -1e9, None, 0, self.a.olcer.toplam
        self.bekle, self.yeni_t, self.th0 = None, self.yol0, 0.0
        self.dar, self.arama, self.plan, self.kor, self.plan_say, self.bakis = dar_yol.Harita(), None, None, [], 0, 0
        self.harita = {}                                     # hücre: (x, y, görüldüğündeki yol), Olcer'in çerçevesinde

    def bak(self, p):
        """Her yönde görünen açık yol: {direksiyon: m}. Yasak bölgeye giren yön oraya kadar açık sayılır, yanı dolu yön yazılmaz."""
        yan = {-1: p.clearance("left"), 1: p.clearance("right")}
        o = {}
        for s in YONLER:
            y = yan[1 if s > 0 else -1] if s else None
            if y is not None and y < YAN_M:                  # dönerken arka teker içeri taşar
                continue
            d = yol_bak(p, s, 1)
            o[s] = min(GORUR_M if d is None else d, self.a.yasak_yol(s, 1, GORUR_M))
        return o

    def engel(self, now, p):
        if max(self.bak(p).values(), default=0.0) >= SIKISTI_M + 0.1:
            return None
        # Geri çıkabiliyorsa basılır: hamleler araç dururken aranır (_ara), yol yoksa kıpırdamadan nedenini söyler
        return "Önü kapalı, aracı açık yöne çevir" if self.geri_neden(p) else None

    @staticmethod
    def _on(p):
        """Burnun önündeki yüzey (m), yolu kesmese de: eğik duvar koridorun dışında yankı verir, düz gidiş "açık" görünür. Yandaki duvarı
        önce o yana bakan sensör görür; orta sensör ondan yakın görüyorsa yüzey öndedir."""
        F, en = sorted((u for u in p.sonar.units.values() if u["g"] == "front"), key=lambda u: abs(u["a"])), GORUR_M
        for u in F[:2]:
            dis = min((w["d"] for w in F[2:] if w["r"] * u["r"] > 0 and w["st"] == "ok"), default=9.0)
            if u["st"] == "near" or u["st"] == "ok" and u["d"] <= dis + 0.05:
                en = min(en, u["d"] or 0.0)
        return en

    # ---- görülen yüzeylerin hafızası: yalnız dönülecek yanı ve anı seçer; hız ve durma hep o anki sensörlerdendir ----
    def _gor(self, p):
        o, U = self.a.olcer, list(p.sonar.units.values())
        L = [(q["x"], q["y"]) for q in p.pa.locate(U, 1)] + [(-q["x"], q["y"]) for q in p.pa.locate(U, -1)]
        for u in U:
            if u["g"] in ("left", "right") and u["st"] == "ok" and u["d"] < GORUR_M:
                x, y, a = p.pa._frame(u, 1)
                L.append((x + u["d"] * math.cos(math.radians(a)), y + u["d"] * math.sin(math.radians(a))))
        c, s = math.cos(o.th), math.sin(o.th)
        for f, r in L:
            x, y = o.x + f * c - r * s, o.y + f * s + r * c
            self.harita[round(x / HUCRE_M), round(y / HUCRE_M)] = x, y, o.toplam
        # Yanlış yankı kalmasın: gövdenin üstünden geçtiği ve sensörün şu an ötesini gördüğü yer boştur
        B = [(*p.pa._frame(u, 1), (GORUR_M if u["st"] == "clear" else u["d"]) - 0.25) for u in U if u["st"] in ("ok", "clear")]
        yeni = {}
        for k, v in self.harita.items():
            if o.toplam - v[2] >= UNUT_M:
                continue
            f, r = (v[0] - o.x) * c + (v[1] - o.y) * s, -(v[0] - o.x) * s + (v[1] - o.y) * c
            if self._deger(0.0, 0.0, 0.0, f, r) <= 0.0:
                continue
            if any(math.hypot(f - x, r - y) < d and abs(aci(math.atan2(r - y, f - x) - math.radians(a))) < 0.14 for x, y, a, d in B):
                continue
            yeni[k] = v
        self.harita = yeni

    def _yakin(self):
        """Hafızadaki yüzeyler aracın çerçevesinde: (ileri, sağ)."""
        o = self.a.olcer
        c, s = math.cos(o.th), math.sin(o.th)
        L = [((x - o.x) * c + (y - o.y) * s, -(x - o.x) * s + (y - o.y) * c) for x, y, _ in self.harita.values()]
        return [q for q in L if abs(q[0]) < 2.6 and abs(q[1]) < 2.6]

    def _dene(self, L, duz, yan):
        """Önce duz m düz, sonra yan'a tam dönüş: hafızadaki yüzeylere PAY_M yaklaşmadan gidilen dönüş boyu (m, en çok KACIS_M)."""
        g, x, y, a, yol = self.g, 0.0, 0.0, 0.0, 0.0
        k = math.tan(self.maks) / self.L * yan
        while yol < duz + KACIS_M:
            da = ADIM_M * k if yol >= duz else 0.0
            x, y, a, yol = x + ADIM_M * math.cos(a + da / 2), y + ADIM_M * math.sin(a + da / 2), a + da, yol + ADIM_M
            c, s = math.cos(a), math.sin(a)
            for f, r in L:
                F, R = (f - x) * c + (r - y) * s, abs(-(f - x) * s + (r - y) * c)
                if 0.0 < F < g["front_m"] + PAY_M and R < g["body_half_m"] + PAY_M and math.hypot(max(F - g["front_m"], 0.0), max(R - g["body_half_m"], 0.0)) < PAY_M:
                    return max(0.0, yol - ADIM_M - duz)
        return KACIS_M

    def _acik(self, p, o, yan):
        """O yanın açıklığı: dönüş yolları ile o yana bakan sensörler."""
        L = [min(GORUR_M, u["d"]) if u["st"] == "ok" else 0.0 if u["st"] == "near" else GORUR_M for u in p.sonar.units.values() if u["r"] * yan > 0 and u["g"] != "rear"]
        return sum(d for s, d in o.items() if s * yan > 0) / 3 + sum(L) / max(1, len(L)) + 0.5 * min(L, default=0.0)

    def _sec(self, p):
        """Açık yerde düz gider. Önü kapanınca açık yana erken ve tam döner: dönüş yarıçapı 74 cm, sensör 1,5 m görür."""
        o = self.bak(p)
        self._gor(p)
        on = min(o[0.0], self._on(p))
        if self.yan and on >= DUZ_M and o.get(0.35 * self.yan, GORUR_M) > 1.0 and abs(aci(self.a.olcer.th - self.th0)) >= self.en_az_aci:
            self.yan = 0
        if not self.yan:
            L = self._yakin()
            simdi, sonra = ({y: self._dene(L, duz, y) for y in (-1, 1)} for duz in (0.0, 0.3))
            if max(simdi.values()) < DONER_M and self._gecit(p):
                return o[0.0], self._ortala(p)               # geçitte yarım dönüp takılma: köşeyi görene dek düz git, sonra hamleleri hesapla (dar_yol.py)
            if on < self.b[3] or max(sonra.values()) < min(KACIS_M, max(simdi.values())):       # biraz daha düz giderse dönecek yer kalmayacak
                n = {y: 2 * simdi[y] + self._acik(p, o, y) + self._ek(y) for y in (-1, 1)}
                y = self._bekle(on)                          # dar yerde köşeyi geçmeden dönülmez
                if y is None:
                    self._don(1 if n[1] >= n[-1] else -1)
                elif y:
                    self._don(y)
            elif self.bicim == "kasif" and (y := self._yeni_yan(p, o, simdi)):
                self._don(y, math.radians(50))
        if self.yan:
            L = [(d, abs(s), s) for s, d in o.items() if s * self.yan > 0]
            tam = [x for x in L if x[1] == 1.0]
            en = tam[0] if tam and (on < 1.05 or tam[0][0] >= max(L)[0] - 0.1) else max(L, default=(0.0, 0, 0.0))
            obur = max(((d, abs(s), s) for s, d in o.items() if s * self.yan < 0), default=(0.0, 0, 0.0))
            if en[0] < 0.55 and obur[0] > en[0] + 0.35 and abs(aci(self.a.olcer.th - self.th0)) < 0.3:      # daha dönmemişken bu yan kapandı
                self.yan, en = -self.yan, obur
            return en[0], en[2]
        sol, sag = p.clearance("left"), p.clearance("right")
        kay = sum(0.25 * w for w, c in ((1, sol), (-1, sag)) if c is not None and c < 0.25)      # duvara sürtünerek gitme
        return o[0.0], kay if kay else self._gidis(p, o, on)

    def _gecit(self, p):
        """İki yanında da duvar olan dar geçitte mi ve geri çıkabiliyor mu?"""
        L = [min((u["d"] for u in p.sonar.units.values() if u["g"] == g and u["st"] == "ok"), default=9.0) for g in ("left", "right")]
        return min(L) < 0.5 and sum(L) < 0.95 and self.geri_neden(p) is None

    def _ortala(self, p):
        """Geçidin ortasına ve duvarlara koşut."""
        U = {u["id"]: u["d"] for u in p.sonar.units.values() if u["st"] == "ok" and u["g"] in ("left", "right")}
        if len(U) < 4:
            return 0.0
        egik = (U["SFR"] - U["SRR"] - U["SFL"] + U["SRL"]) / 2      # + : sola dönük
        return kis(0.8 * (U["SFR"] + U["SRR"] - U["SFL"] - U["SRL"]) / 2 + 2.0 * egik, -0.5, 0.5)

    def _bekle(self, on):
        """Şimdi dönmek mi, biraz daha düz gidip dönmek mi? 0: düz git; ±1: şimdi o yana dön; None: fark etmez."""
        L, en = self._seyrek(), []
        for i in range(int(max(0.0, min(1.2, on - 0.4)) / 0.15) + 1):
            for y in (-1, 1):
                en.append((min(1.5, self._donus(L, 0.15 * i, 0.0, 0.0, y)), -i, y))
        a, i, y = max(en)
        if a > 0.6 and i < 0 and a > max(x[0] for x in en if x[1] == 0) + 0.25:
            return 0
        return y if a > 0.6 and i == 0 and min(x[0] for x in en if x[1] == 0) < a - 0.25 else None

    def _don(self, yan, en_az=0.0):
        self.yan, self.th0, self.en_az_aci = yan, self.a.olcer.th, en_az

    # ---- biçimlerin farkı: yalnız yan ve direksiyon seçerler ----
    def _ek(self, yan):
        """Dönüş yanı seçilirken eklenen tercih; dönecek yeri olmayan yanı öne geçirecek kadar büyük değildir."""
        if self.bicim == "kasif":
            return 0.8 * (self._yenilik(yan) - self._yenilik(-yan))
        return 1.0 if self.bicim == "devriye" and yan == -self.duvar else 0.0

    def _yenilik(self, yan):
        """yan'a dönerse önüne gelecek alanın ne kadarı gezilmedi (0…1)."""
        o, n = self.a.olcer, []
        for a in (60, 90, 120):
            for r in (1.0, 1.5, 2.0):
                t = o.th + yan * math.radians(a)
                n.append(self.alan.get((round((o.x + r * math.cos(t)) / ALAN_M), round((o.y + r * math.sin(t)) / ALAN_M)), 0) == 0)
        return sum(n) / len(n)

    def _yeni_yan(self, p, o, simdi):
        """Kaşif: önü gezilmiş, yanı gezilmemiş ve açıksa oraya döner."""
        q = self.a.olcer
        on = [self.alan.get((round((q.x + r * math.cos(q.th)) / ALAN_M), round((q.y + r * math.sin(q.th)) / ALAN_M)), 0) for r in (0.8, 1.2, 1.6)]
        if min(on) == 0 or q.toplam - self.yeni_t < 2.0:
            return 0
        L = [(self._yenilik(y), y) for y in (-1, 1) if simdi[y] >= KACIS_M and o.get(1.0 * y, 0.0) >= 1.3]
        if not L or max(L)[0] < 0.6:
            return 0
        self.yeni_t = q.toplam
        return max(L)[1]

    def _gidis(self, p, o, on):
        """Önü açıkken direksiyon."""
        if self.bicim == "oyuncu" and on >= DUZ_M:
            s = 0.45 * math.sin(self.faz)
            return s if o.get(0.35 if s > 0 else -0.35, 0.0) > 1.2 else 0.0
        if self.bicim == "devriye":
            L = sorted((u["f"], u["d"]) for u in p.sonar.units.values() if u["g"] == ("right" if self.duvar > 0 else "left") and u["st"] == "ok" and u["d"] < 1.2)
            if not L:                                        # duvar bitti ya da uzak: o yana hafifçe açıl
                return 0.35 * self.duvar if o.get(0.35 * self.duvar, 0.0) > 1.2 else 0.0
            yaklasma = (L[0][1] - L[-1][1]) / max(0.05, L[-1][0] - L[0][0]) if len(L) > 1 else 0.0      # + : duvara dönük
            return self.duvar * kis(1.2 * (min(d for _, d in L) - 0.45) - 0.8 * kis(yaklasma, -0.6, 0.6), -0.6, 0.5)
        return 0.0

    # ---- kısa geri çıkma ----
    def _geri_aday(self, p, L, s):
        """Direksiyon s ile geri çıkışların en iyisi: (puan, s, boy, sonra dönülecek yan) ya da None. L: seyreltilmiş yüzeyler."""
        d, en = yol_bak(p, s, -1), None
        boy = min(GERI_M, (GORUR_M if d is None else d) - GERI_PAY, self.a.yasak_yol(s, -1, GORUR_M) - 0.15)
        k, x, y, a, yol, sonra = math.tan(s * self.maks) / self.L, 0.0, 0.0, 0.0, 0.0, GERI_EN_AZ
        D = [self._deger(0.0, 0.0, 0.0, *q) for q in L]
        while yol + 0.05 <= boy:
            x, y, a, yol = x - 0.05 * math.cos(a), y - 0.05 * math.sin(a), a - 0.05 * k, yol + 0.05
            Y = [self._deger(x, y, a, *q) for q in L]
            if any(v < min(GERI_YAN, e - 0.002) for v, e in zip(Y, D)):
                break                                        # zaten yakın olan yüzeyden uzaklaşmak serbest
            D = Y
            if yol >= sonra:                                 # burada durup dönse ne kadar dönebilir?
                sonra = yol + 0.15
                for yan in (-1, 1):
                    don = self._donus(L, x, y, a, yan)
                    # Geri giderken kazanılan açı da dönüşe sayılır; kısa çıkış yeğdir
                    puan = don + (-a * yan) - 0.4 * yol + 0.15 * self._ek(yan) + (0.4 if yan == self.geri_yan else 0.0) - 0.8 * self.denenen.get((s, yan), 0)
                    if don > 0.25 and (en is None or puan > en[0]):
                        en = puan, s, yol, yan
        return en

    def _donus(self, L, x, y, a, yan):
        """(x, y, a)'dan yan'a tam direksiyonla ileri: otomatik fren kesmeden dönülen açı (rad, en çok ≈ 110°)."""
        k, a0 = math.tan(self.maks) / self.L * yan, a
        g = self.g
        while abs(a - a0) < 1.9:
            da = 0.1 * k
            x, y, a = x + 0.1 * math.cos(a + da / 2), y + 0.1 * math.sin(a + da / 2), a + da
            c, s = math.cos(a), math.sin(a)
            for f, r in L:
                F, R = (f - x) * c + (r - y) * s, abs(-(f - x) * s + (r - y) * c)
                if 0.0 < F < g["front_m"] + 0.33 and R < g["body_half_m"] + 0.06:
                    return abs(a - a0) - 0.1 * abs(k)
        return abs(a - a0)

    def _seyrek(self):
        """Hafızadaki yakın yüzeyler, 12 cm'lik karede bir: hesap araçta çevrimi aksatmasın."""
        return list({(round(f / 0.12), round(r / 0.12)): (f, r) for f, r in self._yakin() if abs(f) < 2.0 and abs(r) < 1.8}.values())

    def _deger(self, x, y, a, f, r):
        """(x, y, a)'daki gövdenin (f, r) noktasına uzaklığı."""
        g, c, s = self.g, math.cos(a), math.sin(a)
        F, R = (f - x) * c + (r - y) * s, abs(-(f - x) * s + (r - y) * c)
        return math.hypot(max(F - g["front_m"], -g["rear_m"] - F, 0.0), max(R - g["body_half_m"], 0.0))

    def _sikisti(self, now, yazi):
        """Aracı durdurur ve geri çıkış aramaya başlar ya da nedenini söyleyip kapatır."""
        p, o = self.a.p, self.a.olcer
        if self.geri_yer is not None and o.toplam - self.geri_yer > ILERLE_M:
            self.geri_say = self.geri_yan = 0
            self.denenen, self.geri_th, self.plan_say, self.kor = {}, None, 0, []
        self.arama = None
        self.ara = [now, list(GERI_YON), None, yazi]
        self._hiz_sifirla()
        return 0.0, self.s

    def _ara(self, now, v):
        """Araç dururken her çevrimde bir direksiyon dener. self.ara: [hareketsizlik başı, denenecekler, en iyi, neden]"""
        A, p = self.ara, self.a.p
        if abs(v) > 0.03:
            A[0] = now
        if now - A[0] < 0.2:
            return 0.0, self.s
        n = self.geri_neden(p)
        geri = not n and self.geri_say < GERI_SAY
        if self.arama is None or self.arama.bitti and not self.arama.yol and self.plan_say < PLAN_SAY and self.bakis < len(dar_yol.BAKIS) - 1:
            o = self.a.olcer                                 # önce: ileri-geri hamlelerle açık yola çıkılabiliyor mu?
            self.bakis = 0 if self.arama is None else self.bakis + 1
            self.arama = dar_yol.Arama(p.pa, list(p.sonar.units.values()), self.g, self.maks, self.dar.dolu(o, self.bakis), self.dar.iz, (o.x, o.y, o.th), geri, self.kor)
            self.arama.bitti = self.plan_say >= PLAN_SAY
        if not self.arama.bitti:
            self.arama.adim(ARA_N)
            return 0.0, self.s
        if self.arama.yol:
            self.plan, self.ara, self.plan_say = [[*q, now, None] for q in self.arama.yol], None, self.plan_say + 1
            if self.geri_yer is None:
                self.geri_yer = self.a.olcer.toplam
            self.yon = self.plan[0][0]
            self._hiz_sifirla()
            return 0.0, self.plan[0][1]
        if not geri:
            self.kapat(A[3] + (f". Geri çıkamadı: {n}" if n else ", geri çıkmak yetmedi" + ELLE))
            return None
        if A[1]:
            if len(A[1]) == len(GERI_YON):
                self._gor(p)
                self.yakin_ = self._seyrek()
            A[2] = max((x for x in (A[2], self._geri_aday(p, self.yakin_, A[1].pop())) if x), default=None)
            return 0.0, self.s
        self.ara = None
        if A[2] is None:
            self.kapat(A[3] + ", arkada da yer yok" + ELLE)
            return None
        _, s, boy, yan = A[2]
        th = self.a.olcer.th
        if self.geri_th is None or yan * aci(th - self.geri_th) < 0.25:      # aynı hareket az önce açı kazandırmadı: başkasını yeğle
            self.denenen[s, yan] = self.denenen.get((s, yan), 0) + 1
        self.geri_th = th
        self.geri, self.geri_say, self.geri_yan, self.yon = [s, boy, yan, now, None], self.geri_say + 1, yan, -1
        self._hiz_sifirla()
        return 0.0, s

    def _geri_sur(self, now, v, engel):
        """self.geri: [direksiyon, boy, sonraki yan, durduğu an | None, başladığı yol]"""
        G, o, p = self.geri, self.a.olcer, self.a.p
        if n := self.geri_neden(p):
            self.kapat(f"Geri çıkarken durdu: {n}")
            return None
        if G[3] is not None:                                 # yön değişmeden önce dur, direksiyonu dururken çevir
            if abs(v) > 0.03:
                G[3] = now
            elif now - G[3] > 0.45:
                G[3], G[4] = None, o.toplam
            return 0.0, G[0]
        self._gor(p)
        kay = 0.02 + abs(v) * 0.05 + v * v / (2 * p.pa.a["coast_mps2"])
        if engel or self.takili > 1.0 and p.pa.stage == "slow" or o.toplam - G[4] >= G[1] - kay or self._yan_dar(p):
            if o.toplam - G[4] < 0.05:
                self.kapat("Sıkıştı, arkada da engel var" + ELLE)
                return None
            self.geri, self.yon, self.geri_yer, self.bekle = None, 1, o.toplam, now
            self._hiz_sifirla()
            self._don(G[2])
            self.s = float(G[2])
            return 0.0, self.s
        return 0.25, G[0]

    def _plan_sur(self, now, v, engel):
        """Hesaplanan hamleler sırayla, her birinden önce durup direksiyonu çevirerek. self.plan: [[yön, direksiyon, boy, durduğu an | None, başladığı yol], …]"""
        A, o, p = self.plan[0], self.a.olcer, self.a.p
        yon, s, boy = A[:3]
        if yon < 0 and (n := self.geri_neden(p)):
            self.kapat(f"Geri çıkarken durdu: {n}")
            return None
        if A[3] is not None:
            if abs(v) > 0.03:
                A[3] = now
            elif now - A[3] > 0.45:
                A[3], A[4] = None, o.toplam
                if yon < 0 and not A[5:]:                    # aynı geri çıkışın direksiyonu değişen parçaları birdir; toplamı en çok GERI_M
                    self.geri_say += 1
                if self.a.yasak_yol(s, yon, GORUR_M) < boy + 0.15:
                    return self._hamle_olmadi(now, yon, s)
            return 0.0, s
        c = p.clearance("front" if yon > 0 else "rear")      # fren ince yuvarlak cismi yolun dışında sanabilir: burnun köşesine de bak
        if engel or c is not None and c < UC_M or self.takili > 1.0 and p.pa.stage == "slow" or self._yan_dar(p):
            return self._hamle_olmadi(now, yon, s)
        kay = 0.01 + abs(v) * 0.05 + v * v / (2 * p.pa.a["coast_mps2"])
        if o.toplam - A[4] >= boy - kay:
            self.plan.pop(0)
            self._hiz_sifirla()
            if yon < 0:
                self.geri_yer = o.toplam
            if self.plan:
                self.plan[0][3], self.yon = now, self.plan[0][0]
                if yon == self.yon:
                    self.plan[0].append(True)
                return 0.0, self.plan[0][1]
            self.plan, self.yon, self.yan, self.bekle, self.s, self.sec_t = None, 1, 0, now, 0.0, -1e9
            return 0.0, 0.0
        return 0.20, s

    def _hamle_olmadi(self, now, yon, s):
        """Fren haritanın bilmediği bir şey gördü: bu hamle buradan bir daha denenmez, kalanı yeniden hesaplanır."""
        o = self.a.olcer
        self.kor.append((o.x, o.y, o.th, yon, s))
        self.plan, self.yon = None, 1
        if yon < 0 or self.geri_yer is None:
            self.geri_yer = o.toplam
        return self._sikisti(now, "Sıkıştı, dönecek yer yetmedi")

    def _yan_dar(self, p):
        return any((c := p.clearance(y)) is not None and c < 0.04 for y in ("left", "right"))

    def sur(self, now, dt, v, engel):
        p, o = self.a.p, self.a.olcer
        engel = engel and p.sonar.direction == self.yon      # yön değişirken fren hâlâ öbür yönün engelini söyler
        self.donme += aci(o.th - self._th)
        self._th = o.th
        self.faz += abs(v) * dt * 2 * math.pi / 1.6          # Oyuncu: 1,6 m'de bir kıvrım
        k = round(o.x / ALAN_M), round(o.y / ALAN_M)
        self.alan[k] = self.alan.get(k, 0) + dt
        self.dar.ekle(o, list(p.sonar.units.values()))
        if self.ara:
            return self._ara(now, v)
        if self.plan:
            return self._plan_sur(now, v, engel)
        if self.geri:
            return self._geri_sur(now, v, engel)
        if self.bekle is not None:                           # geri çıkış bitti: araç dursun, direksiyon dönsün
            if v < -0.03:
                self.bekle = now
            if now - self.bekle < 0.45:
                return 0.0, self.s
            self.bekle = None
        if engel:
            return self._sikisti(now, "Sıkıştı: önde engel var")
        if now - self.sec_t >= 0.1:                          # sensörler saniyede ≈ 27 kez ölçer
            self.sec_t = now
            self.yer, self.hedef_s = self._sec(p)
            if self.yer < SIKISTI_M:
                return self._sikisti(now, "Sıkıştı, açık yön görünmüyor")
        q = self.b[4] * dt
        self.s += kis(self.hedef_s - self.s, -q, q)
        return kis(0.5 * (self.yer - 0.2), 0.18, min(self.HIZ, self.b[2])), self.s

    def sec(self, bicim):
        """Dönüş: neden değişmedi ya da None. Sürerken de değişir."""
        if not isinstance(bicim, str) or bicim not in BICIM:
            return "Böyle bir gezinti yok"
        self.bicim = bicim
        return None

    def ozet(self, now, engel):
        n = self.geri_neden(self.a.p)
        return {**super().ozet(now, engel), "yol": round(self.a.olcer.toplam - self.yol0, 1) if self.acik else None,
                "bicim": self.bicim, "geri": bool(self.geri or self.ara or self.plan), "geriNeden": n,
                "bicimler": [[k, v[0], v[1]] for k, v in BICIM.items()] if self.a.bakiyor(now, "gezinti") else None,
                "tur": int(abs(self.donme) / (2 * math.pi)) if self.acik and self.bicim == "devriye" else None}
