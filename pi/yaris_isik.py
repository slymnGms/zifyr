# -*- coding: utf-8 -*-
"""Yarış bayrağının araçtaki ışığı (../yaris/bayraklar.md). Yalnız marşpiyele yazar: ön bant, kaput ve stop bandındaki fren, sinyal,
dörtlü ve geri ışığı olduğu gibi kalır. Her bayrağın rengi kadar biçimi de ayrıdır:

  sarı     dolu, saniyede bir kez yavaşça soluklaşır     kırmızı  dolu, sabit
  mavi     yalnız ortadaki üçte bir, sabit               damalı   beyaz kareler yavaşça geriye akar

Bayrak yokken süren yarış gücü çizilir (yaris_guc.py); hiçbiri çakmaz, hiçbiri dolu bant değildir, bayrakla karışmaz:

  vuruldu  arkadan öne doğru kısalan kırmızı çizgi: boyu kalan süredir      it  öne akan beyaz ışık
  kalkan   iki uçta sabit beyaz, ortası karanlık

Mavi ve kırmızı hiç çakmaz, marşpiyelde hiçbir karede birlikte yanmaz: polis ışığına benzemesin. Aynı anda tek bayrak çizilir; bayrak
değişirken marşpiyel önce kararır. Bayrak durdurma ışığı değildir: STOP, arıza ve dörtlüde çizilmez."""
import math

import yaris_guc

RENK = {"sari": (1.0, 0.5, 0.0), "kirmizi": (1.0, 0.03, 0.01), "mavi": (0.0, 0.12, 1.0), "damali": (1.0, 0.9, 0.8)}
GUC_RENK = {"vuruldu": (1.0, 0.03, 0.01), "it": (1.0, 0.95, 0.88), "kalkan": (0.85, 0.92, 1.0)}
KARART_S, GEC_S = 0.25, 0.35                                 # iki bayrak arasında karanlık, sonra yumuşak açılış


class YarisIsik:
    def __init__(self):
        self.ad, self.t, self.kalan = "", -9.0, 0.0

    def sec(self, ad, now, guc="", kalan=0.0):
        ad, self.kalan = ad if ad in RENK else guc if guc in GUC_RENK else "", kalan
        if ad != self.ad:
            self.ad, self.t = ad, now

    def ciz(self, out, px, now, parlak):
        if not self.ad:
            return out
        x = now - self.t - KARART_S
        k = max(0.0, min(1.0, (x + (KARART_S if self.ad in GUC_RENK else 0.0)) / GEC_S)) * max(0.35, parlak)
        if self.ad == "sari":
            k *= 0.4 + 0.6 * (0.5 + 0.5 * math.cos(now * math.tau))
        yeni = list(out)
        for n, (zone, _, _, t, _) in enumerate(px):
            if zone != "sill":
                continue
            v = k
            if self.ad == "mavi":
                v = k if 1 / 3 <= t <= 2 / 3 else 0.0
            elif self.ad == "damali":
                v = k * (0.5 + 0.5 * max(-1.0, min(1.0, 3 * math.sin((t * 4 - now * 0.5) * math.tau))))
            elif self.ad == "vuruldu":                       # t: 0 ön, 1 arka
                v = k * max(0.0, min(1.0, (t - 1 + self.kalan) * 12 + 0.5))
            elif self.ad == "it":
                v = k * (0.12 + 0.88 * max(0.0, math.cos((t + now * 1.2) * math.tau)) ** 3)
            elif self.ad == "kalkan":
                v = k if t <= 0.2 or t >= 0.8 else 0.0
            yeni[n] = tuple(c * v for c in (RENK.get(self.ad) or GUC_RENK[self.ad]))
        return yeni


def bayrak(pilot):
    """Bağlı ve süren yarışta aracın bayrağı, yoksa ""."""
    s = yaris_guc.sinir_bul(pilot)
    return s.bayrak if s else ""


def isik(m, yeni, show, p, now):
    """isik_merkez.isik'in çağırdığı tek kapı."""
    f = m.yaris_isik
    if m.uyari_var() or p.get("dortlu") or p["locked"]:
        f.sec("", now)
    else:
        f.sec(bayrak(m.p), now, *yaris_guc.etki(m.p))
    return f.ciz(yeni, show.px, now, show.user["bright"])
