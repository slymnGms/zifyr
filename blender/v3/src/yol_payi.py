# -*- coding: utf-8 -*-
"""
yol_payi.py - takma yolu paylari: bosalt'tan sonra, HER derlemede calisir (build.py); kesilen parcanin modul .blend'ini gunceller.

1. BORU  karbon borularin gectigi yataklar gercekten acilir: dugum kovanlari kapali delik, cember / mentese / kulak eyerleri alti acik U.
2. YOL   montaj_test'in 'yol' ve 'oturus' temaslari: bir parca yerine gelirken otekine degiyorsa, SUPURULMUS hacmi (+ pay) kesilen parcadan
         alinir. Tablo elle yazilir: hangi parcanin kesilecegi tasarim karari (ince kabuk, LED, sensor ya da kit parcasi kesilmez).
Bu dosya testin olcutunu degistirmez: et gercekten kalkar, STL'lere de boyle gider (tools/baski.py). Kalan et ince ise 'YOL UYARI' yazilir.
"""
import os
import re
import time

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import algilayici
import bosalt as b_
import moduller
import onbellek
import ortak as o

PAY = .03                                           # 0,3 mm: 0,4 nozullu PETG baskida iki yuz arasi bosluk
BORU_PAY = .012                                     # boru yatagi: cap + 0,24 mm (elle gecer, epoksi filmi kalir)
INCE = .08                                          # kesimin ardinda kalan et bundan inceyse uyari (0,8 mm = iki cidar)
R2 = .7071

