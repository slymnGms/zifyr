#!/usr/bin/env python3
"""kamera_yerles.json → kamera_yollar.json. Çizici GÜÇ KARTI'nınkidir (../../kicad/yol.c), girdi biçimi bölge kartlarınınki.   python3 kamera_yol.py [tur] [tohum sayısı] [ilk tohum]"""
import json, math, os, subprocess, sys, tempfile
import kamera_bakir
import kamera_yer
L = kamera_yer.kopya('bolge_yol'); L.K, L.T = kamera_bakir.K, kamera_yer.T
BU = os.path.dirname(os.path.abspath(__file__)); s = L.T.kart('K')


def girdi(yol):
    """ESD'lerin GND bacağı, önündeki dikiş deliğine dolu alanla bağlıdır: çizici ayrıca delik açmasın."""
    L.girdi('K', yol); g = L.aglar('K')['GND']; Y_ = json.load(open(os.path.join(BU, 'kamera_yerles.json')))['yer']; M = [Y_[q[3]][:2] for q in kamera_yer.D.KAMERA.values()]; o = []; n = 0
    for h in open(yol):
        q = h.split()
        if q[0] == 'PAD' and int(q[1]) == g and any(abs((float(q[3]) + float(q[5])) / 2 - x) < .01 and abs((float(q[4]) + float(q[6])) / 2 - y - 1.137) < .02 for x, y in M): q[-1] = '-1'; n += 1; h = ' '.join(q) + '\n'
        o.append(h)
    assert n == len(M), n
    with open(yol, 'w') as f: f.writelines(o)


def ikiz(D):
    """Aynı güç yamasında 0,55 mm'den yakın iki delikten biri atılır."""
    A = []
    for q in D:
        if not (q[0] in L.K.DUZLEM['K'] and any(b[0] == q[0] and math.dist(b[1:3], q[1:3]) < .55 for b in A)): A.append(q)
    return A


if __name__ == '__main__':
    tur, say, ilk = (sys.argv[1:] + ['80', '3', '0'][len(sys.argv) - 1:])[:3]
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(['cc', '-O3', '-DNX=%d' % (s.EN * 10 + 1), '-DNY=%d' % (s.BOY * 10 + 1), '-DVIA_REZ=%d' % L.K.DELIK_BEDEL['K'], '-o', t + '/yol', os.path.join(BU, '..', '..', 'kicad', 'yol.c'), '-lm'], check=True); girdi(t + '/g')
        ps = [subprocess.Popen([t + '/yol', t + '/g', '%s/c%d' % (t, i), str(i + int(ilk)), tur], stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL) for i in range(int(say))]; [p.wait() for p in ps]; S = sorted((L.oku('K', '%s/c%d' % (t, i)) for i in range(len(ps))), key=L.not_ver)
    p, Y, D = S[0]; D = ikiz(D); print('puan %s; %d yol parçası, %.0f mm, %d delik + %d dikiş' % ([tuple(round(q, 1) for q in L.not_ver(q)) for q in S], len(Y), L.boy(Y), len(D), len(L.K.dikis('K'))))
    with open(os.path.join(BU, 'kamera_yollar.json'), 'w') as f: json.dump(dict(puan=p[0], tek=p[1], yol=Y, delik=D), f)
    sys.exit(bool(p[0]))
