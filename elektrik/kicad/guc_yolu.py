#!/usr/bin/env python3
"""Akım yollarının direnci: karttaki GERÇEK bakır (4 kat, 2 oz; alan + yol + pad + geçiş deliği), 0,25 mm ızgarada çözülür.
    <KiCad python> kicad/bakir_dok.py dok.json ;  python3 kicad/guc_yolu.py dok.json

Varsayım: bakır 70 µm (0,245 mΩ/kare), delik kaplaması 25 µm, uç padleri eş gerilimli, oda sıcaklığı (80 °C'de %24 artar). Isı benzetimi değildir; lehim ve parça bacakları hesapta yok."""
import json, os, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bakir import TEL
H, S = .25, 4; NX, NY = int(60 / H), int(99 / H); RS = .245; ARA = (.27, .97, .27)              # kat arası mm


def bakir(D):
    C = []
    for l in range(4):
        im = Image.new('1', (NX * S, NY * S)); q = ImageDraw.Draw(im); o = S / H; P = lambda p: [(x * o, y * o) for x, y in p]
        for k, dis, ic in D['alan']:
            if k != l: continue
            m = Image.new('1', im.size); r = ImageDraw.Draw(m); r.polygon(P(dis), fill=1); [r.polygon(P(h), fill=0) for h in ic]; im.paste(1, mask=m)
        for k, x0, y0, x1, y1, w in D['yol']:
            if k == l:
                q.line(P([(x0, y0), (x1, y1)]), fill=1, width=max(1, round(w * o))); [q.ellipse([(x - w / 2) * o, (y - w / 2) * o, (x + w / 2) * o, (y + w / 2) * o], fill=1) for x, y in ((x0, y0), (x1, y1))]
        for x, y, d in D['delik']: q.ellipse([(x - .3) * o, (y - .3) * o, (x + .3) * o, (y + .3) * o], fill=1)
        for ref, no, ks, x0, y0, x1, y1, d in D['pad']:
            if l in ks: q.rectangle([x0 * o, y0 * o, x1 * o, y1 * o], fill=1)
        C.append(np.asarray(im, float).reshape(NY, S, NX, S).mean((1, 3)))
    return np.array(C)


def coz(D, a, b, tel=None, harita=False):
    """tel = ((x0, y0), (x1, y1), mΩ): iki lehim padi arasına köprü. Pad hücreleri eş gerilimli sayılmaz; akım pad alanına yayılır."""
    c = bakir(D); m = c > .05; T = [np.zeros(m.shape, bool) for _ in 'ab']; gz = np.zeros((3, NY, NX))
    for ref, no, ks, x0, y0, x1, y1, d in D['pad']:
        i0, i1, j0, j1 = int(x0 / H), max(int(x0 / H) + 1, int(np.ceil(x1 / H))), int(y0 / H), max(int(y0 / H) + 1, int(np.ceil(y1 / H)))
        for t, sec in zip(T, (a, b)):
            if ref in sec or ref + '.' + no in sec: t[ks, j0:j1, i0:i1] = True
        if d: gz[:, j0:j1, i0:i1] += 1 / .02 / ((j1 - j0) * (i1 - i0)) * 4      # lehim dolu bacak deliği
    for x, y, d in D['delik']:
        for k in range(3): gz[k, int(y / H), int(x / H)] += np.pi * (d + .025) * .025 / (1.72e-2 * ARA[k])      # 1/mΩ
    A, B = (t & m for t in T); assert A.any() and B.any(), 'uç bulunamadı'
    ort = lambda u, v: np.where((u > .05) & (v > .05), 2 * u * v / (u + v + 1e-9), 0) / RS
    gx, gy, gz = ort(c[:, :, 1:], c[:, :, :-1]), ort(c[:, 1:], c[:, :-1]), gz * m[1:] * m[:-1]
    if tel:
        U = []
        for x, y in tel[:2]:
            u = np.zeros(m.shape, bool); u[:, int((y - 1.7) / H):int((y + 1.7) / H), int((x - 1.7) / H):int((x + 1.7) / H)] = True; u &= m; assert u.any(), 'tel ucu bakıra değmiyor'; U.append(u)
        gt = 1 / tel[2]; n0, n1 = U[0].sum(), U[1].sum()
    def L(v):
        o = np.zeros_like(v); q = gx * (v[:, :, 1:] - v[:, :, :-1]); o[:, :, 1:] += q; o[:, :, :-1] -= q; q = gy * (v[:, 1:] - v[:, :-1]); o[:, 1:] += q; o[:, :-1] -= q; q = gz * (v[1:] - v[:-1]); o[1:] += q; o[:-1] -= q
        if tel: i = gt * (v[U[0]].mean() - v[U[1]].mean()); o[U[0]] += i / n0; o[U[1]] -= i / n1
        return o
    k = np.zeros(m.shape); k[:, :, 1:] += gx; k[:, :, :-1] += gx; k[:, 1:] += gy; k[:, :-1] += gy; k[1:] += gz; k[:-1] += gz; k[k == 0] = 1
    if tel: k[U[0]] += gt / n0 ** 2; k[U[1]] += gt / n1 ** 2
    ic = m & ~A & ~B
    v = A * 1.; r = -L(v) * ic; z = r / k; p = z.copy(); rz = ilk = (r * z).sum()
    for it in range(4000):
        if rz <= 1e-10 * ilk: break
        q = L(p) * ic; al = rz / (p * q).sum(); v += al * p; r -= al * q; z = r / k; y = (r * z).sum(); p = z + y / rz * p; rz = y
    I = (L(v) * A).sum()
    if harita == 'isi':                                                       # hücre başına W, 1 A için (köprü telinin kendi ısısı hariç, payı ayrı döner)
        W = np.zeros(m.shape); q = gx * (v[:, :, 1:] - v[:, :, :-1]) ** 2 / 2; W[:, :, 1:] += q; W[:, :, :-1] += q; q = gy * (v[:, 1:] - v[:, :-1]) ** 2 / 2; W[:, 1:] += q; W[:, :-1] += q; q = gz * (v[1:] - v[:-1]) ** 2 / 2; W[1:] += q; W[:-1] += q
        return 1 / I, W / I / I / 1e3, (gt * abs(v[U[0]].mean() - v[U[1]].mean()) / I if tel else 0)
    if harita: return 1 / I, v, m, (gt * (v[U[0]].mean() - v[U[1]].mean()) / I if tel else 0)
    jx = np.zeros(m.shape); jx[:, :, :-1] = gx * (v[:, :, 1:] - v[:, :, :-1]); jy = np.zeros(m.shape); jy[:, :-1] = gy * (v[:, 1:] - v[:, :-1]); J = np.hypot(jx, jy) / I / H; J[A | B] = 0
    dl = max((abs(gz[k, int(y / H), int(x / H)] * (v[k + 1, int(y / H), int(x / H)] - v[k, int(y / H), int(x / H)])) / I, x, y) for x, y, d in D['delik'] for k in range(3)) if D['delik'] else (0, 0, 0)
    t = np.argsort(J.ravel())[::-1]; n = t[int(1 / H / H)]; l, j, i = np.unravel_index(n, J.shape); return 1 / I, J.ravel()[n], (l, i * H, j * H), dl, it


