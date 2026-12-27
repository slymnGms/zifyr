#!/usr/bin/env python3
"""Bir bölge kartını baştan üretir ve sınar: zone_*.kicad_pcb → KiCad denetimi (_drc.json) → bacak karşılaştırması → akım yolları (_akim.json) → _kart.png, _katlar.png (ZONE_R için _arka.png).
    python3 bolge_hepsi.py /…/KiCad.app/Contents F|R          (yerleşim ve yollar değişmişse önce: bolge_yer.py, bolge_yol.py)

_drc.json kart dosyasının özetini de taşır: kart değişip denetim tekrarlanmazsa test yakalar."""
import hashlib, json, os, subprocess, sys, tempfile
from collections import Counter
BU = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, BU)
import bolge_yer as T


def sina(s, pad):
    """KiCad'den geri okunan bacaklar = yerleşim + devre: yer ve ağ."""
    Y = json.load(open(os.path.join(BU, s.dosya + '_yerles.json')))['yer']; b = json.load(open(pad)); kotu = []; n = 0
    for r, (x, y, a, alt) in Y.items():
        h = [(q[1] + x, q[2] + y, q[0] if q[0] not in (None, 'NC') else '') for q in s.geo(r, a, alt)[1]]; g = [(q[2], q[3], q[1]) for q in b[r]]; n += len(h)
        if len(h) != len(g) or any(not any(abs(i[0] - j[0]) < .02 and abs(i[1] - j[1]) < .02 and i[2] == j[2] for j in g) for i in h): kotu.append(r)
    print('%d bacak karşılaştırıldı, tutmayan parça: %s' % (n, kotu or 'yok')); return not kotu


def denetle(cli, kart, t):
    subprocess.run([cli, 'pcb', 'drc', '--format', 'json', '--severity-all', '-o', t, kart], check=True, stdout=subprocess.DEVNULL); d = json.load(open(t)); v = d['violations']; oz = lambda y: hashlib.sha256(open(y, 'rb').read()).hexdigest()
    yer = lambda q: q['type'] + ': ' + ' | '.join('%s (%.1f, %.1f)' % (i['description'], i['pos']['x'] - 100, i['pos']['y'] - 50) for i in q['items'])
    o = dict(kart_sha256=oz(kart), kural_sha256=oz(kart[:-3] + 'pro'), kicad=d['kicad_version'], hata=sum(q['severity'] == 'error' for q in v), baglanmamis=len(d['unconnected_items']), uyari=dict(Counter(q['type'] for q in v if q['severity'] == 'warning')),
             hatalar=[yer(q) for q in v if q['severity'] == 'error'] + [yer(q) for q in d['unconnected_items']])
    with open(kart[:-10] + '_drc.json', 'w') as f: json.dump(o, f, ensure_ascii=False, indent=1)
    print('KiCad denetimi: %d hata, %d bağlanmamış, uyarı %s' % (o['hata'], o['baglanmamis'], o['uyari']), *o['hatalar'][:40], sep='\n  '); return not o['hata'] and not o['baglanmamis']


if __name__ == '__main__':
    K, z = sys.argv[1:3]; s = T.kart(z); kp, cli = K + '/Frameworks/Python.framework/Versions/Current/bin/python3', K + '/MacOS/kicad-cli'; kos = lambda *a: subprocess.run(a, check=True, cwd=BU, env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}); kart = os.path.join(BU, s.dosya + '.kicad_pcb'); ad = lambda q: s.dosya + '_' + q
    with tempfile.TemporaryDirectory() as t:
        kos(kp, 'bolge_kart.py', z, t + '/pad.json'); iyi = sina(s, t + '/pad.json') & denetle(cli, kart, t + '/drc.json'); kos(kp, 'bolge_dok.py', kart, t + '/dok.json'); kos(sys.executable, 'bolge_katlar.py', z, t + '/dok.json', ad('katlar.png')); kos(sys.executable, 'bolge_akim.py', z, t + '/dok.json')
    for yuz, cik in (('top', 'kart.png'), ('bottom', 'arka.png'))[:2 if z == 'R' else 1]: kos(cli, 'pcb', 'render', '--side', yuz, '--quality', 'basic', '--use-board-stackup-colors', '-w', '1800', '-h', str(round(1800 * s.BOY / s.EN)), '-o', ad(cik), kart)
    if os.path.exists(kart[:-3] + 'prl'): os.remove(kart[:-3] + 'prl')             # KiCad'in kişisel ayar dosyası
    sys.exit(not iyi)