# (kesilen, takim, yon, boy, hareketli[, pay])   yon: HAREKETLI parcanin geldigi yon (kilavuzdaki 'yon'); boy: yolun denetlenen kismi (cm)
#   hareketli: 't' takim gelir, 'k' kesilen gelir.  x < 0 tarafindaki parcada yonun x'i aynalanir.  boy 0: yalniz oturdugu yer.
U, A, OK_, ARKA_, YAN_ = (0, 0, 1), (0, 0, -1), (0, -1, 0), (0, 1, 0), (1, 0, 0)       # ustten, alttan, onden, arkadan, dis yandan gelir
OCAP, ACAP = (.8, -.6, 0), (R2, R2, 0)                                                 # tampon koseleri: on / arka capraz
YOL = [
    # sasi: yapistirilan kablo eyerlerinin tabani, komsu kit parcasina gore tiraslanir
    (r'^klips_sasi_', r'^(side_guards|battery_tray|motor_4074|steering|esc)$', U, 0, 'k'),
    (r'^klips_sasi_', r'^(center_shafts|center_diff)$', U, 3, 'k'),
    # kat, on, arka moduller: tasiyiciya basili kablo eyerleri ve LED yuvalari
    (r'^klips_kat_', r'^pi5$', ARKA_, 8, 't', .02), (r'^klips_kat_', r'^gnss_modul$', U, 6, 't', .02), (r'^klips_kat_', r'^kanal_kapak$', OK_, 20, 't', .02),
    (r'^klips_on_', r'^cob_front$', OK_, 5, 't', .02), (r'^frame_kulak_kat_B$', r'^pi_5v$', A, 3, 't', .03),
    (r'^carrier_front$', r'^park_F', OK_, 3, 't', .02), (r'^carrier_rear$', r'^park_R', ARKA_, 3, 't', .02),
    (r'^finbase_', r'^led_finbase_', U, .5, 't', .01), (r'^finbase_', r'^finaxle_', A, 0, 't', .008),      # mil dilin deligine yandan surulur: yalniz delik, yarik acilmaz
    (r'^klips_on_', r'^(kam_braket_on|camera_front|vida_kamon_)', (0, .996, .091), 6, 't', .02),
    (r'^carrier_front$', r'^cob_front$', OK_, 5, 't', .02), (r'^led_v$', r'^cob_front$', OK_, .5, 'k', .02),
    (r'^ir_gun$', r'^park_F2$', OK_, 6, 't', .02), (r'^led_tail$', r'^cob_rear$', ARKA_, .6, 'k', .02),
    (r'^carrier_rear$', r'^kam_braket_arka$', (0, R2, -R2), 5, 't', .015),
    (r'^(carrier_side_|led_gill_)', r'^park_S', YAN_, 6, 't', .02),
    # iskelet: kat alttan, hava modulu ustten, tasiyicilar onden / arkadan
    (r'^kanal_govde$', r'^ana_kart$', A, 1, 't'), (r'^deck_plate$', r'^frame_hoops$', A, 9, 'k', .05), (r'^deck_plate$', r'^guc_braket$', A, 3, 't', .02),
    (r'^kanal_govde$', r'^(on_perde|hava_conta|hava_tipa|rakor_tavan_L|kopru_kanali|liner_FL|body_nose_L)$', U, 10, 't'),
    (r'^carrier_rear$', r'^frame_kulak_haunch_', ARKA_, 12, 'k'), (r'^frame_kulak_yuzgec_', r'^carrier_fin_', U, 8, 't'),
    (r'^frame_kulak_nose_', r'^kanal_kapak$', OK_, 27, 't'), (r'^carrier_front$', r'^diff_front$', U, 4, 'k', .1),
    (r'^kanal_govde$', r'^(frame_nodes_T3|frame_kulak_kat_B|frame_kulak_yuzgec_L_T3)$', A, 6, 'k'), (r'^frame_nodes$', r'^body_nose_', U, 9, 't'),
    (r'^carrier_front$', r'^led_v$', OK_, 5, 't', .02), (r'^carrier_front$', r'^ir_gun$', A, 3, 't', .004),
    (r'^liner_R', r'^wheel_R', YAN_, 2, 'k', .02), (r'^liner_R', r'^frame_kulak_yuzgec_', YAN_, 10, 'k', .05),      # yolu davlumbaz verir (govde.py, ic duvarda ustu acik yarik): kol kesilince yuzgec vidasinin gobegi havada kalmisti
    (r'^airbrake_hinge$', r'^body_deck$', U, 1, 'k', .02),
    (r'^kanal_govde$', r'^frame_tubes', A, 0, 'k', .02),
    (r'^liner_F', r'^frame_tubes_on$', U, 10, 'k', .03), (r'^kanal_kapak$', r'^liner_FL$', U, 10, 't', .02),      # davlumbaz kanadi borunun yanindan iner
    (r'^carrier_side_', r'^body_side_', YAN_, 2, 't', .02), (r'^liner_R', r'^body_bumper_R[LR]$', ACAP, 5, 't', .02),
    (r'^hava_conta$', r'^filtre_kaseti$', OK_, 1, 'k', .015),
    # alt taban
    (r'^alt_conta$', r'^(bumper_front|alt_drenaj)$', A, 0, 't', .02),
    (r'^alt_conta$', r'^giris_labirenti_', A, 6, 't', .02), (r'^alt_panel_', r'^alt_drenaj$', A, 1, 't', .015),
    # paneller: sonra gelen panelin gorunmeyen flansi kesilir; dis derz ve gorunen yuz degismez
    (r'^body_bumper_F$', r'^(ir_gun|park_F[23])$', OK_, 10, 'k', .04), (r'^body_bumper_F$', r'^led_v$', OK_, 10, 'k', .02),
    (r'^ir_gun$', r'^win_gun$', OK_, 10, 't', .02), (r'^body_bumper_F[LR]$', r'^park_F[14]$', OCAP, 10, 'k', .04),
    (r'^body_bumper_F$', r'^body_bumper_F[LR]$', OCAP, 2, 't', .015),
    (r'^liner_F', r'^frame_kulak_nose_', U, 9, 'k'),      # yolu davlumbaz verir (alttan acik yarik); kulagin kolu kesilirse gobek havada kalir
    (r'^body_nose_', r'^frame_kulak_hoops$', U, 9, 'k'),
    (r'^body_side_', r'^park_S', YAN_, 10, 'k', .04), (r'^body_side_', r'^body_nose_', YAN_, 2, 'k', .045),
    (r'^carrier_rear$', r'^liner_R', YAN_, 10, 't'), (r'^klips_arka_', r'^body_haunch_', YAN_, 10, 't', .02),
    (r'^body_nose_', r'^body_hood_nose$', (1, 0, 0), .025, 't', .002),      # burun kaputunun alt basamagi camurlugun destek dudagina yandan 0,25 mm; pay gorunmeyen dudaktan verilir, dis derz degismez
    (r'^body_haunch_', r'^body_side_', YAN_, 10, 'k', .035), (r'^body_haunch_', r'^(carrier_rear$|frame_kulak_yuzgec_|led_tail|cob_rear)', YAN_, 10, 'k', .02),
    (r'^body_bumper_R[LR]$', r'^park_R', ACAP, 10, 'k', .04), (r'^body_bumper_R[LR]$', r'^(body_bumper_R$|body_haunch_)', ACAP, 5, 'k', .025),
    (r'^body_tail_[LR]$', r'^(body_tail_C|body_haunch_)', U, 3, 'k', .015), (r'^body_tail_C$', r'^body_charge_flap$', U, 3, 't', .03),
]
# 2. asama, kesilmis aglarla: derz agzinda iki kesimin arasinda kagit inceliginde kenar capaklari kaliyor (baskida zaten tutunmaz), gelen panel yolunun son
# 2 mm'sinde bunlara takiliyordu (24 Aralik: 7 temas, en cok 0,37 mm). Capak, yanindaki yuzun 0,1-0,2 mm disindan gecen disbukey kesiciyle alinir: panel eti,
# derz ve gorunen yuz degismez. (kesilen, [(|x|, s, z), ...]: kesicinin koseleri; x < 0 yarisina aynalanir)
KIRP = [
    # omuz: arka tampon kosesinin altinda kalan flansin ucundaki iki dik yaprak (3 mm yuksek)
    (r'^body_haunch_', [(x + .0675 * (z - 4.9), s_, z) for z in (4.6, 8.95) for x, s_ in ((15.20, 51.31), (15.34, 51.235), (16.1, 51.235), (16.1, 51.6), (15.20, 51.6))]),
    # burun paneli: yan panelin altindaki dilin kirik cizgisinde, ust yuzun disina tasan uc
    (r'^body_nose_', [(14.52 + (20.1 - s_) * .68 + dx, s_, 3.004 - .47 * dx + dz) for s_ in (19.5, 20.3) for dx in (-.12, .4) for dz in (0, .25)]),
    # arka tampon ortasi: yan ucta alt yuzun disina tasan yaprak
    (r'^body_bumper_R$', [(x, s_, z) for x in (5.95, 6.45) for s_, z in ((53.195, 4.015), (53.3, 4.015), (53.3, 3.85), (53.08, 3.85))]),
    # tampon kosesinin servis kapagi ustune binen dili ucta 0'a iniyordu: son 2 mm'si (et < 0,5 mm) alinir; ustunu stop bandi, altini kapak kapatir
    (r'^body_bumper_R[LR]$', [(x, s_, z) for x in (4.3, 5.38) for s_ in (53.46, 53.7) for z in (9.3, 9.7)]),
]
# zemini goren algilayicilarin bakis agzi (algilayici.py): yalniz tek yanda, aynalanmaz
PENCERE = [('^%s$' % q['panel'], algilayici.pencere(ad), 'tek') for ad, q in algilayici.ZEMIN.items()] if moduller.OPSIYON['dusme'] else []
LED_ARTIK = .010                                     # cm3: difuzorden kopan bundan kucuk uc atilir (solungacin en kisasinda 5 mm3), tutucu tasimaz
# (kesilen, boru, yon, boy): boru yataklari
BORU = [(r'^frame_nodes(_|$)', r'^frame_tubes', None, 0),
        (r'^frame_(hoops|hinges|dayama|sira|kulak_)', r'^frame_tubes(_on|_arka)?$', (0, 0, 1), .6),
        (r'^frame_(hoops|sira|kulak_kat_B)$', r'^frame_tubes_sira$', None, 0)]          # ek yan boru: kapali kovan, eksenel girer


