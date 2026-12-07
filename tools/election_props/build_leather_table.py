"""Build the leather-topped election table through a verified GUI Blender MCP session."""
from pathlib import Path
import bpy
import bmesh
import numpy as np
import math
import json
import hashlib
import sys
from mathutils import Vector

ROOT = Path('F:/马尼拉godot/manila-godot')
OUTPUT = ROOT / 'docs/previews/table-leather-20261207'
SOURCE = OUTPUT / 'Manila_Leather_Table.blend'
ASSET = ROOT / 'demo/tropical_harbor_3d/assets/auction/leather_table.glb'
SKILLS = ROOT / '.godot/submit-seal-20261207/blender-skills/skills'


def noise_field(size, cells, seed):
    """Smooth repeatable value noise without an external image dependency."""
    rng = np.random.default_rng(seed)
    grid = rng.random((cells + 1, cells + 1)).astype(np.float32)
    axis = np.linspace(0, cells - .0001, size, dtype=np.float32)
    i = axis.astype(int)
    f = axis - i
    f = f * f * (3 - 2 * f)
    a = grid[i[:, None], i[None, :]] * (1-f[None, :]) + grid[i[:, None], i[None, :]+1] * f[None, :]
    b = grid[i[:, None]+1, i[None, :]] * (1-f[None, :]) + grid[i[:, None]+1, i[None, :]+1] * f[None, :]
    return a * (1-f[:, None]) + b * f[:, None]


def hide_grain(size, cells=510):
    rng=np.random.default_rng(72)
    centers=rng.uniform(.1,.9,(cells+2,cells+2,2)).astype(np.float32)
    axis=np.linspace(1,cells,size,dtype=np.float32)
    x,y=np.meshgrid(axis,axis)
    ix,iy=x.astype(int),y.astype(int)
    nearest=np.full_like(x,100)
    second=np.full_like(x,100)
    for dy in [-1,0,1]:
        for dx in [-1,0,1]:
            point=centers[iy+dy,ix+dx]
            distance=(ix+dx+point[...,0]-x)**2+(iy+dy+point[...,1]-y)**2
            second=np.minimum(second,np.maximum(nearest,distance))
            nearest=np.minimum(nearest,distance)
    return 1-np.exp(-(second-nearest)*7)


def image_map(name, rgb, data=False):
    size = rgb.shape[0]
    pixels = np.ones((size, size, 4), dtype=np.float32)
    pixels[:, :, :3] = np.clip(rgb, 0, 1)
    previous=bpy.data.images.get(name)
    if previous:
        bpy.data.images.remove(previous)
    image = bpy.data.images.new(name, width=size, height=size, alpha=False)
    image.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
    image.pixels.foreach_set(pixels.ravel())
    directory = OUTPUT / 'textures'
    directory.mkdir(parents=True, exist_ok=True)
    image.filepath_raw = str(directory / (name + '.png'))
    image.file_format = 'PNG'
    image.save()
    image.pack()
    return image


