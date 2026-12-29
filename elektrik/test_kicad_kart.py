"""XT60 kutupları: kılıfın üstündeki + işaretine en yakın pad artı hatta mı? Ters olursa pil ters bağlanır."""
import json, math, os, re, unittest
BU = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kicad')
import sys; sys.path.insert(0, BU)
import guc_devre as G


class Kutup(unittest.TestCase):
    def test_xt60(self):
        kl = json.load(open(os.path.join(BU, 'kilif.json')))
        for ref, k, arti, eksi in (('J_BAT', 'XT60PW-M', 'BAT_P', 'BAT_N'), ('J_ESC', 'XT60PW-F', 'ESC_P', 'ESC_N')):
            s = open(os.path.join(BU, 'guc.pretty', kl[k]['ad'] + '.kicad_mod')).read(); ag = {kl[k]['es'].get(b, b): n for b, n in G.P[ref]['bacak'].items()}
            pad = {q[0]: (q[1], q[2]) for q in kl[k]['pad'] if q[0]}; isaret = {t: tuple(map(float, xy.split()[:2])) for t, xy in re.findall(r'\(fp_text user "([+-])"\s*\(at ([-\d. ]+)\)', s)}
            self.assertEqual(set(isaret), {'+', '-'})
            for t, n in (('+', arti), ('-', eksi)):
                self.assertEqual(ag[min(pad, key=lambda p: math.dist(pad[p], isaret[t]))], n, '%s %s' % (ref, t))


class Kart(unittest.TestCase):
    def test_yerlesim(self):
        import yerlestir as T
        y = json.load(open(os.path.join(BU, 'yerles.json'))); self.assertEqual(y['kalan'], []); self.assertEqual(set(y['yer']), set(G.P)); self.assertEqual(T.denetle(y['yer']), [])

    def test_paralel_mosfetler_bir_arada(self):
        y = json.load(open(os.path.join(BU, 'yerles.json')))['yer']; q = [y['Q2' + h][:2] for h in 'ABCD']
        self.assertLess(max(math.dist(a, b) for a in q for b in q), 10)


class Yollar(unittest.TestCase):
    """Çizilen yollar (yollar.json). Boşluk kuralını KiCad'in kendi denetimi sınar; burada onun bakmadıkları var."""
    @classmethod
    def setUpClass(cls):
        cls.Y = json.load(open(os.path.join(BU, 'yollar.json'))); cls.boy = {}
        for n, l, a, b, c, d, g in cls.Y['yol']: cls.boy[n] = cls.boy.get(n, 0) + math.hypot(c - a, d - b)

    def test_hepsi_cizildi(self):
        self.assertEqual(self.Y['puan'], 0)                                # 0 = çakışma yok, ulaşılmayan bacak yok

    def test_anahtarlama_aglari_kisa(self):
        for n, en in (('U5_CB', 12), ('U5_RB', 8), ('U5_SW', 20), ('U5_FB', 25)):      # uzarsa gürültü yayar, geri beslemeyi bozar
            self.assertLess(self.boy[n], en, n)

    def test_guc_delikleri_esli(self):
        k = [q[1:] for q in self.Y['delik'] if q[0] == 'Q3_S' and q[2] > 50]              # 3 A tek 0,3 mm delikten geçmesin (elle.py unutulursa yakalar); y < 50'deki yalnız R140'ın
        self.assertGreaterEqual(len(k), 2); self.assertEqual([q for q in k if not any(r is not q and math.dist(r, q) < 1.6 for r in k)], [])
        k = [q[1:] for q in self.Y['delik'] if q[0] == 'V6S_IN' and q[2] > 25 and q[2] < 27 and q[1] < 20]              # direksiyon regülatörünün VIN1 ucu: 2,9 A iki deliğe bölünür
        self.assertEqual(len(k), 2); self.assertLess(math.dist(*k), 1)
        self.assertLessEqual(self.Y['tek'], 2)

    def test_kopru_teli_uclari(self):
        import bakir as B
        y = json.load(open(os.path.join(BU, 'yerles.json')))['yer']
        self.assertEqual([tuple(y[r][:2]) for r in ('W1', 'W2')], [B.TEL[1], B.TEL[2]]); self.assertEqual({G.P[r]['bacak']['1'] for r in ('W1', 'W2')}, {B.TEL[0]})

    def test_kopru_teli_guzergahi(self):
        import modele as M
        y = json.load(open(os.path.join(BU, 'yerles.json')))['yer']; E, boy, R, tepe, en = M.tel_olc(y)
        self.assertEqual([tuple(p[:2]) for p in (E[0], E[-1])], [tuple(y[r][:2]) for r in ('W2', 'W1')]); self.assertGreater(R, 8); self.assertLess(tepe, 12); self.assertGreater(en[0][0], .3, en[:3]); self.assertLess(boy, 60)

    def test_3d_model_guncel(self):
        import modele as M
        eski = open(os.path.join(BU, 'model.json')).read(); M.yaz(); yeni = open(os.path.join(BU, 'model.json')).read()
        if eski != yeni: open(os.path.join(BU, 'model.json'), 'w').write(eski)
        self.assertEqual(eski, yeni, 'yerleşim değişmiş: kicad/modele.py çalıştırıp 3D modeli yeniden üret')

    def test_delikler_binmiyor(self):
        import bakir as B
        D = [q[1:] for q in self.Y['delik']] + [q[1:] for q in B.DELIK]
        yakin = [(a, b) for i, a in enumerate(D) for b in D[i + 1:] if abs(a[0] - b[0]) < .55 and math.dist(a, b) < .549]
        self.assertEqual(yakin, [])

    def test_dar_aralikli_padler(self):
        kl = json.load(open(os.path.join(BU, 'kilif.json')))
        for k in {q['kilif'] for q in G.P.values()} & {'VSSOP-8', 'VSSOP-10', 'SOT-23-8', 'TSOT-23-8', 'TSSOP-16'}:
            p = [q for q in kl[k]['pad'] if q[0]]
            en = min(max(abs(a[1] - b[1]) - (a[3] + b[3]) / 2, abs(a[2] - b[2]) - (a[4] + b[4]) / 2) for i, a in enumerate(p) for b in p[i + 1:])
            self.assertGreaterEqual(round(en, 3), .195, k)                                # 2 oz dış bakır


