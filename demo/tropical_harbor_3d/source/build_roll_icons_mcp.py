"""Evaluate in the project's verified Blender MCP session to render the roll control art."""
import math
from pathlib import Path

import bpy
from mathutils import Quaternion, Vector


current = Path(bpy.data.filepath).resolve()
if current.name == "button-work.blend":
    project = current.parents[2] / "demo/tropical_harbor_3d"
else:
    assert current.name == "roll_icons.blend"
    project = current.parents[1]
source = project / "source/roll_icons.blend"
work = project.parents[1] / ".godot/dice-contacts-20261201"
assert current in {source, work / "button-work.blend"}
work.mkdir(parents=True, exist_ok=True)
scene = bpy.context.scene
for obj in list(scene.objects):
    bpy.data.objects.remove(obj, do_unlink=True)


def srgb_to_linear(v):
    return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4


def ink(name, colors, painted_faces=False):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    nodes.clear()
    links = material.node_tree.links
    normal = nodes.new("ShaderNodeNewGeometry").outputs["Normal"]
    if painted_faces:
        # Keep the model's rounded silhouette while letting the three ink
        # washes meet like illustrated planes, with a narrow softened seam.
        center = nodes.new("ShaderNodeVectorMath")
        center.operation = "MULTIPLY_ADD"
        center.inputs[1].default_value = (2, 2, 2)
        center.inputs[2].default_value = (-1, -1, -1)
        links.new(nodes.new("ShaderNodeTexCoord").outputs["Generated"], center.inputs[0])
        power = center.outputs["Vector"]
        for _ in range(6):
            square = nodes.new("ShaderNodeVectorMath")
            square.operation = "MULTIPLY"
            links.new(power, square.inputs[0])
            links.new(power, square.inputs[1])
            power = square.outputs["Vector"]
        signed = nodes.new("ShaderNodeVectorMath")
        signed.operation = "MULTIPLY"
        links.new(power, signed.inputs[0])
        links.new(center.outputs["Vector"], signed.inputs[1])
        unit = nodes.new("ShaderNodeVectorMath")
        unit.operation = "NORMALIZE"
        links.new(signed.outputs["Vector"], unit.inputs[0])
        transform = nodes.new("ShaderNodeVectorTransform")
        transform.vector_type = "NORMAL"
        transform.convert_from, transform.convert_to = "OBJECT", "WORLD"
        links.new(unit.outputs["Vector"], transform.inputs["Vector"])
        normal = transform.outputs["Vector"]
    light = nodes.new("ShaderNodeVectorMath")
    light.operation = "DOT_PRODUCT"
    light.inputs[1].default_value = Vector((-.46,-.27,.85)).normalized()
    links.new(normal, light.inputs[0])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "EASE"
    points = ramp.color_ramp.elements
    points.remove(points[1])
    for i, (level, hex_color) in enumerate(zip((0, .48, .86, 1), colors)):
        point = points[0] if i == 0 else points.new(level)
        point.position = level
        rgb = [srgb_to_linear(int(hex_color[k:k+2], 16) / 255) for k in (0,2,4)]
        point.color = (*rgb, 1)
    material.diffuse_color = points[1].color
    links.new(light.outputs["Value"], ramp.inputs["Fac"])
    emission = nodes.new("ShaderNodeEmission")
    links.new(ramp.outputs["Color"], emission.inputs["Color"])
    output = nodes.new("ShaderNodeOutputMaterial")
    links.new(emission.outputs[0], output.inputs["Surface"])
    return material


# Each material has three principal face values and a narrow bevel highlight.
swatches = [
    ("jade", ("338964","58ad80","8bd8a7","9ce4b4")),
    ("silk", ("3674aa","4b9ac9","72cee0","89d9e7")),
    ("ginseng", ("bf8c38","e6b64c","ffdf7c","ffe99b")),
    ("nutmeg", ("965e41","bf8056","dfa97a","edbb94")),
]
glazes = [ink(cargo, colors, painted_faces=True) for cargo, colors in swatches]
pip = ink("Flat ivory ink", ("e4dfd3","f3eee2","fff9ec","fffaf0"))
bpy.ops.mesh.primitive_cube_add(size=1)
die = bpy.context.object
die.name = "Rounded pip die"
die.data.materials.append(glazes[0])
die.data.materials.append(pip)
bevel = die.modifiers.new("Rolled corners", "BEVEL")
bevel.width, bevel.segments = .115, 8
bpy.ops.object.modifier_apply(modifier=bevel.name)
for polygon in die.data.polygons:
    polygon.use_smooth = True
