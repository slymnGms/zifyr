#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Kaplama stüdyosunun panel verisi: 3D modelin dış kabuğu → düz açılmış, kapatılamaz yerleri çıkarılmış folyo yüzleri (sanal-garaj.md).

    /usr/bin/python3 -B tools/kaplama_panel.py            pi/static/kaplama-panel.json   (numpy ve node ister)
    /usr/bin/python3 -B tools/kaplama_panel.py --resim x.png   ayrıca denetim resmi (Pillow ister)

Model değişince yeniden çalıştırılır. Şablon ve ekran yalnız bu dosyayı okur; Pi'de numpy gerekmez.

Kaynak assets/model/zifyr_v3.glb: Blender v3 gövdesinin kendisi, dış yüz `mat_body`. Sensör, kamera, ışık ve hava ağızları modelde
gerçek deliktir. Yine de her biri ayrıca payıyla çıkarılır: folyonun kenarı ağza sarkmasın.
Açma: üçgenler ortak kenarından yana yatırılır, köşe TUT mm'den çok kayacaksa ya da parçalar üst üste binecekse yeni yüz başlar.
Kalan küçük fark kenarlara yayılır; en büyük kenar farkı dosyaya yazılır (en_cok_kayma_mm). Çerçeve modelinkidir: x sol, y yukarı, z burun; mm."""
import argparse
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "pi"))
import duzlem as dz                                          # noqa: E402

CIKTI = KOK / "pi" / "static" / "kaplama-panel.json"
MODEL = KOK / "assets" / "model"
KENAR, AGIZ = 1.5, 2.5                                       # mm: panel kenarından ve ağızdan içeri pay
TUT = 1.2                                                    # mm: açarken köşe bundan çok kayarsa yeni yüz başlar; kalan fark kenarlara yayılır (gevset)
EN_AZ_ALAN, EN_AZ_EN = 250.0, 8.0                            # bundan küçük yüz kesilmez (folyo tutmaz)
IGNE = 0.01                                                  # mm²: çizgi gibi üçgen yalnız komşuluğu tamamlar
BUK = math.cos(math.radians(80))                             # bundan keskin kenar bükülmez, orada yeni yüz başlar
STOP_KIRMIZI = 25.0                                          # mm: kırmızı folyo STOP düğmesine bundan yakın olamaz (kaplama.md, söküm kolu gerekçesi)
PANEL = {                                                    # ekrandaki adı
    "body_hood_nose": "Burun kaputu", "body_hood": "Orta kaput", "body_deck": "Arka güverte", "body_airbrake": "Hava freni paneli", "body_nose_L": "Sol ön çamurluk",
    "body_nose_R": "Sağ ön çamurluk", "body_side_L": "Sol yan", "body_side_R": "Sağ yan", "body_haunch_L": "Sol arka çamurluk", "body_haunch_R": "Sağ arka çamurluk",
    "body_bumper_F": "Ön tampon", "body_bumper_FL": "Sol ön köşe", "body_bumper_FR": "Sağ ön köşe", "body_bumper_R": "Arka tampon", "body_bumper_RL": "Sol arka köşe",
    "body_bumper_RR": "Sağ arka köşe", "body_service_R": "Arka servis kapağı", "body_tail_C": "Kuyruk rafı", "body_tail_L": "Sol kuyruk", "body_tail_R": "Sağ kuyruk",
    "body_charge_flap": "Şarj kapağı", "fin_L": "Sol yüzgeç", "fin_R": "Sağ yüzgeç"}
ISIK = {"v": "Ön ışık bandı", "intake": "Burun altı ışığı", "hood": "Kaput ışıkları", "gill": "Yan ışıklar", "sill": "Eşik ışığı", "fin": "Yüzgeç ışığı", "tail": "Arka ışık bandı"}


def cevir(q, v):
    u, w = np.array(q[:3]), q[3]
    t = 2 * np.cross(u, v)
    return v + w * t + np.cross(u, t)


def oku():
    with tempfile.TemporaryDirectory() as k:
        c = Path(k) / "a.json"
        subprocess.run(["node", str(KOK / "tools" / "kaplama_ac.cjs"), str(MODEL / "zifyr_v3.glb"), str(c), "^(body_|fin_[LR]$|cam_glass|win_gun)"], check=True)
        return json.loads(c.read_text())


def kabuk(n, mat):
    """Bir parçanın mat malzemeli yüzeyi: (köşeler mm, üçgenler); aynı yerdeki köşeler birleşik."""
    V, T, no = [], [], {}
    for p in n["p"]:
        if mat and p["mat"] != mat:
            continue
        v = (cevir(n["r"], np.array(p["v"]).reshape(-1, 3)) + n["t"]) * 10
        ix = []
        for q in v:
            k = tuple(np.round(q / 0.1).astype(int))
            if k not in no:
                no[k] = len(V)
                V.append(q)
            ix.append(no[k])
        for i in range(0, len(p["t"]), 3):
            t = tuple(ix[a] for a in p["t"][i:i + 3])
            if len(set(t)) == 3:
                T.append(t)
    return np.array(V), T


def kenarlar(T):
    E = {}
    for i, t in enumerate(T):
        for a, b in zip(t, t[1:] + t[:1]):
            E.setdefault((min(a, b), max(a, b)), []).append(i)
    return E


def halkalar(E):
    adj, gor, L = {}, set(), []
    for (a, b), ts in E.items():
        if len(ts) == 1:
            adj.setdefault(a, []).append(b)
            adj.setdefault(b, []).append(a)
    for s in adj:
        if s in gor:
            continue
        yol, u = [s], s
        gor.add(s)
        while v := next((x for x in adj[u] if x not in gor), None):
            yol.append(v)
            gor.add(v)
            u = v
        L.append(yol)
    return L


def dis_cevre(V, T, H):
    """Her ayrı parçanın en büyük halkası dış çevredir, ötekiler deliktir. Dönüş: dış halkaların sıra no'ları."""
    ata = list(range(len(V)))

    def kok(i):
        while ata[i] != i:
            ata[i] = ata[ata[i]]
            i = ata[i]
        return i
    for a, b, c in T:
        ata[kok(a)] = ata[kok(b)] = kok(c)
    en = {}
    for i, h in enumerate(H):
        k, b = kok(h[0]), np.ptp(V[h], 0).sum()
        if k not in en or b > en[k][0]:
            en[k] = (b, i)
    return {i for _, i in en.values()}


