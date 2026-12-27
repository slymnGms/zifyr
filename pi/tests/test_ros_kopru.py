# -*- coding: utf-8 -*-
"""ROS 2 köprüsü (../program/ros_kopru.py): rclpy yerine sahte düğüm, araç yerine gerçek sunucu. aiohttp ister.   python3 -m unittest tests.test_ros_kopru"""
import importlib.util
import json
import math
import subprocess
import sys
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

try:
    import aiohttp  # noqa: F401
except ImportError:
    raise unittest.SkipTest("aiohttp kurulu değil")

from tests import test_misafir_web as taban
from tests.test_program import zifyr

KLASOR = Path(__file__).resolve().parents[2] / "program"
with mock.patch.dict(sys.modules, {"zifyr": zifyr}):
    _s = importlib.util.spec_from_file_location("ros_kopru", KLASOR / "ros_kopru.py")
    rk = importlib.util.module_from_spec(_s)
    _s.loader.exec_module(rk)

BILGI = {"aks_m": 0.329, "direksiyon_derece": 24.0, "tavan_mps": 1.2}


class Ileti:
    """Alanları istendikçe doğan sahte ROS iletisi."""

    def __getattr__(self, ad):
        if ad.startswith("__"):
            raise AttributeError(ad)
        self.__dict__[ad] = x = Ileti()
        return x


class Yayin:
    def __init__(self):
        self.gelen = []

    def publish(self, m):
        self.gelen.append(m)


class Dugum:
    def __init__(self, ad):
        self.yayin, self.abone = {}, {}

    def create_publisher(self, tur, konu, qos):
        self.yayin[konu] = Yayin()
        return self.yayin[konu]

    def create_subscription(self, tur, konu, f, qos):
        self.abone[konu] = f

    def get_clock(self):
        return types.SimpleNamespace(now=lambda: types.SimpleNamespace(to_msg=lambda: time.time()))


def sahte_ros():
    m = {}
    for ad, icerik in {"rclpy": {}, "rclpy.node": {"Node": Dugum}, "rclpy.qos": {"QoSProfile": lambda **k: k, "DurabilityPolicy": types.SimpleNamespace(TRANSIENT_LOCAL=1), "qos_profile_sensor_data": 5}, "geometry_msgs.msg": {"TransformStamped": Ileti, "Twist": Ileti},
                       "nav_msgs.msg": {"Odometry": Ileti}, "sensor_msgs.msg": {"BatteryState": Ileti, "CompressedImage": Ileti, "Range": Ileti}, "std_msgs.msg": {"Empty": Ileti, "String": Ileti}, "tf2_msgs.msg": {"TFMessage": Ileti}}.items():
        for p in (ad.split(".")[0], ad):
            m.setdefault(p, types.ModuleType(p))
        m[ad].__dict__.update(icerik)
    return m


def twist(v, w=0.0):
    m = Ileti()
    m.linear.x, m.angular.z = v, w
    return m


class Cevrim(unittest.TestCase):
    def test_komut(self):
        self.assertEqual(rk.komut(0.6, 0.0, BILGI), (0.5, 0.0))
        self.assertEqual(rk.komut(9.0, 0.0, BILGI)[0], 1.0)              # tavanı aşamaz
        self.assertEqual(rk.komut(0.0, 1.0, BILGI), (0.0, 0.0))          # yerinde dönemez
        for v, w in ((math.nan, 0), (0.5, math.nan), (math.inf, 0)):
            self.assertEqual(rk.komut(v, w, BILGI), (0.0, 0.0))
        g, s = rk.komut(0.5, 0.4, BILGI)
        self.assertLess(s, 0)                                            # ROS'ta + sola, araçta − sola
        self.assertGreater(rk.komut(-0.5, 0.4, BILGI)[1], 0)             # geri giderken aynı dönüş ters direksiyon ister
        self.assertAlmostEqual(math.tan(math.radians(-s * 24.0)) * 0.5 / 0.329, 0.4, places=6)

    def test_konum(self):
        k = rk.Konum()
        for i in range(21):
            k.ekle({"t": i * 0.1, "hiz": 0.5, "yon": 0})
        self.assertAlmostEqual(k.x, 1.0)
        for i in range(21, 42):
            k.ekle({"t": i * 0.1, "hiz": 0.5, "yon": -min(90, (i - 20) * 9)})      # sola 90°
        self.assertAlmostEqual(k.aci, math.pi / 2)
        self.assertGreater(k.y, 0.5)

    def test_ros_yokken_anlatir(self):
        s = subprocess.run([sys.executable, str(KLASOR / "ros_kopru.py")], capture_output=True, text=True, timeout=30)
        self.assertEqual(s.returncode, 1)
        self.assertIn("ROS 2 bulunamadı", s.stderr)