weighted = die.modifiers.new("Flat cheeks", "WEIGHTED_NORMAL")
weighted.weight = 85
bpy.ops.object.modifier_apply(modifier=weighted.name)

corners = [(-1,-1),(1,-1),(-1,1),(1,1)]
spots = [ [(0,0)], [(-1,-1),(1,1)], [(-1,-1),(0,0),(1,1)], corners,
          corners+[(0,0)], corners+[(-1,0),(1,0)] ]
normals = [(0,0,1),(1,0,0),(0,-1,0),(0,1,0),(-1,0,0),(0,0,-1)]
# The spots are flush painted marks. Their ellipses have the same perspective
# as the cheeks, with no cavity, raised rim or individual cast shadow.
vertices, faces = [], []
for face, direction in enumerate(normals):
    n = Vector(direction)
    up = Vector((0,1,0)) if n.z else Vector((0,0,1))
    right = up.cross(n)
    for spot, (x, y) in enumerate(spots[face]):
        center = .5002*n + .218*(right*x + up*y)
        base = len(vertices)
        for k in range(40):
            a = math.tau*k/40
            radius = .085*(1 + .027*math.sin(3*a+spot) + .014*math.cos(5*a+face))
            vertices.append(center + radius*(right*math.cos(a) + up*math.sin(a)))
        faces.append(tuple(range(base,base+40)))
mesh = bpy.data.meshes.new("Printed face marks")
mesh.from_pydata(vertices, [], faces)
mesh.materials.append(pip)
marks = bpy.data.objects.new("Ivory spots", mesh)
bpy.context.collection.objects.link(marks)
bpy.ops.object.select_all(action="DESELECT")
marks.select_set(True)
die.select_set(True)
bpy.context.view_layer.objects.active = die
bpy.ops.object.join()

camera_axis = Vector((0,-1,.72)).normalized()
horizontal = Vector((1,0,0))
vertical = camera_axis.cross(horizontal)
pitch = 1.83
bpy.ops.object.camera_add(location=camera_axis*14)
camera = bpy.context.object
camera.rotation_euler = (-camera_axis).to_track_quat("-Z","Y").to_euler()
camera.data.type, camera.data.ortho_scale = "ORTHO", pitch*4
scene.camera = camera
for row, glaze in enumerate(glazes):
    for col, (face, yaw, cant) in enumerate([(3,-35,13),(1,32,-12),(4,43,2)]):
        item = die if (row,col)==(0,0) else die.copy()
        if item != die:
            bpy.context.collection.objects.link(item)
        item.name = "%s - %s" % (swatches[row][0],["port","starboard","fore"][col])
        item.location = horizontal*(col-1)*pitch + vertical*(1.5-row)*pitch
        item.rotation_mode = "QUATERNION"
        item.rotation_quaternion = (Quaternion(camera_axis, math.radians(cant))
            @ Quaternion((0,0,1), math.radians(yaw))
            @ Vector(normals[face-1]).rotation_difference(Vector((0,0,1))))
        if col == 2:
            item.scale.x = -1
        item.material_slots[0].link = "OBJECT"
        item.material_slots[0].material = glaze

scene.render.engine = "CYCLES"
scene.cycles.device, scene.cycles.samples = "CPU", 12
scene.cycles.use_denoising = False
scene.render.film_transparent = True
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
scene.render.resolution_x, scene.render.resolution_y = 3*320,4*320
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.filepath = str(work / "roll-icon-render.png")
scene.render.threads_mode, scene.render.threads = "FIXED", 6
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(source))
bpy.ops.render.render(write_still=True)
print("ROLL_ICON_ATLAS", scene.render.filepath)
