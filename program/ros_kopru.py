#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zifyr ile ROS 2 arasında ince köprü. Bilgisayarda çalışır, araca hiçbir şey kurmaz; ROS 2 (rclpy) bilgisayarda kurulu olmalı.

    python3 zifyr.py esles ADRES KOD        araçtaki kodla bir kez bağlan
    python3 ros_kopru.py                    son eşleşilen araca bağlanır, konuları açar

Araca Python kumandasıyla (zifyr.py) aynı kapıdan girer: aynı giriş, aynı hız tavanı, aynı STOP. Köprü yetki eklemez.
cmd_vel 0,5 saniye susarsa gaz kesilir. Araç STOP, sahip ya da bakım yüzünden durduysa cmd_vel önce sıfırlanmadan (ya da susmadan) yeniden sürmez."""
import json
import math
import sys
import threading
import time
import urllib.error
import urllib.request

from zifyr import Arac, Durduruldu, ZifyrHatasi

KOMUT_SN = 0.5            # cmd_vel bu kadar susarsa gaz kesilir (aracın kendi sınırıyla aynı)
KAMERA_ARA_SN = 5.0       # izin yokken yeniden deneme aralığı
KONI = math.radians(70)   # park sensörünün görüş konisi


def komut(v, w, bilgi):
    """Twist (m/sn, rad/sn; + sola) → (gaz, direksiyon). Araç olduğu yerde dönemez: hız sıfırsa dönüş isteği düşer. Bozuk sayı durdurur."""
    if not (math.isfinite(v) and math.isfinite(w)) or abs(v) < 0.02:
        return 0.0, 0.0
    aci = math.atan(bilgi["aks_m"] * w / v)
    sinirla = lambda x: max(-1.0, min(1.0, x))      # noqa: E731
    return sinirla(v / bilgi["tavan_mps"]), sinirla(-math.degrees(aci) / bilgi["direksiyon_derece"]) + 0.0


class Konum:
    """Hız ve dönüşten yer kestirimi (ROS eksenleri: x ileri, y sol, açı sola +). Kayar; harita değildir."""

    def __init__(self):
        self.x = self.y = self.aci = self.v = self.w = 0.0
        self.t = None

    def ekle(self, o):
        t, v, aci = o["t"], o.get("hiz") or 0.0, -math.radians(o.get("yon") or 0.0)
        dt = 0.0 if self.t is None else max(0.0, min(0.5, t - self.t))
        orta = (aci + self.aci) / 2
        self.x, self.y = self.x + v * dt * math.cos(orta), self.y + v * dt * math.sin(orta)
        self.w = (aci - self.aci) / dt if dt else 0.0
        self.v, self.aci, self.t = v, aci, t


class _Bag(Arac):
    """Araç kapalıyken de bağlı kalır: sensörler yayınlansın."""

    def _hazirlan(self, sn):
        with self._yeni:
            self._yeni.wait_for(lambda: self.bilgi and self.olcum or self._koptu, sn)
        self._bak()
        if not (self.bilgi and self.olcum):
            raise ZifyrHatasi("Araçtan ölçüm gelmedi.")


class Surus:
    """cmd_vel'i araca taşır. Tek yerde: susma, durduktan sonra bırakma isteği, gaz bırakma."""

    def __init__(self, arac, saat=time.monotonic):
        self.arac, self.saat, self.kilit = arac, saat, threading.Lock()
        self.son, self.t, self.birak, self.suruyor = (0.0, 0.0), -1e9, True, False      # açılışta süregelen komut da önce bırakılmalı

    def iste(self, v, w):
        with self.kilit:
            self.son, self.t = komut(v, w, self.arac.bilgi), self.saat()

    def adim(self):
        o = self.arac.olcum
        with self.kilit:
            (g, s), taze = self.son, self.saat() - self.t < KOMUT_SN
        if not taze or g == 0:
            self.birak = False
        if o.get("durum") != "hazir" or o.get("engel"):
            self.birak, g = True, 0.0
        if self.birak or not taze:
            g = s = 0.0
        if g or self.suruyor:                                # boştayken ileti yollanmaz: direksiyon sahibindir
            if o.get("gazi_birak"):
                g = 0.0
            if g and not self.suruyor:                       # araç kalkıştan önce boş gaz görmek ister; ROS'un bıraktığı yukarıda (birak) denetlendi
                self.arac._yolla({"type": "drive", "t": 0, "s": 0})
            self.arac._yolla({"type": "drive", "t": g, "s": s})
            self.suruyor = bool(g)
        elif g == 0 and o.get("gazi_birak"):
            self.arac._yolla({"type": "drive", "t": 0, "s": 0})


