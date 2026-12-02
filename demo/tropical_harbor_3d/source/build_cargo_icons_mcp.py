"""Create original cargo UI sculptures through the dedicated Blender MCP session."""
import math
import os
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

ROOT = Path('F:/马尼拉godot/manila-godot')
SOURCE = ROOT / 'demo/tropical_harbor_3d/source/cargo_icons.blend'
OUTPUT = Path(os.environ['TEMP']) / 'manila-cargo-icons-20261201'
OUTPUT.mkdir(parents=True, exist_ok=True)
assert not bpy.data.filepath or Path(bpy.data.filepath).resolve() == SOURCE.resolve()
assert bpy.types.blendermcp_server.port == 9879

for item in list(bpy.data.objects):
    bpy.data.objects.remove(item, do_unlink=True)
for item in list(bpy.data.collections):
    bpy.data.collections.remove(item)
for item in list(bpy.data.materials):
    bpy.data.materials.remove(item)

scene = bpy.context.scene
scene.render.resolution_x = 512
scene.render.resolution_y = 512
scene.render.resolution_percentage = 100
scene.render.film_transparent = True
scene.render.image_settings.file_format = next(i.identifier for i in scene.render.image_settings.bl_rna.properties['file_format'].enum_items if i.identifier == 'PNG')
scene.render.image_settings.color_mode = next(i.identifier for i in scene.render.image_settings.bl_rna.properties['color_mode'].enum_items if i.identifier == 'RGBA')
scene.view_settings.view_transform = 'Standard'
scene.view_settings.exposure = -.22
scene.world.use_nodes = True
next(n for n in scene.world.node_tree.nodes if n.type == 'BACKGROUND').inputs['Color'].default_value = (.48, .55, .64, 1)
next(n for n in scene.world.node_tree.nodes if n.type == 'BACKGROUND').inputs['Strength'].default_value = .45
scene.render.image_settings.compression = 35

