# -*- coding: utf-8 -*-
"""Yavaş tepki desteği (../erisim.md): aracın hız tavanını indirir, otomatik freni ve uyarıyı erkene alır.

Tepki oyunu telefondadır; ölçülen süre araca HİÇ gelmez, yalnız seçilen kademe gelir. Ölçüm sağlık değerlendirmesi değildir.
Destek yalnız kısar: fren hiç kısılmaz, asistanın sayıları yalnız güvenli yana kayar. Kademe 0, desteksiz davranışın aynısıdır.
Sayılar TAHMİNDİR, araç yürüyünce ayarlanacak."""
from karakter import guvenli

# en_cok_ms: oyundaki ortanca süre buna kadarsa bu kademe önerilir. tavan: en yüksek hız (m/sn). uyari_m, tepki_s: uyarı uzaklığına ve
# asistanın saydığı tepki süresine eklenen. bekle_ms: telefonda düğmenin basıldı sayılması için geçen süre (titreyen elde yanlış basmayı eler)
KADEME = (
    {"en_cok_ms": 400, "tavan": None, "uyari_m": 0.0, "tepki_s": 0.0, "bekle_ms": 0},
    {"en_cok_ms": 600, "tavan": 2.4, "uyari_m": 0.1, "tepki_s": 0.15, "bekle_ms": 100},
    {"en_cok_ms": 900, "tavan": 1.6, "uyari_m": 0.2, "tepki_s": 0.3, "bekle_ms": 200},
    {"en_cok_ms": None, "tavan": 1.0, "uyari_m": 0.3, "tepki_s": 0.5, "bekle_ms": 350},
)


class Tepki:
    def __init__(self, pilot, kademe=0):
        self.p, self.kademe, self.pa = pilot, kademe, pilot.pa
        zemin = self.pa.zemin
        self.pa.zemin = lambda a: zemin(self._erken(a))      # karakter.py zemini değiştirdiğinde de destek üstünde kalsın
        gaz = pilot.yardim.gaz
        pilot.yardim.gaz = lambda out, p: self.gaz(gaz(out, p), p)
        self._uygula()

    @property
    def k(self):
        return KADEME[self.kademe]

    def _erken(self, a):
        k = self.k
        return {**a, "warn_m": a["warn_m"] + k["uyari_m"], "react_s": a["react_s"] + k["tepki_s"]}

    def _uygula(self):
        K = self.p.karakter
        v = self.pa.v_safe                                   # karakter geçişi sürüyorsa kayan güvenli hız bozulmasın
        self.pa.zemin(guvenli(K.asis, K.k["asistan"], K.t[K._onceki]["asistan"] if K._t0 is not None else {}))
        if K._t0 is not None:
            self.pa.v_safe = v

    def sec(self, kademe):
        """Dönüş: olmadıysa neden."""
        if type(kademe) is not int or not 0 <= kademe < len(KADEME):
            return "Ayar kabul edilmedi"
        p = self.p
        if kademe < self.kademe and (abs(p.v) > 0.05 or abs(p.inp["t"]) > 0.02):      # gevşetmek hızı artırır
            return "Önce aracı durdur"
        self.kademe = kademe
        self._uygula()
        return None

    def gaz(self, out, p):
        t = self.k["tavan"]
        if t is None or out < 0 and p.esc_fwd and p.v > 0.05:      # ileri giderken eksi çıkış frendir
            return out
        t /= p.cfg["geometry"]["v_full_mps"]
        return max(-t, min(t, out))
