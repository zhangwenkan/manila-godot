"""Prepare reviewable H3 inputs/graphs only. No network, GPU, service or submission."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
OLD = ROOT / '.godot/kage-moonridge/graph.json'
SOURCE = ROOT / 'docs/previews/kage-moonridge-1080/generation'
ORIGINAL_COMFY = Path('E:/AI/minimax-h3-minimal/ComfyUI_windows_portable/ComfyUI')

DIRECTOR = '''<Picture 1> is the exact opening frame of this five-second stylized 3D animated character-select intro. <Picture 2> is a close detail of the SAME Kage to preserve his sculpt, short dark fringe, bold angular brows, brown eyes, charcoal hood and cloth face mask. One ninja, two separate tiled rooftops on a moonlit spring evening, one continuous camera move. The wrapped hilt stays firmly sheathed at the same angle behind his shoulder throughout.

integrated_multimodal_description: Start low at roof level with Kage in the supplied crouching pose on rooftop A, the warm lantern to the right, blossom branches and distant moonlit castle to the left. A few individual pink petals drift slowly through the air, readable against the dark background. During the first second his eyes snap to screen right, his planted fingertips peel off the tile and his rear boot visibly compresses into it. As he prepares, the camera smoothly pulls wider and slightly back to leave ample headroom for the jump and reveal the launch edge of rooftop A, a real open-air gap, and the separate landing rooftop B to screen right.

He makes ONE decisive athletic leap from rooftop A ACROSS THE VISIBLE GAP onto rooftop B, traveling at least a crouched body-width laterally. Both boots clearly leave A; knees tuck and arms counterbalance. A small whirl of loose petals at the takeoff point makes the distance visible. Keep his entire airborne silhouette, hood tip, sheathed hilt and both boots inside the frame, with clear air below both feet and the two separate roof edges visible. For a beat he outruns the camera; the camera catches up in a smooth rightward lateral follow. Rooftop A moves left out of the foreground while rooftop B enters beneath him; nearby eaves travel left faster than the distant castle. The jump must read as a real transfer between buildings, not a hop in place or several tiles along one continuous ridge. Keep the face and silhouette readable during brief natural motion blur.

He lands once on rooftop B by about 2.7 seconds: one foot grips, the knee absorbs his weight and the other leg settles into a balanced crouch. Let the landing settle before the close approach begins around 3 seconds. The camera then eases continuously into the supplied tight three-quarter head portrait, excluding the knee and planted hand. His head turns the last few degrees, eyes steady, understated and cool. Hold his eyes in sharp focus for the final second while his scarf settles, one pink petal drifts past the far shoulder and the defocused lantern flame pulses softly. Gradually defocus the actual castle lights, blossom forms, roof shadows and lantern toward subdued graphite #36383D; preserve their light positions and depth instead of replacing the scene with a flat backdrop. Dark graphite fabric retains its original weave, cool moonlit edge and restrained amber rim. Hilt, belt, gloves and chibi proportions stay consistent. No teleportation, clones, magical smoke, sword draw, costume changes, cuts, dissolves, lettering or other characters.

overall_soundscape: Sparse quiet night air with leaves stirring. Soft shoe friction on roof tile at takeoff, a tight airy cloth swish through the traveling leap, a single muted tile contact on landing, then quiet wind and fabric settling. No dialogue or music.
non_diegetic_music: None.
'''


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def guarded_canvas(content: Image.Image, native: tuple[int, int]) -> Image.Image:
    """Only resize existing pixels and extend the top/bottom edge into crop guards."""
    w, h = native
    safe_h = w * 9 // 16
    assert safe_h * 16 == w * 9
    safe = content.resize((w, safe_h), Image.Resampling.LANCZOS)
    top = (h - safe_h) // 2
    canvas = Image.new('RGB', native)
    canvas.paste(safe, (0, top))
    if top:
        canvas.paste(safe.crop((0, 0, w, 1)).resize((w, top)), (0, 0))
    bottom = h - top - safe_h
    if bottom:
        canvas.paste(safe.crop((0, safe_h - 1, w, safe_h)).resize((w, bottom)), (0, top + safe_h))
    return canvas


def validate_graph(graph: dict) -> dict:
    links = 0
    for node_id, node in graph.items():
        assert isinstance(node['class_type'], str)
        for key, val in node['inputs'].items():
            if isinstance(val, list):
                assert len(val) == 2 and val[0] in graph and isinstance(val[1], int), (node_id, key, val)
                links += 1
    return {'node_count': len(graph), 'links_checked': links, 'static_links_valid': True}


def main() -> None:
    old = json.loads(OLD.read_text(encoding='utf-8-sig'))
    sources = [OLD, SOURCE / 'opening.png', SOURCE / 'closing.png', SOURCE / 'identity.png']
    before = {str(p): sha(p) for p in sources}
    opening = Image.open(SOURCE / 'opening.png').convert('RGB')
    closing = Image.open(SOURCE / 'closing.png').convert('RGB')
    assert opening.size == closing.size == (1920, 1088)
    opening_content = opening.crop((0, 4, 1920, 1084))
    closing_crop = (440, 20, 1784, 776)  # 1344x756, exactly 16:9, existing pixels only.
    closing_content = closing.crop(closing_crop)
    identity = Image.open(SOURCE / 'identity.png').convert('RGB')

    (HERE / 'director.txt').write_text(DIRECTOR, encoding='utf-8')
    preserved = ['127', '128', '129', '123', '124', '141']
    comparisons = []
    for tag, native in [('640x384', (640, 384)), ('768x448', (768, 448))]:
        folder = HERE / tag
        folder.mkdir(parents=True, exist_ok=True)
        w, h = native
        safe_h = w * 9 // 16
        guard = (h - safe_h) // 2
        prefix = f'Kage_Clarity_20261128_{tag}_A'
        opening_native = guarded_canvas(opening_content, native)
        closing_native = guarded_canvas(closing_content, native)
        paths = {}
        for role, im in [('opening', opening_native), ('closing', closing_native), ('identity', identity)]:
            p = folder / f'{prefix}_{role}.png'
            im.save(p)
            paths[role] = p
        prompt = DIRECTOR + f'\nDelivery framing: the top and bottom {guard} pixels of the {w} by {h} generation canvas are crop guards. Keep the whole opening pose and the entire airborne body within the central {w} by {safe_h} safe image; do not zoom toward the face until after the landing. The final portrait is guided at source frame 119.\n'
        graph = copy.deepcopy(old)
        graph['131']['inputs'].update(width=w, height=h, length=124, prompt=prompt)
        for node_id, role in [('142', 'opening'), ('145', 'identity'), ('146', 'closing')]:
            graph[node_id]['inputs']['image'] = paths[role].name
        # Preserve original reference + frame 0/119 guides and sampler/model configuration.
        for node_id in ['122', '121', '120', '130', '92', '143', '144']:
            graph.pop(node_id)
        graph['201'] = {'class_type': 'LTXVSeparateAVLatent', 'inputs': {'av_latent': ['125', 0]}}
        graph['202'] = {'class_type': 'SaveLatent', 'inputs': {'samples': ['201', 0], 'filename_prefix': f'latents/{prefix}/video'}}
        graph['203'] = {'class_type': 'SaveLatent', 'inputs': {'samples': ['201', 1], 'filename_prefix': f'latents/{prefix}/audio'}}
        for node_id in preserved:
            assert graph[node_id] == old[node_id], node_id
        assert graph['149'] == old['149'] and graph['147'] == old['147']
        assert graph['147']['inputs']['frame_idx'] == 119
        assert graph['125'] == old['125'] and graph['126'] == old['126']
        assert graph['131']['inputs']['ref_image_size'] == 'match'
        assert 'vae' not in graph['131']['inputs']  # Same original text/vision reference pathway.
        assert w % 32 == h % 32 == 0 and 124 % 17 == 5
        checks = validate_graph(graph)
        write_json(folder / 'sample-and-save.api.json', graph)
        (folder / 'director.txt').write_text(prompt, encoding='utf-8')

        decode = {k: copy.deepcopy(old[k]) for k in ['119', '120', '121', '122', '130', '92', '143', '144']}
        decode['211'] = {'class_type': 'LoadLatent', 'inputs': {'latent': 'REPLACE_WITH_VERIFIED_VIDEO.latent'}}
        decode['212'] = {'class_type': 'LoadLatent', 'inputs': {'latent': 'REPLACE_WITH_VERIFIED_AUDIO.latent'}}
        decode['122']['inputs']['samples'] = ['211', 0]
        decode['121']['inputs']['samples'] = ['212', 0]
        decode['92']['inputs']['filename_prefix'] = f'video/{prefix}_OrdinaryVAE'
        decode['143']['inputs']['filename_prefix'] = f'{prefix}_OrdinaryVAE/frame'
        decode['144']['inputs']['filename_prefix'] = f'audio/{prefix}_OrdinaryVAE'
        validate_graph(decode)
        write_json(folder / 'decode-ordinary.TEMPLATE.api.json', decode)

        manifest = {
            'status': 'prepared_unsubmitted',
            'native': [w, h, 124, 24], 'delivery_before_superresolution': [w, safe_h, 120, 24],
            'delivery': [1920, 1080, 120, 24], 'crop_xywh': [0, guard, w, safe_h],
            'temporal_splices': 0, 'preserved_seed': 11270431, 'preserved_steps': 8,
            'memory_feasibility': 'untested; area comparison is not a memory guarantee',
            'pixel_area_vs_old_640x480': w * h / (640 * 480),
            'expected_latent_shapes': {'video': [1, 24, 37, h // 16, w // 16], 'audio': [1, 32, 2, 207]},
            'model_and_sampler_checks': checks,
            'source_graph_sha256': sha(OLD),
            'upload_map': {p.name: {'local_path': str(p), 'sha256': sha(p)} for p in paths.values()},
            'opening_original_crop_xyxy': [0, 4, 1920, 1084],
            'closing_original_crop_xyxy': list(closing_crop),
            'reference_transform': 'crop original pixels, Lanczos resize, edge-extension only in discarded top/bottom guard; no AI generation or sharpening',
            'no_live_actions': ['no service started', 'no prompt submitted', 'no model loaded or downloaded', 'no input-directory copy', 'no old reference overwritten'],
        }
        write_json(folder / 'preparation.json', manifest)

        sheet = Image.new('RGB', (1280, 790), '#22252a')
        draw = ImageDraw.Draw(sheet)
        for x, label, im in [(0, 'Opening / crop-safe image', opening_native), (640, 'Closing / tighter head portrait', closing_native)]:
            preview = im.crop((0, guard, w, guard + safe_h)).resize((640, 360), Image.Resampling.LANCZOS)
            sheet.paste(preview, (x, 35))
            draw.text((x + 10, 10), label, fill='white')
        for x, label, im in [(0, 'Native canvas + crop boundary', opening_native), (640, 'Native canvas + crop boundary', closing_native)]:
            preview = ImageOps.contain(im, (640, 350), Image.Resampling.LANCZOS)
            px, py = x + (640 - preview.width) // 2, 430
            sheet.paste(preview, (px, py))
            scaled_guard = guard * preview.height / h
            draw.rectangle((px, py + scaled_guard, px + preview.width - 1, py + preview.height - scaled_guard - 1), outline='#efbb58', width=2)
            draw.text((x + 10, 408), label, fill='white')
        sheet.save(folder / 'reference-review.jpg', quality=94)
        comparisons.append(manifest)

    assert before == {str(p): sha(p) for p in sources}
    write_json(HERE / 'validation.json', {
        'validation': 'static graph/config/source-preservation checks only; no inference or live API validation',
        'sources_unchanged': before,
        'candidate_count': len(comparisons),
        'all_32_step_dimensions': True, 'all_source_frames': 124, 'all_tail_guides': 119,
        'latent_storage': 'SeparateAVLatent -> SaveLatent(video) + SaveLatent(audio)',
        'official_source_files': {
            str(p): sha(p) for p in [ORIGINAL_COMFY / 'nodes.py', ORIGINAL_COMFY / 'comfy_extras/nodes_lt.py', ORIGINAL_COMFY / 'comfy_extras/nodes_minimax_h3.py', ORIGINAL_COMFY / 'comfy/nested_tensor.py']
        },
    })
    print(json.dumps({'prepared': [m['native'] for m in comparisons], 'sources_unchanged': True, 'submitted': False}, ensure_ascii=False))


if __name__ == '__main__':
    main()
