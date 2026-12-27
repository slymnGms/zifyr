#!/usr/bin/env python3
"""Park sensörü V+ önerisi: netlist.json'da gereken değişikliğin tamamı. Asıl dosyayı KENDİLİĞİNDEN değiştirmez.

    python3 elektrik/bolge/vpark_onerisi.py                    değişiklikleri listeler
    python3 elektrik/bolge/vpark_onerisi.py --yaz DOSYA        öneriyi verilen netlist kopyasına (ya da birleştirirken aslına) yazar

Uygulandıktan sonra: python3 -B denetim.py ve python3 -B denetim.py --tablo (fisler.md tabloları)."""
import copy, json, os, sys
BU = os.path.dirname(os.path.abspath(__file__))
ASIL = os.path.join(BU, '..', 'netlist.json')
PTC = 'PTC 0,5 A tutma, 15 V (Bourns MF-MSMF050-2)'
ELEMAN = [dict(ad='F_PK' + k, tur='sigorta', kart=kart, a=a, b='VPARK_' + k, A=0.5, r_mohm=300, parca=PTC)
          for k, kart, a in (('F', 'ZONE_F', 'VBAT_F'), ('R', 'ZONE_R', 'VBAT_R'), ('M', 'ANA', 'VBAT'))]


def dok(o, g=0):
    """netlist.json'un yazım biçimi: içinde sözlük / liste olmayan her şey tek satır (dosya aynen geri yazılabiliyor)."""
    ic = list(o.values()) if isinstance(o, dict) else o if isinstance(o, list) else ()
    if not any(isinstance(x, (dict, list)) for x in ic):
        return json.dumps(o, ensure_ascii=False)
    b = ' ' * (g + 1); s = ',\n'
    if isinstance(o, dict):
        return '{\n' + s.join(b + json.dumps(k, ensure_ascii=False) + ': ' + dok(v, g + 1) for k, v in o.items()) + '\n' + ' ' * g + '}'
    return '[\n' + s.join(b + dok(v, g + 1) for v in o) + '\n' + ' ' * g + ']'


def uygula(n):
    """(yeni netlist, değişiklik satırları). İkinci kez uygulanınca hiçbir şey değiştirmez."""
    n = copy.deepcopy(n); d = []
    var = {e['ad'] for e in n['elemanlar']}
    for e in ELEMAN:
        if e['ad'] not in var:
            n['elemanlar'].append(dict(e)); d.append('elemanlar + %s: %s → %s, %s (%s)' % (e['ad'], e['a'], e['b'], e['parca'], e['kart']))
    for f in n['fisler']:
        ad = f['ad']
        if ad[:3] in ('F_P', 'R_P', 'YL_', 'YR_') and ad[-2] == 'P':
            hat = 'VPARK_' + (ad[0] if ad[0] in 'FR' else 'M')
            for uc in 'ab':
                p = f[uc]['pimler'][0]
                if p['hat'] != hat:
                    d.append('%s-%s pim 1: %s → %s, işlev VBAT, i_max 0,02' % (ad, uc, p['hat'], hat)); p.update(hat=hat, i_max=0.02, i_tip=0.015, islev='VBAT')
        if ad in ('X3L', 'X3R'):
            for uc, yon in (('a', 'c'), ('b', 'g')):
                p = f[uc]['pimler'][6]
                if p['hat'] != 'VPARK_M':
                    awg = f[uc]['pimler'][3].get('awg')
                    d.append('%s-%s pim 7: %s → VPARK_M, i_max 0,04, tel eklenir' % (ad, uc, p['hat'])); p.update(hat='VPARK_M', yon=yon, i_max=0.04, i_tip=0.03, awg=awg, islev='VBAT')
    for y in n['yukler']:
        if y['ad'].startswith('Park '):
            hat = 'VPARK_' + (y['fis'][0] if y['fis'][0] in 'FR' else 'M')
            if y['ag'] != hat:
                d.append('yük %s: %s → %s, i_max 0,02' % (y['ad'], y['ag'], hat)); y.update(ag=hat, i_max=0.02, i_sur=0.02)
    return n, d


if __name__ == '__main__':
    yol = sys.argv[2] if sys.argv[1:2] == ['--yaz'] and len(sys.argv) > 2 else None
    with open(yol or ASIL) as c:
        n, d = uygula(json.load(c))
    print('\n'.join(d) or 'zaten uygulanmış')
    if yol:
        metin = dok(n) + '\n'
        with open(yol, 'w') as c:
            c.write(metin)
        print('yazıldı: %s' % yol)
