# -*- coding: utf-8 -*-
"""Kamp lambası: duran araç sıcak beyaz ışık verir (../isik-paketleri.md). Yalnız ışık; motora ve kilide dokunmaz.

Yaklaşan biri olunca (park sensörleri) yarım dakika parlaklaşır. Pil seçilen sınıra inince kapanır ki eve dönecek pil kalsın.
Kalan süre HESAPTIR: Pi ve kartların gücü ölçülmedi, 10 W sayılır; ışığınki LED akım tahmininden gelir."""

SINIRLAR, PAY = (10, 20, 30), 5                              # sınırın en az bu kadar üstünde açılır
SABIT_W, UBEC_VERIM, HUCRE_V = 10.0, 0.88, 3.7
YAKIN_M, KIPIRTI_M, PARLAK_S = 1.0, 0.08, 30.0
KISIK = 0.3                                                  # kimse yokken, seçilen parlaklığa oranı
VARSAYILAN = {"parlak": 0.6, "yaklas": True, "sinir": 20}


def denetle(d):
    d = d if isinstance(d, dict) else {}
    b = d.get("parlak")
    return {"parlak": min(1.0, max(0.1, float(b))) if isinstance(b, (int, float)) and not isinstance(b, bool) and b == b else VARSAYILAN["parlak"],
            "yaklas": d.get("yaklas", True) is True, "sinir": d.get("sinir") if d.get("sinir") in SINIRLAR else VARSAYILAN["sinir"]}


class Kamp:
    def __init__(self):
        self.acik, self.duzey, self.neden = False, 0.0, None      # neden: kendiliğinden neden kapandı
        self.parlak_t = -1e9                                 # en son ne zaman biri yaklaştı
        self._t, self._t0, self._taban = None, 0.0, {}

    def engel(self, p, c, duran_engeli):
        """Neden açılamaz (metin) ya da None."""
        b, s = p.battery, p.charge
        if duran_engeli:
            return duran_engeli
        if p.service:
            return "Önce bakım modunu kapat"
        if s and s["plugged"]:
            return "Şarj sürerken kamp lambası açılmaz, önce fişi çek"
        if b.pct is None:
            return "Pil ölçülmüyor, lamba kendini kapatamaz"
        if b.state != "ok" or b.pct < c["sinir"] + PAY:
            return f"Pil en az %{c['sinir'] + PAY} olmalı"
        return None

    def ac(self, now):
        self.acik, self.neden, self.parlak_t, self._t, self._t0, self._taban = True, None, now, now, now, {}

    def kapat(self, neden=None):
        self.acik, self.duzey, self.neden = False, 0.0, neden

    def _yaklasan(self, now, sonar):
        """Yakındaki uzaklık değişti mi? Duran duvar, çadır ya da sırt çantası lambayı açık tutmaz."""
        for q in sonar:
            d = q["d"] if q["st"] == "ok" else None
            if d is None or d > YAKIN_M + 0.5:
                self._taban.pop(q["id"], None)
                continue
            t = self._taban.setdefault(q["id"], d if d > YAKIN_M or now - self._t0 < 1.0 else YAKIN_M + 0.5)
            if d < YAKIN_M and abs(d - t) > KIPIRTI_M:
                self.parlak_t = now
                self._taban[q["id"]] = d

    def adim(self, now, p, c, yuruyor, uyari):
        if not self.acik:
            return
        dt, self._t = min(0.1, max(0.0, now - self._t)), now
        b, s = p.battery, p.charge
        neden = ("araç kullanılıyor" if yuruyor or p.source is not None and abs(p.inp["s"]) > 0.3 else "uyarı ışığı yandı" if uyari else
                 "şarj başladı" if s and s["plugged"] else "bakım modu açıldı" if p.service else
                 "pil ölçülmüyor" if b.pct is None else "pil azaldı" if b.pct <= c["sinir"] or b.state != "ok" else None)
        if neden:
            return self.kapat(neden)
        if c["yaklas"]:
            self._yaklasan(now, p.sonar.list())
        hedef = 1.0 if not c["yaklas"] or now - self.parlak_t < PARLAK_S else KISIK
        self.duzey += max(-dt / 2.0, min(dt / 0.6, hedef - self.duzey))      # 0,6 sn'de açılır, 2 sn'de kısılır

    @staticmethod
    def saat(p, c, amper):
        """Sınıra kadar yaklaşık kaç saat yanar."""
        if p.battery.pct is None:
            return None
        wh = p.cfg["battery_mah"] / 1000 * p.cfg["battery_cells"] * HUCRE_V * max(0.0, p.battery.pct - c["sinir"]) / 100
        return round(wh / (SABIT_W + amper * 5.0 / UBEC_VERIM), 1)
