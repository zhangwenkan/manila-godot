"""Build data-staged B graphs and CPU-test recursive serialization, never infer."""
from __future__ import annotations
import ast
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import types
from datetime import datetime

import torch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
COMFY = Path('E:/AI/minimax-h3-minimal/ComfyUI_windows_portable/ComfyUI')
PLUGIN = ROOT / '.godot/clarity-lab/runtime/custom_nodes/clarity_h3_cache'
SOURCE = ROOT / '.godot/clarity-lab/runtime/jobs/h3a-sample/request.json'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def write(p, value):
    p.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def load_file(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def equal_tree(a, b):
    assert type(a) is type(b), (type(a), type(b))
    if type(a) is torch.Tensor:
        assert a.dtype == b.dtype and a.shape == b.shape and b.device.type == 'cpu' and torch.equal(a.cpu(), b)
    elif isinstance(a, NestedTensor):
        equal_tree(a.tensors, b.tensors)
    elif isinstance(a, dict):
        assert list(a.keys()) == list(b.keys())
        for k in a:
            equal_tree(a[k], b[k])
    elif isinstance(a, (tuple, list)):
        assert len(a) == len(b)
        for x, y in zip(a, b):
            equal_tree(x, y)
    else:
        assert a == b


NestedTensor = load_file('clarity_audit_nested', COMFY / 'comfy/nested_tensor.py').NestedTensor


def main():
    torch.set_num_threads(1)
    raw = json.loads(SOURCE.read_text(encoding='utf-8-sig'))
    source = raw['prompt']
    save_graph = {k: copy.deepcopy(source[k]) for k in ('128', '119', '131', '141', '142', '145', '146', '149', '147')}
    save_graph['301'] = {'class_type': 'ClaritySaveH3Encoded', 'inputs': {
        'conditioning': ['147', 0], 'latent': ['131', 1], 'filename_prefix': 'h3cache/Kage_Clarity_20261128_640x384_B_encoded'}}
    sample = {k: copy.deepcopy(source[k]) for k in ('127', '129', '126', '123', '124', '125', '201', '202', '203')}
    sample['302'] = {'class_type': 'ClarityLoadH3Encoded', 'inputs': {
        'cache_manifest': 'REPLACE_WITH_HISTORY_301_OUTPUT.h3cache.json', 'manifest_sha256': 'REPLACE_WITH_64_HEX_SHA256'}}
    sample['126']['inputs']['conditioning'] = ['302', 0]
    sample['125']['inputs']['latent_image'] = ['302', 1]
    for node, role in [('202', 'video'), ('203', 'audio')]:
        sample[node]['inputs']['filename_prefix'] = f'latents/Kage_Clarity_20261128_640x384_B/{role}'
    assert source['131']['inputs']['prompt'] == save_graph['131']['inputs']['prompt']
    assert [save_graph['131']['inputs'][k] for k in ('width', 'height', 'length')] == [640, 384, 124]
    for k in ('127', '129', '123', '124', '201'):
        assert sample[k] == source[k]
    for graph in (save_graph, sample):
        for node in graph.values():
            for v in node['inputs'].values():
                if isinstance(v, list):
                    assert len(v) == 2 and v[0] in graph
    assert not any(x['class_type'] in {'UnetLoaderGGUFAdvanced', 'SamplerCustomAdvanced'} for x in save_graph.values())
    assert not any(x['class_type'] in {'CLIPLoader', 'VAELoader', 'ClipProjApply', 'LoadImage', 'MiniMaxH3ReferenceToVideo', 'MiniMaxH3AddGuide'} for x in sample.values())
    write(HERE / 'encode-save.api.json', save_graph)
    write(HERE / 'sample-cached.TEMPLATE.api.json', sample)
    (HERE / 'director.txt').write_text(source['131']['inputs']['prompt'], encoding='utf-8')

    codec = load_file('clarity_cache_format_cpu', PLUGIN / 'cache_format.py')
    case_dir = HERE / ('cpu-fixtures-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    case_dir.mkdir()
    cond_tensor = torch.arange(8 * 5120, dtype=torch.float32).reshape(1, 8, 5120) / 2048
    z0 = torch.zeros((1, 24, 1, 24, 40), dtype=torch.float32)
    z1 = torch.ones((1, 24, 1, 24, 40), dtype=torch.float16)
    mask_video = torch.ones((1, 1, 37, 1, 1), dtype=torch.float32)
    mask_audio = torch.ones((1, 1, 2, 207), dtype=torch.bool)
    value = {
        'conditioning': [[cond_tensor, {'pooled_output': None, 'minimax_token_tags': torch.tensor([0, 0, 1, 1, 1, 1, 1, 1]),
                                      'minimax_keyframes': [{'resolved_frame_index': 0, 'latent': z0}, {'resolved_frame_index': 119, 'latent': z1}],
                                      'test_tuple': ('preserved', 3, True, None, 0.25), 'test_shared_tensor': z0}]],
        'latent': {'samples': NestedTensor((torch.zeros((1, 24, 37, 24, 40), dtype=torch.float32),
                                           torch.zeros((1, 32, 2, 207), dtype=torch.bfloat16))),
                   'noise_mask': NestedTensor((mask_video, mask_audio)), 'batch_index': [0], 'test_tuple': (1, 2)},
    }
    summary = codec.validate_h3(value, NestedTensor)
    cache = codec.save_bundle(case_dir / 'synthetic.h3cache.json', value, NestedTensor, {'h3': summary, 'synthetic_only': True})
    restored, doc = codec.load_bundle(cache['manifest'], NestedTensor, cache['manifest_sha256'])
    equal_tree(value, restored)
    assert restored['conditioning'][0][1]['test_shared_tensor'] is restored['conditioning'][0][1]['minimax_keyframes'][0]['latent']
    checks = [{'case': 'recursive_roundtrip_exact', 'passed': True}, {'case': 'same_tensor_alias_preserved', 'passed': True},
              {'case': 'noise_mask_nested_dtype_preserved', 'passed': True}, {'case': 'staged_graphs_separate_models', 'passed': True}]
    def reject(name, fn):
        try:
            fn()
        except (ValueError, TypeError) as exc:
            checks.append({'case': name, 'rejected': str(exc)})
        else:
            raise AssertionError('Unexpected acceptance: ' + name)
    reject('unknown_model_object', lambda: codec.Encoder(NestedTensor).encode({'model': object()}))
    reject('model_parameter_subclass', lambda: codec.Encoder(NestedTensor).encode(torch.nn.Parameter(torch.ones(1))))
    cyclic = []; cyclic.append(cyclic)
    reject('cyclic_container', lambda: codec.Encoder(NestedTensor).encode(cyclic))
    reject('nonfinite_tensor', lambda: codec.Encoder(NestedTensor).encode(torch.tensor([float('nan')])) )
    reject('wrong_manifest_sha', lambda: codec.load_bundle(cache['manifest'], NestedTensor, '0' * 64))
    reject('path_traversal', lambda: codec.checked_path(case_dir, '../outside.h3cache.json', '.h3cache.json'))
    reject('overwrite', lambda: codec.save_bundle(Path(cache['manifest']), value, NestedTensor))
    # Prove the installed official saver cannot represent this H3 keyframe list.
    official = ast.parse((COMFY / 'comfy_extras/nodes_cond.py').read_text(encoding='utf-8'))
    klass = next(n for n in official.body if isinstance(n, ast.ClassDef) and n.name == 'SaveConditioning')
    class FakeOutput:
        def __init__(self, *args): self.args = args
    ns = {'torch': torch, 'io': types.SimpleNamespace(ComfyNode=object, Schema=object, NodeOutput=FakeOutput)}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[klass], type_ignores=[])), 'installed_SaveConditioning', 'exec'), ns)
    reject('official_saver_rejects_keyframes', lambda: ns['SaveConditioning'].execute(value['conditioning'], 'never_written'))
    # Run plugin wrapper on CPU with a stub folder API and actual NestedTensor class.
    out_root = case_dir / 'node-output'
    out_root.mkdir()
    folders = types.ModuleType('folder_paths')
    folders.get_output_directory = lambda: str(out_root)
    def savepath(prefix, root):
        parent, name = str(Path(root) / Path(prefix).parent), Path(prefix).name
        Path(parent).mkdir(parents=True, exist_ok=True)
        return parent, name, 1, Path(prefix).parent.as_posix(), prefix
    folders.get_save_image_path = savepath
    comfy = types.ModuleType('comfy'); comfy.__path__ = []
    nested_mod = types.ModuleType('comfy.nested_tensor'); nested_mod.NestedTensor = NestedTensor
    sys.modules['folder_paths'] = folders; sys.modules['comfy'] = comfy; sys.modules['comfy.nested_tensor'] = nested_mod
    spec = importlib.util.spec_from_file_location('clarity_h3_cache_test', PLUGIN / '__init__.py', submodule_search_locations=[str(PLUGIN)])
    plugin = importlib.util.module_from_spec(spec); sys.modules[spec.name] = plugin; spec.loader.exec_module(plugin)
    result = plugin.ClaritySaveH3Encoded().save(value['conditioning'], value['latent'], 'cache/Synthetic', prompt=save_graph)
    locator = result['ui']['h3cache'][0]
    name = locator['subfolder'] + '/' + locator['filename']
    assert plugin.ClarityLoadH3Encoded.VALIDATE_INPUTS(name, locator['sha256']) is True
    c, l = plugin.ClarityLoadH3Encoded().load(name, locator['sha256'])
    equal_tree(value, {'conditioning': c, 'latent': l})
    checks.append({'case': 'actual_node_wrappers_cpu_roundtrip', 'passed': True})
    decoder_staging = load_file('clarity_prepare_decode_cpu', ROOT / '.godot/clarity-lab/prepare_decode.py')
    synthetic_cached = copy.deepcopy(sample)
    synthetic_cached['302']['inputs'] = {'cache_manifest': name, 'manifest_sha256': locator['sha256']}
    evidence = decoder_staging.validate_sample_graph(synthetic_cached, out_root)
    assert evidence['manifest_sha256'] == locator['sha256']
    checks.append({'case': 'downstream_decode_tool_accepts_verified_staged_b_graph', 'passed': True})
    report = {'status': 'prepared_unsubmitted_cpu_checks_passed', 'source_request': str(SOURCE), 'source_request_sha256': sha(SOURCE),
              'previous_stage_state': 'h3a-sample interrupted by low-RAM guard, no actual OOM/crash/output claimed',
              'prompt_identical': True, 'source_size_seed_steps_identical': True, 'encoding_nodes': list(save_graph), 'cached_sampling_nodes': list(sample),
              'encoding_has_no_dit': True, 'sampling_has_no_clip_vae': True,
              'checks': checks, 'synthetic_fixture_path': str(case_dir),
              'source_files': {str(p): sha(p) for p in (PLUGIN / '__init__.py', PLUGIN / 'cache_format.py', COMFY / 'comfy_extras/nodes_cond.py', COMFY / 'comfy_extras/nodes_minimax_h3.py')},
              'pending': ['User pre-start memory report/decision', 'Parent restart/register validation', 'Real encode-save execution', 'Verify cache history/payload and unload or restart encoding service', 'Fill sample-cache template', 'Actual sample submission/stability', 'Native decode/visual quality'],
              'no_gpu_service_or_submission': True}
    write(HERE / 'cpu-audit.json', report)
    print(json.dumps({'status': report['status'], 'cpu_checks': len(checks), 'prompt_identical': True, 'submitted': False}))


if __name__ == '__main__':
    main()
