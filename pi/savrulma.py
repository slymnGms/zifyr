# -*- coding: utf-8 -*-
"""Jiroskoplu savrulma düzeltmesinin Pi tarafı (../surus-dinamigi.md § 13). Düzeltmeyi ANA KART verir (bolge/src/savrulma.h, 250 Hz):
buradan yalnız ayar gider ve durumu okunur. Pi aynı düzeltmeyi gerçek araçta hiçbir zaman kendisi uygulamaz.

Benzetimde kart yoktur: aynı hesabın Python eşi (Duzeltme) IMU örnekleriyle çalışır; ikisini tests/test_savrulma.py karşılaştırır.
Kapalı başlar. Önce Düşük ve yalnız Hız 1: öbür hızlar ayrıca açılır. Düz gitme desteği açıkken çalışmaz, iki düzeltme birbirini itmesin.
Kilit, STOP, arıza, geri vites ve kopan bağlantı düzeltmeyi hemen sıfırlar. Sayılar TAHMİNDİR."""
import math

from hareket import G

TAVAN, KAZANC, OLU = 0.20, 1.5, 0.44                         # savrulma.h ile aynı (SAV_*)
EN_AZ_MPS, HIZ, SUZ_S, SERVO_S, UZUN_S = 0.8, 4.0, 0.015, 0.12, 1.0
GUC = {"kapali": 0.0, "dusuk": 0.06, "orta": 0.10, "yuksek": 0.15}      # tam direksiyonun payı
ACIK, ILERI, GAZ_KES, DIR_TERS, GAZ_TERS = 1, 2, 4, 8, 16
DURUM = ("kapali", "bekliyor", "hazir", "duzeltiyor", "supheli", "birakti")
YAY_S = 0.1
TAZE_S = 0.1                                                 # benzetimde jiroskop bu kadar susarsa düzeltme sıfırlanır (kartta 30 ms)


def _kirp(x, s):
    return max(-s, min(s, x))


class Duzeltme:
    """savrulma.h → SavHesap. gz rad/sn (+ sola), delta rad (+ sağa). Dönüş: + sağa pay (tam sapma = 1)."""

    def __init__(self):
        self.sifirla()

    def sifirla(self):
        self.ek = self.d = self.w = self.uzun = self.sakin = 0.0
        self.birakti = False

    def adim(self, dt, gz, v, delta, dingil, maks, guc):
        self.d += (delta - self.d) * min(1.0, dt / SERVO_S)
        self.w += (gz - self.w) * min(1.0, dt / SUZ_S)
        hedef = 0.0
        if guc > 0 and v > EN_AZ_MPS:
            bek = _kirp(-v * math.tan(self.d) / dingil / (1 + (v / 6) ** 2), 1.1 * G / v)
            x = self.w - bek
            if x * self.w <= 0:                              # önden kayma: düzeltilmez
                x = 0.0
            x = x - OLU if x > OLU else x + OLU if x < -OLU else 0.0
            if x == 0:
                self.sakin += dt
                if self.sakin > 0.2:
                    self.birakti = False
            else:
                self.sakin = 0.0
            hedef = _kirp(KAZANC * x * dingil / (v * maks), guc)
            self.uzun = self.uzun + dt if abs(hedef) >= 0.95 * guc else 0.0
            if self.uzun > UZUN_S:
                self.birakti = True
            if self.birakti:
                hedef = 0.0
        else:
            self.uzun, self.birakti = 0.0, False
        self.ek += _kirp(hedef - self.ek, HIZ * dt)
        return self.ek


