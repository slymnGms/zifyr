"""ek_yer.py'nin yardımcısı: çizili karttaki bir ağın bakırından, hiçbir eski yola dokunmadan ulaşılabilen yerler (0,1 mm ızgara, 0,2 mm yol, 0,6 mm delik). Yeni bacak oraya konursa yol çizilebilir."""
import os, sys, tempfile
import numpy as np


def dik(M, gx, gy, a, b, c, d, r):
    j0, j1, i0, i1 = max(0, int((b - r) * 10) - 1), int((d + r) * 10) + 2, max(0, int((a - r) * 10) - 1), int((c + r) * 10) + 2; X, Y = gx[j0:j1, i0:i1], gy[j0:j1, i0:i1]
    M[j0:j1, i0:i1] |= np.hypot(np.maximum(np.maximum(a - X, X - c), 0), np.maximum(np.maximum(b - Y, Y - d), 0)) < r - 1e-5


def harita(E, aglar):
    """E: yüklenmiş ek_yol modülü → {ağ: [üst, alt] ulaşılabilir hücreler}; '*' = yeni ağ için: yakınında geçiş deliğine yer olan hücreler"""
    NX, NY = round(E.T.EN * 10) + 1, round(E.T.BOY * 10) + 1; gy, gx = np.mgrid[0:NY, 0:NX] * .1
    with tempfile.TemporaryDirectory() as t: E.girdi(t + '/g'); S = [s.split() for s in open(t + '/g')]
    sonuc = {}
    for ag in aglar:
        n = E.M.AG.get(ag, -9); B = np.zeros((4, NY, NX), bool); V = np.zeros((NY, NX), bool); VY = V.copy(); RZ = np.zeros((4, NY, NX), np.int16); rn = RZ.copy(); K = np.zeros((4, NY, NX), bool)
        for q in S:
            if q[0] == 'PAD':
                m, k = int(q[1]), int(q[2]); a, b, c, d = map(float, q[3:7]); dik(VY, gx, gy, a, b, c, d, .35)
                for l in range(4):
                    if k >> l & 1: dik(B[l] if m != n else K[l], gx, gy, a, b, c, d, .303 if m != n else .01)
                if m != n: dik(V, gx, gy, a, b, c, d, .503)
            elif q[0] == 'YASAK':
                k = int(q[1]); a, b, c, d, r = map(float, q[2:]); dik(V, gx, gy, a, b, c, d, .3 + r); [dik(B[l], gx, gy, a, b, c, d, .1 + r) for l in range(4) if k >> l & 1]
            elif q[0] == 'KENAR':
                r = float(q[1]); e = np.minimum(np.minimum(gx, gy), np.minimum((NX - 1) / 10 - gx, (NY - 1) / 10 - gy)); B |= e < r + .1; V |= e < r + .3
            elif q[0] == 'REZ': m, l, k = map(int, q[1:4]); a, b, c, d = (int(float(t) * 10) for t in q[4:]); RZ[l, b:d + 1, a:c + 1] = k; rn[l, b:d + 1, a:c + 1] = m
        ac = ~(B | (RZ == 255) & (rn != n)); vok = ~V & ~VY; D = (K if ag != '*' else np.broadcast_to(vok, ac.shape)) & ac; on = D.copy()
        while on.any():                                                      # dalga: 8 komşu, uygun yerde delikle kat değişimi
            y = on.copy(); y[:, 1:] |= on[:, :-1]; y[:, :-1] |= on[:, 1:]; z = y.copy(); y[:, :, 1:] |= z[:, :, :-1]; y[:, :, :-1] |= z[:, :, 1:]; y |= (on.any(0) & vok)[None]; on = y & ac & ~D; D |= on
        sonuc[ag] = [D[0], D[3]]
    return sonuc
