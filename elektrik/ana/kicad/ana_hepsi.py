#!/usr/bin/env python3
"""Kartı baştan üretir ve sınar: ana.kicad_pcb → KiCad denetimi (drc.json) → bacak karşılaştırması → akım yolları (akim.json) → kart.png, katlar.png.
    python3 ana_hepsi.py /…/KiCad.app/Contents          (yerleşim ve yollar değişmişse önce: ana_yerlestir.py, ana_yol.py)

drc.json kart dosyasının özetini de taşır: kart değişip denetim tekrarlanmazsa test yakalar."""
import hashlib, json, os, subprocess, sys, tempfile
from collections import Counter
BU = os.path.dirname(os.path.abspath(__file__)); KART = os.path.join(BU, 'ana.kicad_pcb'); sys.path.insert(0, BU)


def sina(pad):
    """KiCad'den geri okunan bacaklar = yerleşim + netlist: yer ve ağ."""
    import ana_yerlestir as T
    Y = json.load(open(os.path.join(BU, 'yerles.json')))['yer']; b = json.load(open(pad)); kotu = []; n = 0
    for r, (x, y, a, alt) in Y.items():
        h = [(q[1] + x, q[2] + y, q[0] if q[0] not in (None, 'NC') else '') for q in T.geo(r, a, alt)[1]]; g = [(q[2], q[3], q[1]) for q in b[r]]; n += len(h)
        if len(h) != len(g) or any(not any(abs(i[0] - j[0]) < .02 and abs(i[1] - j[1]) < .02 and i[2] == j[2] for j in g) for i in h): kotu.append(r)
    print('%d bacak karşılaştırıldı, tutmayan parça: %s' % (n, kotu or 'yok')); return not kotu


def denetle(cli, t):
    subprocess.run([cli, 'pcb', 'drc', '--format', 'json', '--severity-all', '-o', t, KART], check=True, stdout=subprocess.DEVNULL); d = json.load(open(t)); v = d['violations']
    o = dict(kart_sha256=hashlib.sha256(open(KART, 'rb').read()).hexdigest(), kural_sha256=hashlib.sha256(open(KART[:-3] + 'pro', 'rb').read()).hexdigest(), kicad=d['kicad_version'], hata=sum(q['severity'] == 'error' for q in v), baglanmamis=len(d['unconnected_items']), uyari=dict(Counter(q['type'] for q in v if q['severity'] == 'warning')),
             hatalar=[q['type'] + ': ' + ' | '.join(i['description'] for i in q['items']) for q in v if q['severity'] == 'error'])
    with open(os.path.join(BU, 'drc.json'), 'w') as f: json.dump(o, f, ensure_ascii=False, indent=1)
    print('KiCad denetimi: %d hata, %d bağlanmamış, uyarı %s' % (o['hata'], o['baglanmamis'], o['uyari'])); return not o['hata'] and not o['baglanmamis']


if __name__ == '__main__':
    K = sys.argv[1]; kp, cli = K + '/Frameworks/Python.framework/Versions/Current/bin/python3', K + '/MacOS/kicad-cli'; kos = lambda *a: subprocess.run(a, check=True, cwd=BU)
    with tempfile.TemporaryDirectory() as t:
        kos(kp, 'ana_kart.py', t + '/pad.json'); iyi = sina(t + '/pad.json') & denetle(cli, t + '/drc.json'); kos(kp, 'ana_dok.py', t + '/dok.json'); kos(sys.executable, 'ana_akim.py', t + '/dok.json'); kos(sys.executable, 'ana_katlar.py', t + '/dok.json', 'katlar.png')
    kos(cli, 'pcb', 'render', '--side', 'top', '--quality', 'basic', '--use-board-stackup-colors', '-w', '1350', '-h', '1800', '-o', 'kart.png', KART); sys.exit(not iyi)
