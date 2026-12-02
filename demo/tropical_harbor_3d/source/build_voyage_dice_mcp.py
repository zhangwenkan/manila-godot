"""Run inside a verified, fresh Blender MCP session. Blender Z up, -Y toward camera."""
import bpy
import math
from mathutils import Vector
from pathlib import Path
from runpy import run_path

assert not bpy.data.filepath and {o.name for o in bpy.context.scene.objects} == {"Cube", "Camera", "Light"}
root = Path("F:/马尼拉godot/manila-godot/demo/tropical_harbor_3d")
source = root / "source/voyage_dice.blend"
output = root / "assets/voyage_dice"
assert not source.exists()
for ob in list(bpy.context.scene.objects):
    bpy.data.objects.remove(ob, do_unlink=True)


def finish(name, rgb, roughness, metal=0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*rgb, 1)
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Base Color'].default_value = (*rgb, 1)
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['Metallic'].default_value = metal
    return mat


def mesh(name, vertices, faces, mat):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.materials.append(mat)
    data.update()
    ob = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(ob)
    return ob


def box(name, pos, dims, radius, mat, segments=3):
    bpy.ops.mesh.primitive_cube_add(size=1, location=pos)
    ob = bpy.context.object
    ob.name = name
    ob.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    ob.data.materials.append(mat)
    bevel = ob.modifiers.new("Worked edges", 'BEVEL')
    bevel.width, bevel.segments = radius, segments
    bpy.ops.object.modifier_apply(modifier=bevel.name)
    for p in ob.data.polygons:
        p.use_smooth = True
    norm = ob.modifiers.new("Planar normals", 'WEIGHTED_NORMAL')
    bpy.ops.object.modifier_apply(modifier=norm.name)
    return ob


def join(objects, name):
    bpy.ops.object.select_all(action='DESELECT')
    for ob in objects:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.join()
    ob = objects[0]
    ob.name = name
    return ob


def export(obj, filename):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.gltf(filepath=str(output / filename), export_format='GLB',
                              use_selection=True, export_yup=True, export_animations=False)


brass = finish("OldBrass", (.42, .257, .092), .48, .52)


def loop_strip(name, center, x, y, loops, mat, wrap=True):
    count = len(loops[0])
    vertices = [center + x*a + y*b + x.cross(y)*h for loop in loops for a,b,h in loop]
    faces = [(k*count+i,k*count+(i+1)%count,(k+1)*count+(i+1)%count,(k+1)*count+i)
             for k in range(len(loops)-1) for i in range(count if wrap else count-1)]
    return mesh(name, vertices, faces, mat)


def clipped(w, h, c, z):
    return [(a,b,z) for a,b in [(-w+c,-h),(w-c,-h),(w,-h+c),(w,h-c),
                                  (w-c,h),(-w+c,h),(-w,h-c),(-w,-h+c)]]


die = run_path(str(root / "source/tooth_die_mcp.py"))["make_tooth_die"]()
export(die,"cargo_die.glb")

timber = finish("QuayTimber",(.28,.146,.065),.78)
canvas = finish("SoundingCanvas",(.046,.16,.154),.91)
binding = finish("BoundCanvas",(.031,.085,.079),.83)
ink = finish("ChartInk",(.245,.347,.285),.86)
thread = finish("Flax",(.53,.433,.273),.88)
hemp = finish("HempLine",(.37,.254,.130),.92)
parts = []
for j in range(-5,6):
    parts.append(box("Sawn teak", (0,j*1.17,-.183-(j%3)*.004), (24,1.162,.25), .022, timber))
X,Y,O = Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,0))
w,h = 5.36,2.97
edge = clipped(w,h,.46,-.002)
parts.append(mesh("Chart table mat",edge,[tuple(range(8))],canvas))
parts.append(loop_strip("Lapped hem",O,X,Y,[clipped(w+.045,h+.045,.49,-.046),edge,
                         clipped(w-.115,h-.115,.425,.001)],binding))


def strip(points,width,z,mat,name):
    verts,faces = [],[]
    for a,b in zip(points,points[1:]):
        dx,dy=b[0]-a[0],b[1]-a[1]
        length=math.hypot(dx,dy)
        if length < .00001:
            continue
        ox,oy=-dy*width/length/2,dx*width/length/2
        base=len(verts)
        verts.extend([(a[0]-ox,a[1]-oy,z),(b[0]-ox,b[1]-oy,z),
                      (b[0]+ox,b[1]+oy,z),(a[0]+ox,a[1]+oy,z)])
        faces.append(tuple(base+i for i in range(4)))
    if faces:
        parts.append(mesh(name,verts,faces,mat))


