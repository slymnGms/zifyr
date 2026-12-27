"""GÜÇ KARTI bacak listesi: netlist.json ile tutuyor mu, denetim gerçekten hata yakalıyor mu."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kicad'))
import guc_devre as G


class Devre(unittest.TestCase):
    def test_temiz(self):
        self.assertEqual(G.denetle(), [])

    def test_yanlis_fis_bacagi_yakalanir(self):
        b = G.P['X0']['bacak']; eski = b['5']; b['5'] = 'SCL'
        try:
            self.assertTrue(any('X0-5' in h for h in G.denetle()))
        finally:
            b['5'] = eski

    def test_dusuk_gerilim_kesmesi(self):
        """U3 EN bölücüsü pili yazılımsız korur (LM74800: düşen eşik 1,091–1,159 V, yükselen 1,195–1,267 V)."""
        r = [float(q['deger'].split('k')[0]) for n in ('V_ON', 'GND') for ref, q in G.P.items() if ref[0] == 'R' and set(q['bacak'].values()) == {n, 'U3_EN'}]
        self.assertEqual(len(r), 2); k = 1 + r[0] / r[1]
        self.assertGreater(1.091 * k * .98, 6.9); self.assertLess(1.159 * k * 1.02, 8.0); self.assertLess(1.267 * k * 1.02, 9.0)      # açılış, en boş pilde (9,9 V) kesin olmalı


if __name__ == '__main__':
    unittest.main()