def _yukle():
    nes = {}
    for name in o.ORDER:
        path = os.path.join(o.OUT_DIR, name + '.blend')
        if not os.path.exists(path):
            continue
        with bpy.data.libraries.load(path) as (src, dst):
            adlar = list(src.objects)
            dst.objects = list(src.objects)
        for ob, ad in zip(dst.objects, adlar):
            if ob is not None and ob.type == 'MESH' and ob.data.polygons:
                nes[ad] = (name, ob)
    bpy.context.view_layer.update()
    return nes


def _duz(pr):
    out = []
    for v, f, m in pr:
        if len(f) >= 4 and b_._kapali(f) and b_._hacim(v, f) < 0:
            f = [p[::-1] for p in f]
        out.append((v, f, m))
    return out


def _supur(v, f, yon, boy, pay):
    """Kapali takim parcasinin yon boyunca boy kadar supurulmus, pay kadar sisirilmis hacmi: [(verts, faces)]"""
    if boy <= 0:
        return [(b_._sisir(v, f, pay), f)]
    if b_._disbukey(v, f):
        out, d = [], 0.0
        while d < boy - 1e-6:
            d1 = min(boy, d + 1.2)
            hv, hf = b_._zarf(np.concatenate([v + yon * max(0, d - .02), v + yon * d1]))
            if b_._hacim(hv, hf) < 0:
                hf = [p[::-1] for p in hf]
            out.append((b_._sisir(hv, hf, pay), hf))
            d = d1
        return out
    s = b_._sisir(v, f, pay)
    return [(s + yon * k, f) for k in (np.arange(0, boy + .1, .1) if boy >= .1 else (0, boy))]      # 1 mm'den kisa yol: tam boy, 1 mm'ye yuvarlanmaz