def circle(x,y,r):
    return [(x+r*math.cos(t*math.tau/96),y+r*math.sin(t*math.tau/96)) for t in range(97)]


rim = clipped(w-.065,h-.065,.44,.004)
stitches, faces = [], []
for a,b in zip(rim,rim[1:]+rim[:1]):
    a,b = Vector(a),Vector(b)
    d = b-a
    steps = round(d.length/.137)
    side = Vector((-d.y,d.x,0)).normalized()*.009
    for i in range(steps):
        start,end=a+d*(i+.17)/steps,a+d*(i+.81)/steps
        base=len(stitches)
        stitches.extend([start-side,end-side,end+side,start+side])
        faces.append(tuple(base+j for j in range(4)))
parts.append(mesh("Saddle stitching",stitches,faces,thread))
parts.append(loop_strip("Printed neatline",O,X,Y,[clipped(w-.25,h-.25,.36,.003),clipped(w-.266,h-.266,.355,.003)],ink))
# A compass rose printed off the left edge of the throwing field.
cx,cy=-4.34,.36
for r in [.516,.566]:
    strip(circle(cx,cy,r),.016,.006,ink,"Compass arc")
for i in range(8):
    a=i*math.pi/4
    v=Vector((math.cos(a),math.sin(a)))
    side=Vector((-v.y,v.x))
    c=Vector((cx,cy))
    tip=c+v*(.71 if i%2==0 else .405)
    foot=c+v*.13
    coords=[c,foot-side*.095,tip,foot+side*.095,c]
    strip(coords,.012,.007,ink,"Compass outline")
    parts.append(mesh("Compass blade",[(p.x,p.y,.008) for p in [c,foot-side*.095,tip]],[(0,1,2)],ink))
for i in range(57):
    x=(i-28)*.16
    strip([(x,2.69),(x,2.69-(.12 if i%4==0 else .05))],.012,.005,ink,"Graduation")
# Three-strand working line, partly outside the frame across the aft corner.
# Each strand follows its own helix around the coil, keeping the silhouettes braided.
for strand in range(3):
    vertices,faces = [],[]
    for k in range(541):
        u=k/540
        a=u*math.tau*2.55
        r=.46+.57*u
        center=Vector((4.47+r*math.cos(a),3.07+.79*r*math.sin(a),.099))
        tangent=Vector((-r*math.sin(a),.79*r*math.cos(a),0)).normalized()
        side=Vector((-tangent.y,tangent.x,0))
        twist=k*.37+math.tau*strand/3
        for s in range(6):
            angle=math.tau*s/6
            vertices.append(center+side*(.042*math.cos(twist)+.044*math.cos(angle))
                            +Vector((0,0,.042*math.sin(twist)+.044*math.sin(angle))))
        if k:
            for s in range(6):
                p=(k-1)*6
                faces.append((p+s,p+6+s,p+6+(s+1)%6,p+(s+1)%6))
    ob=mesh("Laid hemp strand",vertices,faces,hemp)
    for p in ob.data.polygons:
        p.use_smooth=True
    parts.append(ob)
for sx in [-1,1]:
    for sy in [-1,1]:
        x,y=sx*(w-.37),sy*(h-.36)
        rings=[[(r*math.cos(t*math.tau/28),r*math.sin(t*math.tau/28),z) for t in range(28)]
               for r,z in [(.101,.003),(.088,.022),(.054,.023),(.048,.004)]]
        parts.append(loop_strip("Eyelet",Vector((x,y,0)),X,Y,rings,brass))
# Joining around a zero origin keeps shader coordinates and the dice contact plane aligned.
bpy.ops.object.select_all(action='DESELECT')
stage=join(parts,"HarbormastersTable")
bpy.context.scene.cursor.location=(0,0,0)
bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
export(stage,"chart_table.glb")
die.location.z=.5
bpy.ops.wm.save_as_mainfile(filepath=str(source))
print("DICE_EXPORT",[(p.name,p.stat().st_size) for p in output.glob("*.glb")])
