import bpy, sys, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
args=dict(a.split('=',1) for a in sys.argv[1:])
bpy.ops.wm.open_mainfile(filepath=args['src'])
if 'save' in args: pass
sc=bpy.context.scene; arm=[o for o in sc.objects if o.type=='ARMATURE'][0]
hj=bpy.data.objects['Ch37_SportHijab']; NOUT=int(args.get('nout',3520))
names=['Ch37_Hair','Ch37_Body','Ch37_Shirt','Ch37_Zipper']
def state(frame):
    if frame=='rest':
        arm.data.pose_position='REST'
    else:
        arm.data.pose_position='POSE'
        if frame<0: arm.animation_data.action=None
        if frame==-2:
            import math
            from mathutils import Euler
            arm.animation_data.action=None
            P=arm.pose.bones
            for pb in P: pb.rotation_mode='XYZ'
            def rot(n,x,y,z): P['mixamorig6_'+n].rotation_euler=Euler((math.radians(x),math.radians(y),math.radians(z)))
            rot('Head',*[float(v) for v in args.get('head','20,35,8').split(',')]); rot('Neck',*[float(v) for v in args.get('neck','10,10,0').split(',')])
            rot('LeftArm',*[float(v) for v in args.get('larm','0,0,60').split(',')]); rot('RightArm',*[float(v) for v in args.get('rarm','0,0,-60').split(',')])
            rot('LeftShoulder',0,0,8); rot('RightShoulder',0,0,-8)
        else: arm.animation_data.action=bpy.data.actions[0]; sc.frame_set(frame)
    bpy.context.view_layer.update(); dg=bpy.context.evaluated_depsgraph_get()
    def mesh(o):
        e=o.evaluated_get(dg); m=e.to_mesh(); mw=o.matrix_world
        co=[mw@v.co for v in m.vertices]; polys=[tuple(p.vertices) for p in m.polygons]; e.to_mesh_clear(); return co,polys
    hc,hp=mesh(hj); bvh=BVHTree.FromPolygons(hc,hp[:NOUT])
    out={}
    for n in names:
        co,_=mesh(bpy.data.objects[n]); res=[]
        for p in co:
            loc,nor,fi,d=bvh.find_nearest(p)
            res.append((nor.dot(p-loc) if loc else 1, d if loc else 9, fi if loc else -1))
        out[n]=np.array(res)
    return out
R=state('rest')
NC=int(args.get('ncols',80)); MR=NOUT//NC
inner=lambda f: (f//NC>=2)&(f//NC<MR-2)
cov={n:(R[n][:,0]<0.004)&(R[n][:,1]<0.06)&inner(R[n][:,2].astype(int)) for n in names}
print({n:int(c.sum()) for n,c in cov.items()})
for fr in ['rest',-1,-2]+[int(f) for f in args.get('frames','').split(',') if f]:
    S_=state(fr) if fr!='rest' else R
    rep={n:int(((S_[n][:,0]>-0.0005)&cov[n]).sum()) for n in names}
    print('frame',fr,'poke-through verts',rep, 'worst', {n:round(float(S_[n][cov[n],0].max())*1000,1) for n in names})

if 'save' in args:
    state(-2); bpy.ops.wm.save_as_mainfile(filepath=args['save'])