def _yon(y, x):
    y = np.array(y, float)
    if x < 0:
        y[0] = -y[0]
    return y / np.linalg.norm(y)


def _ince(v, f, kes):
    """Kesimin actigi yuzlerin arkasindaki en ince et (cm)."""
    if len(f) < 4 or not b_._kapali(f):
        return 9.0
    bv = BVHTree.FromPolygons(v.tolist(), f)
    en = 9.0
    for p in f:
        a = v[list(p)]
        c = a.mean(0)
        n = np.cross(a[1] - a[0], a[2] - a[0])
        L = np.linalg.norm(n)
        if L < 2e-3 or not any(np.all(c > q.min(0) - .005) and np.all(c < q.max(0) + .005) for q, _g in kes):
            continue
        n /= L
        h = bv.ray_cast(Vector(c - n * .002), Vector(-n), 3)
        if h[0] is not None and h[1].dot(Vector(n)) < -.7:
            en = min(en, h[3])
    return en


def _tamamla(V, F, MI, mats, kes, uyari, ad, pay_k):
    """Cozucu ince kabuklarda bir kesiciyi sessizce atlayabiliyor: her kesicinin (0,12 mm kucultulmus) hacmi gercekten bosaldi mi bakilir, bosalmadiysa tek tek yeniden kesilir."""
    is_, atla, kal = 0, 0, {}
    for t, _d, q, g in (kes[::3] if ad.startswith('body_') else kes):        # govde kabugu cok parcali: supurme adimi 1 mm, ucte biri yeter
        if is_ > 3e7:                                       # kati basina is siniri (islenen yuz sayisi; olagan parcanin cok ustunde). Saat degil: 8 sn'lik eski sinir dolu makinede
                                                            # baska kesici atliyor, ayni kaynak ayni modeli vermiyordu (2026-12-27)
            atla += 1
            continue
        dar = BVHTree.FromPolygons(b_._sisir(q, g, -pay_k).tolist(), g)
        for ek, coz in ((.0017, 'MANIFOLD'), (.0043, 'MANIFOLD')):
            is_ += len(F)
            if not len(F) or not BVHTree.FromPolygons(V.tolist(), F).overlap(dar):
                break
            r = b_._kes(V, F, MI, mats, [(b_._sisir(q, g, ek) if ek else q, g)], coz)
            if r is None or not len(r[1]) or not b_._kapali(r[1]) or np.any(r[0].min(0) < V.min(0) - .01) or np.any(r[0].max(0) > V.max(0) + .01):
                continue
            if abs(b_._hacim(r[0], r[1])) > abs(b_._hacim(V, F)) * 1.02:
                continue
            V, F, MI = r
        else:
            if len(F) and BVHTree.FromPolygons(V.tolist(), F).overlap(dar):
                kal[t] = kal.get(t, 0) + 1
    if kal:
        uyari.append('%s: tamamlanamayan kesici sayisi %s' % (ad, kal))
    if atla:
        uyari.append('%s: %d kesici is siniri yuzunden yeniden denetlenmedi' % (ad, atla))
    return V, F, MI


