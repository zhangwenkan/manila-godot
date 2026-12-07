"""Build the reference voting box through the verified GUI Blender MCP session."""
import json
import math
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix


ROOT = Path('F:/马尼拉godot/manila-godot')
OUTPUT = ROOT / 'docs/previews/notice-reference-20261204'
ASSETS = ROOT / 'demo/tropical_harbor_3d/assets/auction'
existing = bpy.data.scenes.get('Reference voting box')
if existing:
    for obj in list(existing.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.scenes.remove(existing)
scene = bpy.data.scenes.new('Reference voting box')
bpy.context.window.scene = scene


def linear_hex(value):
    rgb = [int(value[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in rgb)


def material(name, color, roughness=.64, metal=0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*linear_hex(color), 1)
    mat.use_nodes = True
    shader = next(node for node in mat.node_tree.nodes if node.type == 'BSDF_PRINCIPLED')
    shader.inputs['Base Color'].default_value = mat.diffuse_color
    shader.inputs['Roughness'].default_value = roughness
    shader.inputs['Metallic'].default_value = metal
    shader.inputs['Specular IOR Level'].default_value = .28
    return mat


def wood_material(name, color, phase):
    mat = material(name, color, .65)
    # Long flowing colour strokes follow each timber's grain direction.
    width, height = 1024, 256
    u, v = np.meshgrid(np.linspace(0, 1, width), np.linspace(0, 1, height))
    flow = v + .015*np.sin(u*9+phase) + .009*np.sin(u*21 + v*7)
    flow += .024*np.exp(-((u-.64)/.17)**2)*np.sin((v-.4)*14)
    bands = .038*np.sin(flow*83 + phase) + .025*np.sin(flow*153 + .6*np.sin(u*8))
    fine = .012*np.sin(flow*339 + 2*np.sin(u*18))
    wash = .036*np.cos(v*6+phase) + .015*np.sin(u*5 + v*12)
    streak = .035*np.exp(-((flow-.27)/.013)**2) - .028*np.exp(-((flow-.71)/.008)**2)
    base = np.array([int(color[i:i+2], 16)/255 for i in (0, 2, 4)])
    rgb = np.clip(base[None,None,:]*(1 + bands[:,:,None] + fine[:,:,None] + wash[:,:,None] + streak[:,:,None]), 0, 1)
    pixels = np.ones((height, width, 4), dtype=np.float32)
    pixels[:,:,:3] = np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)
    image = bpy.data.images.new(name+' painted grain', width=width, height=height, alpha=False)
    image.pixels.foreach_set(pixels.ravel())
    image.filepath_raw = str(OUTPUT / (name.replace(' ', '_')+'.png'))
    image.file_format = 'PNG'
    image.save()
    image.pack()
    shader = next(node for node in mat.node_tree.nodes if node.type == 'BSDF_PRINCIPLED')
    texture = mat.node_tree.nodes.new('ShaderNodeTexImage')
    texture.image = image
    mat.node_tree.links.new(texture.outputs['Color'], shader.inputs['Base Color'])
    return mat


oak = wood_material('Vote box amber timber', 'BD7939', .3)
oak_light = wood_material('Vote box honey lid', 'CE8C47', 1.7)
oak_dark = wood_material('Vote box upright endgrain', 'AA6B35', 2.8)
shadow = material('Dark seams inside vote box', '543C2B', .85)
paper = material('Warm cream enamel', 'F1D5A1', .7)
paper_edge = material('Enamel edge shade', 'D4B57E', .72)
gold = material('Honey gold plaque rim', 'DFA23D', .48, .08)
star_gold = material('Rounded brass star', 'F5BD4D', .42, .18)
iron = material('Warm grey iron straps', '858078', .55, .18)
iron_edge = material('Iron strap edges', '66615E', .6, .12)
bolt_mat = material('Worn iron bolt domes', 'ABA296', .5, .25)
navy = material('Ship symbol blue', '536774', .72)
wave_blue = material('Painted wave blue', '5597A6', .74)
flag_blue = material('Ocean blue pennant', '386A96', .8)
flag_red = material('Warm red pennant', 'AD5035', .8)
flag_cream = material('Linen pennant', 'E5D2AD', .83)
rope_mat = material('Natural flax rope', 'C9A36C', .85)
rope_light = material('Flax strand highlight', 'E3C18A', .86)


def empty(name, location=(0, 0, 0), parent=None):
    obj = bpy.data.objects.new(name, None)
    scene.collection.objects.link(obj)
    obj.parent = parent
    obj.location = location
    return obj


root = empty('BallotBox')
body = empty('TimberBody', parent=root)
corners = empty('IronCornerStraps', parent=root)
lid = empty('SlottedLid', parent=root)


def finish(obj, name, mat, parent, bevel=0):
    obj.name = name
    obj.parent = parent
    obj.data.materials.append(mat)
    if bevel:
        modifier = obj.modifiers.new('Soft crafted edges', 'BEVEL')
        modifier.width = bevel
        modifier.segments = 3
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=modifier.name)
        normal = obj.modifiers.new('Weighted edge normals', 'WEIGHTED_NORMAL')
        bpy.ops.object.modifier_apply(modifier=normal.name)
    return obj


def timber_uv(obj, grain_axis=0, phase=0):
    mesh = obj.data
    uv = mesh.uv_layers.active or mesh.uv_layers.new(name='UVMap')
    dimensions = [max(v.co[i] for v in mesh.vertices)-min(v.co[i] for v in mesh.vertices) for i in range(3)]
    for polygon in mesh.polygons:
        normal_axis = max(range(3), key=lambda i: abs(polygon.normal[i]))
        u_axis = grain_axis if normal_axis != grain_axis else (normal_axis+1)%3
        v_axis = next(i for i in range(3) if i not in [normal_axis,u_axis])
        for loop_index in polygon.loop_indices:
            co = mesh.vertices[mesh.loops[loop_index].vertex_index].co
            uv.data[loop_index].uv = (co[u_axis]/max(.06,dimensions[u_axis])+.5+phase,
                                      co[v_axis]/max(.04,dimensions[v_axis])+.5)


def block(name, position, size, mat, parent=root, bevel=.008, grain_axis=0):
    bpy.ops.mesh.primitive_cube_add(size=1)
    obj = bpy.context.object
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.location = position
    finish(obj, name, mat, parent, bevel)
    timber_uv(obj, grain_axis, (len(scene.objects)%7)*.093)
    return obj


def cord(name, points, radius, mat=rope_mat, parent=root):
    curve = bpy.data.curves.new(name, 'CURVE')
    curve.dimensions = '3D'
    curve.bevel_depth = radius
    curve.bevel_resolution = 2
    curve.use_fill_caps = True
    spline = curve.splines.new('POLY')
    spline.points.add(len(points)-1)
    for vertex, point in zip(spline.points, points):
        vertex.co = (*point, 1)
    curve.materials.append(mat)
    obj = bpy.data.objects.new(name, curve)
    scene.collection.objects.link(obj)
    obj.parent = parent
    return obj


def rope(name, points, radius=.006, parent=root):
    points = [Vector(p) for p in points]
    lengths=[0]
    for a,b in zip(points,points[1:]):
        lengths.append(lengths[-1]+(b-a).length)
    count=max(10,math.ceil(lengths[-1]/.0025))
    paths=[[] for _ in range(3)]
    segment=0
    for i in range(count+1):
        distance=lengths[-1]*i/count
        while segment<len(points)-2 and lengths[segment+1]<distance:
            segment+=1
        tangent=(points[segment+1]-points[segment]).normalized()
        normal=tangent.cross(Vector((0,0,1)))
        if normal.length<.1:
            normal=tangent.cross(Vector((0,1,0)))
        normal.normalize()
        binormal=tangent.cross(normal).normalized()
        p=points[segment].lerp(points[segment+1],(distance-lengths[segment])/(lengths[segment+1]-lengths[segment]))
        for strand in range(3):
            phase=distance/(radius*4.3)*math.tau+strand*math.tau/3
            paths[strand].append(tuple(p+radius*.43*(normal*math.cos(phase)+binormal*math.sin(phase))))
    for i,path in enumerate(paths):
        cord(name+' strand '+str(i),path,radius*.65,rope_light if i==0 else rope_mat,parent)


def flat_shape(name, outline, thickness, mat, parent=root, front=0, bevel=.001):
    # Outline coordinates are horizontal and up. Local normal faces the viewer.
    curve=bpy.data.curves.new(name,'CURVE')
    curve.dimensions='2D'
    curve.fill_mode='BOTH'
    curve.extrude=thickness/2
    curve.bevel_depth=bevel
    curve.bevel_resolution=3
    spline=curve.splines.new('POLY')
    spline.points.add(len(outline)-1)
    for vertex,point in zip(spline.points,outline):
        vertex.co=(*point,0,1)
    spline.use_cyclic_u=True
    curve.materials.append(mat)
    obj=bpy.data.objects.new(name,curve)
    scene.collection.objects.link(obj)
    obj.parent=parent
    obj.location.y=-front
    obj.rotation_euler.x=math.pi/2
    return obj


def bolt(name, position, normal, radius=.013, parent=corners):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8)
    obj=bpy.context.object
    obj.scale=(radius,radius,radius*.34)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    obj.rotation_euler=Vector(normal).to_track_quat('Z','Y').to_euler()
    obj.location=position
    finish(obj,name,bolt_mat,parent)
    for face in obj.data.polygons:
        face.use_smooth=True
    return obj


