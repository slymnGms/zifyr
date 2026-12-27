# -*- coding: utf-8 -*-
"""
alt_taban_test.py - alt taban ve havalandirma parcalarinin denetimi (out/montaj.blend uzerinde, -b).

    /Applications/Blender.app/Contents/MacOS/Blender -b out/montaj.blend -P tools/alt_taban_test.py

1. Yapi: paneller, conta, drenaj, hava kutusu, filtre, iki fan, panjur, sensorler var mi; koke bagli mi.
2. Hareket: direksiyon (-1, 0, +1) x suspansiyon (tam esneme, serbest, tam sikisma; dort teker birlikte ve capraz)
   pozlarinda alt taban / havalandirma parcalari ile teker, salincak, mafsal, saft, rot, amortisor carpismasi 0 olmali.
3. Sabit: bu parcalar sasi, elektronik, isik, eklenti, iskelet ve govde parcalarinin icine girmemeli
   (parcalar 0.15 mm iceri cekilerek denenir: ayni duzlemde temas eden conta yuzeyleri carpma sayilmaz).
4. Kablo: fan, kanal, panel ile kablo / fis / klips kesisimi 0 olmali.
5. Yerden yukseklik: hicbir parca sasi plakasinin altina inmemeli.
Sonuc out/alt_taban_test.json; hata varsa cikis kodu 1. sozlesme_test.py bu dosyayi 6. bolum olarak cagirir.
"""
import json
import os
import sys
import bpy
import bmesh
from mathutils.bvhtree import BVHTree

OUT = os.environ.get("BAT_OUT") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out")
BENIM = ('alt_panel_', 'alt_conta', 'alt_drenaj', 'vida_alt_', 'hava_', 'filtre_', 'fan_emis', 'fan_ara', 'fan_govde', 'cikis_', 'sensor_T_', 'sensor_su_', 'kopru_', 'on_perde', 'giris_', 'rakor_')
GEREKLI = ('alt_panel_burun', 'alt_panel_orta_L', 'alt_panel_orta_R', 'alt_panel_kuyruk', 'alt_conta', 'alt_drenaj', 'vida_alt_1',
           'on_perde', 'fan_govdesi', 'filtre_kaseti', 'fan_emis', 'kopru_kanali', 'cikis_panjuru')
try:                                               # opsiyon 'sht40' acikken hava sicakligi sensorleri de gerekli (mimari-tur3.md § 2b)
    import json as _json
    if _json.load(open(os.path.join(os.path.dirname(OUT.rstrip('/')), 'moduller.json'), encoding='utf-8')).get('opsiyon', {}).get('sht40') or os.environ.get('BAT_OPSIYON') == 'hepsi':
        GEREKLI += ('sensor_T_giris', 'sensor_T_cikis')
except Exception:
    pass
HAREKETLI = ('wheel_', 'arm_', 'knuckle_', 'upright_', 'dogbone_', 'tierod_', 'ulink_', 'shockb_', 'shockr_', 'spring_')
KABLO = ('kb_', 'fis_', 'klips_', 'spiral_')
# bilerek temas edenler (conta - komsu yuzey, vida - iskelet gobegi): carpma sayilmaz
IZINLI = (('alt_conta', 'body_'), ('alt_conta', 'chassis_plate'), ('alt_conta', 'side_guards'), ('alt_conta', 'bumper_front'),
          ('hava_conta', 'bumper_front'), ('hava_conta', 'chassis_plate'), ('vida_alt_', 'frame_'), ('vida_alt_', 'alt_panel_'), ('vida_alt_', 'carrier_'), ('vida_alt_', 'deck_plate'), ('alt_panel_', 'frame_kulak_'), ('kopru_kanali', 'frame_nodes'), ('kopru_kanali', 'vida_hava'), ('hava_karti', 'vida_havakart'),
          ('fan_emis', 'fis_hava_'), ('fan_emis', 'kb_hava_'), ('vida_hava', 'frame_'),
          ('sensor_T_cikis', 'fis_govde_TC'),
          ('fan_govdesi', 'kb_hava_X6'), ('fan_govdesi', 'fis_hava_X6_B'), ('hava_tipa', 'on_perde'),         # fanin kendi teli govdeden cikar; TPU tipa pencereye sikisir
          ('fan_govdesi', 'klips_hava_'), ('kopru_kanali', 'klips_hava_'), ('on_perde', 'klips_hava_'))      # baskili kablo eyeri: kanal parcasinin kendi direği          # sensorun kendi soketine takili fis
CEK = 0.015


def benim(n):
    return n.startswith(BENIM) and not n.startswith('fan_horn')


def agac(ob, dg, cek=0.0):
    e = ob.evaluated_get(dg)
    bm = bmesh.new()
    bm.from_mesh(e.data)
    if cek:
        bm.normal_update()
        for v in bm.verts:
            v.co -= v.normal * cek
    bm.transform(e.matrix_world)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    t = BVHTree.FromBMesh(bm)
    z = min((v.co.z for v in bm.verts), default=99.0)
    bm.free()
    return t, z


