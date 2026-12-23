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


if __name__ == '__main__':
    unittest.main()
