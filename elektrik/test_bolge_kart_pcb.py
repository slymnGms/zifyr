"""ZONE_F ve ZONE_R PCB'leri (bolge/kicad/zone_*.kicad_pcb): dosyaların kendisi okunur; KiCad gerekmez.   python3 -B -W ignore -m unittest test_bolge_kart_pcb"""
import hashlib, json, math, os, re, sys, unittest
import numpy as np
EL = os.path.dirname(os.path.abspath(__file__)); BU = os.path.join(EL, 'bolge', 'kicad'); sys.path[:0] = [BU, os.path.join(EL, 'bolge')]
import bolge_bakir as K
import bolge_yer as T
from test_ana_kart_pcb import KAT, agac, bir, bul, nokta, oku, parca_parca


class Oku:
    """Bir kart dosyasının parçaları, bacakları, yolları ve doldurulmuş alanları."""
    def __init__(s, z):
        s.s = T.kart(z); s.ad = s.s.dosya; s.ham = open(os.path.join(BU, s.ad + '.kicad_pcb'), 'rb').read(); b = s.b = agac(s.ham.decode()); s.P, s.F, s.DNP = {}, {}, set()
        for f in bul(b, 'footprint'):
            ref = next(q[2] for q in bul(f, 'property') if q[1] == 'Reference'); x, y = nokta(f, 'at'); a = math.radians(float(bir(f, 'at')[3]) if len(bir(f, 'at')) > 3 else 0); s.F[ref] = (x, y, bir(f, 'layer')[1]); L = s.P[ref] = []
            if 'dnp' in bir(f, 'attr'): s.DNP.add(ref)
            for p in bul(f, 'pad'):
                u, v = map(float, bir(p, 'at')[1:3]); L.append((p[1], bir(p, 'net')[-1] or '', x + u * math.cos(a) + v * math.sin(a), y - u * math.sin(a) + v * math.cos(a), max(map(float, bir(p, 'size')[1:3])), p[2]))
        s.iz = [(bir(q, 'net')[-1], KAT[bir(q, 'layer')[1]], *nokta(q, 'start'), *nokta(q, 'end'), float(bir(q, 'width')[1])) for q in bul(b, 'segment')]; s.delik = [(bir(v, 'net')[-1], *nokta(v, 'at'), float(bir(v, 'size')[1]), float(bir(v, 'drill')[1])) for v in bul(b, 'via')]
        s.dolgu = [(bir(z, 'net')[-1] if len(bir(z, 'net')) == 2 and not str(bir(z, 'net')[1]).isdigit() else bir(z, 'net_name')[1], KAT[bir(f, 'layer')[1]], np.array([[float(q[1]) - 100, float(q[2]) - 50] for q in bir(f, 'pts')[1:] if q[0] == 'xy'])) for z in bul(b, 'zone') for f in bul(z, 'filled_polygon')]
        s.yer = oku(BU, s.ad + '_yerles.json')['yer']; s.aglar = {a for q in s.s.P.values() for a in q['bacak'].values() if a != 'NC'}

    def ped(s, r, no): return next(p for p in s.P[r] if p[0] == no)
    def uz(s, a, b): return math.dist(s.ped(*a)[2:4], s.ped(*b)[2:4])


def icte(p, X, Y_):
    X, Y_ = np.ravel(X)[:, None], np.ravel(Y_)[:, None]; q = np.roll(p, -1, 0); e = p[:, 1] != q[:, 1]; (x0, y0), (x1, y1) = p[e].T, q[e].T; return (((y0 > Y_) != (y1 > Y_)) & (X < (x1 - x0) * (Y_ - y0) / (y1 - y0) + x0)).sum(1) % 2 == 1


