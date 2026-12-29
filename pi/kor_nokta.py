# -*- coding: utf-8 -*-
"""Kör nokta (gercek-surus.md): sinyal verilen yanda bir şey varsa söyler. Yalnız bilgi: direksiyona, gaza ve frene dokunmaz.

Kaynak yan park sensörleri, varsa yan kameranın yaklaşan dediği. Sonucun None olması yanın boş olduğu demek DEĞİLDİR:
sensör ölçmüyor ya da göremiyor olabilir. Ekran da "boş" demez."""
VAR_M, YOK_M = 0.45, 0.55        # gövdeden: 1:8'de bir şerit genişliği (3,5 m / 8). İki eşik sınırda titretmez
KAL_S = 0.4                      # tek atlayan yankı işareti kapatıp açmasın
YAN = {-1: ("left", "sol"), 1: ("right", "sag")}


class KorNokta:
    def __init__(self):
        self.sondur()

    def sondur(self):
        self.yon, self.d, self._t = 0, None, -9e9

    def adim(self, now, yon, uzaklik, gelen=()):
        """yon: verilen sinyal (−1, 0, 1). uzaklik(grup): gövdeden m ya da None. gelen: ArkaGoz özetindeki nesneler. Dönüş: None ya da {yon, d}."""
        if yon != self.yon:
            self.sondur()
            self.yon = yon
        if not yon:
            return None
        grup, yan = YAN[yon]
        d = uzaklik(grup)
        yakin = d is not None and d <= (YOK_M if now - self._t < KAL_S else VAR_M)
        goren = any(q.get("yak") and (q.get("ayna") == yan or q.get("yer") == yan) for q in gelen)
        if yakin or goren:
            self._t, self.d = now, round(d, 2) if yakin else None
        return {"yon": yon, "d": self.d} if now - self._t < KAL_S else None