class Isi(unittest.TestCase):
    def test_levha(self):
        """Isı çözücüsü: girdiği kadar ısı çıkar; tek delikli bakır levhada sonuç elle hesaba yakın."""
        import numpy as np, isi
        kutu = [(0, 0), (60, 0), (60, 99), (0, 99)]; D = {'X': dict(alan=[[k, kutu, []] for k in range(4)], yol=[], delik=[], pad=[['Q9', '1', [0], 20, 40, 40, 60, 0]])}
        eski = isi.SABIT['kutle']; isi.SABIT['kutle'] = {}
        try: K = isi.Kart(D, 3., {})
        finally: isi.SABIT['kutle'] = eski
        b = np.zeros(K.b); b[K.pad['Q9']] = 5 / K.pad['Q9'].sum(); g = np.zeros(K.b); g[0] = g[3] = 10e-6 * 9                      # 10 W/m²K, iki yüz
        T = K.cg(b, g, b * 0); self.assertAlmostEqual((g * T).sum(), 5, 2); self.assertAlmostEqual(T.mean(), 5 / (2 * 10 * .06 * .099), delta=1)


class Uretim(unittest.TestCase):
    def test_her_parca_listede(self):
        import uretim as U
        l = [r for b in U.bom() for r in b[3].split()]; dis = {r for r, q in G.P.items() if q['kilif'] in ('NetTie', 'TestPad')} | set(U.DIZILMEZ) | set(U.ELLE)
        self.assertEqual(sorted(l), sorted(set(G.P) - dis)); self.assertEqual(set(U.PARCA) - {q['deger'] for q in G.P.values()}, set())

    def test_paket_guncel(self):
        import csv
        c = os.path.join(BU, 'uretim'); y = json.load(open(os.path.join(BU, 'yerles.json')))['yer']
        with open(os.path.join(c, 'dizgi.csv')) as f: d = {q['Designator']: q for q in csv.DictReader(f)}
        for r, q in d.items():
            fark = math.dist((float(q['Mid X']) - 100, -float(q['Mid Y']) - 50), y[r][:2]); self.assertTrue(fark < .02 and (q['Layer'] == 'bottom') == bool(y[r][3]), r + ': kicad/uretim.py yeniden koşulmalı')
        self.assertGreater(os.path.getsize(os.path.join(c, 'guc-karti-gerber.zip')), 1e5)

    def test_sont_brakete_degmiyor(self):
        y = json.load(open(os.path.join(BU, 'yerles.json')))['yer']['RS1']
        self.assertLess(y[1] + 6.9 / 2, 21.7 - .4)                          # 3,2 mm sarkan gövde ile braket kolu (kart altında 2,4 mm) arası


if __name__ == '__main__':
    unittest.main()
