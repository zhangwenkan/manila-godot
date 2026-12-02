"""Cargo die sculpt for the harbor's Blender MCP session. Local +Z is face one."""
import math

import bpy
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt


CORNER = .15
CORE = .5 - CORNER
SHELL, MOUTH, ENAMEL, EYE = range(4)
FACE_NORMALS = [(0,0,1), (0,-1,0), (1,0,0), (-1,0,0), (0,1,0), (0,0,-1)]
# Upper and lower teeth, half-width, half-height, curve of smile, lateral tilt.
EXPRESSIONS = [
    (1, 0, .256, .188, .036, -.025),
    (0, 2, .270, .175, .063, .014),
    (2, 1, .291, .205, .035, -.035),
    (2, 2, .297, .215, .026, .017),
    (3, 2, .327, .219, .035, -.013),
    (3, 3, .337, .232, .030, .007),
]


def finish(name, rgb, roughness):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*rgb, 1)
    shader = next(node for node in mat.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = (*rgb, 1)
    shader.inputs["Roughness"].default_value = roughness
    return mat


def signed_power(value, exponent):
    return math.copysign(abs(value)**exponent, value)


def circle(steps):
    return [(math.cos(i*math.tau/steps), math.sin(i*math.tau/steps)) for i in range(steps)]


def inside(p, loop):
    hits = 0
    x, y = p
    for a, b in zip(loop, loop[1:]+loop[:1]):
        if (a.y > y) != (b.y > y) and x < a.x+(y-a.y)*(b.x-a.x)/(b.y-a.y):
            hits += 1
    return hits % 2 == 1


class Sculpt:
    def __init__(self):
        self.vertices, self.faces, self.materials = [], [], []
        self.by_position, self.normals = {}, {}

    def vertex(self, point, normal=None):
        key = tuple(round(c, 6) for c in point)
        if key not in self.by_position:
            self.by_position[key] = len(self.vertices)
            self.vertices.append(key)
        index = self.by_position[key]
        if normal is not None:
            self.normals[index] = normal
        return index

    def face(self, indices, material):
        self.faces.append(indices)
        self.materials.append(material)

    def strip(self, outer, inner, material):
        for i in range(len(outer)):
            j = (i+1) % len(outer)
            indices = tuple(dict.fromkeys((outer[i], outer[j], inner[j], inner[i])))
            if len(indices) >= 3:
                self.face(indices, material)

    def cap(self, loop, center, material):
        for i in range(len(loop)):
            self.face((loop[i], loop[(i+1)%len(loop)], center), material)


def sculpt_face(sculpt, value, direction):
    n = Vector(direction)
    up = Vector((0,1,0)) if n.z else Vector((0,0,1))
    right = up.cross(n)

    def point(x,y,z=0):
        return n*(.5+z) + right*x + up*y

    def ring(loop, z=0, normal=None):
        return [sculpt.vertex(point(x,y,z), normal) for x,y in loop]

    upper, lower, width, height, smile, tilt = EXPRESSIONS[value-1]
    mid = -.065
    rays = circle(64)
    # Align the mesh rows with the tangent of each cylindrical edge. Corner
    # patches then taper to a shared pole without pulling on the flat sides.
    def perimeter(size):
        rim = size - CORE
        offsets = ([-size + rim*i/8 for i in range(8)]
                   + [-CORE + 2*CORE*i/12 for i in range(12)]
                   + [CORE + rim*i/8 for i in range(8)])
        return ([Vector((size,s)) for s in offsets] + [Vector((-s,size)) for s in offsets]
                + [Vector((-size,-s)) for s in offsets] + [Vector((s,-size)) for s in offsets])

    outer = None
    for k in range(13):
        size = CORE + CORNER*(1-k/12)
        rounded = []
        for x,y in perimeter(size):
            p = point(x,y)
            core = Vector([max(-CORE,min(CORE,c)) for c in p])
            normal = (p-core).normalized()
            rounded.append(sculpt.vertex(core+normal*CORNER, normal))
        if outer is not None:
            sculpt.strip(outer,rounded,SHELL)
        outer = rounded

    mouth = [Vector((width*signed_power(x,.83),
                     mid + height*signed_power(y,.83) + smile*x*x + tilt*x)) for x,y in rays]
    eyes = []
    for side in [-1,1]:
        eyes.append([Vector((side*.219 + .024*x, .241 + side*tilt*.44 + .027*y))
                     for x,y in circle(24)])
    flat = [Vector(p) for p in dict.fromkeys(tuple(p) for p in perimeter(CORE))]
    loops = [flat, mouth, *eyes]
    outline, edges = [], []
    for loop in loops:
        start = len(outline)
        edges.extend((start+i,start+(i+1)%len(loop)) for i in range(len(loop)))
        outline.extend(loop)
    verts, _, triangles, *_ = delaunay_2d_cdt(outline, edges, [], 0, 1e-7)
    for tri in triangles:
        p = sum((verts[i] for i in tri), Vector((0,0))) / len(tri)
        if not any(inside(p, hole) for hole in loops[1:]):
            sculpt.face([sculpt.vertex(point(*verts[i]), n) for i in tri], SHELL)

    # Continuous rounded cut from the cheek down into a concave coral mouth.
    # The moving teeth cast shadows against this actual cavity.
    previous = ring(mouth, normal=n)
    for factor, depth, material in [(.986,-.003,SHELL),(.970,-.010,SHELL),
                                    (.954,-.027,MOUTH),(.90,-.072,MOUTH),
                                    (.77,-.112,MOUTH),(.52,-.149,MOUTH),(.25,-.167,MOUTH)]:
        loop = [Vector((p.x*factor,mid+(p.y-mid)*factor)) for p in mouth]
        current = ring(loop, depth)
        sculpt.strip(previous,current,material)
        previous = current
    sculpt.cap(previous,sculpt.vertex(point(0,mid,-.174)),MOUTH)

    for loop in eyes:
        center = sum(loop, Vector((0,0))) / len(loop)
        shoulder = ring(loop,normal=n)
        socket = ring([center+(p-center)*.91 for p in loop],-.005)
        pupil = ring([center+(p-center)*.75 for p in loop],-.012)
        sculpt.strip(shoulder,socket,SHELL)
        sculpt.strip(socket,pupil,EYE)
        sculpt.cap(pupil,sculpt.vertex(point(*center,-.010)),EYE)

    def gum_height(x, sign):
        ys = [a.y + (x-a.x)*(b.y-a.y)/(b.x-a.x)
              for a,b in zip(mouth,mouth[1:]+mouth[:1]) if min(a.x,b.x) <= x < max(a.x,b.x)]
        return max(ys) if sign == 1 else min(ys)

    # Every crown is a closed island. A narrower root disappears into the gum;
    # the broad round tip and dark gap beside it stay legible at game scale.
    for sign, count in [(1,upper),(-1,lower)]:
        for i in range(count):
            pitch = width*1.73/count
            x = (i-(count-1)*.5)*pitch
            if value == 1:
                x -= .043
            if value == 3 and count == 1:
                x += .047
            gum = gum_height(x,sign)
            root_y = gum + sign*.040
            tip_y = mid + sign*(.021 if upper and lower else -.059) + smile*(x/width)**2 + tilt*x/width
            half_w = min(.099 if value == 1 else .110,pitch*.441)
            lean = .016 if (i+value)%2 else -.019
            previous = None
            root_index = sculpt.vertex(point(x,root_y,-.112))
            for j in range(1,20):
                t = .5 - .5*math.cos(math.pi*j/20)
                swell = math.sin(math.pi*t)
                y = root_y*(1-t)+tip_y*t
                cx = x + (t-.5)*lean
                cz = -.096 + .065*math.sin(math.pi*t*.57)
                width_at_y = half_w * (.86 + .18*t) * swell**.29
                current = [sculpt.vertex(point(cx+width_at_y*signed_power(a,.74),
                                               y,cz+.031*swell**.51*signed_power(b,.82)))
                           for a,b in circle(28)]
                if sign < 0:
                    current.reverse()
                if previous is None:
                    sculpt.cap(current[::-1],root_index,ENAMEL)
                else:
                    sculpt.strip(previous,current,ENAMEL)
                previous = current
            tip = point(x+.5*lean, tip_y, -.096+.065*math.sin(math.pi*.57))
            sculpt.cap(previous,sculpt.vertex(tip),ENAMEL)


def make_tooth_die():
    sculpt = Sculpt()
    for i, n in enumerate(FACE_NORMALS, 1):
        sculpt_face(sculpt, i, n)
    data = bpy.data.meshes.new("ToothDieSculpt")
    data.from_pydata(sculpt.vertices, [], sculpt.faces)
    data.update()
    mats = [finish("CargoGlaze",(.18,.43,.33),.40),finish("CoralMouth",(.55,.105,.082),.49),
            finish("ToothEnamel",(.88,.76,.59),.41),finish("InsetEye",(.023,.015,.014),.43)]
    for mat in mats:
        data.materials.append(mat)
    for poly, mat in zip(data.polygons,sculpt.materials):
        poly.material_index = mat
        poly.use_smooth = True
    data.normals_split_custom_set([sculpt.normals.get(loop.vertex_index,(0,0,0)) for loop in data.loops])
    die = bpy.data.objects.new("CargoDie",data)
    bpy.context.collection.objects.link(die)
    return die
