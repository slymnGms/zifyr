# -*- coding: utf-8 -*-
"""Zifyr iç olay yolu: çarpma, devrilme gibi anlık olaylar tek yerden yayınlanır, isteyen modül (kara kutu, panel) dinler.

    from olaylar import OLAYLAR
    OLAYLAR.abone(fn)                      # fn(olay) her olayda, yayınlayanın iş parçacığında çağrılır: kısa sürsün
    OLAYLAR.yayinla("carpma", 0.7, yon="on")
    OLAYLAR.sonrakiler(sira)               # abone olmak istemeyen: numarası sira'dan büyük olaylar

Olay (sözlük; json'a olduğu gibi yazılır):
    sira    int    1'den başlar, hep artar
    ad      str    ADLAR'dan biri
    evre    str    "an" (anlık) | "basladi" | "bitti" (süren durumlar: aynı ad ile çift gelir)
    t       float  time.monotonic() (sn): öbür kayıtlarla hizalamak için
    saat    float  time.time() (sn): Pi'nin saati internetsiz yanlış olabilir, sıralama için t kullan
    siddet  float  0…1; anlamı ADLAR'da
    ek      dict   ada özgü ölçümler (birimi alan adında)

Bir abonenin hatası öbür aboneleri ve sürüş çevrimini durdurmaz."""
import collections
import logging
import threading
import time

log = logging.getLogger("zifyr")

# ad: (ekran metni, şiddetin anlamı)
ADLAR = {
    "carpma": ("Çarpma", "hız değişimi / 3 m/sn"),
    "devrilme": ("Devrilme", "eğim açısı / 180°"),
    "patinaj": ("Patinaj", "teker ile gövde hızı farkı / 3 m/sn"),
    "savrulma": ("Savrulma", "beklenmeyen dönüş / 300 °/sn"),
    "dik_yokus": ("Dik yokuş", "burun eğimi / 45°"),
    "yan_egim": ("Yan eğim", "yan yatma / 60°"),
    "kurcalama": ("Araç hareket ettirildi", "0,5: kısa · 1: teker döndü ya da belirgin eğildi"),
    "yokusta_kayma": ("Yokuşta kaydı", "burun eğimi / 45°"),
    "sinir_uyari": ("Sürüş sınırına yaklaştı", "uzaklık / yarıçap"),
    "sinir_asildi": ("Sürüş sınırı aşıldı", "1"),
}


class OlayYolu:
    def __init__(self, tut=200, clock=time.monotonic):
        self.clock, self._lock = clock, threading.Lock()
        self._son, self._aboneler, self._sira = collections.deque(maxlen=tut), [], 0

    def abone(self, fn):
        """Dönüş: aboneliği bitiren işlev."""
        with self._lock:
            self._aboneler = self._aboneler + [fn]

        def birak():
            with self._lock:
                self._aboneler = [f for f in self._aboneler if f is not fn]
        return birak

    def yayinla(self, ad, siddet, evre="an", t=None, **ek):
        if ad not in ADLAR:
            raise ValueError(f"bilinmeyen olay: {ad!r} (olaylar.py ADLAR)")
        with self._lock:
            self._sira += 1
            o = {"sira": self._sira, "ad": ad, "evre": evre, "t": self.clock() if t is None else t, "saat": time.time(),
                 "siddet": round(max(0.0, min(1.0, float(siddet))), 2), "ek": ek}
            self._son.append(o)
            aboneler = self._aboneler
        log.warning("olay: %s (%s, şiddet %.2f)", ADLAR[ad][0], evre, o["siddet"])
        for fn in aboneler:
            try:
                fn(o)
            except Exception:
                log.exception("olay dinleyicisi hata verdi (%s)", ad)
        return o

    def sonrakiler(self, sira=0):
        with self._lock:
            return [o for o in self._son if o["sira"] > sira]


OLAYLAR = OlayYolu()
