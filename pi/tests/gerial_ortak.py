# -*- coding: utf-8 -*-
"""Geri çıkma benzetimi: gerçek Pilot, düşme ve park sensörü zinciri; aracın gerçek yeri Pilot'un bilmediği ayrı bir fizikte.
Teker sayacı 4,7 cm'lik darbelerle, jiroskop gürültü ve kaymayla ölçer. Hata büyüklükleri TAHMİNDİR (Hata), araçta ölçülecek."""
import math
import random
import types

from tests.ortak import Kurulum, zifyr
from tests.test_park_asistan import olc

bm = zifyr()
import geri_iz                                  # noqa: E402
from konum_sim import SahteArac                 # noqa: E402

KIM = 7


class Hata:
    """Bir aracın ve bir denemenin gerçekten sapan yanları. kat 0: kusursuz ölçüm."""

    def __init__(self, tohum=0, kat=1.0):
        r = random.Random(tohum)
        g = lambda s: r.gauss(0, s) * kat                # noqa: E731
        self.tohum, self.kat = tohum, kat
        self.jiro_sifir = g(0.4)                         # °/sn, dururken ölçülüp çıkarılan
        self.jiro_yuruyen = 0.05 * kat                   # °/sn / √dakika: sıcaklıkla kayma (rastgele yürüyüş)
        self.jiro_olcek = 1 + g(0.01)
        self.jiro_gurultu = 0.3 + 1.2 * kat              # °/sn, titreşimle
        self.teker_olcek = 1 + g(0.015)                  # teker çapı
        self.kayma_ileri, self.kayma_geri = g(0.01), g(0.01)      # iki yönde ayrı küçük teker kayması
        self.dir_orta = math.radians(g(0.8))             # servo ortası
        self.dir_kazanc = 1 - 0.04 * kat + g(0.04)       # önden kayma / bağlantı esnemesi


class Kutu:
    """Sensör kutusu: Esp32Link'in Pilot ve geri_iz.py'nin kullandığı yüzü."""
    sim = False
    teker_var = True

    def __init__(self, cfg, saat, faz):
        self.hall, self.saat = bm.HallCounter(cfg["esp32"]["wheel_d_m"], cfg["esp32"]["pulses_per_rev"]), saat
        self.ornekler, self.d, self.fresh, self.darbe_s, self.track = [], {}, True, bm.DARBE_S, []
        self.yol, self.n, self.teker, self.imu = faz * self.hall.step, 0, True, True

    def don(self, ds):
        self.yol += abs(ds)
        while self.yol >= (self.n + 1) * self.hall.step:
            self.n += 1
            self.hall.pulse(int(self.saat() * 1e9))
        self.d = {"odo": self.hall.odo, "ws": self.wheel_speed()} if self.teker else {}

    def wheel_speed(self):
        return self.hall.speed(int(self.saat() * 1e9), self.darbe_s) if self.teker else None

    def summary(self):
        return {"ok": True}


class _Kuyruk(list):
    def popleft(self):
        return self.pop(0)


