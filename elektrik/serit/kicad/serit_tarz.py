"""PI ŞERİDİ baskısı: ../../bolge/kicad/bolge_tarz.py'nin bu karta ayarlı kopyası (parça adları, Zifyr imzası). serit_kart.py çağırır."""
import serit_yer as Y
B = Y.kopya('bolge_tarz'); _n = (Y.D.AYAK - .7, Y.D.BANT - .7, Y.s.EN + 1, Y.s.BOY + 1)
B.YAZI['S'] = {'K_BEYIN': 'K_BEYIN ANA KART', 'LD1': '5V', 'J_PI': 'J_PI'}
B.AYRI['S'] = [_n, (52.2, 6.6, 64.4, 12.4)]                                  # L'nin boş köşesine ve imzanın yerine parça adı yazılmaz
B.YER['S'] = ((.86, .32), (54.0, 7.0, 12.2)); _engel = B.Z.engel


def engel(b, alt, delik=False): o = _engel(b, alt, delik); o.BooleanAdd(B.Z.cokgen([(_n[0], _n[1]), (_n[2], _n[1]), (_n[2], _n[3]), (_n[0], _n[3])])); return o


def isle(b, s, yer): B.Z.engel = engel; B.isle(b, s, yer)
