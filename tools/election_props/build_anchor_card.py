"""Build the complete card ornament as geometry through Blender MCP."""
import json
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

ROOT = Path(r'F:/马尼拉godot/manila-godot')
OUTPUT = ROOT / 'docs/previews/anchor-card-geometry-20261204'
ASSETS = ROOT / 'demo/tropical_harbor_3d/assets/auction'
WIDTH, LENGTH = .23, .326
CANVAS_W, CANVAS_H = 853, 1242
scene = bpy.data.scenes['Cargo cards']
bpy.context.window.scene = scene
for obj in list(scene.objects):
    if obj.type not in {'CAMERA', 'LIGHT'} and obj.name != 'Display surface':
        bpy.data.objects.remove(obj, do_unlink=True)


def pigment(name, color, roughness=.67):
    rgb = [int(color[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in rgb]
    mat = bpy.data.materials.new('Card pigment - ' + name)
    mat.use_nodes = True
    mat.diffuse_color = (*linear, 1)
    shader = next(node for node in mat.node_tree.nodes if node.type == 'BSDF_PRINCIPLED')
    shader.inputs['Base Color'].default_value = (*linear, 1)
    shader.inputs['Roughness'].default_value = roughness
    shader.inputs['Metallic'].default_value = 0
    shader.inputs['Specular IOR Level'].default_value = .24
    return mat


cream = pigment('warm ivory', 'F6E4C2')
edge = pigment('paper edge', 'D9C49D', .8)
ink = pigment('brown contour', '86502C')
gold = pigment('warm yellow frame', 'E9B746')
gold_light = pigment('yellow bevel', 'F9D77A')
navy = pigment('anchor outline', '192A4B')
blue = pigment('anchor face', '3E5579')
blue_light = pigment('anchor bevel', '607798')
wave_dark = pigment('wave outlines', '28748E')
wave_back = pigment('back wave', '82CDC6')
wave_middle = pigment('middle wave', '54AABB')
wave_front = pigment('front wave', '3D91AC')
foam = pigment('foam', 'E4F8E3')


def curve_path(start, commands, steps=12):
    result = [start]
    for command in commands:
        if len(command) == 2:
            result.append(command)
            continue
        a, b, end = command
        origin = result[-1]
        for step in range(1, steps + 1):
            t = step / steps
            result.append(tuple((1-t)**3*origin[i] + 3*(1-t)**2*t*a[i]
                                + 3*(1-t)*t*t*b[i] + t**3*end[i] for i in (0, 1)))
    return result


def rounded_rect(left, top, right, bottom, radius):
    result = []
    for cx, cy, angle in [(right-radius, bottom-radius, 0), (left+radius, bottom-radius, 90),
                          (left+radius, top+radius, 180), (right-radius, top+radius, 270)]:
        for step in range(13):
            theta = math.radians(angle + step * 90 / 12)
            result.append((cx + radius * math.cos(theta), cy + radius * math.sin(theta)))
    return result


def circle(cx, cy, radius, steps=72):
    return [(cx + radius*math.cos(i*math.tau/steps), cy + radius*math.sin(i*math.tau/steps))
            for i in range(steps)]


def signed_area(points):
    return sum(a[0]*b[1] - b[0]*a[1] for a, b in zip(points, points[1:]+points[:1])) / 2


def coordinates(point):
    return ((point[0] / CANVAS_W - .5) * WIDTH,
            (.5 - point[1] / CANVAS_H) * LENGTH)


def solid(name, outline, bottom, top, material, holes=(), bevel=.00006, parent=None):
    curve = bpy.data.curves.new(name, 'CURVE')
    curve.dimensions = '2D'
    curve.fill_mode = 'BOTH'
    curve.extrude = (top - bottom) / 2 - bevel
    assert curve.extrude >= 0, name
    curve.bevel_depth = bevel
    curve.bevel_resolution = 1
    for index, points in enumerate([outline, *holes]):
        points = list(points)
        if (signed_area(points) > 0) == (index == 0):
            points.reverse()
        spline = curve.splines.new('POLY')
        spline.points.add(len(points) - 1)
        for destination, point in zip(spline.points, points):
            destination.co = (*coordinates(point), 0, 1)
        spline.use_cyclic_u = True
    source = bpy.data.objects.new(name, curve)
    scene.collection.objects.link(source)
    source.location.z = (top + bottom) / 2
    mesh = bpy.data.meshes.new_from_object(source.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    obj = bpy.data.objects.new(name + ' mesh', mesh)
    scene.collection.objects.link(obj)
    obj.location = source.location
    bpy.data.objects.remove(source, do_unlink=True)
    obj.name = name
    bpy.data.curves.remove(curve)
    mesh.materials.append(material)
    for polygon in mesh.polygons:
        polygon.use_smooth = False
    if parent:
        obj.parent = parent
    return obj


def ribbon(name, points, width, z, material, parent, closed=False, taper=False):
    points = list(points)
    if closed and (Vector(points[0])-Vector(points[-1])).length < 1e-6:
        points.pop()
    left, right = [], []
    for i, point in enumerate(points):
        previous = points[(i-1) % len(points)] if closed or i else point
        following = points[(i+1) % len(points)] if closed or i < len(points)-1 else point
        tangent = Vector((following[0]-previous[0], following[1]-previous[1])).normalized()
        radius = width / 2
        if taper:
            radius *= .12 + .88 * math.sin(math.pi*i/(len(points)-1)) ** .5
        normal = Vector((-tangent.y, tangent.x)) * radius
        left.append((point[0]+normal.x, point[1]+normal.y))
        right.append((point[0]-normal.x, point[1]-normal.y))
    if closed:
        outer, inner = sorted([left, right], key=lambda p: abs(signed_area(p)), reverse=True)
        return solid(name, outer, z, z+.00014, material, [inner], .000025, parent)
    return solid(name, left+right[::-1], z, z+.00014, material, bevel=.000025, parent=parent)


def group(name):
    obj = bpy.data.objects.new(name, None)
    scene.collection.objects.link(obj)
    return obj


body = solid('CardBody', rounded_rect(0, 0, 853, 1242, 67), -.0027, .0027, edge, bevel=.00022)
front = solid('CardFace', rounded_rect(3, 3, 850, 1239, 64), .00272, .00282, cream, bevel=.00002)
while front.data.uv_layers:
    front.data.uv_layers.remove(front.data.uv_layers[0])
uv = front.data.uv_layers.new(name='Card UV')
uv.active_render = True
for polygon in front.data.polygons:
    for loop_index in polygon.loop_indices:
        vertex = front.data.vertices[front.data.loops[loop_index].vertex_index].co
        uv.data[loop_index].uv = (vertex.x/WIDTH+.5, vertex.y/LENGTH+.5)
back_top = group('CardBackTop')
solid('Ivory recessed panel', rounded_rect(4, 4, 849, 1238, 63), .00273, .00294, cream,
      bevel=.000035, parent=back_top)

# The inner contour includes connected corner shoulders and the small scallops.
corner = curve_path((276, 89), [((250, 110), (220, 116), (198, 108)),
                              ((192, 105), (189, 106), (188, 113)),
                              ((173, 160), (136, 195), (94, 211))])
opening = corner[:]
opening += [(x, CANVAS_H-y) for x, y in reversed(corner)]
opening += [(CANVAS_W-x, CANVAS_H-y) for x, y in corner]
opening += [(CANVAS_W-x, y) for x, y in reversed(corner)]
solid('Continuous brown frame', rounded_rect(3, 3, 850, 1239, 65), .00282, .00385,
      ink, [opening], .00010, back_top)
gold_opening = [(426.5+(x-426.5)*1.018, 621+(y-621)*1.013) for x,y in opening]
solid('Gold frame and corner shoulders', rounded_rect(12, 12, 841, 1230, 57),
      .00360, .00448, gold, [gold_opening], .00013, back_top)
ribbon('Outer golden rim', rounded_rect(21, 21, 832, 1221, 51), 4, .00446,
       gold_light, back_top, closed=True)
ribbon('Inner rounded frame groove', rounded_rect(54, 51, 799, 1191, 49), 7, .00448,
       ink, back_top, closed=True)
ribbon('Shoulder light edge', [(426.5+(x-426.5)*1.035, 621+(y-621)*1.025) for x,y in opening],
       3.2, .00447, gold_light, back_top, closed=True)

# Flat extruded scrolls taper into the broad corner shoulders.
scroll = curve_path((107, 114), [((109, 103), (123, 105), (124, 117)),
    ((125, 133), (103, 142), (94, 127)), ((76, 97), (103, 78), (126, 85)),
    ((153, 93), (162, 123), (145, 149)), ((132, 168), (111, 177), (92, 184))])
for sx, sy, label in [(1,1,'upper left'),(-1,1,'upper right'),(1,-1,'lower left'),(-1,-1,'lower right')]:
    points = [(x if sx > 0 else CANVAS_W-x, y if sy > 0 else CANVAS_H-y) for x,y in scroll]
    ribbon('Scroll '+label, points, 6, .00449, ink, back_top, taper=True)
    crescent = curve_path((194, 82), [(262,84), ((245,101),(216,104),(194,94))])
    points = [(x if sx > 0 else CANVAS_W-x, y if sy > 0 else CANVAS_H-y) for x,y in crescent]
    solid('Scallop edge '+label, points, .0036, .00458, ink, bevel=.00004, parent=back_top)
    crescent_face = curve_path((202,86), [(251,87), ((237,96),(219,98),(202,92))])
    points = [(x if sx > 0 else CANVAS_W-x, y if sy > 0 else CANVAS_H-y) for x,y in crescent_face]
    solid('Scallop face '+label, points, .00456, .00474, gold_light, bevel=.000025, parent=back_top)

# A closed anchor silhouette with a true hole and a beveled face.
cx, cy, radius = 426.5, 402, 59
theta0 = math.acos(-24/radius)
theta1 = math.tau + math.acos(24/radius)
anchor = [(cx+radius*math.cos(theta0+(theta1-theta0)*i/76),
           cy+radius*math.sin(theta0+(theta1-theta0)*i/76)) for i in range(77)]
right = curve_path(anchor[-1], [(449,479), ((473,480),(512,477),(531,481)),
    ((540,483),(541,497),(538,514)), ((536,524),(504,523),(451,523)), (454,719),
    ((488,731),(535,702),(554,671)), (543,665), ((539,662),(544,656),(550,652)),
    (603,615), ((609,611),(615,613),(617,622)), ((622,644),(624,678),(619,699)),
    ((617,708),(611,705),(600,695)), ((572,753),(511,781),(450,806)), (426.5,822)])
anchor += right[1:]
anchor += [(CANVAS_W-x, y) for x,y in reversed(right[:-1])]
anchor_hole = circle(cx, cy, 22)
anchor_obj = solid('Anchor body with through hole', anchor, 0, .006, blue,
                   [anchor_hole], .002, back_top)
anchor_obj.data.materials.append(navy)
anchor_obj.data.materials.append(blue_light)
for polygon in anchor_obj.data.polygons:
    if polygon.normal.z < .1:
        polygon.material_index = 1
    elif polygon.normal.z < .95:
        polygon.material_index = 2
for vertex in anchor_obj.data.vertices:
    vertex.co.z *= .00197/.006
anchor_obj.location.z = (.00294+.00491)/2
anchor_obj.data.update()
ribbon('Anchor outline', anchor, 4.0, .00315, navy, back_top, closed=True)
ribbon('Anchor eye outline', anchor_hole, 3.5, .00465, navy, back_top, closed=True)

# The waves extend underneath the frame, which covers their ends.
crest = curve_path((88,894), [((142,872),(181,817),(236,844)),
    ((294,874),(365,925),(450,903)), ((505,896),(555,843),(585,846)),
    ((627,866),(657,887),(700,870)), ((724,859),(745,862),(765,863))])
solid('Back wave volume', crest+[(765,1162),(88,1162)], .00296, .00335,
      wave_back, bevel=.00006, parent=back_top)
ribbon('Back wave crest', crest, 7, .00334, wave_dark, back_top)
middle = curve_path((88,941), [((155,932),(188,886),(241,885)),
    ((306,887),(362,953),(442,934)), ((513,914),(550,878),(586,896)),
    ((650,922),(700,929),(765,904))])
solid('Middle wave volume', middle+[(765,1162),(88,1162)], .00317, .00364,
      wave_middle, bevel=.00005, parent=back_top)
foreground = curve_path((88,1043), [((159,1059),(224,960),(280,987)),
    ((331,1010),(385,1043),(438,1022)), ((487,1011),(514,980),(548,999)),
    ((614,1047),(684,1036),(765,1005))])
solid('Front wave volume', foreground+[(765,1162),(88,1162)], .00345, .00395,
      wave_front, bevel=.00006, parent=back_top)
ribbon('Front wave crest', foreground, 7, .00394, wave_dark, back_top)
foam_lines = [
    ((148,873), [((154,868),(161,866),(168,865))], 5),
    ((191,858), [((201,854),(215,856),(227,862))], 6),
    ((238,870), [((250,874),(263,882),(277,888))], 5),
    ((538,880), [((555,866),(571,860),(584,865))], 7),
    ((596,879), [((604,881),(611,885),(618,889))], 5),
    ((274,990), [((300,987),(321,1006),(337,1011))], 5),
    ((363,1018), [((392,1030),(418,1028),(439,1020))], 4),
    ((525,1020), [((538,1012),(552,1018),(566,1024))], 6),
]
for index, (start, commands, width) in enumerate(foam_lines):
    ribbon('Foam stroke %02d'%index, curve_path(start, commands), width,
           .00341 if index < 5 else .00405, foam, back_top, taper=True)

# Keep editable pieces separate, but merge the runtime copies into shared geometry.
parts = list(back_top.children)
mesh_counts = {}
for obj in [body, front, *parts]:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-8)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bad = sum(not edge.is_manifold for edge in bm.edges)
    bm.to_mesh(obj.data)
    bm.free()
    assert bad == 0, f'{obj.name} has {bad} open or non-manifold edges'
    mesh_counts[obj.name] = {'vertices':len(obj.data.vertices), 'non_manifold_edges':bad}
    for mat in obj.data.materials:
        assert all(node.type != 'TEX_IMAGE' for node in mat.node_tree.nodes), obj.name

export_scene = bpy.data.scenes.new('Runtime export')
bpy.context.window.scene = export_scene
export_body = body.copy()
export_body.name = 'ExportBody'
export_scene.collection.objects.link(export_body)
export_front = front.copy()
export_front.name = 'ExportFace'
export_scene.collection.objects.link(export_front)
export_parts = []
for source in parts:
    obj = source.copy()
    obj.data = source.data.copy()
    obj.parent = None
    export_scene.collection.objects.link(obj)
    export_parts.append(obj)
for obj in export_parts:
    obj.select_set(True)
bpy.context.view_layer.objects.active = export_parts[0]
bpy.ops.object.join()
merged = bpy.context.object
merged.name = 'BackDesign'
top_export = bpy.data.objects.new('ExportTop', None)
bottom_export = bpy.data.objects.new('ExportBottom', None)
export_scene.collection.objects.link(top_export)
export_scene.collection.objects.link(bottom_export)
merged.parent = top_export
under = merged.copy()
under.name = 'BackDesign underside'
export_scene.collection.objects.link(under)
under.parent = bottom_export
bottom_export.rotation_euler.x = math.pi
original_names = [(body, body.name),(front,front.name),(back_top,back_top.name)]
body.name = 'Editable CardBody'
front.name = 'Editable CardFace'
back_top.name = 'Editable CardBackTop'
export_body.name = 'CardBody'
export_front.name = 'CardFace'
top_export.name = 'CardBackTop'
bottom_export.name = 'CardBack'
bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.gltf(filepath=str(ASSETS/'cargo_card.glb'), export_format='GLB',
                         use_selection=True, export_materials='EXPORT', export_yup=True)
report = {'construction':'Individually modeled frame, scrolls, anchor, waves and foam',
          'back_image_texture_nodes':0, 'editable_back_parts':len(parts),
          'runtime_back_vertices':len(merged.data.vertices), 'part_topology':mesh_counts}
(OUTPUT/'model-check.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
for obj in list(export_scene.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
bpy.data.scenes.remove(export_scene)
bpy.context.window.scene = scene
for obj,name in original_names:
    obj.name = name

back_bottom = group('CardBack')
for source in parts:
    duplicate = source.copy()
    scene.collection.objects.link(duplicate)
    duplicate.parent = back_bottom
back_bottom.rotation_euler.x = math.pi
front_material = bpy.data.materials.get('Anchor card cargo front')
if front_material:
    front.data.materials[0] = front_material

front.hide_render = True
front.hide_set(True)
ground = bpy.data.objects.get('Display surface')
ground.location.z = -.0053
scene.camera.location = (.30,-.43,.54)
scene.camera.rotation_euler = (Vector((0,0,0))-scene.camera.location).to_track_quat('-Z','Y').to_euler()
scene.camera.data.type = 'ORTHO'
scene.camera.data.ortho_scale = .43
scene.render.resolution_x = 1200
scene.render.resolution_y = 1400
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = str(OUTPUT/'modeled-card.png')
scene.view_settings.view_transform = 'Standard'
scene.view_settings.look = 'None'
scene.view_settings.exposure = -1
scene['back_construction'] = report['construction']
bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)
print('GEOMETRY_CARD',json.dumps(report))
