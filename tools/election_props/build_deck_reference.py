"""Build the reference ship's weather deck inside the verified Blender MCP session."""
import bpy
import bmesh
import math
import json
from pathlib import Path
from mathutils import Matrix, Vector
from math import sin, cos, pi, tau, sqrt

ROOT = Path('F:/马尼拉godot/manila-godot')
OUT = ROOT / 'docs/previews/deck-coil-20261206'
ASSETS = ROOT / 'demo/tropical_harbor_3d/assets/auction'
SOURCE = OUT / 'Manila_Deck_Coil.blend'
assert Path(bpy.data.filepath) == SOURCE
scene = bpy.context.scene
bpy.context.preferences.filepaths.save_version = 0

# This source belongs to this task. Rebuild only the authored environment collections.
for old in list(bpy.data.collections):
    if old.name.startswith('Reference deck'):
        for obj in list(old.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.collections.remove(old)
for obj in list(scene.objects):
    if obj.name in {'Cube', 'Camera', 'Light'}:
        bpy.data.objects.remove(obj, do_unlink=True)

environment = bpy.data.collections.new('Reference deck | editable environment')
scene.collection.children.link(environment)
rotation = Matrix.Rotation(math.radians(-40), 4, 'Z')
components = {}

def linear(h):
    channels = [int(h[i:i+2], 16)/255 for i in (0, 2, 4)]
    return tuple(v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in channels)

def material(name, color, roughness=.76, metal=0):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    principled = next(node for node in mat.node_tree.nodes if node.type == 'BSDF_PRINCIPLED')
    principled.inputs['Base Color'].default_value = (*linear(color), 1)
    principled.inputs['Roughness'].default_value = roughness
    principled.inputs['Metallic'].default_value = metal
    principled.inputs['Specular IOR Level'].default_value = .24
    mat.diffuse_color = (*linear(color), 1)
    return mat

M = {
    'floor': material('Reference warm deck', 'a98b70'),
    'floor_light': material('Reference pale deck', 'ac8e73'),
    'floor_dark': material('Reference shaded deck', 'a5886e'),
    'wood': material('Reference oak joinery', '937252'),
    'wood_light': material('Reference worn oak edges', '9c7c59'),
    'timber': material('Reference structural timber', '755a43'),
    'stave': material('Reference cask oak', '977552'),
    'stave_light': material('Reference cask pale oak', '9d7c59'),
    'endgrain': material('Reference oak end grain', '8e6e4f'),
    'iron': material('Reference forged grey iron', '5b625b', .72, .35),
    'rope': material('Reference flax rope', 'b59b72', .84),
    'seam': material('Reference wood seams', '594a3b', .9),
    'dark': material('Reference unlit cabin interior', '2c2927', .95),
    'sea': material('sea', '6c8681', .6),
}

surface_namespace = {}
exec(compile((ROOT / 'tools/election_props/deck_weight_surface.py').read_text(encoding='utf8'),
             'deck_weight_surface.py', 'exec'), surface_namespace)
surface_report = surface_namespace['apply_wood_surfaces'](M, OUT)
(OUT / 'surface-check.json').write_text(json.dumps(surface_report,indent=2),encoding='utf8')

def add_mesh(name, verts, faces, mat, bevel=0):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    environment.objects.link(obj)
    if bevel:
        modifier = obj.modifiers.new('Soft worked edges', 'BEVEL')
        modifier.width = bevel
        modifier.segments = 2
        normals = obj.modifiers.new('Planar face normals', 'WEIGHTED_NORMAL')
        normals.keep_sharp = True
    return obj

def box(name, center, size, mat, bevel=.004, angle=0):
    x,y,z = (v/2 for v in size)
    vertices = [(-x,-y,-z),(x,-y,-z),(x,y,-z),(-x,y,-z),(-x,-y,z),(x,-y,z),(x,y,z),(-x,y,z)]
    faces = [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    obj = add_mesh(name, vertices, faces, mat, bevel)
    obj.location = center
    obj.rotation_euler.z = angle
    uv = obj.data.uv_layers.new(name='UVMap')
    offset = (sum((index+1)*ord(char) for index,char in enumerate(name)) % 149) / 149
    for face in obj.data.polygons:
        normal = face.normal
        axes = (0,1) if abs(normal.z)>.5 else ((0,2) if abs(normal.y)>.5 else (1,2))
        if size[axes[0]] < size[axes[1]]:
            axes = axes[::-1]
        for loop_index in face.loop_indices:
            co = obj.data.vertices[obj.data.loops[loop_index].vertex_index].co
            uv.data[loop_index].uv = (.5+co[axes[0]]/size[axes[0]]+offset,
                                       .5+co[axes[1]]/size[axes[1]]+offset*.63)
    return obj

def beam(name, start, end, width, depth, mat, bevel=.004):
    a,b = Vector(start),Vector(end)
    obj = box(name, (a+b)*.5, (width,depth,(b-a).length), mat, bevel)
    obj.rotation_euler = (b-a).to_track_quat('Z','Y').to_euler()
    return obj

def cylinder(name, center, radius, depth, mat, segments=32):
    vertices = [(radius*cos(tau*i/segments),radius*sin(tau*i/segments),z) for z in [-depth/2,depth/2] for i in range(segments)]
    faces = [tuple(reversed(range(segments))),tuple(range(segments,2*segments))]
    faces += [(i,(i+1)%segments,(i+1)%segments+segments,i+segments) for i in range(segments)]
    obj = add_mesh(name, vertices, faces, mat, min(.008,depth*.1))
    obj.location = center
    uv = obj.data.uv_layers.new(name='UVMap')
    for face in obj.data.polygons:
        for loop_index in face.loop_indices:
            co=obj.data.vertices[obj.data.loops[loop_index].vertex_index].co
            uv.data[loop_index].uv=(.5+co.x/(radius*2),.5+co.y/(radius*2))
    for face in obj.data.polygons[2:]:
        face.use_smooth = True
    return obj

def rope(name, points, radius=.025, cyclic=False):
    curve = bpy.data.curves.new(name,'CURVE')
    curve.dimensions = '3D'
    curve.resolution_u = 3
    curve.bevel_depth = radius
    curve.bevel_resolution = 2
    curve.use_fill_caps = True
    spline = curve.splines.new('POLY')
    spline.points.add(len(points)-1)
    for point, co in zip(spline.points, points):
        point.co = (*co,1)
    spline.use_cyclic_u = cyclic
    curve.materials.append(M['rope'])
    obj=bpy.data.objects.new(name,curve)
    environment.objects.link(obj)
    return obj

def circle_rope(name, center, radius, thickness=.026, turns=1, pitch=0):
    return rope(name,[(center[0]+radius*cos(a),center[1]+radius*sin(a),center[2]+pitch*a/tau) for a in [tau*turns*i/(48*turns) for i in range(48*turns+1)]],thickness)

def rail(name, a, b, height=1.04, spacing=.69, base_z=-.015, post_offsets=None):
    start,end=Vector(a),Vector(b)
    count=math.ceil((end-start).length/spacing)
    midpoint=(start+end)*.5
    heading=math.atan2(end.y-start.y,end.x-start.x)
    box(name+' continuous cap',(midpoint.x,midpoint.y,base_z+height),
        ((end-start).length+.15,.205,.105),M['wood_light'],.003,heading)
    box(name+' lower bulwark',(midpoint.x,midpoint.y,base_z+.15),
        ((end-start).length+.15,.24,.14),M['wood'],.003,heading)
    for index in range(count+1):
        p=start.lerp(end,index/count)
        p += (end-start).normalized() * (post_offsets or {}).get(index, 0)
        box(name+' square post %02d'%index,(p.x,p.y,base_z+.495),(.15,.16,1.03),M['timber'],.003)
        if index % 4 == 1:
            direction=(end-start).normalized()
            knee_start=Vector((p.x,p.y,base_z+.28))
            knee_end=Vector((p.x,p.y,base_z+.035))+direction*.28
            beam(name+' seated timber knee %02d'%index,knee_start,knee_end,.095,.105,M['timber'],.003)

# Complete continuous deck, its top matches the existing characters' supporting surface.
floor_z = -.015
for row in range(30):
    y = -3.9+(row+.5)*.26
    start = -7.8
    step = 0
    while start < 7.8:
        length = min(2.2 + ((row+step)%3)*.24, 7.8-start)
        if step == 0:
            length = 1.0 + (row%3)*.64
        key = ['floor','floor_light','floor','floor_dark','floor'][((row*7+step*3)%5)]
        box('Deck plank %02d %02d'%(row,step),(start+length/2,y,floor_z-.067),(length-.007,.253,.134),M[key],.0015)
        if step:
            box('Deck plank end caulking %02d %02d'%(row,step),
                (start,y,floor_z-.006),(.007,.253,.006),M['seam'],0)
        for dx in [.065,length-.065]:
            for dy in [-.075,.075]:
                cylinder('Flush deck treenail',(start+dx,y+dy,floor_z-.0015),.008,.003,M['endgrain'],12)
        start += length
        step += 1
    if row:
        box('Deck plank longitudinal caulking %02d'%row,
            (0,y-.13,floor_z-.006),(15.6,.007,.006),M['seam'],0)

# High quarterdeck supported by a real boarded bulkhead with a clear companion doorway.
face_u=-4.85
platform_z=2.06
door_v=-.25
door_w=1.05
for index in range(31):
    v=-3.9+(index+.5)*.252
    in_door=abs(v-door_v)<door_w/2+.03
    if not in_door:
        box('Cabin vertical oak board %02d'%index,(face_u+.015,v,1.00),(.065,.249,2.03),M['wood'],.002)
    else:
        box('Cabin board over doorway %02d'%index,(face_u+.015,v,1.985),(.065,.249,.10),M['wood'],.002)
for v in [-3.87,-1.38,.68,3.85]:
    box('Bulkhead load bearing post',(face_u+.045,v,1.0),(.22,.24,2.1),M['timber'],.003)
for v in [door_v-door_w/2-.105,door_v+door_w/2+.105]:
    box('Companion doorway thick jamb',(face_u+.055,v,.975),(.25,.21,1.97),M['timber'],.003)
box('Companion doorway lintel',(face_u+.055,door_v,1.99),(.25,door_w+.50,.23),M['timber'],.003)
box('Companion doorway threshold',(face_u+.035,door_v,.018),(.31,door_w+.12,.066),M['wood'],.008)
box('Shadowed cabin rear wall',(-6.9,door_v,.91),(.12,2.0,1.88),M['dark'])
for v in [door_v-.75,door_v+.75]:
    box('Cabin inner return',(-5.9,v,.95),(2.1,.12,1.92),M['timber'],.008)
box('Cabin dark floor',(-5.9,door_v,-.03),(2.1,1.6,.10),M['timber'],.006)
box('Quarterdeck fascia',(face_u-.015,0,platform_z),(.30,7.9,.30),M['timber'],.003)
for side_start,side_end in [(-3.9,door_v-door_w/2-.16),(door_v+door_w/2+.16,3.9)]:
    box('Bulkhead continuous lower sill',(face_u+.01,(side_start+side_end)/2,.065),
        (.20,side_end-side_start,.16),M['timber'],.003)
for v,direction in [(-3.87,1),(-1.38,-1),(.68,1),(3.85,-1)]:
    beam('Bulkhead housed beam knee',(face_u+.05,v,1.60),
         (face_u+.05,v+direction*.32,1.96),.14,.14,M['timber'],.003)
for v in [-3.87,-1.38,.68,3.85]:
    for z in [.20,1.85]:
        peg=cylinder('Bulkhead recessed oak fixing',(face_u+.158,v,z),.019,.005,M['endgrain'],12)
        peg.rotation_euler.y=pi/2
for row in range(30):
    v=-3.9+(row+.5)*.26
    box('Upper deck plank %02d'%row,(-6.25,v,platform_z+.07),(2.58,.256,.13),M['floor'],.002)
rail('Upper deck side',(-7.4,3.86,0),(-4.98,3.86,0),base_z=platform_z+.135)
rail('Upper deck front',(-4.98,-2.43,0),(-4.98,1.00,0),base_z=platform_z+.135)

def stair(name, v, width, start_u):
    steps=10
    run=(start_u-face_u)/steps
    rise=(platform_z+.135-floor_z)/steps
    for index in range(steps):
        u=start_u-(index+.5)*run
        top=floor_z+(index+1)*rise
        # A shallow worn nose belongs to the tread, with its ends housed in the side boards.
        vertices=[]
        sections=8
        for section in range(sections+1):
            across=section/sections
            wear=sin(pi*across)**4
            y=v+(across-.5)*width
            front=u+run/2+.014-.006*wear
            vertices.extend([(u-run/2-.006,y,top-.062),(front,y,top-.062),
                             (front,y,top-.004*wear),(u-run/2-.006,y,top)])
        faces=[(3,2,1,0),tuple(range(sections*4,sections*4+4))]
        for section in range(sections):
            for corner in range(4):
                following=(corner+1)%4
                faces.append((section*4+corner,section*4+following,
                              (section+1)*4+following,(section+1)*4+corner))
        tread=add_mesh(name+' tread %02d'%index,vertices,faces,M['wood_light'],.0025)
        uv=tread.data.uv_layers.new(name='UVMap')
        for polygon in tread.data.polygons:
            for loop_index in polygon.loop_indices:
                co=tread.data.vertices[tread.data.loops[loop_index].vertex_index].co
                uv.data[loop_index].uv=((co.y-v)/width+.5+index*.173,(co.x-u)/run+.5)
        box(name+' recessed riser %02d'%index,
            (start_u-index*run-.031,v,top-rise/2-.025),(.028,width-.04,rise-.045),M['wood'],.002)
        for side in [-1,1]:
            cylinder(name+' flush peg',(u,v+side*(width/2-.08),top-.0015),.009,.003,M['endgrain'],12)
    for side in [-1,1]:
        y=v+side*(width/2+.045)
        outline=[(start_u+.015,floor_z),(start_u+.015,floor_z+.16),
                 (face_u+.035,platform_z+.135),(face_u+.035,platform_z-.15),
                 (start_u-.31,floor_z)]
        vertices=[(x,y+dy,z) for dy in [-.065,.065] for x,z in outline]
        n=len(outline)
        faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]
        faces.extend((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))
        stringer=add_mesh(name+' housed side stringer',vertices,faces,M['timber'],.003)
        box(name+' low foot stop',(start_u+.055,y,floor_z+.031),
            (.105,.18,.062),M['timber'],.002)
        uv=stringer.data.uv_layers.new(name='UVMap')
        for polygon in stringer.data.polygons:
            for loop_index in polygon.loop_indices:
                co=stringer.data.vertices[stringer.data.loops[loop_index].vertex_index].co
                along=(start_u-co.x)/(start_u-face_u)
                uv.data[loop_index].uv=(along,(co.z-floor_z-along*(platform_z+.135-floor_z))/.34)
        for end_u,end_z in [(start_u-.16,floor_z+.11),(face_u+.12,platform_z-.02)]:
            peg=cylinder(name+' stringer housed fixing',(end_u,y+side*.067,end_z),.022,.006,M['endgrain'],12)
            peg.rotation_euler.x=pi/2
    components[name]={'foot':[start_u,v,floor_z],'top':[face_u,v,platform_z+.135],'steps':steps,'width':width}

stair('Aft right staircase',1.67,1.17,-2.35)
stair('Port staircase',-3.08,1.12,-2.25)

# Mainmast has broad worked faces and a wedged, iron-bound deck seating.
mast=(-3.10,-.20)
profile=[(-.015,.292),(.35,.283),(1.9,.250),(3.0,.228),(5.8,.210),(10.2,.170)]
hewn_angles=[-1.45,.52,2.52]
cut_ratio=.962
cut_half_angle=math.acos(cut_ratio)
angles=sorted(set([tau*i/64 for i in range(64)] +
                  [(angle+side*cut_half_angle)%tau for angle in hewn_angles for side in [-1,1]]))
section_size=len(angles)
verts=[]
cut_ids=[]
for z,radius in profile:
    for angle in angles:
        radial=Vector((radius*cos(angle),radius*sin(angle)))
        cuts=[]
        for cut_id,cut_angle in enumerate(hewn_angles):
            normal=Vector((cos(cut_angle),sin(cut_angle)))
            distance=radial.dot(normal)-radius*cut_ratio
            if distance>=-1e-8:
                radial-=normal*max(0,distance)
                cuts.append(cut_id)
        verts.append((mast[0]+radial.x,mast[1]+radial.y,z))
        cut_ids.append(cuts)
faces=[tuple(reversed(range(section_size))),
       tuple(range((len(profile)-1)*section_size,len(profile)*section_size))]
for level in range(len(profile)-1):
    faces.extend((level*section_size+i,level*section_size+(i+1)%section_size,
                  (level+1)*section_size+(i+1)%section_size,(level+1)*section_size+i)
                 for i in range(section_size))
mast_obj=add_mesh('Mainmast tapered timber',verts,faces,M['wood'])
mast_uv=mast_obj.data.uv_layers.new(name='UVMap')
for polygon in mast_obj.data.polygons:
    shared_cuts=set(cut_ids[polygon.vertices[0]])
    for vertex_index in polygon.vertices:
        shared_cuts.intersection_update(cut_ids[vertex_index])
    polygon.use_smooth=polygon.index>=2 and not shared_cuts
    for index in polygon.loop_indices:
        co=mast_obj.data.vertices[mast_obj.data.loops[index].vertex_index].co
        mast_uv.data[index].uv=(co.z/3.0,(math.atan2(co.y-mast[1],co.x-mast[0])+pi)/tau)
for index in range(10):
    angle=tau*index/10
    wedge_vertices=[]
    for z,inner,outer in [(floor_z,.289,.385),(.205,.279,.322)]:
        for radius in [inner,outer]:
            for edge in [-1,1]:
                a=angle+edge*(pi/10-.006)
                wedge_vertices.append((mast[0]+radius*cos(a),mast[1]+radius*sin(a),z))
    wedge=add_mesh('Mainmast seated hardwood wedge %02d'%index,wedge_vertices,
                   [(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)],
                   M['timber'],.0015)
    uv=wedge.data.uv_layers.new(name='UVMap')
    for polygon in wedge.data.polygons:
        for loop_index in polygon.loop_indices:
            co=wedge.data.vertices[wedge.data.loops[loop_index].vertex_index].co
            uv.data[loop_index].uv=(co.z/.22,(math.atan2(co.y-mast[1],co.x-mast[0])-angle)/.62)

# The hoop follows the ten-sided wedge envelope, so its inside bears on each block.
hoop_vertices=[]
for z in [.065,.111]:
    radius=.385-(z-floor_z)/(.205-floor_z)*(.385-.322)
    for offset in [.0005,.006]:
        for index in range(10):
            angle=tau*(index+.5)/10
            hoop_vertices.append((mast[0]+(radius+offset)*cos(angle),
                                  mast[1]+(radius+offset)*sin(angle),z))
hoop_faces=[]
for index in range(10):
    following=(index+1)%10
    hoop_faces.extend([(index,following,following+20,index+20),
                       (index+10,index+30,following+30,following+10),
                       (index,index+10,following+10,following),
                       (index+20,following+20,following+30,index+30)])
add_mesh('Mainmast fitted heel iron hoop',hoop_vertices,hoop_faces,M['iron'],.0007)

def mast_radius(z):
    for (lower,r0),(upper,r1) in zip(profile,profile[1:]):
        if z<=upper:
            return r0+(r1-r0)*(z-lower)/(upper-lower)
    return profile[-1][1]

# One continuous laid rope, with an actual tucked crossing and two gravity tails.
mast_rope_path = ROOT / 'tools/election_props/build_mast_rope.py'
mast_rope_namespace = {}
exec(compile(mast_rope_path.read_text(encoding='utf8'), str(mast_rope_path), 'exec'), mast_rope_namespace)
mast_rope_namespace['build_mast_rope'](environment, OUT, rotated=False)

rail('Starboard after rail',(-4.85,3.84,0),(7.6,3.84,0),post_offsets={9:.24})
rail('Port foreground rail',(-7.6,-3.84,0),(7.6,-3.84,0))
rail('Forward return rail',(3.65,.20,0),(3.65,3.84,0))
rope('Forward passage hanging rope',[(3.65,.20,1.04),(3.15,-1.30,.76),(2.45,-3.84,1.02)],.025)

# Curved loose lines have a real return to the rigging or a clear resting coil.
for name,u,v,r in [('Port coil',-2.4,-2.65,.20)]:
    points=[]
    for i in range(241):
        a=tau*4*i/240
        radius=.09+(r-.09)*i/240
        points.append((u+radius*cos(a),v+.85*radius*sin(a),.011))
    rope(name,points,.021)
coil_path = ROOT / 'tools/election_props/build_deck_coil.py'
coil_namespace = {}
exec(compile(coil_path.read_text(encoding='utf8'), str(coil_path), 'exec'), coil_namespace)
coil_namespace['build_deck_coil'](environment, OUT, rotated=False)
rope('Starboard trailing deck line',[(3.0,3.62,1.05),(2.97,3.56,.38),(3.2,3.34,.03),(3.65,3.2,.015),(3.9,3.42,.015),(3.62,3.59,.015),(3.32,3.3,.015),(3.76,2.95,.015),(4.13,3.10,.015)],.023)

# Sea stays a separate surface so the existing game shader supplies its motion.
box('Sea surface',(0,0,-.65),(170,170,.08),M['sea'],0)

components['mainmast']={'center':list(mast),'height':10.2,'shaft_base_radius':.292,
                        'heel_wedge_radius':.385,'longitudinal_hewn_faces':3,
                        'radius_at_3m':.228,'heel_hoop_z':[.065,.111]}
components['cabin']={'front':face_u,'door_center':door_v,'door_width':door_w,'upper_deck_height':platform_z+.135}
bpy.app.driver_namespace['deck_reference'] = globals()
print('REFERENCE_ARCHITECTURE_READY',len(environment.objects))