def pbr(name, color, height, roughness, metallic, physical_size):
    gy, gx = np.gradient(height, physical_size / height.shape[0])
    normals = np.stack([-gx, -gy, np.ones_like(gx)], axis=-1)
    normals /= np.linalg.norm(normals, axis=-1, keepdims=True)
    orm = np.stack([np.ones_like(roughness), roughness, np.broadcast_to(metallic, roughness.shape)], axis=-1)
    maps = {
        'Color': image_map(name + '_Color', color),
        'Normal': image_map(name + '_Normal', normals * .5 + .5, True),
        'ORM': image_map(name + '_ORM', orm, True),
    }
    material = bpy.data.materials.get('M_' + name) or bpy.data.materials.new('M_' + name)
    for node in list(material.node_tree.nodes):
        if node.type not in {'BSDF_PRINCIPLED','OUTPUT_MATERIAL'}:
            material.node_tree.nodes.remove(node)
    bsdf = next(n for n in material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Roughness'].default_value = 1
    bsdf.inputs['Metallic'].default_value = 1
    for key, image in maps.items():
        texture = material.node_tree.nodes.new('ShaderNodeTexImage')
        texture.image = image
        if key == 'Color':
            material.node_tree.links.new(texture.outputs['Color'], bsdf.inputs['Base Color'])
        elif key == 'Normal':
            normal = material.node_tree.nodes.new('ShaderNodeNormalMap')
            material.node_tree.links.new(texture.outputs['Color'], normal.inputs['Color'])
            material.node_tree.links.new(normal.outputs['Normal'], bsdf.inputs['Normal'])
        else:
            channels = material.node_tree.nodes.new('ShaderNodeSeparateColor')
            material.node_tree.links.new(texture.outputs['Color'], channels.inputs[0])
            material.node_tree.links.new(channels.outputs['Green'], bsdf.inputs['Roughness'])
            material.node_tree.links.new(channels.outputs['Blue'], bsdf.inputs['Metallic'])
    return material


def make_materials():
    size = 2048
    axis = np.linspace(-1.5, 1.5, size, dtype=np.float32)
    x, y = np.meshgrid(axis, axis)
    radius = np.hypot(x, y)
    angle = np.arctan2(y, x)
    broad = noise_field(size, 7, 51)
    medium = noise_field(size, 44, 63)
    fine = noise_field(size, 680, 19)
    # Wear follows the places hands and cards repeatedly contact the rim.
    worn = np.zeros_like(x)
    for a, intensity, width in [(-1.45, .32, .31), (-2.55, .22, .30), (.16, .18, .24), (2.1, .12, .20)]:
        delta = np.arctan2(np.sin(angle-a), np.cos(angle-a))
        worn += intensity * np.exp(-((radius-1.25)/.17)**2-(delta/width)**2)
    worn *= .5 + .7 * medium
    # Dense hide grain plus sparse, shallow flex marks. Relief remains in the normal map.
    grain = hide_grain(size)
    height = (fine-.5)*.00005 + grain*.00016
    creases = np.zeros_like(x)
    for cx, cy, length, rotation in [(-.9,.38,.16,.4),(.8,-.7,.21,-.7),(-.45,-1.08,.15,.1),(.85,.65,.13,1.3)]:
        along = (x-cx)*math.cos(rotation)+(y-cy)*math.sin(rotation)
        across = -(x-cx)*math.sin(rotation)+(y-cy)*math.cos(rotation)
        creases += np.exp(-(along/length)**4-((across+.006*np.sin(along*30))/.0025)**2)
    height -= creases*.00019
    # A thin saddle-stitch row has a raised thread and indented needle entry.
    stitch_radius = 1.379
    arc = ((angle + math.pi) * stitch_radius) % .019
    stitch = np.exp(-((radius-stitch_radius)/.00115)**2) * np.clip((.0065-np.abs(arc-.0095))/.0014,0,1)
    needle = np.exp(-((radius-stitch_radius)/.0018)**2) * np.exp(-((arc-.0028)/.0011)**2)
    groove = np.exp(-((radius-1.389)/.0015)**2)
    height += stitch*.00048 - needle*.00028 - groove*.00016
    base = np.array([55, 104, 115],dtype=np.float32)/255
    color = np.broadcast_to(base,(size,size,3)).copy()
    color += ((broad-.5)*.055+(medium-.5)*.014+(grain-.5)*.016)[...,None]
    color += worn[...,None]*np.array([.18,.13,.045])
    color -= (creases*.018+groove*.020+needle*.055)[...,None]
    color = color*(1-stitch[...,None]*.72) + np.array([.56,.59,.49])*stitch[...,None]*.72
    rough = np.clip(.72+(broad-.5)*.14+(fine-.5)*.07-worn*.30-stitch*.14,.48,.86)
    leather = pbr('TableLeather',color,height,rough,0,3)

    size = 1024
    u,v = np.meshgrid(np.linspace(0,1,size,dtype=np.float32),np.linspace(0,1,size,dtype=np.float32))
    broad = noise_field(size,9,11)
    fine = noise_field(size,260,15)
    grain = np.sin(v*385 + 3*np.sin(u*9)+2*np.sin(u*32))
    pores = np.clip((np.sin(v*1060+3*np.sin(u*13))-.72)*3,0,1)
    color = np.array([79,52,34])/255 + (grain*.019+(broad-.5)*.050+(fine-.5)*.015-pores*.017)[...,None]
    wood = pbr('TableWalnut',color,grain*.000085-pores*.00015, .64+(broad-.5)*.17,0,1)
    oxide = noise_field(size,18,44)
    hammered = noise_field(size,65,60)
    edge = np.exp(-((v-.06)/.048)**2)+np.exp(-((v-.94)/.048)**2)
    exposed = np.clip(edge*(noise_field(size,40,80)-.43)*3,0,1)
    color = np.array([65,69,67])/255+(oxide-.5)[...,None]*.07
    color = color*(1-exposed[...,None])+np.array([.63,.65,.64])*exposed[...,None]
    metal = pbr('TableIron',color,(hammered-.5)*.00028, .78-exposed*.35+(oxide-.5)*.1,exposed, .8)
    return leather,wood,metal


def mesh_object(name, verts, faces, material, parent):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    mesh.materials.append(material)
    mesh.update()
    obj = bpy.data.objects.new(name,mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    bm=bmesh.new();bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(mesh);bm.free()
    for face in mesh.polygons:
        face.use_smooth=True
    mesh.set_sharp_from_angle(angle=math.radians(40))
    return obj


def round_section(name, profile, material, parent, segments=192, planar=False, closed=True, start=0, sweep=math.tau):
    """A closed radial profile makes a ring. An open profile is capped as a solid disk."""
    full = abs(sweep-math.tau)<1e-8
    count = segments if full else segments+1
    verts=[]
    for r,z in profile:
        for i in range(count):
            a=start+sweep*i/segments
            verts.append((r*math.cos(a),r*math.sin(a),z))
    faces=[]
    for row in range(len(profile) if closed else len(profile)-1):
        next_row=(row+1)%len(profile)
        for i in range(segments):
            j=(i+1)%count
            faces.append((row*count+i,row*count+j,next_row*count+j,next_row*count+i))
    if not closed:
        faces.extend([tuple(reversed(range(count))),tuple((len(profile)-1)*count+i for i in range(count))])
    elif not full:
        faces.extend([tuple(row*count for row in range(len(profile))),tuple(row*count+count-1 for row in reversed(range(len(profile))) )])
    obj=mesh_object(name,verts,faces,material,parent)
    uv=obj.data.uv_layers.new(name='UVMap')
    for face in obj.data.polygons:
        angles=[]
        for li in face.loop_indices:
            co=obj.data.vertices[obj.data.loops[li].vertex_index].co
            angles.append((math.atan2(co.y,co.x)%(math.tau))/math.tau)
        wraps=max(angles)-min(angles)>.5
        for li,a in zip(face.loop_indices,angles):
            vertex=obj.data.loops[li].vertex_index
            co=obj.data.vertices[vertex].co
            if planar or (not closed and len(face.vertices)>4):
                uv.data[li].uv=(co.x/3+.5,co.y/3+.5)
            elif not full and face.index>=segments*len(profile):
                uv.data[li].uv=(math.hypot(co.x,co.y),co.z)
            else:
                # Broad top annulus maps radially, other surfaces follow the cross-section.
                row=vertex//count
                t=row/(len(profile)-1)
                uv.data[li].uv=((a+int(wraps and a<.5))*4,t)
    return obj


def build():
    # The imported original is a reference in this task-owned scene only.
    original=bpy.data.objects.get('Table')
    if original is None:
        bpy.ops.import_scene.gltf(filepath=str(ROOT/'demo/tropical_harbor_3d/assets/auction/deck_world.glb'))
        original=bpy.data.objects['Table']
    support_mesh=original.data.copy()
    bm=bmesh.new();bm.from_mesh(support_mesh)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00001)
    seen=set();remove=[]
    for v in bm.verts:
        if v in seen:continue
        todo=[v];seen.add(v);island=[]
        while todo:
            cur=todo.pop();island.append(cur)
            for e in cur.link_edges:
                other=e.other_vert(cur)
                if other not in seen:seen.add(other);todo.append(other)
        if min(v.co.z for v in island)>.99:
            remove.extend(island)
    bmesh.ops.delete(bm,geom=remove,context='VERTS')
    bm.to_mesh(support_mesh);bm.free()
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj,do_unlink=True)
    root=bpy.data.objects.new('LeatherTable',None)
    bpy.context.scene.collection.objects.link(root)
    leather,wood,iron=make_materials()
    support=bpy.data.objects.new('OriginalPedestal',support_mesh)
    bpy.context.scene.collection.objects.link(support)
    support.parent=root
    support.data.materials.clear();support.data.materials.append(wood)
    for poly in support.data.polygons:poly.material_index=0
    uv=support.data.uv_layers.active or support.data.uv_layers.new(name='UVMap')
    for poly in support.data.polygons:
        for li in poly.loop_indices:
            co=support.data.vertices[support.data.loops[li].vertex_index].co
            normal=poly.normal
            if abs(normal.z)>max(abs(normal.x),abs(normal.y)):
                uv.data[li].uv=(co.x*1.7,co.y*1.7)
            else:
                uv.data[li].uv=(co.z*1.7,(co.y if abs(normal.x)>abs(normal.y) else co.x)*1.7)
    round_section('SolidBacking',[(1.395,1.0),(1.402,1.007),(1.402,1.098),(1.398,1.099)],wood,root,closed=False)
    round_section('LeatherSurface',[(1.398,1.099),(1.400,1.101),(1.399,1.103),(1.396,1.105)],leather,root,closed=False,planar=True)
    # Eight fitted curved hardwood edging segments, with shallow exposed edge wear.
    profile=[(1.402,1.0),(1.471,1.0),(1.481,1.009),(1.481,1.096),(1.476,1.103),(1.469,1.105),(1.405,1.105),(1.400,1.101)]
    for i in range(8):
        obj=round_section('WalnutEdge_%02d'%i,profile,wood,root,segments=32,start=i*math.tau/8+.00012,sweep=math.tau/8-.00024)
        # Small contact dents break the outer lip without disturbing the working plane.
        for v in obj.data.vertices:
            r=math.hypot(v.co.x,v.co.y)
            a=math.atan2(v.co.y,v.co.x)
            if r>1.47:
                wear=0
                for center,amount,width in [(-1.3,.0028,.025),(-2.55,.0018,.018),(.4,.0022,.021),(2.6,.0015,.018)]:
                    delta=math.atan2(math.sin(a-center),math.cos(a-center))
                    wear+=amount*math.exp(-(delta/width)**2)
                v.co.x*=1-wear/r;v.co.y*=1-wear/r
        obj.data.update()
    round_section('IronHoop',[(1.481,1.017),(1.489,1.017),(1.492,1.021),(1.492,1.052),(1.489,1.056),(1.481,1.056)],iron,root)
    # Small flush fasteners secure the hoop to the solid substrate.
    for i in range(24):
        a=(i+.5)*math.tau/24
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=6,radius=1,location=(1.489*math.cos(a),1.489*math.sin(a),1.0365))
        rivet=bpy.context.object;rivet.name='IronRivet_%02d'%i;rivet.parent=root
        rivet.scale=(.011,.011,.004)
        rivet.rotation_euler=Vector((math.cos(a),math.sin(a),0)).to_track_quat('Z','Y').to_euler()
        bpy.ops.object.transform_apply(location=False,rotation=True,scale=True)
        rivet.data.materials.append(iron)
        for poly in rivet.data.polygons:poly.use_smooth=True
    bpy.context.scene.unit_settings.system='METRIC'
    bpy.context.scene.unit_settings.scale_length=1
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE))
    print('TABLE_MODELED',len(root.children_recursive))


