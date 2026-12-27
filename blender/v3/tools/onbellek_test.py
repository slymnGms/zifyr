"""Kesim onbellegi dogru gecersiz kaliyor mu. Kullanim: Blender -b --factory-startup -P tools/onbellek_test.py   (birkac saniye; gecici klasorde calisir)
Asil olcut ayri: onbellekli ve onbelleksiz tam derlemenin ayni ag ve ayni anchors vermesi (gercek.md, Onbellek)."""
import dis
import inspect
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import types

YER = tempfile.mkdtemp(prefix='zifyr-onbellek-test-')
os.environ['BAT_ONBELLEK'] = YER
os.environ.pop('BAT_ISCI', None)
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'), os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')]
import bpy                                                                                  # noqa: E402
import numpy as np                                                                          # noqa: E402

import siralama                                                                             # noqa: E402,F401
import bosalt as b                                                                          # noqa: E402
import onbellek as on                                                                       # noqa: E402
import yol_payi as y                                                                        # noqa: E402

HATA = []


def bekle(k, m):
    print('%-5s %s' % ('GECTI' if k else 'KALDI', m))
    if not k:
        HATA.append(m)


def kutu(m, r):
    v = np.array([[m[0] + a * r[0], m[1] + c * r[1], m[2] + d * r[2]] for a in (-1, 1) for c in (-1, 1) for d in (-1, 1)], float)
    return v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]


def ayni(p, q):
    return np.array_equal(p[0], q[0]) and [tuple(t) for t in p[1]] == [tuple(t) for t in q[1]] and list(p[2]) == list(q[2])


def say(fn, *a, **k):
    """(sonuc, hesaplandi mi)"""
    h = on._say['hesaplanan']
    u = []
    r = fn(*a[:5], u, *a[5:], **k)
    return r, on._say['hesaplanan'] > h, u


