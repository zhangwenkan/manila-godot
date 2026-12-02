"""Build in the dedicated harbor Blender MCP session. Blender Z up, front at -Y."""
import math
from pathlib import Path

import bpy
from mathutils import Vector


project = Path("F:/马尼拉godot/manila-godot/demo/tropical_harbor_3d")
source = project / "source/sailcloth_tray.blend"
work_copy = project.parents[1] / ".godot/sailcloth-tray-20261201/tray-work.blend"
assert Path(bpy.data.filepath).resolve() in {work_copy.resolve(), source.resolve()}
for old in list(bpy.context.scene.objects):
    bpy.data.objects.remove(old, do_unlink=True)


def material(name, color, roughness, metallic=0):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color,1)
    shader = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    for key, val in [("Base Color",(*color,1)),("Roughness",roughness),("Metallic",metallic)]:
        shader.inputs[key].default_value = val
    return mat


cloth, ticking, piping, leather, edge, stitch, brass, rim = range(8)
mats = [material("Sailcloth",(.49,.346,.202),.94), material("IndigoBinding",(.060,.15,.15),.92),
        material("Selvedge",(.70,.55,.31),.89), material("BridleLeather",(.267,.126,.061),.65),
        material("CutLeather",(.105,.059,.033),.84), material("FlaxThread",(.71,.57,.36),.89),
        material("RubbedBrass",(.57,.365,.143),.40,.63),material("OxidisedWasher",(.18,.113,.047),.55,.53)]
verts, faces, slots = [], [], []


def indices(points):
    start = len(verts)
    verts.extend(tuple(p) for p in points)
    return list(range(start,len(verts)))


def face(ids, mat):
    faces.append(ids)
    slots.append(mat)


def join(a,b,mat, closed=True):
    for i in range(len(a) if closed else len(a)-1):
        j = (i+1)%len(a)
        face((a[i],b[i],b[j],a[j]),mat)


def outline(w,d,r):
    arcs = []
    for i,(sx,sy) in enumerate([(1,1),(-1,1),(-1,-1),(1,-1)]):
        arc = []
        for j in range(9):
            a = math.pi*.5*(i+j/8)
            arc.append(Vector((sx*(w-r)+r*math.cos(a),sy*(d-r)+r*math.sin(a))))
        arcs.append(arc)
    pts = []
    for i,arc in enumerate(arcs):
        pts.extend(arc)
        steps = 42 if i%2==0 else 20
        pts.extend(arc[-1].lerp(arcs[(i+1)%4][0],j/steps) for j in range(1,steps))
    return pts


def cloth_loop(w,d,r,z, tension):
    points = []
    for x,y in outline(w,d,r):
        dx,dy = w-abs(x),d-abs(y)
        corner = math.exp(-((dx+dy)/.64)**2)
        # The snaps draw cloth diagonally into two ridges beside each dart.
        dart = (math.exp(-((dx-dy-.19)/.11)**2)-.62*math.exp(-((dx-dy+.08)/.095)**2))
        dart *= math.exp(-(dx+dy)*1.64)
        front = .5 - .5*y/d
        bow = .048*math.sin(x*1.52+y*.93)+.020*math.sin(x*3.5-.7*y)
        height = z + tension*(.145*corner + .100*dart + bow - front*.065)
        points.append(Vector((x+math.copysign(tension*(.052*corner+.047*dart),x),
                              y+math.copysign(tension*(.051*corner+.036*dart),y),height)))
    return points


def tube(path,radius,mat,sections=7,closed=False):
    rings=[]
    for i,p in enumerate(path):
        previous=path[(i-1)%len(path)] if closed or i else p
        following=path[(i+1)%len(path)] if closed or i+1<len(path) else p
        tangent=(following-previous).normalized()
        normal=tangent.cross(Vector((0,0,1)))
        if normal.length < .01:
            normal=tangent.cross(Vector((1,0,0)))
        normal.normalize()
        up=tangent.cross(normal)
        rings.append(indices(p+radius*(normal*math.cos(j*math.tau/sections)+up*math.sin(j*math.tau/sections))
                             for j in range(sections)))
    for i in range(len(rings) if closed else len(rings)-1):
        join(rings[(i+1)%len(rings)],rings[i],mat)
    if not closed:
        face(rings[0][::-1],mat)
        face(rings[-1],mat)


# One continuous double-wall section, with a flat throwing field and a rolled
# edge. The lip is lower toward the player's hand.
profile = [
    (2.84,1.00,.22,0,0,cloth),(3.28,1.18,.26,0,0,cloth),
    (3.43,1.30,.28,.012,.08,cloth),(3.50,1.35,.28,.040,.17,cloth),
    (3.57,1.405,.29,.089,.29,cloth),(3.66,1.47,.29,.195,.49,cloth),
    (3.728,1.538,.29,.280,.64,cloth),(3.75,1.56,.29,.307,.69,ticking),
    (3.773,1.58,.29,.332,.76,piping),(3.826,1.636,.28,.389,.91,ticking),
    (3.865,1.676,.29,.417,1,ticking),
    (3.90,1.705,.29,.417,1,ticking),(3.914,1.719,.29,.389,.99,ticking),
    (3.89,1.694,.29,.347,.90,ticking),(3.84,1.65,.29,.292,.76,cloth),
    (3.56,1.395,.29,.043,.14,cloth),(3.48,1.325,.29,-.027,0,cloth)]
