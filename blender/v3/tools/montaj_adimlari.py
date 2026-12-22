# -*- coding: utf-8 -*-
"""
montaj_adimlari.py - montaj kilavuzunun adim gorselleri (beyaz zemin, cizgi cizim). Sema 2 (tools/montaj_kilavuz.py).

    tools/montaj_adimlari.sh                      # bu betik + oklar/numaralar (tools/montaj_gorsel.py)
    Blender -b -P tools/montaj_adimlari.py -- <cikti klasoru> [adim_id,adim_id]

out/montaj.blend dosyasini ACMAZ: 'zifyr' koleksiyonunu bos sahneye kopyalar (Append), out/ icine hicbir sey yazmaz.
Ortam: BAT_MONTAJ (.blend), BAT_MONTAJ_JSON (assets/montaj.json yerine).
Her adim, 3D sayfadaki siralayiciyla ayni kuralla cizilir:
  * sahne = adimin 'sahne' modulleri: tezgah adiminda yalniz o modul, tezgah levhasinin (kizakta: iki kizagin) ustunde
  * o adima kadar takilmis parcalar acik gri, bu adimin parcalari sari; yeni parca geldigi yonde acikta durur, ok yerine bakar
  * tasinan modul tek parca sari; vidalar ekseninde disarida, ok vidanin girdigi yone; parkta bekleyen fis soketinin onunde
  * ortografik kamera adimin 'kamera' acisindan bakar; kadraj sahneye gore kendisi ayarlanir
  * <cikti>/adim_XX.png + adim_XX.json (ok ve numara balonlarinin piksel konumlari; montaj_gorsel.py cizer)
Workbench: duz renk + nesne konturu + egrilik cizgisi (cavity) = cizgi cizim.
"""
import bpy
import json
import math
import os
import re
import sys
from mathutils import Vector, Matrix
from bpy_extras.object_utils import world_to_camera_view

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)
BAT = os.path.dirname(os.path.dirname(V3))
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.join(V3, "out", "_montaj")
ONLY = set(argv[1].split(',')) if len(argv) > 1 else None
MONTAJ = os.environ.get("BAT_MONTAJ") or os.path.join(os.environ.get("BAT_OUT") or os.path.join(V3, "out"), "montaj.blend")
P_JSON = os.environ.get("BAT_MONTAJ_JSON") or os.path.join(BAT, "assets", "montaj.json")
HL = 28.8                       # yukleme sonrasi modelden duzeltilir (rig kaymasi)
W, H = 1600, 1000
ESKI, YENI, KABLO_ESKI = (0.90, 0.905, 0.92, 1), (1.0, 0.72, 0.10, 1), (0.60, 0.62, 0.66, 1)
TEZGAH, KIZAK = (0.965, 0.955, 0.94, 1), (0.78, 0.80, 0.84, 1)
VIDA_DIS = 2.6
SAG = re.compile(r'_(R|FR|RR)(?:$|_)')


def Q(v):                       # model (x, s, z) -> Blender
    return Vector((v[0], v[1] - HL, v[2]))


def D(v):                       # yon vektoru (dx, ds, dz) -> Blender
    return Vector((v[0], v[1], v[2]))


