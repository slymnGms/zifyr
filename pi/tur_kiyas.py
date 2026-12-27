# -*- coding: utf-8 -*-
"""Zifyr iki tur karşılaştırma: ölçüm kaydından iki turu alır, zamana değil yola göre üst üste koyar (../tur-araclari.md).

Kaydı pi/olcum_kaydi.py yazar (20 Hz, `<veri>/olcum/<kimlik>.jsonl.gz`), burası yalnız okur. Tur sınırları kayıttaki "tur" sütunundan
bulunur, tur sayacının kendi dosyasındaki geçiş anıyla (gecis) inceltilir: sütun, geçiş kestirilince yani biraz geç değişir.
Her tur kendi uzunluğuna ölçeklenir: patinaj, teker sensörünün yolunu olduğundan uzun gösterir."""
import json
import math
from datetime import datetime
from pathlib import Path

import bolum
import yerler

KLASOR = "~/.config/zifyr/olcum"
NOKTA, BOLUM = 200, 3
EN_AZ_M, EN_AZ_S = 3.0, 2.0                                  # tur.py'deki en_az_tur ile aynı
BOSLUK_S = 0.5                                               # bundan uzun kayıt boşluğu olan tur karşılaştırılmaz
KANAL = ("v", "gaz", "direksiyon")


class Hata(Exception):
    """Ekranda gösterilecek cümle."""


def oku(yol):
    import olcum_kaydi                                       # tek bağ noktası: dönüş (başlık, satırlar)
    return olcum_kaydi.oku(yol)


