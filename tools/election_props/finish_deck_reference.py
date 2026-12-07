"""Detail, export and save the reference background through Blender MCP."""
import bpy
import bmesh
import json
import math
from mathutils import Vector, Matrix
from pathlib import Path

ns=bpy.app.driver_namespace['deck_reference']
globals().update(ns)
helper={}
exec(compile((ROOT/'tools/election_props/deck_reference_details.py').read_text(encoding='utf8'), 'deck_reference_details.py', 'exec'),helper)

for obj in list(environment.objects):
    if obj.get('reference_detail'):
        bpy.data.objects.remove(obj,do_unlink=True)
existing=set(environment.objects)

barrels=[
    ('Port foreground cask A',(-1.7,-3.30,-.015),.34,.80),
    ('Port foreground cask B',(-.83,-3.30,-.015),.35,.83),
    ('Port foreground cask C',(.03,-3.30,-.015),.34,.79),
    ('Foreground edge cask',(2.40,-3.38,-.015),.36,.82),
]
for name,center,radius,height in barrels:
    helper['create_barrel'](name,center,radius,height,M,environment)

# Reuse the low cargo crate beside the cabin, where it reads in the table view.
crate_center=(-4.10,-1.35,.30)
for face in [-1,1]:
    for level in range(4):
        box('Cargo crate horizontal board',(crate_center[0],crate_center[1]+face*.30,.06+level*.145),(.69,.052,.139),M['wood'],.006)
    for u in [-.31,.31]:
        box('Cargo crate corner strap',(crate_center[0]+u,crate_center[1]+face*.33,.30),(.075,.052,.62),M['wood_light'],.006)
    beam('Cargo crate diagonal brace',(crate_center[0]-.3,crate_center[1]+face*.36,.08),(crate_center[0]+.3,crate_center[1]+face*.36,.53),.065,.045,M['wood_light'],.006)
for side in [-1,1]:
    for i in range(4):
        box('Cargo crate end',(crate_center[0]+side*.32,crate_center[1],.06+i*.145),(.06,.61,.139),M['wood'],.005)
for i in range(5):
    box('Cargo crate lid',(crate_center[0]+(i-2)*.137,crate_center[1],.61),(.132,.63,.055),M['wood_light'],.005)

# The opposite rail has a low open shot locker to break up the repeated barrels.
variety_path = ROOT/'tools/election_props/deck_prop_variety.py'
variety_namespace = {'__file__': str(variety_path)}
exec(compile(variety_path.read_text(encoding='utf8'), str(variety_path), 'exec'), variety_namespace)
variety_namespace['create_shot_locker'](environment, OUT)

# Both ship sides carry fanned shrouds, ratlines and working wooden blocks.
for side,root_u in [(1,2.45),(-1,-3.55)]:
    base_y=side*3.82
    lines=[]
    for index in range(5):
        bottom=Vector((root_u+index*.43,base_y,1.10))
        top=Vector((root_u-.92+index*.25,side*2.25,5.80))
        lines.append((bottom,top))
        attachment=Vector((mast[0]+.20*cos(index*.21+side),mast[1]+.20*sin(index*.21+side),9.55+index*.075))
        helper['create_rope']('Shroud standing line %d %d'%(side,index),[bottom,bottom.lerp(top,.45),top,attachment],.026,M['rope'],environment)
        block_center=bottom+Vector((0,-side*.10,.16))
        helper['create_block_tackle']('Rigging pulley %d %d'%(side,index),block_center,.34,M['wood'],M['iron'],M['rope'],environment)
        # The block's lower line returns around the rail, with the loaded legs drawn taut.
        rope('Shroud belay to rail',[
            (bottom.x-.065,base_y-.10*side,1.00),
            (bottom.x-.055,base_y-.12*side,.905),
            (bottom.x,base_y+.095*side,.91),
            (bottom.x+.055,base_y+.12*side,1.065),
            (bottom.x+.065,base_y-.10*side,1.00)],.017,cyclic=True)
    for rung in range(13):
        t=.10+rung*.060
        intersections=[a.lerp(b,t) for a,b in lines]
        points=[]
        for a,b in zip(intersections,intersections[1:]):
            for segment in range(5):
                blend=segment/5
                point=a.lerp(b,blend)
                point.z-=.018*sin(pi*blend)
                points.append(point)
        points.append(intersections[-1])
        rope('Ratline %d %02d'%(side,rung),points,.015)

for obj in set(environment.objects)-existing:
    obj['reference_detail']=True

