"""BEYİN KARTI baskısı: ../../bolge/kicad/bolge_tarz.py'nin bu karta ayarlı kopyası (parça adları, fiş yazıları, Zifyr imzası) + pil fişinin artı / eksi işareti. beyin_kart.py çağırır."""
import math
import beyin_yer
B = beyin_yer.kopya('bolge_tarz'); FX, FY, FR = beyin_yer.FAN
B.YAZI['B'] = {'J_PIL': 'PIL 2S-4S', 'J_ESC': 'ESC', 'J_YON': 'YON', 'J_LAMBA': 'LAMBA', 'J_EK': 'EK', 'LD1': '5V', 'F1': 'F1 5A', 'F2': 'F2 1A', 'JP1': 'JP1', 'J_SERVIS': 'J_SERVIS', 'U1': 'U1 POLOLU 5571', 'J_PI': 'J_PI'}
_e = [math.sqrt(max(0, (FR + .5) ** 2 - y * y)) for y in range(-13, 13)]
B.AYRI['B'] = [(FX - w, FY + i - 13, FX + w, FY + i - 12) for i, w in enumerate(_e) if w] + [beyin_yer.s.IMZA] + beyin_yer.s.ADK      # fan deliğinin üstüne yazı gelmez
B.YER['B'] = ((.85, .865), (3.2, 47.5, 53.0)); _engel = B.Z.engel


def engel(b, alt, delik=False):
    o = _engel(b, alt, delik); o.BooleanAdd(B.Z.cokgen([(FX + (FR + .6) * math.cos(t * math.pi / 32), FY + (FR + .6) * math.sin(t * math.pi / 32)) for t in range(64)])); return o


def isle(b, s, yer):
    B.Z.engel = engel; B.isle(b, s, {r: q for r, q in yer.items() if r not in ('K_RST', 'K_BOOT', 'LD2')})      # bu üçünün yazısı aşağıda
    for m, x in (('-', 2.2), ('+', 7.1)): b.Add(B.yaz(b, m, x, 9.4, 1.4))
    for m, (x, y, a) in beyin_yer.s.AD.items(): q = B.yaz(b, m, x, y, 1.1); q.SetTextAngleDegrees(a); b.Add(q)
