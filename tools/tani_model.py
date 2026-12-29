"""Zifyr Tanı'nın hafif modeli: assets/model/zifyr_v3.glb → pi/static/uc/model/tani.glb

    tools/tani_model.sh      # asıl modeli yalnız okur

Tanı ekranı (pi/static/tani-sahne.js) her şeye kendi malzemesini verir, gövde ile şasiyi tek ağda toplar, vidaları atar. Bu iş burada önceden yapılır:
doku, malzeme ve vida yazılmaz, gövde ile şasi birer ağ olur. Ölçümü olan parçalar, tekerler ve kablolar adlarıyla ayrı kalır.
Ayırma kuralı tani-sahne.js → yukle ile aynıdır; kaynak modelin özeti dosyaya yazılır, test eskiyeni yakalar."""
import bpy, hashlib, json, os, re, struct, sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
KAYNAK, HEDEF = KOK / "assets/model/zifyr_v3.glb", KOK / "pi/static/uc/model/tani.glb"
PARCA = set(json.loads(os.environ["TANI_PARCA"]))                # tani-parca.js → PARCALAR.dugum
KB = re.compile(r"^(?:kb|fis)_(?:arka|hava|iskelet|kaput|kat|on|pil|sasi|yan_[LR])_(.+?)(?:__\w+)?$")
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(KAYNAK))
bpy.context.view_layer.update()


def soy(o):
    while o:
        yield o
        o = o.parent


def tur(o):
    """(tür, kablo kodu); tür: parca, teker, govde, sasi, kablo, vida"""
    ad = [a.name for a in soy(o)]
    if any(a.startswith("wheel_") for a in ad):
        return "teker", None
    if any(a in PARCA for a in ad):
        return "parca", None
    if o.name.startswith("vida_"):
        return "vida", None
    grup = next((a for a in reversed(ad) if re.match(r"\d+_", a)), "")
    if grup.startswith("5_"):
        m = next((m for m in map(KB.match, ad) if m), None)
        return "kablo", (re.sub(r"_[AB]$" if m[0].startswith("fis_") else r"_\d+$", "", m[1]) if m else "")
    return ("govde" if grup.startswith(("4_", "12_", "8_")) else "sasi"), None


def sade(o, aci, oran=1.0, keskin=0.6):
    """Görünüşü bozmadan inceltir: aynı köşeler birleşir, düz yüzeydeki üçgenler azalır, keskin kenar keskin kalır"""
    d = o.data
    d.materials.clear()
    while d.uv_layers:
        d.uv_layers.remove(d.uv_layers[0])
    while d.color_attributes:
        d.color_attributes.remove(d.color_attributes[0])
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    if d.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=0.0005 / max(1e-6, max(o.matrix_world.to_scale())))
    if aci:
        bpy.ops.mesh.dissolve_limited(angle_limit=aci * 3.14159 / 180)
    bpy.ops.mesh.quads_convert_to_tris()
    bpy.ops.object.mode_set(mode="OBJECT")
    if oran < 1:
        m = o.modifiers.new("d", "DECIMATE")
        m.ratio = oran
        bpy.ops.object.modifier_apply(modifier=m.name)
    d.shade_smooth()
    d.set_sharp_from_angle(angle=keskin)


def birlestir(L, ad):
    for o in L:
        if o.data.users > 1:
            o.data = o.data.copy()
    bpy.ops.object.select_all(action="DESELECT")
    for o in L:
        o.select_set(True)
    bpy.context.view_layer.objects.active = L[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(L) > 1:
        bpy.ops.object.join()
    L[0].name = ad
    return L[0]


K = {}
for o in [o for o in bpy.data.objects if o.type == "MESH"]:
    t, kod = tur(o)
    K.setdefault((t, kod), []).append((o, next((a.name for a in soy(o) if KB.match(a.name)), "")))
for o, _ in K.pop(("vida", None), []):
    bpy.data.objects.remove(o)
islenen = set()
for (t, kod), L in K.items():
    if t in ("govde", "sasi"):
        sade(birlestir([o for o, _ in L], {"govde": "4_govde", "sasi": "1_sasi"}[t]), 0.5 if t == "govde" else 1.0, 0.5 if t == "govde" else 1.0, 0.03 if t == "govde" else 0.6)      # gövde kırık yüzeylidir: 2°’lik kat bile keskin kalır
    elif t == "kablo":                                            # kodu olan adla tek ağ; üst grup adı da korunur
        ad = L[0][1] or L[0][0].name
        ata = bpy.data.objects.get("5_kablo") or bpy.data.objects.new("5_kablo", None)
        if not ata.users_collection:
            bpy.context.scene.collection.objects.link(ata)
        es = bpy.data.objects.get(ad)
        o = birlestir([o for o, _ in L], "gecici")
        if es and es != o and es.type == "EMPTY":
            es.name = ad + "_eski"
        o.name = ad
        o.parent = ata
        sade(o, 2.0)
    else:
        for o, _ in L:
            if o.data.name not in islenen:
                islenen.add(o.data.name)
                sade(o, 1.0)
while bos := [o for o in bpy.data.objects if o.type != "MESH" and not o.children]:
    for o in bos:
        bpy.data.objects.remove(o)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.export_scene.gltf(filepath=str(HEDEF), export_format="GLB", use_selection=True, export_yup=True, export_cameras=False, export_animations=False,
                          export_materials="NONE", export_texcoords=False, export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
                          export_draco_position_quantization=13, export_draco_normal_quantization=8)

b = HEDEF.read_bytes()
n = struct.unpack("<I", b[12:16])[0]


def ag(b):
    """Üçgen verisi. Başlık katılmaz: açık kopyada adlar değişir, ağ aynı kalır"""
    return b[20 + struct.unpack("<I", b[12:16])[0]:]


def kisa(o):
    if isinstance(o, float):
        return round(o, 6)
    return {k: kisa(v) for k, v in o.items() if (k, v) != ("mode", 4)} if isinstance(o, dict) else [kisa(v) for v in o] if isinstance(o, list) else o


j = kisa(json.loads(b[20:20 + n]))
j["asset"] = {"version": "2.0", "extras": {"kaynak": hashlib.sha256(ag(KAYNAK.read_bytes())).hexdigest()[:16]}}
for i, m in enumerate(j["meshes"]):
    m.pop("name", None)                                           # ağ adı kullanılmaz, düğüm adı yeter
j = json.dumps(j, separators=(",", ":"), ensure_ascii=False).encode()
j += b" " * (-len(j) % 4)
kalan = b[20 + n:]
HEDEF.write_bytes(b[:8] + struct.pack("<II", 20 + len(j) + len(kalan), len(j)) + b[16:20] + j + kalan)
print("TANI", len([o for o in bpy.data.objects if o.type == "MESH"]), "parça,", sum(len(o.data.loop_triangles) or len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH"),
      "üçgen,", HEDEF.stat().st_size // 1000, "kB, başlık", len(j) // 1000, "kB")
