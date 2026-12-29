"""ESC gücünün bağımsız kesilmesi, acil durdurma fişi X10, karttan çıkan 3,3 V dalları ve şarj algısı: hesap sınırları (kesme_hesap.py) ve ilk açılışta ölçülen pedler."""
import json, os, re, sys, unittest
BU = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, BU)
import kesme_hesap as K
A, G = K.A, K.G


def ag(M, n): return {'%s-%s' % q for q in M.aglar()[n]}


class Kesme(unittest.TestCase):
    def test_algilayici(self):
        """Darbe varken Q17 bütün köşelerde açık; darbe kesilince ≤ 0,3 sn'de, hat takılı kalırsa ≤ 1 sn'de kapalı. Tek kayıp darbe (40 ms) kesmez."""
        a = K.algila(); self.assertGreater(a['kapi_enaz'], K.Q17_ACIK + .3); self.assertLess(a['kapi_encok'], 20)
        self.assertGreater(a['kesme_enaz'], .040); self.assertLess(a['kesme_encok'], .3); self.assertLess(a['takili_encok'], 1.)

    def test_q6_yalniz_darbe_varken(self):
        """Q6'nın kapısını indiren tek yol Q8 ve Q17'nin serisidir: biri kısa devre olsa öteki keser."""
        P = G.P; self.assertEqual(P['Q8']['bacak'], {'1': 'CHG_PRESENT_N', '2': 'Q8_S', '3': 'Q8_D'}); self.assertEqual(P['Q17']['bacak'], {'1': 'PULS_OK', '2': 'GND', '3': 'Q8_S'})
        self.assertEqual(ag(G, 'Q8_S'), {'Q8-2', 'Q17-3'}); self.assertEqual(P['D9']['bacak'], {'1': 'GND', '2': 'PULS_OK', '3': 'PULS_B'}); self.assertEqual(P['D9']['deger'], 'BAV99')
        self.assertEqual({r.split('-')[0] for r in ag(G, 'PULS_OK')}, {'D9', 'C159', 'R184', 'Q17', 'TP21'})      # 1 MΩ'luk düğüme başka şey bağlanmaz

    def test_dugme(self):
        """Schmitt eşiği her köşede aşılır, kontaklardan düğmenin istediği en az 1 mA geçer, 3,3 V teli kısa devrede hattı çökertmez. İki kontak ayrı ağlardadır."""
        d = K.dugme(); self.assertGreater(d['estop_ok'], 2.2 + .25); self.assertGreater(min(d['nc_a_mA'], d['nc_b_mA']), 1.); self.assertLess(d['kisa_mA'], 20)
        self.assertEqual(A.P['X10']['bacak'], {'1': 'ESC_PWM_HAM', '2': 'ESC_PWM', '3': 'V3_ESTOP', '4': 'ESTOP_OK', '5': 'GND'}); self.assertNotIn('U3-6', ag(A, 'ESC_PWM'))
        self.assertEqual(A.P['Q6']['bacak'], {'1': 'KILIT', '2': 'DRV_IO', '3': 'IZIN_2'})
        with open(os.path.join(BU, '..', 'pi', 'bolge', 'pinler.h'), encoding='utf-8') as f: p = int(re.search(r'#define PIN_ESTOP (\d+)', f.read()).group(1))
        with open(os.path.join(BU, 'netlist.json'), encoding='utf-8') as f: self.assertEqual(json.load(f)['esp_pin']['ESTOP'], p)

    def test_disari_cikan_3v3(self):
        """Karttan çıkan hiçbir tel V3_ANA'ya doğrudan bağlı değil: ezilen kablo aracı kapatmaz."""
        for M, L in ((G, {'K_MOTOR-1': 'V3_MOT'}), (A, {'K_GPS-1': 'V3_GPS', 'X6-5': 'V3_X6', 'X10-3': 'V3_ESTOP'})):
            for b, n in L.items(): r, i = b.rsplit('-', 1); self.assertEqual(M.P[r]['bacak'][i], n); self.assertNotIn('V3_ANA', n)
            for n in L.values():
                if n != 'V3_ESTOP': u = [r for r, q in M.P.items() if q['deger'] == 'TPS22945DCKR' and q['bacak']['1'] == n]; self.assertEqual(len(u), 1); self.assertEqual(M.P[u[0]]['bacak'], {'1': n, '2': 'GND', '3': 'NC', '4': 'V3_ANA', '5': 'V3_ANA'})
            disari = {'%s-%s' % (r, i) for r, q in M.P.items() if r[0] in 'JKX' and r not in ('X0', 'K1', 'JP1') for i, n in q['bacak'].items() if n == 'V3_ANA'}; self.assertEqual(disari, set())

    def test_sarj_algisi(self):
        """Araç açıkken porttaki 470 kΩ kir ESC'yi kesmez; gerçek fiş (birkaç kΩ'a kadar temas) yine kesin algılanır; araç kapalıyken ek akım yoktur (D11 ters)."""
        c = K.algi(); self.assertGreater(c['kir_470k'], K.Q17_ACIK + .4); self.assertLess(c['sinir_kir'], 200e3); self.assertGreater(c['sinir_fis'], 3e3); self.assertLess(c['ek_akim_uA'], 100)
        self.assertEqual(G.P['D11']['deger'], 'BAS116'); self.assertEqual((G.P['D11']['bacak']['1'], G.P['D11']['bacak']['3']), ('SERT_A', 'CHG_PRESENT_N'))
        self.assertEqual(ag(A, 'CHG_ALGI'), {'Q2-1', 'Q3-1', 'R174-2'})

    def test_ilk_acilis_pedleri(self):
        """guc-karti-sema.md § 7: "Ped" sütunundaki her ağın kartta pedi vardır; kapı pedleri 1 kΩ ardındadır (uç kayarsa kapı kısa devre olmaz)."""
        ped = {next(iter(q['bacak'].values())): r for r, q in G.P.items() if q['kilif'] == 'TestPad'}
        for n in ('KILL_N', 'V6_S', 'CHG_PRESENT_N', 'U4_EN', 'PULS_OK'): self.assertIn(n, ped)
        for n in ('Q1B_G', 'Q2_G', 'Q3AB_G', 'Q3C_G'): self.assertIn(n + 'T', ped); self.assertNotIn(n, ped); self.assertEqual(K.deger(G, 'R', n, n + 'T'), 1e3)
        with open(os.path.join(BU, 'guc-karti-sema.md'), encoding='utf-8') as f: b = f.read().split('## 7. İlk açılış planı')[1].split('\n## ')[0]
        s = [q.split('|') for q in b.split('\n') if q.startswith('| ')]; i = [q.strip() for q in s[0]].index('Ped'); yaz = set(re.findall(r'TP\d+', ' '.join(q[i] for q in s[1:])))
        self.assertGreaterEqual(yaz, {ped[n] for n in ped if n in ('KILL_N', 'V6_S', 'CHG_PRESENT_N', 'U4_EN', 'PULS_OK') or n.endswith('_GT')}); self.assertLessEqual(yaz, set(ped.values()))

    def test_kir_ve_bos_yer(self):
        self.assertEqual([q['deger'] for r, q in G.P.items() if r[0] == 'C' and set(q['bacak'].values()) == {'U3_EN', 'GND'}], ['DNP'])
        for M, L in ((G, (('SDA', 'SDA_M'), ('SCL', 'SCL_M'))), (A, (('SDA', 'SDA_X'), ('SCL', 'SCL_X')))):
            for a, b in L: self.assertEqual(K.deger(M, 'R', a, b), 100)


if __name__ == '__main__':
    unittest.main()
