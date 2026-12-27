"""Modül kartlarının baskısı: ../../bolge/kicad/bolge_tarz.py'nin bu kartlara ayarlı kopyası (parça adları, Zifyr imzası, hız çizgileri). modul_kart.py çağırır; yalnız beyaz baskı."""
import pcbnew as pn
import modul_yer as Y
B = Y.kopya('bolge_tarz'); B.cizgiler_asil = B.cizgiler
AD = {'PARK': 'PARK', 'YAN_L': 'YAN SOL', 'YAN_R': 'YAN SAĞ', 'BURUN': 'BURUN', 'PORT': 'ŞARJ PORTU', 'MODUL': 'MODÜL'}
B.YAZI.update({'PARK': {'J1': 'V+ G IO', 'TP_SWD': 'SWD'}, 'YAN_L': {'X3L': 'X3L ANA KART', 'YL_P1': 'P1 ÖN PARK', 'YL_P2': 'P2 ARKA PARK', 'YL_LED': '5V G D'}, 'YAN_R': {'X3R': 'X3R ANA KART', 'YR_P1': 'P1 ARKA PARK', 'YR_P2': 'P2 ÖN PARK', 'YR_LED': 'D G 5V'},
               'BURUN': {'X9': 'X9', 'J_USB': 'USB TEŞHİS', 'J_OLED': 'EKRAN', 'J_DUGME': 'DÜĞME'}, 'PORT': {'X5': 'X5 ANA KART', 'R_HALKA': '5V G D'}, 'MODUL': {'J_EK': '5V G SDA SCL TX RX', 'J_MOD': '3V3 G SDA SCL TX RX 5V', 'TP_WP': 'WP G 3V3'}})
YER = {'PARK': ((.5, .5), None), 'YAN_L': ((.5, .3), (19.0, 9.6, 11.4)), 'YAN_R': ((.5, .3), (19.0, 9.6, 11.4)), 'BURUN': ((.23, .33), (12, 14, 22)), 'PORT': ((.5, .3), (20, 17.6, 22.6)), 'MODUL': ((.8, .5), (25, 14, 18))}


def isle(b, s, yer):
    for q in (B.AYRI, B.KENAR_YAZI): q.setdefault(s.z, [])
    B.YER[s.z] = YER[s.z]; asil = B.cizgiler_asil; ad, s.ad = s.ad, AD[s.ad]
    B.cizgiler = (lambda x, u, a: [(w, q) for w, q in asil(x, u, a) if w >= B.Z.INCE])
    if YER[s.z][1] is None: B.YER[s.z] = (YER[s.z][0], (0, 0, 0)); B.cizgiler = lambda *a: []
    try: B.isle(b, s, yer)
    finally: s.ad = ad
    if s.z != 'PARK': return
    for f in b.GetFootprints(): f.Reference().SetVisible(False)               # Ø15: adlara yer yok, montaj çizimi yerleşim dosyasındadır; yalnız V+ pedi işaretli
    for q in [q for q in b.GetDrawings() if isinstance(q, pn.PCB_TEXT)]: b.Remove(q)
    x, y = yer['J1'][:2]; q = pn.PCB_TEXT(b); q.SetText('+'); q.SetLayer(pn.B_SilkS); q.SetTextSize(pn.VECTOR2I(pn.FromMM(.9), pn.FromMM(.9))); q.SetTextThickness(pn.FromMM(.15)); q.SetMirrored(True); q.SetPosition(pn.VECTOR2I(pn.FromMM(100 + x + 2.7), pn.FromMM(50 + y - .65))); b.Add(q)
