"""Editable deck props, invoked only inside an independent Blender MCP session.

Coordinates use Blender's Z-up convention. A barrel's ``center`` is its bottom
center. A block's ``center`` is the center of its wooden body, with the pulley
axis along Y. Every public builder returns its newly created mesh objects.
"""

import math

import bmesh
import bpy
from mathutils import Vector


def _assign_uv(obj, grain_axis=None):
    """Put the longest in-plane dimension along U, the supplied wood grain axis."""
    vertices = obj.data.vertices
    minimum = Vector(tuple(min(vertex.co[axis] for vertex in vertices) for axis in range(3)))
    maximum = Vector(tuple(max(vertex.co[axis] for vertex in vertices) for axis in range(3)))
    size = maximum - minimum
    uv = obj.data.uv_layers.get("UVMap") or obj.data.uv_layers.new(name="UVMap")
    for polygon in obj.data.polygons:
        normal_axis = max(range(3), key=lambda axis: abs(polygon.normal[axis]))
        axes = [axis for axis in range(3) if axis != normal_axis]
        axes.sort(key=lambda axis: (axis == grain_axis, size[axis]), reverse=True)
        for loop_index in polygon.loop_indices:
            coordinate = vertices[obj.data.loops[loop_index].vertex_index].co
            uv.data[loop_index].uv = tuple((coordinate[axis] - minimum[axis]) /
                                          max(size[axis], 1e-9) for axis in axes)


def _mesh_object(name, vertices, faces, material, collection, smooth=False):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    mesh.materials.append(material)
    for polygon in mesh.polygons:
        polygon.use_smooth = smooth and len(polygon.vertices) == 4
    _assign_uv(obj)
    return obj


def _revolve(name, center, profile, material, collection, axis="Z", segments=48):
    """Revolve a closed (axial position, radius) cross section without poles."""
    vertices = []
    origin = Vector(center)
    for axial, radius in profile:
        for index in range(segments):
            angle = math.tau * index / segments
            point = Vector((radius * math.cos(angle), radius * math.sin(angle), axial))
            if axis == "Y":
                point = Vector((point.x, axial, point.y))
            vertices.append(origin + point)
    faces = []
    for row in range(len(profile)):
        following_row = (row + 1) % len(profile)
        for index in range(segments):
            following = (index + 1) % segments
            faces.append((row * segments + index, row * segments + following,
                          following_row * segments + following,
                          following_row * segments + index))
    return _mesh_object(name, vertices, faces, material, collection, smooth=True)


def _extrude_polygon(name, outline, lower, upper, material, collection):
    count = len(outline)
    vertices = [(x, y, z) for z in (lower, upper) for x, y in outline]
    faces = [tuple(reversed(range(count))), tuple(range(count, 2 * count))]
    faces.extend((index, (index + 1) % count, (index + 1) % count + count,
                  index + count) for index in range(count))
    obj = _mesh_object(name, vertices, faces, material, collection)
    _assign_uv(obj, grain_axis=0)
    return obj


def _circular_outline(center, radius, segments=48):
    return [(center[0] + radius * math.cos(math.tau * index / segments),
             center[1] + radius * math.sin(math.tau * index / segments))
            for index in range(segments)]


