"""Author the deck's small drying canvas in the isolated GUI Blender, via MCP only.

The existing deck and continuous mast rope are not re-exported or edited.
The rope's runtime shader only bends its low, free portions.
"""
import bpy, bmesh, math, json, hashlib, struct
import numpy as np
from pathlib import Path
from mathutils import Vector, Matrix

ROOT=Path('F:/马尼拉godot/manila-godot')
OUT=ROOT/'docs/previews/deck-life-20261207'
SOURCE=OUT/'Manila_Deck_Life.blend'
assert Path(bpy.data.filepath).resolve()==SOURCE.resolve()
ASSET=ROOT/'demo/tropical_harbor_3d/assets/auction/deck_canvas.glb'
rotation=Matrix.Rotation(math.radians(-40),4,'Z')
name='Deck life | drying canvas'
old=bpy.data.collections.get(name)
if old:
    for o in list(old.objects):bpy.data.objects.remove(o,do_unlink=True)
    bpy.data.collections.remove(old)
col=bpy.data.collections.new(name)
bpy.context.scene.collection.children.link(col)

def image(name,pixels,data=False):
    old=bpy.data.images.get(name)
    if old:bpy.data.images.remove(old)
    im=bpy.data.images.new(name,width=pixels.shape[1],height=pixels.shape[0],alpha=True)
    if data:im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(np.asarray(pixels,dtype=np.float32).ravel())
    im.filepath_raw=str(OUT/(name+'.png'))
    im.file_format='PNG';im.save();im.pack()
    return im

n=512
v,u=np.mgrid[0:1:complex(n),0:1:complex(n)]
rng=np.random.default_rng(1207)
grain=rng.normal(0,.005,(n,n))
weave=.009*np.sin(u*math.tau*139)*np.sin(v*math.tau*157)
fold=.025*np.sin(u*math.tau*3.3+.6)*(.3+.7*v)
stains=.025*np.sin(u*19+v*8)*np.sin(v*12-u*5)
base=np.array([.42,.53,.51])[None,None,:]+(grain+weave+fold+stains)[...,None]
edge=np.minimum(u,1-u)
sel=edge<.034
base[sel]=np.array([.55,.57,.49])+(grain+weave)[sel,None]
base+=np.exp(-((v-.94)/.10)**2)[...,None]*np.array([.07,.045,.01])
stitch=((np.abs(u-.023)<.0025)|(np.abs(u-.977)<.0025)|(np.abs(v-.965)<.0025))&(np.sin(v*math.tau*70+u*math.tau*70)>.25)
base[stitch]=[.38,.37,.29]
rgba=np.ones((n,n,4));rgba[:,:,:3]=np.clip(base,0,1)
color=image('DeckCanvas_Color',rgba)
rough=rgba.copy();rough[:,:,:3]=(.86+grain*2+weave)[...,None]
rough=image('DeckCanvas_Roughness',rough,True)
normal=np.ones((n,n,4));normal[:,:,0]=.5+.055*np.sin(u*math.tau*139);normal[:,:,1]=.5+.045*np.sin(v*math.tau*157);normal[:,:,2]=.994
normal=image('DeckCanvas_Normal',normal,True)
mat=bpy.data.materials.get('Deck weathered canvas') or bpy.data.materials.new('Deck weathered canvas')
mat.use_nodes=True
nodes=mat.node_tree.nodes;links=mat.node_tree.links
nodes.clear();out=nodes.new('ShaderNodeOutputMaterial');bs=nodes.new('ShaderNodeBsdfPrincipled');links.new(bs.outputs['BSDF'],out.inputs['Surface'])
bs.inputs['Roughness'].default_value=.87;bs.inputs['Specular IOR Level'].default_value=.23
for im,key in [(color,'Base Color'),(rough,'Roughness')]:
    tex=nodes.new('ShaderNodeTexImage');tex.image=im;links.new(tex.outputs['Color'],bs.inputs[key])
tex=nodes.new('ShaderNodeTexImage');tex.image=normal
nm=nodes.new('ShaderNodeNormalMap');nm.inputs['Strength'].default_value=.42
links.new(tex.outputs['Color'],nm.inputs['Color']);links.new(nm.outputs['Normal'],bs.inputs['Normal'])

# Cross-section: short outer return, supported saddle on the cap, long inner fall.
# Ship rail cap: y=3.84, centre z=1.025, half-depth .1025, top=1.0775.
path=[(3.998,.995),(3.994,1.02),(3.972,1.0805),(3.925,1.0805),
      (3.86,1.0805),(3.795,1.0805),(3.749,1.0805),(3.722,1.025)]
for i in range(1,27):
    t=i/26
    path.append((3.715-.055*t,1.025-.67*t))
