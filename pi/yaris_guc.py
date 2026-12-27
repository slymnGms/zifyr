# -*- coding: utf-8 -*-
"""Yarış güçlerinin araçta görünen ve duyulan yüzü (../yaris/kurallar.md § Güçler). Sürüşe hiç dokunmaz: tavanı yaris/sinir.py değiştirir.

Burası yalnız sınırlayıcının o an gerçekten uyguladığı etkiyi okur; ışık, ses ve telefon aynı anda aynı şeyi söyler.
  - ışık: yaris_isik.py, yalnız marşpiyel   - ses: başlarken bir kısa ses, "ses" ayarı ve STOP üsttedir   - ekran: telemetride yaris.guc"""
import logging
import time

log = logging.getLogger("zifyr")
SES = {"vuruldu": "guc_vuruldu", "it": "guc_it", "kalkan": "guc_kalkan"}
SES_ARA_S = 0.5                                              # art arda gelen etkiler üst üste çalmaz


def sinir_bul(pilot):
    """Bağlı ve süren yarışın sınırlayıcısı ya da None."""
    a = getattr(pilot, "yaris_ajan", None)
    s = getattr(a, "sinir", None)
    s = getattr(s, "sinir", s)                               # ajanın "sinir"i pi'de yaris_bag.Yaris'tir
    return s if a and a.bagli and s and s.acik and not s.bayat(time.monotonic()) else None


def etki(pilot):
    """(ad, kalan payı 0…1) ya da ("", 0): ışığın çizeceği tek etki. Vurulma, itkinin ve kalkanın önündedir."""
    s = sinir_bul(pilot)
    ad = s.isik if s else ""
    if not ad:
        return "", 0.0
    t = time.monotonic()
    l = [max(0.0, x[2] - t) / max(0.1, x[2] - x[1]) for k, x in list(s.guc.etki.items()) if k == ad or ad == "vuruldu" and k not in ("it", "kalkan")]
    return (ad, max(l)) if l else ("", 0.0)


class Haber:
    """Etki başlarken aracın sesini bir kez çalar. Sürüş döngüsünde koşar; hatası sürüşü durdurmaz."""

    def __init__(self, pilot, saat=time.monotonic):
        self.p, self.saat, self.nolar, self.t, self.bozuk = pilot, saat, set(), -9.0, False

    def adim(self):
        if self.bozuk:
            return
        try:
            s = sinir_bul(self.p)
            l = {x[0]: ad for ad, x in list(s.guc.etki.items())} if s else {}
            yeni = [ad for no, ad in l.items() if no not in self.nolar]
            self.nolar = set(l)
            if yeni and self.saat() - self.t >= SES_ARA_S:
                self.t = self.saat()
                self.cal(SES["vuruldu" if any(ad not in SES for ad in yeni) else yeni[0]])
        except Exception:
            self.bozuk = True
            log.exception("Yarış gücünün sesi hata verdi, kapatıldı")

    def cal(self, ad):
        q = getattr(self.p, "arac_sesi", None)
        if q and q.k and q.suruste() and self.p.sound.on:    # aracın sesi kapalıysa güç de sessizdir
            q.k.uyari.append(ad)


def tak(pilot):
    """Pilot'un her adımından sonra bakar: o adımda uygulanan etki. Gerçek araçta yaris_bag.py, denemede benzetim/arac.py çağırır."""
    h, asil = Haber(pilot), pilot.apply

    def apply():
        r = asil()
        h.adim()
        return r
    pilot.apply = apply
    return h
