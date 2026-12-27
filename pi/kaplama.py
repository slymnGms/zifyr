# -*- coding: utf-8 -*-
"""Kaplama stüdyosu (../sanal-garaj.md): 3B modelin üstünde desen → panellerin 1:1 folyo kesim şablonu (SVG, PDF).

Panel yüzleri hazır gelir (static/kaplama-panel.json, ../tools/kaplama_panel.py): sensör, kamera, ışık ve hava ağızları orada çıkarılmıştır.
Buradaki her desen o yüzlerin üstünden KESİLİR, hiçbir desen yüzün dışına taşamaz; bu yüzden ağız kapanamaz (tests/test_kaplama.py ayrıca ışınla sınar).
Desen uzayda bir prizmadır: komşu iki panelde aynı çizgi kendiliğinden devam eder. Yalnız standart kütüphane."""
import io
import json
import math
import zipfile
import zlib
from functools import lru_cache
from pathlib import Path

import duzlem as dz

VERI = Path(__file__).resolve().parent / "static" / "kaplama-panel.json"
RENK = {"siyah": ("Mat siyah", "#131416"), "gri": ("Koyu gri", "#3d4046"), "acik": ("Açık gri", "#c6c9ce"), "kirmizi": ("Kırmızı", "#c4231a")}
ZEMIN = ("siyah", "gri", "yok")
YER = {"iki": "İki yan", "sol": "Sol yan", "sag": "Sağ yan", "kaput": "Kaput", "kuyruk": "Hava freni paneli"}
# desen: (adı, yerler, {ayar: (en az, en çok, ilk)}); mm
DESEN = {
    "egik": ("Üç eğik çizgi", ("iki", "sol", "sag", "kaput"), {"z": (-230, 230, 40), "en": (4, 40, 12), "ara": (3, 40, 9)}),
    "serit": ("Boyuna şerit", (), {"x": (-120, 120, 0), "en": (4, 80, 24), "ara": (0, 80, 0)}),
    "kusak": ("Alt kuşak", (), {"ust": (25, 90, 45)}),
    "yazi": ("ZIFYR yazısı", ("iki", "sol", "sag", "kaput", "kuyruk"), {"z": (-230, 230, 60), "boy": (12, 60, 26)}),
    "numara": ("Numara", ("iki", "sol", "sag", "kaput", "kuyruk"), {"z": (-230, 230, 0), "boy": (15, 90, 45), "no": (0, 99, 7)}),
}
EN_COK_KATMAN = 5
ORNEK = {"zemin": "siyah", "katman": [{"desen": "kusak", "renk": "gri", "ust": 42}, {"desen": "egik", "renk": "kirmizi", "yer": "iki", "z": -30, "en": 9, "ara": 7},
                                      {"desen": "yazi", "renk": "acik", "yer": "kuyruk", "z": -195, "boy": 24}]}
# Harf iskeleti: kart baskısı ve kapaklarla aynı ZIFYR ve rakamlar (../blender/v3/src/kaplama.py HARF); 1, 2, 4, 7, 8, 9 aynı dilde eklendi
HARF = {"Z": [[(0, 1), (.78, 1), (0, 0), (.78, 0)]], "I": [[(.1, 0), (.1, 1)]], "F": [[(0, 0), (0, 1), (.7, 1)], [(0, .52), (.55, .52)]],
        "Y": [[(0, 1), (.4, .5), (.8, 1)], [(.4, .5), (.4, 0)]], "R": [[(0, 0), (0, 1), (.58, 1), (.75, .82), (.75, .66), (.58, .48), (0, .48)], [(.34, .48), (.76, 0)]],
        "0": [[(.12, 0), (.6, 0), (.72, .14), (.72, .86), (.6, 1), (.12, 1), (0, .86), (0, .14), (.12, 0)]], "1": [[(.1, .8), (.36, 1), (.36, 0)]],
        "2": [[(0, 1), (.6, 1), (.72, .88), (.72, .62), (0, .14), (0, 0), (.72, 0)]], "3": [[(0, 1), (.6, 1), (.72, .88), (.72, .62), (.6, .5), (.2, .5)], [(.6, .5), (.72, .38), (.72, .12), (.6, 0), (0, 0)]],
        "4": [[(.52, 0), (.52, 1), (0, .3), (.76, .3)]], "5": [[(.7, 1), (0, 1), (0, .56), (.58, .56), (.72, .42), (.72, .14), (.58, 0), (0, 0)]],
        "6": [[(.66, 1), (.14, 1), (0, .86), (0, .14), (.12, 0), (.6, 0), (.72, .14), (.72, .42), (.6, .54), (0, .54)]], "7": [[(0, 1), (.72, 1), (.24, 0)]],
        "8": [[(.12, 0), (.6, 0), (.72, .14), (.72, .86), (.6, 1), (.12, 1), (0, .86), (0, .14), (.12, 0)], [(0, .52), (.72, .52)]],
        "9": [[(.06, 0), (.58, 0), (.72, .14), (.72, .86), (.6, 1), (.12, 1), (0, .86), (0, .58), (.12, .46), (.72, .46)]]}
