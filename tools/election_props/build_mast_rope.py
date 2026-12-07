"""Author the mast's continuous, tucked hemp line inside verified GUI Blender MCP."""
import bpy
import bmesh
import json
import math
import hashlib
from pathlib import Path
from mathutils import Vector, Matrix
from math import sin, cos, pi, tau

OLD_ROPES = ('Mast working line binding', 'Mast binding tucked end', 'Mast hanging working bight')
NAME = 'Mainmast natural bound rope'
MAST = Vector((-3.10, -.20, 0))
PROFILE = [(-.015,.292),(.35,.283),(1.9,.250),(3.0,.228),(5.8,.210),(10.2,.170)]


def mast_radius(z, angle):
    radius = PROFILE[-1][1]
    for (lower, r0), (upper, r1) in zip(PROFILE, PROFILE[1:]):
        if z <= upper:
            radius = r0 + (r1-r0)*(z-lower)/(upper-lower)
            break
    # Same three broad adzed faces as the existing mast, not a circular proxy.
    for cut in (-1.45, .52, 2.52):
        c = cos(angle-cut)
        if c > .962:
            radius = min(radius, radius*.962/c)
    return radius


def polar(angle, height, stand_off):
    radius = mast_radius(height, angle) + stand_off
    return MAST + Vector((radius*cos(angle), radius*sin(angle), height))


def _curve(points, spacing=.006, labels=None):
    points = [Vector(p) for p in points]
    dense = []
    dense_labels=[]
    for i in range(len(points)-1):
        p0, p1 = points[max(0,i-1)], points[i]
        p2, p3 = points[i+1], points[min(len(points)-1,i+2)]
        count = max(8, math.ceil((p2-p1).length / spacing)*3)
        for k in range(count):
            t = k/count
            dense.append(.5*((2*p1)+(-p0+p2)*t+(2*p0-5*p1+4*p2-p3)*t*t+(-p0+3*p1-3*p2+p3)*t*t*t))
            if labels: dense_labels.append(labels[i])
    dense.append(points[-1])
    if labels: dense_labels.append(labels[-1])
    output = [dense[0]]
    output_labels=[dense_labels[0]] if labels else []
    remainder = spacing
    for sample,(a, b) in enumerate(zip(dense, dense[1:])):
        delta = b-a
        length = delta.length
        while length >= remainder and length > 1e-10:
            a = a+delta*(remainder/length)
            output.append(a)
            if labels: output_labels.append(dense_labels[sample])
            delta = b-a
            length = delta.length
            remainder = spacing
        remainder -= length
    if (output[-1]-points[-1]).length > .00001:
        output.append(points[-1])
        if labels: output_labels.append(labels[-1])
    return (output,output_labels) if labels else output


def _make_path():
    points, labels = [], []
    def append(part, label):
        if points and (points[-1]-part[0]).length < 1e-7:
            part = part[1:]
        points.extend(part)
        labels.extend([label]*len(part))
    # Short end points down; its upper shoulder bends continuously into turn one.
    radial=Vector((cos(-.6),sin(-.6),0))
    lateral=Vector((-sin(-.6),cos(-.6),0))
    def knot_point(r,side,z):
        return MAST+radial*r+lateral*side+Vector((0,0,z))
    def bezier(a,b,c,d,count=10):
        return [(1-t)**3*a+3*(1-t)**2*t*b+3*(1-t)*t*t*c+t**3*d for t in [i/count for i in range(count+1)]]
    append([knot_point(.349,-.008,.96),knot_point(.352,-.004,1.10),
                   knot_point(.355,0,1.26),knot_point(.355,0,1.38)],'short_tail')
    start=polar(-.30,1.49,.023)
    tangent=Vector((-sin(-.30),cos(-.30),.035)).normalized()
    append(bezier(points[-1],knot_point(.355,0,1.48),start-tangent*.10,start),'short_tail')
    turns = []
    for i in range(121):
        t = i/120
        angle = -.30+tau*2.85*t
        height = 1.49 + .183*t + .003*sin(tau*3*t) + .0015*sin(tau*7*t)
        clearance = .023
        turns.append(polar(angle,height,clearance))
    append(turns, 'wrap')
    # Continue the winding direction, cross OUTSIDE the turns, then take a
    # compact half hitch around the standing short end beneath the binding.
    append([turns[-1],polar(-1.09,1.689,.041),polar(-.91,1.662,.078),
                   polar(-.72,1.580,.077),knot_point(.400,.050,1.53),
                   knot_point(.406,.0514,1.49)], 'locking_cross')
    append(bezier(points[-1],knot_point(.406,.0514,1.44),knot_point(.395,.0514,1.410),
                   knot_point(.355,.0514,1.410)),'locking_cross')
    hitch=[]
    for i in range(25):
        t=i/24
        angle=pi/2+tau*t
        hitch.append(knot_point(.355+.0514*cos(angle),.0514*sin(angle),1.410-.075*t))
    append(hitch,'locking_hitch')
    append([points[-1],knot_point(.317,.053,1.323),knot_point(.303,.057,1.28),
                   knot_point(.333,.073,1.16),knot_point(.350,.081,.98),
                   knot_point(.355,.080,.77),knot_point(.350,.080,.60),
                   knot_point(.349,.078,.55)],'long_tail')
    # Smooth all transitions together, including entry/exit tangents at the knot.
    return _curve(points,spacing=.006,labels=labels)


