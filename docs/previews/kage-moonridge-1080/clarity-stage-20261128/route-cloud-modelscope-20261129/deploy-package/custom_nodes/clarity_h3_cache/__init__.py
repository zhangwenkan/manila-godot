"""Local isolated nodes for encode -> cached DiT sampling, with no model objects saved."""
from pathlib import Path
import hashlib
import json

import folder_paths
from comfy.nested_tensor import NestedTensor

from .cache_format import (checked_path, load_bundle, save_bundle, sha256, validate_h3,
                           validate_h3_metadata, validate_h3_source_graph)


class ClaritySaveH3Encoded:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {'conditioning': ('CONDITIONING',), 'latent': ('LATENT',),
                             'filename_prefix': ('STRING', {'default': 'h3cache/Kage_Clarity_B'})},
                'hidden': {'prompt': 'PROMPT'}}

    RETURN_TYPES = ()
    FUNCTION = 'save'
    OUTPUT_NODE = True
    CATEGORY = 'clarity/h3'

    def save(self, conditioning, latent, filename_prefix, prompt=None):
        root = Path(folder_paths.get_output_directory()).resolve()
        checked_path(root, filename_prefix + '.h3cache.json', '.h3cache.json')
        directory, name, counter, subfolder, _ = folder_paths.get_save_image_path(filename_prefix, str(root))
        manifest = Path(directory) / f'{name}_{counter:05}_.h3cache.json'
        if not manifest.resolve().is_relative_to(root):
            raise ValueError('Output cache escaped output root')
        value = {'conditioning': conditioning, 'latent': latent}
        summary = validate_h3(value, NestedTensor)
        validate_h3_source_graph(prompt, summary)
        graph_json = json.dumps(prompt, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
        result = save_bundle(manifest, value, NestedTensor,
                             {'h3': summary, 'source_prompt_sha256': hashlib.sha256(graph_json.encode('utf-8')).hexdigest(),
                              'source_prompt': prompt, 'model_objects_serialized': False})
        tensor = Path(result['tensor_file'])
        return {'ui': {'h3cache': [{'filename': manifest.name, 'subfolder': subfolder, 'type': 'output',
                                  'sha256': result['manifest_sha256'], 'tensor_filename': tensor.name,
                                  'tensor_sha256': result['tensor_sha256'], 'h3': summary}]}, 'result': ()}


class ClarityLoadH3Encoded:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {'cache_manifest': ('STRING', {'default': 'REPLACE_WITH_VERIFIED.h3cache.json'}),
                             'manifest_sha256': ('STRING', {'default': 'REPLACE_WITH_64_HEX_SHA256'})}}

    RETURN_TYPES = ('CONDITIONING', 'LATENT')
    RETURN_NAMES = ('conditioning', 'latent')
    FUNCTION = 'load'
    CATEGORY = 'clarity/h3'

    @classmethod
    def IS_CHANGED(cls, cache_manifest, manifest_sha256):
        path = checked_path(folder_paths.get_output_directory(), cache_manifest, '.h3cache.json')
        if path.stat().st_size > 16 * 1024 * 1024:
            raise ValueError('Oversized cache manifest')
        document = json.loads(path.read_text(encoding='utf-8'))
        tensor = checked_path(path.parent, document['tensor_file'], '.safetensors')
        # Include both files so a changed companion cannot reuse a prior node cache.
        return sha256(path) + ':' + sha256(tensor) + ':' + manifest_sha256

    @classmethod
    def VALIDATE_INPUTS(cls, cache_manifest, manifest_sha256):
        try:
            path = checked_path(folder_paths.get_output_directory(), cache_manifest, '.h3cache.json')
            if not path.is_file() or sha256(path) != manifest_sha256:
                return 'Missing cache manifest or SHA256 mismatch'
            return True
        except (ValueError, OSError) as exc:
            return str(exc)

    def load(self, cache_manifest, manifest_sha256):
        path = checked_path(folder_paths.get_output_directory(), cache_manifest, '.h3cache.json')
        value, document = load_bundle(path, NestedTensor, expected_sha=manifest_sha256)
        summary = validate_h3(value, NestedTensor)
        validate_h3_metadata(document.get('metadata'), summary)
        return value['conditioning'], value['latent']


NODE_CLASS_MAPPINGS = {'ClaritySaveH3Encoded': ClaritySaveH3Encoded, 'ClarityLoadH3Encoded': ClarityLoadH3Encoded}
NODE_DISPLAY_NAME_MAPPINGS = {'ClaritySaveH3Encoded': 'Save H3 Encoded Data (isolated)',
                            'ClarityLoadH3Encoded': 'Load H3 Encoded Data (isolated)'}
