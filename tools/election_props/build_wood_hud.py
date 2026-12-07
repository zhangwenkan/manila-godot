"""Model the two election UI plaques in the verified Blender MCP session.

Run only through tools/blender_mcp/run_mcp.py. The cameras render transparent
ornament plates at twice the game's logical resolution, leaving text editable.
"""
import json
import math
from pathlib import Path

import bpy
from mathutils import Vector


ROOT = Path('F:/马尼拉godot/manila-godot')
ASSETS = ROOT / 'demo/tropical_harbor_3d/assets/auction'
OUTPUT = ROOT / 'docs/previews/wood-hud-20261204'
OUTPUT.mkdir(parents=True, exist_ok=True)


def pigment(name, hex_color, roughness=.67):
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in channels]
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*linear, 1)
    material.use_nodes = True
    shader = next(node for node in material.node_tree.nodes if node.type == 'BSDF_PRINCIPLED')
    shader.inputs['Base Color'].default_value = (*linear, 1)
    shader.inputs['Roughness'].default_value = roughness
    shader.inputs['Specular IOR Level'].default_value = .25
    return material


wood = pigment('Warm cedar face', '98643F')
wood_edge = pigment('Carved dark wood edge', '583C30')
wood_light = pigment('Worn endgrain', 'B47F4F')
grain_dark = pigment('Broad brown growth lines', '805334')
grain_light = pigment('Golden wood grain', 'A97447')
rope_base = pigment('Twisted flax rope', 'C8A56D', .83)
rope_shadow = pigment('Rope strand groove', '967449', .85)
rope_highlight = pigment('Pale rope fibers', 'DFC08A', .82)
iron = pigment('Soft grey forged anchor', '81838B', .52)
iron_rim = pigment('Anchor dark bevel', '46444F', .6)
iron_highlight = pigment('Anchor worn edge', 'B8B6AC', .57)


def outline_path(start, commands, steps=14):
    points = [start]
    for command in commands:
        if len(command) == 2:
            points.append(command)
        else:
            a, b, end = command
            origin = points[-1]
            for index in range(1, steps + 1):
                t = index / steps
                points.append(tuple((1-t)**3*origin[i] + 3*(1-t)**2*t*a[i]
                                    + 3*(1-t)*t*t*b[i] + t**3*end[i] for i in (0, 1)))
    return points


def solid(scene, name, points, z, depth, material, bevel=1.2, holes=()):
    curve = bpy.data.curves.new(name, 'CURVE')
    curve.dimensions = '2D'
    curve.fill_mode = 'BOTH'
    curve.extrude = depth / 2
    curve.bevel_depth = bevel
    curve.bevel_resolution = 3
    for index, loop in enumerate([points, *holes]):
        loop = list(loop)
        area = sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(loop, loop[1:]+loop[:1]))
        if (area > 0) == (index == 0):
            loop.reverse()
        spline = curve.splines.new('POLY')
        spline.points.add(len(loop)-1)
        for vertex, (x, y) in zip(spline.points, loop):
            vertex.co = (x, -y, 0, 1)
        spline.use_cyclic_u = True
    obj = bpy.data.objects.new(name, curve)
    scene.collection.objects.link(obj)
    obj.location.z = z
    curve.materials.append(material)
    return obj


def line(scene, name, points, z, radius, material):
    curve = bpy.data.curves.new(name, 'CURVE')
    curve.dimensions = '3D'
    curve.bevel_depth = radius
    curve.bevel_resolution = 3
    curve.resolution_u = 16
    spline = curve.splines.new('POLY')
    spline.points.add(len(points)-1)
    for vertex, point in zip(spline.points, points):
        x, y = point[:2]
        vertex.co = (x, -y, z + (point[2] if len(point) > 2 else 0), 1)
    obj = bpy.data.objects.new(name, curve)
    scene.collection.objects.link(obj)
    curve.materials.append(material)
    return obj