def _rope_material(out):
    import numpy as np
    size = 512
    y,x = np.mgrid[0:size,0:size].astype(np.float64)/size
    # Long individual fibres follow the laid strands. Broad bands identify the
    # strand troughs; shallow finer fibres remain directional rather than speckle.
    fibre = .5*np.sin(tau*(57*y + .16*np.sin(tau*x))) + .27*np.sin(tau*(103*y + x))
    wear = .5+.5*np.sin(tau*(3*x+2*y))
    trough = (.5-.5*np.cos(tau*3*y))**7
    tone = 1 + .035*fibre + .035*(wear-.5) - .105*trough
    rgb = np.stack([.69*tone,.575*tone,.405*tone],axis=-1)
    rough = np.clip(.84+.055*fibre+.035*trough, .74,.96)
    height = .38*fibre+.35*np.cos(tau*3*y)
    dx=(np.roll(height,-1,1)-np.roll(height,1,1))*.12
    dy=(np.roll(height,-1,0)-np.roll(height,1,0))*.42
    normal=np.stack([-dx,-dy,np.ones_like(dx)],axis=-1)
    normal/=np.linalg.norm(normal,axis=-1)[...,None]
    arrays={'Color':rgb,'Roughness':np.repeat(rough[...,None],3,axis=-1),'Normal':normal*.5+.5}
    mat=bpy.data.materials.get('Mainmast laid hemp rope') or bpy.data.materials.new('Mainmast laid hemp rope')
    mat.use_nodes=True
    nodes=mat.node_tree.nodes
    nodes.clear()
    output=nodes.new('ShaderNodeOutputMaterial')
    bsdf=nodes.new('ShaderNodeBsdfPrincipled')
    mat.node_tree.links.new(bsdf.outputs['BSDF'],output.inputs['Surface'])
    bsdf.inputs['Specular IOR Level'].default_value=.22
    bsdf.inputs['Roughness'].default_value=.85
    uv=nodes.new('ShaderNodeUVMap'); uv.uv_map='UVMap'
    report={}
    for suffix,array in arrays.items():
        name='MastHemp_'+suffix
        img=bpy.data.images.get(name)
        if img: bpy.data.images.remove(img)
        img=bpy.data.images.new(name,width=size,height=size,alpha=True)
        img.colorspace_settings.name='sRGB' if suffix=='Color' else 'Non-Color'
        rgba=np.concatenate([array,np.ones((size,size,1))],axis=-1).astype(np.float32)
        img.pixels.foreach_set(rgba.ravel())
        img.filepath_raw=str(out/(name+'.png')); img.file_format='PNG'; img.save(); img.pack()
        tex=nodes.new('ShaderNodeTexImage'); tex.image=img; tex.interpolation='Linear'; tex.extension='REPEAT'
        mat.node_tree.links.new(uv.outputs['UV'],tex.inputs['Vector'])
        if suffix=='Normal':
            n=nodes.new('ShaderNodeNormalMap'); n.inputs['Strength'].default_value=.65
            mat.node_tree.links.new(tex.outputs['Color'],n.inputs['Color'])
            mat.node_tree.links.new(n.outputs['Normal'],bsdf.inputs['Normal'])
        else:
            mat.node_tree.links.new(tex.outputs['Color'],bsdf.inputs['Base Color' if suffix=='Color' else suffix])
        report[name]={'size':size,'packed':bool(img.packed_file),'sha256':hashlib.sha256(Path(img.filepath_raw).read_bytes()).hexdigest()}
    mat.diffuse_color=(.435,.29,.145,1)
    return mat,report


