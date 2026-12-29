"""KAMERA KARTI devresi: dört kamera, iki Pi hattı, 5 V hesabı; netlist ile aynı mı; denetim gerçekten hata yakalıyor mu.   python3 -B -m unittest test_kamera_devre"""
import copy, csv, json, os, sys, unittest
EL = os.path.dirname(os.path.abspath(__file__)); BU = os.path.join(EL, 'kamera'); sys.path[:0] = [EL, BU, os.path.join(EL, 'bolge')]
import denetim
import kamera_devre as D
from kamera_parca import PARCA


class Devre(unittest.TestCase):
    def test_temiz(self): self.assertEqual(D.denetle(), [])

    def test_dosyalar_guncel(self):
        n = json.load(open(os.path.join(BU, 'kamera_devre.net.json'), encoding='utf-8')); self.assertEqual(n['parca'], json.loads(json.dumps(D.P))); self.assertEqual(n['ag'], {k: ['%s-%s' % x for x in q] for k, q in D.KART.aglar().items()})
        with open(os.path.join(BU, 'kamera_devre.csv'), encoding='utf-8') as f: self.assertEqual(list(csv.reader(f))[1:], [[str(x) for x in q] for q in D.liste()])

    def test_netlist_ayni(self):
        """Netlist'teki kablo uçları karttaki fişlerle aynı; kamera tüketimi ve kart ölçüsü de."""
        YAPI = ["pi_seridi", "kamera_karti"]; n = denetim.surum(denetim.yukle(), yapi=YAPI); F = {f['ad']: f for f in n['fisler']}; es = {'K_PI': ('b', 'J_GUC'), 'K_ON': ('a', 'J_KAM'), 'K_ARKA': ('a', 'J_ARKA'), 'K_SAG': ('a', 'J_KAM'), 'K_SOL': ('a', 'J_KAM'), 'K_USB1': ('a', 'J_PI'), 'K_USB2': ('a', 'J_PI')}
        self.assertEqual({a for a, f in F.items() if 'KAMERA' in (f['a']['kart'], f['b']['kart'])}, set(es))
        cift = {1: 'D1', 2: 'D2', 3: 'D3', None: 'ON'}; hat = {'GND': 'GND', 'VBAT_PI': 'VBAT_PI', 'PI1_DP': 'ON_P', 'PI1_DN': 'ON_N', 'PI2_DP': 'UP_P', 'PI2_DN': 'UP_N', 'PI1_5V': 'PI1_5V', 'PI2_5V': 'PI2_5V'}
        for a, (_, port, _, _) in D.KAMERA.items(): hat.update({a + '_DP': cift[port] + '_P', a + '_DN': cift[port] + '_N', 'V5_' + a: 'V5_' + a})
        kart = {}                                                             # {soket: {göz: hat}}: ortak fişte üç ya da iki kablo aynı sokete yazar
        for k, (uc, ref) in es.items():
            o = F[k][uc].get('ortak'); self.assertEqual(o['soket'] if o else ref, ref, k)
            for p, g in zip(F[k][uc]['pimler'], o['goz'] if o else range(1, 6)): self.assertNotIn(g, kart.setdefault(ref, {}), k); kart[ref][g] = hat[p['hat']]
        for ref, q in kart.items(): self.assertEqual(q, {int(i): h for i, h in D.P[ref]['bacak'].items()}, ref)
        self.assertEqual(n['kartlar']['KAMERA']['olcu_mm'][:2], [D.EN, D.BOY]); d = denetim.denetle(denetim.yukle(), yapi=YAPI); self.assertAlmostEqual(d.talep('V5_KAM'), D.guc()['I'], 2); self.assertLessEqual(d.talep('VBAT_PI'), .8 * 5)      # F8 5 A

    def test_guc(self):
        """Dört kamera 0,5 A'den: düşürücü 3 A'in, bobin ve giriş sınırının altında; kamera ucunda en az 4,65 V."""
        q = D.guc(); self.assertLess(q['tepe'], 3.0); self.assertLess(max(q['giris_A'].values()), D.AKIM['VBAT_PI']); self.assertLess(q['vmax'], 5.5); self.assertGreater(q['kamera_V'](.4), 4.65)

    def test_isi(self):
        """45 °C'de, dört kamera USB sınırında (0,5 A) çekerken bile yonga 110 °C'nin altında; JEDEC direncinin 1,5 katıyla. Hesap; ölçülmedi."""
        self.assertLess(D.guc(.5)['yonga_C'][1], 110); self.assertLess(D.guc(.25)['yonga_C'][1], 85)

    def test_dusurucu(self):
        """AP64350 bacakları (DS41976): 1 BST, 2 VIN, 3 EN, 4 RT, 5 FB, 6 COMP, 7 GND, 8 SW, 9 alt pad. EN 12 V'a ya da toprağa bağlanmaz; gerilim 5,0–5,35 V: kameralara ve anahtarlara izinli en çok 5,5 V."""
        b = D.P['U2']['bacak']; self.assertEqual([b[str(i)] for i in range(1, 10)], ['BOOT', 'VBAT_PI', 'NC', 'RT', 'FB', 'COMP', 'GND', 'SW', 'GND']); q = D.guc(); self.assertGreater(q['vmin'], 5.0); self.assertLess(q['vmax'], 5.35)
        for ags, d in ((('RT', 'GND'), '200k 1% 0402'), (('V5_KAM', 'FB'), '118k 1% 0402'), (('FB', 'GND'), '21k5 1% 0402'), (('COMP', 'COMP_R'), '15k 1% 0402'), (('COMP_R', 'GND'), '3n3 0402'), (('BOOT', 'SW'), '100n 50V'), (('SW', 'V5_KAM'), '5.6uH')):
            self.assertEqual([p['deger'] for p in D.P.values() if len(p['bacak']) == 2 and set(p['bacak'].values()) == set(ags)], [d], ags)


