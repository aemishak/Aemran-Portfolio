import numpy as np, sys, json
from scipy.ndimage import map_coordinates
F=np.load(sys.argv[1]); sd=F['sd']; lo=F['lo']; VOX=float(F['vox'])
P=json.load(open(sys.argv[2])) if len(sys.argv)>3 else {}
T=P.get('offset',0.0035)          # fabric sits this far outside the closed envelope
gx,gy,gz=np.gradient(sd,VOX)
def samp(a,p):
    c=((np.atleast_2d(p)-lo)/VOX).T
    return map_coordinates(a,c,order=1,mode='nearest')
def phi(p): return samp(sd,p)-T
def grad(p): return np.stack([samp(gx,p),samp(gy,p),samp(gz,p)],1)
def project(p,it=8):
    p=np.array(p,float)
    for _ in range(it):
        g=grad(p); n2=(g*g).sum(1,keepdims=True)+1e-9
        p=p-(phi(p)[:,None]*g/n2)
    return p
def ray(o,d,mode='exit',tmax=0.4,step=0.0008):
    o=np.atleast_2d(o).astype(float); d=np.atleast_2d(d).astype(float); d/=np.linalg.norm(d,axis=1,keepdims=True)
    o=np.broadcast_to(o,d.shape).copy()
    ts=np.arange(0,tmax,step); out=np.zeros_like(d)
    for k in range(len(d)):
        q=o[k]+ts[:,None]*d[k]; f=phi(q)
        if mode=='exit': idx=np.where((f[:-1]<0)&(f[1:]>=0))[0]
        else: idx=np.where((f[:-1]>0)&(f[1:]<=0))[0]
        if len(idx)==0: out[k]=np.nan; continue
        i=idx[0]; a,b=ts[i],ts[i+1]
        for _ in range(20):
            m=(a+b)/2; fm=phi(o[k]+m*d[k])[0]
            if (fm<0)==(mode=='exit'): a=m
            else: b=m
        out[k]=o[k]+(a+b)/2*d[k]
    return out
def resample_loop(L,n,start_idx=0):
    L=np.roll(L,-start_idx,0); C=np.vstack([L,L[:1]])
    s=np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(C,axis=0),axis=1))])
    t=np.linspace(0,s[-1],n,endpoint=False)
    return np.stack([np.interp(t,s,C[:,i]) for i in range(3)],1)
def smooth_loop(L,it=10,proj=True):
    for _ in range(it):
        L=0.5*L+0.25*(np.roll(L,1,0)+np.roll(L,-1,0))
        if proj: L=project(L)
    return L
N=P.get('N',80); M=P.get('M',44); M1=M+1
# ---------- face opening loop (front view superellipse, projected along +y) ----------
zt,zb=P.get('ztop',0.676),P.get('zbot',0.506); zc=(zt+zb)/2; b=(zt-zb)/2
th=np.linspace(0,2*np.pi,720,endpoint=False)
ne=P.get('n',2.35)
a=P.get('a',0.064)-P.get('anarrow',0.012)*np.clip(-np.cos(th),0,1)
x=a*np.sign(np.sin(th))*np.abs(np.sin(th))**(2/ne)
z=zc+b*np.sign(np.cos(th))*np.abs(np.cos(th))**(2/ne)
Fl=ray(np.stack([x,np.full_like(x,-0.35),z],1),np.tile([0,1,0],(len(x),1)),mode='enter',tmax=0.5)
assert not np.isnan(Fl).any()
Fl=smooth_loop(Fl,6)
FL=resample_loop(Fl,N,0)
# ---------- hem loop ----------
ps=np.linspace(0,2*np.pi,720,endpoint=False)   # 0=front(-y), pi/2=+x
zf,zbk=P.get('zfront',0.315),P.get('zback',0.325)
rx=P.get('rx',0.132)
# shoulder top height at x=rx
zs=ray(np.array([[rx,0.01,0.75]]),np.array([[0,0,-1]]),mode='enter')[0,2]; zs=P.get('zside',zs)
print('shoulder top z',zs)
cf=np.cos(ps); wfb=np.abs(cf)**P.get('hp',1.6)
zh=zs+(np.where(cf>0,zf,zbk)-zs)*wfb
ry=np.where(cf>0,P.get('ryf',0.13),P.get('ryb',0.11))
g=np.stack([rx*np.sin(ps),-ry*cf,zh],1)
# put guide well outside and walk inward along horizontal radial (front/back) blended to vertical (sides)
dirh=np.stack([-np.sin(ps),cf,np.zeros_like(ps)],1)
dirv=np.tile([0,0,-1.0],(len(ps),1))
s2=np.sin(ps)**2; D=dirh*(1-s2[:,None])**0.5+dirv*s2[:,None]**0.5
D/=np.linalg.norm(D,axis=1,keepdims=True)
Hl=ray(g-D*0.25,D,mode='enter',tmax=0.5)
bad=np.isnan(Hl).any(1); print('hem nan',bad.sum())
Hl=smooth_loop(Hl,25)
Hl=Hl[np.argsort(np.arctan2(Hl[:,0],-Hl[:,1])%(2*np.pi))]
i0=np.argmin(np.abs(((np.arctan2(Hl[:,0],-Hl[:,1]))%(2*np.pi))-np.pi))  # back center
HL=resample_loop(Hl,N,i0)
HL=np.vstack([HL[:1],HL[1:][::-1]])  # same rotational sense as face loop (top/back -> +x side)
# ---------- interior init: slerp directions from head centre & raycast ----------
c=np.array(P.get('c',[0,-0.005,0.615]))
thc=np.linspace(0,2*np.pi,N,endpoint=False)
def nrm(v): return v/np.linalg.norm(v,axis=-1,keepdims=True)
dF=nrm(FL-c); dH=nrm(HL-c)
yW=0.35-0.95*((1-np.cos(thc))/2)**3
dW=nrm(np.stack([np.sin(thc),yW,np.cos(thc)],1))
def slerp(a,b,t):
    om=np.arccos(np.clip((a*b).sum(-1),-1,1))[:,None]; so=np.sin(om)+1e-9
    return np.sin((1-t)*om)/so*a+np.sin(t*om)/so*b