# The body is a shallow framed timber chest, hollow below the real slot.
block('Closed wooden floor',(0,0,.041),(.76,.51,.055),oak_dark,body,.013)
for z in [.133,.249,.365]:
    for y in [-.253,.253]:
        block('Horizontal chest plank',(0,y,z),(.726,.042,.112),oak,body,.010)
    for x in [-.368,.368]:
        block('Side chest plank',(x,0,z),(.043,.49,.112),oak,body,.010,1)
for x in [-.347,.347]:
    for y in [-.244,.244]:
        block('Vertical timber corner',(x,y,.244),(.087,.080,.393),oak_dark,body,.012,2)
for y in [-.258,.258]:
    block('Bottom cross rail',(0,y,.052),(.82,.069,.083),oak_light,body,.018)
for x in [-.38,.38]:
    block('Bottom side rail',(x,0,.052),(.068,.49,.083),oak_light,body,.014,1)

# Lid boards meet around a rectangular cutout. There is no top surface under the opening.
block('Lid front plank',(0,-.18525,.449),(.84,.2095,.065),oak_light,lid,.014)
block('Lid rear plank',(0,.15775,.449),(.84,.2645,.065),oak_light,lid,.014)
for x in [-.362,.362]:
    block('Lid slot end',(x,-.025,.449),(.116,.118,.065),oak_light,lid,.010)