def main():
    hata, rapor = [], {}
    ctl = bpy.data.objects.get("BAT_Kontrol")
    car = bpy.data.collections.get("zifyr")
    if ctl is None or car is None:
        return ["BAT_Kontrol / zifyr koleksiyonu yok"], rapor
    obs = {ob.name: ob for ob in car.all_objects if ob.type == 'MESH' and len(ob.data.polygons)}
    mine = sorted(n for n in obs if benim(n))
    # ---- 1. yapi
    eksik = [n for n in GEREKLI if n not in obs]
    if eksik:
        hata.append("eksik parca: %s" % eksik)
    for n in mine:
        p = obs[n]
        while p.parent is not None:
            p = p.parent
        if p != ctl:
            hata.append("koke bagli degil: " + n)
    rapor['parca'] = mine

    def poz(**kw):
        for k in ('steer', 'susp_fl', 'susp_fr', 'susp_rl', 'susp_rr', 'body_pitch', 'body_roll', 'fin', 'airbrake', 'shield'):
            if k in ctl:
                ctl[k] = float(kw.get(k, 0.0))
        ctl.update_tag()
        bpy.context.view_layer.update()
        return bpy.context.evaluated_depsgraph_get()

    dg = poz()
    T = {n: agac(obs[n], dg, CEK) for n in mine}
    # ---- 5. yerden yukseklik
    ride = min(agac(obs[n], dg)[1] for n in obs if n.startswith('chassis_plate')) if any(n.startswith('chassis_plate') for n in obs) else 1.2
    alcak = {n: round(z + CEK, 3) for n, (t, z) in T.items() if z + CEK < ride - 0.005}
    rapor['en_alt_z'] = round(min(z for t, z in T.values()) + CEK, 3) if T else None
    rapor['sasi_alti_z'] = round(ride, 3)
    if alcak:
        hata.append("sasi plakasinin altina inen parca: %s" % alcak)
    # ---- 2. hareket
    droop = -1.4 / 1.6
    if 'droop_m' in ctl and 'susp_travel_m' in ctl:
        droop = -float(ctl['droop_m']) / float(ctl['susp_travel_m'])
    pozlar = []
    for st in (-1.0, 0.0, 1.0):
        for s in (droop, 0.0, 1.0):
            pozlar.append(dict(steer=st, susp_fl=s, susp_fr=s, susp_rl=s, susp_rr=s))
        pozlar.append(dict(steer=st, susp_fl=1.0, susp_fr=droop, susp_rl=droop, susp_rr=1.0))
        pozlar.append(dict(steer=st, susp_fl=droop, susp_fr=1.0, susp_rl=1.0, susp_rr=droop))
    hareketli = [n for n in obs if n.startswith(HAREKETLI)]
    carp = {}
    oynadi = False
    z0 = obs['wheel_FL'].evaluated_get(dg).matrix_world.translation.z if 'wheel_FL' in obs else 0
    for pz in pozlar:
        dg = poz(**pz)
        if 'wheel_FL' in obs and abs(obs['wheel_FL'].evaluated_get(dg).matrix_world.translation.z - z0) > 0.5:
            oynadi = True
        for h in hareketli:
            th, _ = agac(obs[h], dg)
            for n, (t, _) in T.items():
                k = len(t.overlap(th))
                if k:
                    key = "%s x %s" % (n, h)
                    carp[key] = max(carp.get(key, 0), k)
    dg = poz()
    if not oynadi:
        hata.append("suspansiyon pozlari uygulanamadi (susp_* surucusu oynamiyor)")
    rapor['hareket'] = dict(poz=len(pozlar), esneme=round(droop, 3), hareketli_parca=len(hareketli), carpisma=carp)
    if carp:
        hata.append("alt taban / havalandirma - hareketli parca carpismasi: %s" % carp)
    # ---- 3. sabit parcalar + 4. kablolar
    sabit, kablo = {}, {}
    for n2, ob in obs.items():
        if benim(n2) or n2.startswith(HAREKETLI) or n2.startswith("LED_chain"):
            continue
        t2, _ = agac(ob, dg)
        for n, (t, _) in T.items():
            if any(n.startswith(a) and n2.startswith(b) for a, b in IZINLI):
                continue
            k = len(t.overlap(t2))
            if k:
                (kablo if n2.startswith(KABLO) else sabit)["%s x %s" % (n, n2)] = k
    rapor['sabit_carpisma'] = sabit
    rapor['kablo_carpisma'] = kablo
    if sabit:
        hata.append("alt taban / havalandirma - sabit parca kesisimi: %s" % sabit)
    if kablo:
        hata.append("alt taban / havalandirma - kablo kesisimi: %s" % kablo)
    print("ALT TABAN TESTI: %d parca, %d poz x %d hareketli parca: carpisma %d; sabit kesisim %d; kablo kesisimi %d; en alt z %.2f (sasi alti %.2f)" % (
        len(mine), len(pozlar), len(hareketli), len(carp), len(sabit), len(kablo), rapor['en_alt_z'] or 0, ride))
    return hata, rapor


def calistir():
    hata, rapor = main()
    rapor['hatalar'] = hata
    os.makedirs(OUT, exist_ok=True)
    tmp = os.path.join(OUT, "alt_taban_test.json.yaz")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(rapor, f, indent=1, ensure_ascii=False)
    os.replace(tmp, os.path.join(OUT, "alt_taban_test.json"))
    for h in hata:
        print("HATA:", h)
    return hata, rapor


if __name__ == "__main__":
    h, _ = calistir()
    print("ALT TABAN TESTI: %s (%d hata)" % ("GECTI" if not h else "KALDI", len(h)))
    sys.exit(1 if h else 0)
