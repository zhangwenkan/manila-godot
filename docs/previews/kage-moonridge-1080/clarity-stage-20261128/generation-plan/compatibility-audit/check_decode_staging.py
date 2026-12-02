"""Exercise only CPU staging with clearly labelled synthetic latent files."""
from __future__ import annotations
import copy
from datetime import datetime
import importlib.util
import json
from pathlib import Path
import shutil
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
spec = importlib.util.spec_from_file_location('prepare_decode_cpu', ROOT / '.godot/clarity-lab/prepare_decode.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def main():
    case_root = HERE / ('staging-selftest-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    output_root = case_root / 'runtime/output'
    input_root = case_root / 'runtime/input'
    (output_root / 'synthetic').mkdir(parents=True)
    graph = module.read(HERE.parent / '640x384/sample-and-save.api.json')
    for role in ('video', 'audio'):
        source = HERE / f'input/audit_float32_{role}.latent'
        shutil.copyfile(source, output_root / 'synthetic' / f'{role}.latent')
    entry = {'prompt': [0, 'synthetic-cpu-staging-test', graph, {}, ['202', '203']],
             'status': {'status_str': 'success', 'completed': True, 'messages': [['execution_success', {'prompt_id': 'synthetic-cpu-staging-test'}]]},
             'outputs': {node: {'latents': [{'filename': role + '.latent', 'subfolder': 'synthetic', 'type': 'output'}]} for role, node in module.SAVE_NODES.items()}}
    results = []
    def args_for(name, value):
        path = case_root / (name + '-history.json')
        path.write_text(json.dumps(value), encoding='utf-8')
        return SimpleNamespace(history=str(path), prompt_id=None, output_root=str(output_root), input_root=str(input_root),
                               template=str(module.DEFAULT_TEMPLATE), out_dir=str(case_root / ('evidence-' + name)))
    def reject(name, value, text):
        try:
            module.prepare(args_for(name, value))
        except RuntimeError as exc:
            assert text in str(exc), (name, str(exc))
            results.append({'case': name, 'rejected': str(exc)})
        else:
            raise AssertionError('Unexpected acceptance: ' + name)
    wrapper = {'synthetic-cpu-staging-test': entry}
    first = module.prepare(args_for('wrapper-valid', wrapper))
    report = module.read(first['evidence'])
    assert all(x['copy_status'] == 'copied_and_hash_verified' for x in report['latents'].values())
    assert report['sampler_models_unload'].startswith('NOT checked')
    assert all(Path(x['source_path']).is_file() for x in report['latents'].values())
    results.append({'case': 'wrapper-valid', 'passed': True})
    second = module.prepare(args_for('single-valid-existing-identical', entry))
    assert all(x['copy_status'] == 'already_present_same_sha256' for x in module.read(second['evidence'])['latents'].values())
    results.append({'case': 'single-valid-existing-identical', 'passed': True})
    wrong = copy.deepcopy(entry); wrong['status']['status_str'] = 'error'
    reject('failed-history', wrong, 'status_str=success')
    wrong = copy.deepcopy(entry); wrong['status']['completed'] = False
    reject('incomplete-history', wrong, 'status_str=success')
    reject('ambiguous-wrapper', {'one': entry, 'two': entry}, 'exactly one record')
    wrong = copy.deepcopy(entry); wrong['outputs']['202']['latents'][0]['subfolder'] = '../escape'
    reject('path-traversal', wrong, 'Unsafe video subfolder')
    wrong = copy.deepcopy(entry); wrong['outputs']['202']['latents'][0]['filename'] = 'audio.latent'
    reject('wrong-shape', wrong, 'shape differs')
    wrong = copy.deepcopy(entry); wrong['prompt'][2]['147']['inputs']['frame_idx'] = 123
    reject('wrong-tail-guide', wrong, 'frame 119')
    import torch
    import safetensors.torch
    tensor = safetensors.torch.load_file(str(output_root / 'synthetic/video.latent'), device='cpu')
    tensor['latent_tensor'][0, 0, 0, 0, 0] = float('nan')
    safetensors.torch.save_file(tensor, str(output_root / 'synthetic/nonfinite.latent'))
    wrong = copy.deepcopy(entry); wrong['outputs']['202']['latents'][0]['filename'] = 'nonfinite.latent'
    reject('nonfinite', wrong, 'NaN or Infinity')
    tensor['latent_tensor'] = torch.zeros(module.EXPECTED['video'], dtype=torch.int32, device='cpu')
    safetensors.torch.save_file(tensor, str(output_root / 'synthetic/integer.latent'))
    wrong = copy.deepcopy(entry); wrong['outputs']['202']['latents'][0]['filename'] = 'integer.latent'
    reject('integer-dtype', wrong, 'Unsupported video dtype')
    collision = Path(report['latents']['video']['input_path'])
    collision.write_bytes(b'intentional synthetic collision fixture')
    reject('different-hash-name-collision', entry, 'Input collision')
    result = {'status': 'passed', 'cases': results, 'case_count': len(results),
              'scope': 'Synthetic CPU staging fixtures only, no real history/output staging, server, GPU, model or submission',
              'fixture_root': str(case_root)}
    (HERE / 'decode-staging-selftest.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': 'passed', 'case_count': len(results), 'synthetic_only': True}))


if __name__ == '__main__':
    main()
