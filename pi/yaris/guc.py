# Üretilmiş dosya: yaris/sunucu/guc.py değişince python3 -B yaris/arac/pi_kopya.py. Elle düzenleme.
"""Yarış güçlerinin sunucu ile araç arasında ortak kısmı: etkiler, tavan hesabı, imza. Yalnız standart kitaplık (../kurallar.md § Güçler).

Sunucu "bu araçta şu etki var, şu kadar kaldı" der; ne kadar kısılacağını ve en çok ne kadar süreceğini araç bu tablodan kendi bulur (arac/sinir.py → Guc).
Güç yalnız gaz tavanını değiştirir: fren ve direksiyon burada yoktur. İtki de yarışın ayırdığı payı geri verir, aracın kendi sınırını yükseltmez."""
import hashlib
import hmac
import json
import math

CARPAN = {"yavas": 0.6, "tuzak": 0.5, "dalga": 0.6}          # yavaşlatanlar: yarış tavanının payı
SURE_S = {"yavas": 2.5, "tuzak": 2.0, "dalga": 1.5, "it": 2.0, "kalkan": 4.0}      # aracın kabul edeceği en uzun süre
TABAN_CARPAN = 0.4                                           # güç, tavanı yarış tavanının bu kadarının altına indiremez: duran araç engeldir
TAZE_S = 1.0                                                 # imzalı bölüm bundan eskiyse tekrar edilmiş sayılır
KIT_CARPAN = 1.0                                             # yeri ayrıldı: takılı kitin güce etkisi (karar bekliyor, sorular.md 16). 1: kit fark etmez


def sayi(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def tavan(tavan, taban, pay, adlar):
    """Güçsüz tavandan güçlü tavan. adlar: süren etkiler. Bayrak, ters yön ya da pit tavanı tabanın altına çektiyse itki açılmaz."""
    if "it" in adlar and tavan >= taban:
        tavan = max(tavan, min(1.0, pay))
    c = min([CARPAN[a] for a in adlar if a in CARPAN], default=1.0)
    return tavan if c >= 1.0 else min(tavan, max(taban * TABAN_CARPAN, min(tavan, taban) * c * KIT_CARPAN))


def imza(bilet, kimlik, g):
    """Aracın biletiyle (yalnız sunucu ve o araç bilir) HMAC-SHA256. Araç kimliği de girer: başka aracın iletisi işe yaramaz."""
    ileti = json.dumps([kimlik, g["t"], g["pay"], [[e["no"], e["ad"], e["ms"]] for e in g["etki"]]], separators=(",", ":"))
    return hmac.new(bilet.encode(), ileti.encode(), hashlib.sha256).hexdigest()


def imzala(bilet, kimlik, t, pay, etki):
    """etki: [(no, ad, kalan sn)] → komut iletisinin "guc" bölümü."""
    g = {"t": round(t, 3), "pay": round(pay, 3), "etki": [{"no": n, "ad": a, "ms": int(s * 1000)} for n, a, s in etki]}
    return {**g, "imza": imza(bilet, kimlik, g)}


class Denetci:
    """Araçta: gelen "guc" bölümü gerçekten bu bağın sunucusundan ve yeni mi. fark: sunucu saati − araç saati, None: daha ölçülmedi."""

    def __init__(self):
        self.son_t, self.ret = None, 0

    def al(self, g, bilet, kimlik, simdi, fark):
        """Dönüş: güvenilir bölüm ya da None (etki yok sayılır)."""
        try:
            ok = (bool(bilet) and bool(kimlik) and fark is not None and isinstance(g, dict) and sayi(g["t"]) and sayi(g["pay"]) and isinstance(g["etki"], list) and len(g["etki"]) <= len(SURE_S)
                  and all(type(e["no"]) is int and e["ad"] in SURE_S and type(e["ms"]) is int for e in g["etki"])
                  and isinstance(g["imza"], str) and hmac.compare_digest(g["imza"].encode(), imza(bilet, kimlik, g).encode())
                  and abs(simdi + fark - g["t"]) <= TAZE_S and (self.son_t is None or g["t"] >= self.son_t))
        except (KeyError, TypeError, ValueError):
            ok = False
        if not ok:
            self.ret += 1
            return None
        self.son_t = g["t"]
        return g
