import bpy, bmesh, sys, numpy as np, json
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
args=dict(a.split('=',1) for a in sys.argv[1:])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=args['src'])
for o in list(bpy.data.objects):
    if o.name.startswith('Icosphere'): bpy.data.objects.remove(o)
arm=[o for o in bpy.data.objects if o.type=='ARMATURE'][0]
body=bpy.data.objects['Ch37_Body']
G=np.load(args['grid']); M1,N,_=G.shape; M=M1-1
THICK=float(args.get('thick',0.0022))
# ---------------- mesh ----------------
inv=body.matrix_world.inverted()
me=bpy.data.meshes.new('Ch37_SportHijab')
verts=[tuple(inv@Vector(p)) for p in G.reshape(-1,3)]
vid=lambda i,j:i*N+(j%N)
faces=[]
for i in range(M):
    for j in range(N):
        faces.append((vid(i,j),vid(i,j+1),vid(i+1,j+1),vid(i+1,j)))
me.from_pydata(verts,[],faces); me.update()
# normals should point outward (away from head centre)
me.validate()
ob=bpy.data.objects.new('Ch37_SportHijab',me)
bpy.context.scene.collection.objects.link(ob)
ob.parent=body.parent; ob.parent_type=body.parent_type
ob.matrix_parent_inverse=body.matrix_parent_inverse.copy(); ob.matrix_basis=body.matrix_basis.copy()
bpy.context.view_layer.update()
# orientation check
c=np.array([0,-0.005,0.615]); bm=bmesh.new(); bm.from_mesh(me); bm.normal_update()
sgn=np.mean([ (ob.matrix_world.to_3x3()@f.normal).dot(Vector(ob.matrix_world@f.calc_center_median())-Vector(c)) for f in bm.faces])
if sgn<0:
    bmesh.ops.reverse_faces(bm,faces=bm.faces[:]); print('flipped')
# UVs: seam along column 0 ; store grid (u,v) and physical row/column arc length as attributes
G_s=np.concatenate([np.zeros((M1,1)),np.cumsum(np.linalg.norm(np.diff(np.concatenate([G,G[:,:1]],1),axis=1),axis=2),1)],1) # M1 x N+1
G_t=np.concatenate([np.zeros((1,N)),np.cumsum(np.linalg.norm(np.diff(G,axis=0),axis=2),0)],0) # M1 x N
uvl=bm.loops.layers.uv.new('UVMap')
st=bm.loops.layers.uv.new('fabric_st')  # physical coords (metres) for texture synthesis
for f in bm.faces:
    for l in f.loops:
        k=l.vert.index; i,j=divmod(k,N)
        # decide whether this loop belongs to the 'wrap' side (j==0 used as j==N)
        js=[ll.vert.index%N for ll in f.loops]
        jj=j
        if j==0 and max(js)==N-1: jj=N
        l[uvl].uv=(jj/N, 1-i/M)
        l[st].uv=(G_s[i,jj], G_t[i,j%N])
for e in bm.edges:
    a,b=[v.index for v in e.verts]
    if a%N==0 and b%N==0: e.seam=True
bm.to_mesh(me); bm.free()
for p in me.polygons: p.use_smooth=True
# ---------------- skin weights ----------------
bones=[b.name for b in arm.data.bones]; bix={n:i for i,n in enumerate(bones)}
src=[]
for n in ['Ch37_Body','Ch37_Hair','Ch37_Shirt']:
    o=bpy.data.objects[n]; m=o.data
    W=np.zeros((len(m.vertices),len(bones)),np.float32)
    gn={g.index:g.name for g in o.vertex_groups}
    for v in m.vertices:
        for g in v.groups:
            if gn[g.group] in bix: W[v.index,bix[gn[g.group]]]=g.weight
    co=[o.matrix_world@v.co for v in m.vertices]
    m.calc_loop_triangles()
    tris=[tuple(t.vertices) for t in m.loop_triangles]
    src.append((n,BVHTree.FromPolygons(co,tris),W,np.array(co),tris))
HW=np.zeros((len(me.vertices),len(bones)),np.float32)
for v in me.vertices:
    p=ob.matrix_world@v.co; best=None
    for n,bvh,W,co,tris in src:
        loc,nor,fi,d=bvh.find_nearest(p)
        if loc is None: continue
        if n=='Ch37_Shirt': d*=0.85   # prefer torso garment for drape area
        if best is None or d<best[0]: best=(d,n,loc,fi,W,co,tris)
    d,n,loc,fi,W,co,tris=best
    a,b,cc=[co[k] for k in tris[fi]]
    # barycentric
    v0,v1,v2=b-a,cc-a,np.array(loc)-a
    d00,d01,d11,d20,d21=v0@v0,v0@v1,v1@v1,v2@v0,v2@v1
    den=d00*d11-d01*d01+1e-12; bb=(d11*d20-d01*d21)/den; gg=(d00*d21-d01*d20)/den; aa=1-bb-gg
    w=np.clip([aa,bb,gg],0,1); w/=w.sum()
    HW[v.index]=sum(w[k]*W[tris[fi][k]] for k in range(3))
# smooth weights across grid (cloth-like, avoids tearing)
Wg=HW.reshape(M1,N,-1)
for _ in range(int(args.get('wsmooth',12))):
    avg=0.25*(np.roll(Wg,1,1)+np.roll(Wg,-1,1)); avg[1:M]+=0.25*(Wg[:-2]+Wg[2:]); avg[0]+=0.5*Wg[1]; avg[M]+=0.5*Wg[M-1]
    Wg=0.5*Wg+0.5*avg
HW=Wg.reshape(-1,len(bones))
# head region rigid to Head bone (keeps bun/hair covered under any head rotation); blend to neck below the jaw
zr=G.reshape(-1,3)[:,2]
hf=np.clip((zr-0.525)/0.05,0,1); hf=hf*hf*(3-2*hf)
Hd=np.zeros_like(HW); Hd[:,bix['mixamorig6_Head']]=1
HW=HW*(1-hf[:,None])+Hd*hf[:,None]
# limit 4 influences, normalize
top=np.argsort(-HW,1)[:,:4]; L=np.zeros_like(HW)
np.put_along_axis(L,top,np.take_along_axis(HW,top,1),1); L[L<0.01]=0; L/=L.sum(1,keepdims=True)
used=np.where(L.max(0)>0)[0]; print('bones used',[bones[i] for i in used])
for i in used:
    vg=ob.vertex_groups.new(name=bones[i])
    for k in np.where(L[:,i]>0)[0]: vg.add([int(k)],float(L[k,i]),'REPLACE')
mod=ob.modifiers.new('Armature','ARMATURE'); mod.object=arm
# ---------------- thickness ----------------
sol=ob.modifiers.new('Solidify','SOLIDIFY'); sol.thickness=THICK; sol.offset=-1; sol.use_rim=True; sol.use_even_offset=True; sol.use_quality_normals=True
bpy.context.view_layer.objects.active=ob
with bpy.context.temp_override(object=ob, active_object=ob):
    bpy.ops.object.modifier_move_to_index(modifier='Solidify', index=0)
    bpy.ops.object.modifier_apply(modifier='Solidify')
np.save(args.get('wout','weights.npy'),L)
bpy.ops.wm.save_as_mainfile(filepath=args['out'])
print('verts',len(me.vertices),'faces',len(me.polygons))
