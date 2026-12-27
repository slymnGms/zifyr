#!/usr/bin/env python3
"""beyin_yerles.json → beyin_yollar.json. Çizici GÜÇ KARTI'nınkidir (../../kicad/yol.c), girdi biçimi bölge kartlarınınki.   python3 beyin_yol.py [tur] [tohum sayısı] [ilk tohum]"""
import json, math, os, subprocess, sys, tempfile
import beyin_bakir
import beyin_yer
L = beyin_yer.kopya('bolge_yol'); L.K, L.T = beyin_bakir.K, beyin_yer.T
BU = os.path.dirname(os.path.abspath(__file__)); s = L.T.kart('B'); _girdi = L.girdi


def girdi(yol):
    _girdi('B', yol); x, y, r = s.fan
    with open(yol) as f: t = f.read()
    with open(yol, 'w') as f: f.write(t.replace('\n', '\nYASAK 15 %.3f %.3f %.3f %.3f %.3f\n' % (x, y, x, y, r + .35), 1))


def ikiz(D):
    """Aynı güç yamasında 0,55 mm'den yakın iki delikten biri atılır (yama üç katta dolu, bağlantı kopmaz; matkap payı kalır)."""
    A = []
    for q in D:
        if not (q[0] in L.K.DUZLEM['B'] and any(b[0] == q[0] and math.dist(b[1:3], q[1:3]) < .55 for b in A)): A.append(q)
    return A


if __name__ == '__main__':
    tur, say, ilk = (sys.argv[1:] + ['80', '3', '0'][len(sys.argv) - 1:])[:3]
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(['cc', '-O3', '-DNX=%d' % (s.EN * 10 + 1), '-DNY=%d' % (s.BOY * 10 + 1), '-DVIA_REZ=%d' % L.K.DELIK_BEDEL['B'], '-o', t + '/yol', os.path.join(BU, '..', '..', 'kicad', 'yol.c'), '-lm'], check=True); girdi(t + '/g')
        ps = [subprocess.Popen([t + '/yol', t + '/g', '%s/c%d' % (t, i), str(i + int(ilk)), tur]) for i in range(int(say))]; [p.wait() for p in ps]; S = sorted((L.oku('B', '%s/c%d' % (t, i)) for i in range(len(ps))), key=L.not_ver)
    p, Y, D = S[0]; D = ikiz(D); print('puan %s; %d yol parçası, %.0f mm, %d delik + %d dikiş' % ([tuple(round(q, 1) for q in L.not_ver(q)) for q in S], len(Y), L.boy(Y), len(D), len(L.K.dikis('B'))))
    with open(os.path.join(BU, 'beyin_yollar.json'), 'w') as f: json.dump(dict(puan=p[0], tek=p[1], yol=Y, delik=D), f)
    sys.exit(bool(p[0]))
