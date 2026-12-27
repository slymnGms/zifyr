# -*- coding: utf-8 -*-
"""Pist mimarı (../ruya.md): oda taslağından (oda_izi.py) odaya sığan kapalı pistler çizer, sanal pistin levha yerlerini ve zorluğu verir.

Yalnız öneridir: araca komut vermez, ayar yazmaz. Pist yalnız sensörlerin boş gördüğü yerden geçer; görülmeyen yer dolu sayılır. İnce sandalye
ayağı ve kumaş taslakta olmayabilir. Dönüş yarıçapı, gövde ve kamera araç profilinden gelir, taslağın kabalığı için kenar payı bırakılır.

Hesap birkaç saniye sürer, bu yüzden ayrı süreçte ve en düşük öncelikle koşar (python3 pist_mimari.py --isci); sürüş döngüsü beklemez.
Eksenler oda haritasınınki: x ileri, y sağ, açı + sağa. Çizgi arka aksın ortasının yoludur."""
import json
import logging
import math
import random
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import isaret
import sanal_pist
import yasak
from oda_izi import GOZ_M

log = logging.getLogger("zifyr")
NO = tuple(n for n in sanal_pist.NO if isaret.VARSAYILAN["isaretler"][str(n)]["gorev"] == "kapi")
TASLAK_PAY_M = 0.07                                          # 5 cm'lik göz ve geniş koni: duvarın yeri bu kadar şaşabilir (tahmin)
YARICAP_PAY = 1.15                                           # en dar viraj, aracın dönebildiğinden bu kadar geniş
ORNEK_M, AYRIK_M = 0.10, 1.5
KAPI_ARA_M, LEVHA_YAN = 1.5, (0.6, 0.5, 0.7, 0.4, 0.8)       # levha sağ direktir; kapı onun solunda sanal_pist.EN_M açıktır
GORUS_PAY_DEG, YUZ_DEG = 5.0, 45.0
BAK_M = (0.8, 1.1)                                           # levha, burun bu kadar gerideyken görülmeli
EN_GENIS_M = 25.0
SURE_S = 60.0
# en çok köşe, en dar yarıçapın katı, yön değişiminin puanı (m)
DUZEY = ((5, 1.45, 0.0), (8, 1.2, 1.5), (12, 1.0, 3.5))


def yaricap(g):
    """Arka aks ortasının çizebildiği en dar daire (m)."""
    return g["wheelbase_m"] / math.tan(math.radians(g["max_steer_deg"]))


def tasma(g, r):
    """r yarıçaplı virajda ön dış köşe çizgiden ne kadar dışarıda (m)."""
    return math.hypot(r + g["body_half_m"], g["front_m"]) - r


class Alan:
    """Aracın girebileceği yer: sensörün boş gördüğü gözler, duvar ve yasak bölge dışında. pay(x, y): en yakın dolu ya da bilinmeyen yere uzaklık."""

    def __init__(self, nokta, bos, bolge=()):
        D = {tuple(q) for q in nokta}
        B = {(x, y) for y, a, b in bos for x in range(a, b + 1)}
        if not B:
            raise ValueError("Taslakta boş yer bilgisi yok, odayı yeniden çiz")
        self.duvar = D
        # Ses konisi eksenin iki yanını da görür: boş gözler iki göz (10 cm) genişler, duvarın içine girmez
        B |= {(x + i, y + j) for x, y in B for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1), (2, 0), (-2, 0), (0, 2), (0, -2), (1, 1), (1, -1), (-1, 1), (-1, -1))}
        B -= D
        if bolge:
            B = {q for q in B if all(yasak.uzaklik(b, q[0] * GOZ_M, q[1] * GOZ_M) > 0.10 for b in bolge)}
        if not B:
            raise ValueError("Yasak bölgelerin dışında boş yer yok")
        self.x0, self.y0 = min(q[0] for q in B) - 1, min(q[1] for q in B) - 1
        self.en, self.boy = max(q[0] for q in B) - self.x0 + 2, max(q[1] for q in B) - self.y0 + 2
        if max(self.en, self.boy) * GOZ_M > EN_GENIS_M:
            raise ValueError("Taslak çok büyük, tek odayı çiz")
        self.B = B
        self._uzaklik()

    def _uzaklik(self):
        """İki geçişli yaklaşık uzaklık (3-4 kuralı, hata %8'den az)."""
        en, boy, B, x0, y0 = self.en, self.boy, self.B, self.x0, self.y0
        d = [[1e9 if (x + x0, y + y0) in B else 0.0 for x in range(en)] for y in range(boy)]
        k = 1.355
        for y in range(1, boy):
            u, s = d[y - 1], d[y]
            for x in range(1, en - 1):
                if s[x]:
                    s[x] = min(s[x], s[x - 1] + 1, u[x] + 1, u[x - 1] + k, u[x + 1] + k)
        for y in range(boy - 2, -1, -1):
            a, s = d[y + 1], d[y]
            for x in range(en - 2, 0, -1):
                if s[x]:
                    s[x] = min(s[x], s[x + 1] + 1, a[x] + 1, a[x + 1] + k, a[x - 1] + k)
        self.d = [[q * GOZ_M * 0.96 for q in s] for s in d]

    def pay(self, x, y):
        i, j = round(x / GOZ_M) - self.x0, round(y / GOZ_M) - self.y0
        return self.d[j][i] if 0 <= i < self.en and 0 <= j < self.boy else 0.0

    def gorur(self, a, b):
        """İki nokta arasında duvar yok mu."""
        n = max(1, int(math.dist(a, b) / GOZ_M))
        return all((round((a[0] + (b[0] - a[0]) * i / n) / GOZ_M), round((a[1] + (b[1] - a[1]) * i / n) / GOZ_M)) not in self.duvar for i in range(n))