class Kopru(taban.Web):
    for _ad in [a for a in dir(taban.Web) if a.startswith("test_")]:
        locals()[_ad] = None
    del _ad

    async def is_(self, f, *a, **k):
        import asyncio
        return await asyncio.get_running_loop().run_in_executor(None, lambda: f(*a, **k))

    async def ac(self):
        self.y.kod_ac("123456")
        adres = self.kok.split("//")[1]
        cerez = await self.is_(zifyr.esles, self.kok, "123456", kaydet=False)
        self.a = await self.is_(rk._Bag, adres, cerez)
        yama = mock.patch.dict(sys.modules, sahte_ros())
        yama.start()
        self.addCleanup(yama.stop)
        self.d = await self.is_(rk.dugum, self.a, adres, cerez)
        self.addAsyncCleanup(self.is_, self.a.kapat)
        self.addAsyncCleanup(self.is_, self.d.kapat)
        await self.bekle(lambda: not self.d.surus.birak)                 # açılışta süregelen komut bilerek sayılmaz: önce köprünün boş turu görülsün
        return self.d

    def bas(self, v, w=0.0):
        """cmd_vel'i 20 Hz yayınlayan düğüm."""
        self.dur_ = threading.Event()

        def f():
            while not self.dur_.wait(0.05):
                self.d.abone["cmd_vel"](twist(v, w))
        threading.Thread(target=f, daemon=True).start()
        self.addCleanup(self.dur_.set)

    async def test_yayinlar(self):
        d = await self.ac()
        await self.bekle(lambda: len(d.yayin["odom"].gelen) > 3)
        self.assertEqual(sorted(k for k in d.yayin if k.startswith("menzil/")), sorted("menzil/" + u["id"].lower() for u in self.a.bilgi["sensorler"]))
        self.assertEqual(len(d.yayin["/tf_static"].gelen[0].transforms), len(self.a.bilgi["sensorler"]))
        self.assertIsInstance(d.yayin["menzil/f2"].gelen[-1].range, float)
        self.assertLessEqual(d.yayin["battery"].gelen[-1].percentage, 1.0)
        self.assertEqual(json.loads(d.yayin["durum"].gelen[-1].data)["durum"], "hazir")
        self.assertIsNone(self.y.surucu)                                 # yalnız dinleyen köprü direksiyonu tutmaz

    async def test_surer_susunca_durur(self):
        d = await self.ac()
        self.p.assist = True
        self.bas(50.0)
        await self.bekle(lambda: self.p.v > 0.2, 5)
        self.assertLessEqual(self.p.out_t, self.p.cfg["modes"][0]["limit"] + 1e-6)
        self.dur_.set()
        await self.bekle(lambda: self.p.out_t <= 0 and abs(self.p.v) < 0.05, 6)
        self.assertGreater(d.yayin["odom"].gelen[-1].pose.pose.position.x, 0.05)
        self.bas(0.5)                                                    # sustuktan sonra yeni komut sürer
        await self.bekle(lambda: self.p.v > 0.1, 5)

    async def test_stop_ustundur(self):
        d = await self.ac()
        self.bas(0.8)
        await self.bekle(lambda: self.p.v > 0.2, 5)
        s = await self.sahip()
        self.assertEqual((await self.post(s, "/api/dur"))[0], 200)
        await self.bekle(lambda: self.p.out_t <= 0 and abs(self.p.v) < 0.05, 6)
        d.abone["basla"](Ileti())                                        # sahibin STOP'unu ROS kaldıramaz
        await self.bekle(lambda: json.loads(d.yayin["durum"].gelen[-1].data)["durum"] != "hazir")
        self.assertTrue(self.p.locked)
        self.assertIsNone(d.hata)                                        # köprü sensörleri yayınlamayı sürdürür

    async def test_acilista_suregelen_komut_surmez(self):
        d = await self.ac()
        with d.surus.kilit:                                              # köprü, cmd_vel zaten doluyken açılmış gibi
            d.surus.son, d.surus.t, d.surus.birak = (0.6, 0.0), time.monotonic(), True
        self.bas(0.8)
        await self.is_(time.sleep, 1.0)
        self.assertLessEqual(self.p.out_t, 0)

    async def test_kendi_stopu_ve_birakma(self):
        d = await self.ac()
        self.bas(0.8)
        await self.bekle(lambda: self.p.v > 0.2, 5)
        d.abone["stop"](Ileti())
        await self.bekle(lambda: self.p.locked)
        await self.bekle(lambda: abs(self.p.v) < 0.02, 6)
        d.abone["basla"](Ileti())
        await self.bekle(lambda: not self.p.locked)
        for _ in range(12):                                              # cmd_vel hâlâ dolu: START sonrası kendiliğinden kalkmaz
            await self.bekle(lambda: True)
            await self.is_(time.sleep, 0.05)
            self.assertLessEqual(self.p.out_t, 0)
        self.dur_.set()
        await self.is_(time.sleep, 0.7)
        self.bas(0.6)
        await self.bekle(lambda: self.p.v > 0.1, 5)

    async def test_kamera_izinle(self):
        d = await self.ac()
        k = d.yayin["camera/image_raw/compressed"]
        await self.is_(time.sleep, 0.5)
        self.assertEqual(k.gelen, [])
        with mock.patch.object(rk, "KAMERA_ARA_SN", 0.2):
            self.app["kapi"].program.kamera_ayar(True)
            await self.bekle(lambda: len(k.gelen) > 2, 8)
            self.assertTrue(k.gelen[0].data.startswith(b"\xff\xd8") and k.gelen[0].data.endswith(b"\xff\xd9"))
            self.app["kapi"].program.kamera_ayar(False)
            await self.is_(time.sleep, 0.8)
            n = len(k.gelen)
            await self.is_(time.sleep, 0.8)
            self.assertEqual(len(k.gelen), n)


if __name__ == "__main__":
    unittest.main()
