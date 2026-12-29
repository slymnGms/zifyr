# Üretilmiş dosya: yaris/arac/konumcu.py değişince python3 -B yaris/arac/pi_kopya.py. Elle düzenleme.
"""Gerçek aracın pistteki yeri: teker hızı ve dönüş ölçümünden (kestirim.py). Sürüş çevriminden her adımda adim() çağrılır.

  - Serbest (lobi, pist taraması): bulunduğu yerden ölü hesap; pist bilinmese de iz çıkar.
  - Kalkış yeri: araç yerini kendi göremez. Sürücü aracı yerine koyup "Hazırım" deyince (komutta hazir: true) duran araç, sunucunun bildirdiği
    kalkış yerini kendi yeri sayar. Araç o an yürüyorsa saymaz: sürücü durup yeniden "Hazırım" der.
  - Yarış: ölü hesap + pist eşleme (saniyede 5 kez).
guvenilir: yer, araç ile başka engeli ayıracak kadar kesin mi (carpisma.py). Kalkış yerinden başlamadıysa, dönüş sensörü sustuysa, araç dururken elle
çevrildiyse, devrildiyse, kırmızı bayrak çıktıysa (pistte insan olabilir, araç taşınabilir) ya da belirsizlik büyüdüyse hayır: normal fren eşiği geçerli kalır.
Gerçek araçta denenmedi; sayılar (T) tahmindir."""
import math

from .kestirim import Kestirim
from .pist import Gecersiz, Pist

DURUS_MPS, DURUS_S = 0.05, 0.5           # (T) "duruyor": bu hızın altında, bu kadar süredir
ESLE_S = 0.2
BELIRSIZ_EN_COK_M = 0.6                  # (T) carpisma.ARAC_YARICAP_M kadar: bundan kaba yerle araç-engel ayrımı yapılmaz
ELLE_RAD, ELLE_RAD_S = 0.35, 0.15        # (T) araç dururken bu kadar döndüyse elle çevrilmiştir; bundan yavaş dönüş sensör kaymasıdır


class Konumcu:
    def __init__(self):
        self.x = self.y = self.yon = self.v = 0.0
        self.t = None
        self.k = None                                        # kalkış yerinden beri kestirim; None: serbest ölü hesap
        self.evre, self.hazir, self.saglam = "", None, False
        self._dur = self._elle = self._esle = 0.0

    def komut(self, d, pist):
        """Sunucunun komutu. pist: sunucunun yolladığı pist verisi (sözlük) ya da None."""
        if not isinstance(d, dict) or d.get("tip") != "komut":
            return
        self.evre = str(d.get("evre", ""))
        if self.evre == "kirmizi":
            self.saglam = False
        if self.evre != "izgara":
            self.hazir = False
            return
        h, y = d.get("hazir") is True, d.get("yer")
        yeni, self.hazir = h and self.hazir is False, h
        if yeni and self.duruyor and isinstance(y, dict):
            self.koy(pist, y)

    def koy(self, pist, y):
        """Araç bu kalkış yerinde sayılır. Dönüş: yer geçerli miydi."""
        try:
            x, yy, yon = float(y["x"]), float(y["y"]), float(y["yon"])
            if not all(map(math.isfinite, (x, yy, yon))):
                return False
            self.k = Kestirim(Pist(pist), x, yy, yon)
        except (Gecersiz, KeyError, TypeError, ValueError):
            return False
        self.x, self.y, self.yon, self.saglam, self._elle = x, yy, yon, True, 0.0
        return True

    def cik(self):
        """Etkinlikten çıkıldı: yer serbest hesaba döner."""
        self.k, self.evre, self.hazir, self.saglam = None, "", None, False

    @property
    def duruyor(self):
        return self._dur >= DURUS_S

    @property
    def guvenilir(self):
        return self.k is not None and self.saglam and self.k.belirsizlik_m <= BELIRSIZ_EN_COK_M

    def adim(self, t, dt, v, donus, taze=True, devrik=False, gaz=False):
        """dt içindeki teker hızı v (m/sn, geri eksi) ve dönüş (rad, sola artı). taze: dönüş sensöründen mi geldi.
        gaz: motora gaz gidiyor mu."""
        self.t, self.v = t, v
        self._dur = self._dur + dt if abs(v) < DURUS_MPS else 0.0
        self._elle = self._elle + donus if self._dur and dt > 0 and abs(donus) / dt > ELLE_RAD_S else 0.0
        if not taze or devrik or abs(self._elle) > ELLE_RAD:
            self.saglam = False
        k = self.k
        if k is None:
            a = self.yon + donus / 2
            self.x, self.y, self.yon = self.x + v * dt * math.cos(a), self.y + v * dt * math.sin(a), (self.yon + donus + math.pi) % (2 * math.pi) - math.pi
            return
        if dt > 0:
            k.adim(dt, v, donus / dt, gaz)
        self._esle += dt
        if self.evre == "yaris" and self._esle >= ESLE_S and not self._dur:
            self._esle = 0.0
            k.esle()
        self.x, self.y, self.yon = k.x, k.y, k.yon

    def konum(self, pil=None):
        """Ajan.konum biçimi; daha adım yoksa None."""
        return None if self.t is None else (self.t, self.x, self.y, self.yon, self.v, pil)