_tamamla = onbellek.hatirla(_tamamla, (_tamamla, b_._kes, b_._sisir, b_._alan, b_._alan_hesap, b_._hacim, b_._kapali, b_._mesh_ob))


def calistir():
    onbellek.dagit('yol_payi')
    _asama([(k, t, y, b, 'k', BORU_PAY) for k, t, y, b in BORU] + [tuple(r) + ((PAY,) if len(r) == 5 else ()) for r in YOL], 'YOL')
    if onbellek.PAY:                                # yardimci surec: ikinci asama birincinin yazdigi aglari ister
        return
    _asama([], 'KIRP', KIRP + PENCERE)
    onbellek.ozet('yol_payi')
    onbellek.temizle()


def _asama(kural, baslik, kirp=()):
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    b_._DB.clear()
    nes = _yukle()
    pr = {}

    def parca(ad):
        if ad not in pr:
            pr[ad] = _duz(b_._parcalar(nes[ad][1]))
        return pr[ad]
    isler = {}                                      # kesilen -> [(takim, [(v, f)])]
    for k_rx, t_rx, yon, boy, har, pay in kural:
        ks = [n for n in nes if re.search(k_rx, n)]
        ts = [n for n in nes if re.search(t_rx, n)]
        if not ks or not ts:
            print('%s UYARI kural bos: %s <- %s' % (baslik, k_rx, t_rx))
        vurdu = False
        for k in ks:
            kp = parca(k)
            klo, khi = np.min([v.min(0) for v, _f, _m in kp], 0), np.max([v.max(0) for v, _f, _m in kp], 0)
            for t in ts:
                if t == k:
                    continue
                ver = []
                for v, f, _m in parca(t):
                    if len(f) < 4 or not b_._kapali(f):
                        continue
                    y = np.zeros(3) if yon is None else _yon(yon, (klo[0] + khi[0]) / 2 if abs(klo[0] + khi[0]) > .5 else v[:, 0].mean())
                    if har == 'k':
                        y = -y
                    lo, hi = np.minimum(v.min(0), v.min(0) + y * boy) - pay, np.maximum(v.max(0), v.max(0) + y * boy) + pay
                    if np.any(lo > khi) or np.any(hi < klo):
                        continue
                    ver += _supur(v, f, y, boy, pay)
                if ver:
                    isler.setdefault(k, []).append((t, ver))
    for k_rx, kose, *tek in kirp:
        for k in (n for n in nes if re.search(k_rx, n)):
            for sg in ((1,) if tek else (1, -1)):
                q, g = b_._zarf([(sg * x, s_ - o.HL, z) for x, s_, z in kose])
                isler.setdefault(k, []).append(('pencere' if tek else 'kirpma', [(q, g if b_._hacim(q, g) > 0 else [p[::-1] for p in g])]))
    uyari, degisen = [], {}
    for k, ks in list(isler.items())[::-1] if onbellek.PAY else isler.items():      # yardimci surec sondan baslar
        mod, ob = nes[k]
        mats, yeni, say, ince = list(ob.data.materials), [], {}, 9.0
        for v, f, mi in parca(k):
            if len(f) < 4 or not b_._kapali(f):
                yeni.append((v, f, mi))
                continue
            a0, a1 = v.min(0), v.max(0)
            bv, kes = BVHTree.FromPolygons(v.tolist(), f), []
            for t, ver in ks:
                for q, g in ver:
                    if np.any(q.min(0) > a1) or np.any(q.max(0) < a0):
                        continue
                    if not bv.overlap(BVHTree.FromPolygons(q.tolist(), g)):
                        continue
                    kes.append((t, 0, q, g))
            if not kes:
                yeni.append((v, f, mi))
                continue
            r = b_._kes_guvenli(v, f, mi, mats, kes, uyari, k)
            r = r and _tamamla(*r, mats, kes, uyari, k, pay_k=.012)
            if onbellek.PAY:
                continue
            V, F, MI = r
            h0, h1 = b_._hacim(v, f), b_._hacim(V, F) if len(F) else 0
            for t in {c[0] for c in kes}:
                say[t] = say.get(t, 0) + 1
            say['_mm3'] = say.get('_mm3', 0) + (h0 - h1) * 1000
            if len(F):
                ada = [a for a in b_._adalar(V, F, MI) if abs(b_._hacim(a[0], a[1])) >= (LED_ARTIK if k.startswith('led_') else b_.KIRINTI)]
                for a in ada:
                    ince = min(ince, _ince(a[0], a[1], [(c[2], c[3]) for c in kes]))
                yeni += ada
        if not say:
            continue
        degisen.setdefault(mod, {})[k] = yeni
        mm3 = say.pop('_mm3')
        print('%s %-22s %7.1f mm3  en ince %4.1f mm  <- %s' % (baslik, k, mm3, min(ince, .99) * 10, ', '.join(sorted(say))))
        if ince < INCE and not k.startswith('body_'):
            uyari.append('%s: kesimin arkasinda %.1f mm et kaliyor' % (k, ince * 10))
    onbellek.topla()
    _yaz(degisen, nes)
    for u in uyari:
        print(baslik + ' UYARI', u)
    print('%s: %d parca kesildi, %.0f s' % ('YOL PAYI' if baslik == 'YOL' else baslik, sum(len(d) for d in degisen.values()), time.time() - t0), flush=True)