for y in [-.0845,.0345]:
    block('Slot long raised lip',(0,y,.483),(.625,.035,.032),gold,lid,.009)
for x in [-.305,.305]:
    block('Slot short raised lip',(x,-.025,.483),(.032,.11,.032),gold,lid,.008,1)
for y in [-.0685,.0185]:
    block('Slot dark inside wall',(0,y,.445),(.57,.012,.055),shadow,lid,.002)
flap=empty('SlotFlap',(0,.0445,.457),root)
block('Recessed slot flap',(0,-.055,-.024),(.565,.105,.012),shadow,flap,.004)

# Continuous wraparound L straps join top and vertical faces at each corner.
def corner_strap(sx,sy,upper):
    z=.476 if upper else .082
    height=.105 if upper else .08
    width=.105
    x=sx*.376
    y=sy*.247
    top_z=z+.010
    block('Iron corner top',(x,y,top_z),(.107,.103,.019),iron,corners,.007)
    block('Iron corner end',(x,sy*.297,z-height*.42),(.107,.020,height),iron,corners,.007)
    block('Iron corner side',(sx*.426,y,z-height*.42),(.020,.103,height),iron,corners,.007)
    bolt('Top corner rivet',(x,y,top_z+.011),(0,0,1))
    bolt('Front corner rivet',(x,sy*.309,z-height*.38),(0,sy,0))
    bolt('Side corner rivet',(sx*.438,y,z-height*.38),(sx,0,0))
