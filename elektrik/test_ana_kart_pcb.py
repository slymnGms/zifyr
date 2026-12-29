"""ANA KART PCB (ana/kicad/ana.kicad_pcb): dosyanın kendisi okunur; KiCad gerekmez.   python3 -B -W ignore -m unittest test_ana_kart_pcb"""
import hashlib, json, math, os, re, sys, unittest
import numpy as np
EL = os.path.dirname(os.path.abspath(__file__)); BU = os.path.join(EL, 'ana', 'kicad'); sys.path[:0] = [BU, os.path.join(EL, 'ana')]
import ana_devre as G
import ana_yerlestir as T
import ana_yer as Y
KAT = {'F.Cu': 0, 'In1.Cu': 1, 'In2.Cu': 2, 'B.Cu': 3}; oku = lambda *p: json.load(open(os.path.join(*p)))


def agac(s):
    """KiCad dosyası → iç içe liste."""
    k = [[]]
    for t in re.finditer(r'"((?:[^"\\]|\\.)*)"|([()])|([^\s()"]+)', s):
        if t[2] == '(': k.append([])
        elif t[2]: q = k.pop(); k[-1].append(q)
        else: k[-1].append(t[1] if t[1] is not None else t[3])
    return k[0][0]


bul = lambda a, ad: [q for q in a if isinstance(q, list) and q and q[0] == ad]
bir = lambda a, ad: next(iter(bul(a, ad)), [ad, None])
nokta = lambda a, ad: (float(bir(a, ad)[1]) - 100, float(bir(a, ad)[2]) - 50)


