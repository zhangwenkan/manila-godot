"""Editable deck prop variation, invoked only through GUI Blender MCP.

The low shot locker is a decorative game prop, borrowing the reference's dark
iron balls and worn storage timber. Coordinates are the ship's unrotated frame.
"""
import bpy, bmesh, math, json
import numpy as np
from pathlib import Path
from mathutils import Matrix, Vector

REMOVED_BARRELS = ('Cabin port cask', 'Mast aft cask', 'Starboard rail cask')
CRATE_OLD = (1.25, -3.28, .30)
CRATE_NEW = (-4.10, -1.35, .30)
SHOT_CENTER = (2.72, 2.83, -.014)

def _iron_material(output):
    name='Shot locker weathered iron'
    material=bpy.data.materials.get(name) or bpy.data.materials.new(name)
    material.use_nodes=True
    nodes=material.node_tree.nodes
    nodes.clear()
    for old_image in list(bpy.data.images):
        if old_image.name.startswith('ShotLocker_') and old_image.users==0:
            bpy.data.images.remove(old_image)
    shader=nodes.new('ShaderNodeBsdfPrincipled')
    shader.inputs['Specular IOR Level'].default_value=.32
    out=nodes.new('ShaderNodeOutputMaterial')
    material.node_tree.links.new(shader.outputs['BSDF'],out.inputs['Surface'])
    module={}
    path=Path(__file__).parent/'deck_weight_surface.py'
    exec(compile(path.read_text(encoding='utf8'),str(path),'exec'),module)
    size=512
    v,u=np.mgrid[0:size,0:size].astype(np.float32)/size
    rng=np.random.default_rng(711)
    # Spherical fields join across the UV seam and stay quiet at the poles.
    direction=np.stack((np.cos(u*math.tau)*np.sin(v*math.pi),
                        np.sin(u*math.tau)*np.sin(v*math.pi),np.cos(v*math.pi)),axis=-1)
    def field(frequency,seed):
        gen=np.random.default_rng(seed)
        result=np.zeros_like(u)
        for _ in range(6):
            axis=gen.normal(size=3);axis/=np.linalg.norm(axis)
            result+=np.sin((direction@axis)*frequency+gen.uniform(0,math.tau))/6
        return result
    cloud=field(9,61)
    scale=field(32,62)
    grain=field(155,63)
    rust=.60*np.clip((cloud+.50*scale+.12*grain-.22)*3,0,.75)
    rubbed=np.clip((field(15,64)-.12)*2.5,0,.5)*(1-rust)
    pits=np.zeros_like(u)
    for i in range(160):
        axis=rng.normal(size=3);axis/=np.linalg.norm(axis)
        pits+=np.exp(-(1-direction@axis)/rng.uniform(.00006,.0005))
    pigment=.91+.25*cloud+.20*scale+.055*grain-.27*pits+.22*rubbed
    color=np.array([.295,.302,.300])[None,None,:]*pigment[:,:,None]
    color=color*(1-rust[:,:,None])+np.array([.26,.205,.155])[None,None,:]*rust[:,:,None]
    color=np.clip(color,0,1)
    rough=np.clip(.68+.14*scale+.20*rust+.10*pits-.20*rubbed,.48,.93)
    metallic=np.clip(.72-.64*rust-.22*pits,.1,.8)
    # Fine cast pits and interrupted grinding along the mould join.
    seam=np.exp(-((v-.5-.0015*np.sin(u*31))/.0024)**2)
    seam*=np.clip(.35+field(12,68),0,1)
    height=.00038*scale+.00009*grain-.00095*pits+.00018*seam
    dy,dx=np.gradient(height)
    normal=np.stack((-dx*size*1.6,-dy*size*1.6,np.ones_like(u)),axis=-1)
    normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
    for suffix,pixels,space,input_name in [('Color',color,'sRGB','Base Color'),('Roughness',np.repeat(rough[:,:,None],3,axis=2),'Non-Color','Roughness'),('Metallic',np.repeat(metallic[:,:,None],3,axis=2),'Non-Color','Metallic'),('Normal',normal*.5+.5,'Non-Color','Normal')]:
        image=module['_packed_image']('ShotLocker_'+suffix,pixels,output,space)
        tex=nodes.new('ShaderNodeTexImage');tex.image=image
        if suffix=='Normal':
            convert=nodes.new('ShaderNodeNormalMap');convert.uv_map='UVMap'
            material.node_tree.links.new(tex.outputs['Color'],convert.inputs['Color'])
            material.node_tree.links.new(convert.outputs['Normal'],shader.inputs[input_name])
        else:
            material.node_tree.links.new(tex.outputs['Color'],shader.inputs[input_name])
    material.diffuse_color=(.04,.045,.041,1)
    return material

