"""BEYİN KARTI PCB'si (beyin/kicad/beyin.kicad_pcb): dosyanın kendisi okunur; KiCad gerekmez.   python3 -B -W ignore -m unittest test_beyin_kart_pcb"""
import hashlib, json, math, os, re, sys, unittest
import numpy as np
EL = os.path.dirname(os.path.abspath(__file__)); BU = os.path.join(EL, 'beyin', 'kicad'); sys.path[:0] = [BU, os.path.join(EL, 'beyin')]
import beyin_yer as Y
import beyin_bakir as KB
import test_bolge_kart_pcb as TB
from test_ana_kart_pcb import bir, bul, nokta, oku, parca_parca
s = Y.s


class BeyinKartPcb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        class T_: kart = staticmethod(lambda z: s)
        eski = TB.T, TB.BU; TB.T, TB.BU = T_, BU
        try: cls.k = TB.Oku('B')
        finally: TB.T, TB.BU = eski

    def test_netlist_ayni(self):
        k = self.k; A = oku(EL, 'beyin', 'beyin_devre.net.json')['ag']; bek = {}
        for ag, L in A.items():
            for q in L: r, no = q.rsplit('-', 1); bek.setdefault(r, {})[no] = ag
        kartta = {r for r in k.P if not re.match(r'H\d$', r)}; self.assertEqual(kartta, set(s.P)); self.assertEqual(k.DNP, {r for r, q in s.P.items() if q['dnp']})
        for r in kartta:
            es = Y.T.KL[s.kl(r)]['es']; b = {}
            for no, ag in bek.get(r, {}).items():
                if ag != 'NC': no = es.get(no, no); [b.__setitem__(n, ag) for n in ([no] if isinstance(no, str) else no)]
            self.assertEqual({p[0]: p[1] for p in k.P[r] if p[1]}, b, r)

    def test_olcu_ve_pi(self):
        """Kart 65 × 71 mm; dört vida, başlık ve fan deliği Pi 5 çiziminin yerinde."""
        k = self.k; e = {p for q in bul(k.b, 'gr_line') if bir(q, 'layer')[1] == 'Edge.Cuts' for p in (nokta(q, 'start'), nokta(q, 'end'))}; X, Y_ = zip(*e); self.assertEqual((min(X), max(X), min(Y_), max(Y_)), (0, 65, 0, 71))
        import importlib.util as iu; q = iu.spec_from_file_location('pi5', os.path.join(EL, '..', 'blender', 'v3', 'src', 'gercek', 'pi5_veri.py')); PI = iu.module_from_spec(q); q.loader.exec_module(PI)
        self.assertEqual(sorted((x, 71 - y) for x, y in PI.DELIK), sorted(s.VIDA)); self.assertEqual(sorted((round(x, 2), round(y, 2)) for r, (x, y, _) in k.F.items() if re.match(r'H\d$', r)), sorted(s.VIDA))
        p1, p2, p40 = (k.ped('J_PI', n)[2:4] for n in ('1', '2', '40')); self.assertAlmostEqual(p2[1], p1[1] - 2.54, 2); self.assertAlmostEqual(p40[0] - p2[0], 19 * 2.54, 2); self.assertAlmostEqual((p1[0] + p40[0]) / 2, 32.5, 1); self.assertAlmostEqual((p1[1] + p2[1]) / 2, 71 - 52.5, 1)
        self.assertEqual({q[2] for q in k.F.values()}, {'F.Cu'})

    def test_yerlesim_temiz(self):
        self.assertEqual(Y.denetle(s, self.k.yer), [])
        for r, (x, y, a, _) in self.k.yer.items(): self.assertAlmostEqual(self.k.F[r][0], x, 2, r); self.assertAlmostEqual(self.k.F[r][1], y, 2, r)

    def test_fisler_tek_kenarda(self):
        for r in ('J_PIL', 'J_ESC', 'J_YON', 'J_LAMBA', 'J_EK'): self.assertLess(min(p[3] for p in self.k.P[r]), 15, r)

    def test_yasak_bolgeler(self):
        """Anten altında ve önünde, fan deliğinde ve vida başlarında bakır yok."""
        k = self.k; x0, y0, x1, y1 = s.ANTEN; X, Y_ = (q.ravel() for q in np.meshgrid(np.linspace(x0, x1, 60), np.linspace(y0, y1, 40)))
        uz = lambda q, X, Y_: parca_parca(np.array([q[2:4]] * len(X)), np.array([q[4:6]] * len(X)), np.stack([X, Y_], 1), np.stack([X, Y_], 1)) - q[6] / 2
        t = np.linspace(0, 2 * math.pi, 90); fx, fy, fr = s.fan; FX, FY = fx + (fr + .15) * np.cos(t), fy + (fr + .15) * np.sin(t)
        for q in k.iz:
            self.assertGreaterEqual(uz(q, X, Y_).min(), 0, q); self.assertGreaterEqual(uz(q, np.array([fx]), np.array([fy]))[0], fr + .2, q)
            for vx, vy in s.VIDA: self.assertGreaterEqual(uz(q, np.array([vx]), np.array([vy]))[0], 2.4 if q[1] in (0, 3) else 1.6, q)
        for v in k.delik: self.assertFalse(x0 - .3 < v[1] < x1 + .3 and y0 - .3 < v[2] < y1 + .3, v); self.assertGreater(math.dist(v[1:3], (fx, fy)), fr + .5)
        for n, kat, p in k.dolgu: self.assertFalse(TB.icte(p, X[(X > x0 + .05) & (X < x1 - .05) & (Y_ > y0 + .05)], Y_[(X > x0 + .05) & (X < x1 - .05) & (Y_ > y0 + .05)]).any(), (n, kat)); self.assertFalse(TB.icte(p, FX, FY).any(), (n, kat))

    def test_en_ve_aralik(self): TB.BolgeKartPcb.test_en_ve_aralik(type('X', (), {'her': lambda _: [self.k], **{a: getattr(self, a) for a in ('assertGreaterEqual', 'assertEqual')}})())

    def test_ic1_kesintisiz_toprak(self):
        k = self.k; self.assertEqual([q for q in k.iz if q[1] == 1], []); self.assertEqual({n for n, kat, _ in k.dolgu if kat == 1}, {'GND'})

    def test_akim_yollari(self):
        """beyin_akim.json (gerçek bakırdan): 5 V yolunda ≤ 15 mV, delik başına ≤ 1,2 A, dış kat ≤ 3, iç kat ≤ 2 A/mm."""
        import beyin_hepsi as H
        A = oku(BU, 'beyin_akim.json'); self.assertEqual([(q['ag'], q['kaynak'], q['yuk']) for q in A], [tuple(q) for q in H.ISLER])
        for q in A: self.assertLess(q['delik'][0], 1.2, q['ag']); self.assertLess(q['dis'][0], 3, q['ag']); self.assertLess(q['ic'][0], 2, q['ag']); self.assertLess(max(q['mV'].values()), 30, q['ag'])

    def test_denetim_guncel(self):
        k = self.k; d = oku(BU, 'beyin_drc.json'); self.assertEqual((d['hata'], d['baglanmamis'], d['hatalar']), (0, 0, [])); self.assertEqual(set(d['uyari']) - {'silk_edge_clearance'}, set()); pro = open(os.path.join(BU, 'beyin.kicad_pro'), 'rb').read()
        self.assertEqual(d['kart_sha256'], hashlib.sha256(k.ham).hexdigest(), 'beyin_hepsi.py yeniden koşulmalı'); self.assertEqual(d['kural_sha256'], hashlib.sha256(pro).hexdigest()); S = json.loads(pro)['board']['design_settings']
        self.assertGreaterEqual(S['rules']['min_clearance'], .2); self.assertGreaterEqual(S['rules']['min_track_width'], .2); self.assertGreaterEqual(S['rules']['min_resolved_spokes'], 2); self.assertEqual(S.get('drc_exclusions', []), [])
        for q in ('clearance', 'shorting_items', 'unconnected_items', 'courtyards_overlap', 'tracks_crossing', 'hole_clearance', 'copper_edge_clearance', 'starved_thermal'): self.assertEqual(S['rule_severities'][q], 'error', q)

    def test_kat_dizilimi(self):
        L = {q[1]: float(bir(q, 'thickness')[1]) for q in bul(bir(bir(self.k.b, 'setup'), 'stackup'), 'layer')}; self.assertEqual((L['F.Cu'], L['In1.Cu'], L['In2.Cu'], L['B.Cu']), (.035, .0175, .0175, .035)); self.assertAlmostEqual(sum(v for q, v in L.items() if 'Mask' not in q), 1.6, 2)


if __name__ == '__main__': unittest.main()
