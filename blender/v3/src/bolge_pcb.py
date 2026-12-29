# -*- coding: utf-8 -*-
"""bolge_pcb.py - ZONE_F ve ZONE_R'nin cizilmis hali (elektrik/bolge/kicad: zone_*_yerles.json + kilif.json). Fis, vida, dis hat ve govde olcusu buradan okunur, modelde elle yazilmaz.

Kart ekseni (mm): u = KiCad x, v = BOY - KiCad y; ZONE_F'ye ustten, ZONE_R'ye bilesen (on) yuzunden bakilir. Govde yukseklikleri (T): bolge_yer.YUK."""
import json
import os
import sys
_K = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'elektrik', 'bolge', 'kicad')
sys.path.insert(0, os.path.normpath(_K))
import bolge_yer as T   # noqa: E402

# modeldeki soket adi -> karttaki parca; ikinci deger demet.FIS tipi
FIS = {'F': {'ZF_X1': ('X1', 'mf8'), 'ZF_FL1': ('F_L1', 'nf5'), 'ZF_FPL': ('F_PL', 'nf4'), 'ZF_FE5': ('F_E5', 'nf6d'), 'ZF_FPR': ('F_PR', 'nf4'), 'ZF_FEK': ('F_EK', 'nf8d')},
       'R': {'ZR_X2': ('X2', 'mf8'), 'ZR_RL4': ('R_L4', 'nf5'), 'ZR_X4L': ('X4L', 'nf6d'), 'ZR_RPL': ('R_PL', 'nf4'), 'ZR_X4R': ('X4R', 'nf6e'), 'ZR_RPR': ('R_PR', 'nf4'), 'ZR_REK': ('R_EK', 'nf8d')}}
# dizilmeyen secenek fisleri: (parca, tip, moduller.OPSIYON anahtari). Fis yalniz secenek acikken takilir; yeri kartta hep ayrili
EK = {'F': {'ZF_FE1': ('F_E1', 'servo', 'kalkan'), 'ZF_FLID': ('F_LID', 'nf2', 'kapak_algi')},
      'R': {'ZR_RE2': ('R_E2', 'servo', 'hava_freni'), 'ZR_RE8': ('R_E8', 'servo', 'sarj_kapak_servo'), 'ZR_RTC': ('R_TC', 'nf4d', 'sht40'), 'ZR_RLID': ('R_LID', 'nf3', 'kapak_algi')}}
import kablo_duzeni as kd   # noqa: E402
if kd.YENI:                                                    # park sensorleri 8'li EK fisinde: eski dort yuva cizilmez (KiCad karti ayni)
    FIS = {z: {ad: q for ad, q in f.items() if q[0] not in kd.ESKI_ZONE} for z, f in FIS.items()}
PAY = .25                                                      # kilif.json'daki cevre kutusu govdeden (ve pedden) bu kadar genis
RENK = {'2410': 'fuse', '1812': 'fuse', 'D8 SMD': 'cap', 'D6,3 SMD': 'cap', 'D10 SMD': 'cap', 'ESP32-S3-MINI-1': 'silver'}
GOVDESIZ = ('delik 1x6', 'ped-mini')
SERVO_H = 8.7                                                  # servo basligi: pin ucu karttan (demet.soket'in cizimi)


