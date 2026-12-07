"""Model the user's simplified jade reference, executed only through Blender MCP."""
import ast
import json
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

ROOT = Path(r'F:/马尼拉godot/manila-godot')
OUTPUT = ROOT/'docs/previews/jade-card-simple-20261204'
ASSETS = ROOT/'demo/tropical_harbor_3d/assets/auction'
REFERENCE = Path(r'C:/Users/derwyn king/Downloads/翡翠卡-简约卡通风-透明底.png')
WIDTH,LENGTH = .23,.326
scene = bpy.data.scenes['Cargo cards']
bpy.context.window.scene = scene
helper_tree = ast.parse((ROOT/'tools/election_props/build_anchor_card.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in helper_tree.body if isinstance(n,ast.FunctionDef)],
                       type_ignores=[]),'<existing closed contour helpers>','exec'))


def coordinates(point):
    return ((point[0]-135)/1265*WIDTH-WIDTH/2,LENGTH/2-(point[1]-137)/1803*LENGTH)


def image_coordinates(point):
    return ((point[0]+WIDTH/2)/WIDTH*1265+135,(LENGTH/2-point[1])/LENGTH*1803+137)


old = bpy.data.objects.get('CardJadeFront')
if old:
    for obj in list(old.children):
        bpy.data.objects.remove(obj,do_unlink=True)
    bpy.data.objects.remove(old,do_unlink=True)
jade_front = group('CardJadeFront')

paper = pigment('simple jade pale mint card','D1ECD1',.78)
ink = pigment('simple jade deep green contour','134932',.56)
ink_edge = pigment('simple jade contour bevel','286446',.51)
mint = pigment('simple jade light bevel','B3EFB9',.43)
jade = pigment('simple jade bright body','72D38B',.36)
jade_mid = pigment('simple jade middle green','43BA79',.39)
jade_deep = pigment('simple jade shaded face','1E9762',.42)
jade_pale = pigment('simple jade top face','9DE3A9',.38)
white = pigment('simple jade ivory polish accents','EFFBEA',.29)
for mat in (mint,jade,jade_mid,jade_deep,jade_pale,white):
    shader = next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    shader.inputs['Specular IOR Level'].default_value = .32


def rounded_path(points,radius=11,closed=False):
    result = []
    for i,p in enumerate(points):
        if not closed and i in (0,len(points)-1):
            result.append(tuple(p))
            continue
        a,b,c = Vector(points[(i-1)%len(points)]),Vector(p),Vector(points[(i+1)%len(points)])
        distance = min(radius,(b-a).length*.4,(c-b).length*.4)
        start = b+(a-b).normalized()*distance
        end = b+(c-b).normalized()*distance
        for step in range(9):
            t = step/8
            result.append(tuple((1-t)**2*start+2*(1-t)*t*b+t*t*end))
    return result


def stroke_outline(points,width):
    left,right = [],[]
    for i,point in enumerate(points):
        previous = Vector(points[max(0,i-1)])
        following = Vector(points[min(len(points)-1,i+1)])
        tangent = (following-previous).normalized()
        normal = Vector((-tangent.y,tangent.x))*width/2
        left.append(tuple(Vector(point)+normal))
        right.append(tuple(Vector(point)-normal))
    first_tangent = (Vector(points[1])-Vector(points[0])).normalized()
    last_tangent = (Vector(points[-1])-Vector(points[-2])).normalized()
    end_angle = math.atan2(last_tangent.y,last_tangent.x)+math.pi/2
    start_angle = math.atan2(first_tangent.y,first_tangent.x)-math.pi/2
    end_cap = [(points[-1][0]+math.cos(end_angle-i*math.pi/10)*width/2,
                points[-1][1]+math.sin(end_angle-i*math.pi/10)*width/2) for i in range(1,10)]
    start_cap = [(points[0][0]+math.cos(start_angle-i*math.pi/10)*width/2,
                  points[0][1]+math.sin(start_angle-i*math.pi/10)*width/2) for i in range(1,10)]
    return left+end_cap+list(reversed(right))+start_cap