def create_barrel(name, center, radius, height, materials, collection):
    """Make a closed coopered barrel with separate staves, hoops and lid planks.

    ``center`` is the bottom center. Required material keys are ``stave`` and
    ``iron``. ``stave_light`` and ``endgrain`` fall back to ``stave``.
    """
    if radius <= 0 or height <= 0:
        raise ValueError("Barrel radius and height must be positive")
    center = Vector(center)
    stave_material = materials["stave"]
    light_material = materials.get("stave_light", stave_material)
    end_material = materials.get("endgrain", stave_material)
    wall = radius * .085
    levels = [(0.0, .80), (.035, .825), (.17, .925), (.40, .991),
              (.60, .991), (.83, .925), (.965, .825), (1.0, .80)]

    def outer_radius(fraction):
        for (lower, lower_radius), (upper, upper_radius) in zip(levels, levels[1:]):
            if fraction <= upper:
                blend = (fraction - lower) / (upper - lower)
                return radius * (lower_radius + (upper_radius - lower_radius) * blend)
        return radius * levels[-1][1]

    objects = []
    stave_widths = (1.00, .96, 1.03, 1.01, .94, 1.05, .98, 1.02, 1.00,
                    .95, 1.04, .99, 1.02, .97, 1.05, 1.00, .96, 1.03)
    arc_fractions = (0.0, .065, .5, .935, 1.0)
    arc_count = len(arc_fractions)
    stave_levels = (0.0, .008, .035, .17, .40, .60, .83,
                    .932, .941, .953, .966, .976, .992, 1.0)
    # The head seats in a shallow croze cut inside each stave. The small outer
    # chamfers expose end grain at the chine without rounding every wood joint.
    croze_depth = { .941: .012, .953: .020, .966: .020 }
    angle_start = 0.0
    for stave_index, stave_width in enumerate(stave_widths):
        angle_end = angle_start + math.tau * stave_width / sum(stave_widths)
        vertices = []
        ring_width = arc_count * 2
        face_recess = radius * (.0025 if stave_index in (3, 10, 15) else 0.0)
        for fraction in stave_levels:
            outer = outer_radius(fraction)
            end_bevel = radius * .009 if fraction in (0.0, 1.0) else 0.0
            for inner in (False, True):
                for arc_index, arc_fraction in enumerate(arc_fractions):
                    angle = angle_start + (angle_end - angle_start) * arc_fraction
                    edge_recess = radius * .005 if arc_index in (0, arc_count - 1) else 0.0
                    distance = outer - end_bevel - edge_recess - face_recess
                    if inner:
                        distance = outer - wall + radius * croze_depth.get(fraction, 0.0)
                        distance += end_bevel
                    vertices.append(center + Vector((distance * math.cos(angle),
                                                     distance * math.sin(angle),
                                                     fraction * height)))
        faces = []
        for row in range(len(stave_levels) - 1):
            base = row * ring_width
            next_base = base + ring_width
            for side in (0, arc_count):
                for arc_index in range(arc_count - 1):
                    a = base + side + arc_index
                    b = next_base + side + arc_index
                    faces.append((a, a + 1, b + 1, b))
            faces.append((base, base + arc_count, next_base + arc_count, next_base))
            faces.append((base + arc_count - 1, next_base + arc_count - 1,
                          next_base + ring_width - 1, base + ring_width - 1))
        for base in (0, (len(stave_levels) - 1) * ring_width):
            faces.append(tuple(base + index for index in range(arc_count)) +
                         tuple(base + index for index in reversed(range(arc_count, ring_width))))
        material = light_material if stave_index in (2, 7, 13) else stave_material
        obj = _mesh_object(f"{name} stave {stave_index + 1:02d}", vertices,
                           faces, material, collection)
        obj.data.materials.append(end_material)
        for polygon in obj.data.polygons[-2:]:
            polygon.material_index = 1
        _assign_uv(obj, grain_axis=2)
        objects.append(obj)
        angle_start = angle_end

    hoop_thickness = radius * .012
    joint_angle = (sum(ord(character) for character in name) % 29) * .16
    for hoop_index, (fraction, width) in enumerate(((.16, .052), (.77, .057), (.965, .033))):
        lower = fraction - width * .5
        upper = fraction + width * .5
        inner_lower = outer_radius(lower) + radius * .001
        inner_upper = outer_radius(upper) + radius * .001
        bevel = hoop_thickness * .18
        profile = [(lower * height, inner_lower),
                   (lower * height, inner_lower + hoop_thickness - bevel),
                   (lower * height + bevel, inner_lower + hoop_thickness),
                   (upper * height - bevel, inner_upper + hoop_thickness),
                   (upper * height, inner_upper + hoop_thickness - bevel),
                   (upper * height, inner_upper)]
        objects.append(_revolve(f"{name} iron hoop {hoop_index + 1}", center, profile,
                                materials["iron"], collection, segments=72))

        # One short scarfed overlap and two low rivet heads belong to each hoop.
        # The doubled iron remains inside the previous thick-hoop envelope.
        lap_angle = joint_angle + hoop_index * .57
        lap_lower = fraction - width * .44
        lap_upper = fraction + width * .44
        lap_thickness = radius * .007
        lap_inner_lower = outer_radius(lap_lower) + radius * .0007 + hoop_thickness
        lap_inner_upper = outer_radius(lap_upper) + radius * .0007 + hoop_thickness
        lap_profile = [(lap_lower * height, lap_inner_lower),
                       (lap_lower * height, lap_inner_lower + lap_thickness - bevel),
                       (lap_lower * height + bevel, lap_inner_lower + lap_thickness),
                       (lap_upper * height - bevel, lap_inner_upper + lap_thickness),
                       (lap_upper * height, lap_inner_upper + lap_thickness - bevel),
                       (lap_upper * height, lap_inner_upper)]
        vertices = []
        lap_sections = 9
        for section in range(lap_sections):
            angle = lap_angle - .12 + .24 * section / (lap_sections - 1)
            vertices.extend(center + Vector((distance * math.cos(angle),
                                              distance * math.sin(angle), axial))
                            for axial, distance in lap_profile)
        section_size = len(lap_profile)
        faces = [tuple(reversed(range(section_size))),
                 tuple((lap_sections - 1) * section_size + index
                       for index in range(section_size))]
        for section in range(lap_sections - 1):
            for index in range(section_size):
                following = (index + 1) % section_size
                base = section * section_size
                faces.append((base + index, base + following,
                              base + section_size + following,
                              base + section_size + index))
        objects.append(_mesh_object(f"{name} hoop {hoop_index + 1} overlap", vertices,
                                     faces, materials["iron"], collection, smooth=True))
        for rivet_index, offset in enumerate((-.065, .065)):
            angle = lap_angle + offset
            radial = Vector((math.cos(angle), math.sin(angle), 0))
            tangent = Vector((-math.sin(angle), math.cos(angle), 0))
            rivet_center = center + radial * (outer_radius(fraction) + radius * .0007 +
                                              hoop_thickness + lap_thickness)
            rivet_center.z += fraction * height
            vertices = []
            for depth, head_radius in ((-.001, .013), (.0005, .015), (.004, .010)):
                for index in range(12):
                    head_angle = math.tau * index / 12
                    vertices.append(rivet_center + radial * (radius * depth) +
                                    tangent * (radius * head_radius * math.cos(head_angle)) +
                                    Vector((0, 0, radius * head_radius * math.sin(head_angle))))
            faces = [tuple(reversed(range(12))), tuple(range(24, 36))]
            for row in range(2):
                for index in range(12):
                    following = (index + 1) % 12
                    base = row * 12
                    faces.append((base + index, base + following,
                                  base + 12 + following, base + 12 + index))
            objects.append(_mesh_object(f"{name} hoop {hoop_index + 1} rivet {rivet_index + 1}",
                                         vertices, faces, materials["iron"], collection,
                                         smooth=True))

    # Solid backing closes the lid under the narrow joints between its planks.
    lid_top = center.z + height * .957
    lid_radius = outer_radius(.957) - wall + radius * .021
    lid_outline = _circular_outline(center, lid_radius)
    objects.append(_extrude_polygon(f"{name} lid backing", lid_outline,
                                    lid_top - height * .036, lid_top - height * .017,
                                    end_material, collection))
    plank_edges = (-1.0, -.68, -.36, -.02, .30, .64, 1.0)
    plank_count = len(plank_edges) - 1
    seam = radius * .006
    for plank_index in range(plank_count):
        lower_y = lid_radius * plank_edges[plank_index]
        upper_y = lid_radius * plank_edges[plank_index + 1]
        lower_y += seam * .5 if plank_index > 0 else 0.0
        upper_y -= seam * .5 if plank_index < plank_count - 1 else 0.0
        # Even angle spacing keeps the two circular end planks well shaped.
        lower_angle = math.asin(max(-1.0, lower_y / lid_radius))
        upper_angle = math.asin(min(1.0, upper_y / lid_radius))
        right = []
        for step in range(7):
            angle = lower_angle + (upper_angle - lower_angle) * step / 6
            right.append((center.x + lid_radius * math.cos(angle),
                          center.y + lid_radius * math.sin(angle)))
        left = [(2 * center.x - x, y) for x, y in reversed(right)]
        outline = right + left
        # At the disc's poles both arcs share one vertex.
        outline = [point for index, point in enumerate(outline)
                   if (Vector(point) - Vector(outline[index - 1])).length > radius * 1e-6]
        objects.append(_extrude_polygon(f"{name} lid plank {plank_index + 1}", outline,
                                        lid_top - height * .017, lid_top,
                                        light_material if plank_index == 4 else stave_material,
                                        collection))
    bottom_radius = outer_radius(.04) - wall + radius * .006
    objects.append(_extrude_polygon(f"{name} closed bottom",
                                    _circular_outline(center, bottom_radius),
                                    center.z + height * .025, center.z + height * .065,
                                    end_material, collection))
    return objects


