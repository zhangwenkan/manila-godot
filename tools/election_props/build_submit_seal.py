"""Build the reference wax-seal press in an isolated live Blender MCP session."""
import hashlib
import json
import math
from pathlib import Path
import sys
import bpy
import bmesh
from mathutils import Vector, Quaternion

PROJECT = Path('F:/马尼拉godot/manila-godot')
OUTPUT = PROJECT / 'docs/previews/submit-seal-20261207'
SOURCE = OUTPUT / 'Manila_Submit_Seal.blend'
ASSET = PROJECT / 'demo/tropical_harbor_3d/assets/auction/submit_control.glb'
SKILLS = PROJECT / '.godot/submit-seal-20261207/blender-skills/skills'

def skill_module(skill, module):
    sys.path.insert(0, str(SKILLS / skill / 'scripts'))
    return __import__(module)

def empty(name, parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    return obj

def mesh_object(name, vertices, faces, material, parent):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    mesh.materials.append(material)
    for face in mesh.polygons:
        face.use_smooth = True
    return obj

def loft(name, rings, material, parent, closed=False):
    count = len(rings[0])
    vertices = [point for ring in rings for point in ring]
    faces = []
    levels = len(rings) if closed else len(rings) - 1
    for level in range(levels):
        following_level = (level + 1) % len(rings)
        for index in range(count):
            following = (index + 1) % count
            faces.append((level*count+index, level*count+following,
                          following_level*count+following, following_level*count+index))
    if not closed:
        for level, reverse in [(0, True), (len(rings)-1, False)]:
            center = sum((Vector(v) for v in rings[level]), Vector()) / count
            tip = len(vertices)
            vertices.append(tuple(center))
            for index in range(count):
                face = (tip, level*count+index, level*count+(index+1)%count)
                faces.append(tuple(reversed(face)) if reverse else face)
    return mesh_object(name, vertices, faces, material, parent)

def circle(radius, z, count=96, irregular=0.0):
    ring = []
    for i in range(count):
        angle = math.tau*i/count
        lobes = 0.0
        for center,width,amount in [(-2.6,.30,.9),(-1.65,.23,1.0),(-.70,.38,.55),(.3,.27,.8),(1.4,.40,.55),(2.30,.25,.75)]:
            delta = math.atan2(math.sin(angle-center),math.cos(angle-center))
            lobes += amount*math.exp(-(delta/width)**2)
        r = radius + irregular*(lobes-.3)
        ring.append((r*math.cos(angle), r*math.sin(angle), z))
    return ring

def rounded_ring(width, depth, radius, z, wear=0.0):
    depth += .04
    ring = []
    for corner in range(4):
        center = ((width/2-radius)*(1 if corner in (0,3) else -1),
                  (depth/2-radius)*(1 if corner in (0,1) else -1))
        points = []
        for index in range(12):
            angle = (corner+index/11)*math.pi/2
            points.append((center[0]+radius*math.cos(angle),center[1]+radius*math.sin(angle)))
        next_corner = (corner+1)%4
        next_center = ((width/2-radius)*(1 if next_corner in (0,3) else -1),
                       (depth/2-radius)*(1 if next_corner in (0,1) else -1))
        next_angle = (corner+1)*math.pi/2
        end = (next_center[0]+radius*math.cos(next_angle),next_center[1]+radius*math.sin(next_angle))
        start = points[-1]
        points += [(start[0]+(end[0]-start[0])*i/12,start[1]+(end[1]-start[1])*i/12) for i in range(1,12)]
        for x,y in points:
            nick = wear*(math.exp(-((len(ring)-5)/1.9)**2)+.6*math.exp(-((len(ring)-46)/2.3)**2)
                         +.75*math.exp(-((len(ring)-68)/1.8)**2)+.7*math.exp(-((len(ring)-81)/2.1)**2))
            hammer = wear*.22*math.sin(len(ring)*.61+.8)*math.sin(len(ring)*.19)
            ring.append((x*(1-(nick+hammer)/(width*.5)),y*(1-(nick+hammer)/(depth*.5)),z-nick*.65))
    return ring

def material(name, color, roughness, metallic=0, grain_scale=120, bump=.00015):
    mat = bpy.data.materials.new(name)
    bsdf = next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    linear = tuple(v/12.92 if v<.04045 else ((v+.055)/1.055)**2.4 for v in color)
    bsdf.inputs['Base Color'].default_value = (*linear,1)
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['Metallic'].default_value = metallic
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    tex = nodes.new('ShaderNodeTexNoise')
    tex.inputs['Scale'].default_value = grain_scale
    tex.inputs['Detail'].default_value = 2
    coord = nodes.new('ShaderNodeTexCoord')
    links.new(coord.outputs['Object'],tex.inputs['Vector'])
    normal = nodes.new('ShaderNodeBump')
    normal.inputs['Strength'].default_value = .25
    normal.inputs['Distance'].default_value = bump
    links.new(tex.outputs['Fac'],normal.inputs['Height'])
    links.new(normal.outputs['Normal'],bsdf.inputs['Normal'])
    return mat

def add_iron_surface(mat):
    nodes,links = mat.node_tree.nodes,mat.node_tree.links
    bsdf = next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
    coord = nodes.new('ShaderNodeTexCoord')
    oxide = nodes.new('ShaderNodeTexNoise')
    oxide.inputs['Scale'].default_value = 52
    oxide.inputs['Detail'].default_value = 3
    oxide.inputs['Roughness'].default_value = .7
    links.new(coord.outputs['Object'],oxide.inputs['Vector'])
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = .2
    ramp.color_ramp.elements[0].color = (.035,.041,.043,1)
    ramp.color_ramp.elements[1].position = .78
    ramp.color_ramp.elements[1].color = (.19,.20,.19,1)
    links.new(oxide.outputs['Fac'],ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'],bsdf.inputs['Base Color'])
    hammer = nodes.new('ShaderNodeTexVoronoi')
    hammer.inputs['Scale'].default_value = 220
    links.new(coord.outputs['Object'],hammer.inputs['Vector'])
    normal = nodes.new('ShaderNodeBump')
    normal.inputs['Strength'].default_value = .42
    normal.inputs['Distance'].default_value = .00055
    links.new(hammer.outputs['Distance'],normal.inputs['Height'])
    previous = bsdf.inputs['Normal'].links[0].from_socket
    links.new(previous,normal.inputs['Normal'])
    links.new(normal.outputs['Normal'],bsdf.inputs['Normal'])

def add_contact_polish(obj):
    """Expose iron at the handled lip, with interrupted rubbed patches."""
    attribute = obj.data.attributes.get('ContactPolish') or obj.data.attributes.new('ContactPolish','FLOAT','POINT')
    for vertex,value in zip(obj.data.vertices,attribute.data):
        angle = math.atan2(vertex.co.y,vertex.co.x)
        height = max(0,min(1,(vertex.co.z-.058)/.011))
        patch = max(.05,min(1,.35+.47*math.sin(angle*3.0+.4)+.27*math.sin(angle*7.0-1.1)))
        value.value = height*patch
    mat = obj.data.materials[0]
    nodes,links = mat.node_tree.nodes,mat.node_tree.links
    bsdf = next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
    attr = nodes.new('ShaderNodeAttribute')
    attr.attribute_name = 'ContactPolish'
    mix = nodes.new('ShaderNodeMixRGB')
    previous = bsdf.inputs['Base Color'].links[0].from_socket
    links.new(attr.outputs['Fac'],mix.inputs[0])
    links.new(previous,mix.inputs[1])
    mix.inputs[2].default_value = (.43,.45,.43,1)
    links.new(mix.outputs[0],bsdf.inputs['Base Color'])
    for socket,target in [('Roughness',.36),('Metallic',.9)]:
        original = bsdf.inputs[socket].links[0].from_socket
        blend = nodes.new('ShaderNodeMixRGB')
        links.new(attr.outputs['Fac'],blend.inputs[0])
        links.new(original,blend.inputs[1])
        blend.inputs[2].default_value = (target,target,target,1)
        links.new(blend.outputs[0],bsdf.inputs[socket])

def apply_modifier(obj, modifier):
    with bpy.context.temp_override(object=obj,active_object=obj,selected_objects=[obj],selected_editable_objects=[obj]):
        assert bpy.ops.object.modifier_apply(modifier=modifier.name)=={'FINISHED'}

def rope(points, mat, parent):
    points = [Vector(v)+Vector((0,0,.0012)) for v in points]
    padded = [points[0],*points,points[-1]]
    path = []
    for index in range(1,len(padded)-2):
        a,b,c,d = padded[index-1:index+3]
        for step in range(12):
            t = step/12
            path.append(.5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t*t*t))
    path.append(points[-1])
    distance = 0.0
    frames = []
    for index,point in enumerate(path):
        tangent = (path[min(index+1,len(path)-1)]-path[max(index-1,0)]).normalized()
        normal = tangent.cross(Vector((0,1,0))).normalized()
        binormal = tangent.cross(normal).normalized()
        if index:
            distance += (point-path[index-1]).length
        frames.append((point,normal,binormal,distance))
    for strand in range(3):
        centers = []
        for point,normal,binormal,length in frames:
            phase = length/.021*math.tau+strand*math.tau/3
            centers.append(point+.0042*(normal*math.cos(phase)+binormal*math.sin(phase)))
        rings = []
        for index,center in enumerate(centers):
            tangent = (centers[min(index+1,len(centers)-1)]-centers[max(index-1,0)]).normalized()
            normal = tangent.cross(Vector((0,1,0))).normalized()
            binormal = tangent.cross(normal).normalized()
            rings.append([tuple(center+.0037*(normal*math.cos(i*math.tau/8)+binormal*math.sin(i*math.tau/8))) for i in range(8)])
        loft('HempStrand%d'%strand,rings,mat,parent)

def build_submit_seal():
    assert Path(bpy.data.filepath).resolve()==SOURCE.resolve()
    assert not bpy.app.background
    # The loaded file is a task-owned copy of the previous press.
    for obj in list(bpy.context.scene.objects):
        bpy.data.objects.remove(obj,do_unlink=True)
    scene = bpy.context.scene
    scene.name = 'Reference wax seal press'
    scene.unit_settings.system = 'METRIC'
    root = empty('SubmitControl')
    press = empty('PressTop',root)
    root['press_travel_m'] = .007
    root['reference'] = '封蜡印章确认按钮·卡通改版.png'
    root['front_direction'] = 'Godot +Z'
    iron = material('M_SealForgedIron',(.38,.40,.40),.67,metallic=.05,grain_scale=550,bump=.00018)
    add_iron_surface(iron)
    wax = material('M_SealCoralWax',(.84,.24,.18),.52,grain_scale=145,bump=.00022)
    cream = material('M_SealCreamCap',(.96,.84,.64),.53,grain_scale=210,bump=.00021)
    teal = material('M_SealTealHelm',(.15,.50,.56),.56,grain_scale=230,bump=.00018)
    gold = material('M_SealGoldenInlay',(.94,.71,.26),.33,metallic=.4,grain_scale=200,bump=.00006)
    hemp = material('M_SealNaturalHemp',(.72,.58,.36),.83,grain_scale=400,bump=.00019)
    base = loft('IronTray',[
        rounded_ring(.330,.290,.023,0),rounded_ring(.338,.298,.025,.004),
        rounded_ring(.340,.300,.025,.010),rounded_ring(.340,.300,.025,.036,.0011),
        rounded_ring(.340,.300,.025,.060,.0018),rounded_ring(.336,.296,.023,.068,.0037),
        rounded_ring(.330,.290,.021,.071,.0031),rounded_ring(.304,.264,.019,.071,.0014),
        rounded_ring(.299,.259,.017,.067,.0008),rounded_ring(.298,.258,.017,.037),
        rounded_ring(.290,.250,.016,.027)],iron,root)
    bpy.ops.mesh.primitive_cube_add(size=1,location=(0,-.170,.036))
    cutter = bpy.context.object
    cutter.name = 'FrontPanelCutter'
    cutter.dimensions = (.253,.015,.043)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    bevel = cutter.modifiers.new('Rounded panel corners','BEVEL')
    bevel.width,bevel.segments = .008,4
    apply_modifier(cutter,bevel)
    cut = base.modifiers.new('Recessed front panel','BOOLEAN')
    cut.operation,cut.solver,cut.object = 'DIFFERENCE','EXACT',cutter
    apply_modifier(base,cut)
    bpy.data.objects.remove(cutter,do_unlink=True)
    bevel = base.modifiers.new('Worn panel lip','BEVEL')
    bevel.width,bevel.segments = .0012,2
    bevel.limit_method,bevel.use_clamp_overlap = 'ANGLE',True
    apply_modifier(base,bevel)
    normal = base.modifiers.new('Forged tray faces','WEIGHTED_NORMAL')
    normal.keep_sharp = True
    apply_modifier(base,normal)
    loft('PooledWax',[
        circle(.080,.027),circle(.118,.027,irregular=.0035),circle(.129,.032,irregular=.0048),
        circle(.133,.042,irregular=.0050),circle(.132,.054,irregular=.0042),circle(.124,.065,irregular=.0038),
        circle(.109,.068,irregular=.0026),circle(.090,.064,irregular=.0008),circle(.0815,.057),circle(.080,.045)],wax,root,closed=True)
    loft('WaxStampStem',[
        circle(.076,.043),circle(.078,.049),circle(.078,.065),circle(.090,.077,irregular=.0012),circle(.097,.087,irregular=.0018),
        circle(.097,.098,irregular=.0018),circle(.090,.112,irregular=.0013),circle(.077,.132,irregular=.0009),circle(.068,.154),circle(.069,.172),circle(.077,.184)],wax,press)
    loft('CreamPressCap',[
        circle(.063,.174),circle(.083,.177),circle(.104,.189),circle(.119,.208),circle(.127,.229),
        circle(.128,.246),circle(.123,.263),circle(.113,.276),circle(.098,.285),circle(.078,.290),
        circle(.050,.293),circle(.020,.294)],cream,press)
    rings = [circle(.093+.0117*math.cos(i*math.tau/16),.2935+.009*math.sin(i*math.tau/16)) for i in range(16)]
    wheel = loft('TealHelm',rings,teal,press,closed=True)
    for index in range(3):
        theta = math.pi/2+index*math.tau/3
        direction = Vector((math.cos(theta),math.sin(theta),0))
        across = Vector((-math.sin(theta),math.cos(theta),0))
        rings = []
        for radius,width,height in [(.008,.012,.008),(.018,.014,.010),(.069,.014,.010),(.087,.012,.008),(.093,.006,.005)]:
            center = direction*radius+Vector((0,0,.294))
            rings.append([tuple(center+across*(width*math.cos(i*math.tau/16))+Vector((0,0,height*math.sin(i*math.tau/16)))) for i in range(16)])
        spoke = loft('HelmSpoke%d'%index,rings,teal,press)
        union = wheel.modifiers.new('Joined spoke %d'%index,'BOOLEAN')
        union.operation,union.solver,union.object = 'UNION','EXACT',spoke
        apply_modifier(wheel,union)
        bpy.data.objects.remove(spoke,do_unlink=True)
    loft('GoldenHub',[circle(.016,.293,64),circle(.023,.299,64),circle(.024,.307,64),circle(.020,.314,64),circle(.012,.317,64),circle(.004,.318,64)],gold,press)
    accent = []
    for index in range(25):
        theta = math.radians(35+27*index/24)
        width = .0048*min(1,math.sqrt((min(index,24-index)+.2)/3))
        center = Vector((.093*math.cos(theta),.093*math.sin(theta),.3025))
        across = Vector((math.cos(theta),math.sin(theta),0))
        accent.append([tuple(center+across*(width*math.cos(i*math.tau/10))+Vector((0,0,.0007*math.sin(i*math.tau/10)))) for i in range(10)])
    loft('GoldenHelmAccent',accent,gold,press)
    rope([(-.134,-.070,.030),(-.134,-.071,.058),(-.145,-.073,.079),(-.171,-.078,.074),
          (-.182,-.086,.053),(-.184,-.095,.025),(-.180,-.104,.009),(-.162,-.111,.009),
          (-.151,-.112,.025),(-.147,-.109,.051),(-.148,-.105,.075),(-.162,-.108,.082),
          (-.181,-.117,.068),(-.185,-.123,.038),(-.181,-.125,.012),(-.172,-.122,.007)],hemp,root)
    meshes = [o for o in root.children_recursive if o.type=='MESH']
    for obj in meshes:
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000015)
        bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=.000015)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        bm.to_mesh(obj.data)
        bm.free()
        first_material = obj.data.materials[0]
        obj.data.materials.clear()
        obj.data.materials.append(first_material)
        for face in obj.data.polygons:
            face.material_index = 0
        apply_modifier(obj,obj.modifiers.new('Stable export triangles','TRIANGULATE'))
    bpy.ops.object.select_all(action='DESELECT')
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = base
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(65),island_margin=.012)
    bpy.ops.object.mode_set(mode='OBJECT')
    layers = skill_module('blender-texturing','smart_material')
    # run() rebuilds the shared group. Calling it separately per material erases
    # the input values and links on previously processed materials.
    reports = [layers.run(objects=[o.name for o in meshes],wear=0,grime=.035,
                          breakup=.22,scale=.012,edge_width=.003)]
    for obj,values in [(base,{'Wear':.48,'Grime':.22,'Breakup':.32,'Scale':.017,
                            'Under Color':layers._lin((.67,.68,.65)),'Under Metallic':.88,
                            'Under Roughness':.38,'Grime Color':layers._lin((.16,.18,.18))}),
                       (wheel,{'Wear':.13,'Grime':.06,'Breakup':.20,'Scale':.014,
                               'Under Color':layers._lin((.28,.57,.60)),'Under Metallic':0,
                               'Under Roughness':.57})]:
        group = next(n for n in obj.data.materials[0].node_tree.nodes if n.type=='GROUP')
        for key,value in values.items():
            group.inputs[key].default_value=value
    add_contact_polish(base)
    for mat in [iron,wax,cream,teal,gold,hemp]:
        group=next(n for n in mat.node_tree.nodes if n.type=='GROUP')
        assert group.inputs['Roughness'].default_value>.2
        reports.append({'material':mat.name,'roughness':group.inputs['Roughness'].default_value,
                        'wear':group.inputs['Wear'].default_value,'grime':group.inputs['Grime'].default_value,
                        'breakup':group.inputs['Breakup'].default_value})
    (OUTPUT/'material-layers.json').write_text(json.dumps(reports,indent=2),encoding='utf8')
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.overlay.show_overlays=False
            area.spaces.active.shading.type='MATERIAL'
            area.spaces.active.region_3d.view_location=Vector((0,0,.15))
            area.spaces.active.region_3d.view_distance=.78
            area.spaces.active.region_3d.view_rotation=Quaternion((.88,.47,.04,.05)).normalized()
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE))
    print(json.dumps({'stage':'modeled','objects':len(meshes),'vertices':sum(len(o.data.vertices) for o in meshes)}))