G=np.zeros((M+1,N,3)); G[0]=FL; G[M]=HL
for i in range(1,M):
    t=i/M
    d=slerp(dF,dW,t*2) if t<0.5 else slerp(dW,dH,(t-0.5)*2)
    r=ray(c,d,mode='exit',tmax=0.6)
    G[i]=np.where(np.isnan(r),c+d*0.1,r)
G[1:M]=project(G[1:M].reshape(-1,3)).reshape(M-1,N,3)
# ---------- relaxation (Laplacian with reprojection, boundaries fixed) ----------
for it in range(P.get('iters',800)):
    avg=0.25*(np.roll(G,1,1)+np.roll(G,-1,1)); avg[1:M]+=0.25*(G[0:M-1]+G[2:M+1])
    dlt=0.6*(avg[1:M]-G[1:M]); nn=grad(G[1:M].reshape(-1,3)); nn/=np.linalg.norm(nn,axis=1,keepdims=True)+1e-9
    dlt=dlt.reshape(-1,3); dlt-= (dlt*nn).sum(1,keepdims=True)*nn
    G[1:M]=G[1:M]+dlt.reshape(M-1,N,3)
    G[1:M]=project(G[1:M].reshape(-1,3),3).reshape(M-1,N,3)
# final: equalise spacing along columns
for it in range(60):
    seg=np.linalg.norm(np.diff(G,axis=0),axis=2)            # M x N
    s=np.concatenate([np.zeros((1,N)),np.cumsum(seg,0)],0)
    tgt=np.linspace(0,1,M+1)[:,None]*s[-1][None]
    # mild grading: keep a bit denser near face edge
    newG=G.copy()
    for j in range(N):
        for k in range(3): newG[:,j,k]=np.interp(tgt[:,j],s[:,j],G[:,j,k])
    G[1:M]=0.5*G[1:M]+0.5*newG[1:M]
    avg=0.25*(np.roll(G,1,1)+np.roll(G,-1,1)); avg[1:M]+=0.25*(G[0:M-1]+G[2:M+1])
    G[1:M]=0.8*G[1:M]+0.2*avg[1:M]
    G[1:M]=project(G[1:M].reshape(-1,3),3).reshape(M-1,N,3)
# ---------- collision pass: guarantee every underlying surface point is covered ----------
from scipy.spatial import cKDTree
SP=np.load(sys.argv[1].replace('.npz','_pts.npy')).astype(float); kd=cKDTree(SP)
MARG=P.get('margin',0.0025)
def vnormals(G):
    du=np.roll(G,-1,1)-np.roll(G,1,1); dv=np.zeros_like(G); dv[1:-1]=G[2:]-G[:-2]; dv[0]=G[1]-G[0]; dv[-1]=G[-1]-G[-2]
    n=np.cross(du,dv); n/=np.linalg.norm(n,axis=2,keepdims=True)+1e-12
    gg=grad(G.reshape(-1,3)).reshape(G.shape); n*=np.sign((n*gg).sum(2,keepdims=True))
    return n
