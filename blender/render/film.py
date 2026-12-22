"""Filmin bir planını Cycles ile çizer (veri: aktar.js). Blender -b -P film.py -- <plan no> <kareler> <genişlik> <örnek> <çıktı klasörü>
kareler: 'orta', '12' (planın 12. karesi) ya da '0-29'. Var olan kare atlanır; yarım kalan çizim aynı komutla sürer."""
import bpy, json, math, os, sys, time, numpy as np
from mathutils import Matrix, Vector
no, ks, W, SPP, OUT = sys.argv[sys.argv.index('--')+1:][:5]; no=int(no); W=int(W); SPP=int(SPP); t0=time.time()
V=os.environ.get('VERI','.'); D=json.load(open(f'{V}/p_{no:02d}.json',encoding='utf-8')); GF=json.load(open(f'{V}/geo_film.json',encoding='utf-8')); buf=open(f'{V}/geo_film.bin','rb').read()
AY=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'film_isik.json'),encoding='utf-8')); A={**AY['*'],**AY.get(D['id'],{})}
n=len(D['kare']); sec=[n//2] if ks=='orta' else list(range(int(ks.split('-')[0]),min(n,int(ks.split('-')[-1])+1)))
sec=[i for i in sec if not os.path.exists(f"{OUT}/f_{D['kare'][i]['i']:04d}.png")]
if not sec: print('TAMAM',no,D['id'],'yeni kare yok'); sys.exit()
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; bpy.context.preferences.edit.keyframe_new_interpolation_type='LINEAR'
C=Matrix(((1,0,0,0),(0,0,-1,0),(0,1,0,0),(0,0,0,1))); C3=C.to_3x3(); P=lambda v: C3@Vector(v)
mx=lambda e: C@Matrix([[e[c*4+r] for c in range(4)] for r in range(4)])
def yeni(ad):
    m=bpy.data.materials.new(ad); m.use_nodes=True; nt=m.node_tree; return m,nt,next(x for x in nt.nodes if x.type=='BSDF_PRINCIPLED')
MC={}
def mat(u):
    d=GF['mt'][u]; ad=(d['name'] or '').split('.')[0]; col=tuple(d.get('c') or (0,0,0)); key=(ad,col)
    if key in MC: return MC[key]
    m,nt,b=yeni(ad or 'x'); N=nt.nodes; L=nt.links; r=.5 if d.get('r') is None else d['r']; I=b.inputs
    I['Base Color'].default_value=(*col,1); I['Metallic'].default_value=d.get('m') or 0
    tc=N.new('ShaderNodeTexCoord'); ns=N.new('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value=1.6; ns.inputs['Detail'].default_value=8; L.new(tc.outputs['Object'],ns.inputs['Vector'])
    ra=N.new('ShaderNodeMapRange'); lo,hi=ra.inputs['To Min'],ra.inputs['To Max']; lo.default_value=max(.05,r-.06); hi.default_value=min(1,r+.08); L.new(ns.outputs[0],ra.inputs['Value']); L.new(ra.outputs[0],I['Roughness'])
    fi=N.new('ShaderNodeTexNoise'); fi.inputs['Detail'].default_value=3; fi.inputs['Scale'].default_value=28; L.new(tc.outputs['Object'],fi.inputs['Vector'])
    bu=N.new('ShaderNodeBump'); bu.inputs['Strength'].default_value=.05; bu.inputs['Distance'].default_value=.02; L.new(fi.outputs[0],bu.inputs['Height']); L.new(bu.outputs[0],I['Normal'])
    if ad=='mat_body': I['Base Color'].default_value=(.0055,.0056,.0062,1); lo.default_value=.38; hi.default_value=.45; bu.inputs['Strength'].default_value=.1; fi.inputs['Scale'].default_value=22
    elif ad in('mat_alu','mat_steel','mat_silver','mat_can','mat_rim_lip'):
        mp=N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value=(1,60,60); L.new(tc.outputs['Object'],mp.inputs['Vector']); L.new(mp.outputs[0],fi.inputs['Vector']); fi.inputs['Scale'].default_value=2; bu.inputs['Strength'].default_value=.06
    elif 'pcb' in ad: I['Coat Weight'].default_value=.6; I['Coat Roughness'].default_value=.14
    elif ad=='mat_tire': bu.inputs['Strength'].default_value=.3; fi.inputs['Scale'].default_value=12; I['Base Color'].default_value=(.013,.013,.014,1)
    elif 'glass' in ad or ad=='mat_lens': I['Coat Weight'].default_value=1; I['Coat Roughness'].default_value=.02
    MC[key]=m; return m
MG={}
def mesh(g,mt):
    k=(g,mt.name)
    if k in MG: return MG[k]
    q=GF['g'][g]; v=np.frombuffer(buf,np.float32,q['v']*3,q['po']); i=np.frombuffer(buf,np.uint32,q['i'],q['io']).astype(np.int32); nt=len(i)//3; me=bpy.data.meshes.new('g')
    me.vertices.add(q['v']); me.vertices.foreach_set('co',v); me.loops.add(nt*3); me.loops.foreach_set('vertex_index',i[:nt*3]); me.polygons.add(nt); me.polygons.foreach_set('loop_start',np.arange(0,nt*3,3,dtype=np.int32)); me.update(calc_edges=True); me.validate()
    if q['no']>=0 and len(me.polygons)==nt: me.polygons.foreach_set('use_smooth',np.ones(nt,bool)); me.normals_split_custom_set_from_vertices(np.frombuffer(buf,np.float32,q['v']*3,q['no']).reshape(-1,3))
    me.materials.append(mt); MG[k]=me; return me
def nesne(me): o=bpy.data.objects.new('p',me); sc.collection.objects.link(o); o.rotation_mode='QUATERNION'; return o
i0=D['kare'][0]['i']
def hareket(o,K):
    """K: [[kare, matris ya da None], ...]; yalnız değişimler yazılıdır, arası sabittir."""
    don=lambda M: M.decompose()
    if len(K)==1: 
        if K[0][1] is None: o.hide_render=True
        else: o.matrix_world=mx(K[0][1])
        if K[0][0]>i0: o.hide_render=True; o.keyframe_insert('hide_render',frame=K[0][0]-1); o.hide_render=False; o.keyframe_insert('hide_render',frame=K[0][0])
        return
    on=None; q0=None; onk=None
    def yaz(f,M):
        nonlocal q0
        l,q,s=don(M)
        if q0 is not None and q0.dot(q)<0: q.negate()
        q0=q.copy(); o.location=l; o.rotation_quaternion=q; o.scale=s
        for y in('location','rotation_quaternion','scale'): o.keyframe_insert(y,frame=f)
    for f,e in K:
        if e is None: o.hide_render=True; o.keyframe_insert('hide_render',frame=f); on=None; onk=f; continue
        if on is None and f>i0: o.hide_render=True; o.keyframe_insert('hide_render',frame=f-1)
        if on is None: o.hide_render=False; o.keyframe_insert('hide_render',frame=f)
        elif f-onk>1: yaz(f-1,on)
        M=mx(e); yaz(f,M); on=M; onk=f
son=lambda K,f: next((v for a,v in reversed(K) if a<=f),K[0][1])
LED=[]; YER=[]
for m in D['m']:
    ty=GF['mt'][m['mt']]['type']; nv=GF['g'][m['g']]['v']
    if m.get('im'):
        q=GF['g'][m['g']]; v=np.frombuffer(buf,np.float32,q['v']*3,q['po']).reshape(-1,3); ix=np.frombuffer(buf,np.uint32,q['i'],q['io']).astype(np.int32); im=np.array(m['im'],np.float32).reshape(-1,4,4); k=len(im)
        vv=np.einsum('nj,kji->kni',np.c_[v,np.ones(len(v))],im)[...,:3].reshape(-1,3); tr=(ix[None]+np.arange(k)[:,None]*len(v)).reshape(-1)
        me=bpy.data.meshes.new('led'); me.vertices.add(len(vv)); me.vertices.foreach_set('co',vv.astype(np.float32).ravel()); me.loops.add(len(tr)); me.loops.foreach_set('vertex_index',tr.astype(np.int32)); me.polygons.add(len(tr)//3); me.polygons.foreach_set('loop_start',np.arange(0,len(tr),3,dtype=np.int32)); me.update(calc_edges=True)
        at=me.color_attributes.new('led','FLOAT_COLOR','POINT'); mt,nt,b=yeni('led'); a=nt.nodes.new('ShaderNodeAttribute'); a.attribute_name='led'; b.inputs['Base Color'].default_value=(0,0,0,1); nt.links.new(a.outputs['Color'],b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value=1; me.materials.append(mt)
        o=nesne(me); hareket(o,m['k']); LED.append((me,len(v),k,m['col']))
    elif ty=='MeshStandardMaterial':
        if m['k'][0][1] and abs(mx(m['k'][0][1]).determinant())<1e-9: continue
        hareket(nesne(mesh(m['g'],mat(m['mt']))),m['k'])
    elif ty=='MeshBasicMaterial' and nv==4 and m['op']: YER.append(m)
def alan(sx,sy,col):
    l=bpy.data.lights.new('a','AREA'); l.shape='RECTANGLE'; l.size=sx; l.size_y=sy; l.color=col; o=bpy.data.objects.new('a',l); sc.collection.objects.link(o); o.visible_camera=False; return o
def koy(o,p,t,g): o.location=P(p); o.rotation_euler=(P(t)-P(p)).to_track_quat('-Z','Y').to_euler(); o.data.energy=max(0,g)*1e4
rim=alan(140,10,(.8,.9,1)); ust=alan(130,7,(1,1,1)); dol=alan(60,6,(.85,.92,1)); sic=alan(24,34,(1,.5,.22)); on_=alan(6,70,(.85,.92,1))
yer=[]
for m in YER:
    kir=m['op'][0][1][1]>m['op'][0][1][2]*4; x,_,z=son(m['k'],i0)[12:15] if son(m['k'],i0) else (0,0,0); yan=abs(z)>5 or not kir and False
    o=alan(22,1.4,(1,.012,.004) if kir else (.8,.86,1)) if yan else alan(1.4,22,(1,.012,.004) if kir else (.8,.86,1)); o.visible_glossy=False; yer.append((m,o,kir))
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; N=w.node_tree.nodes; L=w.node_tree.links; bg=next(x for x in N if x.type=='BACKGROUND'); tc=N.new('ShaderNodeTexCoord'); se=N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Generated'],se.inputs[0])
def ma(op,a,b=None):
    x=N.new('ShaderNodeMath'); x.operation=op
    for i,s in enumerate((a,b)):
        if s is None: continue
        if isinstance(s,(int,float)): x.inputs[i].default_value=s
        else: L.new(s,x.inputs[i])
    return x
AR={'ufuk':(.75,19,.6),'sis':(.42,7,1.5),'huzme':(.3,9,5),'softbox':(.4,5,4),'':(.05,12,1)}[D['ar'] if D['ar'] in('ufuk','sis','huzme','softbox') else '']; fk=A.get('fon',1)
nz=N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value=3.2; nz.inputs['Detail'].default_value=6; L.new(tc.outputs['Generated'],nz.inputs['Vector'])
ex=ma('EXPONENT',ma('MULTIPLY',ma('MAXIMUM',se.outputs[2],0).outputs[0],-AR[1]).outputs[0]); vx,vy=ma('MULTIPLY',se.outputs[0],0),ma('MULTIPLY',se.outputs[1],0)
lob=ma('POWER',ma('MAXIMUM',ma('ADD',vx.outputs[0],vy.outputs[0]).outputs[0],0.001).outputs[0],AR[2]); fon=ma('MULTIPLY',ma('MULTIPLY',ma('MULTIPLY',ex.outputs[0],nz.outputs[0]).outputs[0],lob.outputs[0]).outputs[0],AR[0]*fk)
to=ma('ADD',fon.outputs[0],A['ortam']); L.new(to.outputs[0],bg.inputs[1]); bg.inputs[0].default_value=(.45,.56,.8,1)
bpy.ops.mesh.primitive_plane_add(size=60000,location=(37,64,0)); f=bpy.context.object
hc=bpy.data.collections.new('zeminsiz'); hc.objects.link(f); hc.collection_objects[0].light_linking.link_state='EXCLUDE'      # stüdyo ışıkları ıslak zemine kutu olarak yansımasın
for o in(rim,ust,dol,sic,on_): o.light_linking.receiver_collection=hc
m,nt,b=yeni('beton'); f.data.materials.append(m); fn=nt.nodes; fl=nt.links; ft=fn.new('ShaderNodeTexCoord')
def gur(s,d): x=fn.new('ShaderNodeTexNoise'); x.inputs['Scale'].default_value=s; x.inputs['Detail'].default_value=d; fl.new(ft.outputs['Object'],x.inputs['Vector']); return x.outputs[0]
def ara(s,a,b_,lo,hi): r=fn.new('ShaderNodeMapRange'); r.interpolation_type='SMOOTHSTEP'; [setattr(r.inputs[i+1],'default_value',v) for i,v in enumerate((a,b_,lo,hi))]; fl.new(s,r.inputs[0]); return r.outputs[0]
su=ara(gur(.022,6),A['kuru'],A['kuru']+.14,0,1); fl.new(ara(su,0,1,.035,.34),b.inputs['Roughness']); fl.new(ara(su,0,1,.5,.12),b.inputs['Specular IOR Level'])
cr=fn.new('ShaderNodeMix'); cr.data_type='RGBA'; cr.inputs[6].default_value=(.01,.0105,.012,1); cr.inputs[7].default_value=(.016,.0165,.018,1); fl.new(gur(.35,10),cr.inputs[0]); fl.new(cr.outputs[2],b.inputs['Base Color'])
bu=fn.new('ShaderNodeBump'); bu.inputs['Distance'].default_value=.12; fl.new(gur(1.3,12),bu.inputs['Height']); fl.new(ara(su,0,1,.015,.4),bu.inputs['Strength']); fl.new(bu.outputs[0],b.inputs['Normal'])
cd=bpy.data.cameras.new('c'); co=nesne(cd); sc.camera=co; cd.sensor_fit='VERTICAL'; cd.sensor_height=24; cd.clip_start=.05; cd.clip_end=90000; cd.dof.use_dof=True; cd.dof.aperture_blades=7; q0=None
for j in range(max(0,sec[0]-1),min(n,sec[-1]+2)):
    k=D['kare'][j]; p=P(k['p']); z=(p-P(k['t'])).normalized(); x=P(k['up']).cross(z).normalized(); y=z.cross(x); q=Matrix((x,y,z)).transposed().to_quaternion()
    if q0 and q0.dot(q)<0: q.negate()
    q0=q.copy(); co.location=p; co.rotation_quaternion=q; co.keyframe_insert('location',frame=k['i']); co.keyframe_insert('rotation_quaternion',frame=k['i'])
KABUK=no>=26
DU=A.get('duman')
if DU:                                                                                  # lastik dumanı: gürültülü hacim, kutu içinde kenara doğru seyrelir
    bpy.ops.mesh.primitive_cube_add(size=2); do=bpy.context.object; md=bpy.data.materials.new('duman'); md.use_nodes=True; dn=md.node_tree.nodes; dl=md.node_tree.links; dn.clear(); do.data.materials.append(md)
    do_o=dn.new('ShaderNodeOutputMaterial'); pv=dn.new('ShaderNodeVolumePrincipled'); dl.new(pv.outputs[0],do_o.inputs['Volume']); pv.inputs['Color'].default_value=(.75,.77,.8,1); pv.inputs['Anisotropy'].default_value=.35
    dt=dn.new('ShaderNodeTexCoord'); dm=dn.new('ShaderNodeMapping'); dl.new(dt.outputs['Object'],dm.inputs['Vector']); dg=dn.new('ShaderNodeTexNoise'); dg.inputs['Scale'].default_value=DU['olcek']; dg.inputs['Detail'].default_value=5; dg.inputs['Distortion'].default_value=.6; dl.new(dm.outputs[0],dg.inputs['Vector'])
    dr=dn.new('ShaderNodeMapRange'); dr.inputs[1].default_value=.44; dr.inputs[2].default_value=.72; le=dn.new('ShaderNodeVectorMath'); le.operation='LENGTH'; dl.new(dt.outputs['Object'],le.inputs[0]); ke=dn.new('ShaderNodeMapRange'); ke.inputs[1].default_value=1; ke.inputs[2].default_value=0; ke.inputs[3].default_value=-.42; ke.inputs[4].default_value=DU.get('dolu',.12); dl.new(le.outputs['Value'],ke.inputs[0])
    dc=dn.new('ShaderNodeMath'); dc.operation='MULTIPLY'; dl.new(dr.outputs[0],dc.inputs[0]); dc.inputs[1].default_value=1; er=dn.new('ShaderNodeMath'); dl.new(dg.outputs[0],er.inputs[0]); dl.new(ke.outputs[0],er.inputs[1]); dl.new(er.outputs[0],dr.inputs[0]); dy=dn.new('ShaderNodeMath'); dy.operation='MULTIPLY'; dl.new(dc.outputs[0],dy.inputs[0]); dl.new(dy.outputs[0],pv.inputs['Density'])
    di_=alan(70,30,(.75,.85,1)); di_.light_linking.receiver_collection=hc
def duman(k):
    T=k['i']/24-D['t']; u=min(1,max(0,T/DU['buyu'])); g=.35+.65*u**.6; x,y,z=DU['p']; a,b_,c=DU['r']; do.location=P([x,y,z]); do.scale=(a*g,c*g,b_*g); dy.inputs[1].default_value=DU['yog']*min(1,T/.12)*(1-DU.get('son',0)*u); dm.inputs['Location'].default_value=(T*DU['akis'],0,-T*.5)
    koy(di_,DU['isik'],DU['p'],DU['guc'])
on_.data.size=14; on_.data.size_y=5
KV=[]
if D.get('kiv'):                                                                        # kıvılcım: vuruş anında saçılan, sönerek düşen parçacıklar
    rg=np.random.default_rng(no); q=D['kiv']; nn=np.array(q['n'],float); nn/=np.linalg.norm(nn); mt,nt_,b_=yeni('kiv'); b_.inputs['Emission Color'].default_value=(1,.42,.12,1); b_.inputs['Emission Strength'].default_value=40
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1,radius=1); ks_=bpy.context.object; ks_.data.materials.append(mt); km=ks_.data; bpy.data.objects.remove(ks_)
    for _ in range(70): KV.append((nesne(km),(nn+rg.normal(0,.55,3))*rg.uniform(14,46),rg.uniform(.25,.8)))
def kivilcim(f):
    t=f/24-D['kiv']['t']
    for o,v,om in KV:
        o.hide_render=not 0<t<om
        if o.hide_render: continue
        g=np.array([0,-60,0.]); p=np.array(D['kiv']['p'])+v*t+g*t*t/2; h=v+g*t; o.location=P(p); o.rotation_quaternion=P(h).to_track_quat('X','Z'); o.scale=(np.linalg.norm(h)/96,.035*(1-t/om)+.008,.035*(1-t/om)+.008)
def kur(k):
    f=k['i']
    if KV: kivilcim(f)
    if DU: duman(k)
    th=math.tan(math.radians(k['fov'])/2); cd.angle=math.radians(k['fov']); R=max(D['dof'],.0008)*1.25*A['dof']*2*k['fd']*th; cd.dof.focus_distance=k['fd']; cd.dof.aperture_fstop=cd.lens*1e-3/(2*R)
    sp=[l for l in k['li'] if l['t']=='SpotLight']; di=[l for l in k['li'] if l['t']=='DirectionalLight']; te=next((l for l in sp if l['p'][1]>60),None); wa=next((l for l in sp if l['p'][1]<=60),None); r=di[0] if di else None; d=di[1] if len(di)>1 else None; T=[k['t'][0],max(3,k['t'][1]*.6),k['t'][2]]
    if r: koy(rim,[r['p'][0],r['p'][1]*1.75,r['p'][2]],T,34*r['i']*A['rim']*(A['kabuk'] if KABUK else 1))
    else: rim.data.energy=0
    g=(12*min(1,(r or {'i':0})['i'])+14*(te['i'] if te else 0))*A['ust']; koy(ust,[T[0],100,T[2]+1],T,g*(A['kabuk'] if KABUK else .45))
    if d: koy(dol,d['p'],T,10*d['i']*A['dolgu'])
    else: dol.data.energy=0
    if wa: koy(sic,wa['p'],[0,4,0],12*wa['i']*A['sicak']*(.1 if KABUK else .7))
    else: sic.data.energy=0
    if A['on']:                                                                          # karanlık planlara kamera yanından ince dolgu; uzaklığa göre ayarlı
        q=Vector(k['p']); h=Vector(k['t']); u=Vector(k['up']); yn=(h-q).cross(u).normalized(); m_=k['fd']; koy(on_,q+yn*m_*.7+u*m_*.45,k['t'],A['on']*(m_/60)**2)
    else: on_.data.energy=0
    for m,o,kir in yer:
        M=son(m['k'],f); op=son(m['op'],f)
        if not M or op[0]<.003: o.data.energy=0; continue
        a,_,c=M[12:15]; koy(o,[a-(3 if kir and abs(c)>5 else 0),3,c*(.88 if abs(c)>5 else 1)],[a,0,c],19*op[0]*A['yer']*(1 if kir else .35))
    for me,nv,kk,col in LED:
        c=np.array(son(col,f) if col else [0,0,0]*kk,np.float32).reshape(-1,3); h=c.max(1,keepdims=True); ki=c[:,:1]>4*np.maximum(c[:,1:2],.001); g=np.minimum(h,5)*3*A['led']*np.where(ki,A['kir'],1); c=np.where(h>.02,c/np.maximum(h,1e-3)*g,0); me.attributes['led'].data.foreach_set('color',np.repeat(np.c_[c,np.ones(kk)],nv,0).astype(np.float32).ravel()); me.update()
    v=P(k['t'])-P(k['p']); v.z=0; v.normalize() if v.length>1e-3 else None; vx.inputs[1].default_value=v.x; vy.inputs[1].default_value=v.y
r=sc.render; r.engine='CYCLES'; cy=sc.cycles; cy.device='CPU'; EK=os.environ.get('CIHAZ')                    # CIHAZ=NVIDIA: ekran kartı; yoksa işlemci
if EK:
    pr=bpy.context.preferences.addons['cycles'].preferences; kart=[]
    for tur in('OPTIX','CUDA'):
        try: pr.compute_device_type=tur
        except TypeError: continue
        pr.get_devices(); kart=[d for d in pr.devices if d.type==tur]
        if kart: break
    if not kart: print('HATA: NVIDIA ekran karti bulunamadi',flush=True); sys.exit(3)
    for d in pr.devices: d.use=d in kart
    cy.device='GPU'; cy.denoising_use_gpu=True; print('KART',tur,kart[0].name,flush=True)
cy.samples=SPP; cy.use_adaptive_sampling=True; cy.adaptive_threshold=.02; cy.use_denoising=True; cy.denoiser='OPENIMAGEDENOISE'; cy.sample_clamp_indirect=6; cy.max_bounces=6; cy.caustics_reflective=False; cy.caustics_refractive=False
r.use_persistent_data=False;   # açıkken arada bir karede ışık düşüyor (ışık bağlama ile)
r.use_motion_blur=len(sec)>0; r.motion_blur_shutter=.5; r.resolution_x=W; r.resolution_y=round(W/2.39/2)*2; r.image_settings.file_format='PNG'; sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'; sc.view_settings.exposure=A['poz']
os.makedirs(OUT,exist_ok=True); print(f"KURULDU {no} {D['id']} {time.time()-t0:.1f}s nesne {len(sc.objects)}",flush=True); t=time.time()
for j in sec:
    k=D['kare'][j]; sc.frame_set(k['i']); kur(k); y=f"{OUT}/f_{k['i']:04d}.png"; r.filepath=y[:-4]+'.yarim.png'; bpy.ops.render.render(write_still=True); os.replace(y[:-4]+'.yarim.png',y)
print(f"SURE {no} {D['id']} {len(sec)} kare {(time.time()-t)/len(sec):.1f}s/kare",flush=True)
