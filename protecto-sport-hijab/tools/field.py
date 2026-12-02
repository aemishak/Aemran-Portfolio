# Build closed-envelope signed distance field around head/hair/neck/upper torso (rest space)
import bpy, sys, numpy as np
from scipy import ndimage as ndi
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=sys.argv[1])
VOX=0.0025
lo=np.array([-0.24,-0.24,0.20]); hi=np.array([0.24,0.22,0.80])
shape=np.ceil((hi-lo)/VOX).astype(int)+1
print('grid',shape, shape.prod())
pts=[]; VV=[]
rng=np.random.default_rng(0)
for n in ['Ch37_Body','Ch37_Hair','Ch37_Shirt','Ch37_Zipper']:
    o=bpy.data.objects[n]; me=o.data; me.calc_loop_triangles()
    co=np.array([o.matrix_world@v.co for v in me.vertices])
    tri=np.array([t.vertices[:] for t in me.loop_triangles])
    A,B,C=co[tri[:,0]],co[tri[:,1]],co[tri[:,2]]
    keep=((np.minimum(np.minimum(A,B),C)<hi).all(1))&((np.maximum(np.maximum(A,B),C)>lo).all(1))
    A,B,C=A[keep],B[keep],C[keep]
    area=0.5*np.linalg.norm(np.cross(B-A,C-A),axis=1)
    k=np.maximum(1,np.ceil(area/(VOX*0.4)**2)).astype(int)
    idx=np.repeat(np.arange(len(A)),k)
    r1=rng.random(len(idx)); r2=rng.random(len(idx)); m=r1+r2>1; r1[m]=1-r1[m]; r2[m]=1-r2[m]
    P=A[idx]+(B[idx]-A[idx])*r1[:,None]+(C[idx]-A[idx])*r2[:,None]
    pts.append(np.vstack([P,A,B,C])); VV.append(co); print(n,len(P))
P=np.vstack(pts); P=P[((P>lo)&(P<hi)).all(1)]
ijk=np.round((P-lo)/VOX).astype(int)
surf=np.zeros(shape,bool); surf[ijk[:,0],ijk[:,1],ijk[:,2]]=True
dist=ndi.distance_transform_edt(~surf)*VOX
def closing(R):
    S=dist<=R
    lab,_=ndi.label(~S)
    border=np.unique(np.concatenate([lab[0].ravel(),lab[-1].ravel(),lab[:,0].ravel(),lab[:,-1].ravel(),lab[:,:,0].ravel(),lab[:,:,-1].ravel()]))
    border=border[border>0]
    ext=np.isin(lab,border)
    filled=~ext
    ein=ndi.distance_transform_edt(filled)*VOX
    Cl=ein>=R
    sd=ndi.distance_transform_edt(~Cl)*VOX-ndi.distance_transform_edt(Cl)*VOX
    return sd
sdf=closing(0.014); sdb=closing(float(sys.argv[3]) if len(sys.argv)>3 else 0.05); sd2=closing(0.040)
y=lo[1]+np.arange(shape[1])*VOX
wb=np.clip((y-(-0.03))/(0.05),0,1); wb=wb*wb*(3-2*wb)
sd1=sdf*(1-wb)[None,:,None]+sdb*wb[None,:,None]
z=lo[2]+np.arange(shape[2])*VOX
w=np.clip((0.495-z)/(0.495-0.445),0,1); w=w*w*(3-2*w)
sd=sd1*(1-w)[None,None,:]+sd2*w[None,None,:]
sd=ndi.gaussian_filter(sd,1.6)
# guarantee containment of every original surface sample (strand tips, bun) then re-smooth
sd=np.minimum(sd,dist-0.004); sd=ndi.gaussian_filter(sd,1.8); sd=np.minimum(sd,dist-0.0015)
Vall=np.vstack(VV); Vall=Vall[((Vall>lo)&(Vall<hi)).all(1)]
np.save(sys.argv[2].replace('.npz','_pts.npy'),np.vstack([P[::4],Vall]).astype(np.float32))
np.savez_compressed(sys.argv[2],sd=sd.astype(np.float32),lo=lo,vox=VOX)
print('done', sd.min(), sd.max())
