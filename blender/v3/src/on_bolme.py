"""on_bolme.py - alt on bolme: on perde ile kat levhasi arasindaki yatay aciklik + sasi bolmesinin on agzi + on teker yuvasina acik iki yan (havalandirma.md § 12).
Uc PETG baski: on_bolme (raf + dik sac + alt yanlar) ve ona yapisan on_bolme_yan_L/R. Kat levhasinin mevcut iki on vidasiyla (v_katon) levhanin altina sikisir; kat ve iskeletle birlikte kalkar.
Donen / oynayan parcaya dokunmaz: saft ve servo yuvalari ALTTAN ACIK (govde yukari cekilince siyrilir), hepsi rijit, direksiyon yaninda esnek dudak yok. Alt kenar sasi tabanindan 4 mm yukarida: su cikar.
Olculer cm; x sol +, s burundan."""
from mathutils import Vector

import alt_taban as at
import moduller
import ortak as o
import tutucu as tt

T = .12                                 # sac kalinligi (3 cevre)
Z0, ZU = 1.9, tt.KAT_Z - .3             # alt kenar, raf ustu = kat levhasinin alti
SAC_S = 16.65                           # dik sacin on yuzu: direksiyonun en arkadaki noktasi s 16,30
RAF_S = 15.64                           # raf on kenari: on perdenin arka yuzu s 15,56
YAN_X, YAN_S = 8.17, 19.25              # yanlarin dis yuzu: davlumbaz etegi x 8,33; teker en iceride x 8,9
SAFT = (-.3, 1.0, 4.9)                  # orta saft yuvasi x0, x1, tavan (saft O11,6; z 3,0-4,2)
SERVO = (-6.3, -.3)                     # direksiyon servosu yuvasi (tavani raf)
YAN_ZT = 8.9                            # ust yanlarin tepesi: kablo kanali z 9,0
YAN_SOL_S = 18.6                        # sol ust yan burada biter: X3L kablosu ve kiskaci arkasindan gecer


def Y(s):
    return s - o.HL


def build(coll):
    m = 'at_panel'
    g = o.G('on_bolme', coll)
    xi = YAN_X - T - .18
    dis = [(-7.55, RAF_S), (7.55, RAF_S), (YAN_X, 16.35), (YAN_X, YAN_S), (xi, YAN_S), (xi, SAC_S + T)]
    for x, s in reversed(tt.KAT_ASKI_ON[:1]):
        dis += [(x + .5, SAC_S + T), (x + .5, s + .45), (x - .5, s + .45), (x - .5, SAC_S + T)]
    x, s = tt.KAT_ASKI_ON[1]
    dis += [(x + .5, SAC_S + T), (x + .5, s + .45), (x - .5, s + .45), (x - .5, SAC_S + T), (-xi, SAC_S + T), (-xi, YAN_S), (-YAN_X, YAN_S), (-YAN_X, 16.35)]
    delik = [at.daire(x, Y(s), .17) for x, s in tt.KAT_ASKI_ON]
    at.levha(g, [(x, Y(s)) for x, s in dis], delik, ZU - .2, ZU, m)
    ust = ZU - .19
    for x0, x1, z0 in ((SAFT[0], SAFT[1], SAFT[2]), (SAFT[1], YAN_X, Z0), (-YAN_X, SERVO[0], Z0)):      # dik sac
        g.box(((x0 + x1) / 2, Y(SAC_S + T / 2), (z0 + ust) / 2), (x1 - x0 + .002, T, ust - z0), m)
    for sg in (1, -1):                                                                               # alt yanlar
        g.box((sg * (YAN_X - T / 2), Y((SAC_S + YAN_S) / 2), (Z0 + ust) / 2), (T, YAN_S - SAC_S, ust - Z0), m)
    g.done()
    for i, (x, s) in enumerate(tt.KAT_ASKI_ON):
        moduller.tutucu('b_on_bolme_%d' % (i + 1), 'gecme', 'on_bolme', 'deck_plate', (x, s, ZU), (0, 0, 1), 'kulak vida_katon_%d ile levhanin altina sikisir (M3x10)' % (i + 1), 'tezgah')
    for sg, sd in ((1, 'L'), (-1, 'R')):
        g = o.G('on_bolme_yan_' + sd, coll)
        se = YAN_SOL_S if sg > 0 else YAN_S
        p = [(7.52, 15.66), (YAN_X, 16.35), (YAN_X, se), (YAN_X - T, se), (YAN_X - T, 16.40), (7.36, 15.66)]
        p = [(sg * a, Y(b)) for a, b in p]
        at.levha(g, p if sg > 0 else p[::-1], [], ZU, YAN_ZT, m)
        g.done()
        moduller.tutucu('b_on_bolme_yan_' + sd, 'yapistirma', 'on_bolme_yan_' + sd, 'on_bolme', (sg * (YAN_X - T / 2), 17.5, ZU), (0, 0, -1), 'epoksi', 'tezgah')