# ---- çizgi ----
def yuvarla(K, r_az, r_cok):
    """Köşeleri yayla birleştirir. Dönüş: [(x, y, yön, eğrilik (sağa +))] ORNEK_M aralıklı, ya da None (köşe sığmıyor)."""
    n, yay = len(K), []
    for i in range(n):
        (ax, ay), (bx, by), (cx, cy) = K[i - 1], K[i], K[(i + 1) % n]
        u, v = math.atan2(by - ay, bx - ax), math.atan2(cy - by, cx - bx)
        w = math.remainder(v - u, math.tau)
        d = min(math.hypot(bx - ax, by - ay), math.hypot(cx - bx, cy - by)) / 2
        t = math.tan(abs(w) / 2)
        if abs(w) > 2.7 or t * r_az > d:
            return None
        r = min(r_cok, d / t) if t > 1e-6 else r_cok
        yay.append((bx - r * t * math.cos(u), by - r * t * math.sin(u), u, w, r, bx + r * t * math.cos(v), by + r * t * math.sin(v)))
    out = []
    for i, (x, y, u, w, r, ex, ey) in enumerate(yay):
        m = max(1, math.ceil(abs(w) * r / ORNEK_M))
        s = math.copysign(1.0, w)
        for j in range(m):
            a = u + w * j / m
            out.append((x + s * r * (math.sin(a) - math.sin(u)), y - s * r * (math.cos(a) - math.cos(u)), a, s / r if abs(w) > 1e-3 else 0.0))
        nx, ny = yay[(i + 1) % n][:2]
        L = math.hypot(nx - ex, ny - ey)
        m = max(1, math.ceil(L / ORNEK_M)) if L > 1e-6 else 0
        for j in range(m):
            out.append((ex + (nx - ex) * j / m, ey + (ny - ey) * j / m, u + w, 0.0))
    return out


def boy(C):
    return sum(math.dist(C[i - 1][:2], C[i][:2]) for i in range(len(C)))


