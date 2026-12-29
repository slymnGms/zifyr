# -*- coding: utf-8 -*-
"""Durum ışıkları: "kendi gidiyor", stop bandında pil, park uyarısının deseni, şarj, ruh hâli ve kamp lambası (../isik-paketleri.md).

Yalnız çizim; ne zaman çizileceğine isik_merkez.py karar verir. Kurallar:
  * Hiçbir anlam yalnız renkle anlatılmaz: her durumun kendi biçimi ya da ritmi vardır.
  * "Kendi gidiyor" ışığı ön bant, kaput ve stop bandına hiç yazmaz: fren, sinyal, dörtlü, geri ve kalkış ışığı orada olduğu gibi kalır.
  * Buradaki hiçbir ışık saniyede üçten çok yanıp sönmez."""
import math

BEYAZ, KIRMIZI, SICAK = (1.0, 0.9, 0.8), (1.0, 0.03, 0.01), (1.0, 0.55, 0.2)
# Kendi gidiyor: (alışılmış renk, renk körlüğü seçeneği). İkincisi kırmızı, turuncu ve beyazdan üç renk körlüğü türünde de uzak durur
KENDI = ((0.0, 0.85, 0.72), (0.0, 0.62, 0.95))
KENDI_BOLGE = ("sill", "fin", "intake")
PIL_SN, PIL_AZ = 4.0, 20
RUH = {"saskin": 1.1, "yorgun": 2.0, "mutlu": 1.6}           # süre (sn)


def _kat(c, k):
    return (c[0] * k, c[1] * k, c[2] * k)


def _sinir(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def nefes(now, sure, en_az):
    """Yavaş nefes: en_az…1."""
    return en_az + (1 - en_az) * (0.5 + 0.5 * math.cos(now * math.tau / sure))


def kendi(out, px, now, parlak, ayirt=False, uyari=False):
    """Marşpiyel kesik çizgi, yüzgeçler dolu, hava girişi dolu; hepsi 4 sn'lik nefes. Kesik çizgiyi başka hiçbir durum çizmez.
    uyari: hava girişinde yavaşlama ya da pil uyarısı var, ona dokunulmaz."""
    c = _kat(KENDI[bool(ayirt)], nefes(now, 4.0, 0.6) * max(0.35, parlak))
    yeni = list(out)
    for n, (zone, _, _, t, _) in enumerate(px):
        if zone == "sill":
            yeni[n] = c if int(t * 7) % 2 == 0 else (0.0, 0.0, 0.0)
        elif zone == "fin" or zone == "intake" and not uyari:
            yeni[n] = c
    return yeni


def oyun(out, px, faz, parlak):
    """Oyuncu gezintisi: kendi() çizildikten sonra kesik çizgi ve ön bant, araç gittikçe akar. Bir akış 1,6 m yol sürer (en hızlıyken ≈ 4,5 sn):
    yanıp sönme değil. faz: gidilen yoldan, radyan; araç durunca ışık da durur."""
    yeni = list(out)
    for n, (zone, _, _, t, u) in enumerate(px):
        if zone == "sill":
            yeni[n] = _kat(out[n] if any(out[n]) else KENDI[False], 0.35 + 0.65 * (0.5 + 0.5 * math.cos(2 * math.pi * t - faz)))
        elif zone == "v":
            yeni[n] = _kat(BEYAZ, (0.15 + 0.6 * math.exp(-((u - 0.8 * math.sin(faz)) / 0.35) ** 2)) * max(0.35, parlak))
    return yeni


def pil_bandi(out, px, x, yuzde, parlak):
    """x: basıştan beri geçen süre. Stop bandı soldan sağa pil oranı kadar dolar; boş kısım belli olsun diye çok kısık kalır.
    Pil azsa dolu kısım saniyede bir kez soluklaşır."""
    k = _sinir((PIL_SN - x) / 0.4)
    dolu = _sinir(yuzde / 100) * (1 - (1 - _sinir(x / 0.6)) ** 3)
    ritim = nefes(x, 1.0, 0.35) if yuzde <= PIL_AZ and x > 0.6 else 1.0
    yeni = list(out)
    for n, (zone, _, _, _, u) in enumerate(px):
        if zone == "tail":
            hedef = _kat(KIRMIZI, (0.9 * ritim if (u + 1) / 2 <= dolu else 0.05) * parlak)
            yeni[n] = tuple(a + (b - a) * k for a, b in zip(out[n], hedef))
    return yeni


def park_deseni(out, px, now, mesafe):
    """Park ederken en yakın basamak yalnız kırmızı değil, saniyede iki kez de yanıp söner (renk seçilmese de "dur" demek)."""
    if mesafe is None or mesafe > 0.15 or (now * 2) % 1.0 < 0.5:
        return out
    return [_kat(c, 0.25) if q[0] == "hood" else c for c, q in zip(out, px)]


def sarj_cizgisi(out, px, now, yuzde, suruyor, renk, parlak):
    """Marşpiyel önden arkaya şarj oranı kadar dolar. Dolarken nefes alır, bitince sabit durur."""
    k = (nefes(now, 4.0, 0.45) if suruyor else 1.0) * parlak
    return [_kat(renk, 0.6 * k if q[3] <= yuzde / 100 else 0.03) if q[0] == "sill" else c for c, q in zip(out, px)]


def ruh(out, px, ad, x, parlak):
    """Kısa ifade. Yalnız ön banda ve kaputa yazar, sonda eski ışığa yumuşak döner."""
    sure = RUH[ad]
    k = _sinir(x / 0.12) * _sinir((sure - x) / 0.3)
    yeni = list(out)
    for n, (zone, _, i, t, u) in enumerate(px):
        if zone not in ("v", "hood"):
            continue
        if ad == "saskin":                                   # ön bant iki kez birden açılır, göz açar gibi
            e = (x % 0.5) / 0.5
            v = _sinir((0.15 + 1.1 * _sinir(e / 0.45) - abs(u)) * 6) if zone == "v" else 0.0
        elif ad == "yorgun":                                 # bant uçlardan ortaya yavaşça kapanır
            v = 0.5 * _sinir((1.05 - x / sure * 0.95 - abs(u)) * 5) if zone == "v" else 0.0
        else:                                                # mutlu: ışık bir kez soldan sağa, bir kez geri koşar
            yer = 1 - abs(2 * x / sure - 1)
            v = math.exp(-(((u + 1) / 2 - yer) / 0.16) ** 2) if zone == "v" else 0.7 * math.exp(-((((4 - i) + t) / 5 - yer) / 0.2) ** 2)
        yeni[n] = tuple(a + (b * v * parlak - a) * k for a, b in zip(out[n], BEYAZ))
    return yeni


def kamp(px, duzey, parlak):
    """Sıcak beyaz lamba: ön bant, kaput, solungaç ve marşpiyel. Arkada kısık kırmızı kalır ki karanlıkta aracın yönü belli olsun."""
    a, b = _kat(SICAK, duzey * parlak), _kat(KIRMIZI, 0.12 * parlak)
    return [a if q[0] in ("v", "hood", "gill", "sill") else b if q[0] == "tail" else (0.0, 0.0, 0.0) for q in px]
