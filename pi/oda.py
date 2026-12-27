# -*- coding: utf-8 -*-
"""İşaretlerden konum (../isaretle-surus.md): teker ve jiroskopla ilerleyen kestirimi görülen işaretler düzeltir.

Kestirici : genişletilmiş Kalman süzgeci, yalnız standart kitaplık. Durum: araç (x, y, yön) ve öğrenilirken işaretlerin yerleri.
            İşlenen karenin çekildiği anda durur; o andan bugüne gidilen yol simdi() ile eklenir, kare gecikmesi hata yapmaz.
Oda       : işaretlerin yerini bir kez öğrenir, saklar, sonra aracın odadaki yerini verir. Gaza ve direksiyona dokunmaz.

Eksenler: x ileri, y sağ, yön rad (+ sağa). Araç noktası arka aksın ortası. İşaretin açısı: basılı yüzünün baktığı yön.
kare() tanıma iş parçacığından, yol() sürüş döngüsünden gelir; yol() hiç beklemez."""
import collections
import math
import threading

import kalici

ILK, SON = 60, 71                    # oda işaretlerinin numaraları (isaret.py)
GORMEDEN_M = 4.0                     # işaret görmeden bu kadar yoldan sonra yer söylenmez
BELIRSIZ_M = 0.30


def aci(x):
    return (x + math.pi) % (2 * math.pi) - math.pi


def olcum(b, burun_m):
    """isaret.Bulucu çıktısı → (ileri, sağ [arka akstan], yüzün açısı ya da None, σ ileri, σ sağ, σ açı). Sayılar yapay kamerada ölçüldü."""
    d, px = math.hypot(b["x"], b["y"]), max(5.0, b["px"])
    a = None if b.get("kenarda") or math.hypot(b["n"][0], b["n"][1]) < 0.7 else math.atan2(b["n"][1], b["n"][0])
    return b["x"] + burun_m, b["y"], a, 0.004 + 0.5 * d / px, 0.004 + 0.004 * d, math.radians(1.0 + 1.5 * (45.0 / px) ** 4)


