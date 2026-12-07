"""Build editable card-back artwork in Blender, invoked through Blender MCP."""
import math
from pathlib import Path

import bpy


def build_card_back(project):
    project = Path(project)
    old = bpy.data.scenes.get('Card back artwork')
    if old:
        for obj in list(old.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.scenes.remove(old)
    scene = bpy.data.scenes.new('Card back artwork')
    bpy.context.window.scene = scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 1452
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.film_transparent = False
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'
    scene.view_settings.exposure = 0
    scene.view_settings.gamma = 1
    scene.world = bpy.data.worlds.new('Card back studio')
    scene.world.color = (.1, .1, .1)

    def pigment(name, color, variation=.025):
        values = [int(color[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in values]
        mat = bpy.data.materials.new('Back ink - ' + name)
        mat.diffuse_color = (*linear, 1)
        mat.use_nodes = True
        nodes = mat.node_tree.nodes
        nodes.clear()
        out = nodes.new('ShaderNodeOutputMaterial')
        emission = nodes.new('ShaderNodeEmission')
        noise = nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = 370
        noise.inputs['Detail'].default_value = 2
        coord = nodes.new('ShaderNodeTexCoord')
        ramp = nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].color = (*[v * (1 - variation) for v in linear], 1)
        ramp.color_ramp.elements[1].color = (*[min(1, v * (1 + variation)) for v in linear], 1)
        mat.node_tree.links.new(coord.outputs['Position'] if 'Position' in coord.outputs else coord.outputs['Generated'], noise.inputs['Vector'])
        mat.node_tree.links.new(noise.outputs['Fac'], ramp.inputs['Fac'])
        mat.node_tree.links.new(ramp.outputs['Color'], emission.inputs['Color'])
        mat.node_tree.links.new(emission.outputs[0], out.inputs['Surface'])
        return mat

    ink = pigment('deep blue outline', '40525a')
    blue = pigment('sea blue frame', '6999a6')
    light_blue = pigment('faded blue edge', 'a9c8c5')
    cream = pigment('warm paper', 'f8e7bf', .035)
    pale = pigment('paper highlight', 'f9edcf', .025)
    sand = pigment('ochre print', 'd0aa62')
    sand_dark = pigment('ochre outline', '8f744c')
    rust = pigment('muted vermilion', 'bc6654')
    rust_light = pigment('light vermilion', 'd68c66')
    navy = pigment('compass navy', '3e6475')

    def point(x, y, z):
        return ((x - 256) * .002, (363 - y) * .002, z * .0001)

    def polygon(name, points, z, material):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([point(x, y, z) for x, y in points], [], [list(reversed(range(len(points))))])
        mesh.materials.append(material)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        scene.collection.objects.link(obj)
        return obj

    def stroke(name, points, z, width, material, closed=False):
        curve = bpy.data.curves.new(name, 'CURVE')
        curve.dimensions = '3D'
        curve.resolution_u = 2
        curve.bevel_resolution = 2
        curve.bevel_depth = width * .001
        spline = curve.splines.new('POLY')
        spline.points.add(len(points) - 1)
        for index, (dest, (x, y)) in enumerate(zip(spline.points, points)):
            dest.co = (*point(x, y, z), 1)
            dest.radius = 1 + .12 * math.sin(index * .21) + .05 * math.cos(index * .47)
        spline.use_cyclic_u = closed
        curve.materials.append(material)
        obj = bpy.data.objects.new(name, curve)
        scene.collection.objects.link(obj)
        return obj

    def rectangle(x0, y0, x1, y1, radius):
        result = []
        for x, y, start in [(x1-radius, y1-radius, 0), (x0+radius, y1-radius, 90),
                            (x0+radius, y0+radius, 180), (x1-radius, y0+radius, 270)]:
            for i in range(17):
                angle = math.radians(start + i * 90 / 16)
                result.append((x + radius * math.cos(angle), y + radius * math.sin(angle)))
        return [(x + .45 * math.sin(y * .047), y + .4 * math.sin(x * .061)) for x, y in result]

    def circle(cx, cy, radius, wobble=.25):
        result = []
        for i in range(192):
            angle = math.tau * i / 192
            r = radius + wobble * math.sin(angle * 6) + wobble * .5 * math.cos(angle * 10)
            result.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))
        return result

    polygon('Full bleed paper', [(-3,-3), (515,-3), (515,729), (-3,729)], 0, cream)
    polygon('Outer printed contour', rectangle(10,10,502,716,23), 10, ink)
    polygon('Wide sea blue frame', rectangle(15,15,497,711,20), 20, blue)
    stroke('Outer light keyline', rectangle(21,21,491,705,17), 42, 2, light_blue, True)

    def bezier(p0, p1, p2, p3, steps=14):
        points = []
        for i in range(steps + 1):
            t = i / steps
            weights = ((1-t)**3, 3*(1-t)**2*t, 3*(1-t)*t*t, t**3)
            points.append(tuple(sum(w*p[axis] for w,p in zip(weights,(p0,p1,p2,p3))) for axis in (0,1)))
        return points

    # The cream opening goes around the widened corner shoulders. Short curves
    # join each shoulder to the straight frame, avoiding intersecting keylines.
    shoulder = bezier((37,0),(32,0),(32,2),(31,6))
    start_angle = math.atan2(6,31)
    radius = math.hypot(31,6)
    for i in range(1,33):
        angle = start_angle + (math.pi/2-2*start_angle)*i/32
        shoulder.append((radius*math.cos(angle),radius*math.sin(angle)))
    shoulder.extend(bezier((6,31),(2,32),(0,32),(0,37))[1:])

    def corner(cx, cy, sx, sy):
        return [(cx+sx*x,cy+sy*y) for x,y in shoulder]

    def wave_edge(depth):
        points = []
        for i in range(177):
            t = i / 176
            swell = math.sin(math.pi*5*t)**2
            points.append((80+352*t,46+depth*swell))
        return points

    wave = wave_edge(9)
    inner = wave + corner(469,46,-1,1)[1:]
    inner += list(reversed(corner(469,680,-1,-1)))
    inner += [(512-x,726-y) for x,y in wave][1:]
    inner += corner(43,680,1,-1)[1:]
    inner += list(reversed(corner(43,46,1,1)))
    polygon('Cream opening with integrated corner shoulders', inner, 40, cream)
    stroke('Continuous inner frame contour', inner, 95, 2.2, ink, True)

    # A fine crest follows the frame between the shoulders and tapers to zero.
    for side in (0,1):
        crest = []
        for i,(x,y) in enumerate(wave):
            t = i/(len(wave)-1)
            crest.append((x,y-4*math.sin(math.pi*t)**2))
        if side:
            crest = [(512-x,726-y) for x,y in crest]
        stroke(f'Wave highlight {side}', crest, 130, 1.2, light_blue)

    # The curl is a fine ink mark inside the frame shoulder, with no separate rim.
    for index,(cx,cy,sx,sy) in enumerate([(44,47,1,1),(468,47,-1,1),(468,679,-1,-1),(44,679,1,-1)]):
        path = []
        for i in range(100):
            t = i/99
            angle = -math.pi*.10 + t*math.pi*3.1
            radius = 10.5*(1-t)+1.3
            path.append((cx+sx*radius*math.cos(angle),cy+sy*radius*math.sin(angle)))
        stroke(f'Inset corner ink curl {index}',path,150,1.8,ink)

    # The little suspension ring and diagonal needle echo the reference compass.
    polygon('Compass suspension contour', circle(256,223,16,.1), 65, sand_dark)
    polygon('Compass suspension ochre', circle(256,223,13,.1), 75, sand)
    polygon('Compass suspension hole contour', circle(256,223,7,.1), 85, sand_dark)
    polygon('Compass suspension hole', circle(256,223,4.5,.1), 95, cream)
    polygon('Compass suspension neck', rectangle(250,234,262,245,2), 100, sand_dark)
    polygon('Compass outer ink', circle(256,363,126), 60, sand_dark)
    polygon('Compass ochre ring', circle(256,363,122), 70, sand)
    stroke('Compass outer light line', circle(256,363,119), 115, 2.1, pale, True)
    polygon('Compass inner outline', circle(256,363,111), 80, sand_dark)
    polygon('Compass inner paper', circle(256,363,108), 90, pale)

    for i in range(16):
        angle = math.tau * i / 16
        inner = 97 if i % 2 else 93
        path = [(256 + r * math.sin(angle), 363 - r * math.cos(angle)) for r in (inner, 102)]
        stroke(f'Compass division {i:02d}', path, 140, 1.5, sand)

    # The blue rose is printed under the red and cream compass needle.
    for i in range(8):
        angle = math.tau * i / 8
        length = 97 if i % 2 == 0 else 66
        tip = (256 + length * math.sin(angle), 363 - length * math.cos(angle))
        left = (256 + 24 * math.sin(angle-math.pi/8), 363 - 24 * math.cos(angle-math.pi/8))
        right = (256 + 24 * math.sin(angle+math.pi/8), 363 - 24 * math.cos(angle+math.pi/8))
        primary = navy
        secondary = pale
        polygon(f'Rose ray dark {i}', [(256,363),left,tip], 110+i, primary)
        polygon(f'Rose ray light {i}', [(256,363),tip,right], 110+i, secondary)
        stroke(f'Rose ray contour {i}', [left,tip,right], 190, 2.2, ink)
    needle_angle = math.radians(24)
    def needle_point(x,y):
        return (256 + x*math.cos(needle_angle)-y*math.sin(needle_angle),
                363 + x*math.sin(needle_angle)+y*math.cos(needle_angle))
    needle = [needle_point(0,-110),needle_point(20,0),needle_point(0,110),needle_point(-20,0)]
    polygon('Needle red half', [needle_point(0,0),needle[3],needle[0],needle[1]], 230, rust)
    polygon('Needle cream half', [needle_point(0,0),needle[1],needle[2],needle[3]], 230, sand)
    polygon('Needle light facet', [needle_point(0,0),needle[2],needle[3]], 235, pale)
    stroke('Needle silhouette', needle, 285, 2.4, sand_dark, True)
    stroke('Needle red light facet', [needle_point(0,-96),needle_point(11,-8)], 285, 1.7, rust_light)
    polygon('Compass hub ink', circle(256,363,11,0), 320, sand_dark)
    polygon('Compass hub ochre', circle(256,363,8,0), 330, sand)
    polygon('Compass hub pale center', circle(256,363,3,0), 340, pale)

    camera_data = bpy.data.cameras.new('Artwork orthographic camera')
    camera = bpy.data.objects.new('Artwork orthographic camera', camera_data)
    scene.collection.objects.link(camera)
    camera.location = (0,0,3)
    camera_data.type = 'ORTHO'
    camera_data.ortho_scale = 1.452
    scene.camera = camera
    output = project / 'docs/previews/card-back-20261204/card-back.png'
    scene.render.filepath = str(output)
    bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)
    bpy.ops.render.render(write_still=True)
    print('CARD_BACK_ARTWORK', len(scene.objects), str(output))
    return scene
