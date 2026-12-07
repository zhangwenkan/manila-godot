"""Build the cargo-box ornament inside the verified independent Blender MCP session."""
import json
import math
from pathlib import Path

import bpy
from mathutils import Vector


ROOT = Path('F:/马尼拉godot/manila-godot')
OUTPUT = ROOT / 'docs/previews/anchor-cargo-box-20261204'
ASSET = ROOT / 'demo/tropical_harbor_3d/assets/auction/ballot_box.glb'
scene = bpy.context.scene
for obj in list(scene.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
bpy.ops.import_scene.gltf(filepath=str(ROOT / '.godot/anchor-cargo-box-20261204/before/ballot_box.glb'))
root = bpy.data.objects['BallotBox']
assert sum(abs(root.matrix_world[r][c] - float(r == c)) for r in range(4) for c in range(4)) < .0001
for name in ['Display frame', 'Display enamel', 'Latch']:
    obj = bpy.data.objects.get(name)
    if obj:
        for child in list(obj.children_recursive):
            bpy.data.objects.remove(child, do_unlink=True)
        bpy.data.objects.remove(obj, do_unlink=True)


def pigment(name, color, roughness=.68, metallic=0):
    rgb = [int(color[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in rgb]
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*linear, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (*linear, 1)
    shader.inputs['Roughness'].default_value = roughness
    shader.inputs['Metallic'].default_value = metallic
    shader.inputs['Specular IOR Level'].default_value = .28
    return mat


cedar = pigment('Cargo box warm cedar', 'A56F45')
cut = pigment('Rounded honey wood edges', 'BB8654')
wood_dark = pigment('Wood joints and grain', '785036')
wood_light = pigment('Broad golden grain', 'C08D5C')
teal = pigment('Weathered sea green braces', '526B62')
board = pigment('Recessed blue green slate', '344F50', .82)
iron = pigment('Soft forged grey anchor', '9398A0', .48, .25)
iron_edge = pigment('Anchor dark bevel', '59606B', .54, .16)
iron_worn = pigment('Anchor worn edges', 'BBBDB9', .51, .18)
rope = pigment('Warm flax cord', 'D2B07A', .84)
rope_light = pigment('Pale rope strand', 'E1C28F', .84)
rope_dark = pigment('Rope strand groove', '9F7E52', .88)

# Replace the imported paint response on this box only.
for obj in root.children_recursive:
    if obj.type != 'MESH':
        continue
    for layer in list(obj.data.color_attributes):
        obj.data.color_attributes.remove(layer)
    name = obj.name
    mat = cedar
    if name.startswith(('Sloped lid', 'Slot end')):
        mat = cut
    elif name.startswith(('Painted corner', 'Plinth', 'Flap wood', 'Rear hinge')):
        mat = teal
    elif name.startswith(('Painted slot', 'Inner floor', 'Carved lid', 'Painted wood')):
        mat = wood_dark
    elif name.startswith('Wooden peg'):
        mat = iron_edge
    obj.data.materials.clear()
    obj.data.materials.append(mat)


def empty(name, location, parent=root):
    obj = bpy.data.objects.new(name, None)
    scene.collection.objects.link(obj)
    obj.parent = parent
    obj.location = location
    return obj


def finish(obj, name, mat, parent, bevel=0):
    obj.name = name
    obj.parent = parent
    obj.data.materials.append(mat)
    if bevel:
        modifier = obj.modifiers.new('Soft worn arris', 'BEVEL')
        modifier.width = bevel
        modifier.segments = 3
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=modifier.name)
        modifier = obj.modifiers.new('Weighted wood normals', 'WEIGHTED_NORMAL')
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    return obj


def block(name, position, size, mat, parent=root, bevel=.006):
    bpy.ops.mesh.primitive_cube_add(size=1)
    obj = bpy.context.object
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.location = position
    return finish(obj, name, mat, parent, bevel)


def cord(name, points, radius, mat, parent=root):
    curve = bpy.data.curves.new(name, 'CURVE')
    curve.dimensions = '3D'
    curve.resolution_u = 12
    curve.bevel_depth = radius
    curve.bevel_resolution = 2
    curve.use_fill_caps = True
    spline = curve.splines.new('POLY')
    spline.points.add(len(points) - 1)
    for point, co in zip(spline.points, points):
        point.co = (*co, 1)
    obj = bpy.data.objects.new(name, curve)
    scene.collection.objects.link(obj)
    obj.parent = parent
    curve.materials.append(mat)
    return obj


def twisted(name, points, radius, parent=root):
    path = [Vector(p) for p in points]
    lengths = [0]
    for a, b in zip(path, path[1:]):
        lengths.append(lengths[-1] + (b - a).length)
    count = max(12, math.ceil(lengths[-1] / .002))
    samples = []
    segment = 0
    for i in range(count + 1):
        distance = lengths[-1] * i / count
        while segment < len(path) - 2 and lengths[segment + 1] < distance:
            segment += 1
        direction = path[segment + 1] - path[segment]
        tangent = direction.normalized()
        normal = tangent.cross(Vector((0, 0, 1)))
        if normal.length < .1:
            normal = tangent.cross(Vector((0, 1, 0)))
        normal.normalize()
        binormal = tangent.cross(normal).normalized()
        point = path[segment].lerp(path[segment + 1], (distance - lengths[segment]) / direction.length)
        samples.append((point, normal, binormal, distance))
    cord(name + ' core', points, radius * .85, rope_dark, parent)
    for strand in range(3):
        strand_points = []
        for point, normal, binormal, distance in samples:
            phase = distance / (radius * 4.5) * math.tau + strand * math.tau / 3
            p = point + radius * .46 * (math.cos(phase) * normal + math.sin(phase) * binormal)
            strand_points.append(tuple(p))
        cord(name + ' strand ' + str(strand), strand_points, radius * .59,
             rope_light if strand == 0 else rope, parent)


surface = empty('DisplaySurface', (0, -.345, .32))
surface.rotation_euler.x = -.55
block('Recessed slate panel', (0, .016, 0), (.647, .024, .235), board, surface, .012)
frame = empty('TimberFrame', (0, 0, 0), surface)
for v in [-.128, .128]:
    block('Horizontal carved timber', (0, -.006, v), (.756, .065, .058), cedar, frame, .013)
    # Broad shaped growth lines, with raised edges visible in the scene light.
    for offset in [-.012, .008]:
        points = [(x, -.039, v + offset + .0025 * math.sin(x * 23 + v * 4))
                  for x in [i * .009 - .335 for i in range(75)]]
        cord('Long timber grain', points, .0015, wood_dark, frame)
        cord('Worn timber grain edge', [(x, y + .0002, z + .0034) for x, y, z in points],
             .001, wood_light, frame)
for u in [-.346, .346]:
    block('Vertical carved timber', (u, -.009, 0), (.066, .066, .228), cut, frame, .012)
    for shift in [-.013, .010]:
        points = [(u + shift + .0018 * math.sin(v * 43), -.043, v)
                  for v in [i * .008 - .103 for i in range(27)]]
        cord('End timber grain', points, .0013, wood_dark, frame)
    # Binding loops wrap around the timber instead of lying over the lettering.
    for shift in [-.012, .010]:
        points = [(u + shift + .006 * math.sin(t), -.006 - .046 * math.cos(t), .153 * math.sin(t))
                  for t in [i * math.tau / 100 for i in range(101)]]
        twisted('Timber rope binding', points, .005, frame)

# Small solid mounting wedges connect the tilted face to the box wall.
for x in [-.25, .25]:
    block('Display mounting block', (x, .075, 0), (.045, .09, .17), wood_dark, surface, .005)


def curve_outline(start, commands, steps=10):
    result = [start]
    for command in commands:
        if len(command) == 2:
            result.append(command)
        else:
            a, b, end = command
            origin = result[-1]
            for i in range(1, steps + 1):
                t = i / steps
                result.append(tuple((1-t)**3*origin[k] + 3*(1-t)**2*t*a[k]
                                    + 3*(1-t)*t*t*b[k] + t**3*end[k] for k in (0, 1)))
    return result


def iron_shape(name, outline, depth, mat, parent, front=0, bevel=.002):
    # Author the silhouette in XY, then stand it up with the front facing -Y.
    curve = bpy.data.curves.new(name, 'CURVE')
    curve.dimensions = '2D'
    curve.fill_mode = 'BOTH'
    curve.extrude = depth / 2
    curve.bevel_depth = bevel
    curve.bevel_resolution = 3
    spline = curve.splines.new('POLY')
    spline.points.add(len(outline)-1)
    for point, (x, down) in zip(spline.points, outline):
        point.co = (x * .00185, -down * .00185, 0, 1)
    spline.use_cyclic_u = True
    curve.materials.append(mat)
    obj = bpy.data.objects.new(name, curve)
    scene.collection.objects.link(obj)
    obj.parent = parent
    obj.location.y = -front
    obj.rotation_euler.x = math.pi / 2
    return obj


latch = empty('Latch', (0, -.46, .178))
block('Anchor hinge bracket', (0, .012, -.004), (.044, .045, .035), iron_edge, latch, .007)
bpy.ops.mesh.primitive_torus_add(major_radius=.016, minor_radius=.0048,
                               major_segments=48, minor_segments=10)
ring = bpy.context.object
ring.rotation_euler.x = math.pi / 2
ring.location = (0, -.018, 0)
finish(ring, 'Pierced anchor eye', iron, latch)
for face in ring.data.polygons:
    face.use_smooth = True
outline = curve_outline((-4, 9), [
    (-4, 55), ((-15, 54), (-24, 47), (-27, 38)), (-20, 39), (-31, 25), (-39, 42),
    (-32, 40), ((-27, 60), (-13, 69), (0, 74)),
    ((13, 69), (27, 60), (32, 40)), (39, 42), (31, 25), (20, 39), (27, 38),
    ((24, 47), (15, 54), (4, 55)), (4, 9)])
iron_shape('Anchor broad bevel', outline, .014, iron_edge, latch, .020, .0028)
iron_shape('Anchor grey face', outline, .004, iron, latch, .030, .0013)
cord('Anchor shaft worn edge', [(-.0035, -.034, -.024), (-.0035, -.034, -.097)], .0013, iron_worn, latch)
lower = curve_outline((-29, 45), [((-21, 59), (-8, 64), (-1, 67))])
cord('Anchor crown worn edge', [(x * .00185, -.034, -y * .00185) for x, y in lower], .0016, iron_worn, latch)
block('Anchor wooden stock', (0, -.038, -.036), (.102, .029, .023), cut, latch, .005)
for x in [-.040, .040]:
    block('Anchor stock iron band', (x, -.04, -.036), (.009, .032, .025), iron_edge, latch, .002)

# A net hangs across the right corner and continues down the side of the box.
net = empty('CornerFishingNet', (0, 0, 0))
rows, columns = 6, 5
nodes = {}
for row in range(rows + 1):
    t = row / rows
    for column in range(columns + 1):
        u = column / columns
        nodes[row, column] = (.326 + .11 * math.sin(u * math.pi / 2) + .015 * math.sin(t * math.pi),
                              -.292 + .39 * u - .092 * t * (1-u),
                              .478 - .31 * t - .045 * math.sin(u * math.pi) * math.sin(t * math.pi))
for row in range(rows):
    for column in range(columns):
        for a, b in [((row, column), (row+1, column+1)), ((row, column+1), (row+1, column))]:
            start, end = Vector(nodes[a]), Vector(nodes[b])
            middle = start.lerp(end, .5) + Vector((.001, -.001, -.003))
            cord('Net diamond cord', [tuple(start), tuple(middle), tuple(end)], .0022, rope, net)
for column in [0, columns]:
    twisted('Net edge rope', [nodes[row, column] for row in range(rows+1)], .0038, net)
twisted('Net scalloped hem', [nodes[rows, column] for column in range(columns+1)], .0042, net)
for row in range(1, rows):
    for column in range(1, columns):
        x, y, z = nodes[row, column]
        cord('Net tied knot', [(x-.003, y-.001, z+.003), (x+.003, y-.003, z-.003)], .0035, rope_light, net)
for u in [.0, .4, 1.0]:
    x = .326 + .11 * math.sin(u * math.pi / 2)
    y = -.292 + .39 * u
    twisted('Net top tie', [(x-.015, y+.014, .46), (x-.01, y, .49), (x+.002, y-.004, .481),
                            (x+.009, y, .448)], .004, net)

# The saved source keeps each timber, cord, and anchor part editable.
for obj in list(root.children_recursive):
    if obj.type == 'CURVE':
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.convert(target='MESH')
bpy.ops.object.select_all(action='DESELECT')
root.select_set(True)
for obj in root.children_recursive:
    obj.select_set(True)
bpy.context.view_layer.objects.active = root
bpy.ops.export_scene.gltf(filepath=str(ASSET), export_format='GLB', use_selection=True,
                         export_materials='EXPORT', export_yup=True)

# Inspection scene uses the same actual model and a simple tabletop.
block('Preview tabletop', (0, 0, -.025), (200, 200, .04), pigment('Preview wood', 'BA9A70'), None, 0)
scene.render.engine = 'CYCLES'
scene.cycles.samples = 48
scene.cycles.use_denoising = True
scene.world.color = (.25, .25, .25)
scene.view_settings.view_transform = 'AgX'
for location, energy, size in [((-2, -3, 4), 380, 3), ((2, 0, 3), 190, 2)]:
    bpy.ops.object.light_add(type='AREA', location=location)
    lamp = bpy.context.object
    lamp.data.energy = energy
    lamp.data.size = size
    lamp.rotation_euler = (Vector((0, 0, .2)) - lamp.location).to_track_quat('-Z', 'Y').to_euler()
bpy.ops.object.camera_add(location=(1.05, -1.85, 1.20))
camera = bpy.context.object
camera.rotation_euler = (Vector((0, -.035, .235)) - camera.location).to_track_quat('-Z', 'Y').to_euler()
camera.data.type = 'ORTHO'
camera.data.ortho_scale = 1.30
scene.camera = camera
scene.render.resolution_x = 1500
scene.render.resolution_y = 1150
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = str(OUTPUT / 'box-model.png')
scene.name = 'Anchor cargo box'
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT / 'Manila_Anchor_Cargo_Box.blend'))
bpy.ops.render.render(write_still=True)
print('ANCHOR_BOX_COMPLETE', json.dumps({'meshes': sum(obj.type == 'MESH' for obj in root.children_recursive),
      'asset': str(ASSET), 'display_position': list(surface.location), 'latch_position': list(latch.location)}))
