"""Build the editable harbor election objects in an independent Blender session."""
import bpy
import math
import json
import random
import sys
from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2] if '__file__' in globals() else Path('F:/马尼拉godot/manila-godot')
sys.path.insert(0, str(ROOT / 'tools/election_props'))
from build_token import build_token
from build_quantity_ruler import build_quantity_ruler
ASSETS = ROOT / 'demo/tropical_harbor_3d/assets/auction'
OUTPUT = ROOT / 'docs/previews/election-interaction-20261203'
scene = bpy.context.scene
for obj in list(scene.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
scene.name = 'Harbor election objects'

def material(name, rgb, roughness=.90, metal=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    node = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    node.inputs['Base Color'].default_value = (*rgb, 1)
    node.inputs['Roughness'].default_value = .9
    node.inputs['Metallic'].default_value = 0
    node.inputs['Specular IOR Level'].default_value = .12
    return mat

oak = material('Painted warm wood', (.34,.13,.055))
edge = material('Honey wood cuts', (.51,.27,.115))
teal = material('Matte sea green paint', (.065,.22,.185))
brass = material('Ochre painted wood', (.52,.31,.115))
dark = material('Ink brown', (.055,.038,.027))
ivory = material('Warm ivory paint', (.78,.66,.43))
leather = material('Leather cushion', (.12,.055,.027), .88)
paint_rng=random.Random(235)
root = None

def empty(name, location=(0,0,0), parent=None):
    obj = bpy.data.objects.new(name, None)
    scene.collection.objects.link(obj)
    obj.location = location
    obj.parent = parent
    return obj

def finish(obj, name, mat, parent=None, bevel=0):
    obj.name = name
    obj.data.materials.append(mat)
    if bevel:
        modifier = obj.modifiers.new('Soft manufactured edges','BEVEL')
        modifier.width = bevel
        modifier.segments = 3
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=modifier.name)
        modifier = obj.modifiers.new('Weighted corner normals','WEIGHTED_NORMAL')
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    obj.parent = parent if parent is not None else root
    # Broad colour patches are stored in the exported vertex colours.
    if mat in [oak,edge,teal,brass]:
        layer=obj.data.color_attributes.new(name='Paint',type='FLOAT_COLOR',domain='CORNER')
        base=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED').inputs['Base Color'].default_value[:3]
        for polygon in obj.data.polygons:
            for loop_index in polygon.loop_indices:
                co=obj.data.vertices[obj.data.loops[loop_index].vertex_index].co
                variation=.96+.055*math.sin(co.x*19+co.z*9)+.035*math.cos(co.y*23+co.x*4)
                layer.data[loop_index].color=(*(min(1,c*variation) for c in base),1)
        obj.data.color_attributes.active_color=layer
        obj.data.color_attributes.render_color_index=0
        if not any(n.type=='VERTEX_COLOR' for n in mat.node_tree.nodes):
            attribute=mat.node_tree.nodes.new('ShaderNodeVertexColor')
            attribute.layer_name='Paint'
            bsdf=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
            mat.node_tree.links.new(attribute.outputs['Color'],bsdf.inputs['Base Color'])
    return obj

def box(name, location, size, mat, bevel=.008, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj=bpy.context.object
    obj.dimensions=size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(obj,name,mat,parent,bevel)

def cylinder(name, location, radius, depth, mat, parent=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=radius, depth=depth, location=location)
    return finish(bpy.context.object,name,mat,parent,.002)

def ring(name, location, radius, tube, mat, rotation=(0,0,0), parent=None):
    bpy.ops.mesh.primitive_torus_add(major_radius=radius, minor_radius=tube, major_segments=48,
                                   minor_segments=10, location=location, rotation=rotation)
    obj=finish(bpy.context.object,name,mat,parent)
    for poly in obj.data.polygons:
        poly.use_smooth=True
    return obj

def line(name, points, radius, mat, parent=None):
    curve=bpy.data.curves.new(name,'CURVE')
    curve.dimensions='3D'
    curve.bevel_depth=radius
    curve.bevel_resolution=2
    spline=curve.splines.new('POLY')
    spline.points.add(len(points)-1)
    for point, co in zip(spline.points,points):
        point.co=(*co,1)
    obj=bpy.data.objects.new(name,curve)
    scene.collection.objects.link(obj)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    bpy.ops.object.convert(target='MESH')
    return finish(bpy.context.object,name,mat,parent)

def export(filename):
    bpy.ops.object.select_all(action='DESELECT')
    root.select_set(True)
    for obj in root.children_recursive:
        obj.select_set(True)
    bpy.context.view_layer.objects.active=root
    bpy.ops.export_scene.gltf(filepath=str(ASSETS/filename),export_format='GLB',use_selection=True,
                              export_materials='EXPORT',export_yup=True)
    # Godot's simple toon material uses the same colour field and matte finish.
    return root

root=empty('BallotBox')
box('Plinth',(0,0,.024),(.86,.57,.048),teal,.022)
box('Inner floor',(0,0,.054),(.75,.46,.025),dark)
for x in [-.383,.383]:
    box('Side plank',(x,0,.265),(.047,.49,.43),oak)
for y in [-.222,.222]:
    box('End plank',(0,y,.245),(.73,.045,.39),oak)
for x in [-.385,.385]:
    for y in [-.22,.22]:
        box('Painted corner',(x,y,.25),(.065,.065,.43),teal,.012)
        for z in [.09,.40]:
            rivet=cylinder('Wooden peg',(x,y-.037,z),.012,.008,dark)
            rivet.rotation_euler.x=math.pi/2
# Split top panels leave a genuine slot through the lid.
for y, depth in [(-.145,.21),(.125,.25)]:
    top=box('Sloped lid',(0,y,.470+y*.15),(.83,depth,.038),edge,.012)
    top.rotation_euler.x=math.atan(.15)
    for x in [-.14,.145]:
        seam=box('Carved lid seam',(x,y,.491+y*.15),(.006,depth-.018,.002),oak,.001)
        seam.rotation_euler.x=math.atan(.15)
    for x in [-.27,.01,.29]:
        points=[(x+.006*math.sin(step*1.1),y+(step/4-.5)*(depth-.04),.492+(y+(step/4-.5)*(depth-.04))*.15) for step in range(5)]
        line('Painted wood stroke',points,.0017,oak)
for x in [-.35,.35]:
    box('Slot end',(x,-.025,.466),(.13,.060,.035),edge,.005)
for y in [-.061,.015]:
    rim=box('Painted slot lip',(0,y,.479+y*.15),(.58,.020,.018),dark,.006)
    rim.rotation_euler.x=math.atan(.15)
flap=empty('SlotFlap',(0,.014,.462),root)
box('Flap wood',(0,-.026,-.009),(.54,.052,.012),teal,.003,flap)
panel=box('Display frame',(0,-.282,.276),(.69,.047,.205),edge,.018)
panel.rotation_euler.x=-.55
panel=box('Display enamel',(0,-.306,.291),(.635,.012,.163),teal,.006)
panel.rotation_euler.x=-.55
latch=empty('Latch',(0,-.288,.144),root)
box('Latch mount',(0,0,.008),(.105,.025,.095),teal,.012,latch)
ring('Pull ring',(0,-.037,-.022),.059,.014,ivory,(math.pi/2,0,0),latch)
for x in [-.265,.265]:
    hinge=cylinder('Rear hinge',(x,.249,.465),.023,.11,teal)
    hinge.rotation_euler.y=math.pi/2
ballot=export('ballot_box.glb')

build_quantity_ruler(save_source=False)

root=build_token(scene)
token=export('contest_token.glb')

root=empty('TokenHolder')
box('Seat tray',(0,0,.012),(.43,.225,.024),oak,.045)
for x in [-.105,.105]:
    cylinder('Empty well',(x,0,.025),.089,.006,dark)
    ring('Well rim',(x,0,.028),.091,.006,edge)
holder=export('token_holder.glb')

root=empty('OfficeSeal')
box('Seal foot',(0,0,.028),(.18,.16,.056),edge,.023)
box('Seal collar',(0,0,.069),(.14,.12,.032),teal,.012)
cylinder('Handle neck',(0,0,.13),.046,.12,oak)
bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16,radius=1,location=(0,0,.217))
obj=bpy.context.object
obj.scale=(.088,.075,.058)
bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
finish(obj,'Carved handle',oak,bevel=0)
ring('Handle collar',(0,0,.179),.049,.007,brass)
seal=export('office_seal.glb')

# Arrange the editable originals for a readable source preview after export.
ballot.location=(0,.38,0)
holder.location=(-.6,-.64,0)
token.location=(-.705,-.64,.03)
seal.location=(.55,-.64,0)
root=None
box('Preview table',(0,0,-.065),(3.6,2.6,.12),edge,.04)
bpy.ops.object.camera_add(location=(1.7,-2.8,2.45))
camera=bpy.context.object
camera.rotation_euler=(Vector((0,0,.15))-camera.location).to_track_quat('-Z','Y').to_euler()
camera.data.lens=48
scene.camera=camera
for location,energy,size in [((-2,-2,4),450,3),((2,1,3),220,2)]:
    bpy.ops.object.light_add(type='AREA',location=location)
    lamp=bpy.context.object
    lamp.data.energy=energy
    lamp.data.shape='DISK'
    lamp.data.size=size
    lamp.rotation_euler=(-lamp.location).to_track_quat('-Z','Y').to_euler()
scene.render.resolution_x=1400
scene.render.resolution_y=1000
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.render.filepath=str(OUTPUT/'props-source.png')
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT/'Manila_Election_Props.blend'))
bpy.ops.render.render(write_still=True)
print('PROPS_EXPORTED',json.dumps({p.name:p.stat().st_size for p in ASSETS.glob('*.glb') if p.name in ['ballot_box.glb','count_rail.glb','count_slider.glb','contest_token.glb','token_holder.glb','office_seal.glb']}))