def create_rope(name, points, radius, material, collection, cyclic=False):
    """Convert a capped curve with a subtly twisted three-lobed section to mesh.

    The centerline follows the supplied polyline. Supply intermediate points for
    curved paths. Twist density and axial sampling are limited for long stays.
    """
    if radius <= 0:
        raise ValueError("Rope radius must be positive")
    path = []
    for point in points:
        coordinate = Vector(point)
        if not path or (coordinate - path[-1]).length > radius * 1e-5:
            path.append(coordinate)
    if cyclic and len(path) > 1 and (path[0] - path[-1]).length < radius * 1e-5:
        path.pop()
    if len(path) < (3 if cyclic else 2):
        raise ValueError("A rope needs distinct centerline points")
    pairs = list(zip(path, path[1:] + path[:1])) if cyclic else list(zip(path, path[1:]))
    length = sum((end - start).length for start, end in pairs)
    pitch = max(radius * 13, length / 96)
    turns = max(1, round(length / pitch)) if cyclic else length / pitch
    step_length = max(pitch / 8, length / 768)
    samples = []
    distance = 0.0
    for start, end in pairs:
        segment_length = (end - start).length
        divisions = max(1, math.ceil(segment_length / step_length))
        for index in range(divisions):
            blend = index / divisions
            samples.append((start.lerp(end, blend), distance + segment_length * blend))
        distance += segment_length
    if not cyclic:
        samples.append((path[-1], length))

    section = bpy.data.curves.new(f"{name} temporary bevel", "CURVE")
    section.dimensions = "2D"
    section_spline = section.splines.new("POLY")
    section_spline.points.add(11)
    for index, point in enumerate(section_spline.points):
        angle = math.tau * index / 12
        distance = radius * (.96 + .04 * math.cos(3 * angle))
        point.co = (distance * math.cos(angle), distance * math.sin(angle), 0, 1)
    section_spline.use_cyclic_u = True
    bevel_object = bpy.data.objects.new(f"{name} temporary bevel", section)
    collection.objects.link(bevel_object)

    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 1
    curve.twist_mode = "MINIMUM"
    curve.bevel_mode = "OBJECT"
    curve.bevel_object = bevel_object
    curve.use_fill_caps = True
    spline = curve.splines.new("POLY")
    spline.points.add(len(samples) - 1)
    spline.use_cyclic_u = cyclic
    for point, (coordinate, distance) in zip(spline.points, samples):
        point.co = (*coordinate, 1)
        point.tilt = math.tau * turns * distance / length
    curve_object = bpy.data.objects.new(f"{name} temporary centerline", curve)
    collection.objects.link(curve_object)
    bpy.context.view_layer.update()
    evaluated = curve_object.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = bpy.data.meshes.new_from_object(evaluated)
    mesh.name = name
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    bpy.data.objects.remove(curve_object, do_unlink=True)
    bpy.data.curves.remove(curve)
    bpy.data.objects.remove(bevel_object, do_unlink=True)
    bpy.data.curves.remove(section)
    mesh.materials.append(material)
    for polygon in mesh.polygons:
        polygon.use_smooth = len(polygon.vertices) == 4
    return [obj]