def circle(cx, cy, radius, count=64):
    return [(cx+radius*math.cos(i*math.tau/count), cy+radius*math.sin(i*math.tau/count))
            for i in range(count)]


def rope(scene, name, points, z=20, radius=3):
    # Three twisted strands follow the actual path, with narrow dark interstices.
    path = [Vector((p[0], p[1])) for p in points]
    distances = [0.0]
    for a, b in zip(path, path[1:]):
        distances.append(distances[-1] + (b-a).length)
    samples = []
    total = distances[-1]
    segment = 0
    for index in range(max(2, math.ceil(total/.8))+1):
        distance = total * index / max(2, math.ceil(total/.8))
        while segment < len(path)-2 and distances[segment+1] < distance:
            segment += 1
        direction = path[segment+1]-path[segment]
        point = path[segment].lerp(path[segment+1], (distance-distances[segment])/direction.length)
        tangent = direction.normalized()
        samples.append((point, Vector((-tangent.y, tangent.x)), distance))
    line(scene, name+' core', points, z, radius*.84, rope_shadow)
    for strand in range(3):
        strand_path = []
        for point, normal, distance in samples:
            phase = distance/(radius*3.3)*math.tau + strand*math.tau/3
            position = point + normal*(math.cos(phase)*radius*.46)
            strand_path.append((position.x, position.y, math.sin(phase)*radius*.46))
        line(scene, name+' strand '+str(strand+1), strand_path, z,
             radius*.57, rope_highlight if strand == 0 else rope_base)


def plank(scene, width, height, name):
    top, bottom = 9, height-9
    points = outline_path((20, top), [
        ((width*.22, top-1), (width*.28, top+2), (width*.40, top)),
        (width*.61, top+1), (width*.73, top-1), (width-22, top),
        ((width-9, top-1), (width-6, top+6), (width-8, top+17)),
        (width-11, top+25), (width-7, top+34),
        (width-9, bottom-13), ((width-7, bottom-3), (width-14, bottom), (width-24, bottom)),
        (width*.78, bottom-1), (width*.62, bottom+1), (width*.42, bottom),
        (width*.20, bottom-1), (26, bottom),
        ((12, bottom+2), (7, bottom-6), (10, bottom-17)),
        (14, top+33), (9, top+26), (10, top+12),
        ((9, top+5), (13, top), (20, top))])
    center = Vector((width/2, height/2))
    rim = [(center.x+(p[0]-center.x)*1.002, center.y+(p[1]-center.y)*1.065) for p in points]
    solid(scene, name+' dark edge', rim, 1, 9, wood_edge, 2)
    solid(scene, name+' rounded cedar', points, 5, 8, wood, 2.1)
    # Sparse, deliberately shaped grain strokes leave the lettering area calm.
    strokes = [
        [(30,18),(width*.19,20),(width*.28,15),(width*.42,20),(width*.59,17)],
        [(width*.57,19),(width*.70,16),(width*.85,20),(width-26,17)],
        [(25,bottom-10),(width*.13,bottom-8),(width*.25,bottom-13),(width*.37,bottom-8)],
        [(width*.40,bottom-8),(width*.59,bottom-12),(width*.75,bottom-7),(width-22,bottom-11)],
    ]
    for index, stroke in enumerate(strokes):
        # Piecewise cubic interpolation keeps strokes flowing with the board.
        smooth = [stroke[0]]
        for a,b in zip(stroke, stroke[1:]):
            smooth += outline_path(a, [((a[0]+(b[0]-a[0])*.35,a[1]),
                                       (a[0]+(b[0]-a[0])*.65,b[1]),b)])[1:]
        line(scene, name+' growth line '+str(index), smooth, 11.25, .55, grain_dark)
        line(scene, name+' grain highlight '+str(index), [(x,y+1.5) for x,y in smooth], 11.22, .35, grain_light)
    ribbons = [
        [(width*.10,31),(width*.18,27),(width*.27,31),(width*.34,29),
         (width*.26,34),(width*.18,30),(width*.10,31)],
        [(width*.34,54),(width*.45,50),(width*.55,53),(width*.63,49),
         (width*.55,56),(width*.45,53),(width*.34,54)],
        [(width*.66,32),(width*.76,28),(width*.89,33),(width*.96,30),
         (width*.90,36),(width*.76,31),(width*.66,32)],
        [(width*.09,63),(width*.17,59),(width*.25,61),(width*.31,58),
         (width*.25,64),(width*.17,62),(width*.09,63)],
    ]
    for index, ribbon in enumerate(ribbons):
        solid(scene, name+' tapered grain '+str(index), ribbon, 11.23, .02,
              grain_light if index % 2 else grain_dark, .05)
    for x in [width*.29, width*.76]:
        cut = [(x,top+1),(x+7,top+7),(x+3,top+7),(x-3,top+2)]
        solid(scene, name+' edge nick', cut, 11.22, .05, grain_dark, .15)