def band(name,points,width,bottom,top,material):
    return solid(name,stroke_outline(points,width),bottom,top,material,
                 bevel=min(.00004,(top-bottom)*.24),parent=jade_front)


def ellipse(cx,cy,rx,ry,angle=0,count=96):
    angle = math.radians(angle)
    return [(cx+rx*math.cos(t)*math.cos(angle)-ry*math.sin(t)*math.sin(angle),
             cy+rx*math.cos(t)*math.sin(angle)+ry*math.sin(t)*math.cos(angle))
            for t in (math.tau*i/count for i in range(count))]


def patch(name,outline,height,material,cuts=4):
    """A thin closed colored insert follows the curved parent surface."""
    obj = solid(name,outline,0,.00006,material,bevel=0,parent=jade_front)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    bmesh.ops.subdivide_edges(bm,edges=list(bm.edges),cuts=cuts,use_grid_fill=True)
    bm.to_mesh(obj.data)
    bm.free()
    obj.location.z = 0
    for vertex in obj.data.vertices:
        x,y = image_coordinates(vertex.co)
        vertex.co.z += height(x,y)+.000045
    for face in obj.data.polygons:
        face.use_smooth = True
    obj.data.update()
    return obj


def convex_relief(name,outline,center,bottom,top,materials=(ink,mint,jade),rows=24):
    center = Vector(center)
    count = len(outline)
    vertices,faces = [],[]
    for row in range(rows):
        t = row/rows
        radius = 1-t
        for p in outline:
            xy = center.lerp(Vector(p),radius)
            z = bottom+(top-bottom)*math.sin(math.pi*t/2)**.65
            vertices.append((*coordinates(xy),z))
    peak = len(vertices)
    vertices.append((*coordinates(center),top))
    base = len(vertices)
    vertices.append((*coordinates(center),bottom-.00025))
    for row in range(rows-1):
        for col in range(count):
            n = (col+1)%count
            faces.append((row*count+col,row*count+n,(row+1)*count+n,(row+1)*count+col))
    for col in range(count):
        n = (col+1)%count
        faces.append(((rows-1)*count+col,(rows-1)*count+n,peak))
        faces.append((n,col,base))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices,[],faces)
    obj = bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(obj)
    obj.parent = jade_front
    for mat in materials:
        mesh.materials.append(mat)
    for face in mesh.polygons:
        if face.index < count:
            face.material_index = 0
        elif face.index < count*3:
            face.material_index = 1
        else:
            face.material_index = 2
        face.use_smooth = True
    return obj


# New reference border. The central field stays open and the four corner
# meanders are dark, continuous strokes with rounded turns.
solid('Mint card face',rounded_rect(138,140,1397,1937,96),.00273,.00316,paper,
      bevel=.00006,parent=jade_front)
outer = rounded_path([(203,177),(1335,177),(1335,221),(1370,221),(1370,1862),
                      (1335,1862),(1335,1903),(203,1903),(203,1862),(167,1862),
                      (167,221),(203,221)],18,True)
frame_opening = rounded_path([(229,201),(1308,201),(1308,247),(1343,247),
    (1343,1834),(1308,1834),(1308,1879),(229,1879),(229,1834),(194,1834),
    (194,247),(229,247)],9,True)
solid('Continuous dark frame',outer,.00318,.00406,ink,[frame_opening],.00004,jade_front)
for y in (413,1673):
    band('Horizontal frame rail',[(183,y),(1353,y)],23,.00318,.00410,ink)
corner = [(316,189),(316,317),(234,317),(234,278),(267,278),(267,239),
          (183,239),(183,367),(242,367)]
for sx,sy,label in [(1,1,'upper left'),(-1,1,'upper right'),(1,-1,'lower left'),(-1,-1,'lower right')]:
    points = [(x if sx>0 else 1536-x,y if sy>0 else 2080-y) for x,y in corner]
    band('Continuous corner meander '+label,rounded_path(points,20),25,.00335,.00445,ink)

