# -*- coding: utf-8 -*-
"""İşaret testleri için ortak dünya: gerçek Pilot + sahte zaman + aracın kendi (Pilot'un bilmediği) fiziği + yapay kamera.
Tanıma, üretimdeki Bulucu ile gerçekten yapılır; kare çekildikten 0,08 sn sonra işlenir."""
import collections
import math
import sys
import tempfile

from tests.ortak import PI, ayar, zifyr

if PI not in sys.path:
    sys.path.insert(0, PI)
import cizgi               # noqa: E402
import isaret              # noqa: E402
import isaret_kip          # noqa: E402
import isaret_sahne as S   # noqa: E402
from tests.test_park_asistan import SahteZaman, olc  # noqa: E402

bm = zifyr()


class SahteTanici:
    """Tanici'nin arayüzü; süreç açmaz, kareyi dünya verir."""
    hata, kamera, ms, cizgi = None, object(), 3.0, None

    def __init__(self):
        self.son_ok = -1e9

    def neden(self, now):
        return None if now - self.son_ok < 0.5 else "Kameradan yeni görüntü gelmiyor"

    def close(self):
        pass


class Hiz:
    """ANA KART'taki hall sensörü yerine: gerçek hızı 2 cm/sn çözünürlükle verir."""
    sim = False

    fresh = False                                          # kartın öbür ölçümleri bu dünyada yok

    def __init__(self):
        self.v, self.var, self.yol, self.d = 0.0, True, 0.0, {"odo": 0}

    def ilerle(self, v, dt):
        """Karttaki yol sayacı: her 4,7 cm'de bir darbe; tel kopunca (var = False) durur. duyu_kaybi.py darbeyi buradan anlar."""
        self.v = v
        if self.var:
            self.yol += abs(v) * dt
            self.d["odo"] = int(self.yol / 0.047)

    def wheel_speed(self):
        return round(abs(self.v) / 0.02) * 0.02 if self.var else None

    def summary(self):
        return {"ok": self.var}


