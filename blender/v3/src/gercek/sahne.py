# -*- coding: utf-8 -*-
"""sahne.py - urun fotografi isigi ve kamera (Cycles). Zemin: koyu mat calisma alti."""
import bpy
import math
import os
from mathutils import Vector


def isik(ad, yer, hedef, boy, guc, renk=(1, 1, 1), boy2=None):
    ld = bpy.data.lights.new(ad, 'AREA')
    ld.energy, ld.color, ld.size = guc, renk, boy
    if boy2:
        ld.shape, ld.size_y = 'RECTANGLE', boy2
    ob = bpy.data.objects.new(ad, ld)
    ob.location = yer
    ob.rotation_euler = (Vector(hedef) - Vector(yer)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(ob)
    return ob


def studyo(c, R, dunya=.35, zemin=None):
    """c: ilgi noktasi, R: konunun yaricapi (cm). Isiklar R ile olceklenir."""
    sc = bpy.context.scene
    c = Vector(c)
    w = bpy.data.worlds.new('studyo')
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes.get('Background')
    yol = os.path.join(bpy.utils.resource_path('LOCAL'), 'datafiles', 'studiolights', 'world', 'interior.exr')      # Blender'in kendi dosyasi: yalniz yansima
    if os.path.exists(yol):
        e = nt.nodes.new('ShaderNodeTexEnvironment')
        e.image = bpy.data.images.load(yol, check_existing=True)
        h = nt.nodes.new('ShaderNodeHueSaturation')
        h.inputs['Saturation'].default_value = .25
        nt.links.new(e.outputs[0], h.inputs['Color'])
        nt.links.new(h.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = dunya
    lp, mx, duz = (nt.nodes.new('ShaderNode' + q) for q in ('LightPath', 'MixShader', 'Background'))      # fon duz koyu gri; ortam yalniz yansimada gorunur
    duz.inputs[0].default_value = (.022, .024, .027, 1)
    cik = nt.nodes.get('World Output')
    nt.links.new(lp.outputs['Is Camera Ray'], mx.inputs[0])
    nt.links.new(bg.outputs[0], mx.inputs[1])
    nt.links.new(duz.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], cik.inputs[0])
    sc.world = w
    k = R * R
    isik('ana', c + Vector((-1.6, 1.3, 2.4)) * R, c, 1.5 * R, 34 * k, (1, .97, .93))
    isik('dolgu', c + Vector((2.2, -1.2, 1.5)) * R, c, 2.2 * R, 11 * k, (.86, .92, 1))
    isik('kontur', c + Vector((.6, 2.6, .9)) * R, c, 1.8 * R, 16 * k, (.92, .96, 1), .5 * R)
    if zemin is not None:
        me = bpy.data.meshes.new('zemin')
        s = R * 30
        me.from_pydata([(c.x - s, c.y - s, zemin), (c.x + s, c.y - s, zemin), (c.x + s, c.y + s, zemin), (c.x - s, c.y + s, zemin)], [], [(0, 1, 2, 3)])
        m = bpy.data.materials.new('zemin')
        m.use_nodes = True
        b = m.node_tree.nodes.get('Principled BSDF')
        b.inputs['Base Color'].default_value = (.11, .115, .12, 1)
        b.inputs['Roughness'].default_value = .55
        me.materials.append(m)
        sc.collection.objects.link(bpy.data.objects.new('zemin', me))


def kamera(yer, hedef, lens=85, f=None, odak=None, yukari='Y', duz=None):
    cd = bpy.data.cameras.new('kam')
    cd.lens = lens
    cd.clip_start, cd.clip_end = .1, 2000
    if duz:
        cd.type, cd.ortho_scale = 'ORTHO', duz
    ob = bpy.data.objects.new('kam', cd)
    ob.location = yer
    ob.rotation_euler = (Vector(hedef) - Vector(yer)).to_track_quat('-Z', yukari).to_euler()
    if f:
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = f
        cd.dof.focus_distance = (Vector(odak or hedef) - Vector(yer)).length
    sc = bpy.context.scene
    sc.collection.objects.link(ob)
    sc.camera = ob
    return ob


def cycles(w, h, ornek=96):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    cy = sc.cycles
    try:
        p = bpy.context.preferences.addons['cycles'].preferences
        p.compute_device_type = 'METAL'
        p.get_devices()
        for d in p.devices:
            d.use = d.type == 'METAL'
        cy.device = 'CPU' if os.environ.get('CIZ_CPU') else 'GPU'      # grafik bellegi baska oturumlarla paylasiliyor
    except Exception as e:
        print('GPU yok:', e)
    cy.samples = ornek
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = .02
    cy.use_denoising = True
    cy.denoiser = 'OPENIMAGEDENOISE'
    cy.max_bounces, cy.transmission_bounces, cy.glossy_bounces = 6, 6, 4
    cy.sample_clamp_indirect = 6
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.view_settings.view_transform = 'AgX'
    try:
        sc.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass
    sc.render.use_compositing = False


def cek(yol, kalite=90):
    sc = bpy.context.scene
    sc.render.image_settings.file_format = 'JPEG'
    sc.render.image_settings.quality = kalite
    sc.render.filepath = yol
    bpy.ops.render.render(write_still=True)
    print('CIZIM', yol)
