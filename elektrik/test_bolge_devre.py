#!/usr/bin/env python3
"""Bölge ve modül kartlarının devresi: temiz mi, denetim gerçekten hata yakalıyor mu.   cd elektrik && python3 -B -m unittest test_bolge_devre"""
import copy, os, sys, unittest
BU = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [BU, os.path.join(BU, 'bolge')]
import bolge_devre as bd, denetim as dn, vpark_onerisi as vo


class Temiz(unittest.TestCase):
    def test_devre(self): self.assertEqual(bd.denetle(), [])
    def test_panel(self): self.assertEqual(bd.panel_denetle(bd.kartlar()), [])

    def test_oneri_uygulaninca_da_temiz(self):
        n, d = vo.uygula(bd.oku_netlist())
        self.assertEqual(vo.uygula(n)[1], [])                                  # ikinci kez bir şey değiştirmez
        self.assertEqual(bd.denetle(net=n), [])
        cevre = dn.cevre()
        for ac in (None, 'hepsi', *([k] for k in n['opsiyon'])):
            with self.subTest(ac): self.assertEqual(dn.denetle(n, ac=ac, **cevre).hata, [])

    def test_beyin_karti_pinleri_karismaz(self):
        p = bd.oku_pinler()                                                   # HAT_UART bölümü yalnız hazır kartta derlenir
        for z, q in p.items(): self.assertFalse([ad for ad in q if ad.startswith('HAT_')], z)
        self.assertIn('CAN_TX', p['ZONE_R'])

    def test_netlist_bicimi(self):
        with open(os.path.join(BU, 'netlist.json')) as c: self.assertEqual(vo.dok(bd.oku_netlist()) + '\n', c.read())

    def test_pinler(self):
        p = bd.oku_pinler()
        self.assertEqual((p['ZONE_F']['LED0'], p['ZONE_F']['PARK3'], p['ZONE_R'].get('LED3'), p['ZONE_R']['CAN_TX']), (4, 18, None, 1))      # GPIO21 yedek: halka stop zincirinde
        self.assertNotIn('LED1', p['ZONE_F'])

    def test_iki_yuz_alan(self):
        for k in bd.kartlar().values():
            top, kul = bd.alan(k)
            self.assertLess(max(top.values()) / kul, .80, k.ad)


