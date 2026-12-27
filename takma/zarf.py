# -*- coding: utf-8 -*-
"""Elektroniğin, fişlerin ve vidaların kapladığı yer (kapalı katılar) ile montaj yerleri. Test ve görsel ortak kullanır; birim mm."""
import math

from mathutils import Matrix, Vector

import olcu as o
import takma as t

SON = ("esp_ayak_%s_25", "esp_ayak_%s_28")


def _pk(px0, px1, py0, py1, z0, z1, r=0.0):
    """Pi koordinatında kutu (z kartın üstünden)"""
    return t.kutu(-py1, -py0, px0, px1, o.PI_UST + z0, o.PI_UST + z1, r)


def pi5():
    F, k = o.PI.FIS, {}
    k["kart"] = _pk(0, 85, 0, 56, -o.PI_KART, 0, 2.9)
    k["sogutucu"] = _pk(.5, 64, 7.3, 49.8, .2, 13.9)
    k["usbc"] = _pk(F["usbc"][0] - 4.5, F["usbc"][0] + 4.5, -1.3, 6, 0, 3.3)
    for a in ("hdmi0", "hdmi1"):
        k[a] = _pk(F[a][0] - 3.6, F[a][0] + 3.6, -1.65, 6.9, 0, 3.4)
    for a, y in (("usb3", 29.1), ("usb2", 47.0), ("usb3_model", 30.0), ("usb2_model", 48.0)):
        k[a] = _pk(70.5, 88, y - 6.6, y + 6.6, 0, 16)
    k["ethernet"] = _pk(67, 88, 10.35 - 8.15, 10.35 + 8.15, 0, 13.6)
    k["igneler"] = _pk(7, 58, 49.9, 55.1, 0, 8.6)
    k["microsd"] = _pk(-1.8, 14.8, 21.8, 34.4, -o.PI_KART - 1.5, -o.PI_KART)
    k["dugme"] = _pk(-1.8, 3, 16, 20.7, 0, 1.9)
    k["alt_lehim"] = _pk(7, 58, 49.9, 55.1, -o.PI_KART - 1.6, -o.PI_KART)
    return k


def esp32(tur="25"):
    e, W = o.ESP, o.ESP_EN[tur]
    ek = (W - 25.4) / 2                                                  # kopya kartta sıralar da açılır (T)

    def b(u0, u1, v0, v1, z0, z1):
        return t.kutu(e["x"] - u1, e["x"] - u0, e["y"] - v1, e["y"] - v0, e["z"] + z0, e["z"] + z1)
    T = e["kart"]
    k = {"kart": b(-W / 2, W / 2, 0, e["boy"], 0, T), "modul": b(-9, 9, e["boy"] + e["anten"] - 25.5, e["boy"] + e["anten"], T, T + 3.3)}
    for i, u in enumerate((-6.7, 6.6)):
        k["usb%d" % i] = b(u - 4.5, u + 4.5, -e["usb_v"], 6.3, T, T + e["usb_h"])
    for i, s in enumerate((-1, 1)):                                      # iğneler + tek telli fişler + telin dönüşü
        m = s * (11.43 + ek)
        k["sira%d" % i] = b(m - 1.27, m + 1.27, e["igne0"] - 1.27, e["igne0"] + 21 * 2.54 + 1.27, -2.5 - o.FIS_BOY - 2.0, 0)
        k["lehim%d" % i] = b(m - .9, m + .9, e["igne0"] - .9, e["igne0"] + 21 * 2.54 + .9, T, T + 1.0)
    k["dugmeler"] = b(-7.3, 7.0, 12.4, 15.6, T, T + 2.5)
    return k


def dusurucu():
    d = o.DUS
    x0, x1, y0, y1 = d["x"] - d["en"] / 2, d["x"] + d["en"] / 2, d["y0"], d["y0"] + d["boy"]
    return {"kart": t.kutu(x0, x1, y0, y1, d["z"], d["z"] + d["kart"]), "parcalar": t.kutu(x0 + .5, x1 - .5, y0, y1 - .5, d["z"] + d["kart"], d["z"] + d["kart"] + o.DUS_H),
            "alt_lehim": t.kutu(d["x"] - 8, d["x"] + 8, y0 + 2, y1 - 2, d["z"] - 2.0, d["z"])}


