#!/usr/bin/env python3
"""Kartın kararlı ve geçici ısı benzetimi: 4 bakır katı + FR4, 60 × 99 mm.   python3 kicad/isi.py dok.json [ızgara mm ...]     (dok.json: bakir_dok.py çıktısı)

Isı kaynağı: guc_yolu.py'nin çözdüğü akım dağılımının I²R'si (bakır sıcaklığıyla artar) + parça kayıpları. Düzlemde bakır + FR4 iletir, katlar arasında FR4 ve delik kaplaması.
Yüzeyden taşınım + ışınım (yerel sıcaklıkla). Akım = INA226'nın gördüğü pil akımı; içinden elektronik payı E çıkar, kalanı motora gider.
Varsayımların hepsi SABIT sözlüğünde; (T) olanlar ölçülmedi. Kablo ve braket ısı çekmez sayıldı, parçaların kendi yüzeyi de sayılmadı."""
import json, os, sys
import numpy as np
BU = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, BU)
import guc_yolu as Y
from bakir import TEL
SABIT = dict(k_cu=.385, k_fr_xy=.0008, k_fr_z=.0003,             # W/mmK
             h_cap=(.14, .55, .55, .14),                         # kat başına düşen FR4 kalınlığı mm (toplam 1,6 − 4 × 0,07)
             ara=(.2, .9, .2), eps=.9, gorus=.7,                 # ışınımın gördüğü serin yüzey payı (T)
             F0=.87e-3, F0_temas=1e-4, RS1=.5e-3,                # Littelfuse 498 soğuk direnci; saplama başına temas (T); Bourns
             Q=.96e-3, Q_isi=.0055, Q_esitsiz=1.2, jc=.8,        # CSD18510Q5B: en yüksek RDSon, sıcaklık katsayısı (T), en yüklü MOSFET payı (T), K/W
             XT=.55e-3, XT_kart=.5,                              # XT60 temas başına (Amass XT60-M belgesi); karta giren pay (T), kalanı kabloya
             X0=10e-3, X0_kart=.5, F1=3.2e-3,                    # Mini-Fit pimi en çok (T), ATO 20 A (T)
             kutle=dict(F0=5., RS1=.3, J_BAT=1.5, J_ESC=1.5, X0=3., L1=.8),      # parçanın ısı sığası J/K (T; metal kütlesinden)
             alt_kisit=.7)                                       # altta braket ve dar aralık: taşınım payı (T)
DURUM = {'fan': (45., .5), 'fansiz': (45., 0.), 'masa': (25., 0.)}  # hava °C, kart üstü hız m/s. Araçta 30 °C gün + 15 °C iç ısınma (havalandirma.md)
YOLLAR = [(0, 'I'), (1, 'I'), (2, 'M'), (3, 'M'), (4, 'M'), (5, 'M'), (6, 'E'), (7, 'E'), (8, 'E'), (9, 'E'), (10, 'E'), (11, 'E')]


def joule(i):
    ag, _, a, b = Y.ISLER[i]; return Y.coz(DOK[ag], a, b, TEL[1:] if ag == TEL[0] else None, 'isi')


def kur(d):
    global DOK
    DOK = d