nu=32;nv=len(path)-1
verts=[];weights=[];uvs=[]
for j,(y,z) in enumerate(path):
    front=max(0,(j-10)/(nv-10))
    for i in range(nu+1):
        u=i/nu
        x=-3.12+(u-.5)*.84
        shape=front**1.4
        pleat=shape*(.018*math.sin(u*math.tau*3.2+.4)+.009*math.sin(u*math.tau*6.1))
        zz=z+shape*(.017*math.sin(u*math.pi*2.5)+.012*(u-.4))
        verts.append(tuple(rotation@Vector((x,y-.020+pleat,zz))))
        weights.append((front**1.7*.86,u,1,1))
        uvs.append((u,j/nv))
faces=[]
for j in range(nv):
    for i in range(nu):
        # Small sewn openings let the lashings return below the rail through the
        # supported cloth. No string needs to pass through a solid cloth face.
        if j==9 and i in (3,29):continue
        a=j*(nu+1)+i;faces.append((a,a+1,a+nu+2,a+nu+1))
mesh=bpy.data.meshes.new('Canvas tailored grid');mesh.from_pydata(verts,[],faces);mesh.update()
obj=bpy.data.objects.new('DeckCanvas',mesh);col.objects.link(obj);mesh.materials.append(mat)
uv=mesh.uv_layers.new(name='UVMap')
for loop in mesh.loops:uv.data[loop.index].uv=uvs[loop.vertex_index]
colors=mesh.color_attributes.new(name='WindWeights',type='FLOAT_COLOR',domain='POINT')
for item,value in zip(colors.data,weights):item.color=value
for p in mesh.polygons:p.use_smooth=True
sol=obj.modifiers.new('Woven cloth thickness','SOLIDIFY');sol.thickness=.003;sol.offset=0
obj['wind_weight_channels']='R=free-fall weight, G=across cloth, B=1. Supported cap band is exactly zero.'
obj['attachment']='Draped over starboard bulwark cap, secured by two turns; no moving rail or ties.'

# Two restrained lashings around the supporting rail, with tucked ends.
rope_mat=bpy.data.materials.get('Reference flax rope')
for index,x in enumerate([-3.54+3.5*.02625,-3.54+29.5*.02625]):
    curve=bpy.data.curves.new('Canvas lashing','CURVE');curve.dimensions='3D';curve.bevel_depth=.006
    curve.bevel_resolution=2;curve.resolution_u=1
    pts=[]
    for cy,cz in [(3.96,1.090),(3.978,1.084),(3.990,1.065),(3.993,1.025),
                  (3.995,.982),(3.980,.960),(3.930,.960),(3.750,.960),
                  (3.680,.960),(3.679,.985),(3.685,1.028),(3.700,1.065),
                  (3.718,1.090),(3.750,1.090),(3.840,1.090),(3.940,1.090)]:
        pts.append(rotation@Vector((x,cy,cz)))
    spline=curve.splines.new('POLY');spline.points.add(len(pts)-1);spline.use_cyclic_u=True
    for p,co in zip(spline.points,pts):p.co=(*co,1)
    curve.materials.append(rope_mat)
    o=bpy.data.objects.new('Canvas stationary lashing %d'%index,curve);col.objects.link(o)

# Export evaluated copies; keep the original grid, modifiers and attachments editable.
bpy.context.view_layer.update()
copies=[];report={'meshes':[]}
deps=bpy.context.evaluated_depsgraph_get()
for o in list(col.objects):
    m=bpy.data.meshes.new_from_object(o.evaluated_get(deps),depsgraph=deps)
    cp=bpy.data.objects.new(o.name+'_export',m);col.objects.link(cp);copies.append(cp)
    bm=bmesh.new();bm.from_mesh(m);bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000001)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bad=sum(not e.is_manifold for e in bm.edges)
    bmesh.ops.triangulate(bm,faces=list(bm.faces));bm.to_mesh(m);bm.free()
    report['meshes'].append({'name':o.name,'vertices':len(m.vertices),'triangles':len(m.polygons),'non_manifold':bad})
    assert bad==0, report['meshes'][-1]
bpy.ops.object.select_all(action='DESELECT')
for cp in copies:cp.select_set(True)
bpy.context.view_layer.objects.active=copies[0]
bpy.ops.export_scene.gltf(filepath=str(ASSET),export_format='GLB',use_selection=True,export_yup=True,export_materials='EXPORT',export_cameras=False,export_lights=False,export_animations=False,export_tangents=True,export_vertex_color='NAME',export_vertex_color_name='WindWeights',export_all_vertex_colors=False)
for cp in copies:bpy.data.objects.remove(cp,do_unlink=True)
report['sha256']=hashlib.sha256(ASSET.read_bytes()).hexdigest()
report['attachment_ship']={'x':[-3.54+3.5*.02625,-3.54+29.5*.02625],'rail_y':3.84,'top':1.0775}
report['weight_range']=[min(w[0] for w in weights),max(w[0] for w in weights)]
(OUT/'canvas-model-check.json').write_text(json.dumps(report,indent=2),encoding='utf8')
bpy.ops.file.pack_all();bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE))
print('DECK_CANVAS',json.dumps(report),'dirty',bpy.data.is_dirty)
