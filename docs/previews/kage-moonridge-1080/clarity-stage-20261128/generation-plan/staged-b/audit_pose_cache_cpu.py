"""CPU-only regression for reviewed 5/22/56-pose and 124-frame cache contracts.

Uses synthetic tensors, real serializer and real node wrappers with folder stubs.
Does not import Comfy execution/model management, start services or submit jobs.
"""
from __future__ import annotations

import copy
import argparse
from datetime import datetime
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import types

import torch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
PLUGIN = ROOT / '.godot/clarity-lab/runtime/custom_nodes/clarity_h3_cache'
COMFY = Path('E:/AI/minimax-h3-minimal/ComfyUI_windows_portable/ComfyUI')


def load_file(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def graph_sha(graph):
    return hashlib.sha256(json.dumps(graph, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':'), allow_nan=False).encode('utf-8')).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--pose22-graph', type=Path, help='Real reviewed 22-frame encoding graph; otherwise use labelled schema fixture')
    parser.add_argument('--pose5-graph', type=Path, help='Real reviewed 5-frame reference-only graph; otherwise use labelled schema fixture')
    parser.add_argument('--main124-graph', type=Path, help='Real reviewed 1280x736/124 encoding graph; otherwise use labelled schema fixture')
    args = parser.parse_args()
    torch.set_num_threads(1)
    nested_type = load_file('pose_audit_actual_nested', COMFY / 'comfy/nested_tensor.py').NestedTensor
    codec = load_file('pose_audit_codec', PLUGIN / 'cache_format.py')
    run = HERE / ('pose-cache-cpu-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    output = run / 'synthetic-output'
    output.mkdir(parents=True)
    checks = []

    def passed(name, **detail):
        checks.append({'case': name, 'passed': True, **detail})

    def reject(name, fn):
        try:
            fn()
        except (ValueError, TypeError) as exc:
            passed(name, rejected=str(exc))
        else:
            raise AssertionError('Unexpected acceptance: ' + name)

    def value_for(width, height, frames):
        latent_t, audio_t = {124: (37, 207), 56: (17, 93), 22: (7, 37), 5: (2, 8)}[frames]
        indices = [0, 119] if frames == 124 else ([] if frames == 5 else [0])
        z = torch.arange(24 * (height // 16) * (width // 16), dtype=torch.float32).reshape(1, 24, 1, height // 16, width // 16) / 2048
        condition = torch.arange(4 * 5120, dtype=torch.float32).reshape(1, 4, 5120) / 1024
        value = {
            'conditioning': [[condition, {'pooled_output': None, 'minimax_token_tags': torch.tensor([0, 0, 1, 1]),
                                         'minimax_keyframes': [{'resolved_frame_index': index, 'latent': z if i == 0 else z.to(torch.float16)}
                                                              for i, index in enumerate(indices)],
                                         'shared_tensor': z, 'test_tuple': ('exact', 3, None, True)}]],
            'latent': {'samples': nested_type((torch.zeros((1, 24, latent_t, height // 16, width // 16), dtype=torch.float32),
                                                torch.ones((1, 32, 2, audio_t), dtype=torch.bfloat16))),
                       'noise_mask': nested_type((torch.ones((1, 1, latent_t, 1, 1)), torch.ones((1, 1, 2, audio_t), dtype=torch.bool))),
                       'batch_index': [0]},
        }
        if frames == 5:
            # Match the actual native ReferenceToVideo output, which omits guides.
            value['conditioning'][0][1].pop('minimax_keyframes')
        return value

    def equal(a, b):
        assert type(a) is type(b), (type(a), type(b))
        if type(a) is torch.Tensor:
            assert a.dtype == b.dtype and a.shape == b.shape and b.device.type == 'cpu' and torch.equal(a, b)
        elif type(a) is nested_type:
            equal(a.tensors, b.tensors)
        elif type(a) is dict:
            assert list(a) == list(b)
            for key in a: equal(a[key], b[key])
        elif type(a) in (tuple, list):
            assert len(a) == len(b)
            for x, y in zip(a, b): equal(x, y)
        else:
            assert a == b

    baseline = json.loads((HERE / 'encode-save.api.json').read_text(encoding='utf-8-sig'))
    pose_source = HERE.parent / 'opening-pose-c/encode.api.json'
    pose_graph = json.loads(pose_source.read_text(encoding='utf-8-sig'))
    assert [pose_graph['131']['inputs'][key] for key in ('width', 'height', 'length')] == [1280, 736, 56]
    if args.pose22_graph:
        pose22_source = args.pose22_graph.resolve()
        pose22_graph = json.loads(pose22_source.read_text(encoding='utf-8-sig'))
        assert [pose22_graph['131']['inputs'][key] for key in ('width', 'height', 'length')] == [1280, 736, 22]
    else:
        pose22_source = None
        pose22_graph = copy.deepcopy(pose_graph)
        pose22_graph['131']['inputs']['length'] = 22
    if args.pose5_graph:
        pose5_source = args.pose5_graph.resolve()
        pose5_graph = json.loads(pose5_source.read_text(encoding='utf-8-sig'))
        assert [pose5_graph['131']['inputs'][key] for key in ('width', 'height', 'length')] == [1280, 736, 5]
    else:
        pose5_source = None
        pose5_graph = copy.deepcopy(pose_graph)
        pose5_graph['131']['inputs']['length'] = 5
        pose5_graph.pop('149')
        pose5_graph['301']['inputs']['conditioning'] = ['131', 0]
    if args.main124_graph:
        main124_source = args.main124_graph.resolve()
        main124_graph = json.loads(main124_source.read_text(encoding='utf-8-sig'))
        assert [main124_graph['131']['inputs'][key] for key in ('width', 'height', 'length')] == [1280, 736, 124]
    else:
        main124_source = None
        main124_graph = copy.deepcopy(baseline)
        main124_graph['131']['inputs'].update(width=1280, height=736, length=124)

    # Import wrappers under CPU folder and NestedTensor stubs, never Comfy runtime.
    folders = types.ModuleType('folder_paths')
    folders.get_output_directory = lambda: str(output)
    def savepath(prefix, root):
        parent = Path(root) / Path(prefix).parent
        parent.mkdir(parents=True, exist_ok=True)
        return str(parent), Path(prefix).name, 1, Path(prefix).parent.as_posix(), prefix
    folders.get_save_image_path = savepath
    comfy = types.ModuleType('comfy'); comfy.__path__ = []
    nested = types.ModuleType('comfy.nested_tensor'); nested.NestedTensor = nested_type
    sys.modules.update({'folder_paths': folders, 'comfy': comfy, 'comfy.nested_tensor': nested})
    spec = importlib.util.spec_from_file_location('pose_audit_plugin', PLUGIN / '__init__.py', submodule_search_locations=[str(PLUGIN)])
    plugin = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = plugin
    spec.loader.exec_module(plugin)

    bundles = {}
    for name, width, height, frames, graph in (
        ('legacy640', 640, 384, 124, baseline),
        ('legacy768', 768, 448, 124, copy.deepcopy(baseline)),
        ('pose1280', 1280, 736, 56, pose_graph),
        ('star1280', 1280, 736, 22, pose22_graph),
        ('still1280', 1280, 736, 5, pose5_graph),
        ('main1280', 1280, 736, 124, main124_graph),
    ):
        graph['131']['inputs'].update(width=width, height=height, length=frames)
        value = value_for(width, height, frames)
        summary = codec.validate_h3(value, nested_type)
        assert summary['frames'] == frames and summary['width'] == width and summary['height'] == height
        codec.validate_h3_source_graph(graph, summary)
        passed(name + '_summary_source_consistency', summary=summary)
        result = plugin.ClaritySaveH3Encoded().save(value['conditioning'], value['latent'], 'cache/' + name, prompt=graph)
        locator = result['ui']['h3cache'][0]
        relative = locator['subfolder'] + '/' + locator['filename']
        assert plugin.ClarityLoadH3Encoded.VALIDATE_INPUTS(relative, locator['sha256']) is True
        c, l = plugin.ClarityLoadH3Encoded().load(relative, locator['sha256'])
        equal(value, {'conditioning': c, 'latent': l})
        if frames != 5:
            assert c[0][1]['shared_tensor'] is c[0][1]['minimax_keyframes'][0]['latent']
        else:
            assert 'minimax_keyframes' not in c[0][1]
        passed(name + '_actual_wrapper_roundtrip_cpu_exact')
        path = output / relative
        restored, document = codec.load_bundle(path, nested_type, locator['sha256'])
        codec.validate_h3_metadata(document['metadata'], summary)
        equal(value, restored)
        passed(name + '_metadata_and_payload_roundtrip_exact')
        bundles[name] = (value, summary, graph, path, document)

    value, summary, graph, manifest, document = bundles['pose1280']
    for field, wrong in [('length', 52), ('length', 55), ('length', 124), ('width', 640), ('height', 768)]:
        changed = copy.deepcopy(graph)
        changed['131']['inputs'][field] = wrong
        reject('source_reject_' + field + '_' + str(wrong), lambda g=changed: codec.validate_h3_source_graph(g, summary))
    wrong = copy.deepcopy(graph); wrong['149']['inputs']['frame_idx'] = 1
    reject('source_reject_wrong_guide_index', lambda: codec.validate_h3_source_graph(wrong, summary))
    wrong_link = copy.deepcopy(graph); wrong_link['301']['inputs']['conditioning'] = ['131', 0]
    reject('source_reject_bypassed_guide', lambda: codec.validate_h3_source_graph(wrong_link, summary))
    cycle = copy.deepcopy(graph); cycle['149']['inputs']['positive'] = ['149', 0]
    reject('source_reject_guide_cycle', lambda: codec.validate_h3_source_graph(cycle, summary))
    guide_latent = copy.deepcopy(graph); guide_latent['149']['inputs']['latent'] = ['131', 0]
    reject('source_reject_wrong_latent_port', lambda: codec.validate_h3_source_graph(guide_latent, summary))
    missing = copy.deepcopy(graph); missing.pop('301')
    reject('source_reject_no_saver', lambda: codec.validate_h3_source_graph(missing, summary))
    double = copy.deepcopy(graph); double['999'] = copy.deepcopy(double['301'])
    reject('source_reject_ambiguous_saver', lambda: codec.validate_h3_source_graph(double, summary))
    reject('source_reject_missing_prompt', lambda: codec.validate_h3_source_graph(None, summary))
    reject('payload_reject_unreviewed_56_spatial_size', lambda: codec.validate_h3(value_for(1280, 768, 56), nested_type))
    wrong_audio = {'conditioning': value['conditioning'], 'latent': {'samples': nested_type((value['latent']['samples'].tensors[0], torch.zeros((1, 32, 2, 207))))}}
    reject('payload_reject_mixed_audio_profile', lambda: codec.validate_h3(wrong_audio, nested_type))
    wrong_t = {'conditioning': value['conditioning'], 'latent': {'samples': nested_type((torch.zeros((1, 24, 18, 46, 80)), value['latent']['samples'].tensors[1]))}}
    reject('payload_reject_unreviewed_temporal_length', lambda: codec.validate_h3(wrong_t, nested_type))
    wrong_guide = copy.deepcopy(value)
    wrong_guide['conditioning'][0][1]['minimax_keyframes'].append({'resolved_frame_index': 119, 'latent': value['conditioning'][0][1]['shared_tensor']})
    reject('payload_reject_pose_closing_guide', lambda: codec.validate_h3(wrong_guide, nested_type))
    invalid_guide = copy.deepcopy(value)
    invalid_guide['conditioning'][0][1]['minimax_keyframes'].append(None)
    reject('payload_reject_non_dict_guide', lambda: codec.validate_h3(invalid_guide, nested_type))
    legacy, legacy_summary, legacy_graph, _, _ = bundles['legacy640']
    missing_close = copy.deepcopy(legacy)
    missing_close['conditioning'][0][1]['minimax_keyframes'].pop()
    reject('legacy_reject_missing_closing_guide', lambda: codec.validate_h3(missing_close, nested_type))
    legacy_bad_length = copy.deepcopy(legacy_graph); legacy_bad_length['131']['inputs']['length'] = 120
    reject('legacy_reject_silently_rounded_120', lambda: codec.validate_h3_source_graph(legacy_bad_length, legacy_summary))

    def rejected_document(name, mutate):
        changed = copy.deepcopy(document)
        mutate(changed['metadata'])
        path = manifest.with_name('tampered_' + name + '.h3cache.json')
        write(path, changed)
        relative = path.relative_to(output).as_posix()
        reject('load_wrapper_reject_' + name, lambda: plugin.ClarityLoadH3Encoded().load(relative, sha(path)))

    rejected_document('wrong_summary', lambda m: m['h3'].update(frames=52))
    rejected_document('bad_source_sha', lambda m: m.update(source_prompt_sha256='0' * 64))
    def fake52(meta):
        meta['source_prompt']['131']['inputs']['length'] = 52
        meta['source_prompt_sha256'] = graph_sha(meta['source_prompt'])
    rejected_document('source52_with_recomputed_sha', fake52)
    rejected_document('missing_data_only_marker', lambda m: m.pop('model_objects_serialized'))
    reject('save_wrapper_reject_source52', lambda: plugin.ClaritySaveH3Encoded().save(
        value['conditioning'], value['latent'], 'cache/rejected52',
        prompt={**graph, '131': {**graph['131'], 'inputs': {**graph['131']['inputs'], 'length': 52}}}))
    assert not list(output.glob('cache/rejected52*'))
    passed('rejected_save_produced_no_bundle')
    reject('serializer_still_rejects_model_objects', lambda: codec.Encoder(nested_type).encode({'model': object()}))
    reject('serializer_still_rejects_nan', lambda: codec.Encoder(nested_type).encode(torch.tensor([float('nan')])))
    reject('serializer_still_rejects_path_escape', lambda: codec.checked_path(output, '../out.h3cache.json', '.h3cache.json'))
    reject('serializer_still_rejects_manifest_sha', lambda: codec.load_bundle(manifest, nested_type, '0' * 64))

    star, star_summary, star_graph, star_manifest, star_document = bundles['star1280']
    for field, wrong in [('length', 21), ('length', 5), ('length', 39), ('length', 56), ('width', 640), ('height', 768)]:
        changed = copy.deepcopy(star_graph)
        changed['131']['inputs'][field] = wrong
        reject('star_source_reject_' + field + '_' + str(wrong), lambda g=changed: codec.validate_h3_source_graph(g, star_summary))
    reject('star_payload_reject_unreviewed_size', lambda: codec.validate_h3(value_for(1280, 768, 22), nested_type))
    wrong_star_audio = {'conditioning': star['conditioning'], 'latent': {'samples': nested_type((star['latent']['samples'].tensors[0], torch.zeros((1, 32, 2, 93))))}}
    reject('star_payload_reject_56_audio', lambda: codec.validate_h3(wrong_star_audio, nested_type))
    wrong_star_guide = copy.deepcopy(star)
    wrong_star_guide['conditioning'][0][1]['minimax_keyframes'][0]['resolved_frame_index'] = 1
    reject('star_payload_reject_wrong_guide', lambda: codec.validate_h3(wrong_star_guide, nested_type))
    fake21 = copy.deepcopy(star_document)
    fake21['metadata']['source_prompt']['131']['inputs']['length'] = 21
    fake21['metadata']['source_prompt_sha256'] = graph_sha(fake21['metadata']['source_prompt'])
    fake21_path = star_manifest.with_name('tampered_star21.h3cache.json')
    write(fake21_path, fake21)
    reject('star_load_wrapper_reject_source21_with_recomputed_sha', lambda: plugin.ClarityLoadH3Encoded().load(fake21_path.relative_to(output).as_posix(), sha(fake21_path)))
    reject('star_save_wrapper_reject_source21', lambda: plugin.ClaritySaveH3Encoded().save(
        star['conditioning'], star['latent'], 'cache/rejected_star21',
        prompt={**star_graph, '131': {**star_graph['131'], 'inputs': {**star_graph['131']['inputs'], 'length': 21}}}))
    assert not list(output.glob('cache/rejected_star21*'))
    passed('star_rejected_save_produced_no_bundle')

    still, still_summary, still_graph, still_manifest, still_document = bundles['still1280']
    explicit_empty = copy.deepcopy(still)
    explicit_empty['conditioning'][0][1]['minimax_keyframes'] = []
    assert codec.validate_h3(explicit_empty, nested_type)['keyframes'] == []
    passed('still_accept_explicit_empty_guide_list')
    explicit_none = copy.deepcopy(still)
    explicit_none['conditioning'][0][1]['minimax_keyframes'] = None
    reject('still_reject_explicit_null_guides', lambda: codec.validate_h3(explicit_none, nested_type))
    guided_still = copy.deepcopy(still)
    guided_still['conditioning'][0][1]['minimax_keyframes'] = [{'resolved_frame_index': 0, 'latent': still['conditioning'][0][1]['shared_tensor']}]
    reject('still_reject_first_frame_guide', lambda: codec.validate_h3(guided_still, nested_type))
    for old_name in ('star1280', 'pose1280', 'legacy640'):
        no_guides = copy.deepcopy(bundles[old_name][0])
        no_guides['conditioning'][0][1].pop('minimax_keyframes')
        reject('old_profile_reject_no_guides_' + old_name, lambda v=no_guides: codec.validate_h3(v, nested_type))
    for field, wrong in [('length', 1), ('length', 4), ('length', 6), ('length', 22), ('width', 640), ('height', 768)]:
        changed = copy.deepcopy(still_graph)
        changed['131']['inputs'][field] = wrong
        reject('still_source_reject_' + field + '_' + str(wrong), lambda g=changed: codec.validate_h3_source_graph(g, still_summary))
    reject('still_payload_reject_unreviewed_size', lambda: codec.validate_h3(value_for(1280, 768, 5), nested_type))
    wrong_still_audio = {'conditioning': still['conditioning'], 'latent': {'samples': nested_type((still['latent']['samples'].tensors[0], torch.zeros((1, 32, 2, 37))))}}
    reject('still_payload_reject_22_audio', lambda: codec.validate_h3(wrong_still_audio, nested_type))
    guide_in_graph = copy.deepcopy(still_graph)
    guide_in_graph['149'] = copy.deepcopy(pose_graph['149'])
    guide_in_graph['301']['inputs']['conditioning'] = ['149', 0]
    reject('still_source_reject_guide_connection', lambda: codec.validate_h3_source_graph(guide_in_graph, still_summary))
    fake4 = copy.deepcopy(still_document)
    fake4['metadata']['source_prompt']['131']['inputs']['length'] = 4
    fake4['metadata']['source_prompt_sha256'] = graph_sha(fake4['metadata']['source_prompt'])
    fake4_path = still_manifest.with_name('tampered_still4.h3cache.json')
    write(fake4_path, fake4)
    reject('still_load_wrapper_reject_source4_with_recomputed_sha', lambda: plugin.ClarityLoadH3Encoded().load(fake4_path.relative_to(output).as_posix(), sha(fake4_path)))
    reject('still_save_wrapper_reject_source4', lambda: plugin.ClaritySaveH3Encoded().save(
        still['conditioning'], still['latent'], 'cache/rejected_still4',
        prompt={**still_graph, '131': {**still_graph['131'], 'inputs': {**still_graph['131']['inputs'], 'length': 4}}}))
    assert not list(output.glob('cache/rejected_still4*'))
    passed('still_rejected_save_produced_no_bundle')

    main_value, main_summary, main_graph, main_manifest, main_document = bundles['main1280']
    assert tuple(main_summary['video_shape']) == codec.MAIN_720P_124_VIDEO_SHAPE
    assert tuple(main_summary['audio_shape']) == codec.MAIN_720P_124_AUDIO_SHAPE
    assert tuple(main_summary['keyframes']) == codec.MAIN_720P_124_KEYFRAMES
    passed('main124_explicit_native720_profile')
    for field, wrong in [('length', 120), ('length', 119), ('length', 125), ('length', 56), ('width', 640), ('height', 720)]:
        changed = copy.deepcopy(main_graph)
        changed['131']['inputs'][field] = wrong
        reject('main_source_reject_' + field + '_' + str(wrong), lambda g=changed: codec.validate_h3_source_graph(g, main_summary))
    bad_main_audio = {'conditioning': main_value['conditioning'], 'latent': {'samples': nested_type((main_value['latent']['samples'].tensors[0], torch.zeros((1, 32, 2, 93))))}}
    reject('main_payload_reject_short_audio', lambda: codec.validate_h3(bad_main_audio, nested_type))
    cropped_main = {'conditioning': main_value['conditioning'], 'latent': {'samples': nested_type((torch.zeros((1, 24, 37, 45, 80)), main_value['latent']['samples'].tensors[1]))}}
    reject('main_payload_reject_cropped720_latent', lambda: codec.validate_h3(cropped_main, nested_type))
    for name, indices in [('missing_close', [0]), ('missing_open', [119]), ('swapped', [119, 0]), ('wrong_last', [0, 123])]:
        changed = copy.deepcopy(main_value)
        z = main_value['conditioning'][0][1]['shared_tensor']
        changed['conditioning'][0][1]['minimax_keyframes'] = [{'resolved_frame_index': index, 'latent': z} for index in indices]
        reject('main_payload_reject_' + name, lambda v=changed: codec.validate_h3(v, nested_type))
    old_guide_size = copy.deepcopy(main_value)
    old_guide_size['conditioning'][0][1]['minimax_keyframes'][1]['latent'] = torch.zeros((1, 24, 1, 24, 40))
    reject('main_payload_reject_old_small_guide', lambda: codec.validate_h3(old_guide_size, nested_type))
    for key, wrong in [('video_shape', [1, 24, 17, 46, 80]), ('audio_shape', [1, 32, 2, 93]), ('keyframes', [0])]:
        changed = copy.deepcopy(main_summary); changed[key] = wrong
        reject('main_source_reject_summary_' + key, lambda s=changed: codec.validate_h3_source_graph(main_graph, s))
    paired_bad_summary = copy.deepcopy(main_summary); paired_bad_summary['width'] = 640
    paired_bad_graph = copy.deepcopy(main_graph); paired_bad_graph['131']['inputs']['width'] = 640
    reject('main_source_reject_matching_wrong_width_but_native_payload_shape', lambda: codec.validate_h3_source_graph(paired_bad_graph, paired_bad_summary))
    guide_chain_bad = copy.deepcopy(main_graph)
    guide_chain_bad['301']['inputs']['conditioning'] = ['149', 0]
    reject('main_source_reject_bypassed_closing_guide', lambda: codec.validate_h3_source_graph(guide_chain_bad, main_summary))
    tampered120 = copy.deepcopy(main_document)
    tampered120['metadata']['source_prompt']['131']['inputs']['length'] = 120
    tampered120['metadata']['source_prompt_sha256'] = graph_sha(tampered120['metadata']['source_prompt'])
    tampered120_path = main_manifest.with_name('tampered_main120.h3cache.json')
    write(tampered120_path, tampered120)
    reject('main_load_wrapper_reject_source120_with_recomputed_sha', lambda: plugin.ClarityLoadH3Encoded().load(tampered120_path.relative_to(output).as_posix(), sha(tampered120_path)))
    reject('main_save_wrapper_reject_source120', lambda: plugin.ClaritySaveH3Encoded().save(
        main_value['conditioning'], main_value['latent'], 'cache/rejected_main120',
        prompt={**main_graph, '131': {**main_graph['131'], 'inputs': {**main_graph['131']['inputs'], 'length': 120}}}))
    assert not list(output.glob('cache/rejected_main120*'))
    passed('main_rejected_save_produced_no_bundle')

    report = {'status': 'cpu_regression_passed', 'synthetic_only': True, 'checks': checks,
              'check_count': len(checks), 'fixtures': str(output), 'actual_models_loaded': False,
              'service_started': False, 'gpu_calls': False, 'job_submitted': False,
              'profile56': {'width': 1280, 'height': 736, 'frames': 56, 'duration_seconds': 56 / 24,
                            'video': [1, 24, 17, 46, 80], 'audio': [1, 32, 2, 93], 'guide_frames': [0]},
              'profile22': {'width': 1280, 'height': 736, 'frames': 22, 'duration_seconds': 22 / 24,
                            'video': [1, 24, 7, 46, 80], 'audio': [1, 32, 2, 37], 'guide_frames': [0]},
              'profile5': {'width': 1280, 'height': 736, 'frames': 5, 'duration_seconds': 5 / 24,
                           'video': [1, 24, 2, 46, 80], 'audio': [1, 32, 2, 8], 'guide_frames': []},
              'profile_main124': {'width': 1280, 'height': 736, 'frames': 124, 'duration_seconds': 124 / 24,
                                  'video': [1, 24, 37, 46, 80], 'audio': [1, 32, 2, 207], 'guide_frames': [0, 119]},
              'legacy124': 'Prior positive 32-multiple spatial contract and [0,119] guides retained',
              'real_pose_graph_checked': str(pose_source),
              'pose22_graph_mode': 'real_source_graph' if pose22_source else 'synthetic_schema_fixture_from_pose56',
              'real_pose22_graph_checked': str(pose22_source) if pose22_source else None,
              'pose5_graph_mode': 'real_source_graph' if pose5_source else 'synthetic_schema_fixture_from_pose56',
              'real_pose5_graph_checked': str(pose5_source) if pose5_source else None,
              'main124_graph_mode': 'real_source_graph' if main124_source else 'synthetic_schema_fixture_from_legacy124',
              'real_main124_graph_checked': str(main124_source) if main124_source else None,
              'source_files': {str(p): sha(p) for p in (PLUGIN / 'cache_format.py', PLUGIN / '__init__.py', Path(__file__), pose_source, *([pose22_source] if pose22_source else []), *([pose5_source] if pose5_source else []), *([main124_source] if main124_source else []))}}
    write(run / 'report.json', report)
    print(json.dumps({'status': report['status'], 'checks': len(checks), 'report': str(run / 'report.json')}, ensure_ascii=False))


if __name__ == '__main__':
    main()
