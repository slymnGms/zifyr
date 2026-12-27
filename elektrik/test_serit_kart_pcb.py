"""PI ŞERİDİ PCB'si (serit/kicad/serit.kicad_pcb): dosyanın kendisi okunur; KiCad gerekmez.   python3 -B -W ignore -m unittest test_serit_kart_pcb"""
import hashlib, json, math, os, re, sys, unittest
import numpy as np
EL = os.path.dirname(os.path.abspath(__file__)); BU = os.path.join(EL, 'serit', 'kicad'); sys.path[:0] = [BU, os.path.join(EL, 'serit')]
import serit_yer as Y
import serit_bakir as KB
import test_bolge_kart_pcb as TB
from test_ana_kart_pcb import bir, bul, nokta, oku, parca_parca
s = Y.s; D = Y.D


class SeritKartPcb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        class T_: kart = staticmethod(lambda z: s)
        eski = TB.T, TB.BU; TB.T, TB.BU = T_, BU
        try: cls.k = TB.Oku('S')
        finally: TB.T, TB.BU = eski

    def test_netlist_ayni(self):
        k = self.k; A = oku(EL, 'serit', 'serit_devre.net.json')['ag']; bek = {}
        for ag, L in A.items():
            for q in L: r, no = q.rsplit('-', 1); bek.setdefault(r, {})[no] = ag
        kartta = {r for r in k.P if not re.match(r'H\d$', r)}; self.assertEqual(kartta, set(s.P)); self.assertEqual(k.DNP, set())
        for r in kartta:
            es = Y.T.KL[s.kl(r)]['es']; self.assertEqual({p[0]: p[1] for p in k.P[r] if p[1]}, {es.get(no, no): ag for no, ag in bek.get(r, {}).items() if ag != 'NC'}, r)

    def test_olcu_ve_pi(self):
        """L: 65 × 13 + 29,5 × 17 mm; iki vida ve başlık Pi 5 çiziminin yerinde; fan açık."""
        k = self.k; e = [(nokta(q, 'start'), nokta(q, 'end')) for q in bul(k.b, 'gr_line') if bir(q, 'layer')[1] == 'Edge.Cuts']; X, Y_ = zip(*[p for q in e for p in q]); self.assertEqual((min(X), max(X), min(Y_), max(Y_)), (0, 65, 0, 30)); self.assertEqual(len(e), len(s.dis()))
        alan = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in e)) / 2; self.assertTrue(1300 < alan < 1360, alan)
        import importlib.util as iu; q = iu.spec_from_file_location('pi5', os.path.join(EL, '..', 'blender', 'v3', 'src', 'gercek', 'pi5_veri.py')); PI = iu.module_from_spec(q); q.loader.exec_module(PI)
        self.assertEqual(sorted((x, 56.5 - y) for x, y in PI.DELIK if y > 50), sorted(s.VIDA)); self.assertEqual(sorted((round(x, 2), round(y, 2)) for r, (x, y, _) in k.F.items() if re.match(r'H\d$', r)), sorted(s.VIDA))
        p1, p2, p40 = (k.ped('J_PI', n)[2:4] for n in ('1', '2', '40')); self.assertAlmostEqual(p2[1], p1[1] - 2.54, 2); self.assertAlmostEqual(p40[0] - p2[0], 19 * 2.54, 2); self.assertAlmostEqual((p1[0] + p40[0]) / 2, 32.5, 1); self.assertAlmostEqual((p1[1] + p2[1]) / 2, 56.5 - 52.5, 1)
        self.assertEqual({q[2] for q in k.F.values()}, {'F.Cu'}); fx, fy, fr = Y.FAN; self.assertGreaterEqual(min(TB.np.hypot(*(np.array(a) + (np.array(b) - a) * t - (fx, fy))) for a, b in e for t in np.linspace(0, 1, 60)), fr - .01)

    def test_yerlesim_temiz(self):
        self.assertEqual(Y.denetle(s, self.k.yer), [])
        for r, (x, y, a, _) in self.k.yer.items(): self.assertAlmostEqual(self.k.F[r][0], x, 2, r); self.assertAlmostEqual(self.k.F[r][1], y, 2, r)

    def test_yukseklik(self):
        """Etiket yuvasına yer kalsın: kart üstünde en çok 9 mm."""
        self.assertLessEqual(max(s.yuk(r) for r in s.P), 9)

    def test_dirsek_ve_vida(self):
        """L'nin boş köşesinde bakır yok; ara direğin altında (Ø 5,8) dış katta yol, delik ve alan yok."""
        k = self.k; X, Y_ = (q.ravel() for q in np.meshgrid(np.linspace(D.AYAK, 65, 60), np.linspace(D.BANT, 30, 40)))
        uz = lambda q, X, Y_: parca_parca(np.array([q[2:4]] * len(X)), np.array([q[4:6]] * len(X)), np.stack([X, Y_], 1), np.stack([X, Y_], 1)) - q[6] / 2
        for q in k.iz:
            self.assertGreaterEqual(uz(q, X, Y_).min(), .3, q)
            for vx, vy in s.VIDA: self.assertGreaterEqual(uz(q, np.array([vx]), np.array([vy]))[0], 2.9 if q[1] in (0, 3) else 1.6, q)
        for v in k.delik:
            self.assertFalse(v[1] > D.AYAK - .6 and v[2] > D.BANT - .6, v)
            for c in s.VIDA: self.assertGreater(math.dist(v[1:3], c), 3.1, v)
        t = np.linspace(0, 2 * math.pi, 60)
        for n, kat, p in k.dolgu:
            self.assertFalse(TB.icte(p, X, Y_).any(), (n, kat))
            if kat in (0, 3): [self.assertFalse(TB.icte(p, vx + 2.85 * np.cos(t), vy + 2.85 * np.sin(t)).any(), (n, kat)) for vx, vy in s.VIDA]

    def test_en_ve_aralik(self): TB.BolgeKartPcb.test_en_ve_aralik(type('X', (), {'her': lambda _: [self.k], **{a: getattr(self, a) for a in ('assertGreaterEqual', 'assertEqual')}})())

    def test_ic1_kesintisiz_toprak(self):
        k = self.k; self.assertEqual([q for q in k.iz if q[1] == 1], []); self.assertEqual({n for n, kat, _ in k.dolgu if kat == 1}, {'GND'})

    def test_akim_yollari(self):
        """serit_akim.json (gerçek bakırdan, 5 A): delik başına ≤ 1 A, dış kat ≤ 3 A/mm (yonganın SW boynu ≤ 6), iç kat ≤ 1,5, düşüm ≤ 5 mV."""
        import serit_hepsi as H
        A = oku(BU, 'serit_akim.json'); self.assertEqual([(q['ag'], q['kaynak'], q['yuk']) for q in A], [tuple(q) for q in H.ISLER])
        for q in A: self.assertLess(q['delik'][0], 1, q['ag']); self.assertLess(q['dis'][0], 6 if q['ag'] == 'U1_SW' else 3, q['ag']); self.assertLess(q['ic'][0], 1.5, q['ag']); self.assertLess(max(q['mV'].values()), 5, q['ag'])

    def test_denetim_guncel(self):
        k = self.k; d = oku(BU, 'serit_drc.json'); self.assertEqual((d['hata'], d['baglanmamis'], d['hatalar']), (0, 0, [])); self.assertEqual(set(d['uyari']) - {'silk_edge_clearance'}, set()); pro = open(os.path.join(BU, 'serit.kicad_pro'), 'rb').read()
        self.assertEqual(d['kart_sha256'], hashlib.sha256(k.ham).hexdigest(), 'serit_hepsi.py yeniden koşulmalı'); self.assertEqual(d['kural_sha256'], hashlib.sha256(pro).hexdigest()); S = json.loads(pro)['board']['design_settings']
        self.assertGreaterEqual(S['rules']['min_clearance'], .2); self.assertGreaterEqual(S['rules']['min_track_width'], .2); self.assertGreaterEqual(S['rules']['min_resolved_spokes'], 2); self.assertEqual(S.get('drc_exclusions', []), [])
        for q in ('clearance', 'shorting_items', 'unconnected_items', 'courtyards_overlap', 'tracks_crossing', 'hole_clearance', 'copper_edge_clearance', 'starved_thermal'): self.assertEqual(S['rule_severities'][q], 'error', q)

    def test_kat_dizilimi(self):
        L = {q[1]: float(bir(q, 'thickness')[1]) for q in bul(bir(bir(self.k.b, 'setup'), 'stackup'), 'layer')}; self.assertEqual((L['F.Cu'], L['In1.Cu'], L['In2.Cu'], L['B.Cu']), (.07, .035, .035, .07)); self.assertAlmostEqual(sum(v for q, v in L.items() if 'Mask' not in q), 1.6, 2)


if __name__ == '__main__': unittest.main()
