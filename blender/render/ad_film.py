"""Kapanış yazısını ıslak zemin üstünde Cycles ile çizer (harfler: logo.py). Blender -b -P ad_film.py -- <genişlik> <örnek> <çıktı klasörü> [kare no ...]"""
import bpy, json, math, os, sys, time, tempfile
D=os.path.dirname(os.path.abspath(__file__)); a=sys.argv[sys.argv.index('--')+1:]; W,SPP,OUT=int(a[0]),int(a[1]),a[2]
i0=json.load(open(os.path.join(os.environ.get('VERI','.'),'p_54.json')))['kare'][0]['i']; T_AD=.05+117.05*.6
K=[int(x) for x in a[3:]] or range(i0,1728); K=[i for i in K if not os.path.exists(f'{OUT}/f_{i:04d}.png')]
TMP=os.environ.get('LOGO') or tempfile.mkdtemp()
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; w=bpy.data.worlds.new('w'); sc.world=w; w.color=(0,0,0); w.use_nodes=True
next(n for n in w.node_tree.nodes if n.type=='BACKGROUND').inputs[1].default_value=0
def malz(ad): m=bpy.data.materials.new(ad); m.use_nodes=True; n=m.node_tree.nodes; return m,n,m.node_tree.links,next(x for x in n if x.type=='BSDF_PRINCIPLED')
EN,BOY=53.1,20                                                              # logo.py karesinin birim ölçüsü (payla)
bpy.ops.mesh.primitive_plane_add(size=1,location=(0,0,BOY/2-3.4),rotation=(math.pi/2,0,0)); o=bpy.context.object; o.scale=(EN,BOY,1)
m=bpy.data.materials.new('yazi'); m.use_nodes=True; n=m.node_tree.nodes; l=m.node_tree.links; n.clear(); o.data.materials.append(m)
im=n.new('ShaderNodeTexImage'); em=n.new('ShaderNodeEmission'); tr=n.new('ShaderNodeBsdfTransparent'); ad=n.new('ShaderNodeAddShader'); ou=n.new('ShaderNodeOutputMaterial'); sp=n.new('ShaderNodeSeparateColor'); gu=n.new('ShaderNodeMapRange'); gu.inputs[3].default_value=.75; gu.inputs[4].default_value=3.2; l.new(im.outputs[0],sp.inputs[0]); l.new(sp.outputs[1],gu.inputs[0]); l.new(gu.outputs[0],em.inputs[1])   # kırmızı pembeye kaçmasın
l.new(im.outputs[0],em.inputs[0]); l.new(em.outputs[0],ad.inputs[0]); l.new(tr.outputs[0],ad.inputs[1]); l.new(ad.outputs[0],ou.inputs[0])
bpy.ops.mesh.primitive_plane_add(size=4000); f=bpy.context.object; m,n,l,b=malz('beton'); f.data.materials.append(m); tc=n.new('ShaderNodeTexCoord')
def gur(s,d): x=n.new('ShaderNodeTexNoise'); x.inputs['Scale'].default_value=s; x.inputs['Detail'].default_value=d; l.new(tc.outputs['Object'],x.inputs['Vector']); return x.outputs[0]
def ara(s,p,q,lo,hi): r=n.new('ShaderNodeMapRange'); r.interpolation_type='SMOOTHSTEP'; [setattr(r.inputs[i+1],'default_value',v) for i,v in enumerate((p,q,lo,hi))]; l.new(s,r.inputs[0]); return r.outputs[0]
su=ara(gur(.07,6),.5,.68,0,1); b.inputs['Base Color'].default_value=(.012,.0125,.014,1); l.new(ara(su,0,1,.05,.36),b.inputs['Roughness'])
bu=n.new('ShaderNodeBump'); bu.inputs['Distance'].default_value=.06; l.new(gur(1.6,12),bu.inputs['Height']); l.new(ara(su,0,1,.03,.4),bu.inputs['Strength']); l.new(bu.outputs[0],b.inputs['Normal'])
c=bpy.data.objects.new('c',bpy.data.cameras.new('c')); sc.collection.objects.link(c); sc.camera=c; c.data.lens=50; c.data.clip_end=9000
r=sc.render; r.engine='CYCLES'; cy=sc.cycles; cy.device='CPU'; cy.samples=SPP; cy.use_denoising=True; cy.denoiser='OPENIMAGEDENOISE'; cy.max_bounces=5; cy.transparent_max_bounces=8; cy.sample_clamp_indirect=6; r.use_persistent_data=False
r.resolution_x=W; r.resolution_y=round(W/2.39/2)*2; r.image_settings.file_format='PNG'; sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'
os.makedirs(OUT,exist_ok=True); t0=time.time()
for i in K:
    t=i/24-T_AD; u=max(0,t)/1.72; c.location=(0,-118+7*u,8.6-.5*u); c.rotation_euler=(math.radians(88.1),0,0)      # yavaşça yaklaşan alçak kamera
    p=f'{TMP}/l_{i:04d}.png'; os.system(f'/usr/bin/env python3 "{D}/logo.py" kare {t:.5f} 1600 "{p}"') if not os.path.exists(p) else None
    g=bpy.data.images.load(p); im.image=g; y=f'{OUT}/f_{i:04d}.png'; r.filepath=y[:-4]+'.yarim.png'; bpy.ops.render.render(write_still=True); os.replace(y[:-4]+'.yarim.png',y); bpy.data.images.remove(g)
print(f'SURE ad {len(K)} kare {(time.time()-t0)/max(1,len(K)):.1f}s/kare',flush=True)