EN = {"Z": 1.12, "I": .52, "F": 1.02, "Y": 1.12, "R": 1.0, "1": .7}
# bakış: (yana giden eksen, yukarı giden eksen, yüzeyin bakması gereken yön). Yazı o yandan bakana düz okunur.
BAKIS = {"sol": ((0, 0, -1), (0, 1, 0), (1, 0, 0)), "sag": ((0, 0, 1), (0, 1, 0), (-1, 0, 0)), "ust": ((-1, 0, 0), (0, 0, 1), (0, 1, 0))}
YAN_Y = 72.0                                                 # mm: yan yazının orta yüksekliği


def _nokta(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _carp(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


class Ucgen:
    """Bir üçgenin düzlemden uzaya geçişi: xyz = o + gu·u + gv·v; n: dışa bakan normal."""
    __slots__ = ("o", "gu", "gv", "n")

    def __init__(self, u):
        (u0, v0, *a), (u1, v1, *b), (u2, v2, *c) = u
        d = (u1 - u0) * (v2 - v0) - (u2 - u0) * (v1 - v0)
        ab, ac = [q - p for p, q in zip(a, b)], [q - p for p, q in zip(a, c)]
        self.gu = tuple((x * (v2 - v0) - y * (v1 - v0)) / d for x, y in zip(ab, ac))
        self.gv = tuple((y * (u1 - u0) - x * (u2 - u0)) / d for x, y in zip(ab, ac))
        self.o = tuple(p - g * u0 - h * v0 for p, g, h in zip(a, self.gu, self.gv))
        n = _carp(ab, ac)
        L = math.sqrt(_nokta(n, n)) or 1.0
        self.n = tuple(x / L for x in n)

    def uzay(self, p):
        return tuple(o + g * p[0] + h * p[1] for o, g, h in zip(self.o, self.gu, self.gv))

    def indir(self, prizma):
        """Uzaydaki yarı uzaylar [(normal, sınır)] → bu yüzün düzleminde yarı düzlemler."""
        return [(_nokta(n, self.gu), _nokta(n, self.gv), c - _nokta(n, self.o)) for n, c in prizma]


@lru_cache(maxsize=1)
def veri():
    """Panel verisi: "yuz" her üçgeni Ucgen, her parçayı nokta listesi olarak taşır."""
    v = json.loads(VERI.read_text(encoding="utf-8"))
    for p in v["panel"].values():
        p["yuz"] = [{"u": [Ucgen(u) for u in y["u"]], "p": [(i, [tuple(n[k:k + 2]) for k in range(0, len(n), 2)]) for i, n in y["p"]]} for y in p["yuz"]]
    return v


# ---------------- tasarım ----------------
def oku(d):
    """Dışarıdan gelen tasarım → denetlenmiş kopya. Yanlışsa ValueError (ekrana yazılır)."""
    if not isinstance(d, dict) or d.get("zemin") not in ZEMIN or not isinstance(d.get("katman"), list):
        raise ValueError("Tasarım okunamadı.")
    if len(d["katman"]) > EN_COK_KATMAN:
        raise ValueError(f"En çok {EN_COK_KATMAN} desen konur.")
    out = []
    for k in d["katman"]:
        if not isinstance(k, dict) or not isinstance(k.get("desen"), str) or k["desen"] not in DESEN or not isinstance(k.get("renk"), str) or k["renk"] not in RENK:
            raise ValueError("Tasarım okunamadı.")
        ad, yerler, ayar = DESEN[k["desen"]]
        if k["renk"] == d["zemin"]:
            raise ValueError(f"{ad} zeminle aynı renkte, görünmez. Başka bir renk seç.")
        y = {"desen": k["desen"], "renk": k["renk"]}
        if yerler:
            y["yer"] = k.get("yer", yerler[0])
            if y["yer"] not in yerler:
                raise ValueError("Tasarım okunamadı.")
        for a, (lo, hi, ilk) in ayar.items():
            s = k.get(a, ilk)
            if isinstance(s, bool) or not isinstance(s, (int, float)) or not lo <= s <= hi:
                raise ValueError(f"{ad}: değer {lo} ile {hi} arasında olmalı.")
            y[a] = int(s) if a == "no" else float(s)
        out.append(y)
    if sum(k["renk"] == "kirmizi" for k in out) > 1:
        raise ValueError("Kırmızı tek vurgudur: yalnız bir desende kullanılır.")
    if d["zemin"] == "yok" and not out:
        raise ValueError("Zemin ya da en az bir desen seç.")
    return {"zemin": d["zemin"], "katman": out}


def _vurus(p, q, en, bakis, m):
    """p–q çizgisi en kalınlığında, bakış yönünde sonsuz prizma. m: düzlemdeki kayma."""
    A, B, _ = BAKIS[bakis]
    L = math.dist(p, q)
    dx, dy = (q[0] - p[0]) / L, (q[1] - p[1]) / L
    H = []
    for (a, b), s in (((dx, dy), dx * q[0] + dy * q[1] + en / 2), ((-dx, -dy), -(dx * p[0] + dy * p[1]) + en / 2),
                      ((-dy, dx), -dy * p[0] + dx * p[1] + en / 2), ((dy, -dx), dy * p[0] - dx * p[1] + en / 2)):
        H.append((tuple(a * i + b * j for i, j in zip(A, B)), s + a * m[0] + b * m[1]))
    return H


def _yazi(metin, h, bakis, m, kalin=.15):
    boy = sum(EN.get(c, 1.02) for c in metin) - .24
    x, out = -boy / 2, []
    for c in metin:
        for cizgi in HARF[c]:
            for p, q in zip(cizgi, cizgi[1:]):
                out.append(_vurus(((x + p[0]) * h, (p[1] - .5) * h), ((x + q[0]) * h, (q[1] - .5) * h), kalin * h, bakis, m))
        x += EN.get(c, 1.02)
    return out


def prizmalar(k):
    """Desen → [(bakış yönü ya da None, yarı uzaylar)]"""
    d, out = k["desen"], []
    if d == "serit":
        en, ara = k["en"], k["ara"]
        for m in ([k["x"]] if ara <= 0 else [k["x"] - (en + ara) / 2, k["x"] + (en + ara) / 2]):
            out.append((None, [((1, 0, 0), m + en / 2), ((-1, 0, 0), en / 2 - m)]))
        return out
    if d == "kusak":
        return [(None, [((0, 1, 0), k["ust"])])]
    for yer in {"iki": ("sol", "sag"), "kaput": ("ust",), "kuyruk": ("ust",)}.get(k["yer"], (k["yer"],)):
        yon = BAKIS[yer][2]
        z = k["z"]
        orta = (0.0, z) if yer == "ust" else ((-z, YAN_Y) if yer == "sol" else (z, YAN_Y))
        if d == "egik":                                      # ön kenar üstte öne yatık: ///
            for i in (-1, 0, 1):
                c, e = z + i * (k["en"] + k["ara"]), 0.45    # e: yatıklık (kart baskısındaki çizgiyle aynı yön)
                if yer == "ust":                             # kaputta ok gibi: orta çizgiden iki yana geriye iner
                    for s in (1, -1):
                        out.append((yon, [((s * e, 0, 1), c + k["en"] / 2), ((-s * e, 0, -1), k["en"] / 2 - c), ((-s, 0, 0), 0.0)]))
                else:
                    out.append((yon, [((0, -e, 1), c - e * YAN_Y + k["en"] / 2), ((0, e, -1), k["en"] / 2 - c + e * YAN_Y)]))
        else:
            out += [(yon, h) for h in _yazi("ZIFYR" if d == "yazi" else str(k["no"]), k["boy"], yer, orta)]
    return out


# üstten bakan desen yalnız kendi panelinde kalır
PANELDE = {"kaput": ("body_hood_nose", "body_hood"), "kuyruk": ("body_airbrake",)}


def _stop(v):
    """Kırmızı folyonun giremediği silindir: STOP düğmesi tek kırmızı kalsın."""
    m, d, r = v["stop"]["yer"], v["stop"]["yon"], v["stop"]["kirmizi_mm"]
    a = _carp(d, (1, 0, 0))
    L = math.sqrt(_nokta(a, a))
    a = tuple(x / L for x in a)
    b = _carp(d, a)
    H = []
    for i in range(16):
        c, s = math.cos(math.pi * i / 8), math.sin(math.pi * i / 8)
        q = tuple(c * x + s * y for x, y in zip(a, b))
        H.append((q, _nokta(q, m) + r))
    return H


def uygula(t):
    """Denetlenmiş tasarım → [{"renk", "ad", "yuz": [(panel, yüz no, [(üçgen no, çokgen)])]}]; ilk öğe zemindir (varsa)."""
    v, film = veri(), []
    stop = _stop(v)
    if t["zemin"] != "yok":
        film.append({"renk": t["zemin"], "ad": "Zemin", "yuz": [(ad, i, y["p"]) for ad, p in v["panel"].items() for i, y in enumerate(p["yuz"])]})
    for k in t["katman"]:
        P, izin, yuz = prizmalar(k), PANELDE.get(k.get("yer")), []
        for ad, p in v["panel"].items():
            if izin and ad not in izin:
                continue
            for i, y in enumerate(p["yuz"]):
                inen, parca = {}, []
                for ti, c in y["p"]:
                    if ti not in inen:
                        u = y["u"][ti]
                        inen[ti] = [u.indir(h) for yon, h in P if yon is None or _nokta(u.n, yon) > 0.35], u.indir(stop) if k["renk"] == "kirmizi" else None
                    H, s = inen[ti]
                    kalan = [c]
                    for h in H:
                        yeni = []
                        for q in kalan:
                            ic, dis = dz.ayir(q, h)
                            if ic:
                                parca += [(ti, x) for x in (dz.cikar([ic], s) if s else [ic])]
                            yeni += dis
                        kalan = yeni
                if parca and (tut := dz.ayikla([c for _, c in parca], 12.0, 0.8)):
                    yuz.append((ad, i, [parca[j] for j in tut]))
        film.append({"renk": k["renk"], "ad": DESEN[k["desen"]][0], "yuz": yuz})
    return film


def alan_cm2(f):
    return sum(dz.alan(c) for _, _, p in f["yuz"] for _, c in p) / 100


def onizleme(t):
    """3B ekran için: her folyonun üçgenleri (mm, düz liste), alanı ve modeldeki rengi."""
    v, out = veri(), []
    for no, f in enumerate(uygula(t)):
        x = []
        for ad, i, parca in f["yuz"]:
            U = v["panel"][ad]["yuz"][i]["u"]
            for ti, c in parca:
                u = U[ti]
                q = [[round(a + n * (0.25 + 0.2 * no), 2) for a, n in zip(u.uzay(p), u.n)] for p in c]      # üst üste folyolar titremesin
                for a, b in zip(q[1:], q[2:]):
                    x += q[0] + a + b
        out.append({"renk": f["renk"], "hex": RENK[f["renk"]][1], "ad": f["ad"], "cm2": round(alan_cm2(f)), "bos": not x, "xyz": x})
    return out


# ---------------- kesim sayfaları ----------------
A4 = (210.0, 297.0)
SOL, UST, ALT = 14.0, 20.0, 34.0                             # sayfa payı; altta ve solda denetim çizgisi
ARA = 5.0
BINDIRME = 4.0


def _sigar(p):
    x0, y0, x1, y1 = dz._kutu(p)
    w, h = x1 - x0, y1 - y0
    return any(a <= A4[0] - 2 * SOL and b <= A4[1] - UST - 5 - ALT for a, b in ((w, h), (h, w)))


def sigdir(parca, kilavuz):
    """Sayfaya sığmayan yüz uzun kenarının ortasından ikiye bölünür; iki yarı BINDIRME mm üst üste biner."""
    nok = [q for c in (kilavuz or parca) for q in c]
    if _sigar(nok):
        return [(parca, kilavuz)]
    x0, y0, x1, y1 = dz._kutu(nok)
    a, b, m = (1, 0, (x0 + x1) / 2) if x1 - x0 > y1 - y0 else (0, 1, (y0 + y1) / 2)
    yari = [[[k for c in liste if len(k := dz.kes(c, H)) > 2 and dz.alan(k) > 1e-6] for liste in (parca, kilavuz)] for H in ((a, b, m + BINDIRME / 2), (-a, -b, BINDIRME / 2 - m))]
    if not all(_sigar([q for c in (k or p) for q in c]) for p, k in yari if p):
        raise RuntimeError("Panel yüzü iki A4’e sığmıyor.")
    return [(p, k) for p, k in yari if p]


def yerlestir(parca, kilavuz, ad):
    """→ (en, boy, ad, kesim halkaları, kılavuz halkaları); sayfada y aşağı. Enine sığmayan çeyrek tur DÖNER, aynalanmaz."""
    tum, kil = dz.cevre(parca), dz.cevre(kilavuz) if kilavuz else []
    x0, y0, x1, y1 = dz._kutu([q for h in (kil or tum) for q in h])
    w, h = x1 - x0, y1 - y0
    dik = w > A4[0] - 2 * SOL or h > A4[1] - UST - 5 - ALT
    cevir = lambda q: [(y - y0, x - x0) if dik else (x - x0, y1 - y) for x, y in q]      # noqa: E731
    return (h, w) + (ad, [cevir(q) for q in tum], [cevir(q) for q in kil]) if dik else (w, h, ad, [cevir(q) for q in tum], [cevir(q) for q in kil])


def sayfalar(t):
    """Kesim sayfaları: [{"baslik", "cizim": [(tür, …)]}]. Türler: kes (kapalı halka), kilavuz (halka), cizgi, yazi. Birim mm, sol üstten."""
    v, out = veri(), []
    for no, f in enumerate(uygula(t)):
        kutular = []
        for ad, i, parca in f["yuz"]:
            y = v["panel"][ad]["yuz"][i]
            n = len(v["panel"][ad]["yuz"])
            bas = v["panel"][ad]["ad"] + (f" {i + 1}/{n}" if n > 1 else "")
            bol = sigdir([c for _, c in parca], [] if f["ad"] == "Zemin" else [c for _, c in y["p"]])
            for no2, (tum, kil) in enumerate(bol):
                kutular.append(yerlestir(tum, kil, bas + (f", {'AB'[no2]} parçası" if len(bol) > 1 else "")))
        kutular.sort(key=lambda k: (-k[1], -k[0], k[2]))
        raf = []                                             # [sayfa, y, boy, dolu en]
        yer = []
        for w, h, *_ in kutular:
            en = max(w, 34.0)                                # adı da sığsın
            r = next((r for r in raf if r[2] >= h and r[3] + en <= A4[0] - 2 * SOL), None)
            if r is None:
                s, y = (raf[-1][0], raf[-1][1] + raf[-1][2] + ARA + 5) if raf else (0, UST + 5)
                if y + h > A4[1] - ALT:
                    s, y = s + 1, UST + 5
                r = [s, y, h, 0.0]
                raf.append(r)
            yer.append((r[0], SOL + r[3], r[1]))
            r[3] += en + ARA
        adet = max((s for s, _, _ in yer), default=-1) + 1
        for s in range(adet):
            bas = f"{no + 1}. folyo, {RENK[f['renk']][0].lower()}: {f['ad']}"
            c = [("yazi", SOL, 12, 4.2, bas), ("yazi", A4[0] - SOL - 24, 12, 3.2, f"Sayfa {s + 1} / {adet}")]
            for (sn, x, y), (w, h, ad, tum, kil) in zip(yer, kutular):
                if sn == s:
                    c.append(("yazi", x, y - 1.5, 2.8, ad))
                    c += [("kilavuz", [(x + a, y + b) for a, b in q]) for q in kil] + [("kes", [(x + a, y + b) for a, b in q]) for q in tum]
            out.append({"baslik": bas, "cizim": c + denetim()})
    return out


def denetim():
    """100 mm'lik iki çizgi: yazıcı enine ve boyuna ayrı ayrı küçültebilir."""
    y, x = A4[1] - 14.0, 6.0
    c = [("cizgi", SOL, y, SOL + 100, y), ("cizgi", x, A4[1] - 114.0, x, A4[1] - 14.0)]
    c += [("cizgi", a, y - 2, a, y + 2) for a in (SOL, SOL + 100)] + [("cizgi", x - 2, b, x + 2, b) for b in (A4[1] - 114.0, A4[1] - 14.0)]
    return c + [("yazi", SOL + 104, y + 1.2, 3.4, "Yatay ve dikey çizgi 100 mm olmalı."), ("yazi", SOL, y - 5, 2.8, "%100 ölçekle bas. Dolu çizgiden kes; kesikli çizgi yalnız panelin yeridir.")]


def _ters(p):
    return " ".join(f"{x:.3f},{y:.3f}" for x, y in p)


def svg(s):
    k = {t: [q for q in s["cizim"] if q[0] == t] for t in ("kes", "kilavuz", "cizgi", "yazi")}
    kac = lambda m: m.replace("&", "&amp;").replace("<", "&lt;")      # noqa: E731
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" lang="tr" width="210mm" height="297mm" viewBox="0 0 210 297"><title>{kac(s["baslik"])}</title>',
        '<g id="kilavuz" fill="none" stroke="#888" stroke-width="0.15" stroke-dasharray="2 1.5">', *(f'<polygon points="{_ters(q[1])}"/>' for q in k["kilavuz"]), "</g>",
        '<g id="kesim" fill="none" stroke="#000" stroke-width="0.15" stroke-linejoin="round">', *(f'<polygon points="{_ters(q[1])}"/>' for q in k["kes"]), "</g>",
        '<g id="olcu" stroke="#000" stroke-width="0.25">', *(f'<line x1="{q[1]:g}" y1="{q[2]:g}" x2="{q[3]:g}" y2="{q[4]:g}"/>' for q in k["cizgi"]), "</g>",
        '<g id="yazi" fill="#333" font-family="Helvetica, Arial, sans-serif">', *(f'<text x="{q[1]:g}" y="{q[2]:g}" font-size="{q[3]:g}">{kac(q[4])}</text>' for q in k["yazi"]), "</g></svg>", ""])