def build_mast_rope(environment, out, rotated=True):
    out=Path(out); out.mkdir(parents=True,exist_ok=True)
    for obj in list(environment.objects):
        if obj.name in OLD_ROPES or obj.name == NAME:
            bpy.data.objects.remove(obj,do_unlink=True)
    mat,images=_rope_material(out)
    points,labels=_make_path()
    sides=24
    vertices=[]
    length=0
    lengths=[]
    frame=None
    previous_tangent=None
    for i,p in enumerate(points):
        if i: length+=(p-points[i-1]).length
        lengths.append(length)
        tangent=(points[min(i+1,len(points)-1)]-points[max(i-1,0)]).normalized()
        if frame is None:
            frame=tangent.cross(Vector((1,0,0))).normalized()
        else:
            frame=previous_tangent.rotation_difference(tangent)@frame
            frame=(frame-tangent*frame.dot(tangent)).normalized()
        second=tangent.cross(frame).normalized()
        previous_tangent=tangent
        phase=tau*length/.165
        # Slight end taper and uneven strand thickness, without loose floating fibres.
        tip=min(1., (i+2)/7, (len(points)-i+1)/7)
        radius=.022*(.82+.18*tip)*(1+.024*sin(length*11)+.012*sin(length*29))
        for j in range(sides):
            a=tau*j/sides
            r=radius*(1+.18*cos(3*a))
            v=p+r*(cos(a+phase)*frame+sin(a+phase)*second)
            # Contact side compresses flat against the actual hewn timber.
            delta=v-MAST
            angle=math.atan2(delta.y,delta.x)
            planar=math.hypot(delta.x,delta.y)
            minimum=mast_radius(v.z,angle)+.00045
            if planar<minimum:
                v.x=MAST.x+minimum*cos(angle); v.y=MAST.y+minimum*sin(angle)
            vertices.append(tuple(v))
    faces=[]
    for i in range(len(points)-1):
        for j in range(sides):
            faces.append((i*sides+j,i*sides+(j+1)%sides,(i+1)*sides+(j+1)%sides,(i+1)*sides+j))
    faces.extend([tuple(reversed(range(sides))),tuple((len(points)-1)*sides+j for j in range(sides))])
    mesh=bpy.data.meshes.new(NAME+' mesh'); mesh.from_pydata(vertices,[],faces); mesh.update()
    mesh.materials.append(mat)
    uv=mesh.uv_layers.new(name='UVMap')
    for poly in mesh.polygons:
        poly.use_smooth=len(poly.vertices)==4
        if len(poly.vertices)==4:
            i,j=divmod(poly.vertices[0],sides)
            coords=[(lengths[i]/.6,j/sides),(lengths[i]/.6,(j+1)/sides),
                    (lengths[i+1]/.6,(j+1)/sides),(lengths[i+1]/.6,j/sides)]
        else:
            coords=[(.5+.47*cos(tau*j/sides),.5+.47*sin(tau*j/sides)) for j in range(sides)]
        for loop,coord in zip(poly.loop_indices,coords): uv.data[loop].uv=coord
    obj=bpy.data.objects.new(NAME,mesh); environment.objects.link(obj)
    if rotated:
        obj.matrix_world=Matrix.Rotation(math.radians(-40),4,'Z')
        obj['reference_rotated']=True
    obj['rope_centerline']=json.dumps([list(p) for p in points])
    obj['rope_segment_labels']=json.dumps(labels)
    obj['rope_centerline_space']='ship'
    obj['rope_layout']='One continuous open rope: short tail, nearly three round turns, outer diagonal, compact half hitch around standing end, long tail.'
    obj['rope_twist_pitch']=.165
    bm=bmesh.new(); bm.from_mesh(mesh); bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bad=sum(not e.is_manifold for e in bm.edges)
    bm.to_mesh(mesh); bm.free()
    assert bad==0
    report={'name':NAME,'continuous_paths':1,'open_rope_ends':2,'closed_mesh':True,
            'rings':len(points),'vertices':len(vertices),'length':length,'turns':2.85,
            'non_manifold_edges':bad,'twist_pitch':.165,'images':images,
            'source_parts':len(environment.objects)}
    (out/'rope-model-check.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    return obj,report