for sx in [-1,1]:
    for sy in [-1,1]:
        corner_strap(sx,sy,True)
        corner_strap(sx,sy,False)

# Front plaque and its star-shaped opening handle.
plaque=empty('ClaimPlaque',(0,-.292,.223),root)
block('Golden plaque rim',(0,0,0),(.48,.035,.232),gold,plaque,.028)
block('Ivory vote plaque',(0,-.021,0),(.441,.014,.194),paper,plaque,.023)
claim_surface=empty('ClaimSurface',(0,-.323,.223),root)
claim_surface['clear_width']=.38
claim_surface['clear_height']=.15
for x in [-.193,.193]:
    for z in [-.074,.074]:
        bolt('Plaque screw',(x,-.031,z),(0,-1,0),.009,plaque)
latch=empty('Latch',(0,-.337,.346),root)
block('Star latch hinge',(0,.013,0),(.037,.033,.037),iron_edge,latch,.008)
outline=[]
for i in range(10):
    angle=math.pi/2+i*math.pi/5
    radius=.057 if i%2==0 else .030
    outline.append((radius*math.cos(angle),radius*math.sin(angle)))
flat_shape('Star latch bevel',outline,.019,gold,latch,.011,.004)
flat_shape('Star latch face',[(x*.91,z*.91) for x,z in outline],.009,star_gold,latch,.024,.003)

# The small sign stands on the back of the lid on two tenoned posts.
sign_supports=empty('SignSupports',parent=root)
for x in [-.235,.235]:
    block('Sign upright',(x,.255,.565),(.053,.045,.19),oak_dark,sign_supports,.008,2)
    block('Sign foot tenon',(x,.255,.486),(.083,.064,.027),oak,sign_supports,.005)
surface=empty('DisplaySurface',(0,.20,.69),root)
surface.rotation_euler.x=-.25
block('Small sign timber back',(0,.0385,0),(.69,.056,.28),oak, surface,.020)
block('Small sign cream face',(0,.0105,0),(.605,.021,.211),paper,surface,.019)
emblem=empty('DefaultEmblem',(0,.0245,0),surface)
ship=[(-.14,-.007),(-.103,-.060),(-.07,-.066),(-.018,-.056),(.036,-.058),(.084,-.045),(.139,.027),(.077,.029),(.039,-.002),(-.002,-.007),(-.021,.005)]
flat_shape('Ship silhouette',ship,.0018,navy,emblem,.027,.0008)
block('Ship cabin',(-.021,-.028,.028),(.071,.002,.051),navy,emblem,.005)
for x in [-.038,-.008]:
    block('Cabin painted window',(x,-.030,.030),(.015,.001,.016),paper,emblem,.001)
block('Ship smokestack',(-.026,-.028,.061),(.015,.002,.032),navy,emblem,.004)
wave=[]
for i in range(61):
    x=-.14+i*.28/60
    wave.append((x,-.077+.008*math.sin(i/60*math.tau*3)))
wave += [(x,z-.010) for x,z in reversed(wave)]
flat_shape('Painted blue wave',wave,.0017,wave_blue,emblem,.029,.0006)