class BolgeKartPcb(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.K = [Oku(z) for z in 'FR']

    def her(self):
        return self.K

    def test_netlist_ayni(self):
        """Karttaki her bacak bolge_devre.net.json ile aynı ağda; ne eksik ne fazla; dizilmeyenler işaretli."""
        N = oku(EL, 'bolge', 'bolge_devre.net.json')
        for k in self.her():
            bek = {}; A = N[k.s.ad]['ag']
            for ag, L in A.items():
                for q in L: r, no = q.rsplit('-', 1); bek.setdefault(r, {})[no] = ag
            kartta = {r for r in k.P if not re.match(r'H\d$', r)}; self.assertEqual(kartta, set(k.s.P)); self.assertGreater(len(kartta), 90); say = 0
            for r in kartta:
                es = T.KL[k.s.kl(r)]['es']; b = {es.get(no, no): ag for no, ag in bek.get(r, {}).items() if ag != 'NC'}; self.assertEqual({p[0]: p[1] for p in k.P[r] if p[1]}, b, r); say += len(b)
                for no in b: self.assertEqual(len({p[1] for p in k.P[r] if p[0] == no}), 1, (r, no))
            self.assertEqual(say, sum(len(L) for n, L in A.items() if n != 'NC')); self.assertEqual(k.DNP, {r for r, q in k.s.P.items() if q['dnp']})

    def test_yerler_modelden(self):
        """Ölçü, vida ve fişler 3D modelle aynı yerde; yalnız SAPMA'dakiler ayrılır. Model karta uyarlanınca da (MODEL + SAPMA) geçerli."""
        for k in self.her():
            s = k.s; V = oku(EL, '..', 'blender', 'v3', 'doku', 'kartlar.json')['zone_' + s.z]; self.assertEqual((V['W'], V['H']), (s.EN, s.BOY)); self.assertEqual((s.G.en, s.G.boy), (s.EN, s.BOY)); self.assertEqual(sorted((u, v) for u, v, _ in V['delik']), sorted((x, round(s.BOY - y, 2)) for x, y in s.VIDA)); self.assertEqual(len(s.VIDA), {'F': 7, 'R': 4}[s.z])      # F: 4 köşe + BURUN'un 3 dikmesi; model v'yi önden, KiCad y'yi arkadan sayar
            ad = {'ZF_FL1': 'F_L1', 'ZF_FE5': 'F_E5', 'ZF_FEK': 'F_EK', 'ZR_REK': 'R_EK', 'ZF_FE1': 'F_E1', 'ZF_FLID': 'F_LID', **{'ZF_FP%d' % i: 'F_P%d' % i for i in (1, 2, 3, 4)}, 'ZR_RL4': 'R_L4', 'ZR_RE2': 'R_E2', 'ZR_RE8': 'R_E8', 'ZR_RTC': 'R_TC', **{'ZR_RP%d' % i: 'R_P%d' % i for i in (1, 2, 3, 4)}}
            S = {ad.get(q, q[3:]): v for q, v in V['soket'].items()}; self.assertEqual(set(S) - set(s.MODEL) - {'F_E1', 'R_E2', 'R_E8', 'R_TC', 'F_EK', 'R_EK'}, set()); self.assertEqual(set(s.MODEL) - set(S), {'X9'} if s.z == 'F' else set())      # X9 kart-kart başlık: kablo soketi değil, aşağıda ayrıca
            for r, m in s.MODEL.items():
                if r not in S:
                    g = s.govde(r, k.yer[r]); self.assertLess(math.dist(((g[0] + g[2]) / 2, s.BOY - (g[1] + g[3]) / 2), m), .02, r); self.assertFalse(k.yer[r][3]); continue
                p = S[r]['p'][:2]; d = s.SAPMA.get(r, (0, 0)); g = s.govde(r, k.yer[r]); u, v = (g[0] + g[2]) / 2, s.BOY - (g[1] + g[3]) / 2
                if len(m) == 4 and isinstance(d, tuple): u, v = {1: (g[2], v), -1: (g[0], v), 2: (u, s.BOY - g[1]), -2: (u, s.BOY - g[3])}[m[2]]; self.assertEqual(k.yer[r][3], m[3], r); self.assertEqual(S[r]['a'][abs(m[2]) - 1], m[2] // abs(m[2]), r)      # yatık: ağız ortası, yön, yüz
                kartta = (round(u, 2), round(v, 2))
                if isinstance(d, tuple): self.assertAlmostEqual(kartta[0], m[0] + d[0], delta=.02, msg=r); self.assertAlmostEqual(kartta[1], m[1] + d[1], delta=.02, msg=r)
                self.assertTrue(math.dist(p, m[:2]) < .01 or math.dist(p, kartta) < .05, r)
            self.assertEqual(set(s.SAPMA), set())      # iki kart da modelle birebir
            e = {p for q in bul(k.b, 'gr_line') if bir(q, 'layer')[1] == 'Edge.Cuts' for p in (nokta(q, 'start'), nokta(q, 'end'))}; self.assertEqual({(round(x, 2), round(y, 2)) for x, y in e}, {(round(x, 2), round(y, 2)) for x, y in s.dis()})
            self.assertEqual(sorted((round(x, 2), round(y, 2)) for r, (x, y, _) in k.F.items() if re.match(r'H\d$', r)), sorted(s.VIDA))

    def test_yerlesim_temiz(self):
        """Çevre çakışması yok; SMD parçalar tek yüzde, arkada yalnız delikli fişler."""
        for k in self.her():
            self.assertEqual(T.denetle(k.s, k.yer), [])
            for r, (x, z, a, alt) in k.yer.items(): self.assertAlmostEqual(k.F[r][0], x, 2, r); self.assertAlmostEqual(k.F[r][1], z, 2, r); self.assertEqual(k.F[r][2], 'B.Cu' if alt else 'F.Cu', r)
            ar = {r for r, q in k.F.items() if q[2] == 'B.Cu'}; self.assertEqual(ar, {r for r, q in k.s.P.items() if q['yuz'] == 'arka'}); self.assertEqual({p[5] for r in ar for p in k.P[r]} - {'thru_hole', 'np_thru_hole'}, set())
            self.assertEqual(len(ar), {'F': 10, 'R': 6}[k.s.z])

    def test_fis_alti_bos(self):
        """İçerideki yatık fişin gövdesi, takma yolu, lastik ucu ve kablosu altında kalan parça (ya da öbür yüzden gelen bacak ucu) alçak; ölçüler 3D modelin fişleriyle aynı (ana_yerlestir.fis_alti kuralı)."""
        import ast
        a = ast.parse(open(os.path.join(EL, '..', 'blender', 'v3', 'src', 'demet.py')).read()); o = {'_xh': None}
        exec(compile(ast.Module([q for q in a.body if isinstance(q, ast.FunctionDef) and q.name == '_xh' or isinstance(q, ast.Assign) and getattr(q.targets[0], 'id', '') == 'FIS'], []), 'FIS', 'exec'), o)
        for kl, ad in {'43045-0800': 'mf8', 'S3B-XH-A': 'xh3', 'NF 2x3 L yatık': 'nf6d', 'NF 2x3 R yatık': 'nf6e'}.items():
            f = o['FIS'][ad]; en, boy, yol, eks, alt, _ = T.FIS_OLCU[kl]
            for x, y in ((en, f['kes'][0]), (boy, f['L']), (yol, f['ins']), (eks, f['sok'][2] / 2), (alt, f['sok'][2] / 2 - f['kes'][1] / 2)): self.assertAlmostEqual(x, y * 10, delta=.051, msg=kl)
        F, R = self.K; self.assertEqual(F.s.fis_alti(), [])                            # ZONE_F'de yatık fişler kenara dayalı: takma yolu kartın dışında
        L = R.s.fis_alti(); self.assertEqual({q[0] for q in L}, {'X2', 'X4L', 'R_P2', 'R_P3', 'R_P4'}); ac = {}
        for r, (_, _, a_, alt) in R.yer.items():
            X, Z, _ = R.F[r]; kut = [(X + q[0], Z + q[1], X + q[2], Z + q[3]) for q in R.s.geo(r, a_, alt)[2]]; uc = [(p[2] - .85, p[3] - .85, p[2] + .85, p[3] + .85) for p in R.P[r] if p[5] == 'thru_hole']
            for fis, ne, yuz, q, h in L:
                if r != fis and any(b[0] < q[2] - .01 and q[0] < b[2] - .01 and b[1] < q[3] - .01 and q[1] < b[3] - .01 for b in (kut if alt == yuz else uc)):
                    y = R.s.yuk(r) if alt == yuz else T.KUYRUK
                    if y > max(h, 0) and r not in R.s.MODEL: ac[r, fis, ne] = (y, h)
                    elif y > max(h, 0) and alt != yuz: ac[r, fis, ne] = (y, h)
        self.assertEqual(ac, {}); self.assertTrue(any('D2' in h for h in T.denetle(R.s, {**R.yer, 'D2': [62, 10, 0, 1]}))); self.assertTrue(any('altında' in h for h in T.denetle(R.s, {**R.yer, 'R_E8': [64, 24, 0, 0]})))      # kural bozuk yeri yakalıyor

    def test_dik_fis_parmak_payi(self):
        """Dik fişin gövdesinden 3 mm içeride 3 mm'den yüksek parça yok (öbür dik fişler dışında)."""
        for k in self.her():
            for f in k.s.DIK:
                g = k.s.govde(f, k.yer[f])
                for r, (x, z, a, alt) in k.yer.items():
                    if r in k.s.DIK or r in k.s.MODEL or k.s.yuk(r) <= T.PARMAK_MM: continue
                    for q in k.s.geo(r, a, alt)[2]: self.assertFalse(x + q[0] < g[2] + 2.7 and g[0] - 2.7 < x + q[2] and z + q[1] < g[3] + 2.7 and g[1] - 2.7 < z + q[3], (f, r))

    def test_yasak_bolgeler(self):
        """Antenin altında ve önünde hiçbir katta, vida başlarında dış katlarda bakır yok."""
        for k in self.her():
            x0, y0, x1, y1 = k.s.ANTEN; u = k.yer['U1']; g = k.s.geo('U1', u[2])[0]; self.assertLess(min(x0, y0), .01); m = (u[0], u[1] - 7.725) if u[2] == 0 else (u[0] - 7.725, u[1]); self.assertTrue(x0 < m[0] < x1 and y0 < m[1] < y1)     # anten bölgesi kart kenarında ve modülün anten ucunda
            uz = lambda q, X, Y_: parca_parca(np.array([q[2:4]] * len(X)), np.array([q[4:6]] * len(X)), np.stack([X, Y_], 1), np.stack([X, Y_], 1)) - q[6] / 2; X, Y_ = (q.ravel() for q in np.meshgrid(np.linspace(x0, x1, 60), np.linspace(y0, y1, 60)))
            for q in k.iz: self.assertGreaterEqual(uz(q, X, Y_).min(), 0, q)
            for v in k.delik: self.assertFalse(x0 - .3 < v[1] < x1 + .3 and y0 - .3 < v[2] < y1 + .3, v)
            self.assertEqual([r for r, L in k.P.items() for p in L if x0 < p[2] < x1 and y0 < p[3] < y1], [])
            for n, kat, p in k.dolgu: self.assertFalse(icte(p, *np.meshgrid(np.linspace(x0 + .05, x1 - .05, 40), np.linspace(y0 + .05, y1 - .05, 40))).any(), (n, kat))
            for vx, vy in k.s.VIDA:
                for q in k.iz: self.assertGreaterEqual(uz(q, np.array([vx]), np.array([vy]))[0], 2.5 if q[1] in (0, 3) else 1.6, q)          # vida başı Ø 4,5
                t = np.linspace(0, 6.3, 48)
                for n, kat, p in k.dolgu: self.assertFalse(icte(p, vx + (2.5 if kat in (0, 3) else 1.5) * np.cos(t), vy + (2.5 if kat in (0, 3) else 1.5) * np.sin(t)).any(), (n, kat, vx, vy))

    def test_en_ve_aralik(self):
        """En ince yol 0,2, delik 0,6 / 0,3, iki ayrı ağın yolu ve deliği arasında en az 0,2 mm: KiCad'den bağımsız hesap."""
        for k in self.her():
            self.assertGreaterEqual(min(q[6] for q in k.iz), .2); self.assertEqual({q[3:] for q in k.delik}, {(.6, .3)}); n = {a: i for i, a in enumerate(sorted(k.aglar))}
            for kat in range(4):
                q = np.array([(n[s[0]], *s[2:]) for s in k.iz if s[1] == kat] + [(n[v[0]], v[1], v[2], v[1], v[2], v[3]) for v in k.delik]); lo = np.minimum(q[:, 1:3], q[:, 3:5]) - q[:, 5:] / 2 - .1; hi = np.maximum(q[:, 1:3], q[:, 3:5]) + q[:, 5:] / 2 + .1
                i, j = np.nonzero(np.triu((q[:, None, 0] != q[None, :, 0]) & (lo[:, None] < hi[None]).all(2) & (lo[None] < hi[:, None]).all(2), 1))
                if len(i): self.assertGreaterEqual((parca_parca(q[i, 1:3], q[i, 3:5], q[j, 1:3], q[j, 3:5]) - (q[i, 5] + q[j, 5]) / 2).min(), .1995, 'kat %d' % kat)

    def test_ic1_kesintisiz_toprak(self):
        for k in self.her():
            self.assertEqual([q for q in k.iz if q[1] == 1], []); self.assertEqual({n for n, kat, _ in k.dolgu if kat == 1}, {'GND'}); A = lambda p: abs((p[:, 0] * np.roll(p[:, 1], -1) - p[:, 1] * np.roll(p[:, 0], -1)).sum() / 2)
            self.assertGreater(max(A(p) for _, kat, p in k.dolgu if kat == 1), {'F': .80, 'R': .81}[k.s.z] * k.s.EN * k.s.BOY)      # anten, fiş bacakları ve vidalar dışında tek parça; ZONE_F'de BURUN'un üç dikmesi ve 12 bacaklı X9 da deler

    def test_dusurucu(self):
        """TI SNVSBZ4A 11.1: giriş kondansatörleri iki yanda VIN / PGND dibinde, SW küçük ve yalnız üstte, geri besleme bobinden uzakta, NTC düşürücünün dibinde, ısı delikleri var."""
        for k in self.her():
            for ad, B in k.s.BLOKLAR.items():
                r = B['rol']; sw = ad + '_SW'
                for hf, v, g in (('HF0', '2', '1'), ('HF1', '14', '15')):
                    p = r[hf]; no = {q[1]: q[0] for q in k.P[p]}; self.assertLess(k.uz((ad, v), (p, no[B['vin']])), 2.6, (ad, hf)); self.assertLess(k.uz((ad, g), (p, no['GND'])), 2.6, (ad, hf))
                self.assertEqual({q[1] for q in k.iz if q[0] == sw}, {0}, ad); self.assertEqual([v for v in k.delik if v[0] == sw], []); self.assertEqual({kat for n, kat, _ in k.dolgu if n == sw}, {0})
                al = sum(abs((p[:, 0] * np.roll(p[:, 1], -1) - p[:, 1] * np.roll(p[:, 0], -1)).sum() / 2) for n, _, p in k.dolgu if n == sw); self.assertLess(al, 32, ad)
                for q in ('FBT', 'FBB', 'FFR'):
                    fb = next(p for p in k.P[r[q]] if p[1] == ad + '_FB'); self.assertLess(math.dist(fb[2:4], k.ped(ad, '7')[2:4]), 7, (ad, q)); self.assertGreater(math.dist(fb[2:4], k.ped(r['L'], '1')[2:4]), 8, (ad, q))
                x, y = k.yer[ad][:2]; self.assertGreaterEqual(sum(v[0] == 'GND' and math.dist(v[1:3], (x, y)) < 7 for v in k.delik), 10, ad)
            u = k.yer['U_5' + k.s.z]; self.assertLess(math.dist(k.yer['RN1'][:2], u[:2]), 10)

    def test_can(self):
        """Kısa çift; iki tel arası fark küçük; uç direnci ve koruma fişle alıcının yanında."""
        for k in self.her():
            b = {n: sum(math.dist(q[2:4], q[4:6]) for q in k.iz if q[0] == n) for n in ('CANH', 'CANL')}; self.assertLess(max(b.values()), 45); self.assertLess(abs(b['CANH'] - b['CANL']), 12); self.assertNotIn('RT1', k.DNP)
            f = {'F': 'X1', 'R': 'X2'}[k.s.z]
            for r in ('D1', 'RT1'): self.assertLess(min(math.dist(k.yer[r][:2], p[2:4]) for q in (f, 'U2') for p in k.P[q] if p[1] in b), 14, r)

    def test_akim_yollari(self):
        """zone_*_akim.json (gerçek bakırdan çözüm): düşüm ≤ 45 mV, delik başına ≤ 1,5 A, iç katta ≤ 2, dış katta ≤ 3 A/mm (SW'nin 0,35 mm'lik bacağında 5,3: genişleme fişi dolu, 6,7 A); yükler karttaki bütçeyi karşılar."""
        import bolge_akim as BA
        for k in self.her():
            A = oku(BU, k.ad + '_akim.json'); self.assertEqual([(q['ag'], q['kaynak'], q['yuk']) for q in A], [(a, b, c) for a, b, c in BA.ISLER[k.s.z]]); self.assertEqual({q['ag'] for q in A if q['ag'] != 'GND'} | {'U_3_SW'}, set(k.s.AKIM))
            for q in A:
                self.assertLess(max(q['mV'].values()), 45, q['ag']); self.assertLess(q['delik'][0], 1.5, q['ag']); self.assertLess(q['dis'][0], 5.3 if q['ag'].endswith('_SW') else 3, q['ag']); self.assertLess(q['ic'][0], 2, q['ag'])
                a = {'U_5F_SW': 'V5_F', 'U_5R_SW': 'V5_R', 'U_6R_SW': 'V6_R'}.get(q['ag'], q['ag'])      # SW'de ortalama akım = çıkış akımı (AKIM'deki SW değeri tepe)
                if a != 'GND': self.assertGreaterEqual(sum(q['yuk'].values()), .97 * k.s.AKIM[a], q['ag'])

    def test_denetim_guncel(self):
        """_drc.json bu kart dosyasının ve bu kuralların denetimi: 0 hata, 0 bağlanmamış."""
        for k in self.her():
            d = oku(BU, k.ad + '_drc.json'); self.assertEqual((d['hata'], d['baglanmamis'], d['hatalar']), (0, 0, [])); pro = open(os.path.join(BU, k.ad + '.kicad_pro'), 'rb').read(); self.assertEqual(set(d['uyari']) - {'silk_edge_clearance'}, set())
            self.assertEqual(d['kart_sha256'], hashlib.sha256(k.ham).hexdigest(), 'kart değişmiş: bolge_hepsi.py yeniden koşulmalı'); self.assertEqual(d['kural_sha256'], hashlib.sha256(pro).hexdigest()); s = json.loads(pro)['board']['design_settings']
            self.assertGreaterEqual(s['rules']['min_clearance'], .2); self.assertGreaterEqual(s['rules']['min_track_width'], .2); self.assertGreaterEqual(s['rules']['min_resolved_spokes'], 2); self.assertEqual(s.get('drc_exclusions', []), [])
            for q in ('clearance', 'shorting_items', 'unconnected_items', 'courtyards_overlap', 'tracks_crossing', 'hole_clearance', 'copper_edge_clearance', 'starved_thermal', 'items_not_allowed'): self.assertEqual(s['rule_severities'][q], 'error', q)

    def test_kat_dizilimi(self):
        n = oku(EL, 'netlist.json')['kartlar']
        for k in self.her():
            L = {q[1]: float(bir(q, 'thickness')[1]) for q in bul(bir(bir(k.b, 'setup'), 'stackup'), 'layer')}; self.assertEqual(tuple(L[q] for q in ('F.Cu', 'In1.Cu')), K.OZ[k.s.z]); self.assertEqual((L['B.Cu'], L['In2.Cu']), K.OZ[k.s.z]); self.assertAlmostEqual(sum(v for q, v in L.items() if 'Mask' not in q), 1.6, 2)
            m = [float(q) for q in re.findall(r'[\d.]+', str(n[k.s.ad]['bakir_oz']))]; self.assertAlmostEqual(m[0] * .035, K.OZ[k.s.z][0], 3)

    def test_genislemeler(self):
        """F_EK ve R_EK: aynı uç sırası, 5 V kendi sigortasından, sinyaller 100 Ω üzerinden; dizilir. ZONE_F'de alt yüzde (üstü burun panelinin), ZONE_R'de ön yüzde."""
        for k in self.her():
            z = k.s.z; b = k.s.P[z + '_EK']['bacak']; self.assertEqual([b[str(i)] if str(i) in b else b[i] for i in range(1, 7)], ['V5_EK' + z, 'GND'] + ['%s_EK%s' % (z, q) for q in ('SDA', 'SCL', 'TX', 'RX')])
            self.assertEqual(set(k.s.P['PTC2']['bacak'].values()), {'V5_' + z, 'V5_EK' + z}); self.assertEqual(bool(k.yer[z + '_EK'][3]), z == 'F')

    def test_imza(self):
        for k in self.her():
            self.assertEqual(sorted(bir(t, 'layer')[1] for t in bul(k.b, 'gr_text') if t[1] == k.s.ad), ['B.SilkS', 'F.SilkS']); y = ' '.join(t[1] for t in bul(k.b, 'gr_text')) + ' ' + ' '.join(r for r in k.s.MODEL if any(q[1] == 'Reference' and q[2] == r and 'hide' not in str(q) for f in bul(k.b, 'footprint') for q in bul(f, 'property')))
            for r in k.s.MODEL: self.assertTrue(r in y.split() or r[2:] in y.split(), r)       # her fişin adı baskıda


if __name__ == '__main__':
    unittest.main()