class Savrulma:
    ad, oz = "savrulma", "savrulma_duzeltme"

    def __init__(self, d):
        self.d, self.ayar = d, {"seviye": "kapali", "gaz_kes": False, "her_hiz": False}
        self.kart = getattr(getattr(d.p, "drive", None), "pca", None)
        self.kart = self.kart if hasattr(self.kart, "savrulma") else None
        self.h, self._son, self._t, self._say = Duzeltme(), (None, float("-inf")), None, 0
        self.duzeltiyor = False

    def ayarla(self, a):
        y = {k: a.get(k, self.ayar[k]) for k in self.ayar}
        if y["seviye"] not in GUC or not isinstance(y["gaz_kes"], bool) or not isinstance(y["her_hiz"], bool):
            return "Ayar kabul edilmedi"
        if y["seviye"] != "kapali" and self.ayar["seviye"] == "kapali":
            if n := self.engel():
                return n
            if y["seviye"] != "dusuk" and "gaz_kes" not in a:      # ekrandan ilk açılış; kayıttan okurken bütün alanlar gelir
                return "Önce Düşük ile dene"
        self.ayar = y

    def engel(self):
        p = self.d.p
        if p.yardim.h.duz_gitme:
            return "Önce düz gitme desteğini kapat"
        if self.kart is None and not self.d.app.get("sim"):
            return "Bu düzeltme ana kartta çalışır, kart bağlı değil"
        return None

    def guc(self):
        """İstenen güç (0…TAVAN): seçili kendi karakterinin kaydırıcısı, yoksa buradaki seviye."""
        k = self.d.parca.get("kendi")
        x = k.savrulma() if k and "kendi" not in self.d.bozuk else None
        return GUC[self.ayar["seviye"]] if x is None else x * GUC["yuksek"]

    def neden(self):
        """Açık ama şu an neden çalışmıyor; çalışıyorsa None."""
        p = self.d.p
        if n := self.engel():
            return n
        if not self.ayar["her_hiz"] and p.mode_i != 0:
            return "Şimdilik yalnız Sakin modda çalışır"
        if not self.d.guvenilir():
            return "Teker hızı ölçülmüyor"
        return None

    def _etkin(self, p):
        return bool(self.guc() > 0 and not self.neden() and not p.engel and not p.locked and not p.yumusak and p.power.state == "on" and p.esc_fwd)

    def paket(self, p):
        """KP_SAVRULMA yükü (can_protokol.md § 13)."""
        c, g = p.cfg, p.cfg["geometry"]
        b = ((ACIK if self._etkin(p) else 0) | (ILERI if p.esc_fwd else 0) | (GAZ_KES if self.ayar["gaz_kes"] else 0)
             | (DIR_TERS if c["steer_invert"] else 0) | (GAZ_TERS if c["esc_invert"] else 0))
        yol = math.pi * c["esp32"]["wheel_d_m"] / c["esp32"]["pulses_per_rev"]
        alan = min(x or c["steer_range_us"] for x in (c["steer_right_us"], c["steer_left_us"], c["steer_range_us"]))
        u16 = lambda x: max(0, min(65535, round(x))).to_bytes(2, "little")      # noqa: E731
        return bytes([b, round(100 * min(TAVAN, self.guc()))]) + u16(yol * 1e5) + u16(g["wheelbase_m"] * 1000) + bytes([round(g["max_steer_deg"])]) + u16(c["steer_center_us"]) + u16(alan)

    def adim(self, p, now, dt):
        if self.kart is None:
            return
        if self.guc() <= 0 and (self._son[0] is None or not self._son[0][0] & ACIK):      # kapalıyken hat meşgul edilmez
            return
        y = self.paket(p)
        if y != self._son[0] or now - self._son[1] >= YAY_S:      # STOP ve kilit yayın sırasını beklemez
            self.kart.savrulma(y)
            self._son = (y, now)

    def direksiyon(self, s, p, now, dt):
        """Yalnız benzetim: karttaki hesabın eşi, IMU'nun son değeriyle."""
        if self.kart is not None or not self.d.app.get("sim"):
            return s
        h, maks = p.yardim.h, math.radians(p.cfg["geometry"]["max_steer_deg"])
        if not self._etkin(p) or not h.taze(now) or now - h.t > TAZE_S or h.kesik:
            self.h.sifirla()
            self.duzeltiyor = False
            return s
        if dt <= 0:                                          # apply() bir çevrimde birden çok çağrılır: düzeltme olduğu gibi kalır
            return _kirp(s + self.h.ek, 1.0)
        ek = self.h.adim(dt, h.wz, p.v, s * maks, h.L, maks, min(TAVAN, self.guc()))
        once, self.duzeltiyor = self.duzeltiyor, abs(ek) > 0.01
        self._say += self.duzeltiyor and not once
        return _kirp(s + ek, 1.0)

    def gaz(self, out, p, now, dt):
        """Yalnız benzetim (kartta savrulma.h → gaz)."""
        return out * 0.6 if self.kart is None and self.ayar["gaz_kes"] and self.duzeltiyor and out > 0.02 and abs(self.h.ek) >= 0.5 * self.guc() else out

    def ozet(self, now):
        o = {**self.ayar, "guc": round(100 * min(TAVAN, self.guc())), "engel": self.engel(), "neden": self.neden() if self.guc() > 0 else None,
             "ek": round(100 * self.h.ek), "say": self._say, "durum": "duzeltiyor" if self.duzeltiyor else "birakti" if self.h.birakti else "hazir" if self._etkin(self.d.p) else "kapali"}
        if self.kart is not None:
            k = self.kart.sav_durum(now)
            if k is not None:
                o.update(durum=DURUM[k[0]], ek=k[1], say=k[2])
            elif self.guc() > 0:
                o.update(durum="yok", neden=o["neden"] or "Ana kart yanıt vermiyor: kart yazılımı eski olabilir")
        return o