# The short pennant garland attaches to two side eyes with the knots on the eyes.
garland=empty('SidePennants',parent=root)
for y in [-.22,.22]:
    bpy.ops.mesh.primitive_torus_add(major_radius=.010,minor_radius=.0027,major_segments=20,minor_segments=8)
    eye=bpy.context.object
    eye.location=(-.407,y,.366)
    eye.rotation_euler.y=math.pi/2
    finish(eye,'Garland iron eye',iron,garland)
path=[(-.415,-.22+i*.44/60,.366-.062*math.sin(i/60*math.pi)) for i in range(61)]
rope('Side flag cord',path,.005,garland)
for i,y in enumerate([-.145,0,.145]):
    z=.366-.062*math.sin((y+.22)/.44*math.pi)
    flag=flat_shape('Cloth pennant '+str(i),[(-.047,0),(.047,0),(0,-.120)],.003,
                    [flag_blue,flag_cream,flag_red][i],garland,0,.002)
    flag.location=(-.420,y,z-.005)
    flag.rotation_euler=(math.pi/2,0,-math.pi/2)
for y in [-.22,.22]:
    rope('Garland eye knot',[(-.414,y,.367),(-.414,y+.009,.375),(-.422,y,.379),(-.423,y-.008,.369),(-.414,y,.367)],.004,garland)

# Convert editable surfaces once, and audit the new solid parts.
for obj in list(root.children_recursive):
    if obj.type in ['CURVE','FONT']:
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.context.view_layer.objects.active=obj
        bpy.ops.object.convert(target='MESH')
topology={}
for obj in root.children_recursive:
    if obj.type!='MESH':
        continue
    bm=bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=1e-7)
    topology[obj.name]={'vertices':len(bm.verts),'non_manifold_edges':sum(not edge.is_manifold for edge in bm.edges)}
    bm.free()

bpy.ops.object.select_all(action='DESELECT')
root.select_set(True)
for obj in root.children_recursive:
    obj.select_set(True)
bpy.context.view_layer.objects.active=root
bpy.ops.export_scene.gltf(filepath=str(ASSETS/'ballot_box.glb'),export_format='GLB',use_selection=True,use_active_scene=True,
                         export_materials='EXPORT',export_yup=True)
report={'mesh_count':len(topology),'vertices':sum(p['vertices'] for p in topology.values()),
        'non_manifold_edges':sum(p['non_manifold_edges'] for p in topology.values()),'parts':topology,
        'display':list(surface.location),'latch':list(latch.location),'footprint':[.88,.62],'slot_clearance':[.57,.075]}
(OUTPUT/'vote-box-model-check.json').write_text(json.dumps(report,indent=2),encoding='utf-8')

# Presentation camera uses the completed runtime asset geometry.
ground=block('Preview ground',(0,0,-.028),(200,200,.05),material('Vote preview sand','C5B394'),None,.0)
scene.render.engine='CYCLES'
scene.cycles.samples=48
scene.cycles.use_denoising=True
scene.world=bpy.data.worlds.new('Vote box daylight')
scene.world.color=(.3,.3,.3)
scene.view_settings.view_transform='AgX'
for location,energy,size in [((-2,-3,4),380,3),((2,1,3),200,2)]:
    bpy.ops.object.light_add(type='AREA',location=location)
    lamp=bpy.context.object
    lamp.data.energy=energy
    lamp.data.size=size
    lamp.rotation_euler=(Vector((0,0,.3))-lamp.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add(location=(-1.3,-1.9,1.42))
camera=bpy.context.object
camera.rotation_euler=(Vector((0,0,.37))-camera.location).to_track_quat('-Z','Y').to_euler()
camera.data.type='ORTHO'
camera.data.ortho_scale=1.15
scene.camera=camera
scene.render.resolution_x=1400
scene.render.resolution_y=1500
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.render.filepath=str(OUTPUT/'vote-box-model.png')
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT/'Manila_Notice_Reference.blend'))
bpy.ops.render.render(write_still=True)
print('VOTE_BOX_EXPORTED',json.dumps({k:v for k,v in report.items() if k!='parts'}))