def material(name, color, roughness=.48, metallic=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    node = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    node.inputs['Base Color'].default_value = (*color, 1)
    node.inputs['Roughness'].default_value = roughness
    node.inputs['Metallic'].default_value = metallic
    return mat

JADE = material('Jade soft emerald', (.08, .47, .25), .26)
JADE_LIGHT = material('Jade milky inlay', (.42, .79, .50), .32)
BLUE = material('Silk cornflower blue', (.08, .33, .69), .35)
BLUE_EDGE = material('Silk luminous selvage', (.31, .65, .94), .38)
BLUE_SHADOW = material('Silk inner fold', (.035, .13, .34), .6)
ROOT_MAT = material('Ginseng honey root', (.76, .45, .13), .65)
ROOT_LIGHT = material('Ginseng pale root tip', (.92, .66, .25), .6)
ROOT_LINE = material('Ginseng fine creases', (.36, .18, .045), .75)
LEAF = material('Ginseng green leaf', (.18, .43, .07), .64)
LEAF_LIGHT = material('Ginseng leaf vein', (.45, .65, .13), .67)
SHELL = material('Nutmeg cinnamon shell', (.35, .14, .045), .7)
SHELL_LIGHT = material('Nutmeg raised grain', (.51, .25, .08), .72)
SHELL_DARK = material('Nutmeg crease', (.15, .055, .02), .78)
CUT = material('Nutmeg ivory cut', (.84, .60, .31), .7)
CUT_LINE = material('Nutmeg marbled brown', (.36, .14, .055), .72)

collections = {}
current = None

def collect(obj, name, mat=None):
    obj.name = name
    for old in list(obj.users_collection):
        old.objects.unlink(obj)
    current.objects.link(obj)
    if mat:
        obj.data.materials.append(mat)
    if obj.type == 'MESH':
        for face in obj.data.polygons:
            face.use_smooth = True
    return obj

def sphere(name, position, scale, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, location=position)
    obj = collect(bpy.context.object, name, mat)
    obj.scale = scale
    return obj

def line(name, points, radius, mat, radii=None):
    data = bpy.data.curves.new(name, 'CURVE')
    data.dimensions = '3D'
    data.resolution_u = 10
    data.bevel_depth = radius
    data.bevel_resolution = 3
    spline = data.splines.new('BEZIER')
    spline.bezier_points.add(len(points) - 1)
    for index, (point, location) in enumerate(zip(spline.bezier_points, points)):
        point.co = location
        point.handle_left_type = 'AUTO'
        point.handle_right_type = 'AUTO'
        point.radius = radii[index] if radii else 1
    obj = bpy.data.objects.new(name, data)
    current.objects.link(obj)
    data.materials.append(mat)
    return obj

def mesh(name, vertices, faces, mat):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    return collect(bpy.data.objects.new(name, data), name, mat)

def new_cargo(name):
    global current
    current = bpy.data.collections.new(name)
    scene.collection.children.link(current)
    collections[name] = current

new_cargo('jade')
bpy.ops.mesh.primitive_torus_add(major_segments=64, minor_segments=20, major_radius=.61, minor_radius=.19, location=(0, 0, .35))
jade_ring = collect(bpy.context.object, 'Solid jade bi ring', JADE)
jade_ring.rotation_euler = (.32, -.24, -.15)
jade_ring.scale.z = .62
sphere('Small jade bead', (.48, -.48, .19), (.20, .20, .18), JADE)

new_cargo('silk')
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=.38, depth=1.12, location=(-.15, .08, .47), rotation=(math.pi / 2, 0, 0))
roll = collect(bpy.context.object, 'Blue silk roll', BLUE)
bevel = roll.modifiers.new('Soft fabric roll edges', 'BEVEL')
bevel.width = .045
bevel.segments = 3
roll.modifiers.new('Roll corner normals', 'WEIGHTED_NORMAL')
for y in (-.495, .65):
    sphere('Rolled cloth end', (-.15, y, .47), (.35, .018, .35), BLUE_SHADOW)
    spiral = []
    for i in range(70):
        t = i / 69
        angle = t * math.tau * 2.05
        r = .035 + .292 * t
        spiral.append((-.15 + r * math.cos(angle), y - .023, .47 + r * math.sin(angle)))
    line('Visible blue spiral', spiral, .027, BLUE_EDGE)
vertices, faces = [], []
for row in range(17):
    y = -.48 + row / 16 * 1.16
    for column in range(13):
        t = column / 12
        x = -.10 + t * .94
        z = .13 + .035 * math.sin(row / 16 * math.tau + t) + .07 * t * t
        vertices.append((x, y, z))
for row in range(16):
    for column in range(12):
        a = row * 13 + column
        faces.append((a, a + 1, a + 14, a + 13))
cloth = mesh('Unfurled flowing silk', vertices, faces, BLUE)
solid = cloth.modifiers.new('Silk folded thickness', 'SOLIDIFY')
solid.thickness = .028
edge = cloth.modifiers.new('Soft hem', 'BEVEL')
edge.width = .015
edge.segments = 2
for y in (-.49, .68):
    line('Silk bright woven edge', [(-.03, y, .14), (.30, y, .13), (.60, y, .16), (.84, y, .21)], .016, BLUE_EDGE)

new_cargo('ginseng')
body = sphere('Knobbly ginseng root', (0, 0, .52), (.25, .22, .47), ROOT_MAT)
body.rotation_euler[1] = -.19
sphere('Root shoulder', (-.10, .015, .86), (.18, .17, .20), ROOT_LIGHT)
line('Long left root', [(-.08, -.02, .29), (-.34, -.05, -.01), (-.53, -.04, -.33), (-.70, -.07, -.42)], .145, ROOT_MAT, [1, .8, .36, .035])
line('Long right root', [(.09, .01, .27), (.31, -.01, -.02), (.32, -.01, -.38), (.47, -.03, -.51)], .135, ROOT_LIGHT, [1, .7, .3, .025])
line('Left branch', [(-.17, -.02, .64), (-.43, -.02, .57), (-.59, -.04, .34), (-.77, -.09, .26)], .08, ROOT_MAT, [1, .9, .5, .02])
line('Right branch', [(.19, .01, .65), (.43, -.02, .48), (.57, -.06, .20), (.74, -.08, .19)], .075, ROOT_LIGHT, [1, .8, .45, .02])
line('Root tendril', [(-.40, -.04, -.13), (-.62, -.11, -.22), (-.71, -.16, -.31)], .023, ROOT_LIGHT, [1, .6, .03])
# Unite the branched root so its shoulders and limbs have continuous surfaces.
bpy.ops.object.select_all(action='DESELECT')
for root_part in list(current.objects):
    root_part.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.object.convert(target='MESH')
