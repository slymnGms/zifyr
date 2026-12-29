"""Tanılama'daki parça gösterimi için küçük 3D model: assets/model/zifyr_v3.glb → pi/static/ariza-model.bin

    tools/ariza_model.sh      # modeli yalnız okur; Blender dosyasına ve GLB'ye yazmaz

"-- parca" ile iPhone uygulamasının parça ve montaj modeli yazılır: parca-kod.json'daki bütün parçalar, daha az üçgenle (Zifyr/parca-model.bin).

Araçta internet yok ve telefonun çizmesi gerekiyor: gövde sadeleştirilmiş siluet olarak, ariza-cozum.json'daki parçalar ayrı ayrı yazılır.
Biçim: "ZFA1", u32 başlık boyu, JSON başlık (4 bayta doldurulur), bütün köşeler int16 x,y,z,0 (0,01 cm), sonra bütün üçgenler uint16 (nesne içi sıra).
Eksenler Blender'daki gibi: x sol, −y burun, z yukarı."""
import bpy, json, struct, sys, array
from pathlib import Path
KOK = Path(__file__).resolve().parents[1]
HEPSI = "parca" in sys.argv
T = json.loads((KOK / ("pi/static/parca-kod.json" if HEPSI else "pi/static/ariza-cozum.json")).read_text(encoding="utf-8"))
PARCA = sorted({d for p in T["parcalar"].values() for d in p.get("dugum", []) + p.get("komsu", [])} | ({d for a in T["adimlar"] for d in a["dugum"]} if HEPSI else set()))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(KOK / "assets/model/zifyr_v3.glb"))
bpy.context.view_layer.update()
ob = {o.name: o for o in bpy.data.objects if o.type == "MESH"}
GOVDE = sorted(n for n in ob if n.startswith(("body_", "fin_L", "fin_R", "finbase_", "wheel_")) and not n.startswith("body_post"))
if eksik := [n for n in PARCA if n not in ob]:
    if not HEPSI or len(eksik) > 12:                    # küçük bağlantı parçaları web modelinde birleşik olabilir
        sys.exit(f"HATA modelde olmayan parça: {eksik}")
    print(f"ARIZA modelde ayrı durmayan: {eksik}")
    PARCA = [n for n in PARCA if n in ob]

def sade(o, hedef):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True); bpy.context.view_layer.objects.active = o
    if o.data.users > 1: o.data = o.data.copy()
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=0.02); bpy.ops.mesh.quads_convert_to_tris()
    bpy.ops.object.mode_set(mode="OBJECT")
    if len(o.data.polygons) > hedef:
        m = o.modifiers.new("d", "DECIMATE"); m.ratio = hedef / len(o.data.polygons)
        bpy.ops.object.modifier_apply(modifier=m.name)
    o.data.calc_loop_triangles()
    kose = [o.matrix_world @ v.co for v in o.data.vertices]
    return kose, [i for t in o.data.loop_triangles for i in t.vertices]

koseler, ucgen, nesne = array.array("h"), array.array("H"), {}
for n in sorted(set(PARCA) | set(GOVDE)):
    k, u = sade(ob[n], 420 if n.startswith("wheel") else 520 if n in GOVDE else 110 if HEPSI else 260)
    nesne[n] = [len(koseler) // 4, len(k), len(ucgen), len(u)]
    for v in k: koseler.extend([round(v.x * 100), round(v.y * 100), round(v.z * 100), 0])
    ucgen.extend(u)
# Uygulama akımı bu yolla çizer (IcGorunum.swift): kabloların gerçek yolu, tools/kablo_orta.py
ek = {"kablo": {k: v["p"] for k, v in json.loads((KOK / "assets/model/zifyr_v3.json").read_text(encoding="utf-8"))["kablo"].items() if k in ("J_BAT", "J_ESC", "M_A", "M_B", "M_C")}} if HEPSI else {}
bas = json.dumps({"govde": GOVDE, "nesne": nesne, "kose": len(koseler) // 4, "ucgen": len(ucgen), **ek}, separators=(",", ":")).encode()
bas += b" " * (-len(bas) % 4)
cikti = KOK / ("simulasyon/uygulama/ios/Zifyr/parca-model.bin" if HEPSI else "pi/static/ariza-model.bin")
cikti.write_bytes(b"ZFA1" + struct.pack("<I", len(bas)) + bas + koseler.tobytes() + ucgen.tobytes())
print(f"ARIZA {len(nesne)} nesne, {len(ucgen) // 3} üçgen, {cikti.stat().st_size / 1000:.0f} kB")
