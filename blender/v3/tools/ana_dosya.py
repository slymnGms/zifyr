"""Tek ana Blender dosyası: blender/zifyr.blend.
    Blender -b --factory-startup -P tools/ana_dosya.py
out/montaj_gercek.blend (gerçekçi araç) üstüne stand, aksesuar ve römork kendi koleksiyonlarında eklenir (kapalı gelir);
dokular dosyanın içine gömülür, başka klasöre bağlı değildir. Sürüm: blender/v3/SURUM. Kaynak yine src/: bu dosyada elle
yapılan değişiklik bir sonraki üretimde silinir."""
import os
import bpy
V3 = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')); OUT = os.path.join(V3, 'out')
HEDEF = os.path.join(V3, '..', 'zifyr.blend'); SURUM = open(os.path.join(V3, 'SURUM')).read().strip()
EK = (('stand', '20_Stand'), ('aksesuar', '21_Aksesuar'), ('romork', '22_Romork'))
bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, 'montaj_gercek.blend'))
sahne = bpy.context.scene; sahne.name = 'Zifyr'; sahne['zifyr_surum'] = SURUM
for ad, kol in EK:
    yol = os.path.join(OUT, ad + '.blend')
    if not os.path.exists(yol): print('ATLANDI', ad); continue
    with bpy.data.libraries.load(yol, link=False) as (k, h): h.objects = list(k.objects)
    c = bpy.data.collections.new(kol); sahne.collection.children.link(c)
    for o in h.objects:
        if o is not None: c.objects.link(o)
    bpy.context.view_layer.layer_collection.children[kol].exclude = True
    print(kol, len(c.objects))
eksik = []
for i in bpy.data.images:
    if i.source != 'FILE' or i.packed_file or not i.filepath: continue
    p = bpy.path.abspath(i.filepath)
    if '/blender/v3/doku/' in p: p = os.path.join(V3, 'doku', p.split('/blender/v3/doku/', 1)[1])
    if not os.path.exists(p): eksik.append(p); continue
    i.filepath = p; i.reload(); i.pack(); i.filepath = '//v3/doku/' + os.path.relpath(p, os.path.join(V3, 'doku'))
if eksik: raise SystemExit('HATA eksik doku: ' + ', '.join(eksik))
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(HEDEF), compress=True, relative_remap=False)
print('GEÇTİ', SURUM, len(bpy.data.objects), 'nesne', sum(bool(i.packed_file) for i in bpy.data.images), 'gömülü doku', round(os.path.getsize(HEDEF) / 1e6, 1), 'MB')
