# Üretilmiş dosya: yaris/sunucu/kayitli_tur.py değişince python3 -B yaris/arac/pi_kopya.py. Elle düzenleme.
"""Kayıtlı tur: arkadaşının dünkü turu bugün rakip olur (../zaman-kaydirmali-yaris.md). Yarış sunucusu ve araç aynı biçimi kullanır.

Paylaşılan kayıtta konum, tarih, araç ya da kişi kimliği YOKTUR: yalnız ad (yazan seçer), tur süresi, tur boyu, yolun eşit
aralıklı noktalarına varış anları ve başlangıcı (0, 0), ilk yönü yukarı olan göreli pist çizgisi. temizle() bunların dışındaki her
alanı atar; hem yazarken hem okurken çağrılır."""
import math

SURUM, TUR = 1, "zifyr-tur"
NOKTA = 100                              # turun eşit yol aralığı sayısı
EN_AZ_MS, EN_COK_MS = 2000, 30 * 60 * 1000


class Bozuk(ValueError):
    """Kullanıcıya gösterilecek cümle taşır."""


def _sayi(x, a, b):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or not a <= x <= b:
        raise Bozuk("Tur kaydı bozuk.")
    return float(x)


def temizle(d):
    """Dışarıdan gelen ya da dışarı gidecek kayıt → yalnız izinli alanlar. Bozuksa Bozuk."""
    if not isinstance(d, dict) or d.get("tur") != TUR:
        raise Bozuk("Bu dosya bir Zifyr tur kaydı değil.")
    if d.get("surum") != SURUM:
        raise Bozuk("Bu tur kaydı başka bir sürümle yazılmış.")
    sure = _sayi(d.get("sure_ms"), EN_AZ_MS, EN_COK_MS)
    an = d.get("an")
    if not isinstance(an, list) or len(an) != NOKTA + 1:
        raise Bozuk("Tur kaydı bozuk.")
    an = [round(_sayi(x, 0, sure / 1000 + 0.01), 3) for x in an]
    if an[0] != 0 or abs(an[-1] - sure / 1000) > 0.02 or any(b < a for a, b in zip(an, an[1:])):
        raise Bozuk("Tur kaydı bozuk.")
    iz = d.get("iz")
    if iz is not None:
        if not isinstance(iz, list) or len(iz) != NOKTA + 1 or any(not isinstance(p, (list, tuple)) or len(p) != 2 for p in iz):
            raise Bozuk("Tur kaydı bozuk.")
        iz = [[round(_sayi(q, -2000, 2000), 2) for q in p] for p in iz]
        if abs(iz[0][0]) > 0.05 or abs(iz[0][1]) > 0.05:     # başlangıç noktası (0, 0) olmayan iz, bir yerin koordinatı olabilir
            raise Bozuk("Tur kaydındaki pist çizgisi göreli değil.")
    ad = " ".join(str(d.get("ad") or "").split())[:24] or "Rakip"
    return {"surum": SURUM, "tur": TUR, "ad": ad, "sure_ms": round(sure), "yol_m": round(_sayi(d.get("yol_m"), 1, 5000), 1), "an": an, "iz": iz}


def kur(ad, ornek, yol_m, iz=None):
    """ornek: [(yolun payı 0…1, turun başından beri sn)], artan. İki uç 0 ve 1 olmalı."""
    an, j = [], 0
    for k in range(NOKTA + 1):
        p = k / NOKTA
        while j < len(ornek) - 2 and ornek[j + 1][0] < p:
            j += 1
        (a, x), (b, y) = ornek[j], ornek[j + 1]
        an.append(x + (y - x) * (max(a, min(b, p)) - a) / (b - a) if b > a else y)
    an[0] = 0.0
    for i in range(1, len(an)):
        an[i] = round(max(an[i - 1], an[i]), 3)
    return temizle({"surum": SURUM, "tur": TUR, "ad": ad, "sure_ms": round(ornek[-1][1] * 1000), "yol_m": yol_m, "an": an, "iz": iz})


def an(d, pay):
    """Rakip, yolun bu payına kaçıncı saniyede vardı."""
    x = max(0.0, min(1.0, pay)) * NOKTA
    i = min(NOKTA - 1, int(x))
    return d["an"][i] + (d["an"][i + 1] - d["an"][i]) * (x - i)


def yer(d, t):
    """Rakip t saniyede yolun hangi payında (0…1)."""
    A = d["an"]
    if t >= A[-1]:
        return 1.0
    a, b = 0, NOKTA
    while b - a > 1:
        m = (a + b) // 2
        a, b = (m, b) if A[m] <= t else (a, m)
    return (a + ((t - A[a]) / (A[b] - A[a]) if A[b] > A[a] else 1.0)) / NOKTA


def durum(d, pay, t):
    """Turun t. saniyesinde yolun pay kadarındayım → {"ben", "o", "fark_s"}. fark_s eksiyse öndeyim."""
    return {"ben": round(max(0.0, min(1.0, pay)), 3), "o": round(yer(d, max(0.0, t)), 3), "fark_s": round(t - an(d, pay), 1)}