try:
    m1, m2 = bpy.data.materials.new('body'), bpy.data.materials.new('body_in')
    V, F = kutu((0, 0, 0), (2, 1, .5))
    kv, kf = kutu((.5, .1, .3), (.4, .3, .6))
    ham = {'_kes_guvenli': None, '_tamamla': None}
    for ad, fn, ek in (('_kes_guvenli', b._kes_guvenli, {}), ('_tamamla', y._tamamla, dict(pay_k=.012))):
        G = (V, F, [0] * 6, [m1, m2], [('e', 0.0, kv, kf)], 'deneme')
        r0, h0, _ = say(fn, *G, **ek)
        r1, h1, _ = say(fn, *G, **ek)
        r0b = r0 if not ek else r0b
        bekle(h0 and not h1 and ayni(r0, r1), '%s: ilk kez hesaplar, ikinci kez okur, sonuc bit bit ayni' % ad)
        # onbelleksiz islev: sarmalanan asil islev kapanistan alinir
        asil = next(c.cell_contents for c in fn.__closure__ if isinstance(c.cell_contents, types.FunctionType) and c.cell_contents.__name__ == ad)
        bekle(ayni(asil(V, F, [0] * 6, [m1, m2], [('e', 0.0, kv, kf)], [], 'deneme', **ek), r1), '%s: okunan sonuc onbelleksiz islevinkiyle ayni' % ad)
        V2, kv2 = V.copy(), kv.copy()
        V2[3, 1] = np.nextafter(V2[3, 1], 9)
        kv2[0, 2] = np.nextafter(kv2[0, 2], 9)
        for n, g in (('parcanin tek kosesi 1 bit', (V2, *G[1:])), ('kesicinin tek kosesi 1 bit', (*G[:4], [('e', 0.0, kv2, kf)], G[5])), ('yuz sirasi', (V, [F[1], F[0]] + F[2:], *G[2:])),
                     ('malzeme sirasi', (*G[:2], [0, 1, 0, 0, 0, 0], *G[3:])), ('malzeme adi', (*G[:3], [m2, m1], *G[4:])), ('kesici eklendi', (*G[:4], G[4] * 2, G[5])),
                     ('kesicinin yolu', (*G[:4], [('e', .1, kv, kf)], G[5])), ('parca adi', (*G[:5], 'baska'))):
            bekle(say(fn, *g, **ek)[1], '%s: %s degisince yeniden hesaplar' % (ad, n))
        if ek:
            bekle(say(fn, *G, pay_k=.013)[1], '%s: pay degisince yeniden hesaplar' % ad)
        # kod degisikligi: ayni islevi, kesen islevlerden birinin metni farkliyken sar
        kod = next(c.cell_contents for c in fn.__closure__ if isinstance(c.cell_contents, tuple))[3]
        gs, sira = inspect.getsource, []
        for i in range(len(kod)):
            fnler = {'_kes_guvenli': (asil, b._kes, b._sisir, b._alan, b._alan_hesap, b._hacim, b._kapali, b._mesh_ob), '_tamamla': (asil, b._kes, b._sisir, b._alan, b._alan_hesap, b._hacim, b._kapali, b._mesh_ob)}[ad]
            inspect.getsource = lambda q, i=i, fs=fnler: gs(q) + ('# x' if q is fs[i] else '')
            try:
                yeni = on.hatirla(asil, fnler)
            finally:
                inspect.getsource = gs
            sira.append(say(yeni, *G, **ek)[1])
        bekle(all(sira) and len(sira) == 8, '%s: kesen %d islevden birinin metni degisince yeniden hesaplar' % (ad, len(sira)))
        # islevlerin kullandigi modul sabitleri anahtarda degil: varsa ya anahtara ya islevin icine alinmali
        dis_ = set()
        for q in fnler:
            for t in dis.get_instructions(q):
                if t.opname.startswith('LOAD_GLOBAL') and t.argval in q.__globals__ and not isinstance(q.__globals__[t.argval], (types.ModuleType, types.FunctionType, type)):
                    dis_.add(t.argval)
        dis_ -= {'_ALAN'}                                                                    # sonucu degistirmeyen ara bellek: asagida ayrica sinanir
        bekle(not dis_, '%s: anahtara girmeyen modul sabiti yok %s' % (ad, sorted(dis_) or ''))
        cag = {n for q in fnler for n in re.findall(r'\b(?:b_\.)?(_[a-z]\w*)\(', gs(q))} - {q.__name__ for q in fnler}
        bekle(cag <= {'_sil'}, '%s: anahtara girmeyen yardimci islev yok %s' % (ad, sorted(cag)))
        # bozuk kayit
        for d, _k, ds in os.walk(YER):
            for a in ds:
                open(os.path.join(d, a), 'wb').write(b'yarim')
        r2, h2, _ = say(fn, *G, **ek)
        bekle(h2 and ayni(r0, r2), '%s: yarim kalmis kayit okunmaz, yeniden hesaplanir' % ad)

    ters = [q[::-1] for q in F]
    bekle(all(np.array_equal(b._alan(*g), b._alan_hesap(*g)) for g in ((V, F), (V, ters), (V2, F), (V, F)) for _ in (0, 1)) and not np.array_equal(b._alan(V, F), b._alan(V, ters)),
          'sisme yonu bellegi: kose, yuz ya da yon degisince baska sonuc')
    # yardimci isi kapmis: calisiyorsa sonucu beklenir, dusmusse ana surec kendisi hesaplar
    kap = tempfile.mkdtemp(prefix='zifyr-isci-')
    for d, ps_, m in ((G[:5] + ('dusen',), [subprocess.Popen(['/usr/bin/true'])], 'yardimci isi kapip dustuyse ana surec kendisi hesaplar'),
                      (G[:5] + ('calisan',), [subprocess.Popen(['/bin/sleep', '1'])], 'calisan yardimcinin kaptigi is beklenir, bitince sonuc eksiksiz')):
        on._isci.clear()
        say(b._kes_guvenli, *d)                                                             # anahtari ogren: kayit adini al, sonra sil
        son = max((os.path.join(q, a_) for q, _k, ds in os.walk(YER) for a_ in ds), key=os.path.getmtime)
        os.remove(son)
        open(os.path.join(kap, os.path.basename(son)), 'w').close()
        on._isci.update(kap=kap, ps=ps_)
        t0 = time.time()
        r3, h3, _ = say(b._kes_guvenli, *d)
        bekle(h3 and ayni(r3, r0b) and (time.time() - t0 > .7 or 'dus' in m), m)
        ps_[0].wait()
    on._isci.clear()
    shutil.rmtree(kap)

    def _sureli(v, f, mi, mats, kes, uyari, ad):
        uyari.append('x: 3 kesici sure yuzunden yeniden denetlenmedi')
        return v, f, mi
    fs = on.hatirla(_sureli, (_sureli,))
    bekle(say(fs, *G)[1] and say(fs, *G)[1], 'sure sinirina takilan sonuc saklanmaz')

    def _uyarili(v, f, mi, mats, kes, uyari, ad):
        uyari.append('x: kesim gecersiz')
        return v, f, mi
    fs = on.hatirla(_uyarili, (_uyarili,))
    bekle(say(fs, *G)[2] == say(fs, *G)[2] == ['x: kesim gecersiz'], 'uyari metni okunan kayittan da gelir')
    on.ACIK = False
    bekle(on.hatirla(_uyarili, (_uyarili,)) is _uyarili, 'BAT_ONBELLEK=0: islev sarilmaz')
except BaseException as e:                                                                  # noqa: BLE001
    import traceback
    traceback.print_exc()
    HATA.append(repr(e))
finally:
    shutil.rmtree(YER)
print('ONBELLEK TESTI: %s' % ('GECTI' if not HATA else 'KALDI, %d hata' % len(HATA)))
sys.stdout.flush()
os._exit(bool(HATA))