class Bozuk(unittest.TestCase):
    """Her bozma, beklenen kodla yakalanmalı."""
    def setUp(self): self.K = bd.kartlar()

    def ara(self, kod, **k):
        h = bd.denetle(self.K, **k)
        self.assertTrue([x for x in h if x.startswith(kod)], '%s yok: %s' % (kod, h))

    def bacak(self, kart, ref, b, ag): self.K[kart].P[ref]['bacak'][b] = ag

    def test_fis_bacagi(self): self.bacak('ZONE_F', 'X1', '3', 'CANL'); self.bacak('ZONE_F', 'X1', '7', 'CANH'); self.ara('FARK ZONE_F X1')
    def test_bos_pim_bagli(self): self.bacak('PORT', 'X5', '7', 'GND'); self.ara('FARK PORT X5-7')
    def test_yan_kart(self): self.bacak('YAN_R', 'X3R', '4', 'PARK_SFR'); self.bacak('YAN_R', 'X3R', '8', 'PARK_SRR'); self.ara('FARK YAN_R')
    def test_yanlis_aile(self): self.K['ZONE_R'].P['R_P2']['deger'] = 'B3B-PH-K-S'; self.ara('AILE ZONE_R R_P2')      # 12 V'luk park fişi 5 V ailesine dönerse

    def test_genisleme_ucu(self):
        n = bd.oku_netlist(); a = next(f for f in n['fisler'] if f['ad'] == 'R_EK')['a']['pimler']
        self.assertEqual((a[4]['hat'], a[4]['kartta'], a[5]['hat']), ('BOS', 'R_EKTX', 'R_EKRX'))          # 5. gözde tel yok, kartta TX hattı var
        del a[4]['kartta']; self.ara('FARK ZONE_R R_EK-5', net=n)
        self.bacak('ZONE_F', 'F_EK', '6', 'F_EKTX'); self.ara('FARK ZONE_F F_EK-6')                        # alıcının teli TX'e düşerse
        p = bd.oku_pinler(); self.assertEqual([(p[z]['EK_SDA'], p[z]['EK_SCL'], p[z]['EK_TX'], p[z]['EK_RX']) for z in ('ZONE_F', 'ZONE_R')], [(35, 36, 37, 38), (35, 36, 37, 14)])
        self.assertFalse(bd.YASAK & {35, 36, 37, 38, 14}); p['ZONE_R']['EK_RX'] = 38; self.ara('GPIO ZONE_R: PIN_EK_RX', pinler=p)

    def test_gpio_degisti(self):
        p = bd.oku_pinler(); p['ZONE_R']['LED1'], p['ZONE_R']['LED2'] = p['ZONE_R']['LED2'], p['ZONE_R']['LED1']; self.ara('GPIO ZONE_R', pinler=p)

    def test_park_kanali_karisti(self):
        self.bacak('ZONE_F', 'U1', str(bd.ESP_GPIO[7]), 'P1_G'); self.bacak('ZONE_F', 'U1', str(bd.ESP_GPIO[8]), 'P0_G'); self.ara('GPIO ZONE_F: PIN_PARK0')

    def test_tani_isigi_koptu(self): self.bacak('ZONE_F', 'U1', str(bd.ESP_GPIO[42]), 'NC'); self.ara('GPIO ZONE_F: PIN_TANI_VERI')
    def test_tani_isiklari_karisti(self):
        p = bd.oku_pinler(); q = p['ZONE_R']; q['TANI_VERI'], q['TANI_ARIZA'] = q['TANI_ARIZA'], q['TANI_VERI']; self.ara('GPIO ZONE_R: PIN_TANI', pinler=p)

    def test_yasak_gpio(self):
        p = bd.oku_pinler(); p['ZONE_F']['LID0'] = 45; self.ara('YASAK', pinler=p)

    def test_yasak_bacak(self): self.bacak('ZONE_F', 'U1', str(bd.ESP_GPIO[46]), 'LED0_G'); self.ara('GPIO ZONE_F: GPIO46')
    def test_bosta_giris(self): self.bacak('ZONE_F', 'U3', '9', 'NC'); self.ara('BOSTA ZONE_F U3-9')

    def test_tampon_asagi_direnci(self):
        k = self.K['ZONE_R']; r = next(r for r, q in k.P.items() if q['deger'] == '100k' and 'LED2_G' in q['bacak'].values()); del k.P[r]; self.ara('BOSTA ZONE_R U3')

    def test_en_bosta(self):
        k = self.K['ZONE_F']
        for r in [r for r, q in k.P.items() if q['deger'] == '10k' and 'EN' in q['bacak'].values()] + ['J_PROG']: del k.P[r]
        self.ara('BOSTA ZONE_F U1-45')

    def test_beslemesiz(self): del self.K['ZONE_R'].P['L_U_3']; self.ara('BESLEME ZONE_R U1-3')
    def test_park_beslemesiz(self): self.bacak('PARK', 'U3', '6', 'VX'); self.ara('BESLEME PARK')
    def test_toprak(self): self.bacak('ZONE_F', 'U2', '2', 'V3_F'); self.ara('TOPRAK ZONE_F U2-2')
    def test_can_eksik(self): del self.K['ZONE_R'].P['RT1']; self.ara('CAN')
    def test_can_uc(self): self.K['YAN_L'].p('R9', '120', {1: 'CANH', 2: 'CANL'}); self.ara('CAN')
    def test_can_dizilmedi(self): self.K['ZONE_F'].P['RT1']['dnp'] = True; self.ara('CAN ZONE_F')

    def test_regulator(self):
        n = copy.deepcopy(bd.oku_netlist()); next(e for e in n['elemanlar'] if e['ad'] == 'U_5F')['v'] = 5.4; self.ara('REGULATOR U_5F', net=n)


if __name__ == '__main__':
    unittest.main()