crest = curve_path((642,374), [((625,374),(627,339),(650,322)),
    ((659,316),(666,316),(671,315)),((676,286),(699,268),(724,269)),
    ((733,217),(798,217),(810,269)),((837,267),(857,288),(862,316)),
    ((887,317),(907,339),(902,368)),((902,374),(900,374),(892,374))])
opening = curve_path((704,356), [((705,312),(730,286),(768,286)),
    ((801,286),(827,316),(830,356)),(804,356),
    ((800,334),(791,319),(768,319)),((745,319),(735,334),(731,356))])
for offset,label in [(0,'header'),(1478,'footer')]:
    solid('Rounded crest '+label,[(x,y+offset) for x,y in crest],.00318,.00430,ink,
          holes=[[(x,y+offset) for x,y in opening]],bevel=.00010,parent=jade_front)
    for x in (460,577,961,1078):
        points = [(x-33,301+offset),(x-12,301+offset),(x-12,277+offset),
                  (x+12,277+offset),(x+12,301+offset),(x+33,301+offset),
                  (x+33,324+offset),(x+12,324+offset),(x+12,344+offset),
                  (x-12,344+offset),(x-12,324+offset),(x-33,324+offset)]
        solid('Round ended four petal '+label,rounded_path(points,12,True),.00318,.00416,
              ink,bevel=.00010,parent=jade_front)


# Broad winding cloud bands have rounded cross sections above a deep green
# backing. The channel between successive turns remains visibly recessed.
def spiral_ridge(name,points,start_width,end_width,bottom,height):
    count = len(points)
    columns = 20
    vertices,faces = [],[]
    for i,point in enumerate(points):
        progress = i/(count-1)
        tangent = (Vector(points[min(count-1,i+1)])-Vector(points[max(0,i-1)])).normalized()
        normal = Vector((-tangent.y,tangent.x))
        width = start_width*(1-progress)+end_width*progress
        width *= min(1,.25+progress*12,.15+(1-progress)*16)
        for col in range(columns+1):
            u = -1+2*col/columns
            xy = Vector(point)+normal*width*.5*u
            z = bottom+height*math.cos(u*math.pi/2)**.75
            vertices.append((*coordinates(xy),z))
    for row in range(count-1):
        for col in range(columns):
            a = row*(columns+1)+col
            faces.append((a,a+1,a+columns+2,a+columns+1))
    # Close the underside and ends without changing the sculpted top.
    boundary = list(range(columns+1))
    boundary += [row*(columns+1)+columns for row in range(1,count)]
    boundary += list(range((count-1)*(columns+1)+columns-1,(count-1)*(columns+1)-1,-1))
    boundary += [row*(columns+1) for row in range(count-2,0,-1)]
    base_start = len(vertices)
    for index in boundary:
        p = vertices[index]
        vertices.append((p[0],p[1],bottom-.00015))
    faces.append(tuple(reversed(range(base_start,len(vertices)))))
    for i,index in enumerate(boundary):
        j = (i+1)%len(boundary)
        faces.append((index,boundary[j],base_start+j,base_start+i))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices,[],faces)
    obj = bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(obj)
    obj.parent = jade_front
    for material in (jade_mid,mint,jade,ink):
        mesh.materials.append(material)
    for polygon in mesh.polygons:
        if polygon.index < (count-1)*columns:
            col = polygon.index%columns
            polygon.material_index = 1 if 2<=col<=5 else 2 if 6<=col<=17 else 0
        else:
            polygon.material_index = 0
        polygon.use_smooth = True
    return obj


rear_cloud = curve_path((925,1079), [((914,1042),(943,983),(977,980)),
    ((994,925),(1053,907),(1095,927)),((1134,944),(1153,969),(1159,1004)),
    ((1184,1009),(1187,1081),(1159,1118)),((1128,1168),(1065,1173),(1013,1146)),
    ((978,1154),(944,1122),(925,1079))])
convex_relief('Rear cloud three lobed body',rear_cloud,(1052,1044),.00345,.00645,
              (ink,mint,jade_mid))
