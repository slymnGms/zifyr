#!/usr/bin/env python3
"""serit_yerles.json → serit_yollar.json. Çizici GÜÇ KARTI'nınkidir (../../kicad/yol.c), girdi biçimi bölge kartlarınınki.   python3 serit_yol.py [tur] [tohum sayısı] [ilk tohum]"""
import json, math, os, subprocess, sys, tempfile
import serit_bakir
import serit_yer
L = serit_yer.kopya('bolge_yol'); L.K, L.T = serit_bakir.K, serit_yer.T
BU = os.path.dirname(os.path.abspath(__file__)); s = L.T.kart('S'); _girdi = L.girdi


def girdi(yol):
    _girdi('S', yol)
    with open(yol) as f: t = f.read()
    with open(yol, 'w') as f: f.write(t.replace('\n', '\n' + ''.join('YASAK 9 %.3f %.3f %.3f %.3f 3.2\n' % (x, y, x, y) for x, y in s.VIDA), 1))      # M2,5 altıgen ara direk köşeden köşeye 5,8 mm: altından yol geçmez


def ikiz(D):
    """Aynı güç yamasında 0,55 mm'den yakın iki delikten biri atılır (yama üç katta dolu, bağlantı kopmaz; matkap payı kalır)."""
    A = []
    for q in D:
        if not (q[0] in L.K.DUZLEM['S'] and any(b[0] == q[0] and math.dist(b[1:3], q[1:3]) < .55 for b in A)): A.append(q)
    return A


if __name__ == '__main__':
    tur, say, ilk = (sys.argv[1:] + ['80', '3', '0'][len(sys.argv) - 1:])[:3]
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(['cc', '-O3', '-DNX=%d' % (s.EN * 10 + 1), '-DNY=%d' % (s.BOY * 10 + 1), '-DVIA_REZ=%d' % L.K.DELIK_BEDEL['S'], '-o', t + '/yol', os.path.join(BU, '..', '..', 'kicad', 'yol.c'), '-lm'], check=True); girdi(t + '/g')
        ps = [subprocess.Popen([t + '/yol', t + '/g', '%s/c%d' % (t, i), str(i + int(ilk)), tur]) for i in range(int(say))]; [p.wait() for p in ps]; S = sorted((L.oku('S', '%s/c%d' % (t, i)) for i in range(len(ps))), key=L.not_ver)
    p, Y, D = S[0]; D = ikiz(D); print('puan %s; %d yol parçası, %.0f mm, %d delik + %d dikiş' % ([tuple(round(q, 1) for q in L.not_ver(q)) for q in S], len(Y), L.boy(Y), len(D), len(L.K.dikis('S'))))
    with open(os.path.join(BU, 'serit_yollar.json'), 'w') as f: json.dump(dict(puan=p[0], tek=p[1], yol=Y, delik=D), f)
    sys.exit(bool(p[0]))