previous = None
for w,d,r,z,t,mat in profile:
    ring = indices(cloth_loop(w,d,r,z,t))
    if previous is None:
        face(ring,cloth)
    else:
        join(previous,ring,mat)
    previous = ring
face(previous[::-1],cloth)

# A doubled linen seam follows the deformation of the rim, stitch by stitch.
def running_stitch(path,spacing,length,radius,mat):
    edges = [(b-a).length for a,b in zip(path,path[1:]+path[:1])]
    perimeter=sum(edges)
    distances=[0]
    for size in edges:
        distances.append(distances[-1]+size)
    from bisect import bisect_right
    def sample(s):
        s %= perimeter
        i = min(bisect_right(distances,s)-1,len(edges)-1)
        return path[i].lerp(path[(i+1)%len(path)],(s-distances[i])/edges[i])
    for i in range(round(perimeter/spacing)):
        s = i*perimeter/round(perimeter/spacing)
        tube([sample(s-length/2), sample(s)+Vector((0,0,.0045)),sample(s+length/2)],radius,mat,5)


running_stitch(cloth_loop(3.862,1.672,.29,.429,.995),.138,.076,.010,stitch)
tube(cloth_loop(3.50,1.347,.28,.048,.16),.011,piping,6,True)


def fastener(center,along,across):
    normal=along.cross(across).normalized()
    if normal.z<0:
        across=-across
        normal=-normal
    base=None
    for radius,height,mat in [(.112,0,rim),(.114,.016,rim),(.102,.024,rim),
                               (.089,.022,brass),(.089,.034,brass),(.073,.051,brass),
                               (.044,.059,brass),(.018,.060,brass)]:
        ring=indices(center+normal*height+radius*(along*math.cos(i*math.tau/24)+across*math.sin(i*math.tau/24)) for i in range(24))
        if base:
            join(ring,base,mat)
        base=ring
    face(base,brass)


for sx in [-1,1]:
    for sy in [-1,1]:
        # Two canvas leaves meet under a reinforced leather ear. The rivet
        # passes through its turned-back end at the crown of the corner.
        start=Vector((3.31*sx,1.20*sy,.027))
        crown=Vector((3.81*sx,1.626*sy,.536 if sy>0 else .481))
        direction=(crown-start).normalized()
        across=Vector((-direction.y,direction.x,0)).normalized()
        normal=direction.cross(across).normalized()
        for sign in [-1,1]:
            inner=start+across*(sign*.025)
            saddle=crown-direction*.32
            pts=[inner,crown+across*(sign*.15),saddle+across*(sign*.38)-Vector((0,0,.08)),
                 start.lerp(crown,.38)+across*(sign*.24)-Vector((0,0,.014))]
            if sign<0:
                pts.reverse()
            face(indices(pts),cloth)
            tube([inner,crown-direction*.29+across*(sign*.102),crown+across*(sign*.15)],.018,piping)
        path=[(crown-direction*.43,.055),(crown-direction*.39,.108),
              (crown-direction*.31,.127),(crown-direction*.13,.132),(crown,.127),
              (crown+direction*.061-Vector((0,0,.021)),.117),
              (crown+direction*.112-Vector((0,0,.091)),.109),
              (crown+direction*.104-Vector((0,0,.153)),.073)]
        top=[]
        under=[]
        for center,half in path:
            row=[center+across*(half*f)+normal*(.019*(1-f*f)+.014) for f in [-1,0,1]]
            top.append(indices(row))
            under.append(indices(p-Vector((0,0,.029)) for p in row))
        for i in range(len(top)-1):
            join(top[i],top[i+1],leather,False)
            join(under[i+1],under[i],leather,False)
            for side in [0,2]:
                face([top[i][side],under[i][side],under[i+1][side],top[i+1][side]],edge)
        for i in [0,-1]:
            join(top[i],under[i],edge,False)
        for side in [-1,1]:
            for k in range(2):
                p=crown-direction*(.33-.087*k)+across*(side*.091)+normal*.026
                tube([p,p+direction*.052],.009,stitch,6)
        fastener(crown-direction*.111+normal*.035,direction,across)

data=bpy.data.meshes.new("Cut, bound and snapped sailcloth")
data.from_pydata(verts,[],faces)
data.update()
for mat in mats:
    data.materials.append(mat)
for polygon,slot in zip(data.polygons,slots):
    polygon.material_index=slot
    polygon.use_smooth=len(polygon.vertices)<=4
tray=bpy.data.objects.new("SailclothTray",data)
bpy.context.collection.objects.link(tray)
bpy.ops.object.select_all(action="DESELECT")
tray.select_set(True)
bpy.context.view_layer.objects.active=tray
# The cloth shader needs interior vertices on both skins of the throwing field.
# This final pass also saves the editable scene and exports the runtime model.
refinement=source.parent/"refine_sailcloth_field_mcp.py"
bpy.ops.wm.save_as_mainfile(filepath=str(source))
exec(compile(refinement.read_text(encoding="utf-8"),str(refinement),"exec"))