def saniye(x):
    """Duvar saati: sayı ya da ISO metin → epoch sn; okunamazsa None."""
    if isinstance(x, (int, float)) and not isinstance(x, bool):
        return float(x)
    try:
        return datetime.fromisoformat(str(x).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def gecisler(klasor):
    """Tur sayacının dosyalarındaki bütün doğru yön geçişlerinin duvar saatleri, sıralı."""
    out = []
    for y in sorted(Path(klasor).glob("*.jsonl"), reverse=True)[:60]:
        try:
            satirlar = y.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for s in satirlar:
            try:
                d = json.loads(s)
                if d.get("olay") == "gecis" and d["yon"] == "dogru" and (t := saniye(d["zaman"])) is not None:
                    out.append(t)
            except (ValueError, KeyError, TypeError, AttributeError):
                continue                                     # güç kesilince yarım kalan satır
    return sorted(out)


class Kayit:
    """Bir sürüşün sütunları ve içindeki tam turlar."""

    def __init__(self, bas, satirlar, gecis=()):
        self.bas = bas
        i = {ad: k for k, ad in enumerate(bas["alan"])}
        n = len(bas["alan"])
        S = [s for s in satirlar if len(s) == n and isinstance(s[i["t"]], (int, float))]
        self.s = {ad: [s[k] for s in S] for ad, k in i.items()}
        for ad in ("t", "tur", "yol", "x", "y", "donme", *KANAL):
            self.s.setdefault(ad, [None] * len(S))
        self.turlar = self._turlar(gecis)

    def _turlar(self, gecis):
        t, T, bas = self.s["t"], self.s["tur"], saniye(self.bas.get("basla"))
        g = [x - bas for x in gecis] if bas is not None else []

        def sinir(i):
            """i: yeni tur numarasının ilk örneği. Geçiş anı en çok 2 sn öncedir; bulunamazsa sütunun değiştiği an (kaba)."""
            aday = [x for x in g if t[i] - 2.0 <= x <= t[i] + 0.05]
            return (max(aday), True) if aday else (t[i], False)

        out, i = [], 0
        while i < len(t):
            j = i
            while j < len(t) and T[j] == T[i]:
                j += 1
            if T[i] is not None and i > 0 and j < len(t) and T[j] is not None:      # başı ve sonu kayıtta olan tur
                (a, ka), (b, kb) = sinir(i), sinir(j)
                k = [q for q in range(max(0, i - 45), j + 1) if a - 0.1 <= t[q] <= b + 0.1]
                if b - a >= EN_AZ_S:
                    bosluk = max((t[q] - t[p] for p, q in zip(k, k[1:])), default=9.0) > BOSLUK_S
                    out.append({"no": int(T[i]), "t0": a, "t1": b, "kesin": ka and kb, "bosluk": bosluk, "i": (k[0], k[-1]) if k else (i, j)})
            i = j
        return out

    def tur(self, no):
        """no: listedeki sıra (0…): aynı sürüşte iki tur oturumu varsa tur numarası yinelenir."""
        if not 0 <= no < len(self.turlar):
            raise Hata("Tur bulunamadı")
        return self.turlar[no]

    def ornekle(self, no, n=NOKTA):
        """Turun yola eşit aralıklı n + 1 noktası."""
        L = self.tur(no)
        if L["bosluk"]:
            raise Hata("Bu turun kaydında boşluk var, karşılaştırılamaz")
        a, b = L["i"]
        t = self.s["t"][a:b + 1]
        kes = {ad: self.s[ad][a:b + 1] for ad in ("yol", "x", "y", "donme", *KANAL)}
        yol = kes["yol"]
        if None in yol:
            raise Hata("Bu turda yol ölçülmemiş")
        yol = bolum.ileri(yol)
        y0, y1 = bolum.ara(t, yol, max(t[0], L["t0"])), bolum.ara(t, yol, min(t[-1], L["t1"]))
        if y1 - y0 < EN_AZ_M:
            raise Hata("Bu tur karşılaştırmak için çok kısa")
        X, Z = [], []
        for y, z in zip(yol, t):
            if not X or y > X[-1]:
                X.append(y)
                Z.append(z)
        an = [L["t0"]] + [bolum.ara(X, Z, y0 + (y1 - y0) * k / n) for k in range(1, n)] + [L["t1"]]
        out = {"sure_ms": round((L["t1"] - L["t0"]) * 1000), "yol_m": round(y1 - y0, 2), "kesin": L["kesin"], "an": [z - L["t0"] for z in an]}
        for ad in KANAL:
            out[ad] = None if all(q is None for q in kes[ad]) else [None if (d := deger(t, kes[ad], z)) is None else round(d, 3) for z in an]
        out["iz"] = iz(t, kes, an)
        return out


def deger(t, Y, z):
    """z anındaki değer; iki yanından biri ölçülmediyse None (ölçülmeyen yer çizgide boş kalır)."""
    z = max(t[0], min(t[-1], z))
    a, b = 0, len(t) - 1
    while b - a > 1:
        m = (a + b) // 2
        a, b = (m, b) if t[m] <= z else (a, m)
    if Y[a] is None or Y[b] is None:
        return None
    return Y[a] + (Y[b] - Y[a]) * (z - t[a]) / max(1e-9, t[b] - t[a])


def iz(t, kes, an):
    """Yol izi (ileri, sağ): başlangıç (0, 0), ilk yön yukarı. Kayıttaki x / y (y sola artı) teker ile jiroskoptan gelir, zamanla kayar;
    yoksa aynı hesap burada yapılır, o da olmuyorsa None."""
    x, y = kes["x"], kes["y"]
    if None not in x and None not in y:
        y = [-q for q in y]
    else:
        if None in kes["v"] or None in kes["donme"]:
            return None
        x, y, a = [0.0], [0.0], 0.0                          # x ileri, y sağ; donme artıyken araç sola döner
        for i in range(1, len(t)):
            dt, v = t[i] - t[i - 1], (kes["v"][i] + kes["v"][i - 1]) / 2
            w = -math.radians((kes["donme"][i] + kes["donme"][i - 1]) / 2)
            x.append(x[-1] + v * dt * math.cos(a + w * dt / 2))
            y.append(y[-1] + v * dt * math.sin(a + w * dt / 2))
            a += w * dt
    P = [(deger(t, x, z), deger(t, y, z)) for z in an]
    x0, y0 = P[0]
    k = next((q for q in P if math.hypot(q[0] - x0, q[1] - y0) > 0.4), P[-1])
    a = math.atan2(k[1] - y0, k[0] - x0)
    c, s = math.cos(a), math.sin(a)
    return [[round((px - x0) * c + (py - y0) * s, 2), round(-(px - x0) * s + (py - y0) * c, 2)] for px, py in P]


def kiyasla(A, B):
    """A, B: ornekle() çıktıları. fark: B'nin o noktaya A'dan kaç sn sonra vardığı (artı: B geride)."""
    fark = [round(b - a, 3) for a, b in zip(A["an"], B["an"])]
    n = len(fark) - 1
    k = [round(n * i / BOLUM) for i in range(BOLUM + 1)]
    b = [{"a": round((A["an"][q] - A["an"][p]) * 1000), "b": round((B["an"][q] - B["an"][p]) * 1000)} for p, q in zip(k, k[1:])]
    sade = lambda T: {x: y for x, y in T.items() if x != "an"}      # noqa: E731
    boy = abs(A["yol_m"] - B["yol_m"]) / max(A["yol_m"], B["yol_m"])
    return {"a": sade(A), "b": sade(B), "fark": fark, "bolum": b, "boyFarki": round(100 * boy)}


class Depo:
    def __init__(self, tur_klasoru, klasor=None, okuyucu=None):
        self.klasor, self.turlar_k = Path(klasor or yerler.yol(KLASOR)), Path(tur_klasoru)
        self.oku = okuyucu or oku
        self._liste, self._son = {}, []                      # (ad, boyut, değişme) → özet; son açılan iki kayıt bellekte

    def _dosyalar(self):
        return sorted(self.klasor.glob("*.jsonl.gz"), key=lambda p: p.name, reverse=True)[:20] if self.klasor.is_dir() else []      # ad sıra numarasıyla başlar; dosya tarihi yanılabilir (Pi'nin saat pili yok)

    def _iz(self, p):
        s = p.stat()
        return p.name, s.st_size, s.st_mtime

    def ac(self, p, gecis=None):
        iz_ = self._iz(p)
        for k, v in self._son:
            if k == iz_:
                return v
        bas, satir = self.oku(p)
        K = Kayit(bas, satir, gecisler(self.turlar_k) if gecis is None else gecis)
        self._son = [(iz_, K)] + self._son[:1]
        return K

    def liste(self):
        """En az bir tam turu olan sürüşler, yeniden eskiye. Okunamayan dosya sayılır, listeyi bozmaz."""
        out, bozuk, yeni, g = [], 0, {}, None
        for p in self._dosyalar():
            k = self._iz(p)
            if k in self._liste:
                o = self._liste[k]
            else:
                try:
                    g = gecisler(self.turlar_k) if g is None else g
                    K = self.ac(p, g)
                    t = saniye(K.bas.get("basla"))
                    o = {"kimlik": p.name[:-9], "zaman": None if t is None else round(t * 1000),
                         "turlar": [{"sira": i, "no": L["no"], "sure_ms": round((L["t1"] - L["t0"]) * 1000), "bosluk": L["bosluk"]} for i, L in enumerate(K.turlar)]}
                except (OSError, EOFError, ValueError, KeyError, TypeError, IndexError):
                    o = None
            yeni[k] = o
            if o is None:
                bozuk += 1
            elif o["turlar"]:
                out.append(o)
        self._liste = yeni
        return {"surusler": out, "bozuk": bozuk}

    def karsilastir(self, a, b):
        """a, b: "kimlik:sıra"."""
        T = []
        for q in (a, b):
            ad, _, sira = str(q).rpartition(":")
            p = next((p for p in self._dosyalar() if p.name == ad + ".jsonl.gz"), None)      # yol istekten kurulmaz
            if p is None or not sira.isdigit():
                raise Hata("Kayıt bulunamadı")
            try:
                T.append(self.ac(p).ornekle(int(sira)))
            except (OSError, EOFError, ValueError, KeyError, TypeError, IndexError) as exc:
                raise Hata("Kayıt okunamadı") from exc
        return kiyasla(*T)


def web_kur(app, depo, pilot):
    """Yalnız sahibe açık (yetki.py misafir listesinde yok). Dosya işi ayrı iş parçacığında ve yalnız araç dururken."""
    import asyncio

    from aiohttp import web
    kilit = []                                               # ilk istekte kurulur: burada olay döngüsü henüz yok

    async def cevap(f, *a):
        if abs(pilot.v) > 0.05 or abs(pilot.out_t) > 0.02:
            return web.json_response({"hata": "Turlara araç dururken bakılır"}, status=409)
        try:
            if not kilit:
                kilit.append(asyncio.Lock())
            async with kilit[0]:
                d = await asyncio.get_running_loop().run_in_executor(None, f, *a)
        except Hata as exc:
            return web.json_response({"hata": str(exc)}, status=422)
        except ImportError:
            return web.json_response({"hata": "Bu araçta sürüş ölçüm kaydı yok"}, status=503)
        return web.json_response(d, headers={"Cache-Control": "no-store"})

    app.router.add_get("/tur/liste", lambda r: cevap(depo.liste))
    app.router.add_get("/tur/kiyas", lambda r: cevap(depo.karsilastir, r.query.get("a", ""), r.query.get("b", "")))
