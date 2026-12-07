"""Build the printed jade face with its shallow frame, only via Blender MCP."""
import ast
import json
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

ROOT = Path(r'F:/马尼拉godot/manila-godot')
OUTPUT = ROOT / 'docs/previews/jade-card-simple-20261204'
ASSETS = ROOT / 'demo/tropical_harbor_3d/assets/auction'
WIDTH, LENGTH = .23, .326
scene = bpy.data.scenes['Cargo cards']
bpy.context.window.scene = scene

# Reuse the established closed contour helpers without running their builders.
for filename, names in (
    ('build_anchor_card.py', None),
    ('build_jade_simple_card.py', {'coordinates', 'image_coordinates', 'rounded_path', 'stroke_outline', 'band'}),
):
    tree = ast.parse((ROOT / 'tools/election_props' / filename).read_text(encoding='utf-8'))
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                 and (names is None or node.name in names)]
    exec(compile(ast.Module(body=functions, type_ignores=[]), filename, 'exec'))

old = bpy.data.objects.get('CardJadeFront')
if old:
    for obj in list(old.children):
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.objects.remove(old, do_unlink=True)
jade_front = group('CardJadeFront')

paper = pigment('jade neutral paper', 'D1ECD1', .57)
ink = pigment('jade embossed dark green frame', '134932', .56)
print_material = pigment('jade original printed illustration', 'FFFFFF', .57)
shader = next(node for node in print_material.node_tree.nodes if node.type == 'BSDF_PRINCIPLED')
shader.inputs['Specular IOR Level'].default_value = .30
texture = print_material.node_tree.nodes.new('ShaderNodeTexImage')
texture.image = bpy.data.images.load(str(OUTPUT / 'jade-printed-face.png'), check_existing=True)
texture.image.reload()
texture.image.pack()
texture.interpolation = 'Linear'
texture_coordinates = print_material.node_tree.nodes.new('ShaderNodeUVMap')
texture_coordinates.uv_map = 'UVMap'
print_material.node_tree.links.new(texture_coordinates.outputs['UV'], texture.inputs['Vector'])
print_material.node_tree.links.new(texture.outputs['Color'], shader.inputs['Base Color'])

face = solid('Mint paper with printed jade', rounded_rect(138,140,1397,1937,96),
             .00273,.00316,print_material,bevel=.00006,parent=jade_front)
while face.data.uv_layers:
    face.data.uv_layers.remove(face.data.uv_layers[0])
uv = face.data.uv_layers.new(name='UVMap')
uv.active_render = True
for polygon in face.data.polygons:
    for loop_index in polygon.loop_indices:
        vertex = face.data.vertices[face.data.loops[loop_index].vertex_index]
        x,y = image_coordinates(vertex.co)
        uv.data[loop_index].uv = ((x-135)/1265, 1-(y-137)/1803)
face.data.uv_layers.active = uv

outer = rounded_path([(203,177),(1335,177),(1335,221),(1370,221),(1370,1862),
                      (1335,1862),(1335,1903),(203,1903),(203,1862),(167,1862),
                      (167,221),(203,221)],18,True)
opening = rounded_path([(229,201),(1308,201),(1308,247),(1343,247),
    (1343,1834),(1308,1834),(1308,1879),(229,1879),(229,1834),(194,1834),
    (194,247),(229,247)],9,True)
solid('Continuous dark frame',outer,.00318,.00406,ink,[opening],.00004,jade_front)
for y in (413,1673):
    band('Horizontal frame rail',[(183,y),(1353,y)],23,.00318,.00410,ink)
corner = [(316,189),(316,317),(234,317),(234,278),(267,278),(267,239),
          (183,239),(183,367),(242,367)]
for sx,sy,label in [(1,1,'upper left'),(-1,1,'upper right'),(1,-1,'lower left'),(-1,-1,'lower right')]:
    points = [(x if sx>0 else 1536-x,y if sy>0 else 2080-y) for x,y in corner]
    band('Continuous corner meander '+label,rounded_path(points,20),25,.00335,.00445,ink)

crest = curve_path((642,374), [((625,374),(627,339),(650,322)),
    ((659,316),(666,316),(671,315)),((676,286),(699,268),(724,269)),
    ((733,217),(798,217),(810,269)),((837,267),(857,288),(862,316)),
    ((887,317),(907,339),(902,368)),((902,374),(900,374),(892,374))])
crest_opening = curve_path((704,356), [((705,312),(730,286),(768,286)),
    ((801,286),(827,316),(830,356)),(804,356),
    ((800,334),(791,319),(768,319)),((745,319),(735,334),(731,356))])
for offset,label in [(0,'header'),(1478,'footer')]:
    solid('Rounded crest '+label,[(x,y+offset) for x,y in crest],.00318,.00430,ink,
          holes=[[(x,y+offset) for x,y in crest_opening]],bevel=.00010,parent=jade_front)
    for x in (460,577,961,1078):
        points = [(x-33,301+offset),(x-12,301+offset),(x-12,277+offset),
                  (x+12,277+offset),(x+12,301+offset),(x+33,301+offset),
                  (x+33,324+offset),(x+12,324+offset),(x+12,344+offset),
                  (x-12,344+offset),(x-12,324+offset),(x-33,324+offset)]
        solid('Round ended four petal '+label,rounded_path(points,12,True),.00318,.00416,
              ink,bevel=.00010,parent=jade_front)

parts = list(jade_front.children)
report = {
    'construction': 'Original jade illustration printed on a flat card face, with shallow modeled frame',
    'editable_jade_parts': len(parts),
    'image_textures': 1,
    'printed_face_top': .00316,
    'parts': {},
}
for obj in parts:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-9)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bad = sum(not edge.is_manifold for edge in bm.edges)
    bm.to_mesh(obj.data)
    bm.free()
    assert bad == 0, (obj.name, bad)
    report['parts'][obj.name] = {'vertices': len(obj.data.vertices), 'non_manifold_edges': bad}

# Keep the established body, ordinary front UVs and both geometric backs.
bpy.context.view_layer.update()
legacy = (ROOT / 'tools/election_props/build_jade_card.py').read_text(encoding='utf-8')
start = legacy.index('# Export the existing back')
end = legacy.index("for child in bpy.data.objects['CardBackTop'].children:")
exec(compile(legacy[start:end], '<shared runtime card export>', 'exec'))

for child in bpy.data.objects['CardBackTop'].children:
    child.hide_render = True
    child.hide_set(True)
bpy.data.objects['CardFace'].hide_render = True
bpy.data.objects['CardFace'].hide_set(True)
bpy.data.objects['Display surface'].location.z = -.0053
scene.camera.location = (.23,-.36,.63)
scene.camera.rotation_euler = (Vector((0,0,0))-scene.camera.location).to_track_quat('-Z','Y').to_euler()
scene.camera.data.type = 'ORTHO'
scene.camera.data.ortho_scale = .40
scene.render.resolution_x = 1200
scene.render.resolution_y = 1400
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = str(OUTPUT / 'modeled-jade.png')
scene['jade_construction'] = report['construction']
(OUTPUT / 'model-check.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT / 'Manila_Jade_Print.blend'))
print('JADE_PRINTED_CARD', json.dumps(report))