class Bozuk(unittest.TestCase):
    def bak(self, f, kod):
        P = copy.deepcopy(D.P); f(P); h = D.denetle(P); self.assertTrue([x for x in h if kod in x], h)

    def test_kamera_hatti_ters(self):
        def f(P): j = P['J_KAM']['bacak']; j['8'], j['9'] = j['9'], j['8']
        self.bak(f, 'kamera fişi: SAG')
    def test_on_duz_gecmiyor(self):
        def f(P): j = P['J_PI']['bacak']; j['1'], j['2'] = j['2'], j['1']
        self.bak(f, 'düz geçmiyor')
    def test_ortak_fiste_kameralar_yer_degisti(self):
        def f(P):
            j = P['J_KAM']['bacak']
            for i in range(1, 6): j[str(i)], j[str(i + 10)] = j[str(i + 10)], j[str(i)]
        self.bak(f, 'kamera fişi: ON'); self.bak(f, 'kamera fişi: SOL')
    def test_pi_hatlari_karisti(self):
        def f(P): j = P['J_PI']['bacak']; j['1'], j['2'], j['5'], j['4'] = j['5'], j['4'], j['1'], j['2']
        self.bak(f, 'düz geçmiyor'); self.bak(f, 'Pi hattı')
    def test_yanlis_anahtar(self):
        def f(P): a, b = P['U4']['bacak'], P['U5']['bacak']; a['4'], b['4'] = b['4'], a['4']
        self.bak(f, 'yanlış porta')
    def test_pi_besliyor(self): self.bak(lambda P: P['U3']['bacak'].update({'1': 'PI2_5V'}), 'yük besliyor')
    def test_12v(self): self.bak(lambda P: P['R1']['bacak'].update({'1': 'VBAT_PI'}), '12 V başka hatta')
    def test_tvs_ters(self): self.bak(lambda P: P['D1'].update(bacak={'1': 'GND', '2': 'VBAT_PI'}), 'darbe emici')
    def test_port4(self): self.bak(lambda P: [P.pop(r) for r, q in list(P.items()) if set(q['bacak'].values()) == {'V33', 'DIS4'}], 'eksik: V33 – DIS4')


if __name__ == '__main__': unittest.main()
