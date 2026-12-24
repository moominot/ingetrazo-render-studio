# SPDX-License-Identifier: GPL-3.0-or-later
"""The realistic forest: a clearing with oaks, holm oaks and pines made of leaves, all round, modelled and rendered by Blender.

Run:  python forest.py <output folder>     (Python with ``bpy``, numpy and OpenEXR; a minute and a half)

Writes forest_real.npy as mountains.py writes its own (only the colour of things, no light, with their occlusion); pack.py makes the
extension's pictures from it.
"""
import math, os, sys, time
import bpy
import numpy as np
from mathutils import Matrix
OUT=os.path.abspath(sys.argv[1]); SPP=14; W=8192; L0,L1=-3.,17.
rng=np.random.default_rng(5)
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
def mat(name,build,flat=False):
    m=bpy.data.materials.new(name); m.use_nodes=True; n=m.node_tree.nodes; l=m.node_tree.links; n.clear()
    o=n.new('ShaderNodeOutputMaterial'); d=n.new('ShaderNodeBsdfDiffuse'); l.new(d.outputs[0],o.inputs[0]); build(n,l,d); return m
def leaf(c1,c2):
    def b(n,l,d):
        a=n.new('ShaderNodeAttribute'); a.attribute_name='tone'; oi=n.new('ShaderNodeObjectInfo')
        ad=n.new('ShaderNodeMath'); ad.operation='MULTIPLY_ADD'; ad.inputs[1].default_value=.45; l.new(oi.outputs['Random'],ad.inputs[0]); l.new(a.outputs['Fac'],ad.inputs[2])
        r=n.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].color=(*[c*.3 for c in c1],1); r.color_ramp.elements[1].color=(*c2,1); e=r.color_ramp.elements.new(.5); e.color=(*c1,1)
        l.new(ad.outputs[0],r.inputs[0]); l.new(r.outputs[0],d.inputs[0])
    return b
def solid(c): return lambda n,l,d: d.inputs[0].__setattr__('default_value',(*c,1))
green=[mat('oak',leaf((.045,.075,.018),(.13,.17,.04))),mat('holm',leaf((.030,.048,.018),(.085,.11,.04))),mat('pine',leaf((.028,.055,.018),(.08,.13,.04)))]
bark=mat('bark',solid((.09,.07,.05)))
def tree(kind,seed):
    r=np.random.default_rng(seed); P=[];C=[];T=[];
    if kind=='pine':
        H=r.uniform(15,20); 
        for lv in np.arange(.12,1,.028):
            R=(1-lv)**.8*H*.20+.25
            for a in np.arange(0,6.28,6.28/9)+r.uniform(0,6):
                L=R*r.uniform(.65,1.15); m=int(34*L/2)+5; t=r.random(m)**.6
                p=np.stack([np.cos(a)*t*L,np.sin(a)*t*L,lv*H-t*L*.35+0*t],1)+r.normal(0,.16+.10*L,(m,3))*[1,1,.45]
                P.append(p); T.append(.15+.6*t*r.uniform(.7,1.2))
        N=np.concatenate(P); C=N*[1,1,0]+[0,0,1.2]; s=.30
    else:
        H=r.uniform(10,15); cr=[]
        for k in range(r.integers(16,24)):
            u=r.normal(size=3);u/=np.linalg.norm(u); u[2]=abs(u[2])*1.0-.25
            cr.append((np.array([0,0,H*.58])+u*np.array([H*.27,H*.27,H*.34])*r.uniform(.6,1),H*r.uniform(.10,.17)))
        CC=[]
        for c,R in cr:
            m=700; u=r.normal(size=(m,3));u/=np.linalg.norm(u,axis=1)[:,None]
            q=r.random(m)**.33; p=c+u*(R*q)[:,None]*(1+.25*r.normal(size=(m,1)))
            P.append(p); T.append(.05+.42*q*(0.55+.45*u[:,2])+.25*np.clip((p[:,2]/H-.35),0,1)); CC.append(u*.8+(p-[0,0,H*.5])/H*1.6)
        C=np.concatenate(CC); s=.24
    P=np.concatenate(P);T=np.concatenate(T);n=len(P)
    a=r.normal(size=(n,3));a/=np.linalg.norm(a,axis=1)[:,None]; b=np.cross(a,r.normal(size=(n,3)));b/=np.linalg.norm(b,axis=1)[:,None]
    sz=s*r.uniform(.6,1.4,(n,1))
    V=np.stack([P-a*sz,P+b*sz*.6,P+a*sz,P-b*sz*.6],1).reshape(-1,3)
    k=np.arange(6)*math.pi/3; tr=np.concatenate([np.stack([np.cos(k)*.28,np.sin(k)*.28,0*k-1],1),np.stack([np.cos(k)*.08,np.sin(k)*.08,0*k+H*.75],1)])
    me=bpy.data.meshes.new(kind); nv=len(V)
    F=np.arange(nv).reshape(-1,4).tolist()+[(nv+i,nv+(i+1)%6,nv+6+(i+1)%6,nv+6+i) for i in range(6)]
    me.from_pydata(np.concatenate([V,tr]).tolist(),[],F); me.materials.append(green[{'oak':0,'holm':1,'pine':2}[kind]]); me.materials.append(bark)
    mi=np.zeros(len(F),np.int32); mi[-6:]=1; me.polygons.foreach_set('material_index',mi)
    at=me.attributes.new('tone','FLOAT','POINT'); at.data.foreach_set('value',np.concatenate([np.repeat(T,4),np.zeros(12)]).astype(np.float32))
    C=C/np.linalg.norm(C,axis=1)[:,None]; NN=np.concatenate([np.repeat(C,4,0),np.stack([np.cos(k),np.sin(k),0*k],1),np.stack([np.cos(k),np.sin(k),0*k],1)])
    me.polygons.foreach_set('use_smooth',np.ones(len(F),bool)); me.normals_split_custom_set_from_vertices(NN.tolist()); return me
