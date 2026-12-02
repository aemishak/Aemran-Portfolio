import bpy, sys
args=dict(a.split('=',1) for a in sys.argv[1:])
bpy.ops.wm.open_mainfile(filepath=args['src'])
arm=[o for o in bpy.data.objects if o.type=='ARMATURE'][0]; hj=bpy.data.objects['Ch37_SportHijab']
# hijab-only accessory (armature + hijab), no animation
bpy.ops.object.select_all(action='DESELECT'); arm.select_set(True); hj.select_set(True)
bpy.context.view_layer.objects.active=arm
bpy.ops.export_scene.gltf(filepath=args['acc_glb'],use_selection=True,export_animations=False,export_skins=True,export_yup=True,export_apply=False)
bpy.ops.export_scene.fbx(filepath=args['acc_fbx'],use_selection=True,object_types={'ARMATURE','MESH'},add_leaf_bones=False,bake_anim=False,path_mode='COPY',embed_textures=True,mesh_smooth_type='FACE')
# full character + hijab FBX (with original animation)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.fbx(filepath=args['full_fbx'],use_selection=False,object_types={'ARMATURE','MESH'},add_leaf_bones=False,bake_anim=True,path_mode='COPY',embed_textures=True,mesh_smooth_type='FACE')