class Dunya:
    def __init__(self, hata=None, duvarlar=(), hizli=False, degis=None):
        """duvarlar: dünya çerçevesinde (x0, y0, x1, y1); hizli: bölge kartları her turda değil, seyrek yürür (çok sayıda deneme için)."""
        self.h = hata or Hata(0, 0.0)
        self.k = k = Kurulum()
        k.cfg["opsiyon"]["dusme"] = True
        if degis:
            degis(k.cfg)
        k.link = bm.ZoneLink(k.cfg, k.show.lens, bus=k.bus, clock=k.saat, thread=False)
        k.link.charge_sense.sim = {"present": False}
        self.eski = bm.time
        bm.time = types.SimpleNamespace(monotonic=lambda: k.saat.t, sleep=lambda s: None, strftime=self.eski.strftime)
        for z in k.zones.values():
            z.park = [None] * bm.PARK_CH
        cfg = self.cfg = k.cfg
        self.g, self.hizli, self.duvarlar = cfg["geometry"], hizli, list(duvarlar)
        r = self.r = random.Random(self.h.tohum + 1000)
        self.esp = Kutu(cfg, k.saat, r.random() if self.h.kat else 0.0)
        self.esp.ornekler = _Kuyruk()
        self.bat = bm.Battery(None, cfg, True)
        self.p = bm.Pilot(cfg, bm.SimDrive(), k.link, bm.ParkArray(cfg, link=k.link), self.bat, bm.Turbine(cfg, enabled=False), self.esp)
        self.m = self.p.geri_iz = geri_iz.GeriIz(self.p, cfg, saat=k.saat)
        self.s = SahteArac(self.g["wheelbase_m"], self.h.tohum + 1, jiro_dps=self.h.jiro_gurultu, jiro_kayma_dps=self.h.jiro_sifir, psi=0.0,
                           titresim_g=0.25 if self.h.kat else 0.02)
        self.v = self.dir = 0.0
        self.tut = False                                     # telefondaki parmak
        self.kesik_nabiz = False
        self.patinaj = 0.0                                   # tekerin yerden fazla döndüğü hız (m/sn)
        self.eg, self.yan = 0.0, 0.0
        self.n = 0
        self.iz = []                                         # gerçek ileri yol: (x, y, psi)

    def kapat(self):
        bm.time = self.eski

    @property
    def yer(self):
        return self.s.x, self.s.y, self.s.psi

    def fizik(self, dt):
        o, h, vf = self.p.out_t, self.h, self.g["v_full_mps"]
        if o > 0.012:
            self.v += max(-2.5, min(3.0, (o * vf - self.v) / 0.35)) * dt
        elif o < -0.02 and self.v > 0:
            self.v = max(0.0, self.v + (o * 8.0 - 0.4) * dt)
        elif o < -0.02 and not self.p.esc_fwd:
            self.v += max(-3.0, (o * vf - self.v) / 0.35) * dt
        else:
            self.v -= math.copysign(min(abs(self.v), (0.5 + 0.3 * abs(self.v)) * dt), self.v)
        hedef = self.p.out_s * math.radians(self.g["max_steer_deg"])
        self.dir += max(-6 * dt, min(6 * dt, (hedef - self.dir) * min(1.0, dt / 0.08)))
        d = math.atan(math.tan(self.dir) * h.dir_kazanc) + h.dir_orta
        for _ in range(2):
            h_dt = dt / 2
            o = self.s.imu(self.v, d, h_dt, yatma=self.yan, yokus=self.eg)
            self.s.bz += self.r.gauss(0, h.jiro_yuruyen * math.sqrt(h_dt / 60))
            o["gz"] = (o["gz"] - self.s.bz) * h.jiro_olcek + self.s.bz
            if self.esp.imu:
                self.esp.ornekler.append((self.k.saat.t, o))
        ds = self.v * dt
        # sayaç dört tekerin ortalamasını görür: dönüşte ön tekerler biraz daha çok yol alır (iki yönde aynı)
        orta = (1 + 1 / math.cos(d)) / 2
        self.esp.don(ds * orta * h.teker_olcek * (1 + (h.kayma_ileri if ds > 0 else h.kayma_geri)) + self.patinaj * dt)

    def sonar(self):
        if not self.duvarlar:
            return
        x, y, a = self.yer
        ca, sa = math.cos(a), math.sin(a)
        ar = lambda X, Y: ((X - x) * ca + (Y - y) * sa, (X - x) * sa - (Y - y) * ca)      # noqa: E731  (ileri, sağa)
        e = [("d", *ar(w[0], w[1]), *ar(w[2], w[3])) for w in self.duvarlar]
        self.p.sonar.set({u["id"]: olc(u, e) for u in self.cfg["sonars"]})

    def adim(self, surucu=None, dt=0.02):
        p, k = self.p, self.k
        self.n += 1
        if self.hizli:
            k.saat.t += dt
            if self.n % 4 == 0:
                k.link.step(k.saat.t)
        else:
            k.ilerle(dt)
        self.fizik(dt)
        if self.n % 4 == 0:
            self.sonar()
        if surucu is not None:
            if abs(surucu[0]) + abs(surucu[1]) > 0.02 or p.source == "ws":
                p.command("ws", surucu[0], surucu[1], False)
            else:
                p.bosta("ws")
        if self.tut and self.n % 5 == 0 and not self.kesik_nabiz:
            self.m.mesaj({"is": "tut"}, KIM)
        t = k.saat.t
        if p.source == "ws" and t - p.last_ws > bm.WS_TIMEOUT:
            p.release("tarayıcıdan komut gelmiyor")
        p.tick(dt)
        self.bat.update(t)
        p.update_zones(t)
        self.m.adim(t, dt)
        p.apply()

    def sur(self, sn, surucu=(0.0, 0.0), her=None):
        for _ in range(int(round(sn / 0.02))):
            self.adim(surucu(self) if callable(surucu) else surucu)
            if her:
                her(self)

    # ---- senaryo ----
    def ileri(self, sekil, yol, gaz=0.75):
        """sekil(s) → istenen direksiyon (−1…1, + sağ). yol: gerçek metre."""
        s, son = 0.0, self.yer
        self.iz.append(son)
        while s < yol - self.v ** 2 / 4:
            self.adim((gaz, sekil(s)))
            x, y, a = self.yer
            s += math.hypot(x - son[0], y - son[1])
            son = (x, y, a)
            self.iz.append(son)
        self.sur(2.0, lambda d: (-0.3 if d.v > 0.25 else 0.0, sekil(s)), her=lambda d: self.iz.append(d.yer))
        self.sur(1.0, (0.0, 0.0))

    def bas(self):
        self.tut = True
        return self.m.mesaj({"is": "bas"}, KIM)

    def birak(self):
        self.tut = False
        return self.m.mesaj({"is": "birak"}, KIM)

    def geri(self, en_cok_s=90.0, her=None):
        """Basar ve kip kapanana kadar tutar. Dönüş: ilk yanıt."""
        y = self.bas()
        for _ in range(int(en_cok_s / 0.02)):
            if not self.m.acik:
                break
            self.adim()
            if her:
                her(self)
        self.sur(1.0)
        return y

    def en_yakin(self):
        """Aracın gerçek yerinin gerçek ileri yola uzaklığı (m, yalnız yana)."""
        x, y, _ = self.yer
        return min(math.hypot(x - i[0], y - i[1]) for i in self.iz)


duz = lambda s: 0.0                                                          # noqa: E731
s_viraj = lambda s: 0.75 * math.sin(2 * math.pi * s / 4.0)                    # noqa: E731


def dar_l(yol):
    """Ortasında 90° dönüş: neredeyse tam direksiyon."""
    don = 0.5 * math.pi * 0.329 / math.tan(math.radians(24 * 0.8))
    return lambda s: 0.88 if (yol - don) / 2 < s < (yol + don) / 2 else 0.0
