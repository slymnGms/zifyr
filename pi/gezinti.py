# -*- coding: utf-8 -*-
"""Engelden kaçan gezinti (../kendi-surus.md): araç boş yerde yavaşça dolaşır, en açık görünen yöne döner, sıkışınca durup söyler.

Yalnız ileri gider. Yön, ön park sensörlerinin gördüğü yerlerden seçilir; ince sandalye ayağı ve kumaş ultrasonikte görünmeyebilir."""
import math

from kip_ortak import Kip, aci, kis, yol_bak

YONLER = (0.0, -0.35, 0.35, -0.7, 0.7, -1.0, 1.0)
GORUR_M = 1.5
SIKISTI_M = 0.42                                             # asistan 25 cm'de keser; ondan önce söyleyip dur
DON_M, DUZ_M = 1.30, 1.42                                    # önü bundan yakınsa dönmeye başlar, bundan açık olunca düzelir
YAN_M = 0.10
UNUT_M, HUCRE_M = 4.0, 0.08                                  # görülen yüzeyler bu kadar yol gidene dek akılda kalır
KACIS_M, PAY_M, ADIM_M = 2.2, 0.27, 0.15                     # dönüşün açık olması istenen boyu (≈ 170°), gövdeyle yüzey arası, deneme adımı


class Gezinti(Kip):
    kaynak, ad = "gezinti", "Gezinti"
    HIZ = 0.35

    def ac(self, now):
        super().ac(now)
        self.s, self.sec_t, self.yer, self.yan, self.yol0 = 0.0, -1e9, None, 0, self.a.olcer.toplam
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
        return None if max(self.bak(p).values()) >= SIKISTI_M + 0.1 else "Önü kapalı, aracı açık yöne çevir"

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
        L = [(q["x"], q["y"]) for q in p.pa.locate(U, 1)]
        for u in U:
            if u["g"] in ("left", "right") and u["st"] == "ok" and u["d"] < GORUR_M:
                x, y, a = p.pa._frame(u, 1)
                L.append((x + u["d"] * math.cos(math.radians(a)), y + u["d"] * math.sin(math.radians(a))))
        c, s = math.cos(o.th), math.sin(o.th)
        for f, r in L:
            x, y = o.x + f * c - r * s, o.y + f * s + r * c
            self.harita[round(x / HUCRE_M), round(y / HUCRE_M)] = x, y, o.toplam
        self.harita = {k: v for k, v in self.harita.items() if o.toplam - v[2] < UNUT_M}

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
        if self.yan and on >= DUZ_M and o.get(0.35 * self.yan, GORUR_M) > 1.0:
            self.yan = 0
        if not self.yan:
            L = self._yakin()
            simdi, sonra = ({y: self._dene(L, duz, y) for y in (-1, 1)} for duz in (0.0, 0.3))
            if on < DON_M or max(sonra.values()) < min(KACIS_M, max(simdi.values())):       # biraz daha düz giderse dönecek yer kalmayacak
                n = {y: 2 * simdi[y] + self._acik(p, o, y) for y in (-1, 1)}
                self.yan, self.th0 = 1 if n[1] >= n[-1] else -1, self.a.olcer.th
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
        return o[0.0], kay

    def sur(self, now, dt, v, engel):
        p = self.a.p
        if engel:
            return self.kapat("Sıkıştı: önde engel var")
        if now - self.sec_t >= 0.1:                          # sensörler saniyede ≈ 27 kez ölçer
            self.sec_t = now
            self.yer, self.hedef_s = self._sec(p)
            if self.yer < SIKISTI_M:
                return self.kapat("Sıkıştı, açık yön görünmüyor")
        self.s += kis(self.hedef_s - self.s, -4.0 * dt, 4.0 * dt)
        return kis(0.5 * (self.yer - 0.2), 0.18, self.HIZ), self.s

    def ozet(self, now, engel):
        return {**super().ozet(now, engel), "yol": round(self.a.olcer.toplam - self.yol0, 1) if self.acik else None}