def create_shot_locker(environment, output):
    helper={}
    path=Path(__file__).parent/'build_deck_reference.py'
    code=path.read_text(encoding='utf8')
    helper.update(bpy=bpy,bmesh=bmesh,environment=environment)
    exec(compile(code[code.index('def add_mesh('):code.index('def beam(')],str(path)+':box','exec'),helper)
    box=helper['box']
    wood=bpy.data.materials['Reference oak joinery']
    edge=bpy.data.materials['Reference worn oak edges']
    iron=_iron_material(output)
    objects=[]
    c=Vector(SHOT_CENTER)
    def timber(label,center,size,mat=wood,bevel=.004,angle=0):
        obj=box('Shot locker '+label,c+Vector(center),size,mat,bevel,angle)
        objects.append(obj)
        return obj
    # Two low skids, separated floor boards, lower front lip and taller back.
    for x in [-.36,.36]:
        timber('skid', (x,0,.023),(.09,.66,.046),edge,.005)
    for i in range(4):
        timber('floor %d'%i,(0,(i-1.5)*.154,.068),(1.02,.150,.044))
    for side in [-1,1]:
        levels=2 if side==-1 else 3
        for i in range(levels):
            obj=timber('side %d plank %d'%(side,i),(0,side*.325,.134+i*.092),(1.02,.048,.088),wood if i%2 else edge,.003)
            # Sparse small end chips; broad faces remain flat and useful as boards.
            for vertex in obj.data.vertices:
                if vertex.co.x>.49 and vertex.co.z>0 and i==0:
                    vertex.co.z-=.007
        for x in [-.405,.405]:
            timber('strap %d'%side,(x,side*.352,.17 if side==-1 else .216),(.047,.006,.228 if side==-1 else .32),iron,.0009)
    for side in [-1,1]:
        for i in range(3):
            timber('end %d plank %d'%(side,i),(side*.494,0,.134+i*.092),(.032,.600,.088),wood,.003)
        timber('end top worn rail %d'%side,(side*.494,0,.379),(.055,.640,.034),edge,.003)
    # One missing upper shot breaks the perfect display pyramid. Lower shots
    # stay on the floor; the single upper shot sits in a three-shot hollow.
    radii=[.130,.129,.131,.1305,.1295,.130,.130]
    xy=[(-.294,-.145),(-.017,-.150),(.278,-.128),
        (-.283,.128),(-.004,.128),(.280,.143)]
    centers=[Vector((x,y,.090+radii[i]+.0007)) for i,(x,y) in enumerate(xy)]
    p1,p2,p3=[centers[i] for i in (0,1,3)]
    r1,r2,r3=[radii[i]+radii[6]+.0005 for i in (0,1,3)]
    ex=(p2-p1).normalized();d=(p2-p1).length
    i=ex.dot(p3-p1);ey=(p3-p1-i*ex).normalized();j=ey.dot(p3-p1)
    x=(r1*r1-r2*r2+d*d)/(2*d)
    y=(r1*r1-r3*r3+i*i+j*j-2*i*x)/(2*j)
    ez=ex.cross(ey)
    if ez.z<0:ez=-ez
    centers.append(p1+x*ex+y*ey+math.sqrt(r1*r1-x*x-y*y)*ez)
    for index,center in enumerate(centers):
        radius=radii[index]
        bpy.ops.mesh.primitive_uv_sphere_add(segments=56,ring_count=28,radius=radius,location=c+center)
        obj=bpy.context.object;obj.name='Shot locker cast shot %02d'%(index+1)
        for collection in list(obj.users_collection):collection.objects.unlink(obj)
        environment.objects.link(obj)
        obj.data.materials.append(iron)
        obj.rotation_euler=(.19*index,.31*index,.53*index)
        # Small inward casting flaws affect the outline without turning the
        # shot into an irregular rock. Each shot has a different cast pattern.
        gen=np.random.default_rng(420+index)
        dents=[]
        for _ in range(19):
            axis=Vector(gen.normal(size=3)).normalized()
            dents.append((axis,gen.uniform(.004,.018),gen.uniform(.00035,.00135)))
        for vertex in obj.data.vertices:
            n=vertex.co.normalized()
            inset=sum(depth*math.exp(-(1-n.dot(axis))/width) for axis,width,depth in dents)
            vertex.co=n*(radius-min(inset,.0022))
        # Actual lower silhouette is within a millimetre of the wooden floor.
        if index<6:
            bottom=min((obj.rotation_euler.to_matrix()@v.co).z for v in obj.data.vertices)
            obj.location.z=c.z+.090+.0006-bottom
        for polygon in obj.data.polygons:polygon.use_smooth=True
        objects.append(obj)
    for obj in objects:
        obj['reference_detail']=True
        obj['deck_prop_variety']=True
    return objects

