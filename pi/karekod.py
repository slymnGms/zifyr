"""Küçük kare kod (QR, ISO/IEC 18004) üreteci: bayt kipi, M düzeltme düzeyi, sürüm 1–10 (en çok 213 bayt).
Araçta internet ve ek paket olmadan davet bağlantısını çizmek için. Kod gizlilik sağlamaz, yalnız bağlantıyı taşır."""

# sürüm: (blok başına düzeltme sözcüğü, [blokların veri sözcüğü sayısı]) — M düzeyi
_M = {1: (10, [16]), 2: (16, [28]), 3: (26, [44]), 4: (18, [32] * 2), 5: (24, [43] * 2), 6: (16, [27] * 4), 7: (18, [31] * 4),
      8: (22, [38] * 2 + [39] * 2), 9: (22, [36] * 3 + [37] * 2), 10: (26, [43] * 4 + [44])}
_HIZA = {1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34], 7: [6, 22, 38], 8: [6, 24, 42], 9: [6, 26, 46], 10: [6, 28, 50]}
_MASKE = [lambda y, x: (y + x) % 2 == 0, lambda y, x: y % 2 == 0, lambda y, x: x % 3 == 0, lambda y, x: (y + x) % 3 == 0,
          lambda y, x: (y // 2 + x // 3) % 2 == 0, lambda y, x: y * x % 2 + y * x % 3 == 0,
          lambda y, x: (y * x % 2 + y * x % 3) % 2 == 0, lambda y, x: ((y + x) % 2 + y * x % 3) % 2 == 0]
_US, _LOG = [0] * 512, [0] * 256
_x = 1
for _i in range(255):
    _US[_i] = _US[_i + 255] = _x
    _LOG[_x] = _i
    _x = _x << 1 ^ (0x11D if _x & 0x80 else 0)


def _duzelt(veri, n):
    """Reed-Solomon artığı."""
    g = [1]
    for i in range(n):
        g = [a ^ b for a, b in zip(g + [0], [0] + [_US[_LOG[c] + i] if c else 0 for c in g])]
    r = [0] * n
    for b in veri:
        k = b ^ r[0]
        r = r[1:] + [0]
        if k:
            r = [v ^ (_US[_LOG[k] + _LOG[c]] if c else 0) for v, c in zip(r, g[1:])]
    return r


def _bch(deger, uretec, n):
    r = deger << n
    while r.bit_length() > n:
        r ^= uretec << r.bit_length() - n - 1
    return deger << n | r


def _sozcukler(veri, s):
    ec, blok = _M[s]
    toplam = sum(blok)
    bit = "0100" + format(len(veri), "016b" if s > 9 else "08b") + "".join(format(b, "08b") for b in veri)
    bit += "0" * min(4, toplam * 8 - len(bit))
    bit += "0" * (-len(bit) % 8)
    d = [int(bit[i:i + 8], 2) for i in range(0, len(bit), 8)]
    d += [0xEC if i % 2 == 0 else 0x11 for i in range(toplam - len(d))]
    parca, i = [], 0
    for n in blok:
        parca.append(d[i:i + n])
        i += n
    duz = [_duzelt(p, ec) for p in parca]
    return [p[k] for k in range(max(blok)) for p in parca if k < len(p)] + [q[k] for k in range(ec) for q in duz]


def _ceza(m):
    n, c = len(m), 0
    for hat in list(m) + [list(k) for k in zip(*m)]:
        seri = 1
        for a, b in zip(hat, hat[1:] + [None]):
            if a == b:
                seri += 1
            else:
                c += seri - 2 if seri >= 5 else 0
                seri = 1
        s = "".join("1" if v else "0" for v in hat)
        for desen in ("10111010000", "00001011101"):
            c += 40 * sum(s.startswith(desen, i) for i in range(n - 10))
    c += 3 * sum(m[y][x] == m[y][x + 1] == m[y + 1][x] == m[y + 1][x + 1] for y in range(n - 1) for x in range(n - 1))
    return c + 10 * int(abs(sum(map(sum, m)) * 20 - n * n * 10) / (n * n))


def kare(metin):
    """Metnin modül tablosu: satır listesi, True koyu."""
    veri = metin.encode("utf-8")
    s = next((k for k, (_, b) in _M.items() if len(veri) * 8 + (20 if k > 9 else 12) <= sum(b) * 8), None)
    if s is None:
        raise ValueError("bağlantı kare koda sığmıyor")
    n = 17 + 4 * s
    m = [[None] * n for _ in range(n)]

    def koy(y, x, v):
        if 0 <= y < n and 0 <= x < n:
            m[y][x] = bool(v)

    for oy, ox in ((3, 3), (3, n - 4), (n - 4, 3)):                      # köşe desenleri ve boşlukları
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                koy(oy + dy, ox + dx, max(abs(dy), abs(dx)) not in (2, 4))
    for oy in _HIZA[s]:
        for ox in _HIZA[s]:
            if m[oy][ox] is None:
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        koy(oy + dy, ox + dx, max(abs(dy), abs(dx)) != 1)
    for i in range(8, n - 8):
        for y, x in ((6, i), (i, 6)):
            if m[y][x] is None:
                koy(y, x, i % 2 == 0)
    if s >= 7:
        v = _bch(s, 0x1F25, 12)
        for i in range(18):
            koy(n - 11 + i % 3, i // 3, v >> i & 1)
            koy(i // 3, n - 11 + i % 3, v >> i & 1)

    def bicim(t, maske):
        v = _bch(0b00 << 3 | maske, 0x537, 10) ^ 0x5412                  # M düzeyi: 00
        for i in range(15):
            b = bool(v >> i & 1)
            t[i if i < 6 else i + 1 if i < 8 else n - 15 + i][8] = b
            t[8][n - 1 - i if i < 8 else 7 if i == 8 else 14 - i] = b
        t[n - 8][8] = True

    bicim(m, 0)                                                          # yer ayır
    bitler = [w >> k & 1 for w in _sozcukler(veri, s) for k in range(7, -1, -1)]
    yerler, x, yukari = [], n - 1, True
    while x > 0:
        x -= x == 6
        for y in (range(n - 1, -1, -1) if yukari else range(n)):
            yerler += [(y, k) for k in (x, x - 1) if m[y][k] is None]
        x, yukari = x - 2, not yukari
    bitler += [0] * (len(yerler) - len(bitler))
    en = None
    for no, f in enumerate(_MASKE):
        t = [list(r) for r in m]
        for (y, x), b in zip(yerler, bitler):
            t[y][x] = bool(b) ^ f(y, x)
        bicim(t, no)
        c = _ceza(t)
        if en is None or c < en[0]:
            en = (c, t)
    return en[1]


def svg(metin, bosluk=4):
    m = kare(metin)
    n = len(m) + 2 * bosluk
    d = "".join(f"M{x + bosluk} {y + bosluk}h1v1h-1z" for y, r in enumerate(m) for x, v in enumerate(r) if v)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" shape-rendering="crispEdges">'
            f'<path fill="#f4f6f8" d="M0 0h{n}v{n}H0z"/><path fill="#0a0b0d" d="{d}"/></svg>')