rear_spiral = curve_path((962,1025), [((981,1037),(1004,1011),(1019,988)),
    ((1050,951),(1115,954),(1129,1003)),((1144,1043),(1103,1095),(1068,1080)),
    ((1036,1073),(1030,1032),(1063,1016)),((1088,1007),(1109,1026),(1097,1048))],18)
spiral_ridge('Rear cloud wide carved curl',rear_spiral,69,30,.0043,.0022)

small_cloud = curve_path((1081,1059), [((1086,1036),(1115,1020),(1139,1029)),
    ((1153,972),(1212,980),(1241,1021)),((1269,1064),(1246,1097),(1221,1110)),
    ((1231,1135),(1184,1165),(1145,1150)),((1105,1140),(1068,1099),(1081,1059))])
convex_relief('Front upper cloud silhouette',small_cloud,(1169,1074),.00465,.0075)
small_spiral = curve_path((1147,1043), [((1167,1002),(1210,1005),(1225,1041)),
    ((1253,1096),(1191,1136),(1147,1118)),((1106,1107),(1090,1066),(1120,1051)),
    ((1158,1032),(1193,1069),(1162,1089)),((1143,1098),(1123,1087),(1131,1072))],18)
spiral_ridge('Upper cloud winding ribbon',small_spiral,63,24,.00545,.00305)

lower_cloud = curve_path((965,1216), [((946,1173),(975,1134),(1026,1118)),
    ((1083,1100),(1175,1124),(1220,1160)),((1267,1198),(1281,1263),(1252,1304)),
    ((1239,1325),(1220,1327),(1205,1326)),((1191,1367),(1148,1385),(1097,1370)),
    ((1068,1366),(1054,1343),(1039,1331)),((1002,1328),(977,1276),(965,1216))])
convex_relief('Lower cloud dark carved silhouette',lower_cloud,(1110,1245),.00335,.0068,
              (ink,jade_mid,jade_deep))
lower_spiral = curve_path((978,1207), [((961,1159),(1011,1122),(1063,1137)),
    ((1160,1116),(1247,1194),(1241,1258)),((1241,1335),(1156,1381),(1096,1343)),
    ((1029,1310),(1042,1234),(1094,1209)),((1144,1185),(1193,1217),(1180,1260)),
    ((1173,1309),(1115,1319),(1095,1288)),((1078,1256),(1118,1236),(1132,1260))],20)
spiral_ridge('Lower cloud continuous broad spiral',lower_spiral,81,24,.00535,.0038)