def vary(x,y,s,c):
    q=np.random.default_rng(s); t=0
    for k in range(6): a,b,p=q.uniform(-1,1),q.uniform(-1,1),q.uniform(0,6.28); t=t+np.sin((x*a+y*b)*c*(1+.5*k)+p)/(1+.4*k)
    return t/2.4
def gz(x,y):
    r=np.hypot(x,y); return np.clip((r-90)/900,0,2)**1.2*(38+30*vary(x,y,3,.004))+1.5*vary(x,y,4,.02)*np.clip(r/200,0,1)-1.6
rr=np.concatenate([[1],np.geomspace(20,3500,150)]); aa=np.linspace(0,2*np.pi,360,endpoint=False)
X=(rr[:,None]*np.cos(aa)).ravel();Y=(rr[:,None]*np.sin(aa)).ravel()
me=bpy.data.meshes.new('g'); F=[(i*360+j,(i+1)*360+j,(i+1)*360+(j+1)%360,i*360+(j+1)%360) for i in range(len(rr)-1) for j in range(360)]
me.from_pydata(np.stack([X,Y,gz(X,Y)],1).tolist(),[],F); me.shade_smooth()
def grd(n,l,d):
    tc=n.new('ShaderNodeNewGeometry'); a=n.new('ShaderNodeTexNoise'); a.inputs['Scale'].default_value=.05; a.inputs['Detail'].default_value=12; l.new(tc.outputs['Position'],a.inputs['Vector'])
    r=n.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].position=.35; r.color_ramp.elements[1].position=.68; r.color_ramp.elements[0].color=(.075,.11,.03,1); r.color_ramp.elements[1].color=(.21,.21,.09,1); l.new(a.outputs[0],r.inputs[0]); l.new(r.outputs[0],d.inputs[0])
me.materials.append(mat('grass',grd)); g=bpy.data.objects.new('g',me); sc.collection.objects.link(g)
V={'oak':[tree('oak',i) for i in range(5)],'holm':[tree('holm',20+i) for i in range(4)],'pine':[tree('pine',40+i) for i in range(4)]}
cnt=0
def put(x,y,kind,s,sz=1.):
    global cnt
    o=bpy.data.objects.new('t',V[kind][rng.integers(len(V[kind]))]); z=float(gz(np.array(x),np.array(y)))
    o.matrix_world=Matrix.Translation((x,y,z-.3*s))@Matrix.Rotation(rng.uniform(0,6.28),4,'Z')@Matrix.Diagonal((s*sz,s*sz,s,1)); sc.collection.objects.link(o); cnt+=1