def apply_to_existing(environment,output):
    ns={}
    path=Path(__file__).parent/'remove_marked_deck_barrels.py'
    exec(compile(path.read_text(encoding='utf8'),str(path),'exec'),ns)
    signature=ns['source_signature']
    targets=[o for o in environment.objects if o.name.startswith(REMOVED_BARRELS)]
    crate=[o for o in environment.objects if o.name.startswith('Cargo crate')]
    assert len(targets)==114 and len(crate)==27,(len(targets),len(crate))
    protected={o.name:signature(o) for o in environment.objects if o not in targets and o not in crate}
    rotation=Matrix.Rotation(math.radians(-40),4,'Z')
    delta=rotation.to_3x3()@(Vector(CRATE_NEW)-Vector(CRATE_OLD))
    crate_before={o.name:signature(o) for o in crate}
    crate_matrices={o.name:o.matrix_world.copy() for o in crate}
    for obj in crate:obj.location+=delta
    for obj in targets:bpy.data.objects.remove(obj,do_unlink=True)
    new_objects=create_shot_locker(environment,output)
    for obj in new_objects:
        obj.matrix_world=rotation@obj.matrix_world
        obj['reference_rotated']=True
    assert protected=={name:signature(bpy.data.objects[name]) for name in protected}
    # Undo the translation temporarily in memory only to check complete source equivalence.
    moved_matrices={o.name:o.matrix_world.copy() for o in crate}
    for obj in crate:
        obj.matrix_world=crate_matrices[obj.name]
        assert signature(obj)==crate_before[obj.name]
        obj.matrix_world=moved_matrices[obj.name]
    report={'removed_barrels':list(REMOVED_BARRELS),'removed_parts':len(targets),'moved_crate_parts':len(crate),
        'crate_delta_blender':list(delta),'crate_before':crate_before,'protected_source_objects':len(protected),
        'protected_source_signatures':protected,'new_objects':[o.name for o in new_objects],
        'shot_ball_count':7,'nominal_ball_radius':.13,'source_parts':len(environment.objects)}
    (output/'source-check.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print('PROP_VARIETY',json.dumps({k:v for k,v in report.items() if k not in ('protected_source_signatures','crate_before','new_objects')}))
    return report