bpy.ops.object.join()
root_sculpt = bpy.context.object
root_sculpt.name = 'Continuous ginseng root sculpt'
root_sculpt.data.materials.clear()
root_sculpt.data.materials.append(ROOT_MAT)
remesh = root_sculpt.modifiers.new('Merge organic root branches', 'REMESH')
remesh.mode = 'VOXEL'
remesh.voxel_size = .018
remesh.use_smooth_shade = True
bpy.ops.object.modifier_apply(modifier=remesh.name)
# Keep the joined root surface and discard tiny isolated remeshing fragments.
bm = bmesh.new()
bm.from_mesh(root_sculpt.data)
unseen = set(bm.verts)
components = []
while unseen:
    first = unseen.pop()
    group, stack = [first], [first]
    while stack:
        vertex = stack.pop()
        for edge in vertex.link_edges:
            neighbor = edge.other_vert(vertex)
            if neighbor in unseen:
                unseen.remove(neighbor)
                group.append(neighbor)
                stack.append(neighbor)
    components.append(group)
fragments = [vertex for group in components if len(group) < 1000 for vertex in group]
bmesh.ops.delete(bm, geom=fragments, context='VERTS')
bm.to_mesh(root_sculpt.data)
bm.free()
smooth = root_sculpt.modifiers.new('Soft root transitions', 'SMOOTH')
smooth.factor = .8
smooth.iterations = 5
bpy.ops.object.modifier_apply(modifier=smooth.name)
line('Root stem', [(-.10, .03, .94), (-.11, .035, 1.09), (-.02, .03, 1.25)], .04, LEAF)
for index, (x, z, tilt) in enumerate([(-.30, 1.22, -.55), (.13, 1.33, .50)]):
    leaf = sphere('Ginseng leaf %d' % index, (x, .035, z), (.23, .045, .12), LEAF)
    leaf.rotation_euler[1] = tilt
    line('Leaf raised vein %d' % index, [(x-.14, -.01, z-.04), (x, -.015, z), (x+.14, -.01, z+.04)], .01, LEAF_LIGHT)
for index, z in enumerate((.39, .57, .72)):
    line('Ginseng belly crease %d' % index, [(-.13, -.17, z+.035), (0, -.219, z), (.13, -.16, z+.025)], .011, ROOT_LINE, [.15, 1, .15])

new_cargo('nutmeg')
whole = sphere('Whole nutmeg', (-.31, .12, .42), (.39, .33, .49), SHELL)
whole.rotation_euler[1] = -.28
for index in range(7):
    angle = math.pi * .08 + index / 7 * math.tau
    pts = []
    for j in range(9):
        theta = .15 + j / 8 * (math.pi - .3)
        x = -.31 + .395 * math.sin(theta) * math.cos(angle)
        y = .12 + .335 * math.sin(theta) * math.sin(angle)
        z = .42 + .49 * math.cos(theta)
        pts.append((x, y, z))
    line('Nutmeg lengthwise grain %d' % index, pts, .012, SHELL_LIGHT, [.15,.8,1,.7,1,.8,.7,.6,.15])
