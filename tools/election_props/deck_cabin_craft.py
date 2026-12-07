"""Cabin joinery pass. Invoke only inside the verified GUI Blender MCP session."""
from pathlib import Path
import bpy,bmesh,math,json
import numpy as np
from mathutils import Matrix,Vector

PREFIXES=('Cabin ','Companion ','Bulkhead ','Shadowed ','Quarterdeck ','Upper deck')
ROT=Matrix.Rotation(math.radians(-40),4,'Z')

def apply_cabin_craft(environment,output_directory):
    out=Path(output_directory);out.mkdir(parents=True,exist_ok=True)
    root=Path('F:/马尼拉godot/manila-godot')
    surface={}
    exec(compile((root/'tools/election_props/deck_weight_surface.py').read_text(encoding='utf8'),'deck_weight_surface.py','exec'),surface)
    write_image=surface['_packed_image']
    mats={};textures=[]
    # Four separate cut faces per atlas: two quiet long-grain faces, end grain,
    # and a rubbed side. UVs stay within their tile rather than repeating an atlas.
    for key,hexcolor,rough in [('fill','938574',.84),('frame','71604d',.76),('door','637d73',.81),('iron','454c49',.73)]:
        size=512
        v,u=np.mgrid[0:size,0:size].astype(np.float32)/(size-1)
        color=np.zeros((1024,1024,3),dtype=np.float32)
        roughmap=np.zeros((1024,1024),dtype=np.float32)
        normal=np.zeros((1024,1024,3),dtype=np.float32)
        base=np.array([int(hexcolor[k:k+2],16)/255 for k in (0,2,4)])
        for tile in range(4):
            phase=tile*1.7+len(key)
            bend=v+.016*np.sin(u*6.4+phase)+.005*np.sin(u*14+phase)
            broad=np.sin(bend*19+phase)*.018+np.sin(bend*38+u*2)*.009
            cloud=np.sin(u*6+phase)*np.sin(v*5-phase)*.025
            pores=np.zeros_like(u)
            for k in range(8 if key=='frame' else 5):
                p=.08+((k*.137+tile*.083)% .84)
                span=np.exp(-((u-(.13+k*.107))/.105)**6)
                pores+=np.exp(-((v-p-.006*np.sin(u*8+k))/.0028)**2)*span
            pigment=1+broad+cloud-.05*pores
            height=.000025*broad-.000055*pores
            if tile==2:
                r=np.sqrt(((u-.31)*.85)**2+((v-.57)*1.16)**2)
                pigment=1+.026*np.sin(r*65)-.018*np.maximum(np.cos(r*97),0)**9
                height=.000025*np.sin(r*65)
            if tile==1:pigment*=.88 if key=='frame' else .968
            if tile==3:pigment*=1.09 if key=='frame' else 1.028
            rgb=base[None,None,:]*pigment[:,:,None]
            if key=='door':
                edge=np.maximum(np.exp(-v/.022),np.exp(-(1-v)/.022))
                worn=np.clip(edge*(.72+.28*np.sin(u*40+phase))+.12*np.maximum(np.sin(u*11+v*7),0)**10,0,.65)
                wood=np.array([.49,.405,.30])
                rgb=rgb*(1-worn[:,:,None])+wood*worn[:,:,None]
            if key=='iron':
                hammer=np.sin(u*36+np.sin(v*18))*np.sin(v*31)*.013
                rgb=base*(1+cloud[:,:,None]+hammer[:,:,None])
                height=.00007*hammer
            dv,du=np.gradient(height,.28/size,1.8/size)
            n=np.stack((-du,-dv,np.ones_like(u)),axis=-1)
            n/=np.linalg.norm(n,axis=-1,keepdims=True)
            yy=(tile//2)*size;xx=(tile%2)*size
            color[yy:yy+size,xx:xx+size]=np.clip(rgb,0,1)
            roughmap[yy:yy+size,xx:xx+size]=np.clip(rough+.025*np.sin(u*7+phase)*np.sin(v*9)+pores*.035,.62,.91)
            normal[yy:yy+size,xx:xx+size]=n*.5+.5
        mat=bpy.data.materials.get('Cabin craft '+key) or bpy.data.materials.new('Cabin craft '+key)
        mat.use_nodes=True
        nodes=mat.node_tree.nodes;nodes.clear();links=mat.node_tree.links
        shader=nodes.new('ShaderNodeBsdfPrincipled');output=nodes.new('ShaderNodeOutputMaterial')
        links.new(shader.outputs['BSDF'],output.inputs['Surface'])
        shader.inputs['Specular IOR Level'].default_value=.23
        shader.inputs['Metallic'].default_value=.48 if key=='iron' else 0
        mat.diffuse_color=(*base,1)
        for label,array,space in [('Color',color,'sRGB'),('Roughness',np.repeat(roughmap[:,:,None],3,axis=2),'Non-Color'),('Normal',normal,'Non-Color')]:
            im=write_image('CabinCraft_'+key+'_'+label,array,out,space)
            tex=nodes.new('ShaderNodeTexImage');tex.image=im;tex.extension='EXTEND'
            if label=='Normal':
                n=nodes.new('ShaderNodeNormalMap');n.uv_map='UVMap'
                links.new(tex.outputs['Color'],n.inputs['Color']);links.new(n.outputs['Normal'],shader.inputs['Normal'])
            else:links.new(tex.outputs['Color'],shader.inputs['Base Color' if label=='Color' else 'Roughness'])
            textures.append(str(out/(im.name+'.png')))
        mats[key]=mat
    old=[o for o in environment.objects if o.name.startswith(PREFIXES)]
    removed=[o.name for o in old]
    for obj in old:bpy.data.objects.remove(obj,do_unlink=True)
    created=[]
    def mesh(name,verts,faces,material,grain=2,bevel=.003):
        data=bpy.data.meshes.new(name);data.from_pydata(verts,[],faces);data.update()
        bm=bmesh.new();bm.from_mesh(data);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(data);bm.free()
        data.materials.append(material)
        obj=bpy.data.objects.new(name,data);environment.objects.link(obj)
        obj['cabin_craft']=True;obj['reference_rotated']=True
        uv=data.uv_layers.new(name='UVMap')
        lo=np.min(np.array(verts),axis=0);hi=np.max(np.array(verts),axis=0)
        for p in data.polygons:
            axis=max(range(3),key=lambda a:abs(p.normal[a]))
            across=next(a for a in range(3) if a not in (axis,grain)) if axis!=grain else (grain+1)%3
            along=grain if axis!=grain else (grain+2)%3
            tile=2 if axis==grain else (0 if axis==0 and p.normal.x>0 else (3 if axis==2 else 1))
            for i in p.loop_indices:
                co=data.vertices[data.loops[i].vertex_index].co
                a=(co[along]-lo[along])/max(hi[along]-lo[along],1e-6)
                b=(co[across]-lo[across])/max(hi[across]-lo[across],1e-6)
                uv.data[i].uv=((tile%2)*.5+.004+a*.492,(tile//2)*.5+.004+b*.492)
        if bevel:
            mod=obj.modifiers.new('Restrained cut arris','BEVEL');mod.width=bevel;mod.segments=1
            mod=obj.modifiers.new('Broad planar faces','WEIGHTED_NORMAL');mod.keep_sharp=True
        created.append(obj)
        return obj
    def box(name,center,size,material,grain=None,bevel=.003):
        a,b,c=[s/2 for s in size]
        verts=[(-a,-b,-c),(a,-b,-c),(a,b,-c),(-a,b,-c),(-a,-b,c),(a,-b,c),(a,b,c),(-a,b,c)]
        obj=mesh(name,verts,[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],material,grain if grain is not None else max(range(3),key=lambda i:size[i]),bevel)
        obj.location=center;return obj
    def prism(name,x0,x1,outline,material,grain=1,bevel=.003):
        n=len(outline);verts=[(x,y,z) for x in (x0,x1) for y,z in outline]
        faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
        return mesh(name,verts,faces,material,grain,bevel)
    def beam(name,a,b,width,depth,material,bevel=.003):
        a,b=Vector(a),Vector(b);obj=box(name,(a+b)/2,(width,depth,(b-a).length),material,2,bevel)
        obj.rotation_euler=(b-a).to_track_quat('Z','Y').to_euler();return obj
    def pin(name,center,radius,depth,material,axis='X',segments=12):
        verts=[(radius*math.cos(i*math.tau/segments),radius*math.sin(i*math.tau/segments),z) for z in (-depth/2,depth/2) for i in range(segments)]
        faces=[tuple(reversed(range(segments))),tuple(range(segments,2*segments))]+[(i,(i+1)%segments,(i+1)%segments+segments,i+segments) for i in range(segments)]
        obj=mesh(name,verts,faces,material,2,.0008);obj.location=center
        if axis=='X':obj.rotation_euler.y=math.pi/2
        return obj
    def rubbed_front(obj):
        # Reuse the lighter rubbed cut-face tile on exposed joinery; no new material.
        uv=obj.data.uv_layers.active
        for p in obj.data.polygons:
            if p.normal.x>.9:
                for i in p.loop_indices:
                    u,v=uv.data[i].uv
                    uv.data[i].uv=(u% .5+.5,v% .5+.5)
        return obj
    # Wall infill is an enclosed, quiet plane behind the actual supporting timbers.
    for side,(start,end) in enumerate([(-3.68,-.775),(.275,3.68)]):
        count=round((end-start)/.31);step=(end-start)/count
        for i in range(count):
            y=start+(i+.5)*step
            box('Cabin craft infill %d %02d'%(side,i),(-4.983,y,.9225),(.064,step-.003,1.875),mats['fill'],2,.0014)
        box('Bulkhead craft lower sill %d'%side,(-4.87,(start+end)/2,.045),(.19,end-start,.12),mats['frame'],1,.004)
    posts=[-3.57,-1.38,.68,3.57]
    for i,y in enumerate(posts):
        box('Bulkhead craft load post %d'%i,(-4.806,y,.9225),(.28,.22,1.875),mats['frame'],2,.006)
        direction=1 if i in (0,2) else -1
        # A shaped solid lodging knee, with a broad tapered throat and two housed ends.
        outline=[(y,1.48),(y+direction*.09,1.48),(y+direction*.15,1.57),(y+direction*.23,1.65),(y+direction*.34,1.72),(y+direction*.48,1.76),(y+direction*.57,1.77),(y+direction*.57,1.865),(y,1.865)]
        rubbed_front(prism('Bulkhead craft lodging knee %d'%i,-4.84,-4.715,outline,mats['frame'],1,.003))
        # The throat is recessed behind the post and beam faces, with a housed top.
        for dy,z in [(.19,1.73),(.46,1.815)]:
            pin('Bulkhead craft knee peg %d'%i,(-4.713,y+direction*dy,z),.011,.005,mats['frame'])
        for z in (.19,1.74):pin('Bulkhead craft oak pin %d'%i,(-4.662,y,z),.014,.004,mats['frame'])
    # Two timbers meet in a diagonal scarf directly over the second post.
    prism('Quarterdeck craft beam port',-4.97,-4.635,[(-3.97,1.86),(-1.272,1.86),(-1.492,2.10),(-3.97,2.10)],mats['frame'],1,.006)
    prism('Quarterdeck craft beam starboard',-4.97,-4.635,[(-1.268,1.86),(3.97,1.86),(3.97,2.10),(-1.488,2.10)],mats['frame'],1,.006)
    # A narrow deck edge covers the board ends, not another equally thick beam.
    # Thin fascia has a small overhang. The beam behind it remains substantial.
    rubbed_front(box('Quarterdeck craft deck edge',(-4.592,0,2.157),(.058,7.94,.064),mats['frame'],1,.002))
    floor=bpy.data.materials['Reference warm deck']
    for i in range(30):
        box('Upper deck craft plank %02d'%i,(-6.08,-3.9+(i+.5)*.26,2.1475),(2.93,.256,.095),floor,0,.002)
    # Inward-opening door: a thin planked leaf with backing braces and real fittings.
    for i,y in enumerate([-.875,.375]):
        box('Companion craft jamb %d'%i,(-4.827,y,.9225),(.238,.20,1.875),mats['frame'],2,.005)
        inner=y+(.112 if i==0 else -.112)
        box('Companion craft rebate %d'%i,(-4.870,inner,.91),(.032,.024,1.76),mats['frame'],2,.001)
    box('Companion craft header stop',(-4.870,-.25,1.817),(.038,1.05,.07),mats['frame'],1,.002)
    box('Companion craft worn threshold',(-4.84,-.25,.012),(.34,1.05,.054),mats['frame'],1,.007)
    box('Shadowed cabin craft rear',(-6.90,-.25,.91),(.12,2,1.88),mats['frame'],1,.002)
    for i,y in enumerate([-.99,.49]):box('Cabin craft inner return %d'%i,(-5.94,y,.91),(1.85,.055,1.85),mats['fill'],0,.002)
    leaf=[]
    def part(obj):leaf.append(obj);return obj
    width=1.01
    for i in range(4):part(box('Companion craft door board %d'%i,(0,(i+.5)*width/4,.91),(.046,width/4-.003,1.71),mats['door'],2,.0025))
    for z in (.35,1.46):part(box('Companion craft door back ledge',(-.040,width/2,z),(.032,.942,.105),mats['frame'],1,.003))
    part(beam('Companion craft door rising brace',(-.040,.10,.405),(-.040,.91,1.405),.032,.075,mats['frame'],.002))
    for z in (.35,1.46):
        # Front straps sit on the leaf; vertical knuckle sits on the frame hinge axis.
        part(box('Companion craft hinge strap',(.028,.14,z),(.008,.28,.047),mats['iron'],1,.002))
        for y in (.065,.235):part(pin('Companion craft strap rivet',(.035,y,z),.009,.005,mats['iron']))
        part(pin('Companion craft hinge knuckle',(0,0,z),.022,.115,mats['iron'],'Z'))
    part(box('Companion craft latch plate',(.029,.87,.94),(.009,.085,.15),mats['iron'],2,.003))
    for z in (.89,.99):part(pin('Companion craft latch screw',(.038,.87,z),.008,.006,mats['iron']))
    # Squared pull, with two stand-offs, is legible at the close view without a large ring.
    for z in (.91,.97):part(box('Companion craft pull foot',(.053,.87,z),(.04,.018,.018),mats['iron'],0,.003))
    part(box('Companion craft pull grip',(.075,.87,.94),(.018,.018,.078),mats['iron'],2,.004))
    hinge=Matrix.Translation(Vector((-4.916,-.758,0)))@Matrix.Rotation(math.radians(31),4,'Z')
    bpy.context.view_layer.update()
    for obj in leaf:obj.matrix_world=hinge@obj.matrix_world
    for z in (.35,1.46):
        box('Companion craft frame hinge pad',(-4.912,-.817,z),(.018,.10,.13),mats['iron'],2,.002)
        pin('Companion craft frame hinge peg',(-4.898,-.837,z),.009,.009,mats['iron'])
    # Capped main posts carry the rails; slimmer balusters fill the openings.
    rail_reports=[]
    def rail(name,a,b,count,main_indices):
        a,b=Vector(a),Vector(b);length=(b-a).length;direction=(b-a).normalized()
        angle=math.atan2(direction.y,direction.x)
        mid=(a+b)/2
        obj=box(name+' handrail',(mid.x,mid.y,3.248),(length+.20,.18,.066),mats['frame'],0,.005);obj.rotation_euler.z=angle
        for j,(first,last) in enumerate(zip(main_indices,main_indices[1:])):
            p=a.lerp(b,(first+last)/(2*(count-1)))
            span=(last-first)*length/(count-1)-.14+.035
            obj=box(name+' housed lower rail %02d'%j,(p.x,p.y,2.365),(span,.086,.080),mats['frame'],0,.003);obj.rotation_euler.z=angle
        widths=[]
        for i in range(count):
            p=a.lerp(b,i/(count-1));main=i in main_indices
            width=.14 if main else .072;depth=.15 if main else .082
            low=2.145 if main else 2.395;high=3.225
            obj=box(name+(' main post ' if main else ' baluster ')+'%02d'%i,(p.x,p.y,(low+high)/2),(width,depth,high-low),mats['frame'],2,.004 if main else .0025)
            obj.rotation_euler.z=angle;widths.append(width)
            if main:
                obj=box(name+' root ferrule %02d'%i,(p.x,p.y,2.218),(.146,.156,.032),mats['iron'],2,.001);obj.rotation_euler.z=angle
                # A flush oak peg marks the rail/post joint, without a dark metal dot.
                normal=Vector((-direction.y,direction.x,0))
                for sign in (-1,1):
                    q=p+normal*(sign*(depth/2+.001))
                    obj=pin(name+' joint peg %02d'%i,(q.x,q.y,2.365),.010,.004,mats['frame'])
                    obj.rotation_euler=(normal*sign).to_track_quat('Z','Y').to_euler()
        gaps=[length/(count-1)-(widths[i]+widths[i+1])/2 for i in range(count-1)]
        rail_reports.append({'name':name,'posts':count,'main_posts':len(main_indices),'slender_balusters':count-len(main_indices),'clear_gaps_m':gaps,'cap_top_z':3.281})
    rail('Upper deck craft front',(-4.90,-2.43,0),(-4.90,1.00,0),9,[0,4,8])
    rail('Upper deck craft side',(-7.4,3.86,0),(-4.98,3.86,0),7,[0,6])
    bpy.context.view_layer.update()
    for obj in created:obj.matrix_world=ROT@obj.matrix_world
    bpy.context.view_layer.update()
    report={'removed':removed,'created':[o.name for o in created],'images':textures,'railings':rail_reports,'knee_front_x':-4.715,'fascia_thickness_m':.064,'door_open_degrees':31,'wall_front_x':-4.951,'post_front_x':-4.666,'beam_front_x':-4.635,'beam_bottom_z':1.86,'beam_top_z':2.10,'upper_deck_top_z':2.195,'door_leaf_thickness':.046,'scope':'Cabin structure, door and upper railing. Intentional housed joints are static assemblies.'}
    for im in list(bpy.data.images):
        if im.name.startswith('CabinCraft_') and im.users==0:bpy.data.images.remove(im)
    for im in bpy.data.images:
        if im.name.startswith('CabinCraft_'):im.name=im.name.split('.')[0]
    report['images']=[str(out/('CabinCraft_'+key+'_'+label+'.png')) for key in mats for label in ('Color','Roughness','Normal')]
    (out/'craft-design.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    return report
