"""On modül kartı (modul/kicad/*.kicad_pcb) ve IR kartının devresi: dosyaların kendisi okunur, KiCad gerekmez.   python3 -B -W ignore -m unittest test_modul_kart_pcb"""
import copy, csv, hashlib, json, math, os, re, sys, unittest
import numpy as np
EL = os.path.dirname(os.path.abspath(__file__)); BU = os.path.join(EL, 'modul', 'kicad'); sys.path[:0] = [BU, os.path.join(EL, 'modul'), os.path.join(EL, 'bolge')]
import modul_yer as Y
import modul_bakir as KB
import modul_devre as D
import bolge_devre as BD
import test_bolge_kart_pcb as TB
from test_ana_kart_pcb import bir, bul, nokta, oku, parca_parca
NET = {f['ad']: f for f in BD.oku_netlist()['fisler']}      # sade kablo kurulumu uygulanmış
# karttaki fiş → netlist'teki (fiş, uç) listesi; ES: netlist hattı → kart ağı (aynı adlar yazılmaz)
PARKLAR = [(z + '_P' + y, 'b') for z in 'FR' for y in 'LR'] + [('Y%s_P%d' % (z, i), 'b') for z in 'LR' for i in (1, 2)]
UC = {'PARK': {'J1': PARKLAR}, **{'YAN_' + z: {'X3' + z: [('X3' + z, 'b')], **{'Y%s_%s' % (z, q): [('Y%s_%s' % (z, q), 'a')] for q in ('P1', 'LED')}} for z in 'LR'},
      'BURUN': {'X9': [('X9', 'b')]}, 'PORT': {'X5': [('X5', 'b')], 'PORT_FIS': [('PORT_FIS', 'a')], 'R_HALKA': [('R_HALKA', 'b')]}, 'MODUL': {'J_EK': [('F_EK', 'a'), ('R_EK', 'a')]},
      'MOTOR': {'K_MOTOR': [('K_MOTOR', 'b')], 'J_ESCS': [('J_ESCS', 'a')], 'J_HALL': [('J_HALL', 'a')]},
      'KAM_FIS': {'J_KAMB': [('J_KAMB', 'a')], 'K_PI': [('K_PI', 'b')], **{q: [(q, 'a')] for q in ('K_KAM', 'K_SAG', 'K_ARKA')}}, 'KAM_YUVA': {'K_KAM': [('K_KAM', 'b')]}, 'KAM_UST': {q: [(q, 'a')] for q in ('K_ON', 'K_SOL')}}


def kart_agi(ad, ref, p):
    h = p.get('kartta') or p['hat']
    if ad == 'PARK': return 'VPLUS' if h.startswith('VPARK') else 'HAT' if h.startswith('PARK_') else h
    if ad == 'KAM_FIS' and h == 'V5_KY': return 'V5_KAM'      # sigortasız düz kol: iki ad, tek bakır
    if ad == 'MODUL': return '' if h == 'BOS' or 'PARK_' in h else 'V5' if h.startswith('V5_EK') else re.sub('^[FR]_EK', '', h)
    return {'BOS': ''}.get(h, h + '_S' if ref.endswith('_LED') and h.startswith('LED_') else h)


