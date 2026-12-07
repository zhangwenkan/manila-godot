"""Build editable raised lettering in the verified GUI Blender MCP session."""

import json
import math
import re
import string
from pathlib import Path

import bpy
import bmesh


PROJECT = Path('F:/马尼拉godot/manila-godot')
ASSET = PROJECT / 'demo/tropical_harbor_3d/assets/auction/notice_glyphs.glb'
OUTPUT = PROJECT / 'docs/previews/notice-reference-20261204'


def build_notice_glyphs():
    previous_scene = bpy.context.window.scene
    scene = bpy.data.scenes.get('Raised notice lettering')
    if scene:
        for obj in list(scene.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.scenes.remove(scene)
    scene = bpy.data.scenes.new('Raised notice lettering')
    bpy.context.window.scene = scene

    root = bpy.data.objects.new('NoticeGlyphs', None)
    scene.collection.objects.link(root)
    root['front_direction'] = 'Godot +Z'
    root['font_em_size'] = 1.0
    root['letter_spacing'] = .085

    material = bpy.data.materials.new('Raised lettering ivory')
    material.diffuse_color = (.82, .75, .57, 1)
    material.use_nodes = True
    shader = next(node for node in material.node_tree.nodes if node.type == 'BSDF_PRINCIPLED')
    shader.inputs['Base Color'].default_value = material.diffuse_color
    shader.inputs['Roughness'].default_value = .57
    shader.inputs['Metallic'].default_value = 0
    shader.inputs['Specular IOR Level'].default_value = .27

    chinese_font = bpy.data.fonts.load('C:/Windows/Fonts/simhei.ttf', check_existing=True)
    latin_font = bpy.data.fonts.load('C:/Windows/Fonts/arialbd.ttf', check_existing=True)
    source = '\n'.join((PROJECT / path).read_text(encoding='utf-8-sig') for path in [
        'demo/tropical_harbor_3d/ui/election_stage.gd',
        'demo/tropical_harbor_3d/fleet/fleet_state.gd',
    ])
    characters = sorted(set(string.ascii_letters + string.digits + "?'-·×" + ''.join(re.findall(r'[\u3400-\u9fff]', source))))
    glyphs = {}
    for character in characters:
        name = 'g%04X' % ord(character)
        curve = bpy.data.curves.new(name + ' editable text', 'FONT')
        curve.body = character
        curve.font = chinese_font if ord(character) >= 0x3400 else latin_font
        curve.size = 1.0
        curve.resolution_u = 8
        curve.fill_mode = 'BOTH'
        curve.extrude = .025
        curve.bevel_depth = .006
        curve.bevel_resolution = 2
        curve.materials.append(material)
        editable = bpy.data.objects.new(name + ' source', curve)
        scene.collection.objects.link(editable)
        editable.parent = root
        editable['character'] = character
        bpy.context.view_layer.update()

        # The editable FONT remains in the source. Only evaluated geometry is exported.
        evaluated = editable.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh = bpy.data.meshes.new_from_object(evaluated)
        low_x = min(vertex.co.x for vertex in mesh.vertices)
        low_z = min(vertex.co.z for vertex in mesh.vertices)
        for vertex in mesh.vertices:
            x, y, z = vertex.co
            # Upright after glTF's Y-up conversion, with its rear face at Z=0.
            vertex.co = (x - low_x, -(z - low_z), y - .35)
        mesh.update()
        runtime = bpy.data.objects.new(name, mesh)
        scene.collection.objects.link(runtime)
        runtime.parent = root
        runtime['character'] = character
        runtime['codepoint'] = ord(character)
        width = max(vertex.co.x for vertex in mesh.vertices)
        runtime['advance'] = width + .085
        bm = bmesh.new()
        bm.from_mesh(mesh)
        # Text cap triangulation can duplicate boundary vertices. Weld them for audit.
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=.000001)
        boundary_edges = sum(not edge.is_manifold for edge in bm.edges)
        bm.free()
        glyphs[character] = {'node': name, 'advance': width + .085,
                             'vertices': len(mesh.vertices), 'nonmanifold_edges': boundary_edges}
        editable.hide_render = True
        editable.hide_set(True)

    bpy.ops.object.select_all(action='DESELECT')
    root.select_set(True)
    for obj in scene.objects:
        if obj.type == 'MESH':
            obj.select_set(True)
    bpy.context.view_layer.objects.active = root
    ASSET.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(ASSET), export_format='GLB', use_selection=True,
                             use_active_scene=True, export_yup=True, export_extras=True,
                             export_animations=False, export_cameras=False, export_lights=False)
    # Keep the model meshes visible in the source, and editable text as hidden originals.
    OUTPUT.mkdir(parents=True, exist_ok=True)
    report = {'asset': str(ASSET), 'glyph_count': len(glyphs), 'glyphs': glyphs,
              'unit_depth': .062, 'baseline_center': .35,
              'fonts': ['simhei.ttf', 'arialbd.ttf']}
    (OUTPUT / 'notice-glyphs.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    scene['notice_glyph_build'] = json.dumps(report, ensure_ascii=False)
    bpy.context.window.scene = previous_scene
    print('NOTICE_GLYPHS_COMPLETE ' + json.dumps({'glyph_count': len(glyphs), 'asset': str(ASSET)}, ensure_ascii=False))
    return report


NOTICE_GLYPHS_RESULT = build_notice_glyphs()
