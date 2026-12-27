# -*- coding: utf-8 -*-
"""Sürüş dersleri: yumuşak fren, slalom, geri park (../egitim.md). Aracı sen sürersin; burası yalnız ölçer, gaza ve direksiyona dokunmaz.

Ders adım adım ilerler, sonunda ölçülen değerleri ve sınırlarını gösterir. Sınırlar tahmindir: gerçek araçta denenince ayarlanır.
Pilot'a bağımlı değildir: adim() ölçüm sözlüğü alır (v, yol, yon, arka, asistan)."""
import math

SURE_SN = 180
FREN_HIZ, FREN_SERT = 0.8, 1.5           # m/sn, m/sn²
SLALOM_DONUS, SLALOM_ACI, SLALOM_YON = 4, 12, 30      # dönüş sayısı, bir dönüş sayılması için derece, bitişte başlangıç yönünden sapma
PARK_CM, PARK_MANEVRA, PARK_ACI = (30, 50), 3, 10

DERS = {
    "fren": {"ad": "Yumuşak fren", "ne": "Hızlan, sonra durana dek yavaş yavaş frenle.", "hazirlik": "Önü en az 6 metre açık, düz bir yer seç.",
             "adimlar": ["Hızlan: 3 km/sa’i geç", "Yavaşça frenle ve dur"]},
    "slalom": {"ad": "Slalom", "ne": "Dört koninin arasından bir sağdan bir soldan geç.", "hazirlik": "Dört koniyi ya da şişeyi düz bir sıraya, 2 metre arayla koy. Koniye değip değmediğini araç ölçmez, sen bak.",
               "adimlar": ["Kalk", "Bir sağa bir sola, dört kez dön", "Düzel ve dur"]},
    "park": {"ad": "Geri park", "ne": "Duvara geri geri yanaş, 30–50 cm kala kendin dur.", "hazirlik": "Aracın arkasını düz bir duvara çevir, 1,5 metre uzaktan başla.",
             "adimlar": ["Geri git", "Duvara 30–50 cm kala dur", "İki saniye bekle"]},
}


