# -*- coding: utf-8 -*-
"""ana_pcb.py - ANA KART'in cizilmis hali (elektrik/ana/kicad: yerles.json + kilif.json). Parca yeri ve govde olcusu buradan okunur, modelde elle yazilmaz.

Kart ekseni: u = KiCad x, v = 120 - KiCad y (mm; baslangic kartin sag on kosesi, u aracin soluna artar). Arac: x = ANA x0 + u / 10, s = ANA s0 + v / 10 (cm).
Fislerin ust yuksekligi ve 3568 yuvasi (T): elektrik/ana/ana_yer.py -> K. ESP32 modulu 8,5 mm sokette; ustu karttan 15,7 mm."""
import os
import sys
_K = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'elektrik', 'ana', 'kicad')
sys.path.insert(0, os.path.normpath(_K))
import ana_yerlestir as T   # noqa: E402
import moduller   # noqa: E402
import json   # noqa: E402

YER = json.load(open(os.path.join(_K, 'yerles.json'), encoding='utf-8'))['yer']
PAY = .25                                                      # kilif.json'daki cevre kutusu govdeden (ve pedden) bu kadar genis
FIS = {'ANA_X1': 'X1', 'ANA_X2': 'X2', 'ANA_X3L': 'X3L', 'ANA_X3R': 'X3R', 'ANA_X5': 'X5', 'ANA_X6': 'X6', 'ANA_X7': 'X7', 'ANA_KGPS': 'K_GPS', 'ANA_KPI': 'K_PI', 'ANA_X8L': 'X8L', 'ANA_X8R': 'X8R'}
if moduller.SERIT:
    FIS['ANA_KBEYIN'] = 'K_BEYIN'                               # serit kapaliyken fis yalniz bir govdedir, soket degil
# ESP32-S3-DevKitC-1, iki 1 x 22 disi baslikta: 1. bacak satirindan USB kenarina 61,34, anten ucuna 7,66 mm (ana_kilif.py). Baslik 8,5 + igne govdesi 2,5 + kart 1,6
ESP = dict(usb=61.34, anten=7.66, en=25.4, sira=11.43, baslik=8.5, alt=11.0, ust=12.6, ekran=15.7)
SOKUK = ('U1', 'X0')                                            # ayri cizilir
KISA = ('TestPad', 'JP')                                        # govdesi yok
RENK = {'KEY3568': 'fuse', '2410': 'fuse', '1812': 'fuse', 'D8x11.5': 'cap', 'POL2866': 'pcb_blue', 'GY521': 'pcb_blue'}


def _uv(x, y):
    return x, T.BOY - y


def _kutu(ref, q):
    """KiCad yerel kutusu -> (u0, u1, v0, v1)"""
    x, y, a, alt = YER[ref]
    k = T._kutu(q, a, alt)
    return x + k[0], x + k[2], T.BOY - y - k[3], T.BOY - y - k[1]


def agiz(ref):
    """Fisin agiz ortasi (u, v), 1. bacagin yerinden (ana_yerlestir.fis_yer'in tersi)."""
    x, y, a, alt = YER[ref]
    kl = T.G.P[ref]['kilif']
    o, d = T.DERIN[kl]
    dx, dy = T.donus(*((d, o) if kl.startswith('Nano') else (o, -d) if kl.startswith('Mi') else (o, d)), a, alt)
    return _uv(x + dx, y + dy)


def govde(ref):
    """Fis govdesi: (en, agizdan geriye derinlik) mm. Lehim uclari govdenin disinda kalabilir."""
    u0, u1, v0, v1 = _kutu(ref, T.kilif(ref)['parca'][0])
    v = agiz(ref)[1]
    return round(u1 - u0 - 2 * PAY, 3), round((v1 - PAY - v) if abs(v0 + PAY - v) < abs(v1 - PAY - v) else (v - v0 - PAY), 3)


def kutu(ref):
    """Govde kutusu (u0, u1, v0, v1) mm."""
    u0, u1, v0, v1 = _kutu(ref, T.kilif(ref)['kutu'])
    return u0 + PAY, u1 - PAY, v0 + PAY, v1 - PAY


def merkez(ref):
    x, y = YER[ref][:2]
    return _uv(x, y)


def esp():
    """ESP32 modulu: eksen u, USB kenari v, on (anten) kenari v."""
    x, y, _a, _alt = YER['U1']
    u, v = _uv(x, y)
    return dict(ESP, u=u, v_usb=v + ESP['usb'], v_on=v - ESP['anten'], v_sira=(v - 1.27, v + 21 * 2.54 + 1.27))


def YUK(ref, kl):
    """Govde yuksekligi (T). 0603 direnc kondansatorden alcaktir."""
    return .55 if kl == '0603' and ref[0] == 'R' else T.YUK[kl]


def parcalar():
    """Fis, X0 ve ESP32 disindaki her govde: (ref, u0, u1, v0, v1, yukseklik mm, malzeme). Dizilmeyen (DNP) parca yok."""
    out = []
    for ref in YER:
        kl = T.G.P[ref]['kilif']
        if ref in SOKUK or ref in FIS.values() or kl in KISA or not T.G.takili(ref):
            continue
        u0, u1, v0, v1 = _kutu(ref, T.kilif(ref)['kutu'])
        out.append((ref, u0 + PAY, u1 - PAY, v0 + PAY, v1 - PAY, YUK(ref, kl), RENK.get(kl, 'chip')))
    return out


if __name__ == '__main__':                                      # python3 ana_pcb.py: eski model yerleriyle kiyas
    for r in FIS.values():
        if r in T.MODEL:
            m = T.MODEL[r]
            q = agiz(r)
            print('%-6s model (%.2f, %.2f)  kart (%.2f, %.2f)  fark (%+.2f, %+.2f)  govde %s' % (r, m[0], m[1], *q, q[0] - m[0], q[1] - m[1], govde(r)))
    e = esp()
    print('U1     model USB kenari (%.2f, %.2f)  kart (%.2f, %.2f)' % (*T.MODEL['U1'][:2], e['u'], e['v_usb']))
    for p in parcalar():
        if p[5] > 3:
            print('%-6s u %.1f-%.1f v %.1f-%.1f h %.1f' % p[:6])
