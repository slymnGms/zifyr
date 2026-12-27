# -*- coding: utf-8 -*-
"""Buradan sığar mıyım (../kendi-surus.md): sürücü görüntüde boşluğun iki kenarının YERE DEĞDİĞİ noktaya dokunur, araç genişliği hesaplar.

Kamera yerden 5 cm yüksekte: eğimdeki 1° hata uzaklığı onda bir oranında şaşırtır. Bu yüzden tek sayı değil, olabilecek en dar ve en
geniş boşluk hesaplanır; kenarı gören park sensörü varsa uzaklığı o daraltır. "Sığar" en dar, "sığmaz" en geniş hesaba göre
söylenir, arası "emin değilim"dir. Araca komut vermez. Yüksekliğe bakmaz."""
import math

PAY_M = 0.02                                                 # "sığar" için iki yanda da boş kalması gereken yer
UZAK_M = 1.6                                                 # burundan; bundan uzağı hesaplanmaz
EGIM_HATA = {True: 0.8, False: 3.0}                          # derece; kamera işaretle ayarlandıysa / ayarlanmadıysa
YUKSEK_HATA = {True: 0.003, False: 0.008}
DOKUN_PX = 6.0                                               # dokunuşun 640 piksellik görüntüdeki hatası: ekranda ≈ 3 nokta, büyüteçle
SONAR_M = 0.04
EGRI = math.radians(25)                                      # iki kenar arasındaki çizgi aracın yoluna bundan eğikse sonuç söylenmez
ADIM = 24


def zemin(k, px, py, burun_m, egim, h):
    """Görüntü ortasından (px, py) uzaktaki pikselin yerdeki noktası: (burundan ileri, sağ, ışın boyu) ya da ufkun üstündeyse None."""
    c, s, y = math.cos(egim), math.sin(egim), py / k["fy"]
    asagi = s + y * c
    if asagi < 0.015:
        return None
    t = h / asagi
    return (c - y * s) * t + k["ileri_m"] - burun_m, px / k["fx"] * t, t


def piksel(k, x, y, burun_m):
    """Yerdeki (burundan ileri, sağ) noktanın görüntüdeki yeri (0…1, 0…1) ya da None."""
    a = math.radians(k["egim_deg"])
    f, h = x + burun_m - k["ileri_m"], k["yukseklik_m"]
    z = f * math.cos(a) + h * math.sin(a)
    if z < 0.03:
        return None
    return 0.5 + k["fx"] * y / z / k["en"], 0.5 + k["fy"] * (h * math.cos(a) - f * math.sin(a)) / z / k["boy"]


def cizim(k, g):
    """Araç genişliğinin yerdeki izi, ekranda görüntünün üstüne çizilir: [[sol u, sağ u, v, burundan m], …]"""
    o = []
    for x in (0.2, 0.3, 0.4, 0.6, 0.8, 1.0, 1.5):
        a, b = (piksel(k, x, y, g["front_m"]) for y in (-g["half_width_m"], g["half_width_m"]))
        if a and b:
            o.append([round(a[0], 4), round(b[0], 4), round(a[1], 4), x])
    return o


def _sonar(birimler, g, nokta):
    """Noktayı gören en uygun ön sensör: (burun çerçevesinde ileri, sağ, ölçtüğü uzaklık) ya da None."""
    en = None
    for u in birimler:
        if u["g"] != "front" or u["st"] != "ok" or u["d"] is None:
            continue
        f = u["f"] - g["front_m"]
        fark = abs(math.degrees(math.atan2(nokta[1] - u["r"], nokta[0] - f)) - u["a"])
        if fark < 15 and (en is None or fark < en[0]):
            en = fark, (f, u["r"], u["d"])
    return en and en[1]


def nokta_mi(q):
    return isinstance(q, (list, tuple)) and len(q) == 2 and all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and 0 <= x <= 1 for x in q)


def olc(k, g, birimler, sol, sag, kalibre):
    """sol, sag: dokunulan noktalar (görüntünün 0…1 oranı). Dönüş: {"karar": sigar | sigmaz | emin_degil, "neden", "en_az", "en_cok", "arac"}"""
    arac = 2 * g["half_width_m"]
    son = lambda karar, neden=None, a=None, b=None: {"karar": karar, "neden": neden, "en_az": a and round(a, 2), "en_cok": b and round(b, 2), "arac": round(arac, 2)}      # noqa: E731
    if not (nokta_mi(sol) and nokta_mi(sag)):
        return son("emin_degil", "Boşluğun iki kenarına dokun")
    P = [((q[0] - 0.5) * k["en"], (q[1] - 0.5) * k["boy"]) for q in sorted((sol, sag))]
    eg, bu = math.radians(k["egim_deg"]), g["front_m"]
    orta = [zemin(k, *p, bu, eg, k["yukseklik_m"]) for p in P]
    if None in orta:
        return son("emin_degil", "Kenarın yere değdiği yere dokun")
    if max(q[0] for q in orta) > UZAK_M:
        return son("emin_degil", "Boşluk uzak, biraz yaklaş")
    birimler = list(birimler)
    if abs(math.atan2(orta[1][0] - orta[0][0], orta[1][1] - orta[0][1])) > EGRI:
        return son("emin_degil", "Boşluğa dik dur, yeniden dokun")
    goren = [_sonar(birimler, g, q) for q in orta]
    onde = [u["d"] if u["st"] == "ok" else 0.0 for u in birimler if u["g"] == "front" and abs(u["a"]) < 20 and u["st"] in ("ok", "near")]
    de, dh = math.radians(EGIM_HATA[kalibre]), YUKSEK_HATA[kalibre]
    en_az, en_cok, yakin = math.inf, 0.0, math.inf
    for i in range(ADIM + 1):
        for h in (k["yukseklik_m"] - dh, k["yukseklik_m"], k["yukseklik_m"] + dh):
            for ea in (-DOKUN_PX, DOKUN_PX):
                for eb in (-DOKUN_PX, DOKUN_PX):
                    a, b = (zemin(k, px, py + e, bu, eg + de * (2 * i / ADIM - 1), h) for (px, py), e in zip(P, (ea, eb)))
                    if a is None or b is None:               # ufka giden hesap: o kenarı sensör ölçtüyse geçersiz, ölçmediyse geniş uç bilinmez
                        if not any(q is None and s for q, s in zip((a, b), goren)):
                            en_cok = math.inf
                        continue
                    if any(s and abs(math.hypot(q[0] - s[0], q[1] - s[1]) - s[2]) > SONAR_M for q, s in zip((a, b), goren)):
                        continue
                    w, yan = math.hypot(a[0] - b[0], a[1] - b[1]), DOKUN_PX / k["fx"] * (a[2] + b[2])
                    en_az, en_cok, yakin = min(en_az, w - yan), max(en_cok, w + yan), min(yakin, a[0], b[0])
    if any(d < min(yakin, orta[0][0], orta[1][0]) - 0.15 for d in onde):
        return son("emin_degil", "Boşluğun önünde başka bir şey var")
    if en_az == math.inf:
        return son("emin_degil", "Park sensörü ile görüntü uyuşmadı, yeniden dokun")
    en_az, ust = max(0.0, en_az), None if en_cok == math.inf else en_cok
    if en_cok < arac:
        return son("sigmaz", None, en_az, ust)
    if en_az >= arac + 2 * PAY_M:
        return son("sigar", None, en_az, ust)
    return son("emin_degil", "Biraz yaklaş, yeniden dokun" if not all(goren) or yakin > 0.5 else "Boşluk araca çok yakın genişlikte", en_az, ust)