def kaba(a, n, yer=np.sum): return yer(a.reshape(a.shape[0], a.shape[1] // n, n, a.shape[2] // n, n), axis=(2, 4))


class Kart:
    def __init__(s, D, H, J):
        n = int(round(H / Y.H)); s.H, s.n = H, n; S = SABIT; c = np.clip(sum(Y.bakir(D[a]) for a in D if a), 0, 1); s.D = D
        t = S['k_cu'] * .07 * c + S['k_fr_xy'] * np.array(S['h_cap'])[:, None, None]                    # W/K, kare başına
        def yan(t):                                              # kaba hücre merkezleri arası: ince hücreler seri, satırlar paralel (dar yalıtım aralığı kaybolmaz)
            r = .5 / t[:, :, 1:] + .5 / t[:, :, :-1]; K, NY, NX = t.shape; m = NX // n; o = np.zeros((K, NY, m - 1))
            for i in range(m - 1): a = i * n + n // 2; o[:, :, i] = 1 / r[:, :, a:a + n].sum(2)
            return o.reshape(K, NY // n, n, m - 1).sum(2)
        s.gx = yan(t); s.gy = yan(t.transpose(0, 2, 1)).transpose(0, 2, 1); K, NY, NX = 4, t.shape[1] // n, t.shape[2] // n; s.b = (K, NY, NX)
        s.gz = np.repeat(np.array([S['k_fr_z'] / z for z in S['ara']])[:, None, None] * H * H, NY, 1).repeat(NX, 2)
        for a in D:
            for x, y, d in D[a]['delik'] + [[(p[3] + p[5]) / 2, (p[4] + p[6]) / 2, p[7]] for p in D[a]['pad'] if p[7]]:
                j, i = min(int(y / H), NY - 1), min(int(x / H), NX - 1)
                for k in range(3): s.gz[k, j, i] += S['k_cu'] * np.pi * (d + .025) * .025 / S['ara'][k]
        s.isi = {i: (R, kaba(W, n), pay) for i, (R, W, pay) in J.items()}
        s.C = np.array([.07 * 3.45e-3 * kaba(c, n, np.mean)[k] + 2.0e-3 * S['h_cap'][k] for k in range(4)]) * H * H      # J/K
        s.k0 = np.zeros(s.b); s.k0[:, :, 1:] += s.gx; s.k0[:, :, :-1] += s.gx; s.k0[:, 1:] += s.gy; s.k0[:, :-1] += s.gy; s.k0[1:] += s.gz; s.k0[:-1] += s.gz
        s.pad = {}
        for a in D:
            for r, no, ks, x0, y0, x1, y1, d in D[a]['pad']:
                m = np.zeros(s.b, bool); i0, j0 = int(x0 / H), int(y0 / H); i1, j1 = max(i0 + 1, int(np.ceil(x1 / H - 1e-6))), max(j0 + 1, int(np.ceil(y1 / H - 1e-6))); m[ks, j0:j1, i0:i1] = True
                for q in (r, r + '.' + no): s.pad[q] = s.pad.get(q, False) | m
        for ad, c in SABIT['kutle'].items(): s.C[s.pad[ad]] += c / s.pad[ad].sum()

    def L(s, v, g):
        o = g * v; q = s.gx * (v[:, :, 1:] - v[:, :, :-1]); o[:, :, 1:] += q; o[:, :, :-1] -= q; q = s.gy * (v[:, 1:] - v[:, :-1]); o[:, 1:] += q; o[:, :-1] -= q; q = s.gz * (v[1:] - v[:-1]); o[1:] += q; o[:-1] -= q; return o

    def cg(s, b, g, v, tol=1e-5):
        k = s.k0 + g; r = b - s.L(v, g); z = r / k; p = z.copy(); rz = (r * z).sum(); hedef = tol ** 2 * (b * b / k).sum()
        for it in range(6000):
            if rz <= hedef: break
            q = s.L(p, g); al = rz / (p * q).sum(); v = v + al * p; r -= al * q; z = r / k; y = (r * z).sum(); p = z + y / rz * p; rz = y
        return v

    def yuzey(s, T, hava, hiz):                                   # W/K hücre başına: üst ve alt yüz
        S = SABIT; g = np.zeros(s.b); L = 18.7e-3
        for k, c in ((0, .54), (3, .27)):
            dT = np.clip(T[k] - hava, 1, None); tf = hava + 273 + dT / 2; ra = 9.81 / tf * dT.mean() * L ** 3 / (1.9e-5 * 2.7e-5); h = c * .028 / L * ra ** .25
            h = np.maximum(h, .664 * .028 / .06 * np.sqrt(hiz * .06 / 1.9e-5) * .89) * (1 if k == 0 else S['alt_kisit'])               # ikisinin büyüğü
            r = S['eps'] * S['gorus'] * 5.67e-8 * ((T[k] + 273) ** 2 + (hava + 273) ** 2) * (T[k] + hava + 546); g[k] = (h + r) * 1e-6 * s.H ** 2
        return g

    def kaynak(s, T, I, E):
        S = SABIT; M = I - E; A = dict(I=I, M=M, E=E); q = np.zeros(s.b); f = 1 + .0039 * (T - 20); s.w = {}
        def koy(ad, w, *yer):
            m = np.zeros(s.b, bool)
            for y in yer: m |= s.pad[y]
            q[m] += w / m.sum(); s.w[ad] = s.w.get(ad, 0) + w
        for i, t in YOLLAR:
            w = s.isi[i][1] * A[t] ** 2 * f; q += w; s.w['bakır'] = s.w.get('bakır', 0) + w.sum()
        koy('köprü teli', TEL[3] * 1e-3 * (s.isi[4][2] * M) ** 2 * 1.2, 'W1', 'W2')
        koy('F0', (S['F0'] + 2 * S['F0_temas']) * I * I * 1.2, 'F0'); koy('RS1', S['RS1'] * I * I, 'RS1.1', 'RS1.4'); s.tj = {}
        for ad, pay in [('Q2' + h, M / 4) for h in 'ABCD'] + [('Q1A', E), ('Q1B', E)]:
            p = ad + '.3' if ad + '.3' in s.pad else ad; tp = T[s.pad[p]].max(); esit = S['Q_esitsiz'] if ad == 'Q2A' else 1; w = S['Q'] * (pay * esit) ** 2 * (1 + S['Q_isi'] * max(0, tp - 25)); koy('MOSFET', w, p); s.tj[ad] = tp + S['jc'] * w
        for j, a in (('J_BAT', I), ('J_ESC', M)): koy('XT60', 2 * S['XT'] * S['XT_kart'] * a * a, j)
        koy('X0', 8 * S['X0'] * S['X0_kart'] * (E / 4) ** 2, *['X0.%d' % i for i in s.x0]); koy('F1', S['F1'] * E * E, 'F1'); w5 = .4 if E < 8 else 1.9; koy('U5 + L1', w5 * .75, 'U5'); koy('U5 + L1', w5 * .25, 'L1'); return q

    x0 = (1, 2, 13, 14, 3, 9, 15, 21)

    def kararli(s, I, E, durum, T=None):
        hava, hiz = DURUM[durum]; T = np.full(s.b, hava + 20.) if T is None else T
        for it in range(25):
            g = s.yuzey(T, hava, hiz); y = hava + s.cg(s.kaynak(T, I, E), g, T - hava); d = abs(y - T).max(); T = y
            if T.max() > 400: break                               # kaçak: kararlı sonuç yok
            if d < .1: break
        return T

    def gecici(s, T, I, E, durum, sure, dt, dur=None):
        hava, hiz = DURUM[durum]; iz = []
        for n in range(int(round(sure / dt))):
            g = s.yuzey(T, hava, hiz) + s.C / dt; T = hava + s.cg(s.kaynak(T, I, E) + s.C / dt * (T - hava), g, T - hava); iz.append(((n + 1) * dt, T.max(), max(s.tj.values())))
            if dur and T.max() > dur: break
        return T, iz

    def izin(s, E, durum, sinir=105., a=15., b=70.):
        T = None                                                  # kararlı en sıcak nokta = sınır olan pil akımı
        for _ in range(7):
            o = (a + b) / 2; T = s.kararli(o, E, durum); a, b = (o, b) if T.max() < sinir else (a, o)
        return a

    def yer(s, T):
        k, j, i = np.unravel_index(T.argmax(), T.shape); x, y = (i + .5) * s.H, (j + .5) * s.H; ad = sorted((min(np.hypot(max(p[3] - x, 0, x - p[5]), max(p[4] - y, 0, y - p[6])) for p in v), r) for r, v in s.pr.items()); return '%s (%.0f, %.0f) %s' % ('F12B'[k], x, y, ad[0][1])

    @property
    def pr(s):
        if not hasattr(s, '_pr'):
            s._pr = {}
            for a in s.D:
                for p in s.D[a]['pad']:
                    if p[0][0] in 'QJXFWLU' or p[0] == 'RS1': s._pr.setdefault(p[0], []).append(p)
        return s._pr


def dok_oku(yol):
    from concurrent.futures import ProcessPoolExecutor
    D = json.load(open(yol))
    with ProcessPoolExecutor(3, initializer=kur, initargs=(D,)) as ex: return D, dict(zip([i for i, _ in YOLLAR], ex.map(joule, [i for i, _ in YOLLAR])))


if __name__ == '__main__':
    import time
    t0 = time.time(); D, J = dok_oku(sys.argv[1]); hs = [float(h) for h in sys.argv[2:]] or [1., .5]; son = {}
    for H in hs:
        K = Kart(D, H, J); print('\nızgara %.2f mm  (%.0f sn)' % (H, time.time() - t0)); print('%-7s %4s %4s %6s %9s %9s %8s %8s  %s' % ('durum', 'A', 'E', 'W', 'kart °C', 'ort °C', 'Tj Q2', 'X0 °C', 'en sıcak yer')); T = None
        for d, I, E in [('masa', 20, 5), ('fan', 30, 5), ('fan', 40, 5), ('fan', 60, 5), ('fan', 40, 14), ('fansiz', 30, 5), ('fansiz', 40, 5)]:
            T = K.kararli(I, E, d); w = sum(K.w.values()); x = max(T[K.pad['X0.%d' % i]].max() for i in K.x0); son.setdefault((d, I, E), []).append(round(float(T.max()), 1))
            print('%-7s %4d %4d %6.1f %9.1f %9.1f %8.1f %8.1f  %s' % (d, I, E, w, T.max(), T.mean(), max(v for k, v in K.tj.items() if k[:2] == 'Q2'), x, K.yer(T))); print('        ' + ', '.join('%s %.2f' % q for q in K.w.items()))
        T0 = K.kararli(30, 5, 'fan')
        T, iz = K.gecici(T0, 100, 5, 'fan', 2, .25); print('30 A üstüne 100 A 2 sn: en sıcak %.1f → %.1f °C, MOSFET kavşağı %.1f °C, %s' % (T0.max(), iz[-1][1], max(q[2] for q in iz), K.yer(T)))
        for I in (60, 80):
            T, iz = K.gecici(T0, I, 5, 'fan', 900, 5, 105); print('30 A üstüne %d A: %s' % (I, '105 °C\'yi %.0f sn sonra geçer' % iz[-1][0] if iz[-1][1] > 105 else '900 sn\'de %.0f °C' % iz[-1][1]))
    print('\nızgara farkı (°C):', son); K = Kart(D, 1., J)
    print('kart ≤ 105 °C için sürekli pil akımı (1 mm ızgara):')
    for d, E, not_, deg in [('fan', 5, '', {}), ('fansiz', 5, '', {}), ('fan', 14, 'X0 tam yük', {}), ('fan', 5, 'XT60 ısısının tamamı karta', dict(XT_kart=1.)), ('fan', 5, 'F0 temas direnci 3 kat', dict(F0_temas=3e-4)), ('fan', 5, 'ışınım yarım', dict(gorus=.35)), ('fan', 5, 'MOSFET oturtma ve pay %50 kötü', dict(Q_esitsiz=1.8)), ('fan', 5, 'altta hiç taşınım yok', dict(alt_kisit=0.))]:
        eski = {k: SABIT[k] for k in deg}; SABIT.update(deg); print('  %-7s E = %2d A  %4.0f A  %s' % (d, E, K.izin(E, d), not_)); SABIT.update(eski)