def kamera(derece):
    k = o.KAM
    z = {"kart": t.kutu(-12.5, 12.5, -12.5, 12.5, -k["arka"], 0), "yuva": t.kutu(-7.65, 7.65, -7.65, 7.65, 0, k["yuva_h"]),
         "kulak": t.kutu(-10.2, 10.2, -2.2, 2.2, 0, 2.7), "mercek": t.sil(0, 0, 0, k["mercek"], 7.0), "fis": t.kutu(-3.6, 3.6, -22, -9.5, .2, 4.4)}
    for ob in z.values():
        ob.data.transform(t.kamera_yer(derece))
    return z


def fisler():
    """Takılı fişin gövdesi ve takarken geçtiği yol: konnektör ağzından dışarı 40 mm."""
    k = {}
    D = t.D
    F = o.PI.FIS
    for a, w, h in (("usbc", 11.8, 7.0), ("hdmi0", 11.0, 7.4), ("hdmi1", 11.0, 7.4)):
        x = F[a][0]
        k[a] = t.pencere_x(x - w / 2, x + w / 2, o.YAN_Z - h / 2, o.YAN_Z + h / 2, 1.75, 45, 1.2)
    for i, y in enumerate((29.1, 47.0)):
        for j, z in enumerate((4.3, 12.0)):
            k["usb%d%d" % (i, j)] = t.kutu(-y - 7.5, -y + 7.5, 88.1, 130, o.PI_UST + z - 3.6, o.PI_UST + z + 3.6)
    k["ethernet"] = t.kutu(-10.35 - 6.2, -10.35 + 6.2, 88.1, 130, o.PI_UST + .8, o.PI_UST + 12.8)
    e = o.ESP
    zc = e["z"] + e["kart"] + 1.62
    for i, u in enumerate((-6.7, 6.6)):
        k["esp_usb%d" % i] = t.pencere_y(e["x"] - u - 5.8, e["x"] - u + 5.8, zc - 3.5, zc + 3.5, e["y"] + e["usb_v"] + .1, 125, 1.2)
    k["microsd"] = t.kutu(o.SD_X - 5.6, o.SD_X + 5.6, -25, -1.9, o.PI_Z - 1.4, o.PI_Z - .4)
    k["dugme"] = t.sil_x(0, 0, 0, 1, 1)
    k["dugme"].data = t.pencere_y(-18.35 - 2, -18.35 + 2, o.PI_UST + .2, o.PI_UST + 3.6, -25, -1.9, 1).data
    for i, (x, en) in enumerate(o.KABLO):
        k["kablo%d" % i] = t.pencere_y(x - en / 2 + 1, x + en / 2 - 1, 7.2, 12.4, -25, 3.9, 1)
    return k


def vidalar():
    """(ad, katı): gövdeleri açık delikten geçmeli; ısı somununa giren uçlar delik çapından ince (dişin kendisi sayılmaz)."""
    k = {}
    for i, (x, y) in enumerate(o.KULE):
        k["kapak%d" % i] = t.sil(x, y, o.UST - 25, o.UST - 1.7, 1.5)
        k["taban%d" % i] = t.sil(x, y, -o.LEV["z"] + 1.7, 4.0, 1.5)
    for i, (px, py) in enumerate(o.PI.DELIK):
        k["pi%d" % i] = t.sil(*o.pi(px, py), o.PI_UST - 6, o.PI_UST + 2, 1.25)
    for i, v in enumerate((12, 49)):
        k["esp%d" % i] = t.sil(o.ESP["x"], o.ESP["y"] - v, .5, o.TABAN + 9, 1.5)
        k["espbas%d" % i] = t.sil(o.ESP["x"], o.ESP["y"] - v, o.TABAN + 5.9, o.TABAN + 9.2, 2.75)
    for s in (-1, 1):
        k["mil%d" % s] = t.sil_x(0, o.AYAK["mil"], *sorted((s * 12.6, s * 21.4)), 1.5)
    return k


def topuz_yer(s=1):
    x = o.CER["mil_x"] + o.AYAK["bosluk"] + o.AYAK["kol"] + .1
    return Matrix.Translation((s * x, 0, o.AYAK["mil"])) @ Matrix.Rotation(s * math.pi / 2, 4, "Y")


def tornavida():
    """Kapak açıkken ESP32 kartı takılmadan ayak vidalarına, Pi takılıyken Pi vidalarına inilir."""
    return {"pi%d" % i: t.sil(*o.pi(px, py), o.PI_UST + 2, 90, 2.4) for i, (px, py) in enumerate(o.PI.DELIK)}


assert Vector
