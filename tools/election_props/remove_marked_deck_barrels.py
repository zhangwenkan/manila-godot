"""Remove the two user-marked casks from the current editable deck via Blender MCP.

This targeted pass preserves later mast/coil refinements; do not rebuild the deck.
"""
import bpy
import hashlib
import json
from pathlib import Path

REMOVED_BARRELS = ('Mast starboard cask', 'Table front spare cask')

def source_signature(obj):
    # Read original data without repeatedly creating meshes and invalidating the
    # dependency graph. The evaluated runtime export is checked separately.
    mesh = obj.data
    payload = {
        'matrix': [list(row) for row in obj.matrix_world],
        'materials': [m.name if m else None for m in mesh.materials],
    }
    if obj.type == 'MESH':
        payload.update(vertices=[list(v.co) for v in mesh.vertices],
            polygons=[list(p.vertices) for p in mesh.polygons],
            material_indices=[p.material_index for p in mesh.polygons],
            uv={uv.name: [list(loop.uv) for loop in uv.data] for uv in mesh.uv_layers})
    elif obj.type == 'CURVE':
        payload['splines'] = [[list(p.co) for p in s.points] for s in mesh.splines]
        payload['bezier'] = [[[list(p.co),list(p.handle_left),list(p.handle_right)] for p in s.bezier_points] for s in mesh.splines]
        payload['bevel'] = [mesh.bevel_depth,mesh.bevel_resolution,mesh.resolution_u]
    else:
        raise AssertionError(obj.type)
    return hashlib.sha256(json.dumps(payload, separators=(',', ':')).encode()).hexdigest()

def remove_marked_barrels(environment, report_path):
    targets = [obj for obj in environment.objects if obj.name.startswith(REMOVED_BARRELS)]
    counts = {name: sum(obj.name.startswith(name) for obj in targets) for name in REMOVED_BARRELS}
    assert all(count == 38 for count in counts.values()), counts
    protected = {obj.name: source_signature(obj) for obj in environment.objects if obj not in targets}
    before_count = len(environment.objects)
    removed = [obj.name for obj in targets]
    for obj in targets:
        bpy.data.objects.remove(obj, do_unlink=True)
    after = {obj.name: source_signature(obj) for obj in environment.objects}
    assert protected == after, 'Unrelated source object changed'
    report = {'removed_barrels': counts, 'removed_parts': removed,
              'before_parts': before_count, 'after_parts': len(environment.objects),
              'protected_objects_unchanged': len(protected), 'protected_sha256': protected}
    Path(report_path).write_text(json.dumps(report, indent=2), encoding='utf8')
    print('REMOVED_MARKED_BARRELS', json.dumps({k:v for k,v in report.items() if k not in ('protected_sha256','removed_parts')}))
    return report
