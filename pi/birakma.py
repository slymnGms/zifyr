# -*- coding: utf-8 -*-
"""Gazı bırakınca yavaşlama (../surus-dinamigi.md § 2): serbest, orta ya da tek pedal. Araç yalnız daha erken yavaşlar.

ESC tehlikesi: duran araçta, ya da nötrden sonra gelen eksi sinyali geri vites sayar. Bu yüzden:
  * fren yalnız gazdan hemen sonra başlar ve araya nötr girmeden sürer; bir kez bitince yeniden gaz verilene kadar başlamaz
  * 0,30 m/sn altında biter (kalan birkaç cm'yi araç kendi yuvarlanır)
  * fren gücü ölçülmemiş araçta, ölçülmeyen hızda ve geri giderken hiç çalışmaz
Yokuşta tutmaz. Menzil kazandırdığı ölçülmedi. Sayılar TAHMİNDİR."""

SEVIYE = {"serbest": 0.0, "orta": 0.8, "tek": 2.0}            # aracın kendi yavaşlamasına eklenen (m/sn²)
V_BIT, V_BAS = 0.30, 0.45                                    # m/sn: burada biter; bundan yavaşken hiç başlamaz
EN_AZ, EN_COK = 0.03, 0.5                                    # fren sinyali: altı ESC'nin ölü bölgesi, üstü ani duruş
ARTIS = 1.5                                                  # fren sinyalinin artışı (1 / sn)
PAY = 0.6                                                    # zeminin tutuşunun bu kadarı: arka teker kilitlenmesin


def yuvarlanma(v, coast):
    """Aracın gaz kesilince kendi yavaşlaması (m/sn²): zifyr._model_speed ile aynı biçim, durağan payı ölçülen değerdir."""
    return coast + 0.35 * abs(v)


def fren(seviye, v, coast, esc_fren, tutunma):
    """İstenen fren sinyali (0…1). seviye: SEVIYE anahtarı ya da eklenecek yavaşlama (m/sn²). Zemin, aracın kendi yavaşlamasından fazlasını kaldırmıyorsa 0."""
    ek, kendi = SEVIYE.get(seviye, seviye), yuvarlanma(v, coast)
    if v < 1.0:
        ek *= max(0.4, v)                                    # durmaya yakın yumuşar
    top = min(kendi + ek, PAY * tutunma)
    return 0.0 if not ek or top < kendi + 0.2 else min(EN_COK, max(EN_AZ, top / esc_fren))


class Birakma:
    ad, oz = "birakma", "gaz_birakma"

    def __init__(self, d):
        self.d, self.ayar = d, {"seviye": "serbest"}
        self.hazir, self.x, self.frenliyor = False, 0.0, False

    def ayarla(self, a):
        if a.get("seviye") not in SEVIYE:
            return "Ayar kabul edilmedi"
        if a["seviye"] != "serbest" and (n := self.engel()):
            return n
        self.ayar = {"seviye": a["seviye"]}

    def engel(self):
        """Bu araçta neden hiç çalışmaz; yoksa None."""
        return "Aracın fren gücü ölçülmedi, önce freni ölç" if "esc_brake_mps2" in self.d.p.olculmemis else None

    def seviye(self):
        """Seçili kendi karakteri varsa onun kaydırıcısı (kendi_karakter.py), yoksa buradaki seviye."""
        k = self.d.parca.get("kendi")
        x = k.birakma() if k and "kendi" not in self.d.bozuk else None
        return self.ayar["seviye"] if x is None else x

    def _bitir(self, out):
        self.hazir, self.x, self.frenliyor = False, 0.0, False
        return out

    def gaz(self, out, p, now, dt):
        if out > 0.02:
            self.hazir, self.x, self.frenliyor = p.source in ("ws", "pad"), 0.0, False      # takip, çizgi ve geri çıkma hızını kendi yönetir
            return out
        if out < -0.02 or not self.hazir:                    # sürücü, asistan ya da STOP frenliyor: onların freni; sonrasında nötrden başlanmaz
            return self._bitir(out)
        s = self.seviye()
        if (s in ("serbest", 0.0) or self.engel() or p.engel or p.yumusak or not p.esc_fwd or not self.d.guvenilir() or self.d.olcum_suruyor()
                or p.v < (V_BIT if self.frenliyor else V_BAS)):
            return self._bitir(out)
        f = fren(s, p.v, p.cfg["assist"]["coast_mps2"], p.cfg["assist"]["esc_brake_mps2"], min(self.d.firm(), self.d.tutunma() or 99.0))
        if not f:
            return self._bitir(out)
        self.x, self.frenliyor = min(f, max(self.x, EN_AZ) + ARTIS * dt), True
        return -self.x

    def ozet(self, now):
        return {**self.ayar, "frenliyor": self.frenliyor, "engel": self.engel()}
