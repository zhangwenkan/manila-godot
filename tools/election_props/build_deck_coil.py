"""Author the aft loose coil only inside the project's verified GUI Blender MCP."""
import bpy
import bmesh
import json
import math
from math import sin, cos, pi, tau
from pathlib import Path
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

NAME = 'Aft loose deck coil'
OLD_NAME = 'Aft working coil'
CENTER = Vector((-1.5, 2.85, 0))
FLOOR = -.015
SIDES = 24
RADIUS = .018
PITCH = .132


def _path(helper):
    # Loosely laid spiral; each turn drifts and changes width rather than copying
    # a circle. Two free ends remain part of this one continuous centreline.
    p=[]
    labels=[]
    for i in range(201):
        t=i/200
        a=.35+tau*2.45*t
        r=.074+.224*t
        shape=1+.09*sin(2*a+.55)+.045*sin(3*a-1.2)
        x=r*cos(a)*shape+.022*sin(t*pi*1.7)
        y=.82*r*sin(a)*shape+.018*sin(t*pi*2.3)
        p.append(CENTER+Vector((x,y,.003)))
        labels.append('coil')
    end=p[-1]-CENTER
    # A thrown final bight crosses the outer turn once, then has an open,
    # softly curved tail. Its height is fitted to the actual lower rope mesh.
    tail=[(end.x,end.y),(-.345,-.115),(-.335,-.235),(-.245,-.275),
          (-.125,-.230),(-.065,-.185),(.035,-.205),(.145,-.295),(.255,-.310)]
    p.extend(CENTER+Vector((x,y,.003)) for x,y in tail[1:])
    labels.extend(['crossing_tail']*(len(tail)-1))
    points, tags=helper['_curve'](p,spacing=.005,labels=labels)
    return points,tags


def _frames(points):
    frame=None
    previous=None
    result=[]
    lengths=[0.]
    for i,p in enumerate(points):
        if i: lengths.append(lengths[-1]+(p-points[i-1]).length)
        tangent=(points[min(i+1,len(points)-1)]-points[max(0,i-1)]).normalized()
        if frame is None:
            frame=tangent.cross(Vector((0,0,1))).normalized()
        else:
            frame=previous.rotation_difference(tangent)@frame
            frame=(frame-tangent*frame.dot(tangent)).normalized()
        second=tangent.cross(frame).normalized()
        previous=tangent
        result.append((frame.copy(),second))
    return result,lengths


def _rings(points):
    frames,lengths=_frames(points)
    rings=[]
    for i,(p,(u,v)) in enumerate(zip(points,frames)):
        s=lengths[i]
        tip=min(1.,(i+4)/10,(len(points)-i+3)/10)
        r=RADIUS*(.82+.18*tip)*(1+.024*sin(s*12)+.013*sin(s*31))
        phase=tau*s/PITCH
        ring=[]
        for j in range(SIDES):
            a=tau*j/SIDES
            radius=r*(1+.16*cos(3*a))
            q=p+radius*(cos(a+phase)*u+sin(a+phase)*v)
            # Softly compressed underside lies on the deck rather than hovering.
            q.z=max(q.z,FLOOR+.00035)
            ring.append(q)
        rings.append(ring)
    return rings,lengths


def _settle_tail(points,labels):
    split=next(i for i,x in enumerate(labels) if x=='crossing_tail')
    base_rings,_=_rings(points)
    verts=[p for ring in base_rings[:split-10] for p in ring]
    faces=[]
    for i in range(split-11):
        for j in range(SIDES):
            a=i*SIDES+j; b=i*SIDES+(j+1)%SIDES
            c=(i+1)*SIDES+(j+1)%SIDES; d=(i+1)*SIDES+j
            faces.extend([(a,b,c),(a,c,d)])
    tree=BVHTree.FromPolygons(verts,faces,all_triangles=True)
    horizontal=[0.]
    for i in range(1,len(points)):
        horizontal.append(horizontal[-1]+(Vector(points[i][:2])-Vector(points[i-1][:2])).length)
    # Refit after tangents change. Sample both ring vertices and edge midpoints.
    for iteration in range(7):
        rings,_=_rings(points)
        targets=[.003]*len(points)
        for i in range(split,len(points)):
            for j,q in enumerate(rings[i]):
                for sample in (q,(q+rings[i][(j+1)%SIDES])*.5):
                    hit,normal,face,distance=tree.ray_cast(Vector((sample.x,sample.y,.25)),Vector((0,0,-1)),.4)
                    if hit is not None:
                        targets[i]=max(targets[i],points[i].z+hit.z+.0006-sample.z)
        # Rounded transitions maintain clearance while falling back to the deck.
        heights=targets[:]
        for i in range(split-12,len(points)):
            heights[i]=max(.003,max(targets[j]-2.4*(horizontal[i]-horizontal[j])**2
                                    for j in range(split,len(points)) if abs(horizontal[i]-horizontal[j])<.18))
        for i in range(split-12,len(points)):
            points[i].z=heights[i]
    # The slightly tapered last tip relaxes down instead of hovering above deck.
    for i in range(len(points)):
        remaining=horizontal[-1]-horizontal[i]
        if remaining < .075:
            t=1-remaining/.075
            points[i].z-=.0032*t*t*(3-2*t)
    return points


