"""PI ŞERİDİ devresi: Pi sözleşmesi, hat gerilimleri, güç ve ısı; denetim gerçekten hata yakalıyor mu.   python3 -B -m unittest test_serit_devre"""
import copy, csv, json, os, sys, unittest
EL = os.path.dirname(os.path.abspath(__file__)); BU = os.path.join(EL, 'serit'); sys.path[:0] = [BU, os.path.join(EL, 'bolge'), os.path.join(EL, 'beyin')]
import serit_devre as D
import beyin_devre
from serit_parca import PARCA


class Devre(unittest.TestCase):
    def test_temiz(self): self.assertEqual(D.denetle(), [])

    def test_sozlesme_kit_kartiyla_ayni(self): self.assertEqual(D.PI, beyin_devre.PI)

    def test_dosyalar_guncel(self):
        n = json.load(open(os.path.join(BU, 'serit_devre.net.json'), encoding='utf-8')); self.assertEqual(n['parca'], json.loads(json.dumps(D.P))); self.assertEqual(n['ag'], {k: ['%s-%s' % x for x in q] for k, q in D.KART.aglar().items()})
        with open(os.path.join(BU, 'serit_devre.csv'), encoding='utf-8') as f: L = list(csv.reader(f))[1:]
        self.assertEqual(L, [[str(x) for x in q] for q in D.liste()])

    def test_kaynaklar(self):
        for v, (no, _, usd, kay) in PARCA.items():
            if usd: self.assertTrue(no and any(q in kay for q in ('http', 'DigiKey', '(T)')), v)

    def test_hat(self):
        """Düşük seviyeler ESP32 eşiğinin (0,25 × 3,3 V) altında; enerjisiz yana ve 12 V kısa devrede akım küçük; RC bitin çok altında."""
        q = D.hat(); self.assertLess(q['rx_dusuk'], .75 * q['esik']); self.assertLess(q['en_dusuk'], .5 * q['esik']); self.assertLess(q['geri_mA'], 3.3); self.assertLess(q['kisa12_mA'], 10); self.assertLess(3 * q['rc_ns'], q['bit_ns'] / 2)

    def test_guc(self):
        """5 A'de pin başına 2,5 A; en kötü hâlde Pi'nin 4,63 V uyarı eşiğinin üstünde; K_BEYIN ve F8 5 A'in altında; bobin doymaz."""
        A = json.load(open(os.path.join(BU, 'kicad', 'serit_akim.json'))); mV = lambda ag, u: max(q['mV'].get(u, 0) for q in A if q['ag'] == ag); kart = mV('V5_BUCK', 'Q1') + mV('V5_PI', 'J_PI') + mV('GND', 'J_PI'); self.assertLess(kart, 10)
        q = D.guc(5., kart_mV=kart); self.assertAlmostEqual(q['pin_A'], 2.5); self.assertGreater(q['V_min'], 4.75); self.assertLess(q['V_nom'], 5.25); self.assertLess(q['dusum_mV'], 150); self.assertLess(q['giris_A'][9.9], .6 * 5); self.assertLess(q['tepe'], .5 * 15.2)

    def test_isi(self):
        """5 A sürekli, 45 °C hava: yonga en kötü ısı direnciyle bile 125 °C'nin altında (hesap; ölçülmedi)."""
        q = D.guc(5.); self.assertLess(max(q['yonga_C']), 125); self.assertLess(q['kayip_W'] + q['fet_W'], 2.8)


class Bozuk(unittest.TestCase):
    def bak(self, f, kod):
        P = copy.deepcopy(D.P); f(P); h = D.denetle(P); self.assertTrue([x for x in h if kod in x], h)

    def test_uart_ters(self):
        def f(P): j = P['J_PI']['bacak']; j['8'], j['10'] = j['10'], j['8']
        self.bak(f, 'Pi pini 8')
    def test_kimlik_pini(self): self.bak(lambda P: P['J_PI']['bacak'].update({'27': 'GND'}), 'Pi pini 27')
    def test_pi_33(self): self.bak(lambda P: P['J_PI']['bacak'].update({'1': 'V5_PI'}), 'Pi pini 1')
    def test_diyot_atlanmis(self): self.bak(lambda P: P['CE1']['bacak'].update({'2': 'V5_BUCK'}), 'ideal diyot atlanmış')
    def test_diyot_ters(self):
        def f(P): b = P['Q1']['bacak']; P['Q1']['bacak'] = {i: {'V5_BUCK': 'V5_PI', 'V5_PI': 'V5_BUCK'}.get(n, n) for i, n in b.items()}
        self.bak(f, 'ideal diyot ters')
    def test_tvs_ters(self): self.bak(lambda P: P['D2'].update(bacak={'1': 'GND', '2': 'V5_PI'}), 'darbe emici')
    def test_kapi_direnci(self): self.bak(lambda P: [P.pop(r) for r, q in list(P.items()) if q['deger'] == '100k' and 'PI_RST' in q['bacak'].values()], 'direnç eksik: PI_RST')
    def test_seri_direnc(self): self.bak(lambda P: [q.update(deger='0') for q in P.values() if set(q['bacak'].values()) == {'PI_TX', 'KB_TX'}], 'seri direnç')
    def test_kablo_sirasi(self): self.bak(lambda P: P['K_BEYIN']['bacak'].update({'1': 'GND', '4': 'VBAT_PI'}), 'K_BEYIN')


if __name__ == '__main__': unittest.main()