def _yaz(degisen, nes):
    """{modul: {nesne: [(verts, faces, malzeme)]}} -> modul .blend dosyalari."""
    for mod, ds in degisen.items():
        p = os.path.join(o.OUT_DIR, mod + '.blend')
        bpy.ops.wm.open_mainfile(filepath=p)
        for ad, yeni in ds.items():
            ob = bpy.data.objects[ad]
            Mi = np.array((ob.matrix_basis if ob.parent is None else ob.matrix_world).inverted())
            vv, ff, mm = [], [], []
            for v, f, mi in yeni:
                n = len(vv)
                vv += [tuple(q) for q in np.asarray(v) @ Mi[:3, :3].T + Mi[:3, 3]]
                ff += [tuple(n + i for i in q) for q in f]
                mm += list(mi)
            me = bpy.data.meshes.new(ad)
            me.from_pydata(vv, [], ff)
            for m in ob.data.materials:
                me.materials.append(m)
            me.polygons.foreach_set('material_index', mm)
            eski = ob.data
            ob.data = me
            if not eski.users:
                bpy.data.meshes.remove(eski)
            me.name = ad
            me.validate()
        bpy.ops.wm.save_as_mainfile(filepath=p + '.yaz', compress=True)
        os.replace(p + '.yaz', p)