def verify_export():
    root=bpy.data.objects['LeatherTable']
    objects=[obj for obj in root.children_recursive if obj.type=='MESH']
    for obj in list(bpy.data.objects):
        if obj.type=='MESH' and obj not in objects:
            bpy.data.objects.remove(obj,do_unlink=True)
    sys.path.insert(0,str(SKILLS/'blender-asset-qa/scripts'))
    import qa_check
    qa=qa_check.run(objects=[o.name for o in objects],profile='game',eps=.00008,tol=.003)
    (OUTPUT/'model-qa.json').write_text(json.dumps(qa,indent=2),encoding='utf8')
    print(json.dumps({'pass':qa['pass'],'errors':qa['errors'],'warnings':qa['warnings']}))
    assert qa['pass'],qa['errors']
    # Material batches keep the editable rim pieces and fasteners in the source.
    bpy.ops.object.select_all(action='DESELECT')
    copies=[]
    for source in objects:
        obj=source.copy();obj.data=source.data.copy()
        bpy.context.scene.collection.objects.link(obj);obj.parent=None
        bm=bmesh.new();bm.from_mesh(obj.data)
        bmesh.ops.triangulate(bm,faces=[face for face in bm.faces if len(face.verts)>4])
        bm.to_mesh(obj.data);bm.free()
        copies.append(obj)
    batches=[]
    groups={name:[o for o in copies if o.data.materials[0].name==name]
            for name in ['M_TableLeather','M_TableWalnut','M_TableIron']}
    for name,selected in groups.items():
        bpy.ops.object.select_all(action='DESELECT')
        for obj in selected:obj.select_set(True)
        bpy.context.view_layer.objects.active=selected[0]
        bpy.ops.object.join()
        batch=bpy.context.object;batch.name={'M_TableLeather':'TableLeather','M_TableWalnut':'TableTimber','M_TableIron':'TableIron'}[name]
        batches.append(batch)
    bpy.ops.object.select_all(action='DESELECT')
    for obj in batches:obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(ASSET),export_format='GLB',use_selection=True,export_yup=True,export_apply=True,
        export_animations=False,export_cameras=False,export_lights=False,export_tangents=True)
    bounds=[o.matrix_world@v.co for o in objects for v in o.data.vertices]
    stats={'source_meshes':len(objects),'vertices':sum(len(o.data.vertices) for o in objects),
           'triangles':sum(sum(len(p.vertices)-2 for p in o.data.polygons) for o in objects),
           'min':[min(p[i] for p in bounds) for i in range(3)],'max':[max(p[i] for p in bounds) for i in range(3)],
           'working_surface_height':1.105,'runtime_meshes':len(batches),'materials':3,'images':9,
           'sha256':hashlib.sha256(ASSET.read_bytes()).hexdigest()}
    (OUTPUT/'model-check.json').write_text(json.dumps(stats,indent=2),encoding='utf8')
    for obj in batches:bpy.data.objects.remove(obj,do_unlink=True)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE))
    print(json.dumps(stats))


if __name__=='__main__':
    build()
    verify_export()
