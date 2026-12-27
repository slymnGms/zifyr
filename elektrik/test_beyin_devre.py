"""BEYİN KARTI devresi: sözleşme, güvenli durumlar, güç; denetim gerçekten hata yakalıyor mu.   python3 -B -m unittest test_beyin_devre"""
import copy, csv, json, os, sys, unittest
EL = os.path.dirname(os.path.abspath(__file__)); BU = os.path.join(EL, 'beyin'); sys.path[:0] = [BU, os.path.join(EL, 'bolge')]
import beyin_devre as D
from bolge_devre import ESP_GPIO
from beyin_parca import PARCA


class Devre(unittest.TestCase):
    def test_temiz(self): self.assertEqual(D.denetle(), [])

    def test_durumlar(self):
        """ESP32 sıfırlanırken, yazılım takılınca, Pi kapalıyken ve 3,3 V yokken gaz ve yön çıkışı 0 V."""
        self.assertEqual(D.durumlar()[0], []); self.assertGreaterEqual(len(D.DURUM), 9)

    def test_dosyalar_guncel(self):
        n = json.load(open(os.path.join(BU, 'beyin_devre.net.json'), encoding='utf-8')); self.assertEqual(n['parca'], json.loads(json.dumps(D.P))); self.assertEqual(n['ag'], {k: ['%s-%s' % x for x in q] for k, q in D.KART.aglar().items()})
        with open(os.path.join(BU, 'beyin_devre.csv'), encoding='utf-8') as f: L = list(csv.reader(f))[1:]
        self.assertEqual(L, [[str(x) for x in q] for q in D.liste()])

    def test_kaynaklar(self):
        """Fiyatı yazılan her parçanın üretici numarası ve kaynağı var; genel parçada fiyat (T)."""
        for v, (no, _, usd, kay) in PARCA.items():
            if usd: self.assertTrue(no and any(q in kay for q in ('http', 'DigiKey', '(T)')), v)

    def test_guc(self):
        """5 A'de pin başına 2,5 A; en kötü hâlde Pi'nin 4,63 V uyarı eşiğinin üstünde; sigorta 2S'in boş hâlinde yetiyor."""
        A = json.load(open(os.path.join(BU, 'kicad', 'beyin_akim.json'))); mV = lambda ag, u: max(q['mV'].get(u, 0) for q in A if q['ag'] == ag)
        q = D.guc(5., kart_mV=mV('V5_BUCK', 'Q2') + mV('V5_PI', 'J_PI') + mV('GND', 'J_PI')); self.assertAlmostEqual(q['pin_A'], 2.5); self.assertGreater(q['V_min'], 4.68); self.assertLess(q['dusum_mV'], 150); self.assertLess(q['pil_A'][6.6], 5)
        self.assertLessEqual(mV('V5_BUCK', 'Q2') + mV('V5_PI', 'J_PI') + mV('GND', 'J_PI'), 20)

    def test_sozlesme(self):
        j, e = D.P['J_PI']['bacak'], D.P['U4']['bacak']; self.assertEqual((j['8'], j['10'], j['16'], j['18']), ('PI_TX', 'PI_RX', 'PI_RST', 'PI_BOOT')); self.assertEqual({j['27'], j['28'], j['1'], j['17']}, {'NC'})
        self.assertEqual((e[str(ESP_GPIO[44])] if 44 in ESP_GPIO else e['40'], e[str(ESP_GPIO[43])] if 43 in ESP_GPIO else e['39']), ('RXD0', 'TXD0'))


class Bozuk(unittest.TestCase):
    def bak(self, f, kod):
        P = copy.deepcopy(D.P); f(P); h = D.denetle(P); self.assertTrue([x for x in h if kod in x], h)

    def test_uart_ters(self):
        def f(P): j = P['J_PI']['bacak']; j['8'], j['10'] = j['10'], j['8']
        self.bak(f, 'Pi pini 8')
    def test_kimlik_pini(self): self.bak(lambda P: P['J_PI']['bacak'].update({'27': 'SDA'}), 'Pi pini 27')
    def test_pi_33(self): self.bak(lambda P: P['J_PI']['bacak'].update({'1': 'V3'}), 'Pi pini 1')
    def test_servo_karta(self): self.bak(lambda P: P['JP1']['bacak'].update({'2': 'V5_PI'}), 'BEC')
    def test_gpio46(self): self.bak(lambda P: P['U4']['bacak'].update({str(ESP_GPIO[46]): 'EN'}), 'GPIO 46')
    def test_dugme(self): self.bak(lambda P: P.pop('K_RST'), 'düğme eksik')
    def test_izin_direnci(self):
        def f(P): [P.pop(r) for r, q in list(P.items()) if q['deger'] == '10k' and 'DRV_IO' in q['bacak'].values()]
        self.bak(f, 'direnç eksik: DRV_IO')
    def test_kapi_direnci(self):
        def f(P): [P.pop(r) for r, q in list(P.items()) if q['deger'] == '100k' and 'PI_RST' in q['bacak'].values()]
        self.bak(f, 'direnç eksik: PI_RST')

    def test_yazilim_pini(self): p = D.yazilim(); p['ESC'] = 5; self.assertTrue(any('pinler.h: ESC' in x for x in D.denetle(pin=p)))


if __name__ == '__main__': unittest.main()