class Ders:
    def __init__(self, ad):
        if ad not in DERS:
            raise KeyError(ad)
        self.ad, self.adim_no, self.sonuc = ad, 0, None
        self.t0 = self.o0 = None
        self.asistan = False                                 # duruşu asistan mı yaptı
        self._hiz = []                                       # (t, hız): son 0,3 sn
        self._akis = getattr(self, "_" + ad)()
        next(self._akis)

    def adim(self, o, t):
        """Dönüş: ders sürüyor mu."""
        if self.sonuc:
            return False
        if self.t0 is None:
            self.t0, self.o0 = t, o
        self.t = t
        if any(o.get(k) is None for k in ("v", "yol", "yon")):
            return self._bitir(False, [], "Hız ya da dönüş ölçülemiyor, ders durdu")
        if t - self.t0 > SURE_SN:
            return self._bitir(False, [], "Üç dakika doldu. Yeniden başlat.")
        self._hiz = [x for x in self._hiz if t - x[0] <= 0.3] + [(t, abs(o["v"]))]
        try:
            self._akis.send(o)
        except StopIteration:
            pass
        return self.sonuc is None

    def _bitir(self, gecti, olculen, neden=None):
        """olculen: [(ad, değer, birim, sınır metni, tamam mı)]"""
        self.sonuc = {"gecti": bool(gecti), "neden": neden, "olculen": [dict(zip(("ad", "deger", "birim", "sinir", "tamam"), x)) for x in olculen]}
        return False

    def _yavaslama(self):
        a, b = self._hiz[0], self._hiz[-1]
        return (a[1] - b[1]) / (b[0] - a[0]) if b[0] - a[0] > 0.2 else 0.0

    # ---- dersler ----
    def _fren(self):
        o = yield
        while abs(o["v"]) < FREN_HIZ:
            o = yield
        self.adim_no, tepe, sert, asistan = 1, abs(o["v"]), 0.0, False
        bas = o["yol"]
        while abs(o["v"]) > 0.05:
            v = abs(o["v"])
            if v >= tepe * 0.95:                             # hâlâ hızlanıyor ya da sabit: fren burada başlar
                tepe, bas, sert, asistan = max(v, tepe), o["yol"], 0.0, False
            sert, asistan = max(sert, self._yavaslama()), asistan or o.get("asistan") in ("brake", "stop")
            o = yield
        self.adim_no = 2
        yumusak = sert <= FREN_SERT
        self._bitir(yumusak and not asistan, [("En sert yavaşlama", round(sert, 1), "m/sn²", f"en çok {FREN_SERT}".replace(".", ","), yumusak),
                                              ("Duruş mesafesi", round(100 * abs(o["yol"] - bas)), "cm", None, None), ("Frene başlama hızı", round(tepe * 3.6, 1), "km/sa", None, None)],
                    "Aracı asistan durdurdu. Daha erken frenle." if asistan else None if yumusak else "Fren sertti. Gazı daha erken bırak, frene az bas.")

    def _slalom(self):
        o = yield
        while abs(o["v"]) < 0.15:
            o = yield
        self.adim_no, bas_t, bas_yol, yon0 = 1, self.t, o["yol"], o["yon"]
        n, yon, uc, dur_t = 0, 0, o["yon"], None              # sayılan dönüş, şimdiki yön, bu yöndeki en uç açı
        while True:
            a = o["yon"]
            if yon == 0 and abs(a - uc) >= SLALOM_ACI:
                yon, n, uc = (1 if a > uc else -1), 1, a
            elif yon and (a - uc) * yon > 0:
                uc = a
            elif yon and (uc - a) * yon >= SLALOM_ACI:
                yon, n, uc = -yon, n + 1, a
            if n >= SLALOM_DONUS:
                self.adim_no = 2
            dur_t = (dur_t or self.t) if abs(o["v"]) < 0.05 else None
            if dur_t and self.t - dur_t > 1.0:
                break
            o = yield
        self.adim_no = 3 if n >= SLALOM_DONUS else 1
        sn, yol = max(0.1, dur_t - bas_t), abs(o["yol"] - bas_yol)
        sapma = round(abs(math.remainder(o["yon"] - yon0, 360)))
        s1, s2 = n >= SLALOM_DONUS, sapma <= SLALOM_YON
        self._bitir(s1 and s2, [("Dönüş", n, "", f"en az {SLALOM_DONUS}", s1), ("Bitişte yön farkı", sapma, "°", f"en çok {SLALOM_YON}", s2), ("Süre", round(sn, 1), "sn", None, None),
                                ("Ortalama hız", round(3.6 * yol / sn, 1), "km/sa", None, None)],
                    None if s1 and s2 else "Araya girmeden durdun: dört dönüşü durmadan yap." if not s1 else "Son koniden sonra aracı başladığın yöne düzelt.")

    def _park(self):
        o = yield
        yon0, n, yon, asistan, dur_t = o["yon"], 0, 0, False, None
        while True:
            y = 0 if abs(o["v"]) < 0.08 else 1 if o["v"] > 0 else -1
            if y and y != yon:
                yon, n = y, n + 1
            if yon < 0:
                self.adim_no = max(self.adim_no, 1)
                if y:
                    asistan = o.get("asistan") in ("brake", "stop")      # son geri hareketin sonu
            if yon and y == 0 and o.get("arka") is not None and o["arka"] <= 0.8:
                dur_t = dur_t or self.t
                self.adim_no = 2
                if self.t - dur_t >= 2.0:
                    break
            else:
                dur_t = None
            o = yield
        self.adim_no = 3
        cm, aci = round(100 * o["arka"]), round(abs(o["yon"] - yon0))
        s = [PARK_CM[0] <= cm <= PARK_CM[1], n <= PARK_MANEVRA, aci <= PARK_ACI]
        self._bitir(all(s) and not asistan, [("Duvara kalan", cm, "cm", f"{PARK_CM[0]}–{PARK_CM[1]}", s[0]), ("Manevra", n, "", f"en çok {PARK_MANEVRA}", s[1]),
                                             ("Yön farkı", aci, "°", f"en çok {PARK_ACI}", s[2])],
                    "Aracı asistan durdurdu. Daha yavaş yanaş, kendin dur." if asistan else None if all(s) else
                    "Fazla yaklaştın." if cm < PARK_CM[0] else "Uzakta durdun." if cm > PARK_CM[1] else "Daha az ileri geri yap." if not s[1] else "Aracı duvara dik tut.")

    def ozet(self):
        return {"ders": self.ad, "adim": self.adim_no, "sonuc": self.sonuc}


def liste(sonuclar):
    return [{"id": k, **d, "son": sonuclar.get(k)} for k, d in DERS.items()]
