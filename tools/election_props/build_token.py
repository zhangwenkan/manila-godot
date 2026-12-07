"""Create the election chip inside a Blender MCP session."""

import math

import bpy
from mathutils import Vector


def paint(name, hex_color):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    rgb = [int(hex_color[index:index + 2], 16) / 255 for index in (0, 2, 4)]
    linear = [value / 12.92 if value <= .04045 else ((value + .055) / 1.055) ** 2.4 for value in rgb]
    shader = next(node for node in material.node_tree.nodes if node.type == 'BSDF_PRINCIPLED')
    shader.inputs['Base Color'].default_value = (*linear, 1)
    shader.inputs['Metallic'].default_value = 0
    shader.inputs['Roughness'].default_value = .56
    shader.inputs['Specular IOR Level'].default_value = .32
    return material


def build_token(scene):
    root = bpy.data.objects.new('ContestToken', None)
    scene.collection.objects.link(root)
    materials = [
        paint('Chip deep blue underside', '304C60'),
        paint('Chip blue sidewall', '42667D'),
        paint('Chip blue chamfer', '7899AD'),
        paint('Chip blue rim', '6A90A6'),
        paint('Chip cream sidewall', 'BEAF8C'),
        paint('Chip cream chamfer', 'F0DFBC'),
        paint('Chip cream rim', 'EBDAB5'),
        paint('Chip recessed inner wall', '35556A'),
        paint('Chip sea blue recessed face', '5D8499'),
        paint('Chip fine inner ring', '89A7B5'),
        paint('Chip inner ring bevel', '597E93'),
    ]
    # A broad flat rim surrounds a real recessed face with a short inside bevel.
    profile = [
        (.0835, .001), (.086, .003), (.086, .029),
        (.086, .0315), (.0835, .034), (.064, .034),
        (.063, .0355), (.0605, .0355), (.059, .0335),
        (.059, .026), (.0575, .0245), (.056, .0245),
    ]
    # Cream and blue paint alternate on the wide rim. The fine inner ring is continuous.
    band_materials = [
        (0, 0), (1, 1), (4, 1), (5, 2), (6, 3),
        (9, 9), (9, 9), (10, 10), (7, 7), (8, 8), (8, 8),
    ]
    segments = 96
    vertices = []
    for radius, height in profile:
        for index in range(segments):
            angle = index * math.tau / segments
            vertices.append((radius * math.cos(angle), radius * math.sin(angle), height))
    faces = []
    colors = []
    for row in range(len(profile) - 1):
        for index in range(segments):
            next_index = (index + 1) % segments
            faces.append((row * segments + index, row * segments + next_index,
                          (row + 1) * segments + next_index, (row + 1) * segments + index))
            cream_bar = (index + 3) % 12 < 5
            colors.append(band_materials[row][0 if cream_bar else 1])
    faces.append(tuple(reversed(range(segments))))
    colors.append(0)
    faces.append(tuple(range((len(profile) - 1) * segments, len(profile) * segments)))
    colors.append(8)
    mesh = bpy.data.meshes.new('Flat rim chip with recessed face')
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    for material in materials:
        mesh.materials.append(material)
    for polygon, color in zip(mesh.polygons, colors):
        polygon.material_index = color
        polygon.use_smooth = True
    # Smooth around the circle while retaining each flat face and bevel boundary.
    normals = []
    for polygon in mesh.polygons:
        if polygon.index >= (len(profile) - 1) * segments:
            normal = (0, 0, -1 if polygon.index == len(mesh.polygons) - 2 else 1)
            normals.extend([normal] * len(polygon.loop_indices))
            continue
        row = polygon.index // segments
        delta_radius = profile[row + 1][0] - profile[row][0]
        delta_height = profile[row + 1][1] - profile[row][1]
        for vertex_index in polygon.vertices:
            angle = (vertex_index % segments) * math.tau / segments
            normal = Vector((delta_height * math.cos(angle), delta_height * math.sin(angle), -delta_radius))
            normals.append(tuple(normal.normalized()))
    mesh.normals_split_custom_set(normals)
    body = bpy.data.objects.new('Recessed blue chip', mesh)
    scene.collection.objects.link(body)
    body.parent = root

    # Rounded tips, broad sloping shoulders and a gently crowned face form the star.
    corners = []
    for index in range(10):
        angle = math.pi / 2 + index * math.pi / 5
        radius = .045 if index % 2 == 0 else .0245
        corners.append(Vector((radius * math.cos(angle), radius * math.sin(angle))))
    outline = []
    for index, corner in enumerate(corners):
        incoming = corner.lerp(corners[(index - 1) % 10], .10)
        outgoing = corner.lerp(corners[(index + 1) % 10], .10)
        for sample in range(4):
            fraction = sample / 3
            outline.append(incoming * (1 - fraction) ** 2 + corner * 2 * fraction * (1 - fraction) + outgoing * fraction ** 2)
    star_profile = [(1.0, .0244), (1.0, .0258), (.89, .0310), (.53, .0323)]
    star_segments = len(outline)
    star_vertices = [(point.x * scale, point.y * scale, height) for scale, height in star_profile for point in outline]
    star_faces = [tuple(reversed(range(star_segments)))]
    star_colors = [1]
    for row in range(len(star_profile) - 1):
        for index in range(star_segments):
            next_index = (index + 1) % star_segments
            star_faces.append((row * star_segments + index, row * star_segments + next_index,
                               (row + 1) * star_segments + next_index, (row + 1) * star_segments + index))
            star_colors.append(1 if row == 0 else 2 if row == 1 else 0)
    center = len(star_vertices)
    star_vertices.append((0, 0, .0328))
    last_ring = (len(star_profile) - 1) * star_segments
    for index in range(star_segments):
        star_faces.append((last_ring + index, last_ring + (index + 1) % star_segments, center))
        star_colors.append(0)
    star_mesh = bpy.data.meshes.new('Five point star relief')
    star_mesh.from_pydata(star_vertices, [], star_faces)
    star_mesh.materials.append(materials[6])
    star_mesh.materials.append(paint('Chip star shaded edge', 'B5A17B'))
    star_mesh.materials.append(paint('Chip star sloping edge', 'DCCBA3'))
    for polygon, color in zip(star_mesh.polygons, star_colors):
        polygon.material_index = color
        polygon.use_smooth = polygon.index > 0
    star = bpy.data.objects.new('Cream star', star_mesh)
    scene.collection.objects.link(star)
    star.parent = root
    return root
