"""Build the jade front in the guarded, independent Blender MCP session."""
import json
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector, noise

ROOT = Path(r'F:/马尼拉godot/manila-godot')
OUTPUT = ROOT / 'docs/previews/jade-card-relief-20261204'
ASSETS = ROOT / 'demo/tropical_harbor_3d/assets/auction'
WIDTH, LENGTH = .23, .326
scene = bpy.data.scenes['Cargo cards']
bpy.context.window.scene = scene

# Reuse the established closed-contour construction functions without executing
# the anchor builder's scene mutations or export steps.
import ast
source = ast.parse((ROOT / 'tools/election_props/build_anchor_card.py').read_text(encoding='utf-8'))
functions = [node for node in source.body if isinstance(node, ast.FunctionDef)]
exec(compile(ast.Module(body=functions, type_ignores=[]), '<card contour helpers>', 'exec'))


def coordinates(point):
    return ((point[0]-117)/1304*WIDTH-WIDTH/2,
            LENGTH/2-(point[1]-114)/1825*LENGTH)


old = bpy.data.objects.get('CardJadeFront')
if old:
    for obj in list(old.children):
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.objects.remove(old, do_unlink=True)
jade_front = group('CardJadeFront')

paper = pigment('jade warm paper', 'F4E8C9', .79)
panel = pigment('jade recessed pale panel', 'DFE5B8', .78)
header = pigment('jade header', 'B5CE8E', .73)
forest = pigment('jade deep frame', '305C47', .64)
frame_light = pigment('jade frame bevel', '65906B', .62)
motif = pigment('jade faint inner motifs', 'B0C894', .76)
light = pigment('jade ornament inlay', 'D7E5A3', .65)
outline = pigment('jade stone contour', '315B44', .57)
stone = pigment('jade soft polished surface', 'FFFFFF', .42)
stone_shader = next(n for n in stone.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
stone_shader.inputs['Specular IOR Level'].default_value = .3
color_node = stone.node_tree.nodes.new('ShaderNodeVertexColor')
color_node.layer_name = 'Jade pigment'
stone.node_tree.links.new(color_node.outputs['Color'], stone_shader.inputs['Base Color'])


def jade_pigment(obj, strength=1.0):
    """Broad pigment variation, with smooth geometric normals carrying highlights."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(stone)
    while mesh.color_attributes:
        mesh.color_attributes.remove(mesh.color_attributes[0])
    attribute = mesh.color_attributes.new(name='Jade pigment', type='FLOAT_COLOR', domain='POINT')
    mesh.color_attributes.active_color = attribute
    def linear(value):
        return value/12.92 if value <= .04045 else ((value+.055)/1.055)**2.4
    deep = Vector((.16,.40,.29))
    middle = Vector((.31,.60,.40))
    pale = Vector((.57,.76,.49))
    bounds_min = Vector(tuple(min(v.co[i] for v in mesh.vertices) for i in range(3)))
    bounds_max = Vector(tuple(max(v.co[i] for v in mesh.vertices) for i in range(3)))
    bounds_span = bounds_max-bounds_min
    for vertex in mesh.vertices:
        p = obj.matrix_world @ vertex.co
        q = Vector((p.x*86+3.4, p.y*86-1.7, p.x*19+p.y*13))
        n = noise.noise_vector(q)[0]*.8 + noise.noise_vector(q*2.3)[1]*.2
        t = max(0.0, min(1.0, .57+n*.65))
        rgb = deep.lerp(middle, t*2) if t < .5 else middle.lerp(pale, (t-.5)*2)
        u = (vertex.co.x-bounds_min.x)/max(.0001,bounds_span.x)
        v = (vertex.co.y-bounds_min.y)/max(.0001,bounds_span.y)
        # Pale mineral seams run across the carved stone, with broad cloudy
        # edges. Their color is independent of the moving specular highlight.
        seam = abs(math.sin((u*1.25-v*.85+noise.noise_vector(q*.7)[2]*.2)*math.pi*2.5))
        seam_weight = max(0,1-seam/.22)**1.5*.26
        cloud = max(0,(noise.noise_vector(q*1.5)[1]-.10))*.55
        rgb = rgb.lerp(Vector((.76,.84,.60)),min(.36,seam_weight+cloud))
        if 'block' in obj.name:
            rgb = rgb.lerp(Vector((.58,.77,.57)),.18)
        elif 'pebble' in obj.name:
            rgb = rgb.lerp(Vector((.57,.72,.42)),.15)
        rgb *= strength
        attribute.data[vertex.index].color = (*[linear(v) for v in rgb], 1)
    mesh.update()


def stone_solid(name, points, bottom, top, groove):
    # Concentric rows follow the carved silhouette and form a continuous dome.
    # Sampling the whole surface prevents the long interpolated pigment bands
    # produced by a triangulated flat curve cap.
    center = Vector((sum(p[0] for p in points)/len(points),sum(p[1] for p in points)/len(points)))
    vertices, faces, pigment_scale = [], [], []
    rows, count = 28, len(points)
    def groove_distance(p):
        distance = 1e9
        for a,b in zip(groove,groove[1:]):
            a,b = Vector(a),Vector(b)
            ab = b-a
            t = max(0,min(1,(p-a).dot(ab)/ab.length_squared))
            distance = min(distance,(p-a-ab*t).length)
        return distance
    for row in range(rows):
        t = 1-row/rows
        for point in points:
            p = center.lerp(Vector(point),t)
            channel = math.exp(-(groove_distance(p)/8)**2)
            z = bottom+(top-bottom)*max(0,1-t*t)**.63-.00085*channel*(1-t**6)
            vertices.append((*coordinates(p),z))
            pigment_scale.append((.55+.45*math.sin(math.pi*(1-t)/2)**.35)*(1-.25*channel))
    center_id = len(vertices)
    vertices.append((*coordinates(center),top))
    pigment_scale.append(1)
    bottom_id = len(vertices)
    vertices.append((*coordinates(center),bottom))
    pigment_scale.append(.55)
    for row in range(rows-1):
        for col in range(count):
            n = (col+1)%count
            faces.append((row*count+col,row*count+n,(row+1)*count+n,(row+1)*count+col))
    for col in range(count):
        n = (col+1)%count
        faces.append(((rows-1)*count+col,(rows-1)*count+n,center_id))
        faces.append((n,col,bottom_id))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices,[],faces)
    obj = bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(obj)
    obj.parent = jade_front
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    jade_pigment(obj)
    colors = mesh.color_attributes['Jade pigment']
    for index,factor in enumerate(pigment_scale):
        rgba = colors.data[index].color
        colors.data[index].color = (rgba[0]*factor,rgba[1]*factor,rgba[2]*factor,1)
    return obj


def frame_ribbon(name, points, width, z, mat=forest, closed=False):
    if closed:
        return ribbon(name, points, width, z, mat, jade_front, closed=True)
    left, right = [], []
    for i,point in enumerate(points):
        previous = Vector(points[max(0,i-1)])
        following = Vector(points[min(len(points)-1,i+1)])
        current = Vector(point)
        before = (current-previous).normalized() if i else (following-current).normalized()
        after = (following-current).normalized() if i<len(points)-1 else before
        normal_before = Vector((-before.y,before.x))
        normal_after = Vector((-after.y,after.x))
        average = (normal_before+normal_after).normalized()
        offset = average*(width/2)/max(.3,average.dot(normal_before))
        left.append(tuple(current+offset))
        right.append(tuple(current-offset))
    return solid(name,left+right[::-1],z,z+.00014,mat,bevel=.000025,parent=jade_front)


# Recessed card panels and a continuous frame with stepped corner shoulders.
solid('Jade ivory face', rounded_rect(120,117,1418,1936,85), .00273,.00296,
      paper, bevel=.00004, parent=jade_front)
solid('Jade header and footer field', rounded_rect(182,180,1355,1875,43), .00295,.00308,
      header, bevel=.000025, parent=jade_front)
solid('Jade recessed picture panel', rounded_rect(280,426,1256,1652,7), .00305,.00319,
      panel, bevel=.000025, parent=jade_front)
frame_ribbon('Jade outer continuous frame', rounded_rect(190,187,1347,1868,34),
             17,.00320,forest,True)
frame_ribbon('Jade inner picture frame', rounded_rect(270,427,1266,1651,12),
             21,.00323,forest,True)
for x in (255,1281):
    solid('Jade broad side band', rounded_rect(x-18,300,x+18,1767,8),
          .00318,.00347,forest,bevel=.00006,parent=jade_front)

scroll = [(315,194),(315,301),(235,301),(235,247),(277,247),(277,272)]
shoulder = [(313,210),(223,210),(211,225),(195,225),(195,336),
            (284,336),(284,316),(316,316)]
for sx,sy,label in [(1,1,'upper left'),(-1,1,'upper right'),(1,-1,'lower left'),(-1,-1,'lower right')]:
    def mirror(points):
        return [(x if sx>0 else 1536-x, y if sy>0 else 2058-y) for x,y in points]
    solid('Jade shoulder '+label, mirror(shoulder), .00325,.00374,
          forest,bevel=.00009,parent=jade_front)
    frame_ribbon('Jade corner meander '+label,mirror(scroll),18,.00375,light)

temple = [(653,360),(653,333),(682,333),(692,295),(714,295),(727,275),
          (745,278),(767,246),(791,278),(808,275),(822,295),(842,295),
          (852,333),(880,333),(880,360)]
arch = curve_path((718,353), [(723,318),((726,305),(743,304),(750,303)),
    ((750,289),(779,288),(783,303)),((803,304),(813,308),(816,320)),(821,353)])
for lower in (False,True):
    offset = 1454 if lower else 0
    solid('Jade temple footer' if lower else 'Jade temple header',
          [(x,y+offset) for x,y in temple],.00310,.00342,forest,bevel=.00005,parent=jade_front)
    frame_ribbon('Jade temple arch',[(x,y+offset) for x,y in arch],16,.00344,light)
    for x in (478,591,942,1055):
        points = [(x-22,306+offset),(x-8,306+offset),(x-8,292+offset),
                  (x+8,292+offset),(x+8,306+offset),(x+22,306+offset),
                  (x+22,322+offset),(x+8,322+offset),(x+8,336+offset),
                  (x-8,336+offset),(x-8,322+offset),(x-22,322+offset)]
        solid('Jade four petal symbol',points,.00310,.00340,forest,bevel=.00007,parent=jade_front)

inner_scroll = [(526,486),(459,486),(459,512),(438,512)]
inner_meander = [(343,640),(343,574),(407,574),(407,489),(340,489),(340,539),(376,539),(376,516)]
for sx,sy in [(1,1),(-1,1),(1,-1),(-1,-1)]:
    for points in (inner_scroll,inner_meander):
        reflected = [(x if sx>0 else 1536-x,y if sy>0 else 2080-y) for x,y in points]
        frame_ribbon('Jade recessed corner motif',reflected,16,.00321,motif)
    for x,y in [(560,505),(601,486),(435,587),(400,612)]:
        cx = x if sx>0 else 1536-x
        cy = y if sy>0 else 2080-y
        solid('Jade tiny square',rounded_rect(cx-6,cy-6,cx+6,cy+6,2),
              .00319,.00327,motif,bevel=.00002,parent=jade_front)
for x in (240,1296):
    for y in (875,1225):
        for dx,dy in [(0,-15),(-15,0),(15,0),(0,15)]:
            solid('Jade side inlay',circle(x+dx,y+dy,6,20),.00348,.00363,light,
                  bevel=.000025,parent=jade_front)

# Rear curl and the small cloud on the right. The internal spiral is a shallow
# carved channel between the body and an inset highlight lip.
cloud = curve_path((875,1079), [((880,1006),(952,971),(986,943)),
    ((1033,899),(1112,916),(1120,952)),((1132,994),(1085,1018),(1064,1031)),
    ((1130,1032),(1180,1100),(1197,1151)),((1227,1215),(1185,1289),(1127,1295)),
    ((1069,1317),(978,1265),(949,1206)),((918,1174),(874,1135),(875,1079))])
lower_groove = curve_path((1110,1252),[
    ((1055,1276),(1013,1228),(1034,1188)),((1053,1158),(1100,1164),(1112,1193)),
    ((1125,1225),(1097,1238),(1084,1218))])
stone_solid('Jade large carved cloud',cloud,.00320,.0083,lower_groove)
small_cloud = curve_path((1048,1020), [((1068,991),(1081,1002),(1104,1008)),
    ((1146,958),(1197,983),(1200,1029)),((1207,1065),(1183,1094),(1162,1108)),
    ((1115,1129),(1063,1099),(1048,1071)),((1039,1055),(1039,1033),(1048,1020))])
upper_groove = curve_path((1157,1082),[
    ((1113,1103),(1073,1066),(1086,1037)),((1098,1010),(1133,1025),(1126,1045)),
    ((1124,1055),(1115,1057),(1110,1050))])
stone_solid('Jade small carved cloud',small_cloud,.0050,.0091,upper_groove)


def block(name, top_points, drop, bottom, top):
    points = [(*coordinates(p),top*15) for p in top_points]
    points += [(*coordinates((p[0],p[1]+drop)),bottom*15) for p in top_points]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points,[],[(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)])
    obj = bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(obj)
    obj.parent = jade_front
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bevel = obj.modifiers.new('Soft carved block edges','BEVEL')
    bevel.width = .0014
    bevel.segments = 3
    bpy.ops.object.modifier_apply(modifier=bevel.name)
    for vertex in mesh.vertices:
        vertex.co.z /= 15
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.subdivide_edges(bm,edges=list(bm.edges),cuts=5,use_grid_fill=True)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    jade_pigment(obj)
    attribute = mesh.color_attributes['Jade pigment']
    for vertex in mesh.vertices:
        height = (vertex.co.z-bottom)/(top-bottom)
        factor = .42+.58*max(0,min(1,height))
        rgba = attribute.data[vertex.index].color
        attribute.data[vertex.index].color = (rgba[0]*factor,rgba[1]*factor,rgba[2]*factor,1)
    return obj


block('Jade rear beveled block',[(329,1090),(490,1020),(628,1092),(457,1165)],83,.00320,.0077)

# The main ring is an annular, rounded relief. Both its outer edge and its
# inner wall are geometry, with the recessed panel visible through the hole.
count, radial = 128,20
vertices,faces = [],[]
angle = math.radians(-19)
for row in range(radial+1):
    t = row/radial
    for col in range(count):
        theta = math.tau*col/count
        outer = Vector((219*math.cos(theta),239*math.sin(theta)))
        ox = 719+outer.x*math.cos(angle)-outer.y*math.sin(angle)
        oy = 913+outer.x*math.sin(angle)+outer.y*math.cos(angle)
        inner = Vector((49*math.cos(theta),65*math.sin(theta)))
        ix = 704+inner.x*math.cos(angle)-inner.y*math.sin(angle)
        iy = 920+inner.x*math.sin(angle)+inner.y*math.cos(angle)
        x,y = ix+(ox-ix)*t, iy+(oy-iy)*t
        z = .00370+.00640*math.sin(math.pi*t)**.68
        vertices.append((*coordinates((x,y)),z))
for row in range(radial):
    for col in range(count):
        n = (col+1)%count
        faces.append((row*count+col,row*count+n,(row+1)*count+n,(row+1)*count+col))
bottom_start = len(vertices)
for row in (0,radial):
    for col in range(count):
        p = vertices[row*count+col]
        vertices.append((p[0],p[1],.00320))
for col in range(count):
    n = (col+1)%count
    faces.extend([(col,bottom_start+col,bottom_start+n,n),
                  (radial*count+n,bottom_start+count+n,bottom_start+count+col,radial*count+col),
                  (bottom_start+n,bottom_start+col,bottom_start+count+col,bottom_start+count+n)])
mesh = bpy.data.meshes.new('Jade rounded ring mesh')
mesh.from_pydata(vertices,[],faces)
ring = bpy.data.objects.new('Jade ring with open center',mesh)
scene.collection.objects.link(ring)
ring.parent = jade_front
for face in mesh.polygons:
    face.use_smooth = True
jade_pigment(ring)
colors = mesh.color_attributes['Jade pigment']
for vertex in mesh.vertices:
    row = vertex.index//count
    t = row/radial
    factor = .48+.52*math.sin(math.pi*t)**.35 if row<=radial else .42
    rgba = colors.data[vertex.index].color
    colors.data[vertex.index].color = (rgba[0]*factor,rgba[1]*factor,rgba[2]*factor,1)


def pebble(name,cx,cy,rx,ry,bottom,top,turn=0):
    x,y = coordinates((cx,cy))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64,ring_count=24,location=(x,y,(top+bottom)/2))
    obj = bpy.context.object
    obj.name = name
    obj.scale = (rx/1304*WIDTH,ry/1825*LENGTH,(top-bottom)/2)
    obj.rotation_euler.z = math.radians(turn)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    obj.parent = jade_front
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    jade_pigment(obj)
    colors = obj.data.color_attributes['Jade pigment']
    for vertex in obj.data.vertices:
        height = vertex.co.z/((top-bottom)/2)
        factor = .48+.52*max(0,height)**.45
        rgba = colors.data[vertex.index].color
        colors.data[vertex.index].color = (rgba[0]*factor,rgba[1]*factor,rgba[2]*factor,1)
    return obj


pebble('Jade rear rounded stone',839,1196,110,95,.00320,.0089,14)
block('Jade front beveled block',[(463,1201),(620,1134),(794,1214),(643,1290)],91,.00321,.0097)
pebble('Jade foreground pebble',923,1317,119,78,.00320,.0096,-16)

# Validate closed editable solids before creating the runtime material batches.
parts = list(jade_front.children)
report = {'construction':'Modeled jade ring, blocks, carved clouds and shallow card frame',
          'image_textures':0,'editable_jade_parts':len(parts),'parts':{}}
for obj in parts:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=1e-9)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bad = sum(not edge.is_manifold for edge in bm.edges)
    bm.to_mesh(obj.data)
    bm.free()
    assert bad == 0, (obj.name,bad)
    report['parts'][obj.name] = {'vertices':len(obj.data.vertices),'non_manifold_edges':bad}
    assert all(n.type!='TEX_IMAGE' for mat in obj.data.materials for n in mat.node_tree.nodes)

# Export the existing back and body together with the new jade representation.
export_scene = bpy.data.scenes.new('Jade runtime export')
bpy.context.window.scene = export_scene
original_names = []
def export_copy(source,name):
    original_names.append((source,source.name))
    source.name = 'Editable '+source.name
    obj = source.copy()
    obj.data = source.data.copy() if source.data else None
    obj.name = name
    obj.hide_render = False
    export_scene.collection.objects.link(obj)
    obj.hide_set(False)
    return obj

body_copy = export_copy(bpy.data.objects['CardBody'],'CardBody')
face_copy = export_copy(bpy.data.objects['CardFace'],'CardFace')
face_copy.data.materials.clear()
face_copy.data.materials.append(paper)

def merged_group(source,name,mesh_name):
    container = export_copy(source,name)
    bpy.ops.object.select_all(action='DESELECT')
    copies = []
    for child in source.children:
        obj = child.copy()
        obj.data = child.data.copy()
        obj.parent = None
        export_scene.collection.objects.link(obj)
        obj.hide_render = False
        obj.hide_set(False)
        obj.select_set(True)
        copies.append(obj)
    bpy.context.view_layer.objects.active = copies[0]
    bpy.ops.object.join()
    merged = bpy.context.object
    merged.name = mesh_name
    merged.parent = container
    return container,merged

back_copy,back_mesh = merged_group(bpy.data.objects['CardBackTop'],'CardBackTop','BackDesign')
bottom = bpy.data.objects.new('Runtime underside',None)
original_bottom = bpy.data.objects['CardBack']
original_names.append((original_bottom,original_bottom.name))
original_bottom.name = 'Editable CardBack'
bottom.name = 'CardBack'
export_scene.collection.objects.link(bottom)
bottom.rotation_euler.x = math.pi
underside = back_mesh.copy()
export_scene.collection.objects.link(underside)
underside.name = 'BackDesign underside'
underside.parent = bottom
jade_copy,jade_mesh = merged_group(jade_front,'CardJadeFront','JadeDesign')
report['runtime_jade_vertices'] = len(jade_mesh.data.vertices)
bpy.context.view_layer.update()
points = [obj.matrix_world@v.co for obj in parts for v in obj.data.vertices]
report['jade_depth'] = [min(p.z for p in points),max(p.z for p in points)]
assert report['jade_depth'][1] <= .0102, report['jade_depth']
bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.gltf(filepath=str(ASSETS/'cargo_card.glb'),export_format='GLB',
                         use_selection=True,export_materials='EXPORT',export_yup=True)
for obj in list(export_scene.objects):
    bpy.data.objects.remove(obj,do_unlink=True)
bpy.data.scenes.remove(export_scene)
bpy.context.window.scene = scene
for obj,name in original_names:
    obj.name = name

for child in bpy.data.objects['CardBackTop'].children:
    child.hide_render = True
    child.hide_set(True)
bpy.data.objects['CardFace'].hide_render = True
bpy.data.objects['CardFace'].hide_set(True)
ground = bpy.data.objects['Display surface']
ground.location.z = -.0053
scene.camera.location = (.23,-.36,.63)
scene.camera.rotation_euler = (Vector((0,0,0))-scene.camera.location).to_track_quat('-Z','Y').to_euler()
scene.camera.data.type = 'ORTHO'
scene.camera.data.ortho_scale = .40
scene.render.resolution_x = 1200
scene.render.resolution_y = 1400
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = str(OUTPUT/'modeled-jade.png')
scene['jade_construction'] = report['construction']
(OUTPUT/'model-check.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)
print('JADE_CARD_GEOMETRY',json.dumps(report))
