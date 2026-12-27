"""Aksesuarlarin yerlesimi (cm, arac koordinati): test ve cizim ayni yerleri kullanir. out/aksesuar.blend'i okur."""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

V3 = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(V3, 'src'))
import aksesuar_atolye as at                                                                 # noqa: E402
import aksesuar_ortak as ao                                                                  # noqa: E402
import aksesuar_yol as yo                                                                    # noqa: E402

OUT = os.environ.get('BAT_OUT') or os.path.join(V3, 'out')
I = Matrix.Identity(4)
Rz = lambda a: Matrix.Rotation(math.radians(a), 4, 'Z')                                       # noqa: E731
Tr = lambda x, y, z: Matrix.Translation((x, y, z))                                            # noqa: E731


def yukle():
    with bpy.data.libraries.load(os.path.join(OUT, 'aksesuar.blend')) as (a, b):
        b.objects = list(a.objects)
    return {x.name.split('.')[0]: x for x in b.objects}


def takozlar():
    """Dort yerine iki teker: on sol ve on sag (sag takim 180 derece doner), sonra arka cift. (ad, matris)"""
    r = []
    for t in ('FL', 'RL'):
        y = ao.OLCU['teker'][t]['y']
        for M in (Tr(0, y, 0), Tr(0, y, 0) @ Rz(180)):
            r += [('takoz_a', M), ('takoz_b', M), ('takoz_taban_TPU95A', M), ('takoz_taban_TPU95A', M @ Tr(0, 0, 0) @ Matrix.Scale(-1, 4, (0, 1, 0)))]
    return r


def sehpa():
    k = at.SE
    r = [('sehpa_eyer_on', I), ('sehpa_eyer_arka', I)]
    for M in (I, Rz(180)):
        r += [('sehpa_kol', M)]
    return r


def sehpa_sabit():
    """Donmeyen parcalar."""
    r = []
    for M in (I, Rz(180)):
        r += [('sehpa_ayak', M), ('sehpa_cita', M), ('sehpa_cita', M @ Matrix.Scale(-1, 4, (1, 0, 0)))]
    return r


def don(aci):
    """Aracla birlikte profil ekseni: agirlik merkezi hizasinda, y ekseni cevresinde."""
    return Tr(0, 0, at.ZC) @ Matrix.Rotation(math.radians(aci), 4, 'Y') @ Tr(0, 0, -at.ZC)


def dik(d):
    """Telefon yuvasinin duzlemi -> ayagin dili: yuvanin ustu kapali kirlangici dilin ucuna oturur."""
    a = math.radians(d['aci'])
    u, v, n = Vector((1, 0, 0)), Vector((0, math.cos(a), math.sin(a))), Vector((0, -math.sin(a), math.cos(a)))
    return Tr(0, *d['p0']) @ Matrix((u, v, n)).transposed().to_4x4() @ Tr(0, d['boy'] - 4.2 + .005, .005)


def istif():
    """Ic ice konilerin arasi: et kalinliginin dusey izi + 0,3 mm; etek de alttakine binmemeli."""
    k = yo.KO
    e = (k['alt'] - k['ust']) / k['h']
    return max(k['et'] / e, k['etek']) + .03


def noktalar(ob, M=None):
    n = np.empty(len(ob.data.vertices) * 3)
    ob.data.vertices.foreach_get('co', n)
    m = np.array(M if M is not None else ob.matrix_world)
    return n.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]


def agac(ob, M=None):
    ob.data.calc_loop_triangles()                                                            # icbukey cokgen: hazir ucgenler
    return BVHTree.FromPolygons([Vector(c) for c in noktalar(ob, M)], [tuple(t.vertices) for t in ob.data.loop_triangles])


def arac():
    return [x for x in bpy.data.collections['zifyr'].all_objects if x.type == 'MESH' and x.data.polygons and not x.name.startswith(('LED', 'rig_'))]
