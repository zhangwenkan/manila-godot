"""Create the four cargo markers inside the verified independent Blender MCP session."""
import json
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector


ROOT = Path('F:/马尼拉godot/manila-godot')
OUTPUT = ROOT / 'docs/previews/cargo-selectors-20261205'
ASSET = ROOT / 'demo/tropical_harbor_3d/assets/auction/cargo_selectors.glb'
NAMES = ['Jade', 'Silk', 'Ginseng', 'Nutmeg']


def linear(value):
    return value / 12.92 if value <= .04045 else ((value + .055) / 1.055) ** 2.4


def material(name, rgb, roughness=.64):
    result = bpy.data.materials.new(name)
    result.use_nodes = True
    color = tuple(linear(value / 255) for value in rgb) + (1,)
    result.diffuse_color = color
    shader = next(node for node in result.node_tree.nodes if node.type == 'BSDF_PRINCIPLED')
    shader.inputs['Base Color'].default_value = color
    shader.inputs['Roughness'].default_value = roughness
    shader.inputs['Specular IOR Level'].default_value = .28
    return result


def perimeter(half, radius):
    points = []
    for x, y, start in [(1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)]:
        center = Vector((x * (half - radius), y * (half - radius)))
        for step in range(7):
            angle = math.radians(start + step * 15)
            points.append((center.x + radius * math.cos(angle), center.y + radius * math.sin(angle)))
    return points


def rounded_solid(name, rings, surfaces, parent):
    vertices = []
    for half, radius, height in rings:
        vertices.extend((x, y, height) for x, y in perimeter(half, radius))
    count = len(vertices) // len(rings)
    faces = [tuple(reversed(range(count)))]
    for ring in range(len(rings) - 1):
        for index in range(count):
            following = (index + 1) % count
            faces.append((ring * count + index, ring * count + following,
                          (ring + 1) * count + following, (ring + 1) * count + index))
    faces.append(tuple((len(rings) - 1) * count + index for index in range(count)))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    for surface in surfaces:
        mesh.materials.append(surface)
    for polygon in mesh.polygons:
        polygon.material_index = min(len(surfaces) - 1, 1 if polygon.index == len(mesh.polygons) - 1 else 0)
    uv = mesh.uv_layers.new(name='UVMap')
    half = rings[-1][0]
    for polygon in mesh.polygons:
        for index in polygon.loop_indices:
            coordinate = mesh.vertices[mesh.loops[index].vertex_index].co
            uv.data[index].uv = (.5 + coordinate.x / (2 * half), .5 + coordinate.y / (2 * half))
    return obj


scene = bpy.context.scene
for obj in list(scene.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
scene.name = 'Cargo selection markers'
wood = material('Warm maple side grain', (142, 102, 65), .67)
wood_top = material('Maple rounded bevel', (180, 139, 92), .64)
ink_colors = [(57, 99, 76), (65, 97, 125), (139, 99, 47), (137, 77, 58)]
groups = []
topology = {}
for index, name in enumerate(NAMES):
    group = bpy.data.objects.new(name, None)
    scene.collection.objects.link(group)
    group.location.x = (index - 1.5) * .36
    group['cargo'] = name.lower()
    groups.append(group)
    rounded_solid(name + ' wood body', [(.143, .030, 0), (.150, .037, .006),
                  (.150, .037, .032), (.143, .030, .043)], [wood, wood_top], group)
    trim = material(name + ' painted inset edge', ink_colors[index], .62)
    rounded_solid(name + ' inset', [(.137, .027, .040), (.137, .027, .0445),
                  (.134, .024, .047)], [trim], group)
    face = material(name + ' printed cargo', (255, 255, 255), .66)
    shader = next(node for node in face.node_tree.nodes if node.type == 'BSDF_PRINCIPLED')
    texture = face.node_tree.nodes.new('ShaderNodeTexImage')
    texture.image = bpy.data.images.load(str(OUTPUT / (name.lower() + '-marker.png')), check_existing=True)
    texture.image.pack()
    face.node_tree.links.new(texture.outputs['Color'], shader.inputs['Base Color'])
    rounded_solid(name + ' printed face', [(.132, .023, .044), (.132, .023, .0472)], [trim, face], group)
    for child in group.children:
        mesh = bmesh.new()
        mesh.from_mesh(child.data)
        bad = sum(not edge.is_manifold for edge in mesh.edges)
        topology[child.name] = {'vertices': len(mesh.verts), 'non_manifold_edges': bad}
        mesh.free()
        assert bad == 0, child.name

# Export only these models, with each cargo root at the same runtime origin.
positions = [group.location.copy() for group in groups]
bpy.ops.object.select_all(action='DESELECT')
for group in groups:
    group.location = (0, 0, 0)
    group.select_set(True)
    for child in group.children:
        child.select_set(True)
bpy.context.view_layer.objects.active = groups[0]
bpy.ops.export_scene.gltf(filepath=str(ASSET), export_format='GLB', use_selection=True,
                         use_active_scene=True, export_yup=True, export_materials='EXPORT',
                         export_cameras=False, export_lights=False, export_animations=False)
for group, position in zip(groups, positions):
    group.location = position

camera_data = bpy.data.cameras.new('Marker detail camera')
camera = bpy.data.objects.new('Marker detail camera', camera_data)
scene.collection.objects.link(camera)
camera.location = (.55, -.95, 1.35)
camera.rotation_euler = (Vector((0, 0, .02)) - camera.location).to_track_quat('-Z', 'Y').to_euler()
camera_data.type = 'ORTHO'
camera_data.ortho_scale = 1.52
scene.camera = camera
light_data = bpy.data.lights.new('Large softbox', 'AREA')
light = bpy.data.objects.new('Large softbox', light_data)
scene.collection.objects.link(light)
light.location = (-1, -1, 2)
light.rotation_euler = (Vector((0, 0, 0)) - light.location).to_track_quat('-Z', 'Y').to_euler()
light_data.energy = 100
light_data.shape = 'DISK'
light_data.size = 2
scene.world.color = (.30, .30, .30)
scene.render.resolution_x = 1300
scene.render.resolution_y = 650
scene.render.resolution_percentage = 100
try:
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 24
except TypeError:
    pass
scene.render.image_settings.file_format = 'PNG'
scene.render.film_transparent = True
scene.render.filepath = str(OUTPUT / 'blender-markers.png')
report = {'dimensions': [.30, .30, .0472], 'parts': topology,
          'construction': 'Rounded maple blocks, colored inset and flat printed cargo illustration',
          'groups': NAMES, 'asset': str(ASSET)}
(OUTPUT / 'model-check.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT / 'Manila_Cargo_Selectors.blend'))
bpy.ops.render.render(write_still=True)
print('CARGO_MARKERS_BUILT', json.dumps(report))