TURKCE = {"ğ": ("gbreve", 1), "Ğ": ("Gbreve", 2), "ı": ("dotlessi", 3), "İ": ("Idotaccent", 4), "ş": ("scedilla", 5), "Ş": ("Scedilla", 6)}


def pdf(sayfa, baslik="Zifyr kaplama şablonu"):
    """Çok sayfalı, gerçek ölçülü A4 PDF (vektör). Yazıcı penceresi %100 önerir."""
    K = 72 / 25.4
    P = lambda x, y: f"{x * K:.4f} {(A4[1] - y) * K:.4f}"      # noqa: E731
    nesne = [None, None, None, b"<< /Title <" + ("\ufeff" + baslik).encode("utf-16-be").hex().encode() + b"> >>"]
    kid = []
    for s in sayfa:
        o = []
        for q in s["cizim"]:
            if q[0] in ("kes", "kilavuz"):
                o.append(("0 G [] 0 d" if q[0] == "kes" else ".55 G [5.67 4.25] 0 d") + " .4252 w " + " ".join(P(*p) + (" l" if i else " m") for i, p in enumerate(q[1])) + " s")
            elif q[0] == "cizgi":
                o.append(f"0 G [] 0 d .7087 w {P(q[1], q[2])} m {P(q[3], q[4])} l S")
            else:
                m = b"".join(bytes([TURKCE[c][1]]) if c in TURKCE else c.encode("cp1252") for c in q[4])
                o.append(f"BT .2 g /F1 {q[3] * K:.3f} Tf {P(q[1], q[2])} Td <{m.hex()}> Tj ET")
        ic = zlib.compress("\n".join(o).encode())
        n = len(nesne) + 1
        kid.append(f"{n} 0 R")
        nesne.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {A4[0] * K:.4f} {A4[1] * K:.4f}] /Contents {n + 1} 0 R /Resources << /Font << /F1 3 0 R >> >> >>".encode())
        nesne.append(b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(ic) + ic + b"\nendstream")
    fark = " ".join(f"/{ad}" for ad, _ in TURKCE.values())
    nesne[0] = b"<< /Type /Catalog /Pages 2 0 R /ViewerPreferences << /PrintScaling /None >> /Lang (tr) >>"
    nesne[1] = f"<< /Type /Pages /Kids [{' '.join(kid)}] /Count {len(kid)} >>".encode()
    nesne[2] = f"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding << /Type /Encoding /BaseEncoding /WinAnsiEncoding /Differences [1 {fark}] >> >>".encode()
    cik, yer = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n", []
    for i, n in enumerate(nesne, 1):
        yer.append(len(cik))
        cik += b"%d 0 obj\n" % i + n + b"\nendobj\n"
    x = len(cik)
    cik += b"xref\n0 %d\n0000000000 65535 f \n" % (len(nesne) + 1) + b"".join(b"%010d 00000 n \n" % y for y in yer)
    return cik + b"trailer << /Size %d /Root 1 0 R /Info 4 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(nesne) + 1, x)


def zipla(sayfa):
    """Sayfa başına bir SVG, tek zip."""
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for i, s in enumerate(sayfa, 1):
            z.writestr(f"zifyr-kaplama-{i:02d}.svg", svg(s))
    return b.getvalue()


if __name__ == "__main__":
    import argparse
    import sys
    ap = argparse.ArgumentParser(description="Kaplama tasarımından 1:1 kesim şablonu")
    ap.add_argument("tasarim", nargs="?", help="tasarım dosyası (JSON); yoksa örnek tasarım")
    ap.add_argument("--cikti", default="zifyr-kaplama", help="dosya adı (.pdf ve .zip eklenir)")
    a = ap.parse_args()
    try:
        t = oku(json.loads(Path(a.tasarim).read_text(encoding="utf-8")) if a.tasarim else ORNEK)
    except (OSError, ValueError) as h:
        sys.exit(f"Tasarım açılamadı: {h}")
    s = sayfalar(t)
    Path(a.cikti + ".pdf").write_bytes(pdf(s))
    Path(a.cikti + ".zip").write_bytes(zipla(s))
    print(f"{a.cikti}.pdf: {len(s)} sayfa; {a.cikti}.zip: aynı sayfalar SVG")