class Kart:
    def __init__(s, z):
        s.z, s.T = z, T.kart(z)
        s.en, s.boy = s.T.EN, s.T.BOY
        s.yer = json.load(open(os.path.join(_K, s.T.dosya + '_yerles.json'), encoding='utf-8'))['yer']
        s.vida = [(x, s.boy - y) for x, y in s.T.VIDA]
        s.dis = [(x, s.boy - y) for x, y in s.T.dis()]
        s.fis = {ad: q[0] for ad, q in FIS[z].items()}
        if z == 'F':                                            # X9'un 12. deligi (tipali): (sutun -u'dan, sira -v / +v)
            p, q = next(p for p in s.T.geo('X9', s.yer['X9'][2])[1] if p[6] == '12'), s.T.MODEL['X9']
            du, dv = s.yer['X9'][0] + p[1] - q[0], s.boy - s.yer['X9'][1] - p[2] - q[1]
            s.x9_kesik = (round(du / 2.54 + 2.5), 1 if dv > 0 else -1)

    def _govde(s, ref):
        x0, y0, x1, y1 = s.T.govde(ref, s.yer[ref])
        return x0, x1, s.boy - y1, s.boy - y0

    def soket(s, ref):
        """dict: agiz (u, v), yon (+-1: u, +-2: v boyunca yatik; 0: dik), arka yuzde mi, govde (en, derinlik, yukseklik) mm - demet.soket sirasi."""
        u0, u1, v0, v1 = s._govde(ref)
        alt, h = bool(s.yer[ref][3]), s.T.yuk(ref)
        if ref in s.T.YATIK:
            yon = s.T.YATIK[ref][2]
            if abs(yon) == 2:                                   # +-v boyunca yatik
                return dict(agiz=((u0 + u1) / 2, v1 if yon > 0 else v0), yon=yon, alt=alt, govde=(u1 - u0, v1 - v0, h), en_u=True)
            return dict(agiz=(u1 if yon > 0 else u0, (v0 + v1) / 2), yon=yon, alt=alt, govde=(v1 - v0, u1 - u0, h), en_u=False)
        if s.T.kl(ref) == 'servo 1x3':
            h = SERVO_H
        en_u = u1 - u0 >= v1 - v0                               # dik fisin pim sirasi u boyunca mi
        return dict(agiz=((u0 + u1) / 2, (v0 + v1) / 2), yon=0, alt=alt, govde=((u1 - u0, h, v1 - v0) if en_u else (v1 - v0, h, u1 - u0)), en_u=en_u)

    def parcalar(s):
        """Fis disindaki her takili govde: (ref, u0, u1, v0, v1, yukseklik mm, malzeme). Hepsi bilesen yuzunde. Lehim pedi dahil cevre."""
        out = []
        for ref, (x, y, a, alt) in s.yer.items():
            kl = s.T.kl(ref)
            if ref in s.fis.values() or kd.YENI and ref in kd.ESKI_ZONE or alt and s.T.P[ref]['dnp'] or kl in GOVDESIZ or s.T.P[ref]['dnp']:
                continue
            assert not alt, ref + ' arka yuzde'
            for k in s.T.geo(ref, a, alt)[2]:
                out.append((ref, x + k[0] + PAY, x + k[2] - PAY, s.boy - y - k[3] + PAY, s.boy - y - k[1] - PAY, s.T.yuk(ref), RENK.get(kl, 'chip')))
        return out

    def kuyruk(s):
        """Delikli bacaklarin yeri: (u, v, parca arka yuzde mi). Yalniz takili parcalar."""
        return [(x + p[1], s.boy - y - p[2], alt) for ref, (x, y, a, alt) in s.yer.items() if not s.T.P[ref]['dnp'] and not (kd.YENI and ref in kd.ESKI_ZONE) and s.T.kl(ref) not in GOVDESIZ
                for p in s.T.geo(ref, a, alt)[1] if p[5] and p[6]]


_kart = {}


def kart(z):
    if z not in _kart:
        _kart[z] = Kart(z)
    return _kart[z]


if __name__ == '__main__':                                      # python3 bolge_pcb.py: okunan yerler
    for z_ in 'FR':
        k_ = kart(z_)
        print('ZONE_' + z_, k_.en, k_.boy, 'vida', k_.vida)
        for ad_, r_ in list(k_.fis.items()) + [(a_, q_[0]) for a_, q_ in EK[z_].items()]:
            print('  %-9s %-7s' % (ad_, r_), {a_: tuple(round(c, 2) for c in b_) if isinstance(b_, tuple) else b_ for a_, b_ in k_.soket(r_).items()})
        for p_ in k_.parcalar():
            if p_[5] > 5:
                print('  %-8s u %.1f-%.1f v %.1f-%.1f h %.1f' % p_[:6])