def main():
    os.makedirs(OUT, exist_ok=True)
    with open(P_JSON, encoding="utf-8") as f:
        K = json.load(f)
    if K.get('surum') != 2:
        sys.exit("HATA: %s sema 2 degil; once python3 tools/montaj_kilavuz.py" % P_JSON)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    with bpy.data.libraries.load(MONTAJ, link=False) as (src, dst):
        dst.collections = [c for c in src.collections if c == "zifyr"]
    root = dst.collections[0]
    sc.collection.children.link(root)
    model = {}
    for c in list(root.children):
        if not c.name[:1].isdigit():
            root.children.unlink(c)                   # rig katmani: LED nokta bulutlari (gorunurlugu surucuye bagli) cizilmez
            continue
        for ob in c.all_objects:
            if ob.type == 'MESH':
                model[ob.name] = ob
            else:
                ob.hide_render = True
    bpy.context.view_layer.update()
    home = {n: ob.matrix_world.copy() for n, ob in model.items()}
    global HL
    if 'chassis_plate' in home:
        HL = 28.8 - home['chassis_plate'].translation.y     # montaj.blend'de rig butun araci dingil ortasina kaydirir (simdi 2,5 mm)
    cen, kose = {}, {}
    for n, ob in model.items():
        kose[n] = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        cen[n] = sum(kose[n], Vector()) / 8

    MOD = K['moduller']
    mod_of = {n: m for m, d in MOD.items() for n in d['dugum']}
    montaj = [a for a in K['adimlar'] if a['bolum'] == 'montaj']
    sokum = [a for a in K['adimlar'] if a['bolum'] == 'sokum']

    def kok(att, m):
        g = set()
        while m in att and m not in g:
            g.add(m)
            m = att[m]
        return m

    def yon(it, n):
        if n in (it.get('yonler') or {}):
            return D(it['yonler'][n])
        v = list(it.get('yon') or (0, 0, 0))
        if it.get('ayna') and SAG.search(n):
            v[0] = -v[0]
        return D(v)

    def oynat(adimlar, st=None, att=None, own=None, dur=None):
        """Adimlari sirayla uygular; her adim icin (once durum, sonra durum) verir. st: dugum -> ofset (yoksa gizli)."""
        st, att, own = dict(st or {}), dict(att or {}), dict(own or {})
        out = []
        for a in adimlar:
            once = (dict(st), dict(att))
            for it in a['alt']:
                ters = it.get('ters')
                ns = [n for n in it.get('dugum', []) if n in model]
                if it['tur'] == 'kablo':
                    for k in it['kablolar']:
                        for n in k['dugum']:
                            if n in model:
                                st[n] = Vector()
                                own.setdefault(n, mod_of.get(n) if mod_of.get(n) in a['sahne'] else a['sahne'][0])
                        for u in k['uclar'].values():
                            for n in u.get('dugum') or []:
                                if n in model and u['durum'] == 'park':
                                    st[n] = D(u.get('park') or (0, 0, 1.4))
                elif it['tur'] == 'fis':
                    for u in it.get('uclar', []):
                        for n in u.get('dugum') or []:
                            if n in st:
                                st[n] = D(u.get('park') or (0, 0, 1.4)) if ters else Vector()
                elif it['tur'] == 'ac':
                    pass
                elif ters:
                    if it['tur'] in ('kur', 'tasi'):
                        for n in ns:
                            st.pop(n, None)
                    else:
                        for t in it.get('tutucular', []):
                            st.pop(t.get('dugum'), None)
                else:
                    if it['tur'] == 'kur':
                        for n in ns:
                            st[n] = Vector()
                            own.setdefault(n, mod_of.get(n) if mod_of.get(n) in a['sahne'] else a['sahne'][0])
                    elif it['tur'] == 'tasi':
                        att[it['modul']] = it['hedef']
                    for t in it.get('tutucular', []):
                        if t.get('dugum') in model:
                            st[t['dugum']] = Vector()
                            own.setdefault(t['dugum'], mod_of.get(t['dugum']) or a['sahne'][0])
            out.append((once, (dict(st), dict(att))))
            if a is dur:
                break
        return out, st, att, own

    M_out, st_son, att_son, own = oynat(montaj)
    S_out, _, _, _ = oynat(sokum, st_son, att_son, own)
    eksik = sorted(n for n in model if n not in st_son)
    if eksik:
        print("UYARI: kilavuzda yeri olmayan %d dugum: %s" % (len(eksik), ' '.join(eksik[:30])))

    # tezgah levhasi ve kizaklar (birim kup, her adimda olceklenir)
    def kutu(ad, renk):
        me = bpy.data.meshes.new(ad)
        v = [(x, y, z) for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)]
        me.from_pydata(v, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
        ob = bpy.data.objects.new(ad, me)
        ob.color = renk
        sc.collection.objects.link(ob)
        return ob
    levha = kutu("tezgah", TEZGAH)
    kizaklar = [kutu("kizak_%d" % i, KIZAK) for i in range(4)]

    def kutu_koy(ob, lo, hi):
        ob.hide_render = False
        ob.matrix_world = Matrix.Translation((lo + hi) / 2) @ Matrix.Diagonal(Vector((max(hi.x - lo.x, .01), max(hi.y - lo.y, .01), max(hi.z - lo.z, .01), 1)))

    # ---------------- sahne: workbench cizgi cizim ----------------
    sc.render.engine = 'BLENDER_WORKBENCH'
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = 'PNG'
    sc.view_settings.view_transform = 'Standard'
    sc.world = bpy.data.worlds.new("beyaz")
    sc.world.color = (1, 1, 1)
    sh = sc.display.shading
    sh.light = 'FLAT'
    sh.color_type = 'OBJECT'
    sh.show_object_outline = True
    sh.object_outline_color = (0.08, 0.09, 0.11)
    sh.show_cavity = True
    sh.cavity_type = 'BOTH'
    sh.curvature_ridge_factor = 1.6
    sh.curvature_valley_factor = 2.0
    sh.cavity_ridge_factor = 0.6
    sh.cavity_valley_factor = 1.4
    sh.show_shadows = False
    sh.show_backface_culling = False
    sc.display.render_aa = '16'
    cam_d = bpy.data.cameras.new("kilavuz")
    cam_d.type = 'ORTHO'
    cam_d.clip_start, cam_d.clip_end = 1, 2000
    cam = bpy.data.objects.new("kilavuz", cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam

    for no, a in enumerate(K['adimlar'], 1):
        if ONLY and a['id'] not in ONLY:
            continue
        ters = a['bolum'] == 'sokum'
        (st0, att0), (st1, att1) = (S_out if ters else M_out)[(sokum if ters else montaj).index(a)]
        att = att0 if ters else att1
        kokler = {kok(att, m) for m in a['sahne']}
        yoff = {m: D(v) for m, v in (a.get('yerlesim') or {}).items()}
        st = st0 if ters else st1
        gorunur = {n for n in st if kok(att, own.get(n)) in kokler}
        # ---- bu adimin parcalari: ofset, alt adim no, ok turu ----
        yeni, oklar, balon = {}, [], []
        for j, it in enumerate(a['alt'], 1):
            tur = it['tur']
            if tur in ('kur', 'tasi', 'ac'):
                for n in it.get('dugum', []):
                    if n in gorunur and n not in yeni:
                        yeni[n] = (yon(it, n), it, j)
            elif tur == 'kablo':
                for k in it['kablolar']:
                    for n in k['dugum']:
                        if n in gorunur:
                            yeni[n] = (st.get(n, Vector()), it, j)
            elif tur == 'fis':
                for u in it.get('uclar', []):
                    for n in u.get('dugum') or []:
                        if n in gorunur:
                            yeni[n] = (D(u.get('park') or (0, 0, 1.4)), it, j)
            for t in it.get('tutucular', []):
                if t.get('tur') == 'vida' and t.get('dugum') in gorunur:
                    yeni[t['dugum']] = (D(t.get('e') or (0, 0, 1)).normalized() * VIDA_DIS, dict(tur='vida'), j)
        # menteseli kapak: adimda acilan kapak cizimde acik durur (kapatilsa da); mentese ekseninde doner
        acik = {}
        for it in a['alt']:
            me = it.get('mentese')
            if it['tur'] == 'ac' and me and not it.get('kapat'):
                pv = Q(me['p'])
                rm = Matrix.Translation(pv) @ Matrix.Rotation(math.radians(me['aci']), 4, D(me['eksen']).normalized()) @ Matrix.Translation(-pv)
                for n in it.get('dugum', []):
                    acik[n] = rm
        for n, ob in model.items():
            ob.hide_render = n not in gorunur
            if n not in gorunur:
                continue
            off = yeni[n][0] if n in yeni else st.get(n, Vector())
            off = off + yoff.get(own.get(n), Vector())
            ob.matrix_world = Matrix.Translation(off) @ (acik[n] @ home[n] if n in acik else home[n])
            ob.color = YENI if n in yeni else (KABLO_ESKI if n.startswith(('kb_', 'spiral_')) else ESKI)
        # ---- tezgah ----
        yerde = [n for n in gorunur if not n.startswith(('kb_', 'fis_', 'spiral_'))] or list(gorunur)
        pts_s = [p + yoff.get(own.get(n), Vector()) for n in yerde for p in kose[n]]
        for kz in kizaklar:
            kz.hide_render = True
        levha.hide_render = not pts_s
        if pts_s:
            lo = Vector([min(p[i] for p in pts_s) for i in range(3)])
            hi = Vector([max(p[i] for p in pts_s) for i in range(3)])
            ust = lo.z
            if a['altlik'] == 'kizak':
                ust = lo.z - 10
                for kz, sx in zip(kizaklar, (1, -1)):
                    x = sx * (max(abs(lo.x), abs(hi.x)) - 1.6)
                    kutu_koy(kz, Vector((x - 1, lo.y + 6, ust)), Vector((x + 1, hi.y - 6, lo.z)))
            elif a['altlik'] == 'takoz':
                ust = lo.z - 8
                for kz, n in zip(kizaklar, [n for n in sorted(gorunur) if n.startswith('wheel_')][:4]):
                    c = cen[n]
                    kutu_koy(kz, Vector((c.x - 3, c.y - 3.2, ust)), Vector((c.x + 3, c.y + 3.2, lo.z)))
            elif a['altlik'] == 'sehpa':
                ust = lo.z - 2.5
                kutu_koy(kizaklar[0], Vector((-4, (lo.y + hi.y) / 2 - 9, ust)), Vector((4, (lo.y + hi.y) / 2 + 9, lo.z + 0.4)))
            kutu_koy(levha, Vector((lo.x - 7, lo.y - 7, ust - 1.2)), Vector((hi.x + 7, hi.y + 7, ust)))
        bpy.context.view_layer.update()
        # ---- kamera: aci adimdan; tezgah ve modul tasima adiminda butun sahne, yoksa yeni parcalar ----
        k_ = a['kamera']
        az, el = math.radians(k_['az']), math.radians(k_['el'])
        dirv = Vector((math.cos(el) * math.sin(az), -math.cos(el) * math.cos(az), math.sin(el)))     # odaktan kameraya
        genis = a['yer'] == 'tezgah' or any(it['tur'] in ('tasi', 'dene') for it in a['alt']) or not yeni
        pts = list(pts_s) if genis else []
        for n, (off, it, j) in yeni.items():
            yo = yoff.get(own.get(n), Vector())
            pts += [p + yo for p in kose[n]] + [p + yo + off for p in kose[n]]
        if not pts:
            pts = [Vector((-12, -12, 0)), Vector((12, 12, 8))]            # bos adim (modelde dugumu yok): bos kare
        fwd = -dirv
        right = fwd.cross(Vector((0, 0, 1))).normalized()
        up = right.cross(fwd).normalized()
        xs, ys = [p.dot(right) for p in pts], [p.dot(up) for p in pts]
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        span = max((max(xs) - min(xs)) * 1.3, (max(ys) - min(ys)) * 1.3 * W / H, 14) * (k_.get('zum') or 1)
        c0 = right * cx + up * cy
        cam.matrix_world = Matrix.Translation(c0 + dirv * 400) @ Matrix((right, up, dirv)).transposed().to_4x4()
        cam_d.ortho_scale = span
        bpy.context.view_layer.update()

        def px(p):
            v = world_to_camera_view(sc, cam, p)
            return [round(v.x * W, 1), round((1 - v.y) * H, 1)]
        # ---- oklar ve numaralar ----
        gorulen = set()
        hacim = lambda n: -(model[n].dimensions.x * model[n].dimensions.y + model[n].dimensions.z)
        for j, it in enumerate(a['alt'], 1):
            tur = it['tur']
            ns = sorted((n for n in yeni if yeni[n][2] == j and yeni[n][1] is it), key=hacim)
            no_ = lambda: None if j in gorulen else (gorulen.add(j) or j)
            if tur == 'tasi' and ns:                               # modul: sahnenin iki ucunda iki buyuk ok
                off = yeni[ns[0]][0]
                yo = yoff.get(own.get(ns[0]), Vector())
                ps = [p for n in ns for p in kose[n]]
                lo = Vector([min(p[i] for p in ps) for i in range(3)])
                hi = Vector([max(p[i] for p in ps) for i in range(3)])
                eks = 1 if abs(hi.y - lo.y) > abs(hi.x - lo.x) else 0
                for f in (0.22, 0.78):
                    p = (lo + hi) / 2 + yo
                    p[eks] = lo[eks] + (hi[eks] - lo[eks]) * f
                    a0, a1 = p + off * 0.95, p + off * 0.2
                    if ters:
                        a0, a1 = a1, a0
                    oklar.append(dict(a=px(a0), b=px(a1), no=no_(), tur='grup'))
            elif tur == 'ac' and it.get('mentese') and ns:
                if not it.get('kapat'):
                    n = max((x for x in ns if x in acik), key=lambda x: (kose[x][6] - kose[x][0]).length, default=None)
                    if n:
                        oklar.append(dict(a=px(cen[n]), b=px(acik[n] @ cen[n]), no=no_(), tur='in'))
            elif tur in ('kur', 'ac') and ns:
                say = {}
                for n in ns:
                    off = yeni[n][0]
                    taraf = 'R' if SAG.search(n) else 'L'
                    if off.length < 0.05 or say.get(taraf) or len(say) >= 2:
                        continue
                    say[taraf] = 1
                    c = cen[n] + yoff.get(own.get(n), Vector())
                    a0, a1 = c + off * 0.80, c + off * 0.16
                    if ters or tur == 'ac':
                        a0, a1 = a1, a0
                    oklar.append(dict(a=px(a0), b=px(a1), no=no_(), tur='in'))
            elif tur == 'kablo':
                kb = [n for n in ns if n.startswith('kb_')] or ns
                if kb:
                    n = kb[0]
                    vs = [home[n] @ v.co for v in model[n].data.vertices]
                    orta = min(vs, key=lambda p: (p - cen[n]).length) + yoff.get(own.get(n), Vector())
                    balon.append(dict(no=j, p=px(orta), cizgi=True))
                    gorulen.add(j)
            elif tur == 'fis':
                for n in ns[:3]:
                    off = yeni[n][0]
                    if off.length < 0.05:
                        continue
                    u = off.normalized()
                    c = cen[n] + yoff.get(own.get(n), Vector())
                    a0, a1 = c + off + u * 3.0, c + off + u * 0.75
                    if ters:
                        a0, a1 = c + u * 0.75, c + off + u * 2.2
                    oklar.append(dict(a=px(a0), b=px(a1), no=no_(), tur='fis'))
            # vidalar: ekseninde, basin disindan yuvaya (sokumde tersine); alt adim basina en cok 4 ok
            vs = [t for t in it.get('tutucular', []) if t.get('tur') == 'vida' and t.get('p')]
            vs = [t for t in vs if kok(att, mod_of.get(t['parca'])) in kokler]
            for t in vs[:: max(1, len(vs) // 4)][:4]:
                e = D(t.get('e') or (0, 0, 1)).normalized()
                p = Q(t['p']) + yoff.get(mod_of.get(t['parca']), Vector())
                a0, a1 = p + e * 4.6, p + e * 1.2
                if ters:
                    a0, a1 = a1, a0
                oklar.append(dict(a=px(a0), b=px(a1), no=no_(), tur='fis'))
        png = os.path.join(OUT, "adim_%02d.png" % no)
        sc.render.filepath = png
        bpy.ops.render.render(write_still=True)
        with open(os.path.join(OUT, "adim_%02d.json" % no), "w", encoding="utf-8") as f:
            json.dump(dict(id=a['id'], no=no, baslik=a['baslik'], oklar=oklar, balon=balon, w=W, h=H), f, ensure_ascii=False)
        print("ADIM %02d %-4s %-44s yeni %3d  gorunen %3d  ok %2d" % (no, a['id'], a['baslik'][:44], len(yeni), len(gorunur), len(oklar)))
        for n, ob in model.items():
            ob.matrix_world = home[n]


main()