class Dunya:
    def __init__(self, kazanc=1.0, fps=20, mod=0, gurultu=4, bulanik=0.5, **isaret_ayar):
        self.eski, bm.time = bm.time, SahteZaman()
        _, cfg = ayar()
        cfg["leds"]["transport"] = "esp32"
        self.klasor = tempfile.TemporaryDirectory()
        cfg["isaret"] = {**isaret_ayar, "tur": {"klasor": self.klasor.name, **isaret_ayar.get("tur", {})}}
        self.cfg, self.g = cfg, cfg["geometry"]
        self.park = bm.ParkArray(cfg, sim=True)
        self.park.sim_step = lambda v, dt: None
        self.hiz = Hiz()
        self.p = bm.Pilot(cfg, bm.SimDrive(), bm.NullLights(), self.park, bm.Battery(None, cfg, True), bm.Turbine(cfg, enabled=False), self.hiz)
        self.p.armed_at = 0.0
        self.p.set_mode(index=mod)
        self.t = SahteTanici()
        self.m = self.p.isaret = isaret_kip.IsaretMerkezi(self.p, None, cfg, tanici=self.t, saat=lambda: bm.time.t)
        self.b, self.cb = isaret.Bulucu(self.m.ayar), cizgi.CizgiBulucu(self.m.ayar)
        self.gercek = None                                 # kameranın gerçek yeri ayardakinden farklıysa
        self.zemin, self.goruntu = None, {}                # yerdeki bantlar (S.Zemin), S.ciz için ek ayarlar
        self.kazanc, self.kare_ara, self.gurultu, self.bulanik = kazanc, 1 / fps, gurultu, bulanik
        self.x = self.y = self.yon = self.v = self.dir = 0.0
        self.levhalar = lambda d: []                       # dünya → araç çerçevesindeki levhalar
        self.engeller = lambda d: []                       # araç çerçevesinde (arka aks) sonar engelleri
        self.kamera_var, self.nabiz, self.n = True, True, 0
        self.sira, self.t_kare, self.t_sonar = collections.deque(), 0.0, 0.0
        self.kayit = []

    def kapat(self):
        self.m.tur.kapat()
        self.m.tur.kuyruk.join()
        bm.time = self.eski
        self.klasor.cleanup()

    @property
    def t0(self):
        return bm.time.t

    def goreli(self, X, Y):
        return S.goreli(self.x, self.y, self.yon, self.g["front_m"], X, Y)

    def fizik(self, dt):
        """Pilot'un hız modelinden ayrı: ESC gecikmesi, ölü bölge, kazanç farkı, gerçek fren. İleri giderken eksi gaz frendir."""
        o = self.p.out_t
        if o > 0.012:
            self.v += max(-2.5, min(3.0, (o * self.g["v_full_mps"] * self.kazanc - self.v) / 0.35)) * dt
        elif o < -0.02 and self.v > 0:
            self.v = max(0.0, self.v + (o * 8.0 - 0.4) * dt)
        elif o < -0.02 and not self.p.esc_fwd:
            self.v += max(-3.0, (o * self.g["v_full_mps"] * self.kazanc - self.v) / 0.35) * dt
        else:
            self.v -= math.copysign(min(abs(self.v), (0.5 + 0.3 * abs(self.v)) * dt), self.v)
        hedef = self.p.out_s * math.radians(self.g["max_steer_deg"])
        self.dir += max(-4 * dt, min(4 * dt, hedef - self.dir))
        kappa = math.tan(self.dir) / self.g["wheelbase_m"]
        self.yon += self.v * kappa * dt
        self.x += self.v * math.cos(self.yon) * dt
        self.y += self.v * math.sin(self.yon) * dt
        self.hiz.ilerle(self.v, dt)

    def adim(self, surucu=None, dt=0.02):
        bm.time.t += dt
        now = bm.time.t
        self.fizik(dt)
        if now - self.t_sonar >= 0.04:
            self.t_sonar = now
            e = self.engeller(self)
            self.park.set({u["id"]: olc(u, e) if e else None for u in self.cfg["sonars"]} if not getattr(self, "sonar_bozuk", None) else self.sonar_bozuk)
        if self.kamera_var and now - self.t_kare >= self.kare_ara:
            self.t_kare = now
            self.n += 1
            if self.m.gerekli():
                self.sira.append((now, S.ciz(self.levhalar(self), self.gercek or self.m.ayar, gurultu=self.gurultu, bulanik=self.bulanik, tohum=self.n,
                                               zemin=(self.zemin, self.x, self.y, self.yon) if self.zemin else None, **self.goruntu)))
        while self.sira and now - self.sira[0][0] >= 0.08:
            t, im = self.sira.popleft()
            self.t.son_ok = now
            ne = self.m.gerekli()
            self.t.cizgi = self.cb.bul(im) if ne & isaret.CIZGI else None
            self.m.kare(t, self.b.bul(im) if ne & isaret.ISARET else [])
        if self.nabiz:
            self.m.mesaj({"is": "nabiz"}, 7)
        if surucu:
            self.p.command("ws", surucu[0], surucu[1], False)
        self.p.tick(dt)
        self.m.adim(now, dt)
        self.p.apply()

    def sur(self, sn, surucu=None, her=None):
        for _ in range(int(round(sn / 0.02))):
            self.adim(surucu(self) if callable(surucu) else surucu)
            if her:
                her(self)

    def ac(self, kip="takip"):
        """Telefondaki basılı onay: önce ekran açılır, sonra 1,25 sn basılı tutulur."""
        self.m.mesaj({"is": "izle", "kip": kip}, 7)
        self.sur(0.6)
        self.m.mesaj({"is": kip + "Bas"}, 7)
        self.sur(1.24)
        return self.m.mesaj({"is": kip + "Ac"}, 7)

    def takip_ac(self):
        return self.ac("takip")
