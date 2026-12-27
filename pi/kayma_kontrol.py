# -*- coding: utf-8 -*-
"""Kayma kontrolü (../surus-dinamigi.md § 11): kalkışta teker boşa dönerse gazı, frende kilitlenirse freni kısa aralıklarla azaltır.

Dört teker birlikte ölçülür ve kumanda edilir. İki koşulu vardır, sağlanmazsa açılmaz ve nedenini söyler:
  * iki teker darbesi arasındaki yol en çok ADIM_COK: bugünkü 4,7 cm ile 1 m/sn'de ölçüm 47 ms gecikir, kontrol salınır
  * yalnız benzetim: fren darbesi durma yolunu uzatabilir, gerçek lastikle ölçülmeden araçta açılmaz (YALNIZ_SIM)
Asistanın, STOP'un ve duruşların freni asla azaltılmaz; yalnız sürücünün freni. Bırakılan fren nötre inmez: nötrden sonra gelen eksi
sinyali ESC geri vites sayabilir. Darbe TAVAN_S'yi aşınca kontrol o frende çekilir."""
import math

YALNIZ_SIM = True
ADIM_COK = 0.0125                                            # m; 100 mm tekerde ≥ 25 darbe / tur (8 mıknatıs)
DARBE_S = 0.0015                                             # sayaç bundan sık darbeyi titreşim sayar: üstündeki hız eksik okunur
G = 9.81
KAY_MPS, KAY_ORAN = 0.35, 0.2                                # teker ile gövde arasındaki fark bunu geçerse kayma
GAZ_AZ, GAZ_IN, GAZ_CIK = 0.25, 5.0, 1.2                     # gaz çarpanının tabanı ve saniyedeki değişimi
FREN_AZ, BIRAK_S, BAS_S, TAVAN_S = 0.35, 0.06, 0.10, 1.5     # bırakınca kalan fren payı, süreler, bir frende en çok çalışma
V_AZ = 0.8


class KaymaKontrol:
    ad, oz = "kayma", "kayma_kontrolu"

    def __init__(self, d):
        self.d, self.ayar = d, {"cekis": False, "abs": False}
        self.vg, self.kat, self.f_t, self.f_top = 0.0, 1.0, None, 0.0
        self.calisan, self.say = None, {"cekis": 0, "abs": 0}

    def adim_m(self):
        e = self.d.p.cfg["esp32"]
        return math.pi * e["wheel_d_m"] / e["pulses_per_rev"]

    def engel(self):
        a = self.adim_m()
        if a > ADIM_COK:
            cm = lambda x: f"{x * 100:.1f}".replace(".", ",")      # noqa: E731
            return f"Teker sensörü {cm(a)} cm’de bir ölçüyor, en çok {cm(ADIM_COK)} cm gerekir. Orta mile 8–12 mıknatıs takılınca açılır"
        if YALNIZ_SIM and not self.d.app.get("sim"):
            return "Gerçek araçta denenmedi, şimdilik yalnız benzetimde açılır"
        return None

    def ayarla(self, a):
        y = {k: a.get(k, self.ayar[k]) for k in self.ayar}
        if not all(isinstance(x, bool) for x in y.values()):
            return "Ayar kabul edilmedi"
        if any(y.values()) and (n := self.engel()):
            return n
        self.ayar = y

    def _sal(self):
        self.kat, self.f_t, self.f_top, self.calisan = 1.0, None, 0.0, None

    def govde(self, vt, h, dt):
        """Gövdenin hızı: ivmeölçerle ilerler, teker kaymıyorken tekere yaslanır. Kaymada teker neredeyse hiç sayılmaz."""
        self.vg = max(0.0, self.vg + h.g_boy * G * dt)
        yakin = abs(vt - self.vg) < max(0.15, 0.08 * self.vg)
        self.vg += (vt - self.vg) * min(1.0, dt / (0.15 if yakin else 3.0))
        return self.vg

    def gaz(self, out, p, now, dt):
        h, vt = p.yardim.h, p.v
        if (not any(self.ayar.values()) or self.engel() or not self.d.guvenilir() or not h.taze(now) or h.kesik or not p.esc_fwd
                or vt > 0.8 * self.adim_m() / DARBE_S):
            self.vg = max(0.0, vt)
            self._sal()
            return out
        vg = self.govde(vt, h, dt)
        esik = max(KAY_MPS, KAY_ORAN * vg)
        if out > 0.02:
            self.f_t, self.f_top = None, 0.0
            return self._cekis(out, vt - vg, esik, dt)
        self.kat = 1.0
        if out < -0.02:
            return self._abs(out, vg - vt, esik, p, now, dt, vg)
        self._sal()
        return out

    def _cekis(self, out, kay, esik, dt):
        if not self.ayar["cekis"]:
            self.calisan = None
            return out
        if kay > esik:
            if self.calisan != "cekis" and self.kat == 1.0:
                self.say["cekis"] += 1
            self.kat = max(GAZ_AZ, self.kat - GAZ_IN * dt)
        elif kay < 0.6 * esik:
            self.kat = min(1.0, self.kat + GAZ_CIK * dt)
        self.calisan = "cekis" if self.kat < 0.995 else None
        return out * self.kat

    def _abs(self, out, kay, esik, p, now, dt, vg):
        ustun = p.pa.brake > 0.02 or p.locked or p.yumusak or p.power.state == "stopping"      # asistanın ve duruşların freni: dokunma
        if not self.ayar["abs"] or ustun or vg < V_AZ or self.f_top > TAVAN_S:
            self.f_t, self.calisan = None, None
            return out
        gecen = None if self.f_t is None else now - self.f_t
        if kay > esik and (gecen is None or gecen > BIRAK_S + BAS_S):
            self.f_t, gecen = now, 0.0
            self.say["abs"] += 1
        self.calisan = "abs" if gecen is not None and gecen <= BIRAK_S + BAS_S else None
        if self.calisan:
            self.f_top += dt
        return min(-0.05, out * FREN_AZ) if gecen is not None and gecen < BIRAK_S and out < -0.05 else out

    def ozet(self, now):
        return {**self.ayar, "calisan": self.calisan, "say": self.say, "engel": self.engel(), "adim": round(self.adim_m() * 100, 1), "gerek": round(ADIM_COK * 100, 2)}