if True:
    R=np.sqrt(rng.random(60000))*1500; A=rng.uniform(0,6.283,60000)
    for r,a in zip(R,A):
        x,y=r*math.cos(a),r*math.sin(a)
        edge=190+85*vary(np.array(math.cos(a)*300),np.array(math.sin(a)*300),9,.012)
        if r<edge: continue
        if r>650 and rng.random()>.75: continue
        v=vary(np.array(x),np.array(y),11,.006)
        if v<-.62 and r<900: continue          # clearings
        k='pine' if rng.random()<np.clip(.35+.9*v,.05,.9) else ('holm' if rng.random()<.45 else 'oak')
        put(x,y,k,rng.uniform(.65,1.2)*(.75 if r<edge+15 else 1))
    for _ in range(420):                        # bushes at the edge and loose trees
        a=rng.uniform(0,6.283); e=190+85*vary(np.array(math.cos(a)*300),np.array(math.sin(a)*300),9,.012); r=e-rng.exponential(10)
        if r>90: put(r*math.cos(a),r*math.sin(a),'holm',rng.uniform(.15,.4),1.5)
print('objects',cnt)
c=bpy.data.cameras.new('c'); co=bpy.data.objects.new('c',c); sc.collection.objects.link(co); sc.camera=co
sc.render.engine='CYCLES'; c.type='PANO'; ow=c if hasattr(c,'panorama_type') else c.cycles
ow.panorama_type='EQUIRECTANGULAR'; ow.latitude_min=math.radians(L0); ow.latitude_max=math.radians(L1); ow.longitude_min=-math.pi; ow.longitude_max=math.pi
co.location=(0,0,0.5); co.rotation_euler=(math.pi/2,0,0); c.clip_end=20000
sc.render.resolution_x=W; sc.render.resolution_y=round(W*20/360); sc.cycles.samples=SPP; sc.cycles.use_denoising=False; sc.cycles.use_adaptive_sampling=False; sc.render.film_transparent=True
sc.cycles.max_bounces=1; sc.cycles.diffuse_bounces=1
w=bpy.data.worlds.new('w'); sc.world=w; w.light_settings.distance=6
vl=sc.view_layers[0]; vl.use_pass_diffuse_color=vl.use_pass_normal=vl.use_pass_ambient_occlusion=True; vl.use_pass_position=True
sc.render.image_settings.media_type='MULTI_LAYER_IMAGE' if hasattr(sc.render.image_settings,'media_type') else None
sc.render.image_settings.file_format='OPEN_EXR_MULTILAYER'; sc.render.image_settings.color_depth='32'
sc.render.filepath=os.path.join(OUT, 'forest_real.exr'); t=time.time(); bpy.ops.render.render(write_still=True); print('render s',time.time()-t)

# the passes, as pack.py wants them
import OpenEXR
f=OpenEXR.File(os.path.join(OUT, 'forest_real.exr'),separate_channels=True); d={}
for p in f.parts:
    for n,v in p.channels.items(): d[n[10:]]=v.pixels.astype(np.float32)
g=lambda *n:np.stack([d[x] for x in n],-1)
A=d['Combined.A'][...,None]; A1=np.maximum(A,1e-3)
P=g('Position.X','Position.Y','Position.Z'); D=np.linalg.norm(P,axis=-1,keepdims=True)
ao=g('Ambient Occlusion.R')
o=np.concatenate([g('Diffuse Color.R','Diffuse Color.G','Diffuse Color.B')/A1*np.clip(.25+.85*ao/A1,0,1),A,g('Normal.X','Normal.Y','Normal.Z')/A1,D],-1)
# Blender: +Y in the middle of the picture; ours: north (+Y) at the left edge, clockwise
o=np.roll(o,-o.shape[1]//2,1)
r=np.degrees(np.linspace(np.radians(17),np.radians(-3),len(o)))
o[(o[...,7]<130)&(r[:,None]<0)]=0
np.save(os.path.join(OUT, 'forest_real.npy'),o)
