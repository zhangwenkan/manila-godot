"""Extend the approved printed jade card through an independent Blender MCP session."""
import ast
import json
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

ROOT = Path(r'F:/马尼拉godot/manila-godot')
OUTPUT = ROOT / 'docs/previews/cargo-cards-simple-20261204'
ASSETS = ROOT / 'demo/tropical_harbor_3d/assets/auction'
scene = bpy.data.scenes['Cargo cards']
bpy.context.window.scene = scene

for filename, names in (
    ('build_anchor_card.py', {'pigment', 'group'}),
    ('build_jade_card.py', {'export_copy', 'merged_group'}),
):
    tree = ast.parse((ROOT / 'tools/election_props' / filename).read_text(encoding='utf-8'))
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    exec(compile(ast.Module(body=functions, type_ignores=[]), filename, 'exec'))

reference_data = json.loads((OUTPUT / 'print-check.json').read_text(encoding='utf-8'))
jade_front = bpy.data.objects['CardJadeFront']
fronts = [('Jade', jade_front)]


def remap(value, previous, current):
    for index in range(len(previous)-1):
        if value <= previous[index+1]:
            fraction = (value-previous[index])/(previous[index+1]-previous[index])
            return current[index] + fraction*(current[index+1]-current[index])
    return current[-1] + (value-previous[-1])*(current[-1]-current[-2])/(previous[-1]-previous[-2])


for name in ('Silk', 'Ginseng', 'Nutmeg'):
    specification = reference_data[name.lower()]
    left, top, right, bottom = specification['source_crop']
    inner_x = [specification['vertical_line_x_ranges'][0][1],
               specification['vertical_line_x_ranges'][1][0]]
    rail_y = [specification['inner_frame_centerlines'][1],
              specification['inner_frame_centerlines'][3]]
    frame_hex = ''.join(f'{channel:02X}' for channel in specification['frame_rgb'])
    old = bpy.data.objects.get('Card'+name+'Front')
    if old:
        for child in list(old.children):
            bpy.data.objects.remove(child, do_unlink=True)
        bpy.data.objects.remove(old, do_unlink=True)
    front = group('Card'+name+'Front')
    front['source_reference'] = specification['source']
    frame_material = pigment(name.lower()+' embossed frame', frame_hex, .56)
    for original in jade_front.children:
        obj = original.copy()
        obj.data = original.data.copy()
        obj.name = name+' '+original.name
        obj.parent = front
        scene.collection.objects.link(obj)
        obj.hide_render = False
        obj.hide_set(False)
        is_print = any(node.type=='TEX_IMAGE' for material in original.data.materials
                       for node in material.node_tree.nodes)
        if is_print:
            material = original.data.materials[0].copy()
            material.name = 'Card pigment - '+name.lower()+' original printed illustration'
            texture = next(node for node in material.node_tree.nodes if node.type=='TEX_IMAGE')
            texture.image = bpy.data.images.load(str(OUTPUT/(name.lower()+'-printed-face.png')),
                                                check_existing=True)
            texture.image.reload()
            texture.image.pack()
            obj.data.materials.clear()
            obj.data.materials.append(material)
            assert len(obj.data.uv_layers)==1 and obj.data.uv_layers[0].name=='UVMap'
        else:
            obj.data.materials.clear()
            obj.data.materials.append(frame_material)
            for vertex in obj.data.vertices:
                source_x = (vertex.co.x/.23+.5)*1265+135
                source_y = (.5-vertex.co.y/.326)*1803+137
                x = remap(source_x, [135,194,1343,1400],
                          [left,*inner_x,right])
                y = remap(source_y, [137,413,1673,1940],
                          [top,*rail_y,bottom])
                vertex.co.x = ((x-left)/(right-left)-.5)*.23
                vertex.co.y = (.5-(y-top)/(bottom-top))*.326
            obj.data.update()
        obj['cargo'] = name.lower()
    fronts.append((name,front))

bpy.context.view_layer.update()
report = {'construction': 'Four flat printed illustrations with modeled shallow frames and shared physical card',
          'fronts': {}}
for name,front in fronts:
    parts = {}
    points = []
    for obj in front.children:
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=1e-9)
        bad = sum(not edge.is_manifold for edge in bm.edges)
        bm.free()
        assert bad==0,(name,obj.name,bad)
        parts[obj.name] = {'vertices':len(obj.data.vertices),'non_manifold_edges':bad}
        points.extend(obj.matrix_world @ vertex.co for vertex in obj.data.vertices)
    report['fronts'][name] = {'editable_parts':len(parts),'parts':parts,
                              'depth':[min(point.z for point in points),max(point.z for point in points)]}

# Export the unchanged body and backs using the same merge order as the jade card.
export_scene = bpy.data.scenes.new('Cargo printed cards runtime export')
bpy.context.window.scene = export_scene
original_names = []
export_copy(bpy.data.objects['CardBody'],'CardBody')
face_copy = export_copy(bpy.data.objects['CardFace'],'CardFace')
face_copy.data.materials.clear()
face_copy.data.materials.append(pigment('jade neutral paper', 'D1ECD1', .57))
back_copy,back_mesh = merged_group(bpy.data.objects['CardBackTop'],'CardBackTop','BackDesign')
original_bottom = bpy.data.objects['CardBack']
original_names.append((original_bottom,original_bottom.name))
original_bottom.name = 'Editable CardBack'
bottom_group = bpy.data.objects.new('CardBack',None)
bottom_group.rotation_euler.x = math.pi
export_scene.collection.objects.link(bottom_group)
underside = back_mesh.copy()
underside.name = 'BackDesign underside'
underside.parent = bottom_group
export_scene.collection.objects.link(underside)
for name,front in fronts:
    container,merged = merged_group(front,'Card'+name+'Front',name+'Design')
    report['fronts'][name]['runtime_vertices'] = len(merged.data.vertices)
    report['fronts'][name]['runtime_materials'] = len(merged.data.materials)
    assert len(merged.data.materials)==2
    assert len(merged.data.uv_layers)==1 and merged.data.uv_layers[0].name=='UVMap'
bpy.context.view_layer.update()
bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.gltf(filepath=str(ASSETS/'cargo_card.glb'),export_format='GLB',
                         use_selection=True,export_materials='EXPORT',export_yup=True)
for obj in list(export_scene.objects):
    bpy.data.objects.remove(obj,do_unlink=True)
bpy.data.scenes.remove(export_scene)
bpy.context.window.scene = scene
for obj,name in original_names:
    obj.name = name

for name,front in fronts:
    for child in front.children:
        child.hide_render = name!='Jade'
        child.hide_set(name!='Jade')
for child in bpy.data.objects['CardBackTop'].children:
    child.hide_render = True
    child.hide_set(True)
bpy.data.objects['CardFace'].hide_render = True
bpy.data.objects['CardFace'].hide_set(True)
scene['cargo_front_construction'] = report['construction']
(OUTPUT/'model-check.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT/'Manila_Cargo_Prints.blend'))
print('CARGO_PRINT_CARDS_EXPORTED',json.dumps({name:{key:value for key,value in data.items() if key!='parts'}
                                           for name,data in report['fronts'].items()}))