class ModulKartPcb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        class T_: kart = staticmethod(Y.kart)
        eski = TB.T, TB.BU; TB.T, TB.BU = T_, BU
        try: cls.K = {ad: TB.Oku(ad) for ad in Y.ADLAR}
        finally: TB.T, TB.BU = eski

    def her(self):
        for ad, k in self.K.items():
            with self.subTest(ad): yield ad, k

    def test_devre_ayni(self):
        """Karttaki her bacağın ağı devredekiyle aynı; parça eksiği, fazlası yok."""
        for ad, k in self.her():
            G = D.kartlar()[ad].P; self.assertEqual({r for r in k.P if not re.match(r'H\d$', r)}, set(G)); self.assertEqual(k.DNP, {r for r, q in G.items() if q['dnp']})
            for r, q in G.items():
                es = Y.T.KL[k.s.kl(r)]['es']; bek = {es.get(no, no): n for no, n in q['bacak'].items() if n != 'NC'}; var = {}
                for p in k.P[r]:
                    if p[1]: self.assertEqual(var.setdefault(p[0], p[1]), p[1], (r, p[0]))
                self.assertEqual(var, bek, r); self.assertEqual(k.F[r][2], 'B.Cu' if k.yer[r][3] else 'F.Cu', r)

    def test_netlist_pim_pim(self):
        """Dışarı çıkan her fişin her pimi netlist.json ile: karttaki pedin ağı = netlist hattı."""
        say = 0
        for ad, k in self.her():
            for ref, L in UC[ad].items():
                for f, u in L:
                    pim = NET[f][u]['pimler']; self.assertEqual(NET[f]['pim'], len(pim)); ped = {}
                    for p in k.P[ref]:
                        if p[0]: ped[p[0]] = p[1]
                    for p in pim: no = '3' if ad == 'PARK' and p['no'] == 4 else str(p['no']); self.assertEqual(ped.get(no, '') if ad == 'PARK' else ped.pop(no, ''), kart_agi(ad, ref, p), (ad, ref, f, p['no'])); say += 1
                    if ad != 'PARK': self.assertEqual({a for a in ped.values() if a}, set(), (ref, f))      # ön ve arka parkta bir fiş iki sensöre gider: 1–2 ortak, 3 ve 4 ayrı sensörün HAT ucu
        self.assertEqual(say, 4 * 3 + 2 * (4 + 3) + 2 * (8 + 4 + 3) + 12 + 19 + 2 * 8 + 8 + 5 + 4 + (13 + 2 + 8 + 4 + 4) + 8 + 4 + 4)

    def test_devre_dosyalari_taze(self):
        d = oku(EL, 'modul', 'modul_devre.net.json'); K = D.kartlar(); self.assertEqual(set(d), set(K)); self.assertEqual(D.denetle(), [])
        for ad, k in K.items(): self.assertEqual(d[ad]['parca'], json.loads(json.dumps(k.P)), ad); self.assertEqual(d[ad]['ag'], {a: ['%s-%s' % x for x in L] for a, L in k.aglar().items()}, ad)
        with open(os.path.join(EL, 'modul', 'modul_devre.csv')) as f: L = list(csv.DictReader(f))
        for ad, k in K.items(): self.assertEqual(sorted(r for q in L if q['kart'] == ad for r in q['yerler'].split()), sorted(k.P), ad)

    def test_denetim_bozugu_gorur(self):
        n = copy.deepcopy(BD.oku_netlist()); F = {f['ad']: f for f in n['fisler']}; p = F['F_EK']['a']['pimler']; p[2]['hat'], p[6]['hat'] = p[6]['hat'], p[2]['hat']; self.assertEqual(len(D.denetle(n)), 2)
        n = copy.deepcopy(BD.oku_netlist()); F = {f['ad']: f for f in n['fisler']}; F['F_E5']['b']['pimler'][2]['hat'] = 'AIM'; F['F_E5']['a']['pimler'][0]['i_max'] = .05; self.assertEqual({q.split()[0] for q in D.denetle(n)}, {'FARK', 'AKIM'})

    def test_olcu(self):
        n = BD.oku_netlist()['kartlar']; bek = {'PARK': (15, 15, .8), 'MODUL': (34, 22, 1.6), 'KAM_UST': (14.8, 11.8, 1.6)}
        for ad, k in self.her():
            en, boy, kal = bek.get(ad) or n['MOTOR_KART' if ad == 'MOTOR' else ad]['olcu_mm']; X, Y_ = [], []
            for q in bul(k.b, 'gr_line') + bul(k.b, 'gr_circle'):
                if bir(q, 'layer')[1] != 'Edge.Cuts': continue
                if q[0] == 'gr_circle': (x, y), (x1, y1) = nokta(q, 'center'), nokta(q, 'end'); r = math.dist((x, y), (x1, y1)); X += [x - r, x + r]; Y_ += [y - r, y + r]
                else: X += [nokta(q, u)[0] for u in ('start', 'end')]; Y_ += [nokta(q, u)[1] for u in ('start', 'end')]
            for a, b in zip((min(X), max(X), min(Y_), max(Y_)), (0, en, 0, boy)): self.assertAlmostEqual(a, b, 3)
            self.assertAlmostEqual(float(bir(bir(k.b, 'general'), 'thickness')[1]), kal, 3); self.assertEqual([tuple(np.round(k.F['H%d' % i][:2], 3)) for i in range(1, len(k.s.VIDA) + 1)], [tuple(np.round(v, 3)) for v in k.s.VIDA])
            self.assertEqual({q[1] for q in k.iz} - ({0, 2, 3} if k.s.KATLAR == 4 else {0, 3}), set()); self.assertEqual(len(re.findall(rb'"[^"]*\.Cu" signal', k.ham)), 4 if ad == 'PARK' or ad[:3] == 'KAM' else 2)

    def test_burun_zone_f_ustune_oturur(self):
        """X9'un on iki pimi ve üç dikme deliği ZONE_F'nin KiCad kartındaki yerlerin tam üstünde; X9 altta. USB'nin 5 V'u araca gitmez."""
        F, k = TB.Oku('F'), self.K['BURUN']; kay = lambda x, y: (x - 5, y - 7.5)
        for p in F.P['X9']: self.assertLess(math.dist(kay(*p[2:4]), k.ped('X9', p[0])[2:4]), .02, p[0]); a, b = p[1], k.ped('X9', p[0])[1]; self.assertEqual(a.replace('NC', ''), b, p[0])
        H = [v[:2] for r, v in F.F.items() if re.match(r'H\d', r)]
        for v in k.s.VIDA: self.assertLess(min(math.dist(kay(*q), v) for q in H), .02)
        self.assertEqual(k.F['X9'][2], 'B.Cu'); self.assertNotIn('VBUS', {p[1] for p in k.P['X9']}); self.assertEqual({r for r in k.P if 'VBUS' in {p[1] for p in k.P[r]}}, {'J_USB', 'U1', 'C2'})

    def test_park(self):
        """Ön yüzde yalnız dönüştürücü; 1. iç kat kesintisiz toprak; kuyruk pedi modeldeki yerinde."""
        k = self.K['PARK']; self.assertEqual({r for r, v in k.F.items() if v[2] == 'F.Cu'}, {'BZ1'}); self.assertEqual({n for n, kat, _ in k.dolgu if kat == 1}, {'GND'}); self.assertLess(math.dist(k.ped('J1', '2')[2:4], (7.5, 3.3)), 1.3)
        for r in k.P:
            for p in k.P[r]: self.assertLess(math.dist(p[2:4], (7.5, 7.5)), 7.2, r)

    def test_port(self):
        """Şarj eksisi ile LED toprağı ayrı; 3 A'lik iki hat planlı alandan gider; LED halkası zinciri sırayla."""
        k = self.K['PORT']; self.assertTrue({'CHG_N', 'GND'} <= k.aglar); self.assertFalse([r for r in k.P if {'CHG_N', 'GND'} <= {p[1] for p in k.P[r]}]); self.assertEqual(sum(p[1] == 'CHG_P' for p in k.P['PORT_FIS']), 2); self.assertEqual(sum(p[1] == 'CHG_N' for p in k.P['PORT_FIS']), 2)
        self.assertTrue({'CHG_P', 'CHG_N'} <= {n for n, _, _ in k.dolgu})
        for i in range(1, 8): self.assertEqual(k.ped('LD%d' % i, '1')[1], k.ped('LD%d' % (i + 1), '3')[1])

    def test_en_ve_aralik(self):
        """KiCad'den bağımsız: en ince yol, delik, ayrı ağların arası."""
        for ad, k in self.her():
            yo, ar, vi, ma = k.s.KURAL; self.assertGreaterEqual(min(q[6] for q in k.iz), yo); self.assertEqual({q[3:] for q in k.delik}, {(vi, ma)}); n = {a: i for i, a in enumerate(sorted(k.aglar))}
            for kat in range(4):
                q = np.array([(n[s[0]], *s[2:]) for s in k.iz if s[1] == kat] + [(n[v[0]], v[1], v[2], v[1], v[2], v[3]) for v in k.delik]); i, j = np.nonzero(np.triu(q[:, None, 0] != q[None, :, 0], 1))
                self.assertGreaterEqual((parca_parca(q[i, 1:3], q[i, 3:5], q[j, 1:3], q[j, 3:5]) - (q[i, 5] + q[j, 5]) / 2).min(), ar - .0005, 'kat %d' % kat)
        self.assertEqual({ad for ad in Y.ADLAR if Y.kart(ad).KURAL != (.2, .2, .6, .3)}, {'PARK'})

    def test_kural_denetimi_taze(self):
        for ad, k in self.her():
            d = oku(BU, k.ad + '_drc.json'); self.assertEqual((d['hata'], d['baglanmamis'], d['hatalar']), (0, 0, [])); self.assertEqual(set(d['uyari']) - {'silk_edge_clearance'}, set()); pro = open(os.path.join(BU, k.ad + '.kicad_pro'), 'rb').read()
            self.assertEqual(d['kart_sha256'], hashlib.sha256(k.ham).hexdigest(), 'modul_hepsi.py yeniden koşulmalı'); self.assertEqual(d['kural_sha256'], hashlib.sha256(pro).hexdigest()); S = json.loads(pro)['board']['design_settings']; R = S['rules']; yo, ar, vi, ma = k.s.KURAL
            self.assertEqual((R['min_track_width'], R['min_clearance'], R['min_via_diameter'], R['min_through_hole_diameter']), (yo, ar, vi, ma)); self.assertGreaterEqual(R['min_resolved_spokes'], 2); self.assertGreaterEqual(R['min_hole_clearance'], .25); self.assertEqual(S.get('drc_exclusions', []), [])
            for q in ('clearance', 'shorting_items', 'unconnected_items', 'courtyards_overlap', 'tracks_crossing', 'hole_clearance', 'copper_edge_clearance', 'starved_thermal'): self.assertEqual(S['rule_severities'][q], 'error', q)
            for y in ('on', 'arka'): self.assertGreater(os.path.getsize(os.path.join(BU, '%s_%s.png' % (k.ad, y))), 5000)

    def test_akim(self):
        """akim.json: 1 oz bakırda yoğunluk ≤ 2,5 A/mm, delik başına ≤ 1,6 A (eşik (T)); yükler netlist bütçesi."""
        A = oku(BU, 'akim.json'); self.assertEqual(set(A), {'PORT', 'YAN_L', 'YAN_R', 'MODUL', 'MOTOR', 'KAM_FIS', 'KAM_YUVA', 'KAM_UST'}); say = 0
        for ad, L in A.items():
            for r in L: self.assertLess(r['dis'][0], 2.5, (ad, r['ag'])); self.assertLess(r['delik'][0], 1.6, (ad, r['ag'])); self.assertLess(max(r['mV'].values()), 25); say += 1
        self.assertEqual(say, 26); self.assertEqual({r['ag'] for r in A['KAM_FIS']}, {'VBAT_PI', 'SW', 'V5_KAM', 'V5_SAG', 'V5_ARKA', 'GND'}); p = {q['hat']: q for q in NET['X5']['b']['pimler']}; self.assertEqual({r['ag']: sum(r['yuk'].values()) for r in A['PORT']}, {h: p[h]['i_max'] for h in ('CHG_P', 'CHG_N', 'BAL_BP', 'BAL_B2', 'BAL_B1', 'BAL_BN')})

    def test_motor(self):
        """Gaz hattı karttan düz geçer ve kendi toprağına çekilidir; ESC'nin BEC artısı yalnız 100 kΩ'a değer; ESC sinyal toprağı kart toprağına değmez; ADS1115 0x49'da."""
        P = D.motor().P; de = lambda ag: {(r, q['deger']) for r, q in P.items() if ag in q['bacak'].values()}
        self.assertEqual({d for _, d in de('ESC_BEC')}, {'NF 1x5 yatık', '100k'}); self.assertEqual({d for _, d in de('ESC_PWM')}, {'NF 1x5 yatık', 'SM08B-GHS-TB', '10k'}); self.assertFalse([r for r, q in P.items() if r[0] not in 'JK' and {'ESC_SG', 'GND'} <= set(q['bacak'].values())])
        self.assertEqual(P['U1']['bacak']['1'], 'V3_ANA'); self.assertLess(7.4 * 75 / 175, 3.3)
        n = copy.deepcopy(BD.oku_netlist()); F = {f['ad']: f for f in n['fisler']}; F['K_MOTOR']['b']['pimler'][6]['hat'] = 'HALL'; self.assertIn('FARK K_MOTOR', ' '.join(D.denetle(n)))

    def test_kamera_kartlari(self):
        """USB çiftleri yalnız dış yüzde ve kesintisiz toprağın üstünde, iki tel arası fark ≤ 10 mm (12 Mb/s–480 Mb/s'de ≤ 0,07 ns); iki kart arası telin iki ucu aynı sırada; arka vidalar modeldeki aralıkta."""
        for ad in ('KAM_FIS', 'KAM_YUVA', 'KAM_UST'):
            k = self.K[ad]; self.assertIn('GND', {n for n, kat, _ in k.dolgu if kat == 1}); self.assertFalse([q for q in k.iz if q[1] == 1]); boy = {}
            for q in k.iz:
                if re.search('_D[PN]$', q[0]): self.assertIn(q[1], (0, 3), q); boy[q[0]] = boy.get(q[0], 0) + math.dist(q[2:4], q[4:6])
            self.assertFalse([v for v in k.delik if re.search('_D[PN]$', v[0])]); C = {a[:-3] for a in boy}; self.assertEqual(C, {'KAM_FIS': {'ON', 'SOL', 'SAG', 'ARKA'}}.get(ad, {'ON', 'SOL'}))
            for c in C: self.assertLess(abs(boy[c + '_DP'] - boy[c + '_DN']), 10, (ad, c)); self.assertLess(max(boy[c + '_DP'], boy[c + '_DN']), 25, (ad, c))
        K = D.kartlar(); self.assertEqual(K['KAM_YUVA'].P['J_UST']['bacak'], K['KAM_UST'].P['J_ALT']['bacak'])

    def test_ir(self):
        c = D.ir_hesap(); self.assertLess(c['toplam'], NET['F_E5']['a']['pimler'][0]['i_max']); self.assertLess(c['ir'], .1); k = D.ir(); self.assertEqual({q['bacak']['2'] for r, q in k.P.items() if r[0] == 'Q'}, {'GND'})
        for g in ('IR_TX', 'AIM'): self.assertTrue(any(q['deger'] == '100k' and set(q['bacak'].values()) == {g, 'GND'} for q in k.P.values()), g)


if __name__ == '__main__': unittest.main()