def beveled_block(name,top_points,drop,bottom,top):
    vertices = [(*coordinates(p),top) for p in top_points]
    vertices += [(*coordinates((p[0],p[1]+drop)),bottom) for p in top_points]
    faces = [(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices,[],faces)
    obj = bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(obj)
    obj.parent = jade_front
    for material in (jade_pale,jade_deep,jade_mid,mint):
        mesh.materials.append(material)
    for polygon,index in zip(mesh.polygons,(0,1,1,1,1,2)):
        polygon.material_index = index
    # A narrow dark outline lies beneath the carved block's external silhouette.
    silhouette = [top_points[0],top_points[1],top_points[2],
                  (top_points[2][0],top_points[2][1]+drop),
                  (top_points[3][0],top_points[3][1]+drop),
                  (top_points[0][0],top_points[0][1]+drop)]
    center = Vector((sum(p[0] for p in silhouette)/6,sum(p[1] for p in silhouette)/6))
    contour = [tuple(center+(Vector(p)-center)*1.063) for p in silhouette]
    solid(name+' dark outer wall',rounded_path(contour,19,True),bottom-.0003,bottom+.00035,
          ink,bevel=.0001,parent=jade_front)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bevel = obj.modifiers.new('Carved mint bevel','BEVEL')
    bevel.width = .00165
    bevel.segments = 4
    bevel.material = 3
    bpy.ops.object.modifier_apply(modifier=bevel.name)
    # Keep the top and side faces planar with smooth bevels only.
    for polygon in obj.data.polygons:
        polygon.use_smooth = len(polygon.vertices)==4 and abs(polygon.normal.z)<.98
    return obj


beveled_block('Rear jade block',[(283,1109),(469,1033),(622,1107),(395,1181)],109,.00365,.0066)

# A broad convex jade disk with a genuine central aperture. Dark walls and
# mint bevels are material regions of the mesh, with two graphic color inlays.
cx,cy,outer_radius,inner_radius = 721,930,260,51
radial,count = 40,160


def ring_height(x,y):
    radius = math.hypot(x-cx,y-cy)
    t = max(0,min(1,(radius-inner_radius)/(outer_radius-inner_radius)))
    return .0061+.0037*math.sin(math.pi*t)**.70


vertices,faces = [],[]
for row in range(radial+1):
    t = row/radial
    radius = inner_radius+(outer_radius-inner_radius)*t
    for col in range(count):
        theta = math.tau*col/count
        x,y = cx+radius*math.cos(theta),cy+radius*math.sin(theta)
        vertices.append((*coordinates((x,y)),ring_height(x,y)))
for row in range(radial):
    for col in range(count):
        n = (col+1)%count
        faces.append((row*count+col,row*count+n,(row+1)*count+n,(row+1)*count+col))
base = len(vertices)
for row in (0,radial):
    for col in range(count):
        p = vertices[row*count+col]
        vertices.append((p[0],p[1],.0049))
for col in range(count):
    n = (col+1)%count
    faces.extend([(col,base+col,base+n,n),
                  (radial*count+n,base+count+n,base+count+col,radial*count+col),
                  (base+n,base+col,base+count+col,base+count+n)])
mesh = bpy.data.meshes.new('Rounded jade disk with aperture')
mesh.from_pydata(vertices,[],faces)
ring = bpy.data.objects.new('Large jade ring with modeled hole',mesh)
scene.collection.objects.link(ring)
ring.parent = jade_front
for material in (ink,mint,jade,jade_mid):
    mesh.materials.append(material)
for polygon in mesh.polygons:
    if polygon.index < radial*count:
        row = polygon.index//count
        polygon.material_index = 0 if row<3 or row>=37 else 1 if row>=34 else 2
    else:
        polygon.material_index = 0
    polygon.use_smooth = True

inner_field = curve_path((561,929), [((560,848),(629,791),(714,794)),
    ((805,784),(850,849),(839,924)),((827,1005),(737,1024),(650,1024)),
    ((580,1022),(560,984),(561,929))],18)
# This area surrounds the ring hole. An annular patch preserves the aperture.
inner_patch = solid('Jade inner color field',inner_field,0,.00006,jade_mid,
                    holes=[ellipse(721,930,72,72)],bevel=0,parent=jade_front)
bm = bmesh.new()
bm.from_mesh(inner_patch.data)
bmesh.ops.triangulate(bm,faces=list(bm.faces))
bmesh.ops.subdivide_edges(bm,edges=list(bm.edges),cuts=5,use_grid_fill=True)
bm.to_mesh(inner_patch.data)
bm.free()
inner_patch.location.z = 0
for vertex in inner_patch.data.vertices:
    x,y = image_coordinates(vertex.co)
    vertex.co.z += ring_height(x,y)+.000045
for polygon in inner_patch.data.polygons:
    polygon.use_smooth = True
lower_color = curve_path((570,1094), [((584,1074),(620,1099),(665,1085)),
    ((751,1063),(848,930),(932,913)),((940,911),(942,912),(942,920)),
    ((945,1010),(895,1099),(810,1147)),((729,1191),(644,1165),(584,1134)),
    ((567,1127),(562,1107),(570,1094))],18)
patch('Jade sweeping lower color face',lower_color,ring_height,jade_deep,5)

# Reference polish marks are modeled surface inlays. The green material also
# receives independent specular highlights from the current scene lights.
patch('Ring broad ivory polish inlay',ellipse(827,767,68,26,36,64),ring_height,white,4)
patch('Ring small ivory dot',ellipse(904,844,14,15,count=32),ring_height,white,2)
patch('Ring left ivory polish inlay',ellipse(531,931,17,50,-1,48),ring_height,white,3)
patch('Ring lower ivory dot',ellipse(555,1018,10,10,count=28),ring_height,white,2)


def pebble(name,cx,cy,rx,ry,bottom,top,angle,accent):
    outline = ellipse(cx,cy,rx,ry,angle,128)
    obj = convex_relief(name,outline,(cx,cy),bottom,top,(ink,mint,jade_mid),32)
    a = math.radians(angle)
    def height(x,y):
        px,py = x-cx,y-cy
        u = (px*math.cos(a)+py*math.sin(a))/rx
        v = (-px*math.sin(a)+py*math.cos(a))/ry
        radius = min(1,math.hypot(u,v))
        return bottom+(top-bottom)*math.sin(math.pi*(1-radius)/2)**.65
    cap = curve_path((cx-rx*.80,cy-ry*.48),[
        ((cx-rx*.35,cy-ry*.98),(cx+rx*.52,cy-ry*.91),(cx+rx*.82,cy-ry*.37)),
        ((cx+rx*.91,cy-ry*.02),(cx+rx*.34,cy+ry*.22),(cx-rx*.15,cy+ry*.05)),
        ((cx-rx*.69,cy-ry*.06),(cx-rx*.87,cy-ry*.29),(cx-rx*.80,cy-ry*.48))],16)
    patch(name+' pale polished cap',cap,height,jade_pale,4)
    x,y,ex,ey,turn = accent
    patch(name+' ivory accent',ellipse(x,y,ex,ey,turn,48),height,white,3)
    return obj,height


pebble('Rear rounded jade',825,1217,135,107,.0045,.0099,-11,(789,1157,43,16,-26))
beveled_block('Front jade block',[(420,1240),(589,1178),(773,1253),(620,1330)],113,.0040,.0095)
patch('Front block ivory polish inlay',ellipse(507,1230,44,14,-25,40),lambda x,y:.0095,white,1)
patch('Rear block ivory polish inlay',ellipse(357,1100,36,12,-24,40),lambda x,y:.0066,white,1)
front_pebble,height = pebble('Foreground oval jade',914,1371,145,109,.00375,.0100,16,
                           (951,1318,49,19,29))
patch('Foreground ivory dot',ellipse(1008,1359,9,10,count=28),height,white,2)

# All reference motifs are separately editable closed geometry in the source.
parts = list(jade_front.children)
report = {'reference':str(REFERENCE),'construction':'Rounded jade objects, broad spiral ridges, carved frame and colored surface inlays',
          'image_textures':0,'editable_jade_parts':len(parts),'parts':{}}
for obj in parts:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=1e-9)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bad = sum(not e.is_manifold for e in bm.edges)
    bm.to_mesh(obj.data)
    bm.free()
    assert bad==0,(obj.name,bad)
    report['parts'][obj.name] = {'vertices':len(obj.data.vertices),'non_manifold_edges':bad}
    assert all(n.type!='TEX_IMAGE' for mat in obj.data.materials for n in mat.node_tree.nodes)

# Reuse the established runtime export, preserving body/front UVs/back meshes.
legacy = (ROOT/'tools/election_props/build_jade_card.py').read_text(encoding='utf-8')
export_code = legacy[legacy.index('# Export the existing back'):legacy.index('for child in bpy.data.objects[\'CardBackTop\'].children:')]
exec(compile(export_code,'<shared runtime card export>','exec'))

for child in bpy.data.objects['CardBackTop'].children:
    child.hide_render = True
    child.hide_set(True)
bpy.data.objects['CardFace'].hide_render = True
bpy.data.objects['CardFace'].hide_set(True)
bpy.data.objects['Display surface'].location.z = -.0053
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
scene['jade_reference'] = str(REFERENCE)
reference_image = bpy.data.images.load(str(REFERENCE),check_existing=True)
reference_image.pack()
(OUTPUT/'model-check.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)
print('JADE_SIMPLE_GEOMETRY',json.dumps(report))