def anchor(scene):
    def at(points):
        # A slight lean makes the hanging iron feel attached to its rope.
        theta = math.radians(-13)
        return [(73+x*math.cos(theta)-y*math.sin(theta), 27+x*math.sin(theta)+y*math.cos(theta))
                for x,y in points]
    body = outline_path((-4,9), [
        (-4,55), ((-15,54),(-24,47),(-27,38)), (-20,39), (-31,25), (-39,42),
        (-32,40), ((-27,60),(-13,69),(0,74)),
        ((13,69),(27,60),(32,40)), (39,42), (31,25), (20,39), (27,38),
        ((24,47),(15,54),(4,55)), (4,9)])
    solid(scene,'Anchor silhouette bevel',at(body),24,6,iron_rim,2)
    solid(scene,'Anchor forged face',at(body),27.1,2,iron,1)
    solid(scene,'Anchor pierced ring',at(circle(0,0,12)),25,5,iron_rim,1.4,
          holes=[at(circle(0,0,6.3))])
    solid(scene,'Anchor ring face',at(circle(0,0,10.2)),28.3,1,iron, .7,
          holes=[at(circle(0,0,6.7))])
    highlight = outline_path((-29,45), [((-21,59),(-8,64),(-1,67))])
    line(scene,'Anchor worn lower lip',at(highlight),29.4,.75,iron_highlight)
    line(scene,'Anchor shaft edge',at([(-2,12),(-2,50)]),29.5,.55,iron_highlight)
    stock = [(-24,14),(24,14),(26,18),(25,25),(-25,25),(-26,20)]
    solid(scene,'Anchor wooden stock rim',at(stock),31,5,wood_edge,1.5)
    solid(scene,'Anchor wooden stock face',at([(-22,15),(22,15),(23,23),(-23,23)]),34,1,wood_light,.7)
    for x in [-20,18]:
        solid(scene,'Anchor stock iron binding',at([(x,14),(x+4,14),(x+4,25),(x,25)]),35,2,iron_rim,.6)
        solid(scene,'Anchor stock binding face',at([(x+.6,15),(x+3.4,15),(x+3.4,24),(x+.6,24)]),36.2,.5,iron,.3)
    rope(scene,'Anchor suspension',outline_path((35,2), [((42,11),(58,14),(70,20)),
          ((76,25),(75,30),(72,32))]),z=32,radius=3.4)