def build_deck_coil(environment,out,rotated=True):
    out=Path(out); out.mkdir(parents=True,exist_ok=True)
    root=Path('F:/马尼拉godot/manila-godot')
    # Reuse the established hemp finish without touching the mast's material.
    source=(root/'tools/election_props/build_mast_rope.py').read_text(encoding='utf8')
    source=source.replace('Mainmast laid hemp rope','Aft coil laid hemp').replace('MastHemp_','AftCoilHemp_')
    helper={}
    exec(compile(source,'build_mast_rope.py:coil_helpers','exec'),helper)
    material,images=helper['_rope_material'](out)
    points,labels=_path(helper)
    points=_settle_tail(points,labels)
    rings,lengths=_rings(points)
    vertices=[tuple(p) for ring in rings for p in ring]
    faces=[]
    for i in range(len(points)-1):
        for j in range(SIDES):
            faces.append((i*SIDES+j,i*SIDES+(j+1)%SIDES,(i+1)*SIDES+(j+1)%SIDES,(i+1)*SIDES+j))
    faces.extend([tuple(reversed(range(SIDES))),tuple((len(points)-1)*SIDES+j for j in range(SIDES))])
    for obj in list(environment.objects):
        if obj.name in (NAME,OLD_NAME): bpy.data.objects.remove(obj,do_unlink=True)
    mesh=bpy.data.meshes.new(NAME+' mesh')
    mesh.from_pydata(vertices,[],faces); mesh.update(); mesh.materials.append(material)
    uv=mesh.uv_layers.new(name='UVMap')
    for poly in mesh.polygons:
        poly.use_smooth=len(poly.vertices)==4
        if len(poly.vertices)==4:
            i,j=divmod(poly.vertices[0],SIDES)
            coords=[(lengths[i]/.6,j/SIDES),(lengths[i]/.6,(j+1)/SIDES),
                    (lengths[i+1]/.6,(j+1)/SIDES),(lengths[i+1]/.6,j/SIDES)]
        else:
            coords=[(.5+.47*cos(tau*j/SIDES),.5+.47*sin(tau*j/SIDES)) for j in range(SIDES)]
        for loop,coord in zip(poly.loop_indices,coords): uv.data[loop].uv=coord
    bm=bmesh.new(); bm.from_mesh(mesh); bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bad=sum(not e.is_manifold for e in bm.edges); bm.to_mesh(mesh); bm.free()
    assert bad==0
    obj=bpy.data.objects.new(NAME,mesh); environment.objects.link(obj)
    if rotated:
        obj.matrix_world=Matrix.Rotation(math.radians(-40),4,'Z'); obj['reference_rotated']=True
    obj['rope_centerline']=json.dumps([list(p) for p in points])
    obj['rope_segment_labels']=json.dumps(labels)
    obj['rope_centerline_space']='ship'; obj['rope_sides']=SIDES
    obj['rope_twist_pitch']=PITCH
    obj['rope_layout']='Single irregular loose coil, open inner end and crossed outward tail, settled on deck/lower rope.'
    report={'name':NAME,'continuous_paths':1,'open_rope_ends':2,'closed_mesh':True,
            'vertices':len(vertices),'rings':len(points),'length_m':lengths[-1],'turns':2.45,
            'non_manifold_edges':bad,'images':images,
            'ship_bounds_min':[min(p[k] for p in vertices) for k in range(3)],
            'ship_bounds_max':[max(p[k] for p in vertices) for k in range(3)]}
    (out/'coil-model-check.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    return obj,report
