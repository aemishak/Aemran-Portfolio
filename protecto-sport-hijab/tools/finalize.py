import bpy, sys, os
args=dict(a.split('=',1) for a in sys.argv[1:])
bpy.ops.wm.open_mainfile(filepath=args['src'])
hj=bpy.data.objects['Ch37_SportHijab']; tex=args['tex']
m=bpy.data.materials.new('M_SportHijab'); m.use_nodes=True; nt=m.node_tree; N=nt.nodes; Lk=nt.links
bs=N['Principled BSDF']
def img(name,cs):
    i=bpy.data.images.load(os.path.join(tex,name)); i.colorspace_settings.name=cs
    n=N.new('ShaderNodeTexImage'); n.image=i; return n
bc=img('Ch37_SportHijab_basecolor.png','sRGB'); nm=img('Ch37_SportHijab_normal.png','Non-Color'); orm=img('Ch37_SportHijab_orm.png','Non-Color')
Lk.new(bc.outputs['Color'],bs.inputs['Base Color'])
nmap=N.new('ShaderNodeNormalMap'); Lk.new(nm.outputs['Color'],nmap.inputs['Color']); Lk.new(nmap.outputs['Normal'],bs.inputs['Normal'])
sep=N.new('ShaderNodeSeparateColor'); Lk.new(orm.outputs['Color'],sep.inputs['Color'])
Lk.new(sep.outputs['Green'],bs.inputs['Roughness']); Lk.new(sep.outputs['Blue'],bs.inputs['Metallic'])
# glTF occlusion via the exporter's custom output group
g=bpy.data.node_groups.get('glTF Material Output') or bpy.data.node_groups.new('glTF Material Output','ShaderNodeTree')
if not g.interface.items_tree:
    g.interface.new_socket('Occlusion',in_out='INPUT',socket_type='NodeSocketFloat')
    g.interface.new_socket('Thickness',in_out='INPUT',socket_type='NodeSocketFloat')
go=N.new('ShaderNodeGroup'); go.node_tree=g; Lk.new(sep.outputs['Red'],go.inputs['Occlusion'])
# soft fabric sheen (exported as KHR_materials_sheen)
try:
    bs.inputs['Sheen Weight'].default_value=0.0; bs.inputs['Sheen Tint'].default_value=(0.2,0.2,0.22,1); bs.inputs['Sheen Roughness'].default_value=0.5
except KeyError: pass
bs.inputs['Specular IOR Level'].default_value=0.5
m.use_backface_culling=True
hj.data.materials.clear(); hj.data.materials.append(m)
if 'fabric_st' in hj.data.uv_layers: hj.data.uv_layers.remove(hj.data.uv_layers['fabric_st'])
hj.data.uv_layers['UVMap'].active_render=True
bpy.ops.wm.save_as_mainfile(filepath=args['out'])
