"""Sokulebilir ceki kancasi ve kucuk romork. Arac modeline GIRMEZ (yalniz ceki_yuva girer, bkz. ekler.py); tools/fiziki_stl.py uretir, tools/ceki_test.py olcer.

Koordinat: montaj.blend dunyasi (cm; y = s - 29,05), z yerden. Islem bicimi stand.py ile ayni: (op, kutu | silindir).
Kuvvet yolu: ok -> M4 pim -> kafa -> 1,75 mm PLA filament (kesilen pim) -> dil -> 2 x M3 -> sasi plakasi. Govde paneline yuk gelmez.
"""
from fiziki_olcu import CEKI

DY = 29.05
S = lambda s: s - DY                                                     # noqa: E731
PIM_S, PIM_Z = 55.35, 2.62                                               # M4 pim ekseni; kafanin ust yuzu
FIL_S = 54.75                                                            # filament pim
TEKER_R, TEKER_X, TEKER_W, AKS_S = 2.86, 7.15, 1.5, 72.4                 # hazir O57 mm teker (genislik T), aks ekseni
KASA = dict(x=6.0, s0=62.0, s1=80.0, z=3.35, et=.20, taban=.25, h=3.0)


def dil():
    """Alttan vidalanan L: tabana paralel plaka + tamponun arkasinda yukselen kol + kafanin girdigi yassi uc."""
    p = [('+', (-1.2, 1.2, S(49.2), S(54.45), .76, 1.18)), ('+', (-1.2, 1.2, S(53.95), S(54.45), .76, 2.30)),
         ('+', (-.45, .45, S(54.40), S(55.00), 1.60, 2.30))]
    p += [('-', ((sg * CEKI['x'], S(CEKI['s']), 1.0), .17, 2, 'z')) for sg in (1, -1)]
    return p + [('-', ((.45, S(FIL_S), 1.95), .092, .9, 'x'))]            # pim yalniz bir yandan girer: tek kesit


def kafa():
    """Dile arkadan gecer; filament koparsa geriye kayip ayrilir. M4 x 20 alttan, basi alttaki yuvada."""
    p = [('+', (-.95, .95, S(54.48), S(55.95), 1.30, PIM_Z)), ('-', (-.47, .47, S(54.3), S(55.03), 1.57, 2.33))]
    p += [('-', ((0, S(PIM_S) + .15, 1.9), .21, 3, 'z')), ('-', ((0, S(PIM_S) + .15, 1.35), .40, .35, 'z'))]
    return p + [('-', ((.75, S(FIL_S), 1.95), .092, .8, 'x'))]


def ok():
    k = KASA
    y = S(PIM_S) + .15
    p = [('+', ((0, y, PIM_Z + .28), .75, .50, 'z')), ('+', (-.75, .75, y, S(68.0), PIM_Z + .03, PIM_Z + .53)), ('+', (-1.5, 1.5, S(k['s0'] + .5), S(68.0), PIM_Z + .03, k['z']))]
    p += [('-', ((0, y, 3), .29, 2, 'z'))]                                  # O5,8: M4 pimde ±15 derece yunuslama
    return p + [('-', ((0, S(s), 3), .17, 3, 'z')) for s in (63.5, 66.8)]


def kasa():
    k = KASA
    x, a, b, z, e, t = k['x'], S(k['s0']), S(k['s1']), k['z'], k['et'], k['taban']
    p = [('+', (-x, x, a, b, z, z + t)), ('+', (-x, x, a, a + e, z, z + k['h'])), ('+', (-x, x, b - e, b, z, z + k['h'])), ('+', (-x, -x + e, a, b, z, z + k['h'])), ('+', (x - e, x, a, b, z, z + k['h']))]
    for sg in (1, -1):
        x0, x1 = sorted((sg * (x - 1.2), sg * x))
        p += [('+', (x0, x1, S(AKS_S) - .8, S(AKS_S) + .8, TEKER_R - .55, z + .1))]
        for s in (64.5, 77.5):                                              # yuk kayisi yariklari
            p += [('-', (sg * (x - .1) - .3, sg * (x - .1) + .3, S(s) - .8, S(s) + .8, z + 2.2, z + 2.5))]
    p += [('-', ((0, S(AKS_S), TEKER_R), .21, 14, 'x'))]                     # O4 mil: tekerler milde doner
    return p + [('-', ((0, S(s), z), .17, 2, 'z')) for s in (63.5, 66.8)]


PARCALAR = dict(ceki_dil=dil, ceki_kafa=kafa, romork_ok=ok, romork_kasa=kasa)


def hazir():
    """Basilmayan parcalar (yalniz gorunum ve olcum)."""
    return dict(romork_teker=[('+', ((sg * TEKER_X, S(AKS_S), TEKER_R), TEKER_R, TEKER_W, 'x')) for sg in (1, -1)],
                romork_mil=[('+', ((0, S(AKS_S), TEKER_R), .2, 16.6, 'x'))])