class Kestirici:
    def __init__(self, yerler=None):
        """yerler: {no: (x, y, açı)} bilinen işaretler. Boşsa kestirici öğrenir: ilk duruş başlangıç noktasıdır."""
        self.ogren = yerler is None
        self.yerler = {int(n): tuple(map(float, q)) for n, q in (yerler or {}).items()}
        self.sira = {}                                       # öğrenilen işaret → durum vektöründeki yeri
        self.s, self.P = [0.0, 0.0, 0.0], [[0.0] * 3 for _ in range(3)]
        self.hazir = self.ogren
        self.t = None                                        # süzgecin durduğu an
        self.artim = collections.deque(maxlen=1500)          # (t, yol, dönüş): süzgecin henüz işlemedikleri (50 Hz'de 30 sn)
        self.aday, self.red = {}, 0
        self.durgun, self.kipir = 0, 0.0                     # kıpırdamadan işlenen kareler
        self.gor_t, self.gormeden = {}, 0.0                  # işaret → son görüldüğü an; son işaretten beri gidilen yol
        self.yayin = (0.0, 0.0, 0.0, 9.9, None)              # x, y, yön, hata, an: bütün hâlinde değişir

    # ---- yol ----
    def yol(self, t, ds, dth):
        self.artim.append((t, ds, dth))

    def _yurut(self, t):
        s, P, n = self.s, self.P, len(self.s)
        while self.artim and self.artim[0][0] <= t:
            _, ds, dth = self.artim.popleft()
            if not ds and not dth:
                continue
            a = s[2] + dth / 2
            fx, fy = -ds * math.sin(a), ds * math.cos(a)
            s[0] += ds * math.cos(a)
            s[1] += ds * math.sin(a)
            s[2] = aci(s[2] + dth)
            for j in range(n):                               # P = F P Fᵀ
                P[0][j] += fx * P[2][j]
                P[1][j] += fy * P[2][j]
            for i in range(n):
                P[i][0] += fx * P[i][2]
                P[i][1] += fy * P[i][2]
            y, d = abs(ds), abs(dth)
            q = (0.05 * y) ** 2 + 2e-4 * y                   # teker darbesi seyrek: kısa yolda da santimlik belirsizlik kalır
            P[0][0] += q
            P[1][1] += q
            P[2][2] += (0.08 * d) ** 2 + 4e-4 * y
            self.gormeden += y
            self.kipir += y + 0.5 * d
        self.t = t

    # ---- ölçüm ----
    def _duzelt(self, H, fark, sig, kapi=4.0):
        """Tek sayılık ölçüm. H: {durum sırası: türev}. Dönüş: kabul edildi mi."""
        s, P, n = self.s, self.P, len(self.s)
        PH = [sum(P[i][j] * h for j, h in H.items()) for i in range(n)]
        S = sum(PH[i] * h for i, h in H.items()) + sig * sig
        if fark * fark > kapi * kapi * S:
            return False
        for i in range(n):
            s[i] += PH[i] / S * fark
        for i in range(n):
            k = PH[i] / S
            if k:
                r, Pi = PH, P[i]
                for j in range(n):
                    Pi[j] -= k * r[j]
        s[2] = aci(s[2])
        return True

    def _isle(self, no, z):
        f, r, a, sf, sr, sa = z
        i = self.sira.get(no)

        def tahmin():
            mx, my, ma = self.s[i:i + 3] if i is not None else self.yerler[no]
            c, q, dx, dy = math.cos(self.s[2]), math.sin(self.s[2]), mx - self.s[0], my - self.s[1]
            return c, q, c * dx + q * dy, -q * dx + c * dy, ma
        ok = 0
        for k in range(3 if a is not None else 2):
            c, q, tf, tr, ma = tahmin()                      # her sayıdan sonra yeniden: doğrusallaştırma hatası küçülür
            if k == 0:
                H, fark, sig = {0: q, 1: -c, 2: -tf}, r - tr, sr      # önce yan: en kesin ölçüm odur
                if i is not None:
                    H.update({i: -q, i + 1: c})
            elif k == 1:
                H, fark, sig = {0: -c, 1: -q, 2: tr}, f - tf, sf
                if i is not None:
                    H.update({i: c, i + 1: q})
            else:
                H, fark, sig = {2: -1.0}, aci(a - (ma - self.s[2])), sa
                if i is not None:
                    H[i + 2] = 1.0
            ok += self._duzelt(H, fark, sig, 3.0 if k == 2 else 4.0) and k < 2
        return ok == 2

    def _tutarli(self, no, z, t):
        """Kare işaretin açısı iki çözümlüdür: art arda dört karede aynı çıkmadan başlangıç yapılmaz. Dönüş: ortalama açı ya da None."""
        if z[2] is None or z[5] > math.radians(12) * math.sqrt(1 + self.durgun):
            return None
        L = self.aday.setdefault(no, [])
        if L and (t - L[-1][0] > 0.5 or abs(aci(z[2] - L[-1][1])) > math.radians(10)):
            L.clear()
        L.append((t, z[2]))
        if len(L) < 4:
            return None
        return aci(L[0][1] + sum(aci(q[1] - L[0][1]) for q in L) / len(L))

    def _ekle(self, no, z, a):
        """Yeni işaret: yeri önce hiç bilinmiyor sayılır, sonra ilk ölçüm işlenir; böylece aracın o anki hatası da ona geçer."""
        x, y, th = self.s[:3]
        c, q, n = math.cos(th), math.sin(th), len(self.s)
        self.s += [x + c * z[0] - q * z[1], y + q * z[0] + c * z[1], aci(th + a)]
        for satir in self.P:
            satir += [0.0] * 3
        self.P += [[1e4 if i == n + k else 0.0 for i in range(n + 3)] for k in range(3)]
        self.sira[no] = n
        self._isle(no, z)

    def kare(self, t, olculer):
        """olculer: [(no, olcum())]. t: karenin çekildiği an; geriye giden kare işlenmez."""
        if self.t is not None and t <= self.t:
            return
        self._yurut(t)
        # Duran aracın kareleri aynı hatayı taşır: üst üste görmek yeri kesinleştirmez, bu yüzden ağırlıkları gittikçe azalır
        self.durgun, self.kipir = (0, 0.0) if self.kipir > 0.02 else (self.durgun + 1, self.kipir)
        k = math.sqrt(1 + self.durgun)
        olculer = [(no, (*z[:3], *(x * k for x in z[3:]))) for no, z in olculer]
        iyi = kotu = 0
        for no, z in sorted(olculer, key=lambda q: q[1][0]):
            bilinen = no in self.sira or no in self.yerler
            if self.hazir and bilinen:
                if self._isle(no, z):
                    iyi += 1
                    self.gor_t[no] = t
                else:
                    kotu += 1
            elif bilinen or self.ogren and len(self.sira) < 12:
                a = self._tutarli(no, z, t)
                if a is None:
                    continue
                if self.ogren:
                    self._ekle(no, z, a)
                else:                                        # ilk yer: tek işaretten
                    mx, my, ma = self.yerler[no]
                    th = aci(ma - a)
                    c, q = math.cos(th), math.sin(th)
                    self.s = [mx - c * z[0] + q * z[1], my - q * z[0] - c * z[1], th]
                    self.P = [[1e4 if i == j else 0.0 for j in range(3)] for i in range(3)]
                    self.P[2][2] = 10.0
                    self.hazir = True
                    self._isle(no, (*z[:2], a, *z[3:]))
                self.gor_t[no], iyi = t, iyi + 1
        if iyi:
            self.gormeden, self.red = 0.0, 0
        elif kotu:
            self.red += 1
            if self.red > 12 and not self.ogren:             # yer yanlış: araç elle taşınmış olabilir, baştan bul
                self.hazir, self.red = False, 0
                self.aday.clear()
        self.yayin = (*self.s[:3], self.hata() if self.hazir else 9.9, t)

    def hata(self):
        return math.sqrt(max(0.0, self.P[0][0] + self.P[1][1]))

    def simdi(self):
        """Aracın şu anki (x, y, yön)'ü: son işlenen kare + ondan sonra gidilen yol. Kilit istemez."""
        x, y, th, _, t = self.yayin
        for ti, ds, dth in list(self.artim):
            if t is None or ti > t:
                x += ds * math.cos(th + dth / 2)
                y += ds * math.sin(th + dth / 2)
                th += dth
        return x, y, aci(th)

    def isaretler(self):
        """{no: (x, y, açı)}"""
        return {**self.yerler, **{no: tuple(self.s[i:i + 3]) for no, i in self.sira.items()}}

    def isaret_hatasi(self):
        return max((math.sqrt(max(0.0, self.P[i][i] + self.P[i + 1][i + 1])) for i in self.sira.values()), default=0.0)


