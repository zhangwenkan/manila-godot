"""CPU-only graph/serialization boundary audit using AST-extracted installed methods.

Does not import ComfyUI, create a server, inspect a GPU, or load a model.
"""
from __future__ import annotations

import ast
import hashlib
import json
import math
import os
import shutil
from pathlib import Path
from types import SimpleNamespace

import safetensors.torch
import torch
from PIL import Image

HERE = Path(__file__).resolve().parent
COMFY = Path('E:/AI/minimax-h3-minimal/ComfyUI_windows_portable/ComfyUI')
AUDIT = HERE / 'compatibility-audit'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def exact_definition(path, name, namespace):
    tree = ast.parse(path.read_text(encoding='utf-8-sig'), str(path))
    target = next(n for n in tree.body if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and n.name == name)
    module = ast.fix_missing_locations(ast.Module(body=[target], type_ignores=[]))
    exec(compile(module, str(path), 'exec'), namespace)
    return namespace[name]


class NodeOutput:
    def __init__(self, *result):
        self.result = result


class AuditFolders:
    @staticmethod
    def get_output_directory():
        return str(AUDIT / 'output')

    @staticmethod
    def get_input_directory():
        return str(AUDIT / 'input')

    @staticmethod
    def get_save_image_path(prefix, output_dir):
        pref = Path(prefix)
        folder = Path(output_dir) / pref.parent
        folder.mkdir(parents=True, exist_ok=True)
        count = len(list(folder.glob(pref.name + '_*.latent'))) + 1
        return str(folder), pref.name, count, pref.parent.as_posix(), prefix

    @staticmethod
    def get_annotated_filepath(name):
        return str(AUDIT / 'input' / name)

    @staticmethod
    def exists_annotated_filepath(name):
        return (AUDIT / 'input' / name).is_file()