# A separate sliced nut has a real rounded shell and a face directed toward the camera.
cut_center = Vector((.36, -.24, .30))
normal = Vector((.26, -.83, .49)).normalized()
axis_u = Vector((1, 0, 0)).cross(normal).normalized()
axis_v = normal.cross(axis_u).normalized()
shell_vertices, shell_faces = [], []
for row in range(13):
    angle = row / 12 * math.pi / 2
    for column in range(64):
        around = column / 64 * math.tau
        point = (cut_center + normal * (.267 - .25 * math.sin(angle))
                 + axis_u * (.37 * math.cos(angle) * math.cos(around))
                 + axis_v * (.40 * math.cos(angle) * math.sin(around)))
        shell_vertices.append(tuple(point))
for row in range(12):
    for column in range(64):
        a = row * 64 + column
        b = row * 64 + (column + 1) % 64
        shell_faces.append((a,b,b+64,a+64))
mesh('Rounded cut nutmeg shell', shell_vertices, shell_faces, SHELL)
vertices = [tuple(cut_center + normal * .27)]
for i in range(64):
    angle = i / 64 * math.tau
    vertices.append(tuple(cut_center + normal * .27 + axis_u * math.cos(angle) * .35 + axis_v * math.sin(angle) * .38))
disk = mesh('Nutmeg cut surface', vertices, [(0, i + 1, (i + 1) % 64 + 1) for i in range(64)], CUT)
outline = [vertices[i + 1] for i in range(64)] + [vertices[1]]
line('Brown shell rim', outline, .025, SHELL_DARK)
for index in range(9):
    angle = index / 9 * math.tau
    pts = []
    for j in range(7):
        t = j / 6
        r = .05 + t * .27
        theta = angle + .37 * math.sin(t * 4.5 + index)
        pts.append(tuple(cut_center + normal * .286 + axis_u * (r * math.cos(theta)) + axis_v * (r * 1.08 * math.sin(theta))))
    line('Nutmeg marbling %d' % index, pts, .013, CUT_LINE, [.2,.7,.9,1,.8,.6,.1])

current = bpy.data.collections.new('Icon studio')
scene.collection.children.link(current)
bpy.ops.object.camera_add(location=(3.6, -6.0, 4.0))
camera = collect(bpy.context.object, 'Cargo icon camera')
camera.rotation_euler = (Vector((0, 0, .35)) - camera.location).to_track_quat('-Z', 'Y').to_euler()
camera.data.type = 'ORTHO'
camera.data.ortho_scale = 2.45
scene.camera = camera
for name, position, power, size in [('Large soft key',(-3,-4,7),650,5),('Cool fill',(4,-2,3),220,4),('Warm top rim',(1,4,6),480,3)]:
    bpy.ops.object.light_add(type='AREA', location=position)
    light = collect(bpy.context.object, name)
    light.data.energy = power
    light.data.shape = 'DISK'
    light.data.size = size
    light.rotation_euler = (Vector((0,0,.4))-light.location).to_track_quat('-Z','Y').to_euler()

for name, collection in collections.items():
    collection.hide_render = name != 'jade'
    collection.hide_viewport = name != 'jade'
scene['cargo_icon_order'] = 'jade,silk,ginseng,nutmeg'
scene['cargo_icon_original_models'] = True
scene['cargo_icon_output'] = str(OUTPUT)
scene.render.filepath = str(OUTPUT / 'jade.png')
bpy.context.preferences.filepaths.save_version = 0
for datablocks in (bpy.data.meshes, bpy.data.curves, bpy.data.materials):
    for datablock in list(datablocks):
        if datablock.users == 0:
            datablocks.remove(datablock)
bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE), compress=True)
print({'source':str(SOURCE),'objects':len(bpy.data.objects),'render_output':str(OUTPUT)})

def render_icons():
    for name in ('jade', 'silk', 'ginseng', 'nutmeg'):
        for other in ('jade', 'silk', 'ginseng', 'nutmeg'):
            bpy.data.collections[other].hide_render = other != name
            bpy.data.collections[other].hide_viewport = other != name
        scene.camera.data.ortho_scale = 2.65 if name == 'ginseng' else 2.55
        scene.render.filepath = str(OUTPUT / (name + '.png'))
        bpy.ops.render.render(write_still=True)
