# -*- coding: utf-8 -*-
"""Bölge kartı (CAN) testleri için ortak kurulum. Sunucu, aiohttp ve donanım gerekmez:
zifyr.py içe aktarılır, saat elle ilerletilir, CAN yerine süreç içi sahte veri yolu (LoopBus) kullanılır."""
import atexit
import copy
import importlib.util
import logging
import os
import shutil
import sys
import tempfile

PI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOLGE = os.path.join(PI, "bolge")
os.environ["ZIFYR_VERI"] = tempfile.mkdtemp(prefix="zifyr-test-")      # ev klasöründeki gerçek kayıtlar teste karışmasın
atexit.register(shutil.rmtree, os.environ["ZIFYR_VERI"], ignore_errors=True)


def zifyr():
    if "zifyr_pi" not in sys.modules:
        spec = importlib.util.spec_from_file_location("zifyr_pi", os.path.join(PI, "zifyr.py"))
        mod = importlib.util.module_from_spec(spec)
        sys.modules["zifyr_pi"] = mod
        spec.loader.exec_module(mod)
        logging.getLogger("zifyr").setLevel(logging.CRITICAL)        # test çıktısı sade kalsın
    return sys.modules["zifyr_pi"]


def ayar(opsiyon=True, **can):
    """opsiyon: True (hepsi takılı), False (başlangıç sürümü) ya da açık adların listesi."""
    bm = zifyr()
    cfg = copy.deepcopy(bm.DEFAULTS)
    cfg["leds"]["user_file"] = os.path.join(PI, "tests", "_yok_.json")      # kayıtlı ışık ayarı karışmasın
    cfg["kumanda"]["dizin"] = os.path.join(PI, "tests", "_yok_")            # kayıtlı profil ve kol ataması karışmasın
    cfg["leds"]["transport"] = "can"
    cfg["lights"]["wake"] = False
    cfg["olculdu"] = {ad: "deneme" for ad in bm.OLCUM}      # ölçülmüş araç; ölçülmemiş hâli test_guvenlik.py sınar
    cfg["park_sensors"]["duzelt_m"] = 0.0
    cfg["opsiyon"] = {ad: opsiyon if isinstance(opsiyon, bool) else ad in opsiyon for ad in bm.OPSIYONLAR}
    cfg["can"].update(can)
    return bm, cfg


class Saat:
    """Elle ilerleyen saat (sn)."""

    def __init__(self, t=100.0):
        self.t = t

    def __call__(self):
        return self.t


class Kurulum:
    """Pi tarafı (ZoneLink) + üç benzetilmiş bölge kartı, sahte veri yolunda."""

    def __init__(self, opsiyon=True, **can):
        self.bm, self.cfg = ayar(opsiyon, **can)
        bm = self.bm
        self.show = bm.LightShow(self.cfg)
        self.saat = Saat()
        self.map = bm.ZoneMap(self.cfg["can"].get("segments") or bm.CAN_SEGMENTS, sum(self.show.lens))
        self.bus = bm.LoopBus.with_zones(self.map)
        self.zones = {z.zone: z for z in self.bus.zones}
        self.link = bm.ZoneLink(self.cfg, self.show.lens, bus=self.bus, clock=self.saat, thread=False)
        self.link.set_state(armed=True)

    def ilerle(self, sn, adim=0.005, her_adim=None):
        """Saati sn kadar ilerletir; her adımda Pi tarafı bir tur atar (bölgeler veri yolunun tick'iyle yürür)."""
        for _ in range(int(round(sn / adim))):
            self.saat.t += adim
            if her_adim:
                her_adim(self.saat.t)
            self.link.step(self.saat.t)

    def pi_sus(self, sn, adim=0.005):
        """Pi hiçbir şey göndermeden zaman geçer (çöktü ya da kablo çıktı): yalnız bölgeler yürür."""
        for _ in range(int(round(sn / adim))):
            self.saat.t += adim
            self.bus.tick(self.saat.t)

    def bolge_kare(self):
        """Bölgelerin gösterdiği pikseller mantıksal 288 piksel sırasına geri dizilmiş hâlde."""
        return self.map.join({z: self.zones[z].shown for z in self.zones})


def surus(bm, show, now, **kw):
    """LightShow.frame girdisi (Pilot.update_lights ile aynı alanlar)."""
    p = {"v": 0.0, "t": 0.0, "s": 0.0, "boost": False, "head": False, "locked": False, "stage": "free", "battery": "ok",
         "park": False, "brake": False, "rear_dist": None, "beep": None, "vmax": 4.4}
    p.update(kw)
    show.wake_at = min(show.wake_at, now - 10)      # açılış ışığı gerçek saatten başlar; uzun toplu koşuda deneme saatinin önüne geçmesin
    return show.frame(now, p)