def _oval_cheek(name, center, half_width, half_height, depth, material, collection,
                opening=None):
    segments = 48
    bevel = depth * .18
    outer = (half_width, half_height)
    inner = opening or (half_width * .43, half_height * .57)
    layers = [(-depth * .5, bevel), (-depth * .5 + bevel, 0),
              (depth * .5 - bevel, 0), (depth * .5, bevel)]
    vertices = []
    origin = Vector(center)
    for axial, edge in layers:
        for inner_ring in (False, True):
            width, height = inner if inner_ring else outer
            inset = edge if inner_ring else -edge
            for index in range(segments):
                angle = math.tau * index / segments
                vertices.append(origin + Vector(((width + inset) * math.cos(angle), axial,
                                                 (height + inset) * math.sin(angle))))
    faces = []
    layer_size = segments * 2
    for layer in range(len(layers) - 1):
        for side in (0, segments):
            for index in range(segments):
                following = (index + 1) % segments
                a = layer * layer_size + side
                b = a + layer_size
                faces.append((a + index, a + following, b + following, b + index))
    for base in (0, (len(layers) - 1) * layer_size):
        for index in range(segments):
            following = (index + 1) % segments
            faces.append((base + index, base + following,
                          base + segments + following, base + segments + index))
    return _mesh_object(name, vertices, faces, material, collection, smooth=True)