class Mimar:
    def __init__(self, alan, g, kamera, tohum=1):
        self.a, self.g, self.k, self.r = alan, g, kamera, random.Random(tohum)
        self.pay = g["half_width_m"] - g["body_half_m"] + TASLAK_PAY_M
        self.r_az = YARICAP_PAY * yaricap(g)
        self.serit = 2 * g["half_width_m"] + 0.10            # yan yana geçen iki parça arası

    def sigar(self, C):
        g, a, duz = self.g, self.a, self.g["body_half_m"] + self.pay
        for x, y, _, k in C:
            p = a.pay(x, y)
            if p < duz or k and p < tasma(g, 1 / abs(k)) + self.pay:
                return False
        n, kac = len(C), int(AYRIK_M / ORNEK_M)
        if n <= 2 * kac:
            return True
        for i in range(0, n, 2):                             # pist kendini kesmesin, kendi yanından geçmesin
            x, y = C[i][:2]
            for j in range(i + kac, min(n, i + n - kac), 2):
                q = C[j]
                if abs(q[0] - x) < self.serit and abs(q[1] - y) < self.serit and math.hypot(q[0] - x, q[1] - y) < self.serit:
                    return False
        return True

    def _tohumlar(self, r_az):
        """Sığan küçük kareler: aramanın başlangıçları, en ferah yerden."""
        a, s = self.a, []
        for j in range(0, a.boy, 4):
            for i in range(0, a.en, 4):
                if a.d[j][i] > 0:
                    s.append((a.d[j][i], (i + a.x0) * GOZ_M, (j + a.y0) * GOZ_M))
        s.sort(reverse=True)
        for _, x, y in s[:200]:                              # ortası boş görülmemiş odada merkez duvara yakın bir göz olabilir
            for b in (1.02, 1.5, 2.0):
                for don in (0.0, 0.4, 0.8, 1.2):
                    K = [(x + b * r_az * math.sqrt(2) * math.cos(don + q * math.pi / 2), y + b * r_az * math.sqrt(2) * math.sin(don + q * math.pi / 2)) for q in range(4)]
                    C = yuvarla(K, r_az, r_az * 1.02)
                    if C and self.sigar(C):
                        yield K
                        break

    def _cerceveler(self, r_az):
        """Odanın kenarını izleyen dikdörtgenler: ortadaki eşyanın çevresinden dolaşan pist ancak buradan başlar."""
        a = self.a
        x0, y0, x1, y1 = a.x0 * GOZ_M, a.y0 * GOZ_M, (a.x0 + a.en) * GOZ_M, (a.y0 + a.boy) * GOZ_M
        L = []
        for ix in range(3, 16, 2):
            for iy in range(3, 16, 2):
                e, f = ix / 10, iy / 10
                if x1 - x0 - 2 * e > 2 * r_az and y1 - y0 - 2 * f > 2 * r_az:
                    C = yuvarla(K := [(x0 + e, y0 + f), (x1 - e, y0 + f), (x1 - e, y1 - f), (x0 + e, y1 - f)], r_az, r_az * 1.02)
                    if C and self.sigar(C):
                        L.append((boy(C), K))
        return [K for _, K in sorted(L, key=lambda q: -q[0])[:1]]

    def _puan(self, C, donus):
        isaret_ = [math.copysign(1, q[3]) for q in C if q[3]]
        return boy(C) + donus * min(4, sum(a != b for a, b in zip(isaret_, isaret_[1:] + isaret_[:1])))

    def ara(self, kose, kat, donus, deneme):
        r, r_az = self.r, self.r_az * kat
        r_cok, bas = r_az * 1.8, self._cerceveler(r_az)
        for K in self._tohumlar(r_az):
            bas.append(K)
            if len(bas) >= 4:
                break
        en, en_p, en_C = None, 0.0, None
        for K in bas:
            C = yuvarla(K, r_az, r_cok) or yuvarla(K, r_az, r_az * 1.02)
            if not self.sigar(C):
                C = yuvarla(K, r_az, r_az * 1.02)
            p = self._puan(C, donus)
            for d in range(deneme):
                adim = 0.9 * (1 - 0.85 * d / deneme)
                Y, z = list(K), r.random()
                i = r.randrange(len(Y))
                if z < 0.12 and len(Y) < kose:
                    a, b = Y[i - 1], Y[i]
                    Y.insert(i, ((a[0] + b[0]) / 2 + r.gauss(0, adim), (a[1] + b[1]) / 2 + r.gauss(0, adim)))
                elif z < 0.16 and len(Y) > 4:
                    del Y[i]
                elif z < 0.30:                               # kenarı birlikte it
                    dx, dy = r.gauss(0, adim), r.gauss(0, adim)
                    for j in (i - 1, i):
                        Y[j] = (Y[j][0] + dx, Y[j][1] + dy)
                else:
                    Y[i] = (Y[i][0] + r.gauss(0, adim), Y[i][1] + r.gauss(0, adim))
                q = yuvarla(Y, r_az, r_cok)
                if q and (pp := self._puan(q, donus)) > p and self.sigar(q):
                    K, C, p = Y, q, pp
            if p > en_p:
                en, en_p, en_C = K, p, C
        return en, en_C

    # ---- levhalar ----
    def levhalar(self, C):
        """Dönüş: [(çizgideki sıra, x, y, yüzün yönü, en yakın duvar m)], yol sırasıyla; en çok dört."""
        a, k, n = self.a, self.k, len(C)
        gorus = math.degrees(math.atan(k["en"] / 2 / k["fx"])) - GORUS_PAY_DEG
        ara = boy(C) / n
        uz = self.g["body_half_m"] + self.pay
        aday = []
        for i in range(n):
            x, y, th, e = C[i]
            for yan in LEVHA_YAN:
                X, Y = x - yan * math.sin(th), y + yan * math.cos(th)
                if a.pay(X, Y) < 0.10 or any(math.hypot(q[0] - X, q[1] - Y) < (tasma(self.g, 1 / abs(q[3])) + 0.05 if q[3] else uz) for q in C):
                    continue
                if all(self._gorur(C[(i - round((b + self.g["front_m"]) / ara)) % n], X, Y, th, gorus) for b in BAK_M):
                    # düzde ve kapı ortalı olan iyidir
                    duz = sum(abs(C[(i + q) % n][3]) for q in range(-5, 6)) / 11
                    aday.append((duz + abs(yan - 0.6), i, X, Y, math.remainder(th + math.pi, math.tau)))
                    break
        sec = []
        while aday and len(sec) < len(NO):
            fark = lambda i: min((min(abs(i - s[1]), n - abs(i - s[1])) * ara for s in sec), default=1e9)      # noqa: E731,B023
            uygun = [q for q in aday if fark(q[1]) >= KAPI_ARA_M]
            if not uygun:
                break
            sec.append(min(uygun, key=lambda q: q[0] - 0.4 * min(fark(q[1]), boy(C) / 4)))
        if not sec:
            return []
        ilk = sec[0][1]                                      # birinci kapı en düz yerdeki: tur orada başlar
        return [(i, X, Y, t, round(self._duvara(X, Y), 2)) for _, i, X, Y, t in sorted(sec, key=lambda q: (q[1] - ilk) % n)]

    def _gorur(self, q, X, Y, th, gorus):
        x, y, a, _ = q
        kx, ky = x + self.k["ileri_m"] * math.cos(a), y + self.k["ileri_m"] * math.sin(a)
        b = math.atan2(Y - ky, X - kx)
        return abs(math.degrees(math.remainder(b - a, math.tau))) < gorus and abs(math.degrees(math.remainder(b - th, math.tau))) < YUZ_DEG and self.a.gorur((kx, ky), (X, Y))

    def _duvara(self, X, Y):
        return min((math.hypot(x * GOZ_M - X, y * GOZ_M - Y) for x, y in self.a.duvar), default=9.9)

    # ---- plan ----
    def plan(self, C):
        """Çizgi iki yönde de sürülebilir; levhanın daha çok sığdığı yön seçilir."""
        T = [(x, y, math.remainder(t + math.pi, math.tau), -k) for x, y, t, k in reversed(C)]
        C, L = max(((c, self.levhalar(c)) for c in (C, T)), key=lambda q: len(q[1]))
        if L:
            C = C[L[0][0]:] + C[:L[0][0]]
        viraj, i, n = [], 0, len(C)
        bas = next((j for j in range(n) if not C[j][3] or C[j][3] * C[j - 1][3] <= 0), 0)
        while i < n:                                         # aynı yöne dönen bitişik yaylar tek virajdır
            k, r_, aci = C[(bas + i) % n][3], 9.9, 0.0
            j = i
            while j < n and (C[(bas + j) % n][3] * k > 0 or k == 0 == C[(bas + j) % n][3]):
                q = C[(bas + j) % n]
                if q[3]:
                    r_, aci = min(r_, 1 / abs(q[3])), aci + abs(q[3]) * ORNEK_M
                j += 1
            if aci > 0.35:
                viraj.append((math.copysign(1, k), r_))
            i = max(j, i + 1)
        dar = min((1 / abs(q[3]) for q in C if q[3]), default=9.9)
        bosluk = min(self.a.pay(x, y) - (tasma(self.g, 1 / abs(k)) if k else self.g["body_half_m"]) for x, y, _, k in C)
        degisim = sum(a[0] != b[0] for a, b in zip(viraj, viraj[1:] + viraj[:1]))
        z = zorluk(dar / yaricap(self.g), degisim, len(viraj), bosluk)
        ad = min(3, 1 + (z > 3) + (z > 6))
        return {"duzey": ad, "zorluk": z, "boy": round(boy(C), 1), "viraj": len(viraj), "degisim": degisim, "dar": round(dar, 2), "pay": round(bosluk, 2),
                "cizgi": [[round(x, 2), round(y, 2)] for x, y, _, _ in C[::2]],
                "isaret": [[no, round(X, 2), round(Y, 2), round(math.degrees(t)), d] for no, (_, X, Y, t, d) in zip(NO, L)]}


