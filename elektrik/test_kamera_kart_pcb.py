"""KAMERA KARTI PCB'si (kamera/kicad/kamera.kicad_pcb): dosyanın kendisi okunur; KiCad gerekmez.   python3 -B -W ignore -m unittest test_kamera_kart_pcb"""
import hashlib, json, math, os, re, sys, unittest
import numpy as np
EL = os.path.dirname(os.path.abspath(__file__)); BU = os.path.join(EL, 'kamera', 'kicad'); sys.path[:0] = [BU, os.path.join(EL, 'kamera')]
import kamera_yer as Y
import test_bolge_kart_pcb as TB
from test_ana_kart_pcb import bir, bul, nokta, oku, parca_parca
s = Y.s; D = Y.D


class KameraKartPcb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        class T_: kart = staticmethod(lambda z: s)
        eski = TB.T, TB.BU; TB.T, TB.BU = T_, BU
        try: cls.k = TB.Oku('K')
        finally: TB.T, TB.BU = eski

    def test_netlist_ayni(self):
        k = self.k; A = oku(EL, 'kamera', 'kamera_devre.net.json')['ag']; bek = {}
        for ag, L in A.items():
            for q in L: r, no = q.rsplit('-', 1); bek.setdefault(r, {})[no] = ag
        self.assertEqual({r for r in k.P if not re.match(r'H\d$', r)}, set(s.P)); self.assertEqual(k.DNP, set())
        for r, B in bek.items():
            es = Y.T.KL[s.kl(r)]['es']; [self.assertEqual(k.ped(r, es.get(no, no))[1], ag, (r, no)) for no, ag in B.items()]

    def test_olcu(self):
        e = [(nokta(q, 'start'), nokta(q, 'end')) for q in bul(self.k.b, 'gr_line') if bir(q, 'layer')[1] == 'Edge.Cuts']; X, Y_ = zip(*[p for q in e for p in q]); self.assertEqual((min(X), max(X), min(Y_), max(Y_)), (0, D.EN, 0, D.BOY))
        self.assertEqual(sorted((round(x, 2), round(y, 2)) for r, (x, y, _) in self.k.F.items() if re.match(r'H\d$', r)), sorted(s.VIDA)); self.assertEqual({q[2] for q in self.k.F.values()}, {'F.Cu'})

    def test_yerlesim_temiz(self):
        self.assertEqual(Y.denetle(s, self.k.yer), [])
        for r, (x, y, a, _) in self.k.yer.items(): self.assertAlmostEqual(self.k.F[r][0], x, 2, r); self.assertAlmostEqual(self.k.F[r][1], y, 2, r)

    def test_usb_ciftleri(self):
        """Beş çift üst katta, deliksiz; iki hattın boyu en çok 1,6 mm farklı (≈ 10 ps; bit 2.083 ps); yol eni 0,30 mm; altında kesintisiz GND var (test_ic1)."""
        k = self.k; boy = {}
        for q in k.iz:
            if any(q[0] in c for c in D.CIFT): self.assertEqual((q[1], q[6]), (0, .3), q); boy[q[0]] = boy.get(q[0], 0) + math.dist(q[2:4], q[4:6])
        self.assertEqual([v for v in k.delik if any(v[0] in c for c in D.CIFT)], [])
        for a, b in D.CIFT: self.assertLess(abs(boy[a] - boy[b]), 1.6, (a, b, boy[a], boy[b]))

    def test_vida(self):
        """M2 vida başının (Ø 3,8) altında dış katta yol, delik ve alan yok."""
        k = self.k; t = np.linspace(0, 2 * math.pi, 60)
        for vx, vy in s.VIDA:
            for q in k.iz:
                if q[1] in (0, 3): self.assertGreaterEqual(parca_parca(np.array([q[2:4]]), np.array([q[4:6]]), np.array([[vx, vy]]), np.array([[vx, vy]]))[0] - q[6] / 2, 1.95, q)
            for v in k.delik: self.assertGreater(math.dist(v[1:3], (vx, vy)), 2.2, v)
            for n, kat, p in k.dolgu:
                if kat in (0, 3): self.assertFalse(TB.icte(p, vx + 1.9 * np.cos(t), vy + 1.9 * np.sin(t)).any(), (n, kat))

    def test_en_ve_aralik(self): TB.BolgeKartPcb.test_en_ve_aralik(type('X', (), {'her': lambda _: [self.k], **{a: getattr(self, a) for a in ('assertGreaterEqual', 'assertEqual')}})())

    def test_ic1_kesintisiz_toprak(self): self.assertEqual([q for q in self.k.iz if q[1] == 1], []); self.assertEqual({n for n, kat, _ in self.k.dolgu if kat == 1}, {'GND'})

    def test_akim_yollari(self):
        """kamera_akim.json (gerçek bakırdan, dört kamera 0,5 A): delik başına ≤ 1 A, dış kat ≤ 3 A/mm (SW boynu ≤ 4), iç kat ≤ 1,5; düşüm ≤ 10 mV."""
        import kamera_hepsi as H
        A = oku(BU, 'kamera_akim.json'); self.assertEqual([(q['ag'], q['kaynak'], q['yuk']) for q in A], [tuple(q) for q in H.ISLER])
        for q in A: self.assertLess(q['delik'][0], 1, q['ag']); self.assertLess(q['dis'][0], 4 if q['ag'] == 'SW' else 3, q['ag']); self.assertLess(q['ic'][0], 1.5, q['ag']); self.assertLess(max(q['mV'].values()), 10, q['ag'])

    def test_denetim_guncel(self):
        d = oku(BU, 'kamera_drc.json'); self.assertEqual((d['hata'], d['baglanmamis'], d['hatalar'], d['uyari']), (0, 0, [], {})); pro = open(os.path.join(BU, 'kamera.kicad_pro'), 'rb').read()
        self.assertEqual(d['kart_sha256'], hashlib.sha256(self.k.ham).hexdigest(), 'kamera_hepsi.py yeniden koşulmalı'); self.assertEqual(d['kural_sha256'], hashlib.sha256(pro).hexdigest()); S = json.loads(pro)['board']['design_settings']
        self.assertGreaterEqual(S['rules']['min_clearance'], .2); self.assertGreaterEqual(S['rules']['min_track_width'], .2); self.assertGreaterEqual(S['rules']['min_resolved_spokes'], 2); self.assertEqual(S.get('drc_exclusions', []), [])
        for q in ('clearance', 'shorting_items', 'unconnected_items', 'courtyards_overlap', 'tracks_crossing', 'hole_clearance', 'copper_edge_clearance', 'starved_thermal'): self.assertEqual(S['rule_severities'][q], 'error', q)


if __name__ == '__main__': unittest.main()