def main():
    AUDIT.mkdir(exist_ok=True)
    (AUDIT / 'input').mkdir(exist_ok=True)
    torch.set_num_threads(1)
    ns = {
        'torch': torch, 'safetensors': safetensors, 'os': os, 'json': json,
        'hashlib': hashlib, 'FileLocator': dict, 'folder_paths': AuditFolders,
        'args': SimpleNamespace(disable_metadata=False),
        'io': SimpleNamespace(ComfyNode=object, NodeOutput=NodeOutput, Schema=object),
    }
    save_fn = exact_definition(COMFY / 'comfy/utils.py', 'save_torch_file', ns)
    ns['comfy'] = SimpleNamespace(utils=SimpleNamespace(save_torch_file=save_fn))
    NestedTensor = exact_definition(COMFY / 'comfy/nested_tensor.py', 'NestedTensor', ns)
    Separate = exact_definition(COMFY / 'comfy_extras/nodes_lt.py', 'LTXVSeparateAVLatent', ns)
    SaveLatent = exact_definition(COMFY / 'nodes.py', 'SaveLatent', ns)
    LoadLatent = exact_definition(COMFY / 'nodes.py', 'LoadLatent', ns)
    checks = []
    for dtype in [torch.float32, torch.float16]:
        label = str(dtype).split('.')[-1]
        shapes = [[1, 24, 37, 24, 40], [1, 32, 2, 207]]
        tensors = [(torch.arange(math.prod(shape), device='cpu', dtype=torch.float32).remainder(2048) / 2048 - 0.5).reshape(shape).to(dtype) for shape in shapes]
        av = {'samples': NestedTensor(tensors)}
        if dtype == torch.float32:
            try:
                SaveLatent().save(av, 'unsupported_nested/direct')
            except AttributeError as exc:
                assert 'contiguous' in str(exc)
                checks.append({'direct_nested_save_rejected_as_expected': str(exc)})
            else:
                raise AssertionError('Installed SaveLatent unexpectedly supports this NestedTensor')
        separated = Separate.execute(av).result
        for idx, role in enumerate(['video', 'audio']):
            assert separated[idx]['samples'] is tensors[idx]
            result = SaveLatent().save(separated[idx], f'{label}/{role}', prompt={'audit_only': True})
            loc = result['ui']['latents'][0]
            saved = Path(AuditFolders.get_output_directory()) / loc['subfolder'] / loc['filename']
            input_name = f'audit_{label}_{role}.latent'
            staged = AUDIT / 'input' / input_name
            shutil.copyfile(saved, staged)
            assert digest(saved) == digest(staged)
            assert input_name in LoadLatent.INPUT_TYPES()['required']['latent'][0]
            assert LoadLatent.VALIDATE_INPUTS(input_name) is True
            restored = LoadLatent().load(input_name)[0]['samples']
            storage = safetensors.torch.load_file(str(saved), device='cpu')
            assert 'latent_format_version_0' in storage
            assert storage['latent_tensor'].dtype == dtype
            assert restored.dtype == torch.float32
            assert list(restored.shape) == shapes[idx]
            assert restored.device.type == 'cpu'
            assert torch.equal(restored, tensors[idx].float())
            checks.append({'role': role, 'stored_dtype': label, 'loaded_dtype': str(restored.dtype),
                           'shape': list(restored.shape), 'exact_values_after_fp32_load': True,
                           'max_absolute_error': float((restored - tensors[idx].float()).abs().max()),
                           'file': str(saved), 'bytes': saved.stat().st_size, 'sha256': digest(saved)})

    candidate_checks = []
    model_locations = {
        'minimax_h3_fl2va_turbo_Q4_K_M.gguf': 'models/unet',
        'qwen3vl_4b_int8_convrot.safetensors': 'models/text_encoders',
        'mmh3-4b-ClipProj-v3.1.safetensors': 'models/clip_projections',
        'minimax_h3_video_vae_int8_convrot.safetensors': 'models/vae',
        'minimax_h3_audio_vae_fp32.safetensors': 'models/vae',
    }
    models = {name: {'path': str(COMFY / folder / name), 'bytes': (COMFY / folder / name).stat().st_size} for name, folder in model_locations.items()}
    for tag in ['640x384', '768x448']:
        folder = HERE / tag
        graph = json.loads((folder / 'sample-and-save.api.json').read_text(encoding='utf-8'))
        dec = json.loads((folder / 'decode-ordinary.TEMPLATE.api.json').read_text(encoding='utf-8'))
        manifest = json.loads((folder / 'preparation.json').read_text(encoding='utf-8'))
        w, h, frames, fps = manifest['native']
        assert frames == 124 and fps == 24 and frames % 17 == 5
        assert w % 32 == h % 32 == 0
        assert sum((1, 4, 4, 4, 4)[k % 5] for k in range(37)) == 124
        assert graph['149']['inputs']['frame_idx'] == 0
        assert graph['147']['inputs']['frame_idx'] == 119 and 119 + 1 <= frames
        assert graph['201']['inputs']['av_latent'] == ['125', 0]
        assert graph['202']['inputs']['samples'] == ['201', 0]
        assert graph['203']['inputs']['samples'] == ['201', 1]
        assert dec['122']['class_type'] == 'VAEDecode' and dec['122']['inputs']['samples'] == ['211', 0]
        assert dec['121']['class_type'] == 'VAEDecodeAudio' and dec['121']['inputs']['samples'] == ['212', 0]
        images = []
        for node in ['142', '145', '146']:
            name = graph[node]['inputs']['image']
            asset = folder / name
            record = manifest['upload_map'][name]
            assert asset.is_file() and digest(asset) == record['sha256']
            with Image.open(asset) as im:
                assert im.mode == 'RGB'
                assert getattr(im, 'n_frames', 1) == 1
                if node != '145':
                    assert im.size == (w, h)
                images.append({'node': node, 'filename': name, 'size': list(im.size), 'mode': im.mode, 'sha256': digest(asset)})
        candidate_checks.append({'candidate': tag, 'schema_and_links_reviewed': True, 'image_files': images,
                                 'decode_template_has_intentional_placeholders': all('REPLACE_WITH_' in dec[n]['inputs']['latent'] for n in ['211', '212'])})
    evidence_paths = ['nodes.py', 'comfyui_version.py', 'comfy/nested_tensor.py', 'comfy/utils.py', 'comfy/samplers.py',
                      'comfy_extras/nodes_custom_sampler.py', 'comfy_extras/nodes_minimax_h3.py',
                      'comfy_extras/nodes_lt.py', 'comfy_extras/nodes_audio.py', 'comfy_extras/nodes_video.py']
    report = {
        'status': 'cpu_serialization_and_static_compatibility_passed',
        'scope': 'Exact AST-extracted installed SeparateAV/SaveLatent/LoadLatent methods with CPU tensors and isolated folder stubs; no Comfy runtime import, server, GPU API, model load, sampling or decode.',
        'installed_version': '0.44.0', 'checks': checks, 'candidates': candidate_checks,
        'model_files_exist': models,
        'source_hashes': {str(COMFY / p): digest(COMFY / p) for p in evidence_paths},
        'remaining_runtime_checks': ['Stage PNG inputs and verify API node registration', 'Full five-second sampling memory/stability', 'Real VAE video/audio decode', 'Latent history files both exist before stage two', 'Release generation models before decode', 'Replace decode placeholders with verified unique input-root filenames'],
    }
    (AUDIT / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': report['status'], 'roundtrips': 4, 'direct_nested_failure_confirmed': True, 'candidates': 2}, ensure_ascii=False))


if __name__ == '__main__':
    main()
