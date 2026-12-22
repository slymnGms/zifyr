"""Web filminden aktarılan kareyi Cycles ile çizer: Blender -b -P sahne.py -- <plan> <genişlik> <örnek> <çıktı.png>"""
import bpy, json, math, sys, time, numpy as np
from mathutils import Matrix, Vector
PLAN, W, SPP, OUT = sys.argv[sys.argv.index('--')+1:][:4]; W=int(W); SPP=int(SPP)
D=json.load(open('sahne.json')); buf=open('geo.bin','rb').read(); s=next(x for x in D['shots'] if x['id']==PLAN)
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
C=Matrix(((1,0,0,0),(0,0,-1,0),(0,1,0,0),(0,0,0,1))); Ci=C.inverted()
mx=lambda e: C @ Matrix([[e[c*4+r] for c in range(4)] for r in range(4)])          # köşeler three ekseninde kalır
P=lambda v: C.to_3x3() @ Vector(v)
def nodes(name):
    m=bpy.data.materials.new(name); m.use_nodes=True; nt=m.node_tree; b=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED'); return m,nt,b
MC={}
def mat(o):
    d=D['mats'][o['mt']]; n=(d['name'] or '').split('.')[0]; col=tuple(o.get('col') or (0,0,0)); key=(n,col)
    if key in MC: return MC[key]
    m,nt,b=nodes(n or 'x'); N=nt.nodes; L=nt.links; r=d.get('r') or .5; me=d.get('m') or 0
    b.inputs['Base Color'].default_value=(*col,1); b.inputs['Metallic'].default_value=me
    geo=N.new('ShaderNodeNewGeometry'); tc=N.new('ShaderNodeTexCoord')
    ns=N.new('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value=1.6; ns.inputs['Detail'].default_value=8; L.new(tc.outputs['Object'],ns.inputs['Vector'])
    ra=N.new('ShaderNodeMapRange'); ra.inputs['To Min'].default_value=max(.05,r-.09); ra.inputs['To Max'].default_value=min(1,r+.12); L.new(ns.outputs['Fac'],ra.inputs['Value']); L.new(ra.outputs[0],b.inputs['Roughness'])
    fi=N.new('ShaderNodeTexNoise'); L.new(tc.outputs['Object'],fi.inputs['Vector']); fi.inputs['Detail'].default_value=3
    bu=N.new('ShaderNodeBump'); L.new(fi.outputs['Fac'],bu.inputs['Height']); L.new(bu.outputs[0],b.inputs['Normal'])
    fi.inputs['Scale'].default_value=28; bu.inputs['Strength'].default_value=.05; bu.inputs['Distance'].default_value=.02
    if 'body' in n and 'in' not in n.split('_'): b.inputs['Base Color'].default_value=(.0065,.0066,.0072,1); ra.inputs['To Min'].default_value=.34; ra.inputs['To Max'].default_value=.5; bu.inputs['Strength'].default_value=.12; fi.inputs['Scale'].default_value=22
    elif n in('mat_alu','mat_steel','mat_silver','mat_can','mat_rim_lip'):
        mp=N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value=(1,60,60); L.new(tc.outputs['Object'],mp.inputs['Vector']); L.new(mp.outputs[0],fi.inputs['Vector']); fi.inputs['Scale'].default_value=2; bu.inputs['Strength'].default_value=.07
    elif 'pcb' in n: b.inputs['Coat Weight'].default_value=.7; b.inputs['Coat Roughness'].default_value=.12
    elif n=='mat_tire': bu.inputs['Strength'].default_value=.3; fi.inputs['Scale'].default_value=12; b.inputs['Base Color'].default_value=(.014,.014,.015,1)
    elif 'glass' in n or n=='mat_lens': b.inputs['Coat Weight'].default_value=1; b.inputs['Coat Roughness'].default_value=.02
    MC[key]=m; return m
def emis(col,k):
    m,nt,b=nodes('led'); b.inputs['Base Color'].default_value=(0,0,0,1); b.inputs['Emission Color'].default_value=(*col,1); b.inputs['Emission Strength'].default_value=k; return m
MG={}; G0=json.load(open('isik.json'))[PLAN]
def mesh(g,mt):
    k=(g,mt.name)
    if k in MG: return MG[k]
    q=D['geos'][g]; v=np.frombuffer(buf,np.float32,q['v']*3,q['po']); i=np.frombuffer(buf,np.uint32,q['i'],q['io']).astype(np.int32); me=bpy.data.meshes.new('g'); nt=len(i)//3
    me.vertices.add(q['v']); me.vertices.foreach_set('co',v); me.loops.add(nt*3); me.loops.foreach_set('vertex_index',i[:nt*3]); me.polygons.add(nt); me.polygons.foreach_set('loop_start',np.arange(0,nt*3,3,dtype=np.int32)); me.update(calc_edges=True); me.validate()
    if q['no']>=0 and len(me.polygons)==nt:
        me.polygons.foreach_set('use_smooth',np.ones(nt,bool)); me.normals_split_custom_set_from_vertices(np.frombuffer(buf,np.float32,q['v']*3,q['no']).reshape(-1,3))
    me.materials.append(mt); MG[k]=me; return me
def add(me,M): o=bpy.data.objects.new('p',me); o.matrix_world=M; sc.collection.objects.link(o); return o
for o in s['list']:
    d=D['mats'][o['mt']]
    if 'im' in o:
        A=np.array(o['im']).reshape(-1,16); K=o.get('ic') or [1,1,1]*len(A); G={}
        for i,a in enumerate(A):
            c=tuple(K[i*3:i*3+3]); h=max(c)
            if h<.02: continue
            key=tuple(round(x,2) for x in c); G.setdefault(key,emis(tuple(x/h for x in c),min(h,5)*G0.get('led',5)*(.9 if c[0]>4*max(c[1],.001) else 1))); add(mesh(o['g'],G[key]),mx(o['m'])@Matrix([[a[cc*4+r] for cc in range(4)] for r in range(4)]))
        continue
    if d['type']!='MeshStandardMaterial': continue
    if abs(mx(o['m']).determinant())<1e-9: continue
    add(mesh(o['g'],mat(o)),mx(o['m']))
c=s['cam']; p=P(c['p']); z=(p-P(c['t'])).normalized(); x=P(c['up']).cross(z).normalized(); y=z.cross(x)
cd=bpy.data.cameras.new('c'); co=bpy.data.objects.new('c',cd); co.matrix_world=Matrix((( x[0],y[0],z[0],p[0]),(x[1],y[1],z[1],p[1]),(x[2],y[2],z[2],p[2]),(0,0,0,1))); sc.collection.objects.link(co); sc.camera=co
cd.sensor_fit='VERTICAL'; cd.sensor_height=24; cd.angle=math.radians(c['fov']); cd.clip_start=.1; cd.clip_end=9000
th=math.tan(math.radians(c['fov'])/2); R=(c['dof'] or .0012)*1.25*(.55 if PLAN=='kent' else 1)*2*c['fd']*th; cd.dof.use_dof=True; cd.dof.focus_distance=c['fd']; cd.dof.aperture_fstop=cd.lens*1e-3/(2*R); cd.dof.aperture_blades=7
def area(pos,tgt,sx,sy,power,col=(1,1,1)):
    l=bpy.data.lights.new('a','AREA'); l.shape='RECTANGLE'; l.size=sx; l.size_y=sy; l.energy=power; l.color=col; o=bpy.data.objects.new('a',l); o.location=P(pos); o.rotation_euler=(P(tgt)-P(pos)).to_track_quat('-Z','Y').to_euler(); sc.collection.objects.link(o); o.visible_camera=False; return o
tgt=[c['t'][0],5,c['t'][2]]; G=json.load(open('isik.json'))[PLAN]
for l in G['alan']: area(l['p'],l.get('t',tgt),*l['s'],l['g']*1e4,l.get('c',(1,1,1)))
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; bg=next(n for n in w.node_tree.nodes if n.type=='BACKGROUND'); bg.inputs[0].default_value=(.35,.45,.7,1); bg.inputs[1].default_value=G.get('ortam',.01)
if G.get('zemin',True):
    bpy.ops.mesh.primitive_plane_add(size=6000,location=(*G.get('kay',(0,0)),0)); f=bpy.context.object; m,nt,b=nodes('beton'); N=nt.nodes; L=nt.links; f.data.materials.append(m)
    tc=N.new('ShaderNodeTexCoord')
    def noise(sv,dt): n=N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value=sv; n.inputs['Detail'].default_value=dt; L.new(tc.outputs['Object'],n.inputs['Vector']); return n
    def rng(src,a,bb,lo,hi): r=N.new('ShaderNodeMapRange'); r.interpolation_type='SMOOTHSTEP'; r.inputs[1].default_value=a; r.inputs[2].default_value=bb; r.inputs[3].default_value=lo; r.inputs[4].default_value=hi; L.new(src,r.inputs[0]); return r
    su=rng(noise(.022,6).outputs[0],G.get('kuru',.44),G.get('kuru',.44)+.14,0,1)                                      # 0 su birikintisi, 1 nemli beton
    L.new(rng(su.outputs[0],0,1,.035,.34).outputs[0],b.inputs['Roughness'])
    cr=N.new('ShaderNodeMix'); cr.data_type='RGBA'; cr.inputs[6].default_value=(.012,.013,.015,1); cr.inputs[7].default_value=(.016,.0165,.018,1); L.new(noise(.35,10).outputs[0],cr.inputs[0]); L.new(cr.outputs[2],b.inputs['Base Color'])
    bu=N.new('ShaderNodeBump'); bu.inputs['Distance'].default_value=.12; L.new(noise(1.3,12).outputs[0],bu.inputs['Height']); L.new(rng(su.outputs[0],0,1,.015,.4).outputs[0],bu.inputs['Strength']); L.new(bu.outputs[0],b.inputs['Normal']); L.new(rng(su.outputs[0],0,1,.5,.12).outputs[0],b.inputs['Specular IOR Level'])
if G.get('fon'):                                                                       # ufukta ışık alan sis: kameranın karşısına parlaklığı yukarı doğru sönen perde
    d=(P(c['t'])-p); d.z=0; d.normalize(); bpy.ops.mesh.primitive_plane_add(size=1); q=bpy.context.object; q.scale=(5000,900,1); q.location=Vector((p.x,p.y,430))+d*1500; q.rotation_euler=(math.pi/2,0,math.atan2(d.y,d.x)-math.pi/2)
    m,nt,b=nodes('fon'); N=nt.nodes; L=nt.links; q.data.materials.append(m); b.inputs['Base Color'].default_value=(0,0,0,1); b.inputs['Roughness'].default_value=1; b.inputs['Specular IOR Level'].default_value=0
    ge=N.new('ShaderNodeNewGeometry'); se=N.new('ShaderNodeSeparateXYZ'); L.new(ge.outputs['Position'],se.inputs[0]); n=N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value=.0035; n.inputs['Detail'].default_value=6; L.new(ge.outputs['Position'],n.inputs['Vector'])
    ex=N.new('ShaderNodeMath'); ex.operation='MULTIPLY'; ex.inputs[1].default_value=-1/G.get('sis',90); L.new(se.outputs[2],ex.inputs[0]); e2=N.new('ShaderNodeMath'); e2.operation='EXPONENT'; L.new(ex.outputs[0],e2.inputs[0]); mu=N.new('ShaderNodeMath'); mu.operation='MULTIPLY'; L.new(e2.outputs[0],mu.inputs[0]); L.new(n.outputs[0],mu.inputs[1]); m2=N.new('ShaderNodeMath'); m2.operation='MULTIPLY'; m2.inputs[1].default_value=G['fon']; L.new(mu.outputs[0],m2.inputs[0]); L.new(m2.outputs[0],b.inputs['Emission Strength']); b.inputs['Emission Color'].default_value=(.45,.56,.8,1)
for l in G.get('yer',[]): area(l['p'],[l['p'][0],0,l['p'][2]],*l['s'],l['g']*1e4,l['c']).visible_glossy=False
r=sc.render; r.engine='CYCLES'
cy=sc.cycles; cy.device='CPU'; cy.samples=SPP; cy.use_adaptive_sampling=True; cy.adaptive_threshold=.015; cy.use_denoising=True; cy.denoiser='OPENIMAGEDENOISE'; cy.sample_clamp_indirect=8; cy.max_bounces=8; cy.caustics_reflective=False
r.resolution_x=W; r.resolution_y=round(W/2.39/2)*2; r.image_settings.file_format='PNG'; r.filepath=OUT; sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'; sc.view_settings.exposure=G.get('poz',0)
import os
if os.environ.get('YOL'):                                                              # hareketli çekim: kamera yolu kare kare
    Y=json.load(open(os.environ['YOL'])); r.fps=24; r.use_persistent_data=True; r.use_motion_blur=True; r.motion_blur_shutter=.5; co.rotation_mode='QUATERNION'
    for i,k in enumerate(Y,1):
        p=P(k['p']); q=(P(k['t'])-p).to_track_quat('-Z','Y'); co.location=p; co.rotation_quaternion=q; co.keyframe_insert('location',frame=i); co.keyframe_insert('rotation_quaternion',frame=i)
        th=math.tan(math.radians(k['fov'])/2); cd.angle=math.radians(k['fov']); cd.keyframe_insert('lens',frame=i); cd.dof.focus_distance=k['fd']; cd.dof.keyframe_insert('focus_distance',frame=i)
    a,b_=map(int,os.environ['ARA'].split('-')); sc.frame_start=a; sc.frame_end=b_; t=time.time(); bpy.ops.render.render(animation=True); print(f'SURE video {a}-{b_} {time.time()-t:.1f}s'); sys.exit()
t=time.time(); bpy.ops.render.render(write_still=True); print(f'SURE {PLAN} {W} {SPP} {time.time()-t:.1f}s nesne {len(sc.objects)}')