Q2 = ('Q2A', 'Q2B', 'Q2C', 'Q2D')
ISLER = [('BAT_P', 60, ('J_BAT',), ('F0',)), ('BAT_F', 60, ('F0',), ('RS1',)), ('P', 60, ('RS1',), Q2), ('ESC_P', 60, Q2, ('J_ESC',)), ('ESC_N', 60, ('J_ESC',), ('NT2',)), ('BAT_N', 60, ('J_BAT',), ('NT2',)),
         ('P', 20, ('RS1',), ('F1',)), ('EV_F', 20, ('F1',), ('Q1A',)), ('Q1_D', 20, ('Q1A',), ('Q1B',)), ('VBAT', 20, ('Q1B',), ('X0',)), ('GND', 20, ('X0',), ('NT1',)), ('BAT_N', 20, ('NT1',), ('J_BAT',)),
         ('VBAT', 4, ('X0',), ('F4',)), ('V6S_IN', 4, ('F4',), ('U5',)), ('V6_S', 4, ('L1',), ('RS2',)), ('V6_SRV', 4, ('RS2',), ('J_STEER',)), ('ESC_P', 2, ('J_ESC',), ('C121', 'C123')),
         ('CHG_P', 3, ('X0',), ('Q3A',)), ('Q3_S', 3, ('Q3A',), ('Q3B',)), ('Q3_M', 3, ('Q3B',), ('Q3C',)), ('CHG_F', 3, ('Q3C',), ('F3',)), ('P', 3, ('F3',), ('RS1',)), ('CHG_N', 3, ('X0',), ('NT3',))]


def yap(i):
    ag, amp, a, b = ISLER[i]; return coz(DOK[ag], a, b, TEL[1:] if ag == TEL[0] else None)


def kur(d):
    global DOK
    DOK = d


if __name__ == '__main__':
    ser = dict(alan=[[0, [(10, 10), (50, 10), (50, 20), (10, 20)], []]], yol=[], delik=[], pad=[['a', '1', [0], 9.5, 10, 10, 20, 0], ['b', '1', [0], 50, 10, 50.5, 20, 0]])
    r = coz(ser, ('a',), ('b',))[0]; assert abs(r - 4 * RS) < .05, r                          # 40 × 10 mm şerit = 4 kare
    DOK = json.load(open(sys.argv[1]))
    with ProcessPoolExecutor(3, initializer=kur, initargs=(DOK,)) as ex: S_ = list(ex.map(yap, range(len(ISLER))))
    print('sınama: 4 karelik şerit %.3f mΩ (beklenen %.3f)' % (r, 4 * RS)); print('%-7s %-18s %4s %8s %8s %7s  %-26s %s' % ('ağ', 'yol', 'A', 'mΩ', 'mV', 'W', 'en yoğun yer', 'en yüklü delik'))
    for (ag, amp, a, b), (R, J, (l, x, y), dl, it) in zip(ISLER, S_):
        print('%-7s %-18s %4d %8.2f %8.1f %7.2f  %4.1f A/mm %s (%.0f,%.0f)%s  %.1f A (%.0f,%.0f)' % (ag, a[0][:6] + ' → ' + b[0][:7], amp, R, R * amp, R * amp * amp / 1e3, J * amp, 'F12B'[l], x, y, ' ' * 3, dl[0] * amp, dl[1], dl[2]))
    json.dump([[ag, amp, a[0], b[0], round(q[0], 3), round(q[1] * amp, 1)] for (ag, amp, a, b), q in zip(ISLER, S_)], open(sys.argv[1] + '.sonuc', 'w'))
