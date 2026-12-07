"""Build the reference quantity ruler in the independent GUI Blender MCP session.

Blender X goes across the ruler, +Y goes away from the player and +Z is up.
All source parts remain editable. Four GLBs expose the rail, slider, one
scalable fill cell, and the independent Number0..18 / Detent templates.
"""

import json
import math
from pathlib import Path
import runpy

import bmesh
import bpy
import numpy as np
from mathutils import Vector


PROJECT = Path('F:/马尼拉godot/manila-godot')
ASSETS = PROJECT / 'demo/tropical_harbor_3d/assets/auction'
OUTPUT = PROJECT / 'docs/previews/quantity-ruler-20261205'
SCENE_NAME = 'Reference quantity ruler'


def build_quantity_ruler(save_source=True):
    previous_scene = bpy.context.window.scene
    replace_names = {SCENE_NAME, 'Quantity ruler inspection'}
    if previous_scene.name in replace_names:
        previous_scene = next((item for item in bpy.data.scenes if item.name not in replace_names), None)
        if previous_scene is None:
            previous_scene = bpy.data.scenes.new('Quantity ruler workspace')
        bpy.context.window.scene = previous_scene
    for old_scene in [item for item in bpy.data.scenes if item.name in replace_names]:
        for obj in list(old_scene.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.scenes.remove(old_scene)
    generated_prefixes = ('Warm wooden ruler', 'Long flowing wood grain', 'Rounded brass sliding pin',
                          'Cell', 'Short dark tick', 'Number', 'Temporary recessed channel', 'CountRail')
    for collection in (bpy.data.meshes, bpy.data.curves):
        for data in list(collection):
            if data.users == 0 and data.name.startswith(generated_prefixes):
                collection.remove(data)
    for collection in (bpy.data.materials, bpy.data.images):
        for data in list(collection):
            if data.users == 0 and data.name.startswith('Count'):
                collection.remove(data)
    scene = bpy.data.scenes.new(SCENE_NAME)
    bpy.context.window.scene = scene

    def empty(name, parent=None):
        obj = bpy.data.objects.new(name, None)
        scene.collection.objects.link(obj)
        obj.parent = parent
        return obj

    def material(name, color, roughness=.65, metallic=0):
        rgb = [int(color[index:index + 2], 16) / 255 for index in (0, 2, 4)]
        linear = [value / 12.92 if value <= .04045 else ((value + .055) / 1.055) ** 2.4
                  for value in rgb]
        result = bpy.data.materials.new(name)
        result.diffuse_color = (*linear, 1)
        result.use_nodes = True
        shader = next(node for node in result.node_tree.nodes if node.type == 'BSDF_PRINCIPLED')
        shader.inputs['Base Color'].default_value = (*linear, 1)
        shader.inputs['Roughness'].default_value = roughness
        shader.inputs['Metallic'].default_value = metallic
        shader.inputs['Specular IOR Level'].default_value = .30
        return result

    wood = material('CountRailChestnut', '7D4E32', .78)
    edge = material('CountRailDarkEdge', '503123', .85)
    bevel_wood = material('CountRailGoldenBevel', '805435', .83)
    slot_material = material('CountRailRecess', '59372B', .76)
    fresh_wood = material('CountRailExposedWood', 'A87A50', .88)
    gold = material('CountCellGold', 'EABC67', .43)
    cream = material('CountNumeralCream', 'FFF0C9', .53)
    brown = material('CountNumeralOutline', '563A28', .71)

    def mesh_object(name, vertices, faces, materials, parent=None, face_materials=None):
        mesh = bpy.data.meshes.new(name + ' mesh')
        mesh.from_pydata(vertices, [], faces)
        mesh.update()
        for mat in materials:
            mesh.materials.append(mat)
        if face_materials:
            for polygon, index in zip(mesh.polygons, face_materials):
                polygon.material_index = index
        obj = bpy.data.objects.new(name, mesh)
        scene.collection.objects.link(obj)
        obj.parent = parent
        return obj

    def shaped_outline(points):
        result = []
        for index, (x, y, fraction) in enumerate(points):
            point = Vector((x, y))
            if fraction == 0:
                result.append(tuple(point))
                continue
            incoming = point.lerp(Vector(points[index - 1][:2]), fraction)
            outgoing = point.lerp(Vector(points[(index + 1) % len(points)][:2]), fraction)
            for sample in range(5):
                t = sample / 4
                result.append(tuple(incoming * (1 - t) ** 2 + point * 2 * t * (1 - t) + outgoing * t ** 2))
        return result

    def prism(name, outline, bottom, top, mat, parent=None):
        count = len(outline)
        vertices = [(x, y, z) for z in (bottom, top) for x, y in outline]
        faces = [tuple(reversed(range(count))), tuple(range(count, count * 2))]
        for index in range(count):
            following = (index + 1) % count
            faces.append((index, following, count + following, count + index))
        return mesh_object(name, vertices, faces, [mat], parent)

    def rectangle(width, depth, radius, center=(0, 0), samples=8):
        result = []
        for cx, cy, start in ((width / 2 - radius, depth / 2 - radius, 0),
                              (-width / 2 + radius, depth / 2 - radius, 90),
                              (-width / 2 + radius, -depth / 2 + radius, 180),
                              (width / 2 - radius, -depth / 2 + radius, 270)):
            for sample in range(samples):
                angle = math.radians(start + sample * 90 / (samples - 1))
                result.append((center[0] + cx + radius * math.cos(angle),
                               center[1] + cy + radius * math.sin(angle)))
        return result

    def bevel(obj, width, segments=3):
        modifier = obj.modifiers.new('Small physical edge roundover', 'BEVEL')
        modifier.width = width
        modifier.segments = segments
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=modifier.name)

    rail = empty('CountRail')
    rail['reference'] = 'Card_gacha_draw_interface_design_7a8a5206_2K.jpg'
    rail['godot_dimensions'] = [1.82, .028, .26]
    rail['count_x_min'] = -.81
    rail['count_x_max'] = .81
    rail['groove_godot_z'] = -.035
    rail['groove_floor_y'] = .020

    # Broad outside corners are worn, while the reference splits and chips
    # retain angular broken ends. The long grain edges wander by a few mm.
    pixel_outline = [
        (1347, 318, .2), (1480, 320, .13), (1609, 319, .1), (1770, 322, .13),
        (1921, 319, .10), (2100, 320, .14), (2297, 318.5, .13), (2462, 318, .2),
        (2483, 325, .25), (2491, 341, .25), (2490, 352, .1), (2485, 360, 0),
        (2474, 364, 0), (2484, 368, 0), (2490, 379, .1), (2488, 403, .08),
        (2489, 431, 0), (2477, 436, 0), (2490, 439, 0), (2489, 456, .15),
        (2477, 469, .22), (2457, 475, .2), (2293, 473, .10), (2150, 475, .1),
        (2140, 471, 0), (2128, 474, 0), (1930, 473, .12), (1758, 475, .1),
        (1580, 473.5, .11), (1420, 475, 0), (1417, 464, 0), (1409, 475, 0),
        (1345, 476, .18), (1328, 464, .22), (1325, 443, .10), (1325, 427, 0),
        (1338, 423, 0), (1326, 419, 0), (1325, 386, .07), (1325, 378, .05),
        (1335, 369, 0), (1349, 367, 0), (1330, 364, 0), (1323, 352, .14),
        (1325, 336, .20), (1333, 324, .22),
    ]
    outline = shaped_outline([((x - 1907) / 1168 * 1.82, (397 - y) / 158 * .26, rounding)
                              for x, y, rounding in reversed(pixel_outline)])
    count = len(outline)
    # A narrow planed shoulder gives the wood a firm edge. Wider worn facets
    # occur beside the reference breaks, instead of encircling it evenly.
    profiles = [(0, .003, .012), (.002, 0, 0), (.024, 0, 0),
                (.027, .0015, .010), (.028, .0042, .027)]
    wear_positions = [-.91, -.77, -.57, -.28, .02, .36, .58, .78, .91]
    front_wear = [.85, 1.35, .56, .80, .60, 1.25, .63, .96, .80]
    rear_wear = [.75, .82, 1.10, .55, .76, .64, .95, .66, .84]
    vertices = []
    for row, (height, inset_x, inset_y) in enumerate(profiles):
        for x, y in outline:
            wear = float(np.interp(x, wear_positions, front_wear if y < 0 else rear_wear))
            # Broken end slits have narrow crisp shoulders, unlike exposed corners.
            split = abs(x) > .865 and -.055 < y < .075
            local_wear = .35 if split else wear
            local_height = height
            if row in (2, 3):
                local_height += .0005 * (wear - .8)
            vertices.append((x * (1 - inset_x * local_wear),
                             y * (1 - inset_y * local_wear), local_height))
    faces = [tuple(reversed(range(count)))]
    colors = [1]
    for row in range(len(profiles) - 1):
        for index in range(count):
            following = (index + 1) % count
            faces.append((row * count + index, row * count + following,
                          (row + 1) * count + following, (row + 1) * count + index))
            colors.append(1 if row < 2 else 2)
    faces.append(tuple(range((len(profiles) - 1) * count, len(profiles) * count)))
    colors.append(0)
    body = mesh_object('Warm wooden ruler body', vertices, faces,
                       [wood, edge, bevel_wood, slot_material, fresh_wood], rail, colors)

    # Cut a genuine .008-deep recess through the upper face. Rounded cutter
    # corners give the visible dark channel the same softened reference ends.
    cutter = prism('Temporary recessed channel cutter', rectangle(1.676, .076, .012, (0, .035)),
                   .020, .10, slot_material)
    bpy.context.view_layer.objects.active = body
    boolean = body.modifiers.new('True recessed quantity track', 'BOOLEAN')
    boolean.operation = 'DIFFERENCE'
    boolean.solver = 'EXACT'
    boolean.object = cutter
    bpy.ops.object.modifier_apply(modifier=boolean.name)
    bpy.data.objects.remove(cutter, do_unlink=True)
    for face in body.data.polygons:
        center = face.center
        if abs(center.x) < .85 and -.0051 < center.y < .0751 and .019 < center.z < .0279:
            face.material_index = 3
    body['recess_depth'] = .008
    body['top_height'] = .028

    damage = []

    def carve(name, points, depths, material_index):
        area = sum(points[index][0] * points[(index + 1) % len(points)][1]
                   - points[(index + 1) % len(points)][0] * points[index][1]
                   for index in range(len(points)))
        if area < 0:
            points = list(reversed(points))
            depths = list(reversed(depths))
        vertex_count = len(points)
        cutter_vertices = [(x, y, depth) for (x, y), depth in zip(points, depths)]
        cutter_vertices += [(x, y, .09) for x, y in points]
        cutter_faces = [tuple(reversed(range(vertex_count))), tuple(range(vertex_count, vertex_count * 2))]
        for index in range(vertex_count):
            following = (index + 1) % vertex_count
            cutter_faces.append((index, following, vertex_count + following, vertex_count + index))
        cutter = mesh_object(name + ' cutter', cutter_vertices, cutter_faces, [fresh_wood])
        bpy.context.view_layer.objects.active = body
        modifier = body.modifiers.new(name, 'BOOLEAN')
        modifier.operation = 'DIFFERENCE'
        modifier.solver = 'EXACT'
        modifier.object = cutter
        bpy.ops.object.modifier_apply(modifier=modifier.name)
        bpy.data.objects.remove(cutter, do_unlink=True)
        low_x, high_x = min(point[0] for point in points), max(point[0] for point in points)
        low_y, high_y = min(point[1] for point in points), max(point[1] for point in points)
        for face in body.data.polygons:
            center = face.center
            if low_x - .0001 < center.x < high_x + .0001 and low_y - .0001 < center.y < high_y + .0001:
                if min(depths) - .0001 < center.z < .0278:
                    face.material_index = material_index
        damage.append({'name': name, 'outline': points, 'bottom_heights': depths})

    # Small sloping lost flakes expose lighter interior wood at the existing
    # reference breaks. They are genuine missing volume, without raised trim.
    carve('Left lower split exposed facet', [(-.787, -.139), (-.741, -.139), (-.764, -.109)],
          [.0202, .0220, .0272], 4)
    carve('Right split exposed facet', [(.878, .052), (.922, .044), (.915, .069)],
          [.0264, .0211, .0241], 4)
    carve('Left split exposed facet', [(-.925, .044), (-.866, .050), (-.910, .062)],
          [.0224, .0272, .0246], 4)
    carve('Small lower edge chip', [(.344, -.136), (.389, -.136), (.363, -.119)],
          [.0228, .0224, .0272], 4)
    # A few tapered grain cracks, cut into the face and following its X grain.
    carve('Upper short grain fissure', [(-.625, .102), (-.497, .099), (-.376, .102),
                                       (-.498, .104)], [.0274] * 4, 3)
    carve('Lower irregular grain fissure', [(.493, -.107), (.631, -.110), (.781, -.106),
                                           (.637, -.112)], [.0275] * 4, 3)
    carve('Small grain split near right end', [(.716, -.031), (.794, -.034), (.853, -.032),
                                              (.797, -.036)], [.0274] * 4, 3)

    # Use the same reference's uninterrupted upper timber face. Its complete
    # flowing brush bands preserve the horizontal grain and variable widths.
    # Its soft growth bands also guide the shallow surface normals below.
    OUTPUT.mkdir(parents=True, exist_ok=True)
    reference_path = Path('C:/Users/derwyn king/Downloads/Card_gacha_draw_interface_design_7a8a5206_2K.jpg')
    reference = bpy.data.images.load(str(reference_path), check_existing=True)
    reference.pack()
    source_width, source_height = reference.size
    reference_pixels = np.empty(source_width * source_height * 4, dtype=np.float32)
    reference.pixels.foreach_get(reference_pixels)
    reference_pixels = reference_pixels.reshape((source_height, source_width, 4))[::-1, :, :3]
    texture_width, texture_height = 2048, 512
    source_x = np.linspace(490, 2294, texture_width)
    left_x = np.floor(source_x).astype(int)
    right_x = np.minimum(left_x + 1, source_width - 1)
    blend_x = (source_x - left_x).astype(np.float32)[:, None]
    wood_pixels = np.empty((texture_height, texture_width, 3), dtype=np.float32)
    for row, image_y in enumerate(np.linspace(215, 172, texture_height)):
        lower = int(math.floor(image_y))
        upper = min(lower + 1, source_height - 1)
        vertical_blend = image_y - lower
        stripe = reference_pixels[lower] * (1 - vertical_blend) + reference_pixels[upper] * vertical_blend
        wood_pixels[row] = stripe[left_x] * (1 - blend_x) + stripe[right_x] * blend_x
    target = np.array([0x7D, 0x4E, 0x32], dtype=np.float32) / 255
    median = np.median(wood_pixels, axis=(0, 1))
    wood_pixels *= target / np.maximum(median, .001)
    wood_pixels = target + (wood_pixels - target) * 1.8

    def soften_field(values, x_radius, y_radius):
        result = values
        for axis, radius in ((1, x_radius), (0, y_radius)):
            padding = [(0, 0), (0, 0)]
            padding[axis] = (radius, radius)
            padded = np.pad(result, padding, mode='edge')
            totals = np.cumsum(padded, axis=axis, dtype=np.float64)
            first_shape = list(totals.shape)
            first_shape[axis] = 1
            totals = np.concatenate((np.zeros(first_shape), totals), axis=axis)
            upper = [slice(None), slice(None)]
            lower = [slice(None), slice(None)]
            upper[axis] = slice(2 * radius + 1, None)
            lower[axis] = slice(None, -(2 * radius + 1))
            result = (totals[tuple(upper)] - totals[tuple(lower)]) / (2 * radius + 1)
        return result.astype(np.float32)

    timber_shade = soften_field(np.mean(wood_pixels / target, axis=2), 8, 5)
    shade_range = max(float(np.percentile(timber_shade, 95) - np.percentile(timber_shade, 5)), .1)
    # Preserve the painted band's gradual internal slope. Clipping this
    # signal makes broad bands flat and leaves only their borders reactive.
    timber_relief = np.tanh((timber_shade - np.median(timber_shade)) / shade_range) * .0032
    grain_pores = np.zeros((texture_height, texture_width), dtype=np.float32)

    # Trace the ruler's own long painted growth bands onto the same albedo.
    # Their source coordinates retain the slight rises, broad lower stripe,
    # varied widths and broken ends visible around the reference numerals.
    # These are paint variations on the wood surface, without raised geometry.
    ruler_x = np.linspace(1323, 2491, texture_width)
    ruler_y = np.linspace(476, 318, texture_height)[:, None]

    def paint_reference_band(points, pigment, opacity):
        xs = np.array([point[0] for point in points])
        ys = np.array([point[1] for point in points])
        widths = np.array([point[2] for point in points])
        center = soften_field(np.interp(ruler_x, xs, ys)[None, :], 24, 0)
        width = soften_field(np.interp(ruler_x, xs, widths)[None, :], 24, 0)
        distance = np.abs(ruler_y - center) / np.maximum(width / 2, .1)
        coverage = np.clip((1.25 - distance) / .70, 0, 1)
        coverage = coverage * coverage * (3 - 2 * coverage)
        taper = np.clip((ruler_x - xs[0]) / 23, 0, 1)
        taper *= np.clip((xs[-1] - ruler_x) / 28, 0, 1)
        coverage *= taper[None, :]
        alpha = (coverage * opacity)[:, :, None]
        rgb = np.array([int(pigment[index:index + 2], 16) for index in (0, 2, 4)], dtype=np.float32) / 255
        wood_pixels[:] = wood_pixels * (1 - alpha) + rgb * alpha
        broad_profile = np.exp(-((ruler_y - center) / (width * .85 + 1.4)) ** 2)
        broad_taper = np.clip((ruler_x - xs[0]) / 70, 0, 1)
        broad_taper *= np.clip((xs[-1] - ruler_x) / 90, 0, 1)
        return coverage, float(np.mean(rgb / target)), broad_profile * broad_taper[None, :]

    reference_bands = [
        ([(1330, 331, 3.4), (1500, 332, 5.0), (1690, 333, 4.4), (1890, 331, 3.2),
          (2090, 330, 5.8), (2300, 331, 4.5), (2488, 333, 3.1)], '51331F', .62),
        ([(1350, 324, 2.5), (1580, 325, 3.2), (1800, 326, 3.8), (2020, 324, 2.8),
          (2250, 325, 3.3), (2457, 325, 2.2)], 'A17149', .42),
        ([(1325, 424, 4.8), (1450, 427, 5.8), (1610, 432, 4.5), (1770, 436, 6.4),
          (1910, 437, 5.1), (2070, 433, 4.2), (2250, 430, 5.9), (2485, 432, 4.0)], '53321E', .70),
        ([(1370, 443, 2.4), (1530, 445, 4.7), (1660, 447, 5.2), (1800, 446, 3.6),
          (1910, 444, 1.7)], 'A16E42', .42),
        ([(1980, 443, 1.7), (2130, 441, 3.6), (2300, 443, 4.2), (2460, 444, 1.6)], 'A16E42', .40),
        ([(1333, 455, 3.8), (1450, 457, 5.7), (1620, 460, 6.9), (1830, 461, 4.7),
          (2050, 458, 5.8), (2260, 457, 4.9), (2472, 459, 3.1)], '624027', .66),
        ([(1440, 466, 2.9), (1650, 468, 4.6), (1850, 467, 4.0), (2040, 465, 3.2),
          (2210, 465, 2.3), (2448, 466, 3.1)], 'A8794D', .48),
    ]
    for points, pigment, opacity in reference_bands:
        coverage, relative_shade, broad_profile = paint_reference_band(points, pigment, opacity)
        timber_relief += broad_profile * (-.0022 if relative_shade < 1 else .00088)
        grain_pores = np.maximum(grain_pores, coverage * max(1 - relative_shade, 0))

    # Sparse split and raised fibres follow selected reference bands. The
    # broad grain carries the surface response, with finer interrupted lines.
    fibre_specs = [(0, -1.5, 1430, 1730, .50, -.00010), (0, 1.7, 2020, 2370, .42, -.00007),
                   (2, -2.2, 1380, 1625, .55, -.00013), (2, 2.1, 1810, 2190, .48, -.00009),
                   (3, 1.0, 1450, 1780, .44, .00006), (4, -.9, 2070, 2380, .40, .00008),
                   (5, -2.0, 1540, 1930, .52, -.00011), (6, 1.2, 2000, 2330, .46, .00007)]
    fibre_mask = np.zeros_like(timber_relief)
    for band_index, offset, start_x, end_x, width, depth in fibre_specs:
        points = reference_bands[band_index][0]
        center = np.interp(ruler_x, [point[0] for point in points],
                           [point[1] for point in points])[None, :] + offset
        fibre = np.exp(-((ruler_y - center) / width) ** 2)
        taper = np.clip((ruler_x - start_x) / 70, 0, 1)
        taper *= np.clip((end_x - ruler_x) / 90, 0, 1)
        fibre *= taper[None, :]
        fibre_mask = np.maximum(fibre_mask, fibre)
        timber_relief += fibre * depth
    wood_pixels *= 1 - fibre_mask[:, :, None] * .025
    wood_pixels = np.clip(wood_pixels, .005, .95)

    texture_files = []

    def packed_texture(name, pixels, non_color=False):
        image = bpy.data.images.new(name, width=texture_width, height=texture_height, alpha=False)
        image.colorspace_settings.name = 'Non-Color' if non_color else 'sRGB'
        rgba = np.ones((texture_height, texture_width, 4), dtype=np.float32)
        rgba[:, :, :3] = pixels
        image.pixels.foreach_set(rgba.ravel())
        image.filepath_raw = str(OUTPUT / (name + '.png'))
        image.file_format = 'PNG'
        image.save()
        image.pack()
        texture_files.append(image.filepath_raw)
        return image

    face_texture = packed_texture('CountRailReferenceWood', wood_pixels)
    side_texture = packed_texture('CountRailReferenceWoodSide', wood_pixels * .72)
    surface_x = np.linspace(-.91, .91, texture_width)[None, :]
    surface_y = np.linspace(-.13, .13, texture_height)[:, None]
    edge_distance = np.minimum(.91 - np.abs(surface_x), .13 - np.abs(surface_y))
    edge_contact = np.exp(-(edge_distance / .012) ** 2)
    track_contact = np.exp(-((surface_y - .080) / .012) ** 2)
    track_contact += np.exp(-((surface_y + .010) / .012) ** 2)
    track_contact = track_contact * np.clip((.86 - np.abs(surface_x)) / .06, 0, 1)
    roughness_field = np.clip(.79 + .09 * grain_pores + .035 * fibre_mask
                              - .065 * edge_contact - .055 * track_contact, .68, .88)
    roughness_pixels = np.repeat(roughness_field[:, :, None], 3, axis=2)
    roughness_texture = packed_texture('CountRailReferenceRoughness', roughness_pixels, True)

    # OpenGL tangent-space normal images export as glTF normalTexture and
    # retain their lighting response in Godot. Heights are never displaced.
    relief_y, relief_x = np.gradient(timber_relief, .26 / (texture_height - 1),
                                     1.82 / (texture_width - 1))
    slope = np.sqrt(relief_x ** 2 + relief_y ** 2)
    # Limit only steep local peaks. Scaling by the image's single steepest
    # pixel previously suppressed almost every broad growth band.
    normal_scale = .48 * np.tanh(slope / .48) / np.maximum(slope, .000001)
    normal_angles = np.degrees(np.arctan(slope * normal_scale))
    normal_vectors = np.stack((-relief_x * normal_scale, -relief_y * normal_scale,
                               np.ones_like(relief_x)), axis=2)
    normal_vectors /= np.linalg.norm(normal_vectors, axis=2, keepdims=True)
    normal_texture = packed_texture('CountRailReferenceNormal', normal_vectors * .5 + .5, True)
    for mat, color_texture in ((wood, face_texture), (bevel_wood, face_texture), (edge, side_texture)):
        shader = next(node for node in mat.node_tree.nodes if node.type == 'BSDF_PRINCIPLED')
        shader.inputs['Specular IOR Level'].default_value = .18
        color_node = mat.node_tree.nodes.new('ShaderNodeTexImage')
        color_node.name = 'Reference timber paint bands'
        color_node.image = color_texture
        mat.node_tree.links.new(color_node.outputs['Color'], shader.inputs['Base Color'])
        rough_node = mat.node_tree.nodes.new('ShaderNodeTexImage')
        rough_node.name = 'Reference timber varied roughness'
        rough_node.image = roughness_texture
        mat.node_tree.links.new(rough_node.outputs['Color'], shader.inputs['Roughness'])
        normal_image = mat.node_tree.nodes.new('ShaderNodeTexImage')
        normal_image.name = 'Reference grain tangent normal image'
        normal_image.image = normal_texture
        normal_map = mat.node_tree.nodes.new('ShaderNodeNormalMap')
        normal_map.name = 'Shallow directional wood fibres'
        normal_map.space = 'TANGENT'
        normal_map.uv_map = 'UVMap'
        normal_map.inputs['Strength'].default_value = .65 if mat == edge else 1.0
        mat.node_tree.links.new(normal_image.outputs['Color'], normal_map.inputs['Color'])
        mat.node_tree.links.new(normal_map.outputs['Normal'], shader.inputs['Normal'])

    uv = body.data.uv_layers.new(name='UVMap')
    for face in body.data.polygons:
        for loop_index in face.loop_indices:
            vertex = body.data.vertices[body.data.loops[loop_index].vertex_index].co
            u = (vertex.x + .91) / 1.82
            v = (vertex.y + .13) / .26
            if abs(face.normal.z) < .35:
                if abs(face.normal.x) > abs(face.normal.y):
                    u = (vertex.y + .13) / .26
                v = vertex.z / .028
            uv.data[loop_index].uv = (u, v)
    body['reference_wood_sampling'] = 'Continuous reference upper timber x490..2295/y172..216 with 1.8x contrast and traced ruler growth bands at y324..333/424..447/455..468'
    body['physical_damage_count'] = len(damage)
    body['surface_normal_method'] = 'Continuous curved reference growth bands with eight shallow tapered fibres and local slope limiting, exported tangent-space normal image'
    body['edge_profile_method'] = 'Narrow planed shoulder with local wear at reference breaks'
    wood_surface_report = {
        'normal_image': normal_texture.name,
        'normal_convention': 'OpenGL tangent space, UVMap, Non-Color',
        'normal_strength': {'face': 1.0, 'bevel': 1.0, 'side': .65},
        'normal_angle_degrees': {'median': float(np.median(normal_angles)),
                                 'p95': float(np.percentile(normal_angles, 95)),
                                 'maximum': float(np.max(normal_angles))},
        'normal_fraction_over_1_degree': float(np.mean(normal_angles > 1)),
        'height_signal_meters': {'minimum': float(np.min(timber_relief)),
                                'maximum': float(np.max(timber_relief)), 'displacement': False},
        'roughness_range': [float(np.min(roughness_field)), float(np.max(roughness_field))],
        'roughness_distribution': 'Softer sheen at touched outer edges and track lips, rougher dark grain and split fibres',
        'fibres': [{'reference_band': band, 'offset_px': offset, 'start_x': start,
                    'end_x': end, 'width_px': width, 'depth_meters': depth}
                   for band, offset, start, end, width, depth in fibre_specs],
        'edge_profiles': profiles,
    }

    cell_root = empty('CountCell')
    cell = prism('Cell', rectangle(1, .060, .003, samples=5), 0, .002, gold, cell_root)
    bevel(cell, .0003, 2)
    cell_root['nominal_godot_dimensions'] = [1, .002, .060]
    cell_root['placement_godot_y'] = .0208
    cell_root['placement_godot_z'] = -.035

    slider_builder = runpy.run_path(str(PROJECT / 'tools/election_props/build_count_slider.py'))
    slider = slider_builder['build_count_slider'](scene)

    marks = empty('CountMarks')
    marks['number_height'] = .058
    marks['range'] = '0..18'
    marks['placement_godot_y'] = .02805
    marks['placement_godot_z'] = .075
    editable_root = empty('Editable numeral sources')
    ink = material('CountNumeralBlackInk', '16110D', .88)
    for numeral_material in (cream, ink):
        shader = next(node for node in numeral_material.node_tree.nodes if node.type == 'BSDF_PRINCIPLED')
        shader.inputs['Specular IOR Level'].default_value = .12
        shader.inputs['Roughness'].default_value = .86

    # Read the ten painted cream silhouettes directly from the supplied ruler.
    # Every glyph shares the source baseline and a single physical scale.
    digit_masks = {}
    digit_bounds = {}
    for digit in range(10):
        center = 1378 + digit * 105
        pixels = reference_pixels[400:455, center - 36:center + 36]
        mask = ((pixels[:, :, 0] > 205 / 255)
                & (pixels[:, :, 1] > 180 / 255)
                & (pixels[:, :, 2] > 125 / 255))
        rows, columns = np.where(mask)
        if not len(rows):
            raise RuntimeError('Reference numeral cream silhouette was not found')
        digit_masks[str(digit)] = mask
        digit_bounds[str(digit)] = (int(columns.min()), int(columns.max()) + 1)

    def mask_contours(mask):
        edges = set()
        height, width = mask.shape
        for row, column in zip(*np.where(mask)):
            x, y = int(column), int(row)
            if row == 0 or not mask[row - 1, column]:
                edges.add(((x, y), (x + 1, y)))
            if column == width - 1 or not mask[row, column + 1]:
                edges.add(((x + 1, y), (x + 1, y + 1)))
            if row == height - 1 or not mask[row + 1, column]:
                edges.add(((x + 1, y + 1), (x, y + 1)))
            if column == 0 or not mask[row, column - 1]:
                edges.add(((x, y + 1), (x, y)))
        following = {}
        for first, last in edges:
            following.setdefault(first, []).append(last)
        contours = []
        while edges:
            first, last = next(iter(edges))
            loop = [first]
            edges.remove((first, last))
            previous, current = first, last
            while current != first:
                loop.append(current)
                candidates = [point for point in following[current] if (current, point) in edges]
                if not candidates:
                    raise RuntimeError('Reference numeral boundary failed to close')
                incoming = (current[0] - previous[0], current[1] - previous[1])
                def turn(point):
                    direction = (point[0] - current[0], point[1] - current[1])
                    cross = incoming[0] * direction[1] - incoming[1] * direction[0]
                    dot = incoming[0] * direction[0] + incoming[1] * direction[1]
                    return math.atan2(cross, dot)
                next_point = max(candidates, key=turn)
                edges.remove((current, next_point))
                previous, current = current, next_point
            points = np.array(loop, dtype=float)
            area = np.sum(points[:, 0] * np.roll(points[:, 1], -1)
                          - points[:, 1] * np.roll(points[:, 0], -1)) / 2
            if abs(area) < 3:
                continue
            # Subpixel corner smoothing removes source JPEG stair steps while
            # retaining its uneven handwritten shapes and counter spaces.
            for smoothing in range(3):
                points = (np.roll(points, 1, axis=0) + 2 * points
                          + np.roll(points, -1, axis=0)) / 4
            contours.append(points)
        return contours

    glyph_scale = .058 / 39
    number_baseline = -.029
    glyph_contours = {}
    for digit, mask in digit_masks.items():
        padded = np.pad(mask, 3)
        expanded = np.zeros_like(mask)
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                if dx * dx + dy * dy <= 5:
                    expanded |= padded[3 + dy:3 + dy + mask.shape[0],
                                       3 + dx:3 + dx + mask.shape[1]]
        glyph_contours[digit] = (mask_contours(mask), mask_contours(expanded))

    def numeral_mesh(number, layer, contours, material, center, bottom, thickness, parent):
        curve = bpy.data.curves.new('Number%d %s editable' % (number, layer), 'CURVE')
        curve.dimensions = '2D'
        curve.fill_mode = 'BOTH'
        curve.resolution_u = 1
        curve.extrude = thickness / 2
        curve.materials.append(material)
        for points, shift in contours:
            spline = curve.splines.new('POLY')
            spline.points.add(len(points) - 1)
            for point, (x, y) in zip(spline.points, points):
                point.co = ((x + shift - center) * glyph_scale,
                            (48 - y) * glyph_scale + number_baseline, 0, 1)
            spline.use_cyclic_u = True
        source = bpy.data.objects.new('Number%d %s source' % (number, layer), curve)
        scene.collection.objects.link(source)
        source.parent = editable_root
        bpy.context.view_layer.update()
        mesh = bpy.data.meshes.new_from_object(source.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        for vertex in mesh.vertices:
            vertex.co.z += bottom + thickness / 2
        mesh.update()
        obj = bpy.data.objects.new(layer, mesh)
        scene.collection.objects.link(obj)
        obj.parent = parent
        source.hide_render = True
        source.hide_set(True)
        return obj

    numbers = {}
    for number in range(19):
        number_root = empty('Number%d' % number, marks)
        front_contours, outline_contours = [], []
        advance = 0
        for digit in str(number):
            low, high = digit_bounds[digit]
            shift = advance - low
            cream_contours, dark_contours = glyph_contours[digit]
            front_contours.extend((points, shift) for points in cream_contours)
            outline_contours.extend((points, shift) for points in dark_contours)
            advance += high - low + 6
        center = (advance - 6) / 2
        front = numeral_mesh(number, 'CreamFace', front_contours, cream, center,
                             .00012, .00010, number_root)
        dark_outline = numeral_mesh(number, 'DarkOutline', outline_contours, ink, center,
                                    0, .00010, number_root)
        bounds = [vertex.co.x for vertex in dark_outline.data.vertices]
        numbers[str(number)] = {'node': number_root.name, 'cream_height': .058,
                                'width': max(bounds) - min(bounds),
                                'baseline': number_baseline, 'ink_thickness': .00022,
                                'source': 'Reference ruler cream silhouettes, digits 0..9'}

    detent_root = empty('Detent', marks)
    detent = prism('Short dark tick', rectangle(.006, .024, .002, samples=5),
                   0, .001, ink, detent_root)
    detent_root['placement_godot_y'] = .0229
    detent_root['placement_godot_z'] = -.057

    def descendants(root):
        return [root, *root.children_recursive]

    def audit_mesh(obj):
        mesh = obj.data
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-7)
        report = {'vertices': len(mesh.vertices), 'faces': len(mesh.polygons),
                  'nonmanifold_edges_after_weld': sum(not edge.is_manifold for edge in bm.edges)}
        bm.free()
        return report

    ASSETS.mkdir(parents=True, exist_ok=True)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    roots = {'count_rail': rail, 'count_slider': slider,
             'count_cell': cell_root, 'count_marks': marks}
    topology = {}
    for filename, root in roots.items():
        bpy.ops.object.select_all(action='DESELECT')
        for obj in descendants(root):
            obj.select_set(True)
            if obj.type == 'MESH':
                topology[obj.name] = audit_mesh(obj)
        bpy.context.view_layer.objects.active = root
        bpy.ops.export_scene.gltf(filepath=str(ASSETS / (filename + '.glb')),
                                 export_format='GLB', use_selection=True, use_active_scene=True,
                                 export_yup=True, export_extras=True, export_animations=False,
                                 export_cameras=False, export_lights=False)

    # Put templates away from the assembled rail in the editable source only.
    # This occurs after export, so the runtime asset roots remain at identity.
    cell_root.location = (0, .5, 0)
    marks.location = (0, .9, 0)
    for number, number_root in enumerate(marks.children):
        number_root.location.x = (number % 10) * .13 - .6
        number_root.location.y = (number // 10) * .12
    slider.location = (.324, .035, .0208)

    reference_path = Path('C:/Users/derwyn king/Downloads/Card_gacha_draw_interface_design_7a8a5206_2K.jpg')
    reference = bpy.data.images.load(str(reference_path), check_existing=True)
    reference.pack()
    report = {
        'assets': {key: str(ASSETS / (key + '.glb')) for key in roots},
        'source': str(OUTPUT / 'Manila_Quantity_Ruler.blend'),
        'reference': str(reference_path),
        'reference_ruler_pixel_bounds': [1323, 318, 2491, 476],
        'godot': {'rail_size': [1.82, .028, .26], 'count_x': [-.81, .81],
                  'groove_x': [-.838, .838], 'groove_z': [-.073, .003],
                  'groove_floor_y': .020, 'cell_position_yz': [.0208, -.035],
                  'cell_size': [1, .002, .060], 'slider_position_yz': [.0208, -.035],
                  'slider_mesh_bottom_y': .0032, 'slider_mesh_top_y': slider['max_height'],
                  'number_position_yz': [.02805, .075], 'number_height': .058,
                  'detent_position_yz': [.0229, -.057], 'detent_size': [.006, .001, .024]},
        'numbers': numbers, 'topology': topology,
        'physical_wood_damage': damage,
        'packed_wood_textures': texture_files,
        'wood_texture_method': 'Reference timber and traced ruler growth bands in albedo, shallow tangent normals, sparse parallel fibres and contact-related roughness',
        'wood_surface': wood_surface_report,
        'reference_growth_bands': [{'points': points, 'pigment': pigment, 'opacity': opacity}
                                   for points, pigment, opacity in reference_bands],
        'font': 'Directly traced reference numeral silhouettes with a common scale and baseline',
        'materials': {'filled': 'EABC67', 'empty': '87523C'},
    }
    (OUTPUT / 'quantity-ruler-model.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    scene['quantity_ruler_spec'] = json.dumps(report, ensure_ascii=False)
    if save_source:
        bpy.ops.wm.save_as_mainfile(filepath=report['source'])
    bpy.context.window.scene = previous_scene
    print('QUANTITY_RULER_COMPLETE ' + json.dumps({'source': report['source'],
          'mesh_count': len(topology),
          'nonmanifold_edges': sum(item['nonmanifold_edges_after_weld'] for item in topology.values())}, ensure_ascii=False))
    return report


if __name__ == '__main__':
    QUANTITY_RULER_RESULT = build_quantity_ruler()