def zorluk(oran, degisim, viraj, bosluk):
    """1–10, kaba bir sıralama: en dar viraj aracın dönebildiğine ne kadar yakın, kaç kez yön değişiyor, duvara ne kadar yer kalıyor."""
    kis = lambda q: max(0.0, min(1.0, q))                      # noqa: E731
    return round(1 + 3.5 * kis((1.8 - oran) / 0.65) + 3.0 * kis(degisim / 4) + 1.0 * kis((viraj - 3) / 5) + 1.5 * kis((0.35 - bosluk) / 0.25))


def ciz(d, deneme=4000):
    """d: {"nokta", "bos", "bolge", "g", "kamera"}. Dönüş: kolaydan zora planlar. Sığmıyorsa ValueError (metni ekrana yazılır)."""
    m = Mimar(Alan(d["nokta"], d["bos"], d.get("bolge") or ()), d["g"], d["kamera"])
    out = []
    for kose, kat, donus in DUZEY:
        _, C = m.ara(kose, kat, donus, deneme)
        if C:
            p = m.plan(C)
            if not any(abs(p["boy"] - q["boy"]) < 0.5 and p["zorluk"] == q["zorluk"] for q in out):
                out.append(p)
    if not out:
        en_az = 2 * (m.r_az + tasma(d["g"], m.r_az) + m.pay)
        raise ValueError(f"Pist sığmadı: en az {en_az:.1f} × {en_az:.1f} m boş görülmüş yer gerekir. Eşyayı kenara çek ya da odanın kalanını da sürüp yeniden çiz".replace(".", ",", 2))
    return sorted(out, key=lambda p: (p["zorluk"], p["boy"]))


