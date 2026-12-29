# -*- coding: utf-8 -*-
"""Otomatik dörtlü: çarpma, devrilme ya da sürerken bağlantı kopması olunca dört köşe amber yanıp söner.

Kendiliğinden sönmez: sürücü ekrandan "Söndür" der, STOP kilidini açar ya da aracı kapatır. Sürücü de yakabilir ("elle"):
elle yakılan düğmesiyle söner, STOP kilidini açmak onu söndürmez; düğme kendiliğinden yananı söndürmez. Yalnız ışık; motora dokunmaz.
Işık önceliği zifyr.py LightShow'un "acil" yoludur (urg): fren, geri vites ve kilit ışığı ortada kalır, köşeler dörtlünün."""
SURERKEN_S = 3.0                 # son hareketten bu kadar sonra kopan bağlantı "sürerken" sayılır
KOPMA = ("kopt", "kapandı", "gelmiyor", "gelmedi", "kesildi")
AMBER = (1.0, 0.38, 0.0)


class Dortlu:
    def __init__(self):
        self.neden = {}                                  # {"carpma" | "devrilme" | "baglanti" | "elle": an}
        self._kaynak, self._hareket, self._kilit = None, -9e9, False

    def olay(self, o):
        if o["ad"] == "carpma" or (o["ad"] == "devrilme" and o["evre"] == "basladi"):
            self.neden.setdefault(o["ad"], o["t"])

    def adim(self, now, p, h):
        if abs(p.v) > 0.1 or abs(p.out_t) > 0.02:
            self._hareket = now
        r = getattr(p, "birakan", None)                  # misafir süresi doldu, takip bitti gibi bilerek bırakmalar kopma değildir
        koptu = r is None or any(k in r for k in KOPMA)
        if self._kaynak and p.source is None and koptu and not p.locked and now - self._hareket < SURERKEN_S:
            self.neden.setdefault("baglanti", now)
        self._kaynak = p.source
        if p.power.dark:                                 # Kapat: sürücünün açık kararı
            self.neden.clear()
        elif self._kilit and not p.locked:               # kilidi açmak da onaydır (yalnız oyun koluyla sürerken ekran yok)
            e = self.neden.pop("elle", None)
            self.onay(h)
            if e is not None:
                self.neden["elle"] = e
        self._kilit = p.locked

    def elle(self, now, acik=None):
        """Sürücünün düğmesi. acik None: çevir. Yalnız kendi yaktığını söndürür."""
        acik = "elle" not in self.neden if acik is None else acik
        if acik:
            self.neden.setdefault("elle", now)
        else:
            self.neden.pop("elle", None)
        return acik

    def onay(self, h):
        """Dönüş: sönmediyse neden. h None: hareket algılama durmuş, koşulu denetlenemez."""
        if set(self.neden) == {"elle"}:                      # onaylanacak olay yok
            self.neden.clear()
            return None
        if h is not None and h.m["devrilme"].on:
            return "Araç hâlâ devrik, önce düzelt"
        if h is not None and h.kesik:
            return "Önce gazı bırak"
        self.neden.clear()
        return None


def yanik(now):
    return (now * 1.5) % 1.0 < 0.5                       # dakikada 90


def kosede(zone, i, t, u, v_pah, stop_pah):
    """Sinyalin yandığı pahlar: V bandının dış uçları ve stop bandının köşeleri."""
    return zone == "v" and t > v_pah or zone == "tail" and (i == 2 or i == 1 and abs(u) >= stop_pah)
