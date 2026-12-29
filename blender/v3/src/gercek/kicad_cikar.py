#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
kicad_cikar.py - elektrik/kicad/guc.kicad_pcb -> Blender'in okudugu iki sey (KiCad yalniz bu adimda gerekir):

    doku/guc_ust.png, doku/guc_alt.png   4 kanal, 50 piksel/mm:  R bakir | G maske acikligi | B baski yazisi | A lehim pastasi
    doku/guc.json                        parcalar (kilif, deger, yer, aci, yuz), pedler, delikler; birim mm, sol ust kose 0,0

    python3 src/gercek/kicad_cikar.py <kicad-cli yolu>            GUC KARTI
    python3 src/gercek/kicad_cikar.py <kicad-cli yolu> ana        ANA KART: elektrik/ana/kicad/ana.kicad_pcb -> doku/ana_ust.png, ana_alt.png (30 piksel/mm)
                                                                  ve doku/ana.json (kartlar.py'nin bicimi: y yukari, parcalar govde ortasindan)
    python3 src/gercek/kicad_cikar.py <kicad-cli yolu> zone_f     ZONE_F ve (zone_r) ZONE_R: elektrik/bolge/kicad/zone_*.kicad_pcb -> ayni uc dosya
    python3 src/gercek/kicad_cikar.py <kicad-cli yolu> yan_l | yan_r | motor | kamera      yan kartlar, motor bolge karti, kamera karti
    python3 src/gercek/kicad_cikar.py <kicad-cli yolu> serit      PI SERIDI: elektrik/serit/kicad/serit.kicad_pcb -> ayni uc dosya

Neden doku, neden kicad-cli'nin glb'si degil: glb'de bakir ve yazi milyonlarca ucgen, parca govdeleri de KiCad kutuphanesinin
hazir modelleri. Katmanlar 20 mikron/piksel dokuya cizilince ayni bilgi 2 MB'in altinda kalir; bakirin 70 mikronluk
kabartisi maskenin altinda yukseklik haritasindan gelir, delikler >= 0,8 mm gercek geometridir (kart.py).
"""
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from PIL import Image, ImageDraw

BU = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(os.path.dirname(BU))
ELK = os.path.join(V3, '..', '..', 'elektrik')
GUC = os.path.join(ELK, 'kicad', 'guc.kicad_pcb')
DOKU = os.path.join(V3, 'doku')
PPM = 50                    # piksel / mm
SS = 2                      # kenar yumusatma icin ust ornekleme
Image.MAX_IMAGE_PIXELS = None


# ---------------------------------------------------------------- SVG (kicad-cli'nin yazdigi alt kume: M L C Q A Z, circle)
def sayilar(t):
    return [float(x) for x in re.findall(r'-?\d+\.?\d*(?:e-?\d+)?', t)]


def yol_nokta(d):
    """path 'd' -> [(noktalar, kapali)]"""
    out, cur, kap = [], [], False
    for k, arg in re.findall(r'([MLCQAZz])([^MLCQAZz]*)', d):
        v = sayilar(arg)
        if k == 'M':
            if len(cur) > 1:
                out.append((cur, kap))
            cur, kap = [tuple(v[:2])], False
            cur += [tuple(v[i:i + 2]) for i in range(2, len(v) - 1, 2)]
        elif k == 'L':
            cur += [tuple(v[i:i + 2]) for i in range(0, len(v) - 1, 2)]
        elif k == 'Q':
            for i in range(0, len(v), 4):
                p0, p1, p2 = cur[-1], v[i:i + 2], v[i + 2:i + 4]
                cur += [tuple((1 - t) ** 2 * a + 2 * t * (1 - t) * b + t * t * c for a, b, c in zip(p0, p1, p2)) for t in (.25, .5, .75, 1)]
        elif k == 'C':
            for i in range(0, len(v), 6):
                p0, p1, p2, p3 = cur[-1], v[i:i + 2], v[i + 2:i + 4], v[i + 4:i + 6]
                cur += [tuple((1 - t) ** 3 * a + 3 * t * (1 - t) ** 2 * b + 3 * t * t * (1 - t) * c + t ** 3 * e
                              for a, b, c, e in zip(p0, p1, p2, p3)) for t in (.17, .33, .5, .67, .83, 1)]
        elif k == 'A':
            for i in range(0, len(v), 7):
                rx, ry, _f, la, sw, x, y = v[i:i + 7]
                x0, y0 = cur[-1]
                dx, dy = (x0 - x) / 2, (y0 - y) / 2
                q = dx * dx + dy * dy
                r = max(rx, math.sqrt(q))
                s = math.sqrt(max(0, (r * r - q) / q)) if q else 0
                s = -s if la == sw else s
                cx, cy = s * dy + (x0 + x) / 2, -s * dx + (y0 + y) / 2
                a0, a1 = math.atan2(y0 - cy, x0 - cx), math.atan2(y - cy, x - cx)
                if sw and a1 < a0:
                    a1 += 2 * math.pi
                if not sw and a1 > a0:
                    a1 -= 2 * math.pi
                cur += [(cx + r * math.cos(a0 + (a1 - a0) * j / 24), cy + r * math.sin(a0 + (a1 - a0) * j / 24)) for j in range(1, 25)]
        else:
            kap = True
    if len(cur) > 1:
        out.append((cur, kap))
    return out


def ciz_svg(yol, W, H, dolu_negatif=False):
    """SVG'yi W x H mm'lik 8 bit maskeye cizer."""
    t = open(yol, encoding='utf-8').read()
    k = PPM * SS
    im = Image.new('L', (int(round(W * k)), int(round(H * k))), 0)
    d = ImageDraw.Draw(im)
    stil = [dict(fill=True, w=0.0)]

    def oku(s, ust):
        st = dict(ust)
        m = re.search(r'fill:\s*([#\w]+)', s)
        if m:
            st['fill'] = m.group(1) != 'none'
        m = re.search(r'stroke-width:\s*([\d.]+)', s)
        if m:
            st['w'] = float(m.group(1))
        if re.search(r'stroke:\s*none', s):
            st['w'] = 0.0
        return st

    def cizgi(p, w):
        r = w * k / 2
        q = [(x * k, y * k) for x, y in p]
        d.line(q, fill=255, width=max(1, int(round(w * k))), joint='curve')
        for x, y in (q if len(q) < 400 else (q[0], q[-1])):
            d.ellipse([x - r, y - r, x + r, y + r], fill=255)
    t = re.sub(r'<text.*?</text>', '', t, flags=re.S)
    t = re.sub(r'<desc>.*?</desc>|<title>.*?</title>', '', t, flags=re.S)
    for m in re.finditer(r'<(/?)(g|path|circle)\b([^>]*?)(/?)>', t, flags=re.S):
        son, ad, at = m.group(1), m.group(2), m.group(3)
        if ad == 'g':
            if son:
                stil.pop()
            else:
                stil.append(oku(at, stil[-1]))
            continue
        st = oku(at, stil[-1])
        if ad == 'circle':
            cx, cy, r = (float(re.search(a + r'="([-\d.]+)"', at).group(1)) for a in ('cx', 'cy', r'\br'))
            R = r + st['w'] / 2
            if st['fill']:
                d.ellipse([(cx - R) * k, (cy - R) * k, (cx + R) * k, (cy + R) * k], fill=255)
            else:
                cizgi([(cx + r * math.cos(a * math.pi / 32), cy + r * math.sin(a * math.pi / 32)) for a in range(65)], st['w'])
            continue
        for p, kap in yol_nokta(re.search(r'\bd="([^"]*)"', at, flags=re.S).group(1)):
            if st['fill'] and len(p) > 2:
                d.polygon([(x * k, y * k) for x, y in p], fill=255)
            if st['w'] > 0:
                cizgi(p + ([p[0]] if kap else []), st['w'])
    return im.resize((int(round(W * PPM)), int(round(H * PPM))), Image.BOX)


# ---------------------------------------------------------------- kicad_pcb (s-ifadesi)
def sexp(t):
    yigin, cur = [], []
    for m in re.finditer(r'"((?:[^"\\]|\\.)*)"|([()])|([^\s()"]+)', t):
        if m.group(2) == '(':
            yigin.append(cur)
            cur = []
        elif m.group(2) == ')':
            ust = yigin.pop()
            ust.append(cur)
            cur = ust
        else:
            cur.append(m.group(1) if m.group(1) is not None else m.group(3))
    return cur[0]


def al(e, ad):
    return next((x for x in e if isinstance(x, list) and x and x[0] == ad), None)


def hep(e, ad):
    return [x for x in e if isinstance(x, list) and x and x[0] == ad]


def pcb_oku(pcb):
    e = sexp(open(pcb, encoding='utf-8').read())
    xs, ys, kenar = [], [], []
    for ln in hep(e, 'gr_line') + hep(e, 'gr_rect'):
        if al(ln, 'layer')[1] == 'Edge.Cuts':
            for u in ('start', 'end'):
                xs.append(float(al(ln, u)[1]))
                ys.append(float(al(ln, u)[2]))
            kenar.append(((xs[-2], ys[-2]), (xs[-1], ys[-1])))
    X0, Y0, W, H = min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)
    par = []
    for f in hep(e, 'footprint'):
        at = [float(v) for v in al(f, 'at')[1:]]
        aci = at[2] if len(at) > 2 else 0.0
        pr = {p[1]: p[2] for p in hep(f, 'property')}
        c, s = math.cos(math.radians(aci)), math.sin(math.radians(aci))
        ped = []
        for p in hep(f, 'pad'):
            pa = [float(v) for v in al(p, 'at')[1:]]
            dr = al(p, 'drill')
            drv = [float(v) for v in dr[1:] if re.match(r'^-?[\d.]+$', str(v))] if dr else []
            sz = [float(v) for v in al(p, 'size')[1:]]
            rr = al(p, 'roundrect_rratio')
            ped.append(dict(ad=p[1], tur=p[2], bicim=p[3], x=round(at[0] - X0 + pa[0] * c + pa[1] * s, 4), y=round(at[1] - Y0 - pa[0] * s + pa[1] * c, 4),
                            aci=(pa[2] if len(pa) > 2 else 0.0) % 360, w=sz[0], h=sz[1], rr=float(rr[1]) if rr else 0.0,
                            delik=drv, kat=[k for k in al(p, 'layers')[1:]], net=(al(p, 'net') or [0, ''])[-1]))
        par.append(dict(ref=pr.get('Reference', ''), deger=pr.get('Value', ''), kilif=f[1].split(':')[-1], x=round(at[0] - X0, 4), y=round(at[1] - Y0, 4),
                        aci=aci % 360, alt=al(f, 'layer')[1] == 'B.Cu', dnp='dnp' in (al(f, 'attr') or []), ped=ped))
    via = [[round(float(al(v, 'at')[1]) - X0, 4), round(float(al(v, 'at')[2]) - Y0, 4), float(al(v, 'size')[1]), float(al(v, 'drill')[1])] for v in hep(e, 'via')]
    dis = [kenar[0][0]]                                        # kenar cizgileri sirayla (dikdortgende bostur: tek gr_rect)
    kal = [tuple(sorted(k)) for k in kenar]
    while len(kenar) > 3 and kal:
        k = next(k for k in kal if math.dist(k[0], dis[-1]) < 1e-3 or math.dist(k[1], dis[-1]) < 1e-3)
        kal.remove(k)
        dis.append(k[1] if math.dist(k[0], dis[-1]) < 1e-3 else k[0])
    return dict(W=round(W, 4), H=round(H, 4), parca=par, via=via, dis=[(round(x - X0, 4), round(y - Y0, 4)) for x, y in dis[:-1]]), (X0, Y0)


def _aci(t, x, y, ped, ref):
    """Gercek pedlere en iyi oturan ceyrek donus (kilif cizimlerinin sifir yonu farkli olabilir)."""
    import kart_ciz

    def hata(a):
        h = 0.0
        for ad, a_, b_, *_ in kart_ciz.pedler(t):
            c, s = round(math.cos(math.radians(a))), round(math.sin(math.radians(a)))
            q_ = [math.dist((x + a_ * c - b_ * s, y + a_ * s + b_ * c), q[1:]) for q in ped if q[0] == ad]
            h += min(q_) if q_ else 0.0
        return h
    aci = min((0, 90, 180, 270), key=hata)
    assert hata(aci) / len(ped) < 1.0, (ref, t, hata(aci) / len(ped))
    return aci


def _ped(p, H):
    return [(q['ad'], q['x'], H - q['y']) for q in p['ped'] if q['ad']]


def _orta(ped):
    return tuple((min(q[i] for q in ped) + max(q[i] for q in ped)) / 2 for i in (1, 2))


def _json(veri, parca, fis, dis):
    H = veri['H']
    P = {p['ref']: p for p in veri['parca']}
    delik = [[q['x'], round(H - q['y'], 4), q['delik'][0], bool(q['ad'])] for p in veri['parca'] for q in p['ped'] if q['delik']]
    ayak = {ad: [[q['x'], round(H - q['y'], 4)] for q in P[r]['ped'] if q['ad']] for ad, r in fis.items()}      # fis bacaklari: gercek kilifin delikleri
    return dict(W=veri['W'], H=H, dis=dis, delik=delik, parca=parca, ayak=ayak)


def ana_json(veri):
    """pcb_oku ciktisi -> kartlar.kart'in okudugu yerlesim."""
    sys.path[:0] = [BU, os.path.dirname(BU)]
    import ana_pcb
    import kart_ciz
    H = veri['H']
    P = {p['ref']: p for p in veri['parca']}
    parca = []
    for ref, u0, u1, v0, v1, *_ in ana_pcb.parcalar():
        if ref == 'K_BEYIN':                                     # eski kurulumda Pi seridinin fisi dizilmez (olagan kurulumda soket olarak zaten ayri cizilir)
            continue
        g, p = ana_pcb.T.G.P[ref], P[ref]
        t = kart_ciz.TUR.get(g['kilif'], g['kilif'])
        ped = _ped(p, H)
        # iki ve cok bacakli parcada pedlerin, modullerde govdenin ortasi
        x, y = ((u0 + u1) / 2, (v0 + v1) / 2) if t in ('POL', 'GY521', 'BICAK') else _orta(ped)
        parca.append(dict(ref=ref, tur=t, deger=g['deger'], x=round(x, 3), y=round(y, 3), aci=p['aci'] if t == 'POL' else _aci(t, x, y, ped, ref), yuz='ust'))
    return _json(veri, parca, ana_pcb.FIS, [[0, 0], [veri['W'], 0], [veri['W'], H], [0, H]])


def bolge_json(veri, z):
    """ZONE_F / ZONE_R: ayni bicim; dis hat dosyadaki kenar cizgilerinden."""
    sys.path[:0] = [BU, os.path.dirname(BU)]
    import bolge_pcb
    import kart_ciz
    K, H = bolge_pcb.kart(z), veri['H']
    P = {p['ref']: p for p in veri['parca']}
    parca = []
    for ref in sorted({q[0] for q in K.parcalar()}):
        d, p = K.T.P[ref]['deger'], P[ref]
        kl = bolge_pcb.T.PARCA[d]['kilif']
        t = kart_ciz.TUR.get(kl, kl)
        ped = _ped(p, H)
        x, y = (p['x'], H - p['y']) if t in ('MINI1', 'HR16') else _orta(ped)
        parca.append(dict(ref=ref, tur=t, deger=d, x=round(x, 3), y=round(y, 3), aci=_aci(t, x, y, ped, ref), yuz='ust'))
    return _json(veri, parca, K.fis, [[x, round(H - y, 4)] for x, y in veri['dis']])


def serit_json(veri):
    """Pi seridi: ayni bicim; K_BEYIN soket, J_PI ise kartlar._serit_ek'te."""
    sys.path[:0] = [BU, os.path.dirname(BU)]
    import kart_ciz
    import serit_pcb
    P, H, parca = {p['ref']: p for p in veri['parca']}, veri['H'], []
    for ref, *_ in serit_pcb.parcalar():
        if ref in ('K_BEYIN', 'J_PI'):
            continue
        d, kl = serit_pcb.T.s.P[ref]['deger'], serit_pcb.T.s.kl(ref)
        t = kart_ciz.TUR.get(kl, kl)
        ped = _ped(P[ref], H)
        x, y = (P[ref]['x'], H - P[ref]['y']) if t == 'HR16' else _orta(ped)
        parca.append(dict(ref=ref, tur=t, deger=d, x=round(x, 3), y=round(y, 3), aci=_aci(t, x, y, ped, ref), yuz='ust'))
    return _json(veri, parca, {'SERIT_K': 'K_BEYIN'}, [[x, round(H - y, 4)] for x, y in veri['dis']])


KISA = (('_0402_', '0402'), ('_0603_', '0603'), ('_0805_', '0805'), ('_1210_', '1210'), ('D_SMB', 'SMB'), ('SOT-23-5', 'SOT-23-5'), ('SOT-23-6', 'SOT-23-6'), ('MSOP-10', 'VSSOP-10'),
        ('QFN-36', 'QFN36'), ('SRP6060', 'SRP6060'), ('SOIC-8-1EP', 'SOIC-8'), ('Crystal_SMD_3225', 'XTAL'), ('CP_Elec_8x10', 'ELKO8'))
YAN_FIS = {'yan_l': {'YL_X3': 'X3L', 'YL_P1': 'YL_P1', 'YL_P2': 'YL_P2'}, 'yan_r': {'YR_X3': 'X3R', 'YR_P1': 'YR_P1', 'YR_P2': 'YR_P2'}}


def modul_json(veri, ad):
    """Yan, motor ve kamera kartlari: parca turu KiCad kilifindan, aci KiCad acisindan; lehim pedleri parca yerelinde (y yukari)."""
    sys.path[:0] = [os.path.dirname(BU)]
    H, parca = veri['H'], []
    if ad in YAN_FIS:
        fis = YAN_FIS[ad]
    else:
        import kart_pcb
        fis = {m: q[0] for m, q in kart_pcb.FIS[ad.upper()].items()}
    P = {p['ref']: p for p in veri['parca']}
    fis = {m: r for m, r in fis.items() if any(q['delik'] and q['ad'] for q in P[r]['ped'])}          # yuzey montaj fisin delikli bacagi yok
    for p in veri['parca']:
        t = next((t_ for k, t_ in KISA if k in p['kilif']), None)
        if t is None or p['dnp']:
            continue
        a = math.radians(p['aci'])
        ped = []
        for q in p['ped']:
            if q['delik'] or not q['ad'] or 'F.Paste' not in q['kat'] and 'B.Paste' not in q['kat']:
                continue
            dx, dy = q['x'] - p['x'], p['y'] - q['y']
            don = round((q['aci'] - p['aci']) % 180) == 90
            ped.append([round(dx * math.cos(a) + dy * math.sin(a), 3), round(-dx * math.sin(a) + dy * math.cos(a), 3), q['h'] if don else q['w'], q['w'] if don else q['h']])
        parca.append(dict(ref=p['ref'], tur=t, deger=p['deger'], x=p['x'], y=round(H - p['y'], 4), aci=p['aci'], yuz='alt' if p['alt'] else 'ust', ped=ped))
    return _json(veri, parca, fis, [[x, round(H - y, 4)] for x, y in veri['dis']])


def main():
    global PPM
    cli, ad_ = sys.argv[1], (sys.argv[2:] or ['guc'])[0]
    PCB = {'guc': GUC, 'ana': os.path.join(ELK, 'ana', 'kicad', 'ana.kicad_pcb'), 'zone_f': os.path.join(ELK, 'bolge', 'kicad', 'zone_f.kicad_pcb'),
           'zone_r': os.path.join(ELK, 'bolge', 'kicad', 'zone_r.kicad_pcb'), 'serit': os.path.join(ELK, 'serit', 'kicad', 'serit.kicad_pcb'),
           'kamera': os.path.join(ELK, 'kamera', 'kicad', 'kamera.kicad_pcb'), **{k: os.path.join(ELK, 'modul', 'kicad', k + '.kicad_pcb') for k in ('yan_l', 'yan_r', 'motor')}}[ad_]
    PPM = PPM if ad_ == 'guc' else 30
    os.makedirs(DOKU, exist_ok=True)
    veri, _ = pcb_oku(PCB)
    kopya = tempfile.mkdtemp()                                  # kicad-cli kart dosyasinin yanina ayar dosyasi birakir: kopyada calis
    PCB = shutil.copy(PCB, kopya)
    W, H = veri['W'], veri['H']
    with tempfile.TemporaryDirectory() as td:
        def katman(ad):
            y = os.path.join(td, ad + '.svg')
            subprocess.run([cli, 'pcb', 'export', 'svg', '-o', y, '-l', ad, '--mode-single', '--black-and-white', '--exclude-drawing-sheet',
                            '--page-size-mode', '2', '--drill-shape-opt', '0', PCB], check=True, capture_output=True)
            return ciz_svg(y, W, H)
        for yuz, ad in (('F', 'ust'), ('B', 'alt')):
            cu, ma, si, pa = (katman(yuz + '.' + k) for k in ('Cu', 'Mask', 'Silkscreen', 'Paste'))
            # gecis delikleri bakirda kucuk cukur: maske deligi ortuyor (cadir), 0,3 mm matkap izi ~%55 derinlik
            d = ImageDraw.Draw(cu)
            for x, y, _s, dl in veri['via']:
                r = dl / 2 * PPM
                d.ellipse([x * PPM - r, y * PPM - r, x * PPM + r, y * PPM + r], fill=110)
            Image.merge('RGBA', (cu, ma, si, pa)).save(os.path.join(DOKU, '%s_%s.png' % (ad_, ad)), optimize=True)
            print(ad, cu.size, os.path.getsize(os.path.join(DOKU, '%s_%s.png' % (ad_, ad))) // 1024, 'KB')
    if ad_ != 'guc':
        json.dump(ana_json(veri) if ad_ == 'ana' else serit_json(veri) if ad_ == 'serit' else modul_json(veri, ad_) if ad_ in ('yan_l', 'yan_r', 'motor', 'kamera') else bolge_json(veri, ad_[-1].upper()), open(os.path.join(DOKU, ad_ + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    else:
        json.dump({k: v for k, v in veri.items() if k != 'dis'}, open(os.path.join(DOKU, 'guc.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    shutil.rmtree(kopya)
    print(len(veri['parca']), 'parca', len(veri['via']), 'gecis deligi', W, H)


if __name__ == '__main__':
    main()