def denetle(v):
    q = {int(n): [float(x) for x in y] for n, y in v["isaret"].items()}
    if not q or any(len(y) != 3 or not all(math.isfinite(x) for x in y) or not ILK <= n <= SON for n, y in q.items()):
        raise ValueError("oda haritası geçersiz")
    return {"isaret": {str(n): y for n, y in q.items()}, "hata": float(v.get("hata") or 0.0)}


class Oda:
    """durum: bos (harita yok) | hazir (harita var, izlenmiyor) | ogreniyor | ariyor (işaret bekliyor) | biliyor | belirsiz"""

    def __init__(self, dizin, burun_m):
        self.kayit = kalici.Kalici(dizin, "oda-haritasi", denetle)
        self.harita, self.burun = self.kayit.veri, burun_m
        self.k, self.izle_t, self.kilit = None, -1e9, threading.Lock()

    @property
    def ogreniyor(self):
        return self.k is not None and self.k.ogren

    def gerekli(self, now):
        return self.ogreniyor or self.harita is not None and now - self.izle_t < 3.0

    def izle(self, now):
        self.izle_t = now
        if self.k is None and self.harita:
            self.k = Kestirici(self.harita["isaret"])

    def yol(self, now, ds, dth):
        k = self.k
        if k is None:
            return
        if not self.gerekli(now):                            # kimse bakmıyor: yer eskimesin, bir dahaki bakışta yeniden bulunsun
            self.k = None
            return
        k.yol(now, ds, dth)

    def kare(self, t, bul):
        k = self.k
        if k is None or bul is None:
            return
        with self.kilit:
            k.kare(t, [(b["no"], olcum(b, self.burun)) for b in bul if ILK <= b["no"] <= SON])

    # ---- telefondan ----
    def ogren(self, duran):
        """Dönüş: neden başlayamadı (metin) ya da None."""
        if not duran:
            return "Önce aracı durdur"
        self.k = Kestirici()
        return None

    def bitir(self):
        if not self.ogreniyor:
            return "Önce odayı öğretmeye başla"
        with self.kilit:
            q, h = self.k.isaretler(), self.k.isaret_hatasi()
        if len(q) < 2:
            return "En az iki işaret görülmeli"
        self.harita = {"isaret": {str(n): [round(x, 4) for x in y] for n, y in sorted(q.items())}, "hata": round(h, 3)}
        self.kayit.yaz(self.harita)
        self.k = None
        return None

    def vazgec(self):
        if self.ogreniyor:
            self.k = None

    def sil(self):
        self.harita = self.k = None
        for y in self.kayit.yuva:
            y.unlink(missing_ok=True)

    def ozet(self, now):
        k = self.k
        o = {"durum": "hazir" if self.harita else "bos", "isaret": [], "hata": None, "gorunen": []}
        if self.harita and not self.ogreniyor:
            o["isaret"], o["haritaHata"] = [[int(n), *q] for n, q in self.harita["isaret"].items()], self.harita["hata"]
        if k is None:
            return o
        o["gorunen"] = sorted(n for n, t in list(k.gor_t.items()) if now - t < 0.6)
        if k.ogren:
            with self.kilit:
                o["isaret"] = [[n, *(round(x, 3) for x in q)] for n, q in k.isaretler().items()]
        x, y, th = k.simdi()
        h = k.yayin[3]
        kayip = k.gormeden + sum(abs(q[1]) for q in list(k.artim)) > GORMEDEN_M or h > BELIRSIZ_M
        o["durum"] = "ogreniyor" if k.ogren else "ariyor" if not k.hazir else "belirsiz" if kayip else "biliyor"
        if k.hazir:
            o.update(x=round(x, 3), y=round(y, 3), yon=round(math.degrees(th), 1), hata=round(max(0.01, 2 * h), 2) if h < 9 else None)
        return o
