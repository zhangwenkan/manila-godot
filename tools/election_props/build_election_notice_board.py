"""Build the reference timber, three anchors, three nets and right rope drape.

Blender uses X across, Y rearward and Z up. BoardSurface faces -Y. Its front
plane is Y=0, exported as Godot local Z=0. The frame measures 2.80 x 1.42 m,
centered 1.42 m above the deck. Its central 2.05 x .80 m is clear for lettering.
"""

import json
import math
import struct
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector


def build_notice_board():
    project = Path('F:/马尼拉godot/manila-godot')
    output = project / 'docs/previews/notice-reference-20261204'
    asset = project / 'demo/tropical_harbor_3d/assets/auction/election_notice_board.glb'
    previous_scene = bpy.context.window.scene
    scene_name = 'Harbor notice board'
    scene = bpy.data.scenes.get(scene_name)
    if scene is None:
        scene = bpy.data.scenes.new(scene_name)
    else:
        for obj in list(scene.objects):
            if len(obj.users_scene) == 1:
                bpy.data.objects.remove(obj, do_unlink=True)
            elif obj.name in scene.collection.objects:
                scene.collection.objects.unlink(obj)
    bpy.context.window.scene = scene

    def empty(name, position=(0, 0, 0), parent=None):
        obj = bpy.data.objects.new(name, None)
        scene.collection.objects.link(obj)
        obj.parent = parent
        obj.location = position
        return obj

    root = empty('ElectionNoticeBoard')
    root['reference'] = 'Card_gacha_draw_interface_design_7a8a5206_2K.jpg'
    root['reference_features'] = 'Three iron anchors, three hand-shaped nets, lower right double rope drape'
    surface = empty('BoardSurface', (0, -.055, 1.42), root)
    surface.rotation_euler.x = -.10
    surface['clear_width'] = 2.05
    surface['clear_height'] = .80
    surface['panel_width'] = 2.63
    surface['panel_height'] = 1.30
    surface['text_front_depth'] = .001
    surface['text_line_heights'] = [.28, .015, -.25]

    def pigment(name, color, roughness=.73, metallic=0):
        rgb = [int(color[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        linear = [value / 12.92 if value <= .04045 else ((value + .055) / 1.055) ** 2.4
                  for value in rgb]
        material = bpy.data.materials.new('Notice reference ' + name)
        material.diffuse_color = (*linear, 1)
        material.use_nodes = True
        shader = next(node for node in material.node_tree.nodes if node.type == 'BSDF_PRINCIPLED')
        shader.inputs['Base Color'].default_value = (*linear, 1)
        shader.inputs['Roughness'].default_value = roughness
        shader.inputs['Metallic'].default_value = metallic
        shader.inputs['Specular IOR Level'].default_value = .25
        return material

    wood = pigment('warm chestnut face', 'A97348')
    wood_edge = pigment('deep brown timber edge', '674932', .78)
    grain = pigment('long brown growth lines', '875335', .80)
    grain_light = pigment('golden growth line edge', 'C38C56', .78)
    clear_material = pigment('clear warm acrylic pane', 'F5F1E8', .14)
    clear_shader = next(node for node in clear_material.node_tree.nodes
                        if node.type == 'BSDF_PRINCIPLED')
    clear_shader.inputs['Alpha'].default_value = .16
    clear_shader.inputs['IOR'].default_value = 1.45
    clear_shader.inputs['Specular IOR Level'].default_value = .5
    clear_material.diffuse_color = (*clear_material.diffuse_color[:3], .16)
    render_property = clear_material.bl_rna.properties.get('surface_render_method')
    if render_property is not None:
        render_methods = {item.identifier for item in render_property.enum_items}
        clear_material.surface_render_method = 'BLENDED' if 'BLENDED' in render_methods else 'DITHERED'
    elif hasattr(clear_material, 'blend_method'):
        clear_material.blend_method = 'BLEND'
    clear_material.use_backface_culling = True
    if hasattr(clear_material, 'use_transparency_overlap'):
        clear_material.use_transparency_overlap = False
    iron = pigment('silver grey iron face', 'A3A6A8', .58, .10)
    iron_dark = pigment('dark iron silhouette', '5E616B', .64, .08)
    iron_light = pigment('worn iron bevel', 'D1D0C6', .62, .05)
    rope = pigment('golden flax rope', 'CEAA72', .88)
    rope_light = pigment('pale flax strand', 'E4C68E', .87)
    rope_dark = pigment('rope twisted grooves', '96744F', .90)

    def finish(obj, name, material, parent, bevel=0):
        obj.name = name
        obj.parent = parent
        obj.data.materials.append(material)
        if bevel:
            modifier = obj.modifiers.new('Worn timber roundover', 'BEVEL')
            modifier.width = bevel
            modifier.segments = 3
            bpy.context.view_layer.objects.active = obj
            bpy.ops.object.modifier_apply(modifier=modifier.name)
            modifier = obj.modifiers.new('Weighted normals', 'WEIGHTED_NORMAL')
            bpy.ops.object.modifier_apply(modifier=modifier.name)
        return obj

    def block(name, position, size, material, parent=root, bevel=.006):
        bpy.ops.mesh.primitive_cube_add(size=1)
        obj = bpy.context.object
        obj.dimensions = size
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        obj.location = position
        return finish(obj, name, material, parent, bevel)

    def beam(name, start, end, width, depth, material, parent=root):
        direction = Vector(end) - Vector(start)
        obj = block(name, (Vector(start) + Vector(end)) / 2,
                    (width, depth, direction.length), material, parent)
        obj.rotation_euler = direction.to_track_quat('Z', 'Y').to_euler()
        return obj

    def cord(name, points, radius, material, parent=surface, closed=False):
        curve = bpy.data.curves.new(name, 'CURVE')
        curve.dimensions = '3D'
        curve.resolution_u = 8
        curve.bevel_depth = radius
        curve.bevel_resolution = 2
        curve.use_fill_caps = True
        spline = curve.splines.new('POLY')
        spline.points.add(len(points) - 1)
        for point, coordinate in zip(spline.points, points):
            point.co = (*coordinate, 1)
        spline.use_cyclic_u = closed
        obj = bpy.data.objects.new(name, curve)
        scene.collection.objects.link(obj)
        obj.parent = parent
        curve.materials.append(material)
        return obj

    def twisted(name, points, radius=.008, parent=surface):
        path = [Vector(point) for point in points]
        distances = [0.0]
        for first, second in zip(path, path[1:]):
            distances.append(distances[-1] + (second - first).length)
        count = max(12, math.ceil(distances[-1] / .006))
        samples = []
        segment = 0
        for index in range(count + 1):
            distance = distances[-1] * index / count
            while segment < len(path) - 2 and distances[segment + 1] < distance:
                segment += 1
            direction = path[segment + 1] - path[segment]
            tangent = direction.normalized()
            normal = tangent.cross(Vector((0, 0, 1)))
            if normal.length < .1:
                normal = tangent.cross(Vector((0, 1, 0)))
            normal.normalize()
            binormal = tangent.cross(normal).normalized()
            point = path[segment].lerp(path[segment + 1],
                                       (distance - distances[segment]) / direction.length)
            samples.append((point, normal, binormal, distance))
        cord(name + ' core', points, radius * .86, rope_dark, parent)
        for strand in range(3):
            strand_points = []
            for point, normal, binormal, distance in samples:
                phase = distance * math.tau / (radius * 5) + strand * math.tau / 3
                offset = radius * .44 * (math.cos(phase) * normal + math.sin(phase) * binormal)
                strand_points.append(tuple(point + offset))
            cord(name + ' strand ' + str(strand + 1), strand_points, radius * .58,
                 rope_light if strand == 0 else rope, parent)

    def profile(name, outline, depth, front, material, parent=surface, bevel=.003):
        curve = bpy.data.curves.new(name, 'CURVE')
        curve.dimensions = '2D'
        curve.fill_mode = 'BOTH'
        curve.extrude = depth / 2
        curve.bevel_depth = bevel
        curve.bevel_resolution = 3
        spline = curve.splines.new('POLY')
        spline.points.add(len(outline) - 1)
        for point, (x, z) in zip(spline.points, outline):
            point.co = (x, z, 0, 1)
        spline.use_cyclic_u = True
        curve.materials.append(material)
        obj = bpy.data.objects.new(name, curve)
        scene.collection.objects.link(obj)
        obj.parent = parent
        obj.location.y = -front
        obj.rotation_euler.x = math.pi / 2
        return obj

    def bolt(name, position, parent=root, radius=.011):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=6, radius=radius)
        obj = bpy.context.object
        obj.scale = (1, .43, 1)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        obj.location = position
        finish(obj, name, iron_dark, parent)
        for polygon in obj.data.polygons:
            polygon.use_smooth = True
        return obj

    # Posts and bracing stay behind the reference frame and corner ropework.
    for side, x in [('Left', -1.05), ('Right', 1.05)]:
        block(side + ' timber supporting post', (x, .15, .39), (.105, .12, .74), wood)
        block(side + ' steel deck foot', (x, .15, .01), (.24, .42, .02), iron_dark)
        for shift in [-.060, .060]:
            block(side + ' deck shoe cheek', (x + shift, .15, .12), (.015, .15, .20), iron_dark)
        for y in [.0825, .2175]:
            block(side + ' deck shoe strap', (x, y, .075), (.105, .015, .10), iron_dark)
        for height in [.06, .11]:
            bolt(side + ' foot bolt', (x, .061, height))
    block('Lower rear tie rail', (0, .20, .08), (2.17, .08, .10), wood)
    block('Upper rear tie rail', (0, .20, .69), (2.17, .08, .08), wood)
    beam('Rear timber diagonal brace', (-1.00, .26, .13), (1.00, .26, .64), .072, .055, wood)
    for height in [-.669, .669]:
        block('Rear panel cross cleat', (0, .040, height), (2.63, .070, .058), wood, surface)
    for x in [-1.05, 1.05]:
        block('Panel post mounting block', (x, .16, -.674), (.12, .18, .060), wood, surface)
    clear_pane = block('ClearNoticePane', (0, .003, 0), (2.63, .006, 1.30),
                       clear_material, surface, .0015)
    clear_pane['thickness'] = .006
    clear_pane['alpha'] = .16
    clear_pane['front_depth'] = 0.0

    # Plank silhouettes follow the reference's rounded ends and chipped edges.
    top = [(-1.40, .656), (-1.399, .687), (-1.387, .704), (-1.366, .710),
           (-.82, .708), (-.804, .702), (-.80, .690), (-.79, .704), (-.775, .708),
           (.82, .706), (.834, .695), (.842, .707), (1.365, .710),
           (1.392, .701), (1.400, .682), (1.398, .654), (1.386, .642),
           (.912, .641), (.900, .652), (.894, .640), (-1.378, .640)]
    bottom = [(-1.393, -.634), (-1.373, -.624), (-.13, -.628),
              (-.10, -.638), (-.08, -.627), (.91, -.630), (1.378, -.627),
              (1.397, -.640), (1.400, -.683), (1.386, -.706), (1.359, -.710),
              (.735, -.708), (.720, -.697), (.709, -.707),
              (-.666, -.708), (-.684, -.695), (-.691, -.708),
              (-1.373, -.710), (-1.394, -.694)]
    left = [(-1.389, .666), (-1.305, .665), (-1.303, .410), (-1.311, .394),
            (-1.304, .380), (-1.307, -.659), (-1.384, -.660),
            (-1.388, -.155), (-1.380, -.140), (-1.389, -.128)]
    right = [(-x, z) for x, z in reversed(left)]
    for label, outline in [('Left', left), ('Right', right), ('Upper', top), ('Lower', bottom)]:
        profile(label + ' timber dark outer edge', outline, .118, -.006, wood_edge, bevel=.009)
        center = (sum(point[0] for point in outline) / len(outline),
                  sum(point[1] for point in outline) / len(outline))
        face = [(center[0] + (x-center[0]) * (.994 if label in {'Upper', 'Lower'} else .86),
                 center[1] + (z-center[1]) * (.79 if label in {'Upper', 'Lower'} else .988))
                for x, z in outline]
        profile(label + ' warm timber face', face, .012, .055, wood, bevel=.006)

    def grain_ribbon(name, points, width, material=grain):
        left_edge, right_edge = [], []
        for index, (x, z) in enumerate(points):
            before = Vector(points[max(0, index-1)])
            after = Vector(points[min(len(points)-1, index+1)])
            tangent = (after-before).normalized()
            normal = Vector((-tangent.y, tangent.x))
            taper = math.sin(math.pi * index / (len(points)-1)) ** .48
            offset = normal * width * taper
            left_edge.append((x+offset.x, z+offset.y))
            right_edge.append((x-offset.x, z-offset.y))
        profile(name, left_edge + list(reversed(right_edge))[1:-1], .0008, .068,
                material, bevel=.0004)

    def smooth_line(points, steps=12):
        controls = [Vector(point) for point in points]
        result = []
        for index in range(len(controls)-1):
            before = controls[max(index-1, 0)]
            first, second = controls[index], controls[index+1]
            after = controls[min(index+2, len(controls)-1)]
            for step in range(steps):
                t = step / steps
                point = .5*((2*first) + (-before+second)*t
                            + (2*before-5*first+4*second-after)*t*t
                            + (-before+3*first-3*second+after)*t*t*t)
                result.append(tuple(point))
        result.append(tuple(controls[-1]))
        return result

    # Long flowing grain branches follow the timber drawing, with uneven widths.
    grain_paths = [
        ('Upper sweeping grain', .0038, [(-1.31,.681),(-.95,.678),(-.58,.686),
                                        (-.18,.681),(.27,.672),(.73,.678),(1.29,.683)]),
        ('Upper lower grain', .0028, [(-1.22,.654),(-.89,.659),(-.45,.653),
                                     (-.02,.660),(.44,.657),(.91,.665),(1.31,.651)]),
        ('Upper long grain fork', .0018, [(-.58,.686),(-.34,.695),(.04,.691),(.38,.695)]),
        ('Upper short grain fork', .0024, [(.43,.658),(.61,.650),(.82,.653)]),
        ('Lower sweeping grain', .0042, [(-1.24,-.685),(-.89,-.678),(-.48,-.688),
                                        (-.10,-.674),(.30,-.679),(.78,-.688),(1.26,-.681)]),
        ('Lower high grain', .0023, [(-1.18,-.648),(-.75,-.654),(-.28,-.646),
                                    (.19,-.652),(.52,-.644),(.90,-.650),(1.31,-.646)]),
        ('Lower broad fork', .0028, [(-.48,-.688),(-.24,-.694),(.03,-.689),(.24,-.692)]),
        ('Lower rising fork', .0020, [(.30,-.679),(.56,-.670),(.83,-.674),(1.05,-.669)]),
        ('Left upright grain', .0028, [(-1.364,.61),(-1.358,.32),(-1.369,.05),
                                      (-1.361,-.21),(-1.367,-.60)]),
        ('Left upright inner grain', .0018, [(-1.329,.54),(-1.334,.29),(-1.325,-.10),(-1.334,-.51)]),
        ('Right upright grain', .0030, [(1.362,.61),(1.355,.31),(1.365,.06),(1.357,-.25),(1.366,-.59)]),
        ('Right upright short fork', .0021, [(1.357,-.25),(1.340,-.38),(1.344,-.56)]),
    ]
    for name, width, controls in grain_paths:
        points = smooth_line(controls)
        grain_ribbon(name, points, width)
        if 'sweeping' in name:
            grain_ribbon(name + ' worn light shoulder', [(x,z+.004) for x,z in points],
                         .0008, grain_light)
    for x, z, direction in [(-.79, .688, 1), (.89, .648, -1),
                             (-.685, -.696, 1), (.720, -.695, -1)]:
        grain_ribbon('Timber small split', [(x-.010, z), (x, z+.012*direction),
                                           (x+.012, z+.014*direction)], .0024)

    def horizontal_binding(name, x, z, radius=.009):
        points = [(x, -.078, z), (x+.025, -.078, z+.043),
                  (x+.029, -.057, z+.054), (x+.019, .070, z+.054),
                  (x+.009, .083, z+.038), (x-.012, .083, z-.038),
                  (x-.024, .063, z-.054), (x-.027, -.063, z-.054),
                  (x, -.078, z)]
        twisted(name, points, radius)

    def vertical_binding(name, x, z, radius=.009):
        points = [(x, -.078, z), (x-.055, -.078, z+.006),
                  (x-.060, -.050, z+.008), (x-.060, .070, z+.006),
                  (x+.057, .078, z-.006), (x+.060, -.060, z-.008),
                  (x+.045, -.078, z-.006), (x, -.078, z)]
        twisted(name, points, radius)

    def reference_point(point):
        return ((point[0]-1375)*2.8/2600, (819-point[1])*1.42/1312)

    def nearest_boundary(point, boundaries):
        best, distance = point, float('inf')
        for boundary in boundaries:
            for first, second in zip(boundary, boundary[1:]):
                direction = Vector(second)-Vector(first)
                fraction = max(0, min(1, (Vector(point)-Vector(first)).dot(direction)
                                      / direction.length_squared))
                candidate = Vector(first) + fraction*direction
                separation = (Vector(point)-candidate).length_squared
                if separation < distance:
                    best, distance = tuple(candidate), separation
        return best

    def crossings(first, second):
        points = []
        for a, b in zip(first, first[1:]):
            for c, d in zip(second, second[1:]):
                direction_a = Vector(b)-Vector(a)
                direction_b = Vector(d)-Vector(c)
                determinant = direction_a.x*direction_b.y-direction_a.y*direction_b.x
                if abs(determinant) < 1e-12:
                    continue
                offset = Vector(c)-Vector(a)
                u = (offset.x*direction_b.y-offset.y*direction_b.x)/determinant
                v = (offset.x*direction_a.y-offset.y*direction_a.x)/determinant
                if 0 <= u <= 1 and 0 <= v <= 1:
                    point = Vector(a)+u*direction_a
                    if all((point-Vector(previous)).length > .004 for previous in points):
                        points.append(tuple(point))
        return points

    net_reports = []

    def reference_net(name, long_strands, cross_strands, boundaries, phase):
        patch = empty(name, parent=surface)
        patch['reference_corner'] = name
        edges = [smooth_line([reference_point(point) for point in points])
                 for points in boundaries]

        def depth(x, z):
            return -.098-.011*math.sin(x*5.1+z*3.2+phase)

        families = []
        for family_name, controls in [('long', long_strands), ('cross', cross_strands)]:
            curves = []
            for index, control in enumerate(controls):
                points = [reference_point(point) for point in control]
                points[0] = nearest_boundary(points[0], edges)
                points[-1] = nearest_boundary(points[-1], edges)
                points = smooth_line(points)
                curves.append(points)
                path = [(x, depth(x, z), z) for x, z in points]
                strand_name = f'{name} {family_name} strand {index+1:02d}'
                cord(strand_name + ' dark edge', path, .0047, rope_dark, patch)
                cord(strand_name + ' flax face', [(x,y-.003,z) for x,y,z in path],
                     .0033, rope, patch)
            families.append(curves)
        knots = []
        for first in families[0]:
            for second in families[1]:
                for point in crossings(first, second):
                    if all((Vector(point)-Vector(other)).length > .008 for other in knots):
                        knots.append(point)
        for index, (x, z) in enumerate(knots):
            y = depth(x, z)
            angles = [step*math.tau/16 for step in range(16)]
            loop = [(x+.0065*math.cos(t), y-.004-.004*math.sin(t),
                     z+.0055*math.sin(t)) for t in angles]
            cord(f'{name} tied crossing {index+1:02d}', loop, .0033, rope_light,
                 patch, closed=True)
        for index, edge in enumerate(edges):
            twisted(f'{name} boundary rope {index+1}',
                    [(x,depth(x,z),z) for x,z in edge], .0085, patch)
        metadata = {'name': name, 'long_strands': len(long_strands),
                    'cross_strands': len(cross_strands), 'tied_knots': len(knots),
                    'boundary_ropes': len(edges)}
        for key, value in metadata.items():
            patch[key] = value
        net_reports.append(metadata)

    # Each corner is traced separately. Their cell sizes and sag follow the drawing.
    reference_net('Upper left net', [
        [(235,219),(238,287),(237,348),(220,421),(191,465)],
        [(284,221),(286,281),(281,342),(267,397),(245,435)],
        [(340,221),(343,263),(340,307),(326,354),(307,385)],
        [(397,220),(402,247),(398,277),(385,311),(362,340)],
    ], [
        [(169,325),(224,306),(283,284),(341,263),(397,236),(433,225)],
        [(167,392),(223,367),(278,342),(331,315),(377,282),(414,257)],
        [(169,460),(218,437),(264,410),(307,382),(350,345),(390,305)],
    ], [
        [(174,222),(300,221),(433,225)],
        [(174,222),(173,350),(174,477)],
        [(457,157),(433,225),(398,291),(340,361),(263,423),(174,477)],
    ], .7)
    horizontal_binding('Upper left net horizontal lashing', -.991, .674, .0085)
    vertical_binding('Upper left net upright lashing', -1.345, .371, .0085)
    diagonal = [reference_point(point) for point in [(200,157),(180,205),(142,256),(84,297)]]
    diagonal_path = [(x,-.090,z) for x,z in smooth_line(diagonal)]
    diagonal_path += [(-1.410,-.03,.566),(-1.410,.085,.566),
                      (-1.260,.085,.726),(-1.260,-.030,.726),diagonal_path[0]]
    twisted('Upper left joint diagonal lashing', diagonal_path, .010)

    reference_net('Upper right net', [
        [(2430,155),(2460,228),(2500,310),(2555,372)],
        [(2486,155),(2510,230),(2537,286),(2585,340),(2625,386)],
        [(2534,154),(2560,226),(2600,278),(2625,326),(2628,391)],
        [(2590,152),(2613,214),(2635,254),(2655,296),(2650,350),(2657,402)],
    ], [
        [(2413,188),(2465,205),(2515,211),(2575,210),(2633,181)],
        [(2439,238),(2492,255),(2552,258),(2615,245),(2658,219)],
        [(2470,295),(2523,307),(2582,299),(2634,280),(2667,257)],
        [(2514,345),(2564,355),(2608,337),(2640,318),(2670,299)],
        [(2580,382),(2617,383),(2640,371),(2666,371)],
    ], [
        [(2388,159),(2440,156),(2490,169),(2533,160),(2580,171),(2627,154)],
        [(2627,154),(2662,230),(2670,312),(2667,405)],
        [(2388,159),(2420,219),(2470,302),(2550,369),(2667,405)],
    ], 1.9)
    for x in [1.103,1.297]:
        horizontal_binding('Upper right net horizontal lashing', x, .674, .0085)
    vertical_binding('Upper right net upright lashing', 1.345, .448, .0085)

    reference_net('Lower left net', [
        [(70,1128),(104,1198),(166,1275),(249,1356),(348,1436),(447,1509)],
        [(57,1242),(94,1324),(162,1393),(239,1452),(320,1519)],
        [(75,1357),(119,1421),(180,1472),(248,1511)],
    ], [
        [(126,1108),(117,1167),(92,1210),(57,1242)],
        [(180,1208),(170,1261),(130,1319),(86,1356)],
        [(254,1303),(225,1359),(180,1419),(144,1452)],
        [(340,1384),(311,1430),(263,1478),(231,1502)],
        [(433,1451),(411,1483),(382,1518)],
        [(527,1491),(503,1505),(477,1512)],
    ], [
        [(95,1005),(125,1103),(190,1223),(283,1330),(400,1430),(555,1495),(650,1484)],
        [(95,1005),(67,1110),(55,1242),(78,1362),(162,1464),(292,1522),(430,1513),(555,1495)],
    ], 3.2)
    vertical_binding('Lower left net upright lashing', -1.345, -.201, .0085)
    horizontal_binding('Lower left net horizontal lashing', -.781, -.667, .0085)

    drape = empty('Lower right rope drape', parent=surface)
    drape['reference_corner'] = 'Lower right double rope arcs, without net lattice'
    drape['rope_arcs'] = 2
    drape_paths = [
        [(2675,1145),(2640,1235),(2550,1340),(2445,1435),(2340,1490),(2300,1487)],
        [(2677,1283),(2648,1364),(2580,1448),(2492,1498),(2425,1510),(2360,1498)],
    ]
    for index, controls in enumerate(drape_paths):
        front = [(x,-.106-.008*math.sin((x+z)*4),z)
                 for x,z in smooth_line([reference_point(point) for point in controls])]
        first, last = front[0], front[-1]
        path = [(1.300,.085,first[2]),(1.410,.085,first[2]),
                (1.414,-.025,first[2])] + front
        path += [(last[0],.035,last[2]-.004),(last[0],.085,-.712),(last[0],.085,-.635)]
        twisted(f'Lower right rope drape sweeping rope {index+1}', path, .010, drape)
        vertical_binding(f'Lower right rope drape upright lashing {index+1}',
                         1.345, first[2], .0085)
        horizontal_binding(f'Lower right rope drape horizontal lashing {index+1}',
                           last[0], -.667, .0085)

    def outline_points(start, commands):
        result = [start]
        for command in commands:
            if len(command) == 2:
                result.append(command)
            else:
                first, second, end = command
                origin = result[-1]
                for index in range(1, 13):
                    t = index / 12
                    result.append(tuple((1-t)**3*origin[k] + 3*(1-t)**2*t*first[k]
                                        + 3*(1-t)*t*t*second[k] + t**3*end[k] for k in (0, 1)))
        return result

    anchor_outline = outline_points((-4, 8), [
        (-4, 51), ((-13, 53), (-25, 47), (-28, 39)),
        (-22, 41), (-31, 28), (-39, 47), (-32, 44),
        ((-28, 61), (-13, 69), (0, 73)),
        ((14, 69), (29, 64), (36, 53)), (40, 45), (25, 49), (30, 53),
        ((24, 59), (13, 60), (4, 54)), (4, 8)])
    anchor_outline = [(x*.00365, -down*.00365) for x, down in anchor_outline]

    def make_anchor(name, position, rotation_y, attachment):
        anchor = empty(name, position, surface)
        anchor.rotation_euler.y = rotation_y
        anchor['reference_anchor'] = name
        bpy.ops.mesh.primitive_torus_add(major_radius=.0305, minor_radius=.009,
                                       major_segments=48, minor_segments=12)
        ring = bpy.context.object
        ring.rotation_euler.x = math.pi/2
        finish(ring, name + ' dark pierced ring', iron_dark, anchor)
        bpy.ops.mesh.primitive_torus_add(major_radius=.0305, minor_radius=.0065,
                                       major_segments=48, minor_segments=10)
        ring_face = bpy.context.object
        ring_face.rotation_euler.x = math.pi/2
        ring_face.location.y = -.008
        finish(ring_face, name + ' silver ring face', iron, anchor)
        for obj in [ring, ring_face]:
            for polygon in obj.data.polygons:
                polygon.use_smooth = True
        count = len(anchor_outline)
        vertices = [(x, y, z) for y in [-.025, .015] for x, z in anchor_outline]
        faces = [tuple(range(count)), tuple(range(count, count*2))]
        faces.extend((index, (index+1) % count, (index+1) % count+count, index+count)
                     for index in range(count))
        mesh = bpy.data.meshes.new(name + ' solid iron mesh')
        mesh.from_pydata(vertices, [], faces)
        mesh.update()
        body = bpy.data.objects.new(name + ' forged beveled body', mesh)
        scene.collection.objects.link(body)
        body.parent = anchor
        for material in [iron_dark, iron, iron_light]:
            mesh.materials.append(material)
        mesh.polygons[0].material_index = 1
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(mesh)
        bm.free()
        bpy.context.view_layer.objects.active = body
        modifier = body.modifiers.new('Broad forged iron bevel', 'BEVEL')
        modifier.width = .007
        modifier.segments = 2
        modifier.limit_method = 'ANGLE'
        modifier.angle_limit = math.radians(25)
        modifier.use_clamp_overlap = True
        modifier.material = 2
        bpy.ops.object.modifier_apply(modifier=modifier.name)
        modifier = body.modifiers.new('Forged face weighted normals', 'WEIGHTED_NORMAL')
        modifier.keep_sharp = True
        bpy.ops.object.modifier_apply(modifier=modifier.name)
        body['requested_bevel_width'] = .007
        body['body_thickness'] = .040
        block(name + ' wooden cross stock', (0, -.036, -.065), (.202, .047, .043), wood, anchor, .010)
        block(name + ' stock top grain', (0, -.061, -.061), (.157, .001, .004), grain_light, anchor, .001)
        for x in [-.078, .078]:
            block(name + ' cross stock iron band', (x, -.037, -.065), (.018, .052, .046),
                  iron_dark, anchor, .004)
            block(name + ' band silver face', (x, -.065, -.065), (.011, .003, .035),
                  iron, anchor, .002)
        bpy.context.view_layer.update()
        local_to_surface = surface.matrix_world.inverted() @ anchor.matrix_world
        ring_front = local_to_surface @ Vector((0, -.016, .006))
        ring_back = local_to_surface @ Vector((0, .016, .006))
        attach_x, attach_z = attachment
        points = [(attach_x, -.082, attach_z),
                  ((attach_x+ring_front.x)/2, -.128, (attach_z+ring_front.z)/2),
                  tuple(ring_front), tuple(ring_back),
                  ((attach_x+ring_back.x)/2, -.095, (attach_z+ring_back.z)/2),
                  (attach_x, -.082, attach_z)]
        twisted(name + ' threaded suspension', points, .008)
        x, y, z = points[0]
        twisted(name + ' fastening knot', [(x-.009,y-.006,z+.006), (x+.009,y-.016,z+.006),
                                           (x+.010,y-.010,z-.006), (x-.009,y-.006,z+.006)], .006)

    horizontal_binding('Upper left anchor timber loop', -1.228, .674, .011)
    make_anchor('Upper left anchor', (-1.256, -.145, .570), .30, (-1.228, .674))
    vertical_binding('Lower left anchor timber loop', -1.345, -.365, .011)
    make_anchor('Lower left anchor', (-1.270, -.145, -.463), .29, (-1.345, -.365))
    vertical_binding('Lower right anchor timber loop', 1.345, -.330, .011)
    make_anchor('Lower right anchor', (1.235, -.145, -.490), -.38, (1.345, -.330))

    bpy.context.view_layer.update()
    editable = [obj for obj in root.children_recursive if obj.type in {'MESH', 'CURVE'}]
    depsgraph = bpy.context.evaluated_depsgraph_get()
    vertices, faces, material_indices, smooth = [], [], [], []
    materials = []
    for obj in [part for part in editable if part != clear_pane]:
        evaluated = obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        offset = len(vertices)
        vertices.extend(tuple(obj.matrix_world @ vertex.co) for vertex in mesh.vertices)
        indices = []
        for material in mesh.materials:
            if material not in materials:
                materials.append(material)
            indices.append(materials.index(material))
        for polygon in mesh.polygons:
            faces.append(tuple(offset+index for index in polygon.vertices))
            material_indices.append(indices[polygon.material_index])
            smooth.append(polygon.use_smooth)
        evaluated.to_mesh_clear()
    mesh = bpy.data.meshes.new('Notice reference combined runtime geometry')
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    for material in materials:
        mesh.materials.append(material)
    for polygon, material_index, use_smooth in zip(mesh.polygons, material_indices, smooth):
        polygon.material_index = material_index
        polygon.use_smooth = use_smooth
    runtime = bpy.data.objects.new('NoticeBoardGeometry', mesh)
    scene.collection.objects.link(runtime)
    runtime.parent = root
    bpy.ops.object.select_all(action='DESELECT')
    for obj in [root, surface, runtime, clear_pane]:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = runtime
    asset.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(asset), export_format='GLB', use_selection=True,
                             use_active_scene=True, export_yup=True, export_materials='EXPORT',
                             export_cameras=False, export_lights=False, export_extras=True,
                             export_animations=False)
    # Keep the thin sheet's alpha mode explicit across Blender exporter versions.
    glb = asset.read_bytes()
    json_length = struct.unpack_from('<I', glb, 12)[0]
    document = json.loads(glb[20:20+json_length])
    pane_node = next(node for node in document['nodes'] if node.get('name') == 'ClearNoticePane')
    pane_primitives = document['meshes'][pane_node['mesh']]['primitives']
    for primitive in pane_primitives:
        material = document['materials'][primitive['material']]
        material['alphaMode'] = 'BLEND'
        material['doubleSided'] = False
        material['pbrMetallicRoughness']['baseColorFactor'][3] = .16
    encoded = json.dumps(document, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    encoded += b' ' * (-len(encoded) % 4)
    remainder = glb[20+json_length:]
    asset.write_bytes(struct.pack('<4sII', b'glTF', 2, 20+len(encoded)+len(remainder))
                      + struct.pack('<II', len(encoded), 0x4E4F534A) + encoded + remainder)
    stats = {'asset': str(asset), 'editable_parts': len(editable),
             'vertices': len(vertices) + len(clear_pane.data.vertices),
             'opaque_frame_vertices': len(vertices),
             'polygons': len(faces) + len(clear_pane.data.polygons),
             'materials': len(materials) + 1, 'runtime_meshes': 2,
             'bounds_blender': [[min(co[axis] for co in vertices), max(co[axis] for co in vertices)]
                                for axis in range(3)],
             'surface_position_blender': list(surface.location), 'surface_rotation_x': -.10,
             'frame_size': [2.80, 1.42], 'clear_face': [2.05, .80], 'text_front_depth': .001,
             'anchor_count': 3, 'net_corner_count': 3, 'rope_drape_count': 1,
             'net_layout': net_reports, 'rope_drape_arcs': 2,
             'clear_pane': {'node': clear_pane.name, 'material': clear_material.name,
                            'size': [2.63, .006, 1.30], 'front_depth': 0.0,
                            'alpha': .16, 'roughness': .14, 'ior': 1.45,
                            'specular': .5, 'alpha_mode': 'BLEND',
                            'color_srgb': 'F5F1E8', 'separate_runtime_mesh': True}}
    bpy.data.objects.remove(runtime, do_unlink=True)
    bpy.data.meshes.remove(mesh)
    bpy.ops.object.select_all(action='DESELECT')
    root.select_set(True)
    bpy.context.view_layer.objects.active = root
    scene['notice_board_build'] = json.dumps(stats, ensure_ascii=False)
    output.mkdir(parents=True, exist_ok=True)
    (output / 'notice-reference-build.json').write_text(json.dumps(stats, indent=2), encoding='utf-8')
    bpy.ops.wm.save_as_mainfile(filepath=str(output / 'Manila_Notice_Reference.blend'))
    bpy.context.window.scene = previous_scene
    print('NOTICE_REFERENCE_COMPLETE ' + json.dumps(stats, ensure_ascii=False))
    return stats


NOTICE_BOARD_RESULT = build_notice_board()
