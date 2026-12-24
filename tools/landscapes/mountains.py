# SPDX-License-Identifier: GPL-3.0-or-later
"""The realistic mountains: the Cerdanya valley (Pyrenees) seen from its middle, ray-marched over real heights, all round.

Run:  python mountains.py <folder with N42E000.hgt.gz, N42E001.hgt.gz, N42E002.hgt.gz> <output folder>     (needs numpy; a minute and a half)

The heights are the Terrain Tiles on AWS: https://elevation-tiles-prod.s3.amazonaws.com/skadi/N42/N42E001.hgt.gz and its two
neighbours (see render_studio/landscapes/CREDITS.md). The fields, woods, rocks and snow are invented from the height, the slope and
noise. Writes mountains_real.npy: rows from 17° above the horizon to 3° below, from north clockwise, with the colour (linear, no light), the
cover, the normal and the distance in metres. pack.py makes the extension's pictures from it.
"""
import gzip, os, sys
import numpy as np
from multiprocessing import Pool
DATA, OUT = sys.argv[1], sys.argv[2]
W,H=16384,910; L0,L1=-3.0,17.0
lat0,lon0=42.405,1.900
N=3601
def load():
    t=[np.frombuffer(gzip.open(os.path.join(DATA, f'N42E00{i}.hgt.gz')).read(),'>i2').reshape(N,N).astype(np.float32) for i in range(3)]
    return np.concatenate([t[0][:,:-1],t[1][:,:-1],t[2]],1)
D=load(); 
KX=111320*np.cos(np.radians(lat0))
def dem(x,y):
    c=(lon0+x/KX)*3600; r=(43-(lat0+y/110540))*3600
    c=np.clip(c,0,D.shape[1]-2.001); r=np.clip(r,0,D.shape[0]-2.001)
    i,j=r.astype(np.int32),c.astype(np.int32); f,g=r-i,c-j
    return (D[i,j]*(1-g)+D[i,j+1]*g)*(1-f)+(D[i+1,j]*(1-g)+D[i+1,j+1]*g)*f
def hsh(i,j,s):
    n=(i.astype(np.int64)*374761393+j.astype(np.int64)*668265263+s*1274126177)&0xffffffff
    n=((n^(n>>13))*1274126177)&0xffffffff
    return ((n^(n>>16))&0xffffff).astype(np.float32)/16777216
def vn(x,y,s):
    i,j=np.floor(x),np.floor(y); f,g=x-i,y-j; i=i.astype(np.int64); j=j.astype(np.int64)
    f=f*f*(3-2*f); g=g*g*(3-2*g)
    return (hsh(i,j,s)*(1-g)+hsh(i,j+1,s)*g)*(1-f)+(hsh(i+1,j,s)*(1-g)+hsh(i+1,j+1,s)*g)*f
def fbm(x,y,s,o,ridge=False):
    t=0;a=1;n=0
    for k in range(o):
        v=vn(x*2**k+17*k,y*2**k-9*k,s+k)
        if ridge: v=1-np.abs(2*v-1)
        t=t+a*v;n+=a;a*=.5
    return t/n
def sm(a,b,x): 
    t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
z0=float(dem(np.array([0.]),np.array([0.]))[0]); print('eye',z0)
def surf(x,y,full=True):
    h=dem(x,y); e=60.
    gx=(dem(x+e,y)-dem(x-e,y))/(2*e); gy=(dem(x,y+e)-dem(x,y-e))/(2*e)
    sl=np.hypot(gx,gy)
    rug=fbm(x/260,y/260,5,5,True)-.6
    rocky=sm(.55,.95,sl+.35*(fbm(x/500,y/500,40,3)-.5)+.25*sm(2250,2750,h))
    h2=h+rug*(12+110*np.clip(sl,0,1)*sm(1500,2400,h))
    # forest: slopes between the valley and the tree line, broken up by noise
    p=fbm(x/900,y/900,77,5)
    tl=2150+260*(p-.5)
    fr=sm(.10,.24,sl+.35*(p-.5))*(1-sm(tl-60,tl+90,h))*(1-.85*rocky)
    fr=fr*sm(500,900,np.hypot(x,y)); fr=np.where(fbm(x/45,y/45,91,2)<fr*1.15-.05,1.,0.)
    # crowns: a paraboloid in every cell of a jittered 7.5 m grid
    c=7.5; ci,cj=np.floor(x/c),np.floor(y/c); best=np.zeros_like(h); tid=np.zeros_like(h)
    for a in (-1,0,1):
        for b in (-1,0,1):
            i,j=(ci+a).astype(np.int64),(cj+b).astype(np.int64)
            px,py=(i+.15+.7*hsh(i,j,1))*c,(j+.15+.7*hsh(i,j,2))*c
            rr=3.2+2.2*hsh(i,j,3); d=np.hypot(x-px,y-py)/rr
            t=(9+8*hsh(i,j,4))*np.sqrt(np.clip(1-d,0,1))
            m=t>best; best=np.where(m,t,best); tid=np.where(m,hsh(i,j,6),tid)
    return h2+best*fr,h,sl,rocky,fr,best/15,tid,p
