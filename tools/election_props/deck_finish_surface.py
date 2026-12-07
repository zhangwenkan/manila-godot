"""Apply directed timber wear in the verified GUI Blender MCP session only."""
from pathlib import Path
import math
import bpy
import numpy as np


def apply_deck_finish(environment, output_directory):
    output_directory = Path(output_directory)
    helpers = {}
    exec(compile((Path(__file__).parent / 'deck_weight_surface.py').read_text(encoding='utf8'),
                 'deck_weight_surface.py', 'exec'), helpers)
    pack = helpers['_packed_image']
    size = 1024
    v, u = np.mgrid[0:size, 0:size].astype(np.float32) / size
    report = {'materials': {}, 'objects': []}

    def material(key, name, base, pigment, roughness, height, spans):
        mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        mat.use_nodes = True
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        for node in list(nodes):
            if node.type not in {'OUTPUT_MATERIAL', 'BSDF_PRINCIPLED'}:
                nodes.remove(node)
        shader = next(node for node in nodes if node.type == 'BSDF_PRINCIPLED')
        dv, du = np.gradient(height, spans[1] / size, spans[0] / size)
        if key == 'contact':
            du = (np.roll(height,-1,axis=1)-np.roll(height,1,axis=1))/(2*spans[0]/size)
        if key == 'mast':
            dv = (np.roll(height,-1,axis=0)-np.roll(height,1,axis=0))/(2*spans[1]/size)
        normal = np.stack((-du, -dv, np.ones_like(u)), axis=-1)
        normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
        colors = np.clip(np.asarray(base)[None,None,:] * pigment[:,:,None], 0, 1)
        images = []
        for channel, pixels, space in [('Color',colors,'sRGB'),
                ('Roughness',np.repeat(roughness[:,:,None],3,axis=2),'Non-Color'),
                ('Normal',normal*.5+.5,'Non-Color')]:
            image_name = 'DeckFinish_' + key + '_' + channel
            previous = bpy.data.images.get(image_name)
            image = pack(image_name, pixels, output_directory, space)
            if previous is not None and previous != image:
                previous.user_remap(image)
                bpy.data.images.remove(previous)
            image.name = image_name
            images.append(image)
        uv = nodes.new('ShaderNodeUVMap')
        uv.uv_map = 'UVMap'
        textures = []
        for image in images:
            node = nodes.new('ShaderNodeTexImage')
            node.image = image
            node.extension = 'REPEAT'
            node.interpolation = 'Linear'
            links.new(uv.outputs['UV'], node.inputs['Vector'])
            textures.append(node)
        normal_node = nodes.new('ShaderNodeNormalMap')
        normal_node.space = 'TANGENT'
        normal_node.uv_map = 'UVMap'
        links.new(textures[2].outputs['Color'], normal_node.inputs['Color'])
        links.new(normal_node.outputs['Normal'], shader.inputs['Normal'])
        links.new(textures[0].outputs['Color'], shader.inputs['Base Color'])
        links.new(textures[1].outputs['Color'], shader.inputs['Roughness'])
        shader.inputs['Base Color'].default_value = (1,1,1,1)
        shader.inputs['Roughness'].default_value = 1
        shader.inputs['Specular IOR Level'].default_value = .23
        shader.inputs['Metallic'].default_value = 0
        mat.diffuse_color = tuple(c / 12.92 if c <= .04045 else ((c+.055)/1.055)**2.4 for c in base) + (1,)
        angles = np.degrees(np.arccos(np.clip(normal[:,:,2],-1,1)))
        report['materials'][name] = {'images':[str(output_directory / (image.name + '.png')) for image in images],
            'roughness_range':[float(roughness.min()),float(roughness.max())],
            'normal_angle_95_percentile_degrees':float(np.percentile(angles,95))}
        return mat

    # Full-height cylindrical mapping: U is mast height, V is its circumference.
    # Broad growth bands and four interrupted checks, with no painted light or AO.
    grain = v + .008 * np.sin(u * 9.5) + .003 * np.sin(u * 31)
    broad = np.sin(grain * math.tau * 9 + .22*np.sin(u*11))
    late = np.maximum(np.cos(grain * math.tau * 23 + .3),0)**8
    checks = np.zeros_like(u)
    for across, start, length in [(.13,.032,.072),(.38,.195,.15),(.62,.045,.16),(.86,.28,.14)]:
        path = across + .003*np.sin(u*22+across*10)
        span = np.exp(-((u-start-length*.5)/(length*.47))**6)
        checks += np.exp(-((v-path)/.0016)**2)*span
    hewn = np.sin(u*math.tau*4 + np.sin(v*math.tau*3))
    pigment = 1+.060*broad-.035*late+.015*hewn-.13*checks
    roughness = np.clip(.78+.025*late+.035*checks-.026*np.maximum(broad,0),.71,.86)
    height = .00018*broad-.00007*late-.00025*checks+.00008*hewn
    mast_material = material('mast','Reference worked mast',[147/255,114/255,82/255],pigment,roughness,height,(10.215,1.6))

    # Worn fibres remain local to the top and leading edge of contact surfaces.
    grain = v+.017*np.sin(u*math.tau)+.004*np.sin(u*math.tau*3)
    broad = np.sin(grain*30)
    late = np.maximum(np.cos(grain*61+.7),0)**9
    along = .48+.32*np.sin(u*math.tau*2+.5)+.12*np.cos(u*math.tau*5)
    edge = np.exp(-((v-(.91+.018*np.sin(u*math.tau*2)))/.075)**2)
    worn = np.clip(edge*along,0,1)
    pigment = 1+.035*broad-.023*late+.115*worn
    roughness = np.clip(.79+.018*late-.095*worn,.69,.82)
    height = (.000065*broad-.000038*late)*(1-.65*worn)
    contact_material = material('contact','Reference worn contact wood',[156/255,124/255,89/255],pigment,roughness,height,(1.17,.27))

    for obj in environment.objects:
        if obj.type != 'MESH':
            continue
        if obj.name == 'Mainmast tapered timber':
            obj.data.materials.clear()
            obj.data.materials.append(mast_material)
            uv = obj.data.uv_layers.get('UVMap')
            for poly in obj.data.polygons:
                poly.material_index = 0
                values = []
                for li in poly.loop_indices:
                    co = obj.data.vertices[obj.data.loops[li].vertex_index].co
                    values.append((li,co,(math.atan2(co.y+.20,co.x+3.10)+math.pi)/math.tau))
                if poly.index < 2:
                    for li,co,angle in values:
                        uv.data[li].uv = ((co.x+3.10)/.584+.5,(co.y+.20)/.584+.5)
                else:
                    seam = max(a for _,_,a in values)-min(a for _,_,a in values)>.5
                    for li,co,angle in values:
                        uv.data[li].uv = ((co.z+.015)/10.215,angle+1 if seam and angle<.5 else angle)
            report['objects'].append({'name':obj.name,'change':'full-height grain; cylindrical UV seam corrected'})
        elif 'staircase tread ' in obj.name:
            if contact_material.name not in obj.data.materials:
                obj.data.materials.append(contact_material)
            slot = obj.data.materials.find(contact_material.name)
            lower = [min(vert.co[i] for vert in obj.data.vertices) for i in range(3)]
            upper = [max(vert.co[i] for vert in obj.data.vertices) for i in range(3)]
            uv = obj.data.uv_layers.get('UVMap')
            for poly in obj.data.polygons:
                if poly.normal.z > .5 or poly.normal.x > .5:
                    poly.material_index = slot
                    for li in poly.loop_indices:
                        co = obj.data.vertices[obj.data.loops[li].vertex_index].co
                        across = (co.y-lower[1])/(upper[1]-lower[1])
                        depth = (co.x-lower[0])/(upper[0]-lower[0])
                        if poly.normal.x > .5:
                            depth = .88+.08*(co.z-lower[2])/(upper[2]-lower[2])
                        else:
                            depth = .06+.90*depth
                        uv.data[li].uv = (across,depth)
            report['objects'].append({'name':obj.name,'change':'leading-edge contact wear and nondegenerate front UV'})
        elif obj.name.endswith('continuous cap'):
            if contact_material.name not in obj.data.materials:
                obj.data.materials.append(contact_material)
            slot = obj.data.materials.find(contact_material.name)
            lower = [min(vert.co[i] for vert in obj.data.vertices) for i in range(3)]
            upper = [max(vert.co[i] for vert in obj.data.vertices) for i in range(3)]
            uv = obj.data.uv_layers.get('UVMap')
            offset = sum(map(ord,obj.name))%11/11
            for poly in obj.data.polygons:
                if poly.normal.z > .5:
                    poly.material_index = slot
                    for li in poly.loop_indices:
                        co = obj.data.vertices[obj.data.loops[li].vertex_index].co
                        uv.data[li].uv = ((co.x-lower[0])/1.8+offset,.06+.90*(co.y-lower[1])/(upper[1]-lower[1]))
            report['objects'].append({'name':obj.name,'change':'restrained cap-edge wear and metre-scaled grain'})
    return report