def create_block_tackle(name, center, height, material_wood, material_iron,
                        material_rope, collection):
    """Make an oval wooden pulley block, pierced cheeks, grooved wheel and rope.

    ``height`` measures the wooden body. The running rope extends 0.35 heights
    below it and the upper attachment loop extends 0.23 heights above it.
    The pulley wheel rotates about Y, with its visible face in the XZ plane.
    """
    if height <= 0:
        raise ValueError("Block height must be positive")
    origin = Vector(center)
    objects = []
    for side in (-1, 1):
        objects.append(_oval_cheek(f"{name} wood cheek {side:+d}",
                                   origin + Vector((0, side * height * .145, 0)),
                                   height * .235, height * .5, height * .09,
                                   material_wood, collection))
        objects.append(_oval_cheek(f"{name} bored bearing bridge {side:+d}",
                                   origin + Vector((0, side * height * .145, -.035 * height)),
                                   height * .18, height * .105, height * .09,
                                   material_wood, collection,
                                   opening=(height * .040, height * .040)))
    # The two spacers connect the cheeks beyond the central opening.
    for side in (-1, 1):
        spacer_center = origin + Vector((0, 0, side * height * .385))
        outline = [(spacer_center.x + x * height, spacer_center.y + y * height)
                   for x, y in ((-.105, -.145), (.105, -.145), (.105, .145), (-.105, .145))]
        objects.append(_extrude_polygon(f"{name} bridge {side:+d}", outline,
                                        spacer_center.z - height * .055,
                                        spacer_center.z + height * .055,
                                        material_wood, collection))
    wheel_center = origin + Vector((0, 0, -.035 * height))
    wheel_profile = [(-.071, .043), (-.071, .195), (-.052, .208),
                     (-.036, .208), (-.024, .175), (.024, .175),
                     (.036, .208), (.052, .208), (.071, .195), (.071, .043)]
    objects.append(_revolve(f"{name} grooved sheave",
                            wheel_center, [(axial * height, radius * height)
                                           for axial, radius in wheel_profile],
                            material_wood, collection, axis="Y"))
    # The wheel has an actual bore and the smaller axle leaves a visible gap.
    axle_vertices = [wheel_center + Vector((height * .037 * math.cos(math.tau * index / 24),
                                            axial * height,
                                            height * .037 * math.sin(math.tau * index / 24)))
                     for axial in (-.215, .215) for index in range(24)]
    axle_faces = [tuple(reversed(range(24))), tuple(range(24, 48))]
    axle_faces.extend((index, (index + 1) % 24, (index + 1) % 24 + 24, index + 24)
                      for index in range(24))
    objects.append(_mesh_object(f"{name} iron axle", axle_vertices, axle_faces,
                                material_iron, collection, smooth=True))
    for side in (-1, 1):
        axial_center = side * height * .198
        washer_profile = [(axial_center - height * .010, height * .038),
                          (axial_center - height * .010, height * .067),
                          (axial_center + height * .010, height * .067),
                          (axial_center + height * .010, height * .038)]
        objects.append(_revolve(f"{name} axle washer {side:+d}", wheel_center,
                                washer_profile, material_iron, collection,
                                axis="Y", segments=32))

    strop = [origin + Vector((height * .252 * math.cos(math.tau * index / 64), -height * .145,
                              height * .517 * math.sin(math.tau * index / 64)))
             for index in range(64)]
    objects.extend(create_rope(f"{name} outside rope strop", strop, height * .027,
                               material_rope, collection, cyclic=True))
    running = [wheel_center + Vector((-height * .202, 0, -height * .815))]
    running.extend(wheel_center + Vector((height * .202 * math.cos(angle), 0,
                                          height * .202 * math.sin(angle)))
                   for angle in (math.pi - math.pi * index / 32 for index in range(33)))
    running.append(wheel_center + Vector((height * .202, 0, -height * .815)))
    objects.extend(create_rope(f"{name} running line", running, height * .026,
                               material_rope, collection))
    loop_center = origin + Vector((0, -height * .145, height * .60))
    loop = [loop_center + Vector((height * .072 * math.cos(math.tau * index / 32), 0,
                                  height * .13 * math.sin(math.tau * index / 32)))
            for index in range(32)]
    objects.extend(create_rope(f"{name} upper attachment eye", loop, height * .024,
                               material_rope, collection, cyclic=True))
    return objects
