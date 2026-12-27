# -*- coding: utf-8 -*-
"""Hava hesabinin denetimi (saf Python): python3 -B tools/hava_test.py"""
import json
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import havalandirma_hesap as h

BELGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'havalandirma.md')


class Hava(unittest.TestCase):
    def setUp(self):
        self.o = h.hesap(h.model_alan())

    def test_enerji(self):
        """Fan noktasindaki akis ve pasif kayip butun isiyi tasir."""
        for s in h.SEN:
            top = sum(w[s] for _, _, w, _ in h.KAYNAK)
            self.assertAlmostEqual(top, self.o['senaryo'][s]['toplam_w'], delta=.06)
            self.assertAlmostEqual(sum(self.o['senaryo'][s]['bolge_w'].values()), top, delta=.25)
            q, _ = h.calisma(1, self.o['fan'][0]['qmax'], self.o['fan'][0]['pmax'], h.HIZ[s])
            dt = h.dt_sonuc(top, q, h.HIZ[s])
            ua = (h.u_kabuk(h.HIZ[s]) * h.A_KABUK + h.u_plaka(h.HIZ[s]) * h.A_PLAKA) * h.ORT
            self.assertAlmostEqual((h.RHO * h.CP * q / 3600 + ua) * dt, top, places=3)

    def test_fan_noktasi(self):
        """Calisma noktasi fan egrisinin ustunde; duragan aracta yolun direncine esit."""
        f = self.o['fan'][0]
        q, p = h.calisma(1, f['qmax'], f['pmax'], 0.0)
        self.assertAlmostEqual(p, f['pmax'] * (1 - q / f['qmax']), delta=.05)
        self.assertAlmostEqual(p, h.k_sistem() * (q / 3600) ** 2, delta=.3)

    def test_yeterli(self):
        """Secilen fan seyirde ve parkta gereken akisi verir, sert suruste cikis farki 16 C'yi gecmez."""
        for s in ('park_gosteri', 'seyir', 'sarj'):
            self.assertGreaterEqual(self.o['fan'][0]['nokta'][s]['q'], self.o['senaryo'][s]['q_gereken'], s)
        self.assertLessEqual(self.o['fan'][0]['nokta']['sert_surus']['dt'], 16)

    def test_bugunku_duzen(self):
        """Eski parcalar butcede yok; her kaynagin modelde adi var."""
        ad = ' '.join(k['ad'] for k in self.o['kaynak'])
        self.assertIsNone(re.search('UBEC|LiDAR|USB-C|ZONE_M', ad))
        for sen in h.SEN:
            for adlar, w, _ in h.yerel_isi(sen):
                self.assertTrue(adlar)
                self.assertGreaterEqual(w, 0)

    def test_perde_karari(self):
        """Kaput perdesi eklenmedi, cunku kartta kazanci 1 C'nin altinda. Yeni kosu bunu degistirirse karar yeniden bakilir."""
        for t in (h.BENZETIM, h.BENZETIM_INCE):
            self.assertLess(t['yok']['dT_kart'] - t['boy_en']['dT_kart'], 1.0)

    def test_belge(self):
        """havalandirma.md tablolari hesapla ayni."""
        b = open(BELGE, encoding='utf-8').read()
        if h.model_alan() is None:
            self.skipTest('out/ yok: alanlar modelden okunur')
        for satir in (h.md(self.o) + '\n' + h.md_benzetim()).splitlines():
            if satir.strip():
                self.assertIn(satir, b)


if __name__ == '__main__':
    unittest.main()
