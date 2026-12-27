# -*- coding: utf-8 -*-
"""Pi 5, ESP32 kartı, düşürücü ve kameranın projedeki gerçekçi modelleri (blender/v3/src/gercek), takma setindeki yerlerinde. Birim mm."""
import sys

import bpy
from mathutils import Matrix

import olcu as o
import takma as t

sys.path.insert(0, o.V3)
from gercek import hazir, pi5, soketler                                         # noqa: E402
from gercek.alet import Y, dondur, dort, tasi                                         # noqa: E402

PI_M = Matrix.Translation((0, 0, o.PI_UST)) @ dondur(90)
ESP_M = Matrix.Translation((o.ESP["x"] + 12.7, o.ESP["y"], o.ESP["z"] + o.ESP["kart"])) @ dondur(180)
DUS_M = Matrix.Translation((o.DUS["x"] + 13.5, o.DUS["y0"] + 63, o.DUS["z"] + o.DUS["kart"])) @ dondur(180)


def _kur(ad, M, *f):
    y = Y()
    with y.it(M):
        for g in f:
            g(y)
    ob = bpy.data.objects.new("m_" + ad, y.ag("m_" + ad))
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _usb(renk):
    """pi5._usb gibi, ağızları açık: projede oraya hep fiş takılıdır, burada boş görünür."""
    y = Y()
    with y.it(pi5.K.EKS_X):
        y.canak(dort(14.7, 16.1, .5, 3, (0, 8.0)), -14.0, 3.4, .4, -13.4, "sac", b=.1)
        y.prizma(dort(14.0, 1.3, .1, 1, (0, 8.0)), -13.0, 3.1, "sac", 0, .1)
    for z in (4.2, 11.8):
        soketler.usb_a_agiz(y, tasi(3.3, 0, z) @ pi5.K.EKS_X, renk)
    return y


pi5._usb = _usb


def elektronik():
    return {"pi5": _kur("pi5", PI_M, pi5.kart, pi5.sogutucu), "esp32": _kur("esp32", ESP_M, hazir.devkit),
            "dusurucu": _kur("dusurucu", DUS_M, lambda y: hazir.hcw(y, (5.7, 21.3)))}


def kamera(derece):
    return _kur("kamera", t.kamera_yer(derece), hazir.kamera)
