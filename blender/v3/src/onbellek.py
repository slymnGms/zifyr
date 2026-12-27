# -*- coding: utf-8 -*-
"""
onbellek.py - pahali kesimleri (bosalt._kes_guvenli, yol_payi._tamamla) hatirlar ve ilk kez hesaplanacaklari yardimci Blender'lara dagitir.

Anahtar, kesimin BUTUN girdisidir: kose ve yuz dizileri, kesiciler, malzeme adlari, kesen kodun metni, Blender surumu. Biri bir bit degisse yeniden
hesaplanir. Onbellek modelin parcasi degildir; klasoru silmek yalnizca sonraki derlemeyi yavaslatir.
  BAT_ONBELLEK=0        kapali (eski yol: hepsi sirayla)        BAT_ONBELLEK=<klasor>   baska yer
  BAT_ISCI_SAY=<n>      yardimci sayisi (0: yok). Verilmezse 2, makine doluyken 0.
"""
import hashlib
import inspect
import os
import pickle
import shutil
import subprocess
import sys
import tempfile
import time

import bpy
import numpy as np

YER = os.environ.get('BAT_ONBELLEK') or os.path.expanduser('~/Library/Caches/zifyr-kesim')
ACIK = YER != '0'
PAY = os.environ.get('BAT_ISCI')                    # yardimci surecteyiz: kapilan islerin klasoru
GUN = 14                                            # bu kadar gundur okunmayan kayit silinir
_say = {'okunan': 0, 'hesaplanan': 0}
_isci = {}                                          # ana surecin calisan yardimcilari


def _ekle(h, x):
    if isinstance(x, np.ndarray):
        h.update(('A%s%s' % (x.dtype.str, x.shape)).encode())
        h.update(np.ascontiguousarray(x).tobytes())
    elif isinstance(x, (list, tuple)):
        if x and all(type(i) is int for i in x):
            h.update(('I%d:' % len(x)).encode() + np.array(x, np.int64).tobytes())
        else:
            h.update(('L%d:' % len(x)).encode())
            for i in x:
                _ekle(h, i)
    else:
        h.update(('%s:%r;' % (type(x).__name__, x)).encode())


def hatirla(fn, kod):
    """fn(v, f, mi, mats, kes, uyari, ad, **k) -> (V, F, MI). kod: sonucu belirleyen islevler (metinleri anahtara girer)."""
    if not ACIK:
        return fn
    taban = (fn.__name__, bpy.app.version_string, str(bpy.app.build_hash), [inspect.getsource(q) for q in kod])

    def sar(v, f, mi, mats, kes, uyari, ad, **k):
        h = hashlib.sha256()
        _ekle(h, (taban, np.asarray(v), f, list(mi), [m.name if m is not None else '' for m in mats], kes, ad, sorted(k.items())))
        d = h.hexdigest()
        p = os.path.join(YER, d[:2], d)
        kap = PAY or _isci.get('kap')
        while True:
            bitti = PAY or not any(q.poll() is None for q in _isci.get('ps', ()))      # okumadan ONCE bak: son anda yazilan kacmasin
            try:
                with open(p, 'rb') as fh:
                    r, u = pickle.load(fh)
                os.utime(p)
                _say['okunan'] += 1
                uyari += u
                return r
            except (OSError, EOFError, pickle.UnpicklingError):
                pass
            if not kap:
                break
            try:
                os.close(os.open(os.path.join(kap, d), os.O_CREAT | os.O_EXCL))
                break
            except FileExistsError:                 # baska surec kapti: yardimci atlar, ana surec sonucu bekler
                if PAY:
                    return None
                if bitti:                           # kapan yardimci dustu
                    break
                time.sleep(.05)
        yu = []
        r = fn(v, f, mi, mats, kes, yu, ad, **k)
        uyari += yu
        _say['hesaplanan'] += 1
        if not any('sure yuzunden' in u for u in yu):       # sureye takilan sonuc makinenin yukune baglidir: saklanmaz
            os.makedirs(os.path.dirname(p), exist_ok=True)
            g = '%s.%d' % (p, os.getpid())
            with open(g, 'wb') as fh:
                pickle.dump((r, yu), fh, 4)
            os.replace(g, p)
        return r
    return sar


def dagit(asama):
    """Ana surec yardimcilari baslatir ve beklemeden ise koyulur: o bastan, yardimcilar sondan gider. Biri duserse isi ana surec kendisi hesaplar."""
    if not ACIK or PAY:
        return
    n = os.environ.get('BAT_ISCI_SAY')
    n = int(n) if n is not None else (2 if os.getloadavg()[0] < .8 * (os.cpu_count() or 4) else 0)
    if n < 1:
        return
    kap = tempfile.mkdtemp(prefix='zifyr-isci-')
    _isci.update(kap=kap, asama=asama, t0=time.time(), ps=[subprocess.Popen(
        [bpy.app.binary_path, '-b', '--factory-startup', '-P', os.path.abspath(__file__), '--', asama], env=dict(os.environ, BAT_ISCI=kap),
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for _ in range(n)])


def topla():
    """Yardimcilari durdurur. Moduller diske yazilmadan ONCE cagrilir: yardimci yarim degismis model okumasin."""
    if not _isci:
        return
    kod = [p.poll() for p in _isci['ps']]
    for p in _isci['ps']:
        if p.poll() is None:
            p.kill()
        p.wait()
    print('ONBELLEK %s: %d yardimci, %d is, %.0f s%s' % (_isci['asama'], len(kod), len(os.listdir(_isci['kap'])), time.time() - _isci['t0'],
                                                         ', cikis %s' % kod if any(kod) else ''), flush=True)
    shutil.rmtree(_isci['kap'])
    _isci.clear()


def ozet(asama):
    topla()
    if ACIK and not PAY:
        print('ONBELLEK %s: %d okundu, %d burada hesaplandi' % (asama, _say['okunan'], _say['hesaplanan']), flush=True)
        _say.update(okunan=0, hesaplanan=0)


def temizle():
    """Uzun suredir okunmayan kayitlari sil (yalniz kendi 64 haneli dosyalarimiz)."""
    if not ACIK or PAY or not os.path.isdir(YER):
        return
    for d, _k, ds in os.walk(YER):
        for a in ds:
            p = os.path.join(d, a)
            if len(a.split('.')[0]) == 64 and time.time() - os.path.getmtime(p) > GUN * 86400:
                os.remove(p)


if __name__ == '__main__':
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(1, os.path.dirname(sys.path[0]))
    try:
        import siralama           # noqa: F401
        __import__(sys.argv[-1]).calistir()
    except BaseException:
        import traceback
        traceback.print_exc()
        os._exit(1)
    os._exit(0)
