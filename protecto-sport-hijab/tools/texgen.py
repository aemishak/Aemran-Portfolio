import numpy as np, sys
from PIL import Image
from scipy.ndimage import map_coordinates, gaussian_filter
G=np.load(sys.argv[1]); out=sys.argv[2]; R=int(sys.argv[3]) if len(sys.argv)>3 else 2048
M1,N,_=G.shape; M=M1-1
Gw=np.concatenate([G,G[:,:1]],1)
Gs=np.concatenate([np.zeros((M1,1)),np.cumsum(np.linalg.norm(np.diff(Gw,axis=1),axis=2),1)],1)   # M1 x N+1
Gt=np.concatenate([np.zeros((1,N+1)),np.cumsum(np.linalg.norm(np.diff(Gw,axis=0),axis=2),0)],0)  # M1 x N+1
yy,xx=np.mgrid[0:R,0:R]+0.5
u=xx/R; v=1-yy/R
ci=(1-v)*M; cj=u*N
smp=lambda A: map_coordinates(A,[ci,cj],order=1,mode='nearest')
s=smp(Gs); t=smp(Gt); L=smp(np.repeat(Gs[:,-1:],N+1,1)); T=smp(np.repeat(Gt[-1:,:],M1,0))
mm=1000.0; s*=mm; t*=mm; L*=mm; T*=mm
dseam=np.minimum(s,L-s); them=T-t
rng=np.random.default_rng(7)
# ---- jersey knit (V-shaped loops), wales along t ----
pw,pc=2.0,1.6
a=s/pw; b=t/pc
x=np.mod(a,1)-0.5; y=np.mod(b+np.abs(x)*0.9,1)
knit=np.sin(np.pi*y)**0.7*(1-(2*np.abs(x))**6)
# binding near face edge: finer, flatter rib
bind=np.clip((7.5-t)/1.0,0,1)
knit=knit*(1-0.6*bind)+0.6*bind*(0.5+0.5*np.cos(2*np.pi*s/1.2))
h=0.35*knit
# fold/rolled edge of binding & hem
h+=0.6*np.exp(-((t-1.5)/2.2)**2)+0.5*np.exp(-((them-1.5)/2.2)**2)
h-=0.35*np.exp(-((t-7.5)/0.6)**2)          # turn-back groove
def stitch_line(d, along, period=3.2, duty=0.72, w=0.32):
    on=(np.mod(along/period,1)<duty).astype(float)
    return np.exp(-(d/w)**2)*on
th=np.zeros_like(h)
th+=stitch_line(t-6.2,s); th+=stitch_line(them-7.0,s); th+=stitch_line(them-10.5,s)
# center-back flatlock seam (zig-zag cover thread + two needle lines)
zig=2.4*(2*np.abs(np.mod(t/3.6,1)-0.5)*2-1)
seamband=np.exp(-(dseam/3.6)**6)
th+=np.exp(-(((s-L/2+L/2)*0)+0))*0
thL=np.where(s<L/2,s,s-L)   # signed distance across seam
th+=np.exp(-((thL-zig)/0.35)**2)*seamband
th+=np.exp(-((np.abs(thL)-3.2)/0.3)**2)*np.clip(1-np.abs(thL)/6,0,1)
th=np.clip(th,0,1)
h=h*(1-0.5*seamband)+0.25*seamband+0.9*th
h+=gaussian_filter(rng.standard_normal(h.shape),1.5)*0.03
# ---- normal map (tangent space, OpenGL/glTF convention) ----
dsdx=np.gradient(s,axis=1); dtdy=np.gradient(t,axis=0)
mmpx=np.sqrt(np.gradient(s,axis=1)**2+np.gradient(t,axis=1)**2).mean()
gy,gx=np.gradient(h)
k=float(sys.argv[4]) if len(sys.argv)>4 else 3.0
nx=-gx*k; ny=gy*k; nz=np.ones_like(h)
n=np.stack([nx,ny,nz],-1); n/=np.linalg.norm(n,axis=-1,keepdims=True)
Image.fromarray(((n*0.5+0.5)*255+0.5).astype(np.uint8)).save(out+'_normal.png',optimize=True)
# ---- base colour (charcoal black jersey, subtle heather) ----
heather=gaussian_filter(rng.standard_normal(h.shape),0.8)*0.12+gaussian_filter(rng.standard_normal(h.shape),6)*0.08
base_lin=0.016*(1+heather)*(0.85+0.3*knit)
thread_lin=0.032
col=base_lin*(1-th)+thread_lin*th
col=np.clip(col,0,1)
srgb=np.where(col<=0.0031308,12.92*col,1.055*col**(1/2.4)-0.055)
rgb=np.stack([srgb*0.98,srgb*0.985,srgb*1.03],-1)
Image.fromarray((np.clip(rgb,0,1)*255+0.5).astype(np.uint8)).save(out+'_basecolor.png',optimize=True)
# ---- ORM ----
ao=1-0.25*np.exp(-((t-7.5)/0.8)**2)-0.15*np.exp(-((np.abs(thL)-3.2)/0.8)**2)*np.clip(1-np.abs(thL)/6,0,1)-0.12*(1-knit)*0.5
rough=0.80-0.12*th-0.05*bind+0.03*heather
orm=np.stack([ao,np.clip(rough,0,1),np.zeros_like(ao)],-1)
Image.fromarray((orm*255+0.5).astype(np.uint8)).save(out+'_orm.png',optimize=True)
print('mm per px ~',mmpx, 'row len face/hem mm',Gs[0,-1]*mm/1000*1000, Gs[-1,-1])
