"""Run only through execute_blender_code in this project's isolated GUI Blender MCP.

Creates the character pose from the original editable seating source. This file
is not a command-line/background modeling entry point.
"""
import bpy, math, json, numpy as np, hashlib
from pathlib import Path
from mathutils import Vector, Matrix
ROOT=Path('F:/马尼拉godot/manila-godot')
OUT=ROOT/'docs/previews/four-player-seating-20261207'
source=ROOT/'docs/previews/seating-20261203/Manila_Seating.blend'
# Append the editable character to an independent scene; the open deck source
# and its objects are neither altered nor saved.
scene=bpy.data.scenes.new('Four player seating | Kage pose')
bpy.context.window.scene=scene
with bpy.data.libraries.load(str(source),link=False) as (available,loaded):
    assert 'Kage external model' in available.objects
    loaded.objects=['Kage external model']
actor=loaded.objects[0]
scene.collection.objects.link(actor)
assert actor.data.shape_keys and 'Original supplied pose' in actor.data.shape_keys.key_blocks
base=np.array([v.co[:] for v in actor.data.shape_keys.key_blocks['Original supplied pose'].data])
coords=base.copy()
t=np.clip((base[:,2]-.18)/(.235-.18),0,1)
weights=t*t*(3-2*t)
sword=(base[:,0]<-.055)&(base[:,1]>.142)&(base[:,2]<.40)
weights[sword]=0
pivot=Vector((-.018,0,.155))
for i in np.flatnonzero(weights>0):
    weight=float(weights[i])
    rotation=Matrix.Rotation(math.radians(-10)*weight,3,'Z') @ Matrix.Rotation(math.radians(-12)*weight,3,'Y')
    coords[i]=pivot+rotation@(Vector(base[i])-pivot)
key=actor.data.shape_keys.key_blocks['Rightward glance']
key.name='Subtle table glance'
for vertex,co in zip(key.data,coords):
    vertex.co=co
for shape in actor.data.shape_keys.key_blocks:
    shape.value=0
key.value=1
actor.location=(0,0,0)
actor.rotation_euler=(0,0,0)
actor.scale=(1,1,1)
actor['head_turn_degrees']=-10
actor['head_lift_degrees']=12
bpy.context.view_layer.update()
deps=bpy.context.evaluated_depsgraph_get()
mesh=bpy.data.meshes.new_from_object(actor.evaluated_get(deps),preserve_all_data_layers=True,depsgraph=deps)
export=bpy.data.objects.new('Kage table glance',mesh)
scene.collection.objects.link(export)
bpy.ops.object.select_all(action='DESELECT')
export.select_set(True)
bpy.context.view_layer.objects.active=export
bpy.ops.export_scene.gltf(filepath=str(OUT/'kage-table-glance.glb'),use_selection=True,export_yup=True,export_apply=True,export_morph=False)
bpy.data.objects.remove(export,do_unlink=True)
bpy.data.meshes.remove(mesh)
images=set()
for mat in actor.data.materials:
    if mat and mat.use_nodes:
        for node in mat.node_tree.nodes:
            if node.type=='TEX_IMAGE' and node.image:
                node.image.pack()
                images.add(node.image.name)
# Save just this scene and its dependencies as a separate editable source.
bpy.data.libraries.write(str(OUT/'Manila_Four_Player_Kage.blend'),{scene},fake_user=True,compress=True)
report={'source':str(source),'new_source':str(OUT/'Manila_Four_Player_Kage.blend'),'head_turn_degrees':-10,
        'head_lift_degrees':12,'changed_vertices':int((weights>0).sum()),'vertices':len(base),'packed_images':sorted(images),
        'body_outside_blend_unchanged':bool(np.all(coords[weights==0]==base[weights==0]))}
(OUT/'kage-pose-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