def parca_parca(p, q, r, s):
    """Doğru parçaları arası en kısa uzaklık (p-q ile r-s dizileri, n × 2)."""
    def uc(a, b, c): d = c - b; t = np.clip(((a - b) * d).sum(1) / np.maximum((d * d).sum(1), 1e-12), 0, 1)[:, None]; return np.hypot(*(a - b - t * d).T)
    en = np.minimum.reduce([uc(p, r, s), uc(q, r, s), uc(r, p, q), uc(s, p, q)]); c = lambda a, b, k: (b[:, 0] - a[:, 0]) * (k[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (k[:, 0] - a[:, 0])
    en[(c(p, q, r) * c(p, q, s) < 0) & (c(r, s, p) * c(r, s, q) < 0)] = 0; return en


class AnaKartPcb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ham = open(os.path.join(BU, 'ana.kicad_pcb'), 'rb').read(); b = agac(cls.ham.decode()); cls.b = b; cls.P, cls.F = {}, {}
        for f in bul(b, 'footprint'):
            ref = next(q[2] for q in bul(f, 'property') if q[1] == 'Reference'); x, y = nokta(f, 'at'); a = math.radians(float(bir(f, 'at')[3]) if len(bir(f, 'at')) > 3 else 0); cls.F[ref] = (x, y, bir(f, 'layer')[1]); L = cls.P[ref] = []
            for p in bul(f, 'pad'):
                u, v = map(float, bir(p, 'at')[1:3]); L.append((p[1], bir(p, 'net')[-1] or '', x + u * math.cos(a) + v * math.sin(a), y - u * math.sin(a) + v * math.cos(a), max(map(float, bir(p, 'size')[1:3])), float(bir(p, 'drill')[1] or 0) if bir(p, 'drill')[1] != 'oval' else float(bir(p, 'drill')[2])))
        cls.iz = [(bir(s, 'net')[-1], KAT[bir(s, 'layer')[1]], *nokta(s, 'start'), *nokta(s, 'end'), float(bir(s, 'width')[1])) for s in bul(b, 'segment')]; cls.delik = [(bir(v, 'net')[-1], *nokta(v, 'at'), float(bir(v, 'size')[1]), float(bir(v, 'drill')[1])) for v in bul(b, 'via')]

    def test_netlist_ayni(self):
        """Karttaki her bacak ana_devre.net.json ile aynı ağda; ne eksik ne fazla."""
        N = oku(EL, 'ana', 'ana_devre.net.json'); bek = {}
        for ag, L in N.items():
            for q in L: r, no = q.split('-', 1); bek.setdefault(r, {})[no] = ag
        kartta = set(G.P) - {'K_USB'}; self.assertEqual({r for r in self.P if not re.match(r'(H|PIM|ITICI)\d$', r)}, kartta); self.assertGreater(len(kartta), 140); say = 0
        for r in kartta:
            es = T.kilif(r)['es']; b = {es.get(no, no): ag for no, ag in bek.get(r, {}).items() if ag != 'NC'}; self.assertEqual({p[0]: p[1] for p in self.P[r] if p[1]}, b, r); say += len(b)
            for no in b: self.assertEqual(len({p[1] for p in self.P[r] if p[0] == no}), 1, (r, no))
        self.assertEqual(say, sum(len([1 for ag in q.values() if ag != 'NC']) for r, q in bek.items() if r in kartta))

    def test_yerler_modelden(self):
        """Dış hat, vidalar, delikler ve fişler 3D modelle aynı yerde. Model, çizim öncesi yerden (MODEL) yalnız SAPMA'daki üç fişte ayrılır, başkası sapamaz."""
        V = oku(EL, '..', 'blender', 'v3', 'doku', 'kartlar.json')['ana_kart']; self.assertEqual((V['W'], V['H']), (T.EN, T.BOY)); ad = {'ANA_USB': 'U1', 'ANA_KGPS': 'K_GPS', 'ANA_KPI': 'K_PI'}
        self.assertEqual(sorted((u, v) for u, v, _ in V['delik']), sorted(Y.VIDA)); yon = {-1: 'on', 1: 'arka'}
        self.assertEqual({ad.get(k, k[4:]) for k in V['soket']} | {'X0'}, set(T.MODEL) | {'KBEYIN', 'X10'})          # Pi şeridinin ve acil durdurmanın fişi sonradan eklendi: yerleri aşağıda ve test_pi_seridi_fisi'nde
        kb = V['soket'].pop('ANA_KBEYIN'); self.assertEqual((round(kb['p'][0], 2), kb['p'][1], yon[kb['a'][1]]), (20.6, T.BOY, 'arka'))
        x10 = V['soket'].pop('ANA_X10'); q = [q for q in self.P['X10'] if q[0]]; self.assertEqual([round(v, 3) for v in x10['a']], [0, 0, 1]); self.assertLess(math.dist(x10['p'][:2], [(min(z) + max(z)) / 2 for z in ([w[2] for w in q], [120 - w[3] for w in q])]), 2)      # dik fiş: gövdenin ortası, bacakların ortasından en çok 2 mm
        for k, q in V['soket'].items():
            r = ad.get(k, k[4:]); m = T.MODEL[r]; d = T.SAPMA.get(r, (0, 0)); self.assertEqual((round(q['p'][0], 2), round(q['p'][1], 2), yon[q['a'][1]]), (round(m[0] + d[0], 2), round(m[1] + d[1], 2), m[2]), k)
        self.assertEqual(set(T.SAPMA), {'X7', 'K_PI', 'U1'}); self.assertEqual({r: q[:2] for r, q in T.SAPMA.items()}, {'X7': (0, 4.8), 'K_PI': (6.2, 0), 'U1': (0, -3.6)})
        e = [(nokta(s, 'start'), nokta(s, 'end')) for s in bul(self.b, 'gr_line') if bir(s, 'layer')[1] == 'Edge.Cuts']; self.assertEqual(sorted({p for s in e for p in s}), [(0, 0), (0, 120), (90, 0), (90, 120)])
        self.assertEqual(sorted((round(x, 2), round(120 - y, 2)) for r, (x, y, _) in self.F.items() if re.match(r'H\d$', r)), sorted(Y.VIDA)); self.assertEqual([round(q, 2) for q in self.F['PIM1'][:2]], [22, 31.8]); self.assertEqual(sorted(round(self.F['ITICI%d' % i][0], 2) for i in (1, 2)), [44, 76.6])
        for r in T.MODEL:
            if r == 'X0': continue
            p = [q for q in self.P[r] if q[0]]; x = (min(q[2] for q in p) + max(q[2] for q in p)) / 2; self.assertAlmostEqual(x, T.MODEL[r][0] + T.SAPMA.get(r, (0, 0))[0], delta=.03, msg=r)

    def test_pi_seridi_fisi(self):
        """K_BEYIN arka kenarda, K_PI ile X5'in arasında, bacakları birbirine değmez; iki 12 V fişi de aynı ağda. VBAT boğazına başka ağın yolu ve deliği girmez."""
        import ana_bakir as B
        orta = lambda r: sum(q[2] for q in self.P[r] if q[0]) / sum(1 for q in self.P[r] if q[0])
        self.assertTrue(orta('K_PI') < orta('K_BEYIN') < orta('X5')); self.assertAlmostEqual(orta('K_BEYIN'), 20.6, delta=.03)
        self.assertTrue(all(q[3] < 15 for q in self.P['K_BEYIN'])); self.assertEqual({q[1] for q in self.P['K_BEYIN'] if q[0] == '1'}, {'VBAT_PI'})
        Y_ = oku(BU, 'yollar.json'); ic = lambda x, y, k: k[0] <= x <= k[2] and k[1] <= y <= k[3]; bozuk = lambda Y_: [q for k in B.IC2_BOS for q in [d for d in Y_['delik'] if d[0] != 'VBAT' and ic(d[1], d[2], k)] + [t for t in Y_['yol'] if t[1] == 2 and t[0] != 'VBAT' and (ic(t[2], t[3], k) or ic(t[4], t[5], k))]]
        self.assertEqual(bozuk(Y_), []); self.assertEqual(len(bozuk(dict(yol=[], delik=[['SDA', 49, 55]]))), 1)

    def test_izin_zinciri_ust_katta(self):
        """Sürüş iznini taşıyan OE_N, KALP_Q, KILL_IO ve PWR_KILL_N yalnız üst katta ve deliksiz (kart dosyasından)."""
        for ag in ('OE_N', 'KALP_Q', 'KILL_IO', 'PWR_KILL_N'):
            no = lambda q: bir(q, 'net')[-1] == ag or str(bir(q, 'net')[1]) in {n[1] for n in bul(self.b, 'net') if len(n) > 2 and n[2] == ag}
            iz = [bir(q, 'layer')[1] for q in bul(self.b, 'segment') if no(q)]; self.assertEqual(set(iz), {'F.Cu'}, ag); self.assertEqual([q for q in bul(self.b, 'via') if no(q)], [], ag)

    def test_x0_guc_kartinin_karsisinda(self):
        """X0'ın n. bacağı GÜÇ KARTI'nın n. bacağının tam üstünde ve aynı ağda."""
        g = oku(EL, 'kicad', 'yerles.json')['yer']['X0']; k = next(q for ad, q in oku(EL, 'kicad', 'kilif.json').items() if ad.startswith('MiniFit') and '24' in ad)['pad']; D = oku(EL, 'kicad', 'guc_devre.net.json'); ag = {}
        for n, L in D.items():
            for q in L:
                r, no = q.split('-', 1)
                if r == 'X0': ag[no] = n
        ana = {p[0]: p for p in self.P['X0'] if p[0]}; self.assertEqual(len(ana), 24); self.assertEqual(self.F['X0'][2], 'B.Cu')
        self.assertEqual({no: p[1] for no, p in ana.items()}, {no: G.P['X0']['bacak'][no] if G.P['X0']['bacak'][no] != 'NC' else '' for no in ana})
        for no in ana:
            if ag.get(no, 'NC') != 'NC' and G.P['X0']['bacak'][no] != 'NC' : self.assertTrue(ana[no][1] == ag[no] or (ana[no][1], ag[no]) in X0_AD, (no, ana[no][1], ag[no]))
        for no, px, py, *_ in k:                                                   # GÜÇ KARTI ekseni (90° dönük) → ANA KART: x + 32, 149 − y (iki kartın modeldeki yeri)
            if no: self.assertEqual(g[2:], [90, 0]); self.assertAlmostEqual(ana[no][2], g[0] + py + 32, 2, no); self.assertAlmostEqual(120 - ana[no][3], 149 - (g[1] - px), 2, no)

    def test_yerlesim_temiz(self):
        y = oku(BU, 'yerles.json'); self.assertEqual(T.denetle(y['yer']), [])
        for r, (x, z, a, alt) in y['yer'].items(): self.assertAlmostEqual(self.F[r][0], x, 2, r); self.assertAlmostEqual(self.F[r][1], z, 2, r); self.assertEqual(self.F[r][2], 'B.Cu' if alt else 'F.Cu', r)
        self.assertEqual([r for r, q in y['yer'].items() if q[3]], ['X0'])

    def test_fis_alti_bos(self):
        """İçerideki yatık fişin gövdesi, takma yolu, lastik ucu ve düz kablosu altında kalan parça alçak; ölçüler 3D modelin fişleriyle aynı."""
        import ast
        a = ast.parse(open(os.path.join(EL, '..', 'blender', 'v3', 'src', 'demet.py')).read()); F = eval(compile(ast.Expression(next(q.value for q in a.body if isinstance(q, ast.Assign) and getattr(q.targets[0], 'id', '') == 'FIS')), 'FIS', 'eval'), {'_xh': lambda n: {}})
        for k, ad in {'NanoFit-RA-7': 'nf7', 'NanoFit-RA-8': 'nf8', 'NanoFit-RA-5': 'nf5', 'GH-4': 'gh4', 'VH-2': 'vh2'}.items():
            f = F[ad]; en, boy, yol, eks, alt, _ = T.FIS_OLCU[k]
            for x, y in ((en, f['kes'][0]), (boy, f['L']), (yol, f['ins']), (eks, f['sok'][2] / 2), (alt, f['sok'][2] / 2 - f['kes'][1] / 2)): self.assertAlmostEqual(x, y * 10, delta=.051, msg=k)
        ic_ = {r for r, (u, v, yon) in T.MODEL.items() if r not in ('U1', 'X0') and 0 < v + T.SAPMA.get(r, (0, 0))[1] < T.BOY}; L = T.fis_alti(); self.assertEqual({q[0] for q in L}, ic_); self.assertEqual(ic_, {'X5', 'X6', 'X7', 'K_GPS'})      # K_PI'nin ağzı kart kenarında
        y = oku(BU, 'yerles.json')['yer']; ac = {}
        for r in y:                                                                # yer, kart dosyasından; T.denetle'den bağımsız, ızgarasız
            if r == 'X0': continue
            X, Z, _ = self.F[r]
            for x0, y0, x1, y1 in T.geo(r, y[r][2], 0)[2]:
                for fis, ne, (u0, v0, u1, v1), h in L:
                    if r != fis and X + x0 < u1 - .01 and u0 < X + x1 - .01 and 120 - Z - y1 < v1 - .01 and v0 < 120 - Z - y0 - .01 and T.yuk(r) > max(h, 0): ac[r, fis, ne] = (T.yuk(r), h)
        self.assertEqual(ac, {}); eski = {**{r: tuple(q) for r, q in y.items()}, 'F_X3L': (42.6, 105.4, 0, 0)}; self.assertTrue(any('F_X3L' in h for h in T.denetle(eski)))      # kural eski yeri yakalıyor

    def test_gercekci_model_guncel(self):
        """Gerçekçi 3D kartın verisi (doku/ana.json) bu kart dosyasından; eskirse blender/v3/src/gercek/kicad_cikar.py yeniden koşulmalı."""
        D = {p['ref']: p for p in oku(EL, '..', 'blender', 'v3', 'doku', 'ana.json')['parca']}; self.assertGreater(len(D), 120)
        for r, p in D.items():
            if p['tur'] in ('POL', 'GY521', 'BICAK'): continue                         # modül ve yuva: gövde ortası, bacak ortası değil
            x, y = zip(*[q[2:4] for q in self.P[r] if q[0]]); self.assertLess(math.dist((p['x'], 120 - p['y']), ((min(x) + max(x)) / 2, (min(y) + max(y)) / 2)), .05, r)

    def test_yasak_bolgeler(self):
        """Antende, söküm kolu ayaklarında, delik ve vida başlarında yol, geçiş deliği, bacak ya da doldurulmuş bakır yok."""
        A = lambda q: (q[0], 120 - q[3], q[2], 120 - q[1]); D = [(*T.DELIK_8, 4)] + [(*p, 2.8) for p in T.DELIK_56]
        def ic(k, x0, y0, x1, y1, r):                                              # yuvarlak uçlu yolun dikdörtgene gerçek uzaklığı
            if max(x0, x1) + r < k[0] or min(x0, x1) - r > k[2] or max(y0, y1) + r < k[1] or min(y0, y1) - r > k[3]: return False
            n = max(2, int(math.hypot(x1 - x0, y1 - y0) / .05)); return any(math.hypot(max(k[0] - x, x - k[2], 0), max(k[1] - y, y - k[3], 0)) < r - .001 for i in range(n + 1) for x, y in [(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n)])
        for k in map(A, (T.ANTEN, *T.AYAK)):
            self.assertEqual([q for q in self.iz if ic(k, *q[2:6], q[6] / 2)], []); self.assertEqual([q for q in self.delik if ic(k, q[1], q[2], q[1], q[2], q[3] / 2)], []); self.assertEqual([(r, p[0]) for r, L in self.P.items() for p in L if p[0] and ic(k, p[2], p[3], p[2], p[3], .01)], [])
        u = lambda q, x, y: float(parca_parca(np.array([[q[2], q[3]]]), np.array([[q[4], q[5]]]), np.array([[x, y]]), np.array([[x, y]]))[0]) - q[6] / 2
        for x, y, r in D: self.assertGreaterEqual(min(u(q, x, y) for q in self.iz), r + .249)
        for x, y in T.VIDA: self.assertGreaterEqual(min(u(q, x, y) for q in self.iz if q[1] in (0, 3)), 3.0)          # vida başı Ø 5,5, pulsuz
        an = A(T.ANTEN); ay = [A(q) for q in T.AYAK]
        for z in bul(self.b, 'zone'):
            for f in bul(z, 'filled_polygon'):
                kat = KAT[bir(f, 'layer')[1]]; p = np.array([[float(q[1]) - 100, float(q[2]) - 50] for q in bir(f, 'pts')[1:] if q[0] == 'xy'])
                for k in [an] + (ay if kat == 0 else []):
                    X, Y_ = np.meshgrid(np.linspace(k[0] + .05, k[2] - .05, 25), np.linspace(k[1] + .05, k[3] - .05, 15)); X, Y_ = X.ravel()[:, None], Y_.ravel()[:, None]; q = np.roll(p, -1, 0); e = p[:, 1] != q[:, 1]; (x0, y0), (x1, y1) = p[e].T, q[e].T
                    icte = (((y0 > Y_) != (y1 > Y_)) & (X < (x1 - x0) * (Y_ - y0) / (y1 - y0) + x0)).sum(1) % 2
                    self.assertFalse(icte.any(), (bir(z, 'net_name')[1], kat, k))

    def test_en_ve_aralik(self):
        """En ince yol 0,2, delik 0,6 / 0,3, iki ayrı ağın yolu ve deliği arasında en az 0,2 mm: KiCad'den bağımsız hesap."""
        self.assertGreaterEqual(min(q[6] for q in self.iz), .2); self.assertEqual({q[3:] for q in self.delik}, {(.6, .3)}); n = {a: i for i, a in enumerate(sorted(G.aglar()))}
        for k in range(4):
            q = [(n[s[0]], *s[2:]) for s in self.iz if s[1] == k] + [(n[v[0]], v[1], v[2], v[1], v[2], v[3]) for v in self.delik]; q = np.array(q); lo = np.minimum(q[:, 1:3], q[:, 3:5]) - q[:, 5:] / 2 - .1; hi = np.maximum(q[:, 1:3], q[:, 3:5]) + q[:, 5:] / 2 + .1
            i, j = np.nonzero(np.triu((q[:, None, 0] != q[None, :, 0]) & (lo[:, None] < hi[None]).all(2) & (lo[None] < hi[:, None]).all(2), 1))
            if len(i): self.assertGreaterEqual((parca_parca(q[i, 1:3], q[i, 3:5], q[j, 1:3], q[j, 3:5]) - (q[i, 5] + q[j, 5]) / 2).min(), .1995, 'kat %d' % k)

    def test_ic1_kesintisiz_toprak(self):
        self.assertEqual([q for q in self.iz if q[1] == 1], [])                    # CAN çifti ve düşürücülerin altındaki GND'yi hiçbir yol kesmez
        self.assertEqual({bir(z, 'net')[-1] if bir(z, 'net')[-1] in G.aglar() else bir(z, 'net_name')[1] for z in bul(self.b, 'zone') if bir(z, 'layer')[1] == 'In1.Cu' and bul(z, 'filled_polygon')}, {'GND'})

    def test_can_cifti(self):
        """Çift yan yana 0,4 mm eksen aralığında; X1 → X2 geçer, alıcıya giden dal ≤ 20 mm; hatta 120 Ω yok."""
        from ana_bakir import ELLE
        h, l = (sum(math.dist(a, b) for a, b in zip(ELLE[n][0][1], ELLE[n][0][1][1:])) for n in ('CANH', 'CANL')); self.assertLess(abs(h - l), 10); self.assertFalse(G.takili('R104'))
        for n in ('CANH', 'CANL'):
            self.assertLess(sum(math.dist(q[2:4], q[4:6]) for q in self.iz if q[0] == n) - (h if n == 'CANH' else l), 40); g = ELLE[n][0][1]; u4 = next(p for p in self.P['U4'] if p[1] == n)
            en = min(float(parca_parca(np.array([a]), np.array([b]), np.array([u4[2:4]]), np.array([u4[2:4]]))[0]) for a, b in zip(g, g[1:])); self.assertLess(en * 1.5, 20, n)

    def test_akim_yollari(self):
        """akim.json (gerçek bakırdan çözüm): her güç ağında düşüm ≤ 60 mV, delik başına ≤ 2 A, dış katta ≤ 3,5 (VBAT 4), iç katta ≤ 5,5 A/mm."""
        A = oku(BU, 'akim.json'); self.assertEqual({q['ag'] for q in A} | {'VPARK_M', 'VBAT_FAN', 'FAN_DRN'}, set(G.AKIM))
        for q in A: self.assertLess(max(q['mV'].values()), 60, q['ag']); self.assertLess(q['delik'][0], 2, q['ag']); self.assertLess(q['dis'][0], {'VBAT': 4}.get(q['ag'], 3.5), q['ag']); self.assertLess(q['ic'][0], 5.5, q['ag'])

    def test_denetim_guncel(self):
        """drc.json bu kart dosyasının ve bu kuralların denetimi: 0 hata, 0 bağlanmamış."""
        d = oku(BU, 'drc.json'); self.assertEqual((d['hata'], d['baglanmamis'], d['hatalar']), (0, 0, [])); pro = open(os.path.join(BU, 'ana.kicad_pro'), 'rb').read()
        self.assertEqual(d['kart_sha256'], hashlib.sha256(self.ham).hexdigest(), 'kart değişmiş: ana/kicad/ana_hepsi.py yeniden koşulmalı'); self.assertEqual(d['kural_sha256'], hashlib.sha256(pro).hexdigest()); s = json.loads(pro)['board']['design_settings']
        self.assertGreaterEqual(s['rules']['min_clearance'], .2); self.assertGreaterEqual(s['rules']['min_track_width'], .2); self.assertGreaterEqual(s['rules']['min_resolved_spokes'], 2); self.assertEqual(s.get('drc_exclusions', []), [])
        for k in ('clearance', 'shorting_items', 'unconnected_items', 'courtyards_overlap', 'tracks_crossing', 'hole_clearance', 'copper_edge_clearance', 'starved_thermal', 'items_not_allowed'): self.assertEqual(s['rule_severities'][k], 'error', k)

    def test_imza(self):
        """ANA KART ve GÜÇ KARTI: ad üst yüzde bir kez, büyük ZIFYR iki yüzde; kart düzeyinde çizim yalnız baskı ve kenarda (açık bakır, maske açıklığı yok); siyah maske, beyaz baskı."""
        for b, ad in ((self.b, 'ANA KART'), (agac(open(os.path.join(EL, 'kicad', 'guc.kicad_pcb')).read()), 'GÜÇ KARTI')):
            self.assertEqual([bir(t, 'layer')[1] for t in bul(b, 'gr_text') if t[1] == ad], ['F.SilkS'], ad); kat = [bir(q, 'layer')[1] for q in b if isinstance(q, list) and q and str(q[0]).startswith('gr_')]
            self.assertEqual(set(kat), {'F.SilkS', 'B.SilkS', 'Edge.Cuts'}, ad); self.assertGreaterEqual(min(sum(bir(q, 'layer')[1] == k for q in bul(b, 'gr_poly')) for k in ('F.SilkS', 'B.SilkS')), 8, ad)
            renk = {q[1]: bir(q, 'color')[1] for q in bul(bir(bir(b, 'setup'), 'stackup'), 'layer') if bul(q, 'color')}; self.assertEqual(renk, {'F.Mask': 'Black', 'B.Mask': 'Black', 'F.SilkS': 'White', 'B.SilkS': 'White'}, ad)


X0_AD = {('SGND', 'GND')}                                                        # iki kartta adı farklı, tel aynı

if __name__ == '__main__':
    unittest.main()
