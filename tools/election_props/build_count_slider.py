"""Build the worn iron horseshoe slider through the independent Blender MCP."""

import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector


def build_count_slider(scene):
    root = bpy.data.objects.new('CountSlider', None)
    scene.collection.objects.link(root)
    root['style'] = 'Hammered old iron horseshoe with broken rubbed edges and oxidized nail pockets'
    root['mount_godot_y'] = .0208
    root['bottom_clearance'] = .0032
    root['inclination_degrees'] = 22.0

    def material(name, color, roughness, metallic):
        rgb = [int(color[index:index + 2], 16) / 255 for index in (0, 2, 4)]
        linear = [value / 12.92 if value <= .04045 else ((value + .055) / 1.055) ** 2.4
                  for value in rgb]
        result = bpy.data.materials.new(name)
        result.use_nodes = True
        result.diffuse_color = (*linear, 1)
        shader = next(node for node in result.node_tree.nodes if node.type == 'BSDF_PRINCIPLED')
        shader.inputs['Base Color'].default_value = (*linear, 1)
        shader.inputs['Roughness'].default_value = roughness
        shader.inputs['Metallic'].default_value = metallic
        return result, shader

    iron, shader = material('CountSliderWornIron', '878A83', .68, .48)
    edge, edge_shader = material('CountSliderRubbedIron', '999C94', .55, .58)
    pin_material, _ = material('CountSliderBlackenedPin', '3E423E', .71, .45)
    side_material, _ = material('CountSliderOxidizedSide', '4E524E', .76, .38)

    # Millimetre-scale hammer marks survive the normal game camera. Smaller
    # scratches are sparse, with oxide concentrated around sheltered nail pockets.
    resolution = 512
    yy, xx = np.mgrid[0:resolution, 0:resolution].astype(np.float64)
    x = xx / (resolution - 1) * .110 - .055
    y = yy / (resolution - 1) * .115 - .050
    cloud = (.52 * np.sin(x * 147 + y * 71)
             + .28 * np.sin(y * 331 - x * 92)
             + .20 * np.cos(x * 477 + y * 216))
    oxide = np.zeros_like(x)
    relief = np.zeros_like(x)
    for cx, cy, rx, ry, depth in [(-.039, .021, .005, .009, .00024),
                                (.034, .032, .006, .005, .00032),
                                (.011, -.030, .008, .004, .00038),
                                (-.020, -.025, .006, .005, .00029),
                                (.040, -.004, .004, .007, .00034),
                                (-.035, -.011, .005, .004, .00030),
                                (.023, -.022, .004, .005, .00022)]:
        patch = np.exp(-((x - cx + .0012 * np.sin(y * 670)) / rx) ** 2
                       - ((y - cy + .0008 * np.sin(x * 430)) / ry) ** 2)
        oxide += patch * .75
        relief -= patch * depth
    for degrees in (-111, -78, -43, 43, 78, 111):
        angle = math.radians(degrees)
        cx, cy = .0393 * math.sin(angle), .009 - .038 * math.cos(angle)
        distance = ((x - cx) / .0048) ** 2 + ((y - cy) / .0054) ** 2
        oxide += np.exp(-distance) * .40
    scratches = np.zeros_like(x)
    for cx, cy, length, angle in [(-.038, .033, .005, -.25),
                                 (-.041, .006, .007, -.10),
                                 (.039, .035, .006, .27),
                                 (.040, .015, .005, .22),
                                 (-.014, -.030, .007, 1.18),
                                 (.006, -.034, .008, 1.62)]:
        along = (x - cx) * math.sin(angle) + (y - cy) * math.cos(angle)
        across = (x - cx) * math.cos(angle) - (y - cy) * math.sin(angle)
        scratch = np.exp(-(along / length) ** 6 - (across / .00015) ** 2)
        scratches += scratch
        relief -= scratch * .000035
    tone = np.clip(.54 + cloud * .028 - oxide * .10 + scratches * .055, .34, .62)
    srgb = np.stack((tone * .99, tone, tone * .96), axis=-1)
    roughness = np.clip(.66 + oxide * .12 - scratches * .10 + cloud * .035, .50, .86)
    edge_wear = np.clip(.54 + .30 * np.sin(x * 253 + y * 169)
                        + .22 * np.cos(y * 427 - x * 193), 0, 1)
    edge_tone = np.clip(.50 + edge_wear * .17 - oxide * .075, .37, .70)
    edge_srgb = np.stack((edge_tone * .99, edge_tone, edge_tone * .96), axis=-1)
    edge_roughness = np.clip(.75 - edge_wear * .27 + oxide * .07, .46, .86)
    dy, dx = np.gradient(relief, .115 / (resolution - 1), .110 / (resolution - 1))
    normals = np.stack((-dx, -dy, np.ones_like(x)), axis=-1)
    normals /= np.linalg.norm(normals, axis=-1, keepdims=True)

    def texture(target, name, values, non_color=False):
        old = bpy.data.images.get(name)
        if old:
            bpy.data.images.remove(old)
        image = bpy.data.images.new(name, resolution, resolution, alpha=True)
        image.colorspace_settings.name = 'Non-Color' if non_color else 'sRGB'
        rgba = np.ones((resolution, resolution, 4), dtype=np.float32)
        rgba[:, :, :3] = values
        image.pixels.foreach_set(rgba.ravel())
        image.pack()
        node = target.node_tree.nodes.new('ShaderNodeTexImage')
        node.image = image
        return node

    color_node = texture(iron, 'CountSliderIronOxide', srgb)
    roughness_node = texture(iron, 'CountSliderIronRoughness', np.repeat(roughness[:, :, None], 3, axis=2), True)
    normal_node = texture(iron, 'CountSliderIronNormal', normals * .5 + .5, True)
    normal_map = iron.node_tree.nodes.new('ShaderNodeNormalMap')
    iron.node_tree.links.new(color_node.outputs['Color'], shader.inputs['Base Color'])
    iron.node_tree.links.new(roughness_node.outputs['Color'], shader.inputs['Roughness'])
    iron.node_tree.links.new(normal_node.outputs['Color'], normal_map.inputs['Color'])
    iron.node_tree.links.new(normal_map.outputs['Normal'], shader.inputs['Normal'])
    edge_color = texture(edge, 'CountSliderEdgeWear', edge_srgb)
    edge_rough = texture(edge, 'CountSliderEdgeRoughness',
                         np.repeat(edge_roughness[:, :, None], 3, axis=2), True)
    edge.node_tree.links.new(edge_color.outputs['Color'], edge_shader.inputs['Base Color'])
    edge.node_tree.links.new(edge_rough.outputs['Color'], edge_shader.inputs['Roughness'])

    # The toe is broad and round. Both heels return toward the opening along
    # the same curved centreline, with short rounded ends instead of straight arms.
    def centerline(angle):
        return (.0393 * math.sin(angle), .009 - .038 * math.cos(angle))

    section = [(1, -.0016), (1, .0018), (.94, .0036), (.82, .0051),
               (.66, .0054), (.53, .0040), (.36, .0035), (0, .0040),
               (-.36, .0035), (-.53, .0040), (-.68, .0052), (-.84, .0049),
               (-.96, .0031), (-1, .0018), (-1, -.0016), (-.86, -.004),
               (.86, -.004)]
    samples = 121
    ring_size = len(section)
    vertices = []
    hammer_marks = [(-114, .20, .00045, .09), (-87, -.15, .00055, .075),
                    (-53, .35, .00065, .10), (-16, -.10, .00060, .09),
                    (22, .20, .00055, .12), (63, -.25, .00060, .08),
                    (100, .15, .00045, .10)]
    for row in range(samples):
        t = row / (samples - 1)
        angle = math.radians(-137 + 274 * t)
        center_x, center_y = centerline(angle)
        outward_x, outward_y = math.sin(angle) / .0393, -math.cos(angle) / .038
        length = math.hypot(outward_x, outward_y)
        outward_x, outward_y = outward_x / length, outward_y / length
        half_width = .0087 + .0042 * (.5 + .5 * math.cos(angle))
        end_distance = min(t, 1 - t)
        if end_distance < .025:
            half_width *= .40 + .60 * math.sin(end_distance / .025 * math.pi / 2)
        outer_wear = sum(depth * math.exp(-((angle - math.radians(mark)) / width) ** 2)
                         for mark, depth, width in [(-122, .0008, .035), (-81, .0010, .04),
                                                   (-22, .00075, .045), (31, .00085, .04),
                                                   (65, .0010, .035), (116, .00065, .035)])
        inner_wear = sum(.00055 * math.exp(-((angle - math.radians(mark)) / .035) ** 2)
                         for mark in (-105, -40, 52, 92))
        for across, height in section:
            radial = half_width * across - outer_wear * max(across, 0) + inner_wear * max(-across, 0)
            top_weight = max(0, min(1, (height - .001) / .0025))
            hammer = -sum(depth * math.exp(-((angle - math.radians(mark)) / width) ** 2
                                           - ((across - center) / .55) ** 2)
                          for mark, center, depth, width in hammer_marks) * top_weight
            rim_flattening = (outer_wear * max(across, 0)
                              + inner_wear * max(-across, 0)) * top_weight * .65
            vertices.append((center_x + outward_x * radial,
                             center_y + outward_y * radial,
                             height + hammer - rim_flattening))
    faces = [tuple(reversed(range(ring_size)))]
    for row in range(samples - 1):
        for index in range(ring_size):
            following = (index + 1) % ring_size
            faces.append((row * ring_size + index, row * ring_size + following,
                          (row + 1) * ring_size + following, (row + 1) * ring_size + index))
    faces.append(tuple(range((samples - 1) * ring_size, samples * ring_size)))
    mesh = bpy.data.meshes.new('Forged horseshoe mesh')
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    shoe = bpy.data.objects.new('Forged iron horseshoe', mesh)
    scene.collection.objects.link(shoe)
    shoe.parent = root
    mesh.materials.append(iron)
    mesh.materials.append(edge)
    mesh.materials.append(pin_material)
    mesh.materials.append(side_material)
    for polygon in mesh.polygons:
        polygon.use_smooth = True
        if len(polygon.vertices) == 4:
            cross_index = (polygon.index - 1) % ring_size
            if cross_index in (2, 3, 10, 11):
                polygon.material_index = 1
            elif cross_index in (0, 13, 14, 16):
                polygon.material_index = 3
            elif cross_index == 15:
                polygon.material_index = 2
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    bpy.context.view_layer.objects.active = shoe

    for index, degrees in enumerate((-111, -78, -43, 43, 78, 111)):
        angle = math.radians(degrees)
        center_x, center_y = centerline(angle)
        corner = [(-1, -.72), (-.72, -1), (.72, -1), (1, -.72),
                  (1, .72), (.72, 1), (-.72, 1), (-1, .72)]
        levels = [(-.014, .0018, .0024), (.0008, .0018, .0024),
                  (.0055, .0033, .0040), (.014, .0033, .0040)]
        cutter_vertices = [(u * width, v * length, z)
                           for z, width, length in levels for u, v in corner]
        cutter_faces = [tuple(reversed(range(8))), tuple(range(24, 32))]
        for level in range(3):
            for index_corner in range(8):
                following = (index_corner + 1) % 8
                cutter_faces.append((level * 8 + index_corner, level * 8 + following,
                                     (level + 1) * 8 + following, (level + 1) * 8 + index_corner))
        cutter_mesh = bpy.data.meshes.new('Temporary countersunk nail cutter mesh')
        cutter_mesh.from_pydata(cutter_vertices, [], cutter_faces)
        cutter_mesh.update()
        cutter = bpy.data.objects.new('Temporary countersunk nail cutter', cutter_mesh)
        scene.collection.objects.link(cutter)
        cutter.location = (center_x, center_y, 0)
        cutter.rotation_euler.z = -angle
        bpy.context.view_layer.objects.active = shoe
        modifier = shoe.modifiers.new('Open nail hole %d' % (index + 1), 'BOOLEAN')
        modifier.operation = 'DIFFERENCE'
        modifier.object = cutter
        bpy.ops.object.modifier_apply(modifier=modifier.name)
        bpy.data.objects.remove(cutter, do_unlink=True)

    bevel = shoe.modifiers.new('Worn forged iron edges', 'BEVEL')
    bevel.width = .00040
    bevel.segments = 2
    bevel.material = 1
    bpy.ops.object.modifier_apply(modifier=bevel.name)
    for old_uv in list(shoe.data.uv_layers):
        shoe.data.uv_layers.remove(old_uv)
    uv = shoe.data.uv_layers.new(name='UVMap')
    uv.active_render = True
    for polygon in shoe.data.polygons:
        for loop_index in polygon.loop_indices:
            point = shoe.data.vertices[shoe.data.loops[loop_index].vertex_index].co
            uv.data[loop_index].uv = ((point.x + .055) / .110, (point.y + .050) / .115)
    rotation = Matrix.Rotation(math.radians(22), 4, 'X')
    mount = Vector((0, -.029, .0205))
    body_scale = 1.20
    for vertex in shoe.data.vertices:
        vertex.co = rotation @ vertex.co
        vertex.co.z += .032
        vertex.co = mount + (vertex.co - mount) * body_scale

    def cylinder(name, radius, bottom, top):
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=radius, depth=top - bottom,
                                          location=(0, -.029, (bottom + top) / 2))
        obj = bpy.context.object
        obj.name = name
        obj.parent = root
        obj.data.materials.append(pin_material)
        modifier = obj.modifiers.new('Small rubbed pin edge', 'BEVEL')
        modifier.width = .0004
        modifier.segments = 2
        bpy.ops.object.modifier_apply(modifier=modifier.name)
        for polygon in obj.data.polygons:
            polygon.use_smooth = len(polygon.vertices) == 4
        return obj

    cylinder('Captive iron slider foot', .007, .0032, .0068)
    cylinder('Short iron mounting pin', .0050, .0064, .0205)
    root['max_height'] = max((obj.matrix_local @ vertex.co).z
                             for obj in root.children for vertex in obj.data.vertices)
    root['nail_holes'] = 6
    root['iron_band_thickness'] = .0094 * body_scale
    root['body_scale'] = body_scale
    return root
