"""Run through execute_blender_code in the verified sailcloth Blender session."""
import math
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

source = Path(bpy.data.filepath)
assert source.name == "sailcloth_tray.blend"
project = source.parents[1]
tray = bpy.data.objects.get("SailclothTray")
assert tray and tray.type == "MESH" and tray.matrix_world == tray.matrix_world.Identity(4)
original = tray.data
vertices = [tuple(v.co) for v in original.vertices]
faces, materials, smoothing = [], [], []
positions = {tuple(round(c, 6) for c in v): i for i, v in enumerate(vertices)}
refined = 0
for polygon in original.polygons:
    if len(polygon.vertices) < 100:
        faces.append(tuple(polygon.vertices))
        materials.append(polygon.material_index)
        smoothing.append(polygon.use_smooth)
        continue
    boundary = [Vector(vertices[i]) for i in polygon.vertices]
    elevation = sum(v.z for v in boundary) / len(boundary)
    if max(abs(v.z-elevation) for v in boundary) > .00001:
        raise RuntimeError("Unexpected nonplanar throwing field")
    outline = [Vector((v.x,v.y)) for v in boundary]
    count = len(outline)
    edges = [(i, (i+1)%count) for i in range(count)]
    min_x, max_x = min(v.x for v in boundary), max(v.x for v in boundary)
    min_y, max_y = min(v.y for v in boundary), max(v.y for v in boundary)
    # A regular interior supports smooth local indentation and normal changes.
    for iy in range(math.ceil(min_y/.09), math.floor(max_y/.09)+1):
        for ix in range(math.ceil(min_x/.09), math.floor(max_x/.09)+1):
            outline.append(Vector((ix*.09,iy*.09)))
    points, _, triangles, *_ = delaunay_2d_cdt(outline, edges, [list(range(count))], 1, 1e-6)
    mapped = []
    for p in points:
        position = (round(p.x,6),round(p.y,6),round(elevation,6))
        if position not in positions:
            positions[position] = len(vertices)
            vertices.append(position)
        mapped.append(positions[position])
    for tri in triangles:
        a,b,c = [points[j] for j in tri]
        ccw = (b-a).cross(c-a) > 0
        order = tri if ccw == (polygon.normal.z > 0) else tri[::-1]
        faces.append(tuple(mapped[j] for j in order))
        materials.append(polygon.material_index)
        smoothing.append(True)
    refined += 1
assert refined == 2, refined
mesh = bpy.data.meshes.new("Continuous woven throwing field")
mesh.from_pydata(vertices, [], faces)
for material in original.materials:
    mesh.materials.append(material)
for polygon, material, smooth in zip(mesh.polygons, materials, smoothing):
    polygon.material_index = material
    polygon.use_smooth = smooth
mesh.update()
tray.data = mesh
bpy.ops.object.select_all(action="DESELECT")
tray.select_set(True)
bpy.context.view_layer.objects.active = tray
output = project / "assets/voyage_dice/sailcloth_tray.glb"
bpy.ops.export_scene.gltf(filepath=str(output), export_format="GLB", use_selection=True, export_animations=False)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(source))
print("REFINED_CLOTH", refined, len(mesh.vertices), len(mesh.polygons), output.stat().st_size)