# Apply the ship direction to the environment only. The table and cast are separate assets.
for obj in environment.objects:
    if not obj.get('reference_rotated'):
        obj.matrix_world=rotation @ obj.matrix_world
        obj['reference_rotated']=True

# Apply the same directed contact wear when rebuilding this source through MCP.
finish_path = ROOT / 'tools/election_props/deck_finish_surface.py'
finish_namespace = {'__file__': str(finish_path)}
exec(compile(finish_path.read_text(encoding='utf8'), str(finish_path), 'exec'), finish_namespace)
finish_report = finish_namespace['apply_deck_finish'](environment, OUT)
(OUT / 'finish-surface-check.json').write_text(json.dumps(finish_report, indent=2), encoding='utf8')

# Scope-specific cabin joinery, rebuilt only in this verified GUI MCP session.
craft_path = ROOT / 'tools/election_props/deck_cabin_craft.py'
craft_namespace = {'__file__': str(craft_path)}
exec(compile(craft_path.read_text(encoding='utf8'), str(craft_path), 'exec'), craft_namespace)
craft_namespace['apply_cabin_craft'](environment, OUT)

# Keep the construction editable and merge only evaluated export copies by logical part.
runtime=bpy.data.collections.get('Reference deck | export meshes')
if runtime:
    for obj in list(runtime.objects):
        bpy.data.objects.remove(obj,do_unlink=True)
    bpy.data.collections.remove(runtime)
runtime=bpy.data.collections.new('Reference deck | export meshes')
scene.collection.children.link(runtime)
deps=bpy.context.evaluated_depsgraph_get()
groups={}
topology={'mesh_objects':0,'vertices':0,'non_manifold_edges':0,'open_parts':[]}
for obj in environment.objects:
    evaluated=obj.evaluated_get(deps)
    mesh=bpy.data.meshes.new_from_object(evaluated, depsgraph=deps)
    if not mesh or not len(mesh.vertices):
        continue
    copy=bpy.data.objects.new(obj.name+' export',mesh)
    runtime.objects.link(copy)
    mesh.transform(obj.matrix_world)
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000001)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bad=sum(not edge.is_manifold for edge in bm.edges)
    topology['mesh_objects']+=1
    topology['vertices']+=len(bm.verts)
    topology['non_manifold_edges']+=bad
    if bad:
        topology['open_parts'].append({'name':obj.name,'edges':bad})
    bm.to_mesh(mesh)
    bm.free()
    if obj.name.startswith('Sea surface'):
        key='Sea'
    elif obj.name.startswith(('Deck plank','Flush deck')):
        key='Decking'
    elif 'stair' in obj.name.lower():
        key='Staircases'
    elif obj.name.startswith(('Cabin ','Companion ','Bulkhead ','Shadowed ','Quarterdeck ','Upper deck')):
        key='CabinAndQuarterdeck'
    elif 'mast' in obj.name.lower():
        key='Mainmast'
    elif obj.name.startswith(('Shroud ','Ratline ','Rigging ')):
        key='Rigging'
    elif 'rail' in obj.name.lower():
        key='Bulwarks'
    else:
        key='DeckProps'
    groups.setdefault(key,[]).append(copy)

merged=[]
for name,objects in groups.items():
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
    bpy.ops.object.join()
    result=bpy.context.object
    result.name=name
    merged.append(result)
bpy.ops.object.select_all(action='DESELECT')
for obj in merged:
    obj.select_set(True)
bpy.context.view_layer.objects.active=merged[0]
bpy.ops.export_scene.gltf(filepath=str(ASSETS/'deck_reference_environment.glb'),export_format='GLB',use_selection=True,use_active_scene=True,export_yup=True,export_materials='EXPORT',export_cameras=False,export_lights=False,export_animations=False)

runtime.hide_render=True
runtime.hide_viewport=True
report={'source_parts':len(environment.objects),'export_meshes':len(merged),'topology':topology,'ship_rotation_degrees':-40,'components':components,'barrels':barrels,'deck_top':-.015}
(OUT/'model-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == 'VIEW_3D':
            area.spaces.active.region_3d.view_location = Vector((0,0,1.1))
            area.spaces.active.region_3d.view_distance = 11.0
            area.spaces.active.region_3d.view_rotation = Vector((.08,-6.0,6.8)).to_track_quat('Z','Y')
            area.spaces.active.region_3d.view_perspective = 'PERSP'
            area.spaces.active.shading.color_type = 'MATERIAL'
bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE))
print('REFERENCE_ENVIRONMENT_EXPORTED',json.dumps(report,ensure_ascii=False))