def silindir(m, d, r, n=16, once=14, sonra=30):
    """m merkezli, d yönünde bakan, r yarıçaplı bölge: yarı uzaylar [(normal, sınır)]. Çokgen dairenin dışındadır, r'den hiç vermez."""
    d = d / np.linalg.norm(d)
    a = np.cross(d, [0, 1, 0] if abs(d[1]) < 0.9 else [1, 0, 0])
    a /= np.linalg.norm(a)
    b = np.cross(d, a)
    H = [(d, d @ m + sonra), (-d, -(d @ m) + once)]
    for i in range(n):
        q = a * math.cos(2 * math.pi * i / n) + b * math.sin(2 * math.pi * i / n)
        H.append((q, q @ m + r))
    return H


def kutu(m, eksen, yari):
    return [(s * e, s * (e @ m) + y) for e, y in zip(eksen, yari) for s in (1, -1)]


def don(q, v):
    return cevir(q, np.array(v, float))


def yasaklar(ham, panel):
    """Kapatılamaz yerler: [(tür, ad, yarı uzaylar, denetim noktaları, bakış yönü)]"""
    j = json.loads((MODEL / "zifyr_v3.json").read_text(encoding="utf-8"))
    out = []
    halka = [V[h] for V, T, E, H in panel.values() for h in H]
    for ad, n in sorted(j["points"].items()):
        if ad.startswith("park_"):
            m, d = np.array(n["p"]) * 10, np.array(n["d"])
            r = 0.0
            for h in halka:
                c = h.mean(0) - m
                if np.linalg.norm(c) < 14 and len(h) > 40 and np.ptp(h, 0).max() < 30:
                    q = h - m
                    r = max(r, np.linalg.norm(q - np.outer(q @ d, d), axis=1).max())
            assert 7 < r < 16, (ad, r)
            cev = silindir(m, d, r)
            nok = [m] + [m + e * r * 0.93 for e, _ in cev[2:]]
            out.append(("sensor", f"Park sensörü {ad[5:]}", silindir(m, d, r + AGIZ), nok, d))
    for ad, isim, yon in (("cam_glass_front", "Ön kamera", 1), ("cam_glass_rear", "Arka kamera", -1), ("win_gun", "Burun penceresi (nişan, kızılötesi)", 1)):
        V, _ = kabuk(ham[ad], None)
        lo, hi = V.min(0), V.max(0)
        m, y = (lo + hi) / 2, (hi - lo) / 2
        nok = [m] + [m + np.array([a * y[0] * 0.9, b * y[1] * 0.9, 0]) for a in (-1, 1) for b in (-1, 1)]
        out.append(("kamera" if "cam" in ad else "pencere", isim, kutu(m, np.eye(3), (y[0] + AGIZ, y[1] + AGIZ, 14)), nok, np.array([0.0, 0, yon])))
    # ışık: art arda gelen pikseller tek kutuda toplanır (eğriyse yeni kutu)
    px = {}
    for p in j["led"]["px"]:
        px.setdefault((p[1], p[2], p[3]), []).append(p)
    for (b, yan, _), L in sorted(px.items()):
        L.sort(key=lambda p: p[4])
        grup = []
        for p in L:
            m, q = np.array(p[6:9]) * 10, p[9:13]
            e = [don(q, v) for v in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]
            y = (p[13] * 5.0, p[14] * 5.5)
            if grup:
                g = grup[-1]
                f = m - g["m"][0]
                if abs(e[0] @ g["e"][0]) > 0.998 and e[2] @ g["e"][2] > 0.998 and np.linalg.norm(f - g["e"][0] * (f @ g["e"][0])) < 0.5 and np.linalg.norm(m - g["m"][-1]) < 12:
                    g["m"].append(m)
                    continue
            grup.append({"m": [m], "e": e, "y": y})
        for g in grup:
            t = [(m - g["m"][0]) @ g["e"][0] for m in g["m"]]
            m, boy = g["m"][0] + g["e"][0] * (min(t) + max(t)) / 2, (max(t) - min(t)) / 2
            out.append(("isik", ISIK[b], kutu(m, g["e"], (boy + g["y"][0] + AGIZ, g["y"][1] + AGIZ, 7)), g["m"], g["e"][2]))
    # kalan delikler: hava ağızları, STOP düğmesi, yüzgeç tabanı… Hepsi zaten deliktir; adı ve denetim noktası yazılır
    for pad, (V, T, E, H) in panel.items():
        dis = dis_cevre(V, T, H)
        for i, h in enumerate(H):
            if i in dis:
                continue
            c, L = V[h].mean(0), V[h]
            if any(np.linalg.norm(c - y[3][0]) < 14 for y in out if y[0] in ("sensor", "kamera", "pencere")):
                continue
            nrm = sum((np.cross(L[i] - c, L[(i + 1) % len(L)] - c) for i in range(len(L))), np.zeros(3))
            if np.linalg.norm(nrm) < 30:                      # yarık değil, kırıntı
                continue
            nrm /= np.linalg.norm(nrm)
            nrm = nrm if nrm @ (c - np.array([0, 40, 0])) > 0 else -nrm
            tur = ("dugme", "STOP düğmesi") if pad == "body_deck" else ("govde", "Yüzgeç tabanı") if "haunch" in pad and len(h) > 30 else ("hava", "Hava ağzı")
            nok = [c] + [c + (q - c) * 0.6 for q in L[:: max(1, len(L) // 8)]]
            # içbükey (ok biçimli) ağızda orta nokta sacın üstüne düşer: yalnız gerçekten deliğin içindekiler sınanır
            a = np.cross(nrm, [1.0, 0, 0] if abs(nrm[0]) < 0.8 else [0, 1.0, 0])
            a /= np.linalg.norm(a)
            b = np.cross(nrm, a)
            hd = [((q - c) @ a, (q - c) @ b) for q in L]
            nok = [q for q in nok + [(L[i] + L[(i + 1) % len(L)]) / 2 + w * 1.0 for i in range(len(L)) for w in (a, -a, b, -b)] if dz.icinde(((q - c) @ a, (q - c) @ b), hd)][:16]
            assert nok, pad
            out.append((*tur, None, nok, nrm))
    return out


def yatir(a2, b2, A, B, C):
    """AB kenarı düzlemde a2–b2'dir; C'nin düzlemdeki yeri (kenarın solunda)."""
    ab = B - A
    L = np.linalg.norm(ab)
    x = (C - A) @ ab / L
    y = np.linalg.norm(C - A - ab / L * x)
    e = (b2 - a2) / np.linalg.norm(b2 - a2)
    return a2 + e * x + np.array([-e[1], e[0]]) * y


def biner(p, L):
    for q in L:
        x = [tuple(u) for u in p]
        for (x0, y0), (x1, y1) in zip(q, q[1:] + q[:1]):
            x = dz.kes(x, (y1 - y0, x0 - x1, (y1 - y0) * x0 - (x1 - x0) * y0))
            if not x:
                break
        if x and dz.alan(x) > 0.02:
            return True
    return False


def ac(V, T, E):
    """Üçgenleri düz yüzlere ayırır: [(üçgen no'ları, {köşe: (u, v)} her üçgen için)]"""
    N = np.array([np.cross(V[b] - V[a], V[c] - V[a]) for a, b, c in T])
    A = np.linalg.norm(N, axis=1) / 2
    N = N / np.maximum(2 * A[:, None], 1e-12)
    kalan, yuz = {i for i in range(len(T)) if A[i] > IGNE}, []
    while kalan:
        s = max(kalan, key=lambda i: A[i])
        a, b, c = T[s]
        u = {a: np.zeros(2), b: np.array([np.linalg.norm(V[b] - V[a]), 0.0])}
        u[c] = yatir(u[a], u[b], V[a], V[b], V[c])
        ic, ser = {s}, [[tuple(u[k]) for k in T[s]]]
        kalan.discard(s)
        aday = [s]
        while aday:
            i = max(aday, key=lambda k: A[k])
            ilerle = False
            t = T[i]
            for a, b in sorted(zip(t, t[1:] + t[:1]), key=lambda e: -np.linalg.norm(V[e[0]] - V[e[1]])):
                for k in E[min(a, b), max(a, b)]:
                    if k not in kalan or N[i] @ N[k] < BUK:
                        continue
                    c = next(x for x in T[k] if x not in (a, b))
                    yer = yatir(u[b], u[a], V[b], V[a], V[c])            # komşu üçgen ortak kenarı ters yönde gezer
                    if c in u and np.linalg.norm(u[c] - yer) > TUT:
                        continue
                    y = {a: u[a], b: u[b], c: u.get(c, yer)}
                    p = [tuple(y[x]) for x in T[k]]
                    if dz.alan(p) <= 1e-4 or biner(p, ser):
                        continue
                    u[c] = y[c]
                    ic.add(k)
                    ser.append(p)
                    kalan.discard(k)
                    aday.append(k)
                    ilerle = True
            if not ilerle:
                aday.remove(i)
        yuz.append((sorted(ic), gevset(V, T, sorted(ic), u)))
    return yuz


def gevset(V, T, ic, u, tur=400):
    """Kaportanın hafif bombesi düz açılınca kalan farkı bütün kenarlara eşit yayar: her kenar kendi gerçek boyuna çekilir."""
    ad = {k: i for i, k in enumerate(u)}
    K = np.array(sorted({(min(ad[a], ad[b]), max(ad[a], ad[b])) for t in ic for a, b in zip(T[t], T[t][1:] + T[t][:1])}))
    kim = list(u)
    P = np.array([u[k] for k in kim], float)
    L = np.array([np.linalg.norm(V[kim[a]] - V[kim[b]]) for a, b in K])
    if np.max(np.abs(np.linalg.norm(P[K[:, 0]] - P[K[:, 1]], axis=1) - L)) < 0.05:
        return u
    say = np.maximum(np.bincount(K.ravel(), minlength=len(P)), 1)[:, None]
    for _ in range(tur):
        f = P[K[:, 1]] - P[K[:, 0]]
        b = np.maximum(np.linalg.norm(f, axis=1), 1e-9)
        d = f * ((b - L) / b / 2)[:, None]
        t = np.zeros_like(P)
        np.add.at(t, K[:, 0], d)
        np.add.at(t, K[:, 1], -d)
        P += t / say * 1.6
    y = {k: P[i] for i, k in enumerate(kim)}
    ters = [t for t in ic if dz.alan([tuple(y[k]) for k in T[t]]) <= 0]
    if sum(np.linalg.norm(np.cross(V[T[t][1]] - V[T[t][0]], V[T[t][2]] - V[T[t][0]])) / 2 for t in ters) > 2:      # kıymık dönerse atılır, gerçek yüz dönerse gevşetme geri alınır
        return u
    return y


def uydur(uv, xyz):
    """Düzlemden uzaya geçiş: xyz = M·(u, v, 1)"""
    return np.linalg.solve(np.column_stack([uv, np.ones(3)]), xyz).T


def dogrult(P):
    """Yüzü kendi en uzun kutusuna döndürür: sayfaya az yer kaplasın. Dönüş: 2×2 dönme."""
    en = None
    for k in range(0, 180, 3):
        c, s = math.cos(math.radians(k)), math.sin(math.radians(k))
        R = np.array([[c, -s], [s, c]])
        w, h = np.ptp(P @ R.T, 0)
        if en is None or w * h < en[0] - 1e-6:
            en = (w * h, R if w >= h else np.array([[0, -1], [1, 0]]) @ R)
    return en[1]


def uret():
    ham = oku()
    panel = {}
    for ad in PANEL:
        V, T = kabuk(ham[ad], "mat_body")
        E = kenarlar(T)
        panel[ad] = (V, T, E, halkalar(E))
    yasak = yasaklar(ham, panel)
    cik, toplam, kaplanan, kayma = {}, 0.0, 0.0, 0.0
    for ad, (V, T, E, H) in panel.items():
        dis = {k for i in dis_cevre(V, T, H) for k in H[i]}
        toplam += sum(np.linalg.norm(np.cross(V[b] - V[a], V[c] - V[a])) / 2 for a, b, c in T)
        yuzler, hepsi, pk = [], ac(V, T, E), 0.0
        buyuk = {i for ts, u in hepsi for i in ts if sum(dz.alan([tuple(u[k]) for k in T[t]]) for t in ts) >= EN_AZ_ALAN}
        igne = set(range(len(T))) - {i for ts, _ in hepsi for i in ts}
        for ts, u in hepsi:
            if ts[0] not in buyuk:
                continue
            R = dogrult(np.array([u[k] for t in ts for k in T[t]]))
            u = {k: R @ q for k, q in u.items()}
            s0 = np.min([u[k] for t in ts for k in T[t]], 0)
            u = {k: q - s0 for k, q in u.items()}
            serit = []                                       # panel kenarı ve ağız payı
            for i in ts:
                for a, b in zip(T[i], T[i][1:] + T[i][:1]):
                    e = E[min(a, b), max(a, b)]
                    fark = abs(np.linalg.norm(u[a] - u[b]) - np.linalg.norm(V[a] - V[b]))
                    kayma, pk = max(kayma, fark), max(pk, fark)
                    if len(e) == 1 or any(x not in buyuk and x not in igne for x in e):
                        pay = KENAR if a in dis or b in dis or len(e) > 1 else AGIZ
                        d = (u[b] - u[a]) / np.linalg.norm(u[b] - u[a])
                        n = np.array([-d[1], d[0]])
                        serit.append([(*d, d @ u[b] + pay), (*-d, -(d @ u[a]) + pay), (*n, n @ u[a] + pay), (*-n, -(n @ u[a]) + pay)])
            ucgen, parca = [], []
            for i in ts:
                uv, xyz = np.array([u[k] for k in T[i]]), np.array([V[k] for k in T[i]])
                if dz.alan([tuple(q) for q in uv]) < IGNE:
                    continue
                M, P = uydur(uv, xyz), [[tuple(q) for q in uv]]
                H2 = [[(*(n @ M[:, :2]), c - n @ M[:, 2]) for n, c in y[2]] for y in yasak if y[2] and np.min(np.linalg.norm(np.array(y[3])[:, None] - xyz[None], axis=2)) < 400]
                for h in H2 + serit:
                    P = dz.cikar(P, h)
                P = [p for p in P if dz.alan(p) > 0.02]
                if P:
                    ucgen.append(np.round(np.hstack([uv, xyz]), 2).tolist())
                    parca += [[len(ucgen) - 1, np.round(p, 2).reshape(-1).tolist()] for p in P]
            # Payla kopan kırıntı adalar atılır: folyo olarak kesilemez
            ada = dz.ayikla([[tuple(p[k:k + 2]) for k in range(0, len(p), 2)] for _, p in parca])
            parca = [parca[i] for i in ada]
            a = sum(dz.alan([tuple(p[k:k + 2]) for k in range(0, len(p), 2)]) for _, p in parca)
            if a < EN_AZ_ALAN:
                continue
            kaplanan += a
            yuzler.append({"u": ucgen, "p": parca})
        if yuzler:
            cik[ad] = {"ad": PANEL[ad], "kayma": round(float(pk), 2), "yuz": yuzler}
    stop = next(y for y in yasak if y[0] == "dugme")
    veri = {"kaynak": "assets/model/zifyr_v3.glb (tools/kaplama_panel.py)", "birim": "mm", "cerceve": "x sol, y yukarı, z burun; sıfır iki aksın ortası, yer", "pay": {"kenar": KENAR, "agiz": AGIZ},
            "alan_cm2": round(toplam / 100), "folyo_cm2": round(kaplanan / 100), "en_cok_kayma_mm": round(float(kayma), 2),
            "stop": {"yer": np.round(stop[3][0], 1).tolist(), "yon": np.round(stop[4], 3).tolist(), "kirmizi_mm": round(float(max(np.linalg.norm(q - stop[3][0]) for q in stop[3][1:])) / 0.6 + STOP_KIRMIZI, 1)},
            "agiz": [{"tur": t, "ad": a, "n": np.round(n, 1).tolist(), "d": np.round(d, 3).tolist()} for t, a, _, n, d in yasak], "panel": cik}
    return veri


def resim(v, yol):
    """Denetim: folyo (açık), üç açıdan; kapatılamaz noktalar kırmızı."""
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (1500, 1500), (20, 20, 22))
    c = ImageDraw.Draw(im)
    bak = [(np.array([[-1, 0, 0], [0, 0, 1]]), (375, 330)), (np.array([[0, 0, 1], [0, 1, 0]]), (1100, 420)), (np.array([[-1, 0, 0], [0, 1, 0]]), (375, 900)), (np.array([[1, 0, 0], [0, 1, 0]]), (1100, 900))]
    yon = [np.array([0, 1, 0]), np.array([1, 0, 0]), np.array([0, 0, 1]), np.array([0, 0, -1])]
    rnk = [(210, 210, 214), (150, 170, 200), (200, 170, 140), (150, 200, 160), (190, 150, 190)]
    for (P, o), n0 in zip(bak, yon):
        for pn in v["panel"].values():
            for yi, y in enumerate(pn["yuz"]):
                for ti, p in y["p"]:
                    u = np.array(y["u"][ti])
                    if np.cross(u[1, 2:] - u[0, 2:], u[2, 2:] - u[0, 2:]) @ n0 <= 0:
                        continue
                    M = uydur(u[:, :2], u[:, 2:])
                    q = np.column_stack([np.array(p).reshape(-1, 2), np.ones(len(p) // 2)]) @ M.T
                    s = q @ P.T * 1.15
                    c.polygon([(o[0] + a, o[1] - b) for a, b in s], fill=rnk[yi % 5])
        for a in v["agiz"]:
            if np.array(a["d"]) @ n0 > 0.3:
                for q in a["n"]:
                    s = P @ np.array(q) * 1.15
                    c.ellipse([o[0] + s[0] - 1.5, o[1] - s[1] - 1.5, o[0] + s[0] + 1.5, o[1] - s[1] + 1.5], fill=(230, 50, 40))
    im.save(yol)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--resim")
    ap.add_argument("--cikti", default=str(CIKTI))
    a = ap.parse_args()
    v = uret()
    Path(a.cikti).write_text(json.dumps(v, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{a.cikti}: {Path(a.cikti).stat().st_size // 1024} KB, dış yüz {v['alan_cm2']} cm², folyo {v['folyo_cm2']} cm², en çok kayma {v['en_cok_kayma_mm']} mm")
    for ad, p in v["panel"].items():
        print(f"  {p['ad']}: {len(p['yuz'])} yüz, kayma {p['kayma']} mm, {sum(len(y['p']) for y in p['yuz'])} parça")
    print("  ağızlar:", {t: sum(x["tur"] == t for x in v["agiz"]) for t in dict.fromkeys(x["tur"] for x in v["agiz"])})
    if a.resim:
        resim(v, a.resim)