def check_asset(name='model-qa.json'):
    qa = skill_module('blender-asset-qa','qa_check')
    objects = [o.name for o in bpy.data.objects['SubmitControl'].children_recursive if o.type=='MESH']
    result = qa.run(objects=objects,profile='game',eps=.00008,tol=.003,max_tris=300000)
    (OUTPUT/name).write_text(json.dumps(result,indent=2),encoding='utf8')
    print(json.dumps({'pass':result['pass'],'errors':result['errors'],'warnings':result['warnings']}))
    return result

def bake_surface():
    root = bpy.data.objects['SubmitControl']
    source_objects = [o for o in root.children_recursive if o.type=='MESH']
    bpy.ops.object.select_all(action='DESELECT')
    duplicates = []
    for obj in source_objects:
        copy = obj.copy()
        copy.data = obj.data.copy()
        bpy.context.scene.collection.objects.link(copy)
        copy.parent = None
        copy.select_set(True)
        duplicates.append(copy)
    bpy.context.view_layer.objects.active = duplicates[0]
    bpy.ops.object.join()
    bake = bpy.context.object
    bake.name = 'SealSurfaceBake'
    for obj in source_objects:
        obj.hide_render=True
    baker = skill_module('blender-texture-baking','bake_maps')
    result = baker.run(low=bake.name,maps=['basecolor','roughness','metallic','normal'],res=1024,
                       samples=16,margin_px=8,out=str(OUTPUT/'textures'),name='SubmitSeal',device='GPU')
    (OUTPUT/'bake-report.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    bpy.data.objects.remove(bake,do_unlink=True)
    for obj in source_objects:
        obj.hide_render=False
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE))
    print('SEAL_BAKED')