class PistMimari:
    """Sunucu tarafı. durum: bos | hesapliyor | hazir | olmadi"""

    def __init__(self, cfg, kamera):
        self.g = {k: cfg["geometry"][k] for k in ("wheelbase_m", "max_steer_deg", "body_half_m", "half_width_m", "front_m")}
        self.kamera = {k: kamera[k] for k in ("en", "fx", "ileri_m")}
        self.durum, self.neden, self.plan, self.izle_t = "bos", None, [], -1e9
        self._is, self._no, self._kilit = None, 0, threading.Lock()

    def basla(self, taslak, bolge=()):
        """Dönüş: neden başlayamadı ya da None."""
        if not taslak:
            return "Önce oda taslağını çiz"
        if not taslak.get("bos"):
            return "Bu taslak eski, odayı yeniden çiz"
        self.sil()
        with self._kilit:
            no, self.durum = self._no, "hesapliyor"
        veri = json.dumps({"nokta": taslak["nokta"], "bos": taslak["bos"], "bolge": list(bolge), "g": self.g, "kamera": self.kamera})
        threading.Thread(target=self._kos, args=(no, veri), name="pist-mimari", daemon=True).start()
        return None

    def _kos(self, no, veri):
        plan, neden = [], "Pist hesaplanamadı, yeniden dene"
        try:
            s = subprocess.Popen([*(["nice", "-n", "19"] if shutil.which("nice") else []), sys.executable, "-B", str(Path(__file__).resolve()), "--isci"],
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            with self._kilit:
                if no == self._no:
                    self._is = s
                else:
                    s.kill()
            try:
                y = json.loads(s.communicate(veri, SURE_S)[0] or "null")
                if isinstance(y, dict):
                    plan, neden = y.get("plan") or [], y.get("neden") or neden
            except subprocess.TimeoutExpired:
                s.kill()
                s.communicate()
                neden = "Pist hesabı çok uzun sürdü, yeniden dene"
        except (OSError, ValueError):
            log.exception("pist mimarı")
        with self._kilit:
            if no == self._no:                               # bu arada silindiyse ya da yenisi başladıysa sonuç atılır
                self._is, self.plan = None, plan
                self.durum, self.neden = ("hazir", None) if plan else ("olmadi", neden)

    def sil(self):
        """Süren hesabı da keser."""
        with self._kilit:
            self._no += 1
            s, self._is = self._is, None
            self.durum, self.neden, self.plan = "bos", None, []
        if s:
            s.kill()

    def ozet(self, now):
        o = {"durum": self.durum, "neden": self.neden}
        if now - self.izle_t < 3.0:                          # ev planı gibi: yalnız ekranı açıkken yollanır
            o["plan"] = self.plan
        return o


def isci():
    d = json.loads(sys.stdin.read())
    try:
        y = {"plan": ciz(d)}
    except ValueError as h:
        y = {"neden": str(h)}
    print(json.dumps(y, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__" and "--isci" in sys.argv:
    isci()