def fishing_net(scene):
    # A small draped net occupies only the far-right end of the header.
    rows, columns = 5, 4
    points = {}
    for row in range(rows+1):
        t = row/rows
        left = 1528+38*t
        right = 1591+2*t
        for column in range(columns+1):
            u = column/columns
            x = left+(right-left)*u
            y = 10+87*t+6*math.sin(math.pi*u)*math.sin(math.pi*t)
            points[row,column] = (x,y)
    for row in range(rows):
        for column in range(columns):
            for start,end in [((row,column),(row+1,column+1)),((row,column+1),(row+1,column))]:
                line(scene,'Net diamond cord', [points[start],points[end]],18,1.1,rope_base)
    for column in [0,columns]:
        rope(scene,'Net bound edge', [points[row,column] for row in range(rows+1)],19,2)
    rope(scene,'Net hem', [points[rows,column] for column in range(columns+1)],19,2)
    for row in range(1,rows):
        for column in range(1,columns):
            x,y=points[row,column]
            line(scene,'Net small knot',[(x-1.3,y-1),(x+1.3,y+1)],19,1.8,rope_highlight)
    for x in [1531,1588]:
        rope(scene,'Net lashing over beam',outline_path((x-4,2), [((x+6,12),(x+11,21),(x+13,32))]),25,2.8)


def setup_scene(name, width, height):
    scene = bpy.data.scenes.new(name)
    bpy.context.window.scene = scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.resolution_x = width*2
    scene.render.resolution_y = height*2
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.image_settings.color_depth = '8'
    scene.view_settings.view_transform = 'Standard'
    scene.world = bpy.data.worlds.new(name+' ambient')
    scene.world.use_nodes = True
    background = next(n for n in scene.world.node_tree.nodes if n.type=='BACKGROUND')
    background.inputs['Color'].default_value=(1,.94,.85,1)
    background.inputs['Strength'].default_value=.75
    camera_data=bpy.data.cameras.new(name+' orthographic')
    camera=bpy.data.objects.new(name+' camera',camera_data)
    scene.collection.objects.link(camera)
    camera.location=(width/2,-height/2,1200)
    camera_data.type='ORTHO'
    camera_data.ortho_scale=width
    camera_data.clip_end=3000
    scene.camera=camera
    light_data=bpy.data.lights.new(name+' broad daylight','AREA')
    light_data.energy=2100000
    light_data.shape='DISK'
    light_data.size=1000
    light=bpy.data.objects.new(name+' broad daylight',light_data)
    scene.collection.objects.link(light)
    light.location=(width*.35,450,850)
    light.rotation_euler=(Vector((width*.5,-height*.5,0))-light.location).to_track_quat('-Z','Y').to_euler()
    return scene


for name in ['Election header','Election footer']:
    existing=bpy.data.scenes.get(name)
    if existing:
        for obj in list(existing.objects):
            bpy.data.objects.remove(obj,do_unlink=True)
        bpy.data.scenes.remove(existing)

header=setup_scene('Election header',1600,120)
plank(header,1600,94,'Header timber')
anchor(header)
rope(header,'Left beam wrap',outline_path((108,1), [((97,25),(105,56),(118,88))]),22,3.1)
fishing_net(header)

footer=setup_scene('Election footer',1120,88)
plank(footer,1120,88,'Footer signboard')
for x in [41,1077]:
    for shift in [-5,3]:
        rope(footer,'Footer end lashing',outline_path((x+shift,4),
             [((x-8+shift,26),(x+9+shift,54),(x+shift,82))]),20,2.6)
    solid(footer,'Iron retaining pin',circle(x+18,23,3.2),13,2,iron_rim,.6)
    solid(footer,'Pin face',circle(x+18,23,2.1),14.4,1,iron,.3)

bpy.context.window.scene=header
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT/'Manila_Election_Wood_HUD.blend'))
for scene,filename in [(header,'election_header.png'),(footer,'election_footer.png')]:
    scene.render.filepath=str(ASSETS/filename)
    bpy.context.window.scene=scene
    bpy.ops.render.render(write_still=True)
    print(json.dumps({'scene':scene.name,'objects':len(scene.objects),'image':scene.render.filepath}))
bpy.context.window.scene=header
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT/'Manila_Election_Wood_HUD.blend'))
print('WOOD_HUD_COMPLETE')
