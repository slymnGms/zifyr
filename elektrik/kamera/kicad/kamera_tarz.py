"""KAMERA KARTI baskısı: ../../bolge/kicad/bolge_tarz.py'nin bu karta ayarlı kopyası (parça adları, Zifyr imzası). kamera_kart.py çağırır."""
import kamera_yer as Y
B = Y.kopya('bolge_tarz')
B.YAZI['K'] = {'J_GUC': '12V', 'J_PI': 'PI', 'LD1': '5V'}
B.AYRI['K'] = []; B.KENAR_YAZI['K'] = [(m, x, 26.3, 90) for m, x in (('ÖN+YAN', 24.75), ('ARKA', 26.2))]; B.YER['K'] = ((.95, .45), (0, 0, 0)); B.cizgiler = lambda *a: []


_yaz = B.yaz; B.yaz = lambda b, m, x, y, boy, *a: _yaz(b, m, x, y, .8 if boy == 1.2 and y == 26.3 else boy, *a)


def isle(b, s, yer): B.isle(b, s, yer)
