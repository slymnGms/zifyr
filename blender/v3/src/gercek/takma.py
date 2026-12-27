# -*- coding: utf-8 -*-
"""takma.py - montaj sahnesindeki elektronige gercekci agi takar (bkz. blender/v3/gercek.md)."""
import json
import os
import time
import bpy
from mathutils import Matrix, Vector
from . import guc, kablo, kartlar, pi5
from .alet import Y
from .malzeme import DOKU

KOK = os.path.dirname(DOKU)
KICAD = os.path.join(os.path.dirname(os.path.dirname(KOK)), 'elektrik', 'kicad', 'model.json')


def _nes(ad):
    return bpy.data.objects.get(ad)


def _tek(ob):
    if ob.library:
        ob = ob.make_local()
    return ob


def hepsi(yaz=print, atla=()):
    import elektronik
    import ortak as o
    import tutucu as tt
    from demet import FIS
    anc = o.anchors_load()
    KV = json.load(open(os.path.join(DOKU, 'kartlar.json'), encoding='utf-8'))
    say = {}

    def is_(ad, f):
        ob = _nes(ad)
        if ob is None or ad in atla:
            return
        t = time.time()
        f(_tek(ob))
        ob.data.calc_loop_triangles()
        say[ad] = len(ob.data.loop_triangles)
        yaz('GERCEK %-14s %7d ucgen %.1f s' % (ad, say[ad], time.time() - t))
    tel = [Vector((x, s - o.HL, tt.GUC['z'] + z)) for x, s, z in json.load(open(KICAD, encoding='utf-8'))['tel']]
    is_('guc_karti', lambda ob: guc.kur(ob, tt.GUC['x'][0], tt.GUC['s'][1], tt.GUC['z'], o.HL, tel))

    def pi(ob):
        px, ps = tt.PI_C
        M = Matrix.Translation((px - 4.25, ps - 2.8 - o.HL, elektronik.ZP)) @ Matrix.Scale(.1, 4)
        y = Y()
        with y.it(M):
            pi5.kart(y)
            pi5.sogutucu(y)
        ob.data = y.ag('pi5')
    is_('pi5', pi)
    for ad, d in kartlar.DOSYA.items():
        if ad in KV:
            is_(ad, lambda ob, ad=ad, d=d: kartlar.kart(ob, KV[ad], d))
    if 'pi_5v' in KV:
        is_('pi_5v', lambda ob: kartlar.pi_5v(ob, KV['pi_5v']))
    if 'gnss_modul' in KV:
        is_('gnss_modul', lambda ob: kartlar.gnss(ob, KV['gnss_modul']))
    for ad, sk in (('camera_front', 'cam_front_usb'), ('camera_rear', 'cam_rear_usb')):
        is_(ad, lambda ob, sk=sk: kartlar.kamera(ob, anc['elektronik']['soketler'][sk], FIS))
    if 'sokum' not in atla:
        from . import sokum
        sokum.hepsi(anc, FIS, yaz)
    if 'miknatis' not in atla:
        from . import miknatis
        miknatis.kur(yaz)
    if hasattr(kablo, 'hepsi') and 'kablo' not in atla:
        say.update(kablo.hepsi(anc, yaz))
        if 'etiket' not in atla:
            from . import etiket
            t = time.time()
            etiket.hepsi(yaz)
            yaz('ETIKET %.1f s' % (time.time() - t))
    return say
