"""ANA KART: devre netlist.json ve pinler.h ile tutuyor mu, güvenli durum dirençlerle sağlanıyor mu, denetim gerçekten hata yakalıyor mu."""
import contextlib, json, os, sys, unittest
BU = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BU, 'ana'))
import ana_devre as A


@contextlib.contextmanager
def boz(ref, **k):
    """Bir parçanın bacaklarını ('b1' → '1') ya da değerini geçici değiştirir."""
    q = A.P[ref]; eski = dict(q, bacak=dict(q['bacak'])); q['bacak'] = dict(q['bacak'])
    for a, v in k.items():
        if a == 'deger': q['deger'] = v
        else: q['bacak'][a[1:].replace('_', '-')] = v
    try: yield
    finally: q.update(eski)


def direnc(ag, ray, deger):
    return next(r for r, q in A.P.items() if r[0] == 'R' and q['deger'] == deger and set(q['bacak'].values()) == {ag, ray})


class Devre(unittest.TestCase):
    def yakala(self, metin, hatalar):
        self.assertTrue(any(metin in h for h in hatalar), (metin, hatalar))

    def test_temiz(self):
        self.assertEqual(A.denetle(), [])

    def test_guvenli_durumlar(self):
        self.assertEqual(A.durumlar()[0], [])

    def test_isi_modulu_teli_x6_gozunden(self):
        with open(os.path.join(BU, 'netlist.json'), encoding='utf-8') as c: nl = json.load(c)
        a = dict(kart='ANA', pimler=[dict(no=i, hat=h) for i, h in enumerate(('GND', 'V3_ANA', 'SDA', 'SCL'), 1)], ayrilir=dict(fis='X6', pim=[3, 5, 6, 7])); nl['fisler'].append(dict(ad='X6_ISI', a=a, b={}))      # bugün bu kartta ayrılan tel yok; kural örnek kayıtla sınanır
        self.assertEqual([A.P['X6']['bacak'][str(g)] for g in a['ayrilir']['pim']], ['GND', 'V3_X6', 'SDA_X', 'SCL_X'])      # hatların korumalı uçları: akım sınırlayıcı ve 100 Ω ardında
        a['ayrilir']['pim'] = [3, 5, 7, 6]; self.yakala('FARK X6_ISI-3: burada X6-7 SCL', A.denetle(nl=nl))      # SDA ile SCL yer değişti
        a['ayrilir']['pim'] = [1, 5, 6, 7]; self.yakala('FARK X6_ISI-1: burada X6-1 VBAT_FAN', A.denetle(nl=nl))  # toprak yerine 12 V
        a['ayrilir']['pim'] = [3, 5, 6]; self.yakala('AYRILIR X6_ISI', A.denetle(nl=nl))

    def test_yanlis_fis_bacagi(self):
        with boz('X0', b5='SCL'): self.yakala('X0-5', A.denetle())

    def test_yanlis_sigorta_cikisi(self):
        with boz('F5', b2='VBAT_R'): self.yakala('FARK F5', A.denetle())

    def test_degisen_gpio(self):
        self.yakala('pinler.h: ESC', A.denetle(pin={**A.pinler(), 'ESC': 38}))

    def test_yasak_gpio(self):
        for g in (0, 3, 45, 46):
            with boz('U1', **{'b' + A.PAD[g].replace('-', '_'): 'HALL_IO'}): self.yakala('GPIO %d kullanılamaz' % g, A.denetle())

    def test_beslemesiz_yonga(self):
        with boz('U4', b3='CANH'): self.yakala('beslemesiz yonga: U4', A.denetle())

    def test_bosta_giris(self):
        with boz('U2', b12='NC'): self.yakala('boşta giriş: U2-12', A.denetle())
        with boz(direnc('ESC_3V', 'GND', '10k'), deger='DNP 10k'): self.yakala('boşta giriş: U3-5', A.denetle())

    def test_eksik_direnc_guvenli_durumu_bozar(self):
        for ag, ray, d in (('OE_N', 'V3_ANA', '10k'), ('KALP_OK', 'GND', '100k')):
            with boz(direnc(ag, ray, d), deger='DNP'):
                self.assertTrue(A.durumlar()[0] or A.denetle(), ag)

    def test_bekci_koprusu_guvenligi_bozar(self):
        with boz('Q1', b1='V3_ANA'): self.yakala('ESP32 takıldı', A.durumlar()[0])

    def test_sarj_kilidi_atlanirsa(self):
        with boz('Q2', b1='V3_ANA'): self.yakala('şarj fişi takılı', A.durumlar()[0])

    def test_tani_isiklari(self):
        led = {tuple(q['bacak'].values()): r for r, q in A.P.items() if r.startswith('LD')}
        def uclar(r):                                                       # (dirençten önceki ağ, katot)
            a, k = A.P[r]['bacak']['1'], A.P[r]['bacak']['2']
            return next(b['bacak']['1'] for x, b in A.P.items() if x[0] == 'R' and b['bacak'].get('2') == a), k
        hepsi = {uclar(r) for r in led.values()}
        sigorta = {tuple(A.P[f]['bacak'].values()) for f in A.P if A.P[f]['kilif'] == 'KEY3568'}
        self.assertEqual(len(sigorta), 5)
        self.assertEqual(hepsi, sigorta | {('VBAT', 'GND'), ('V5_M', 'GND'), ('V3_ANA', 'GND'), ('V3_ANA', 'CAN_RX'), ('V3_ANA', 'KALP_Q')})

    def test_pi_seridi_hatlari(self):
        """K_BEYIN: UART0, EN ve BOOT yalnız 1 kΩ üzerinden; eski yol (K_PI, modülün USB'si) yerinde. Bozulunca yakalanır."""
        self.assertEqual([A.P['U1']['bacak'][b] for b in ('J3-3', 'J3-2', 'J1-3', A.PAD[0])], ['ESP_RXD0', 'ESP_TXD0', 'ESP_EN', 'ESP_BOOT'])
        self.assertEqual(A.P['K_PI']['bacak'], {'1': 'VBAT_PI', '2': 'GND'})
        self.assertEqual({A.P['U1']['bacak'][A.PAD[g]] for g in (19, 20)}, {'USB_ESP_DN', 'USB_ESP_DP'})
        with boz('U1', bJ3_3='KB_TX'): self.yakala('şerit hattı: ESP_RXD0', A.denetle())                    # dirençsiz
        with boz('K_BEYIN', b2='KB_RX', b3='KB_TX'): self.yakala('FARK K_BEYIN-2', A.denetle())           # TX / RX çapraz
        with boz('R167', deger='0'): self.yakala('şerit hattı: ESP_BOOT', A.denetle())
        with boz('R168', b2='GND'): self.yakala('şerit hattı: ESP_RXD0', A.denetle())                       # yukarı çekme aşağı dönmüş
        with boz('U1', bJ3_14='SDA'): self.yakala('GPIO 0 kullanılamaz', A.denetle())

    def test_sigiyor(self):
        import ana_yer as Y
        self.assertEqual(Y.yerlestir()[1], [])


class Deneme(unittest.TestCase):
    def test_pinler_yazilimla_ayni(self):
        p = A.pinler(); bek = {'CAN_TX': 'CTX', 'CAN_RX': 'CRX', 'DRIVE_EN': 'OE̅', 'STEER': 'servo sinyali', 'ESC': 'ESC sinyali', 'SDA': 'SDA', 'SCL': 'SCL', 'HALL': 'hall', 'GNSS_RX': 'GPS TX', 'GNSS_TX': 'GPS RX', 'CHG_PRESENT': 'boş', 'KILL': 'boş', 'NTC0': 'boş', 'NTC1': 'boş', 'ESTOP': 'boş'}
        t = {g: n for g, n, _ in A.DENEME if isinstance(g, int)}
        self.assertEqual(set(t), {p[k] for k in bek})
        for k, metin in bek.items(): self.assertIn(metin, t[p[k]], k)

    def test_belge_tablosu_guncel(self):
        with open(os.path.join(BU, 'ana-kart-sema.md'), encoding='utf-8') as f: self.assertIn(A.deneme_tablosu(), f.read())


if __name__ == '__main__':
    unittest.main()