def kareler(arac, adres, cerez, ver, bitti):
    """Aracın kamera akışı (JPEG). Sahip Eğitim → Bilgisayar'dan izin vermediyse sessizce bekler, izin gelince başlar."""
    while not bitti():
        try:
            with urllib.request.urlopen(urllib.request.Request(f"http://{adres}/stream.mjpg", headers={"Cookie": cerez}), timeout=5) as y:
                while not bitti():
                    n = 0
                    while (s := y.readline()) not in (b"\r\n", b""):
                        if s.lower().startswith(b"content-length:"):
                            n = int(s.split(b":")[1])
                    if not s:
                        break
                    if 0 < n < 5_000_000:
                        kare = y.read(n)
                        if len(kare) != n:
                            break
                        ver(kare)
                        y.readline()
        except (OSError, ValueError, urllib.error.HTTPError):
            pass
        son = time.monotonic() + KAMERA_ARA_SN
        while not bitti() and time.monotonic() < son:
            time.sleep(0.1)


def dugum(arac, adres, cerez):
    """ROS düğümü. rclpy yalnız burada gerekir."""
    from geometry_msgs.msg import TransformStamped, Twist
    from nav_msgs.msg import Odometry
    from rclpy.node import Node
    from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
    from sensor_msgs.msg import BatteryState, CompressedImage, Range
    from std_msgs.msg import Empty, String
    from tf2_msgs.msg import TFMessage

    class Zifyr(Node):
        def __init__(self):
            super().__init__("zifyr")
            self.surus, self.konum, self.hata, self.kapandi = Surus(arac), Konum(), None, False
            self.y_odom, self.y_pil, self.y_durum = self.create_publisher(Odometry, "odom", 10), self.create_publisher(BatteryState, "battery", 10), self.create_publisher(String, "durum", 10)
            self.y_tf = self.create_publisher(TFMessage, "/tf", 10)
            self.y_sabit = self.create_publisher(TFMessage, "/tf_static", QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
            self.y_menzil = {u["id"]: self.create_publisher(Range, "menzil/" + u["id"].lower(), qos_profile_sensor_data) for u in arac.bilgi["sensorler"]}
            self.y_kamera = self.create_publisher(CompressedImage, "camera/image_raw/compressed", qos_profile_sensor_data)
            self.create_subscription(Twist, "cmd_vel", lambda m: self.surus.iste(m.linear.x, m.angular.z), 1)
            self.create_subscription(Empty, "stop", lambda m: self._yolla("stop"), 1)
            self.create_subscription(Empty, "basla", lambda m: self._yolla("start"), 1)      # araç yalnız bu programın verdiği STOP'u kaldırır
            self.sabit()
            self.isler = [threading.Thread(target=self.don, daemon=True), threading.Thread(target=kareler, args=(arac, adres, cerez, self.kare, lambda: self.kapandi), daemon=True)]
            for i in self.isler:
                i.start()

        def _yolla(self, tur):
            try:
                arac._yolla({"type": tur})
            except Durduruldu as h:
                self.hata = str(h)

        def bas(self, m, cerceve):
            m.header.stamp, m.header.frame_id = self.get_clock().now().to_msg(), cerceve
            return m

        def cevir(self, ust, alt, x, y, aci):
            t = self.bas(TransformStamped(), ust)
            t.child_frame_id = alt
            t.transform.translation.x, t.transform.translation.y = float(x), float(y)
            t.transform.rotation.z, t.transform.rotation.w = math.sin(aci / 2), math.cos(aci / 2)
            return t

        def sabit(self):
            m = TFMessage()
            m.transforms = [self.cevir("base_link", "sensor_" + u["id"].lower(), u["f"], -u["r"], -math.radians(u["a"])) for u in arac.bilgi["sensorler"]]
            self.y_sabit.publish(m)

        def don(self):
            """Aracın ölçüm hızında (20 Hz) döner: önce sürüş, sonra yayın."""
            no = -1
            try:
                while not self.kapandi:
                    arac._sonraki(0.1)
                    arac._bak()
                    self.surus.adim()
                    if arac._no != no:
                        no = arac._no
                        self.yayinla(arac.olcum)
            except Durduruldu as h:
                self.hata = str(h)

        def yayinla(self, o):
            k = self.konum
            k.ekle(o)
            m = self.bas(Odometry(), "odom")
            m.child_frame_id = "base_link"
            m.pose.pose.position.x, m.pose.pose.position.y = k.x, k.y
            m.pose.pose.orientation.z, m.pose.pose.orientation.w = math.sin(k.aci / 2), math.cos(k.aci / 2)
            m.twist.twist.linear.x, m.twist.twist.angular.z = float(k.v), k.w
            self.y_odom.publish(m)
            t = TFMessage()
            t.transforms = [self.cevir("odom", "base_link", k.x, k.y, k.aci)]
            self.y_tf.publish(t)
            for ad, (st, d) in o["sensor"].items():
                if ad in self.y_menzil:
                    r = self.bas(Range(), "sensor_" + ad.lower())
                    r.radiation_type, r.field_of_view, r.min_range, r.max_range = 0, KONI, 0.02, float(arac.bilgi["menzil_m"])
                    r.range = float(d) if d is not None else math.inf if st == "clear" else -math.inf if st == "near" else math.nan      # REP 117; nan: bilinmiyor
                    self.y_menzil[ad].publish(r)
            if o.get("pil") is not None:
                b = self.bas(BatteryState(), "base_link")
                b.percentage, b.present = o["pil"] / 100.0, True
                self.y_pil.publish(b)
            s = String()
            s.data = json.dumps({"durum": o.get("durum"), "neden": arac.neden(), "asistan": o.get("asistan_acik"), "once_birak": self.surus.birak, "kalan_sn": o.get("kalan_sn")}, ensure_ascii=False)
            self.y_durum.publish(s)

        def kare(self, jpeg):
            m = self.bas(CompressedImage(), "camera")
            m.format, m.data = "jpeg", jpeg
            self.y_kamera.publish(m)

        def kapat(self):
            self.kapandi = True
            for i in self.isler:
                i.join(6)

    return Zifyr()


def main(a=None):
    try:
        import rclpy
    except ImportError:
        print("ROS 2 bulunamadı. ROS 2’yi kur, uçbirimde setup.bash dosyasını yükle, sonra yeniden dene.", file=sys.stderr)
        return 1
    from zifyr import _adres, _kayit
    rclpy.init(args=a)
    try:
        k = _kayit()
        adres = _adres(k.get("son"))
        with _Bag(adres) as arac:
            d = dugum(arac, adres, k.get(adres, ""))
            try:
                while rclpy.ok() and not d.hata:
                    rclpy.spin_once(d, timeout_sec=0.2)
            except KeyboardInterrupt:
                pass
            finally:
                d.kapat()
                d.destroy_node()
            if d.hata:
                print(d.hata, file=sys.stderr)
                return 1
    except ZifyrHatasi as h:
        print(h, file=sys.stderr)
        return 1
    finally:
        if rclpy.ok():
            rclpy.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