for it in range(8):
    n=vnormals(G); disp=np.zeros(G.shape[:2])
    for i in range(2,M-1):
        for j in range(N):
            v=G[i,j]; nb=kd.query_ball_point(v,0.016)
            if not nb: continue
            q=SP[nb]-v; h=q@n[i,j]; lat=np.linalg.norm(q-np.outer(h,n[i,j]),axis=1)
            m=(h>-0.03)&(lat<0.012)
            if m.any(): disp[i,j]=max(0,(h[m]+MARG*(1-lat[m]/0.012)).max())
    if disp.max()<1e-4: break
    for _ in range(3):   # spread smoothly so no dents/bumps
        avg=0.25*(np.roll(disp,1,1)+np.roll(disp,-1,1)); avg[1:M]+=0.25*(disp[:-2]+disp[2:])
        disp=np.maximum(disp,0.7*avg)
    disp[:2]=0; disp[M]=0
    print('collision pass',it,'max push mm',disp.max()*1000, 'verts',(disp>1e-4).sum())
    G=G+n*disp[:,:,None]
# ---------- taut-fabric pass: outward-only smoothing fills dents between strands/bun ----------
K=P.get('taut',60)
for it in range(K):
    n=vnormals(G)
    avg=0.25*(np.roll(G,1,1)+np.roll(G,-1,1)); avg[1:M]+=0.25*(G[:-2]+G[2:])
    lap=avg-G; s=(lap*n).sum(2); s=np.maximum(s,0)
    s[:2]=0; s[M]=0
    # tangential relax for even quads
    t=lap-n*(lap*n).sum(2,keepdims=True); t[:2]=0; t[M]=0
    G=G+n*s[:,:,None]*0.8+t*0.3
print('taut done')
# ---------- Taubin fairing (rounds convex corners), coverage restored by broad pushes below ----------
for it in range(P.get('taubin',40)):
    for lam in (0.5,-0.53):
        avg=0.25*(np.roll(G,1,1)+np.roll(G,-1,1)); avg[1:M]+=0.25*(G[:-2]+G[2:])
        d=lam*(avg-G); d[:2]=0; d[M]=0; G=G+d
# ---------- face-exact pass ----------
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
quads=[(i*N+j,i*N+(j+1)%N,(i+1)*N+(j+1)%N,(i+1)*N+j) for i in range(M) for j in range(N)]
for it in range(25):
    flat=G.reshape(-1,3); bvh=BVHTree.FromPolygons([Vector(p) for p in flat],quads)
    n=vnormals(G).reshape(-1,3); push=np.zeros(len(flat)); cnt=0
    near=SP[kd.query_ball_point(np.array([0,0.0,0.6]),0.0)] if False else SP
    for p in near:
        loc,nor,fi,d=bvh.find_nearest(Vector(p),0.03)
        if loc is None: continue
        r=fi//N
        if r<2 or r>M-3: continue
        gn=np.array(nor); vv=quads[fi]; gn*=np.sign(gn@n[vv[0]])
        pen=gn@(p-np.array(loc))+MARG
        if pen>0:
            cnt+=1
            for k in vv: push[k]=max(push[k],pen)
    print('face pass',it,'points',cnt,'max mm',push.max()*1000)
    if cnt==0: break
    pg=push.reshape(M1,N)*1.15
    for _ in range(int(P.get('spread',6))):
        a=0.25*(np.roll(pg,1,1)+np.roll(pg,-1,1)); a[1:M]+=0.25*(pg[:-2]+pg[2:]); pg=np.maximum(pg,P.get('sf',0.96)*a)
    pg[:2]=0; pg[M]=0
    G=G+vnormals(G)*pg[:,:,None]
    for _k in range(40):   # re-tauten around the bump
        n2=vnormals(G); avg=0.25*(np.roll(G,1,1)+np.roll(G,-1,1)); avg[1:M]+=0.25*(G[:-2]+G[2:])
        s=np.maximum(((avg-G)*n2).sum(2),0); s[:2]=0; s[M]=0; G=G+n2*s[:,:,None]*0.8
np.save(sys.argv[3] if len(sys.argv)>3 else 'grid.npy',G)
print('phi stats',np.abs(phi(G.reshape(-1,3))).max())
seg=np.linalg.norm(np.diff(G,axis=1),axis=2); print('row seg min/max',seg.min(),seg.max())
seg=np.linalg.norm(np.diff(G,axis=0),axis=2); print('col seg min/max',seg.min(),seg.max())