def export_asset():
    root = bpy.data.objects['SubmitControl']
    objects = [o for o in root.children_recursive if o.type=='MESH']
    mat = bpy.data.materials.get('M_SubmitSealBaked') or bpy.data.materials.new('M_SubmitSealBaked')
    bsdf = next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    for node in list(mat.node_tree.nodes):
        if node.type not in ('BSDF_PRINCIPLED','OUTPUT_MATERIAL'):
            mat.node_tree.nodes.remove(node)
    baked = json.loads((OUTPUT/'bake-report.json').read_text(encoding='utf8'))
    for key,socket,data in [('basecolor','Base Color',False),('roughness','Roughness',True),('metallic','Metallic',True),('normal','Normal',True)]:
        image = bpy.data.images.load(bpy.path.abspath(baked['maps'][key]),check_existing=False)
        image.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
        image.pack()
        tex = mat.node_tree.nodes.new('ShaderNodeTexImage')
        tex.image = image
        out = tex.outputs['Color']
        if key=='normal':
            normal = mat.node_tree.nodes.new('ShaderNodeNormalMap')
            mat.node_tree.links.new(out,normal.inputs['Color'])
            out = normal.outputs['Normal']
        mat.node_tree.links.new(out,bsdf.inputs[socket])
    originals = {o.name:list(o.data.materials) for o in objects}
    indices = {o.name:[p.material_index for p in o.data.polygons] for o in objects}
    for obj in objects:
        obj.data.materials.clear()
        obj.data.materials.append(mat)
        for face in obj.data.polygons:
            face.material_index=0
    bpy.ops.object.select_all(action='DESELECT')
    for obj in [root,*root.children_recursive]:
        obj.select_set(True)
    bpy.context.view_layer.objects.active=root
    bpy.ops.export_scene.gltf(filepath=str(ASSET),export_format='GLB',use_selection=True,export_yup=True,
                             export_extras=True,export_animations=False,export_cameras=False,export_lights=False,export_tangents=True)
    bpy.context.view_layer.update()
    bounds = [o.matrix_world@v.co for o in objects for v in o.data.vertices]
    report = {'asset':str(ASSET),'sha256':hashlib.sha256(ASSET.read_bytes()).hexdigest(),
              'meshes':len(objects),'vertices':sum(len(o.data.vertices) for o in objects),
              'triangles':sum(len(o.data.polygons) for o in objects),
              'minimum':[min(p[a] for p in bounds) for a in range(3)],
              'maximum':[max(p[a] for p in bounds) for a in range(3)],'press_travel_m':.007}
    (OUTPUT/'model-check.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    for obj in objects:
        obj.data.materials.clear()
        for material_ in originals[obj.name]:
            obj.data.materials.append(material_)
        for face,index in zip(obj.data.polygons,indices[obj.name]):
            face.material_index=index
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE))
    print(json.dumps(report))

if __name__=='__main__':
    build_submit_seal()
    check_asset()