def nrm(x,y,e):
    a=[surf(x+e,y)[0],surf(x-e,y)[0],surf(x,y+e)[0],surf(x,y-e)[0]]
    n=np.stack([-(a[0]-a[1])/(2*e),-(a[2]-a[3])/(2*e),np.ones_like(x)],-1)
    return n/np.linalg.norm(n,axis=-1,keepdims=True)
# steps along each ray
d=[260.]
while d[-1]<45000: d.append(d[-1]+max(2.2,d[-1]*.00055))
d=np.array(d,np.float64); print('steps',len(d))
lat=np.radians(L1-(np.arange(H)+.5)/H*(L1-L0))
def col(k):
    out=[]
    az=2*np.pi*(np.arange(k,k+32)+.5)/W         # clockwise from north
    sx,sy=np.sin(az)[:,None],np.cos(az)[:,None]
    x,y=sx*d,sy*d
    z=surf(x,y)[0]-d*d/(2*6371000)*.87-(z0+12)
    ang=np.arctan2(z,d); rm=np.maximum.accumulate(ang,1)
    res=np.zeros((H,32,8),np.float32)
    idx=np.stack([np.searchsorted(rm[c],lat) for c in range(32)],1)
    hit=idx<len(d); ii=np.minimum(idx,len(d)-1)
    cc=np.broadcast_to(np.arange(32),ii.shape)
    r,c=np.nonzero(hit)
    if len(r)==0: return k,res
    ds=d[ii[r,c]]; X=np.sin(az)[c]*ds; Y=np.cos(az)[c]*ds
    h2,h,sl,rocky,fr,cr,tid,p=surf(X,Y)
    n=nrm(X,Y,np.maximum(1.2,ds*.0004))
    big=fbm(X/140,Y/140,300,4); fine=fbm(X/18,Y/18,310,3)
    A=lambda *v:np.array(v,np.float32)
    # fields of the valley floor: a rotated patchwork
    u,v=X*.8+Y*.6,-X*.6+Y*.8; q=vn(u/600,v/600,8)*2
    fi,fj=np.floor(u/170+q).astype(np.int64),np.floor(v/95+q).astype(np.int64)
    fh=hsh(fi,fj,20)
    pal=np.array([[.13,.17,.05],[.20,.19,.08],[.28,.23,.11],[.09,.14,.035],[.17,.20,.07],[.24,.20,.12]],np.float32)
    field=np.where((ds<1400)[:,None],pal[0]*.6+pal[1]*.4,pal[(fh*6).astype(int)])*(.8+.4*fine[:,None])
    hedge=((np.abs((u/170+q)%1-.5)>.46)|(np.abs((v/95+q)%1-.5)>.44))&(fine>.42)
    field=np.where(hedge[:,None]&(ds>1500)[:,None],A(.045,.07,.025),field)
    mead=(A(.15,.155,.06)*(1-big[:,None])+A(.23,.20,.10)*big[:,None])*(.75+.5*fine[:,None])
    k1=sm(.05,.13,sl)[:,None]; base=field*(1-k1)+mead*k1
    rock=(A(.21,.20,.185)*(1-big[:,None])+A(.36,.34,.31)*big[:,None])*(.65+.7*fine[:,None])
    base=base*(1-rocky[:,None])+rock*rocky[:,None]
    snow=(sm(2420,2720,h+300*(big-.5)+160*n[:,1])*sm(.62,.80,n[:,2]+.12*(fine-.5)))[:,None]
    base=base*(1-snow)+A(.80,.82,.85)*snow
    tree=(A(.022,.042,.016)*(1-tid[:,None])+A(.055,.080,.026)*tid[:,None])*(.35+.9*np.clip(cr,0,1)[:,None])
    base=np.where((fr*(cr>.05)>0)[:,None],tree,base)
    res[r,c,:3]=base; res[r,c,3]=1; res[r,c,4:7]=n; res[r,c,7]=ds
    return k,res
if __name__=='__main__':
    out=np.zeros((H,W,8),np.float32)
    with Pool(4) as p:
        for k,r in p.imap_unordered(col,range(0,W,32)): out[:,k:k+32]=r
    a=out.reshape(H//2,2,W//2,2,8).sum((1,3)); w=a[...,3:4]; w1=np.maximum(w,1)
    o=a/w1; o[...,3]=a[...,3]/4
    np.save(os.path.join(OUT, 'mountains_real.npy'),o.astype(np.float32)); print(o[...,7].max(),(o[...,3]>0).mean())
