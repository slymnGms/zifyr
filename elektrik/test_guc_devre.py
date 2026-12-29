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

    def test_sarj_algisi_sicakta_dusmez(self):
        """Araç açıkken D8 ters kutuplu: sızıntısı CHG_PRESENT_N'yi 1 MΩ'a karşı aşağı çeker. Hat Q8'in eşiğinin (en çok 1,5 V) altına inerse sürerken ESC kesilir. BAT54 85 °C'de birkaç µA, BAS116 150 °C'de en çok 80 nA."""
        P = G.P; self.assertEqual((P['D8']['deger'], P['D8']['bacak']['1'], P['D8']['bacak']['3']), ('BAS116', 'V33C_G', 'CHG_PRESENT_N'))
        r = [q['deger'] for q in P.values() if set(q['bacak'].values()) == {'V33A', 'CHG_PRESENT_N'}]; self.assertEqual(r, ['1M'])
        self.assertGreater((3.3 - 1e6 * 80e-9) * 10 / 11, 2.5)                              # ANA KART'ın 10 MΩ'u ile
        self.assertFalse([k for k, q in P.items() if 'CHG_PRESENT_N' in q['bacak'].values() and q['deger'] == 'BAT54'])

    def test_var_algisi_bos_pilde(self):
        """ESC_VAR, CHG_VAR: pil 9 V'a düşse de TCA9534 "1" görür (0,7 × 3,3 V); dolu pilde 5,5 V'u geçmez."""
        for n in ('ESC_VAR', 'CHG_VAR'):
            alt = [q['deger'] for q in G.P.values() if set(q['bacak'].values()) == {n, 'GND'} and q['kilif'] == '0603']; self.assertEqual(alt, ['39k'])
        self.assertGreater(9.0 * 39 / 139 * .986, .7 * 3.3); self.assertLess(12.6 * 39 / 139, 5.5)

    def test_servo_akim_olcumu(self):
        """RS2 yalnız J_STEER yolunda; U11 0x40'ta (U1 0x41): ikisi aynı adreste olursa pil ölçümü de susar. 2,4 A'de RS2 en çok 0,1 W, ölçü sınırının (81,92 mV) altında."""
        P = G.P; self.assertEqual(P['RS2']['bacak'], {'1': 'V6_S', '2': 'V6_SRV'}); self.assertEqual(P['RS2']['deger'], '10m 1% 0805'); self.assertEqual(P['J_STEER']['bacak']['2'], 'V6_SRV')
        u, v = P['U11']['bacak'], P['U1']['bacak']; self.assertEqual((u['1'], u['2'], v['1']), ('GND', 'GND', 'GND')); self.assertNotEqual(v['2'], 'GND'); self.assertEqual((u['4'], u['5'], u['6']), (v['4'], v['5'], v['6']))
        self.assertEqual((u['10'], u['9'], u['7']), ('V6_S', 'V6_SRV', 'GND')); self.assertLess(2.4 * .01, .08192); self.assertLess(2.4 ** 2 * .01, .1)


if __name__ == '__main__':
    unittest.main()
