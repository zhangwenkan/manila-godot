"""Data-only recursive safetensors/JSON cache. No ComfyUI runtime dependencies."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import re
import uuid

from safetensors import safe_open
import safetensors.torch
import torch

FORMAT = 'clarity-h3-encoded-v1'
MAX_DEPTH = 64
MAX_NODES = 100000
MAX_TENSORS = 10000
MAX_TENSOR_BYTES = 1024 * 1024 * 1024
MAX_JSON_BYTES = 16 * 1024 * 1024
DTYPES = {str(x): x for x in (torch.float16, torch.bfloat16, torch.float32, torch.float64,
                             torch.int8, torch.int16, torch.int32, torch.int64, torch.uint8, torch.bool)}
# Main F's full-duration native 720p canvas is explicit, not inferred from a
# former short-pose profile. The legacy 124-frame spatial contract stays valid.
MAIN_720P_124_VIDEO_SHAPE = (1, 24, 37, 46, 80)
MAIN_720P_124_AUDIO_SHAPE = (1, 32, 2, 207)
MAIN_720P_124_KEYFRAMES = (0, 119)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def checked_path(root, relative, suffix):
    require(isinstance(relative, str) and relative and ':' not in relative, 'Invalid relative cache path')
    p = Path(relative.replace('\\', '/'))
    require(not p.is_absolute() and '..' not in p.parts and str(p).endswith(suffix), 'Unsafe cache path or extension')
    root = Path(root).resolve()
    resolved = (root / p).resolve()
    require(resolved.is_relative_to(root), 'Cache path escaped its root')
    return resolved


class Encoder:
    def __init__(self, nested_type):
        self.nested_type = nested_type
        self.tensors = {}
        self.tensor_ids = {}
        self.active = set()
        self.nodes = 0
        self.bytes = 0

    def encode(self, value, depth=0):
        self.nodes += 1
        require(depth <= MAX_DEPTH and self.nodes <= MAX_NODES, 'Cache tree exceeds complexity limit')
        if value is None:
            return {'kind': 'none'}
        if type(value) in (bool, int, float, str):
            if type(value) is float:
                require(math.isfinite(value), 'Nonfinite Python float is not supported')
            return {'kind': type(value).__name__, 'value': value}
        if type(value) is torch.Tensor:
            require(not value.is_nested and value.layout == torch.strided, 'Only dense ordinary torch tensors are supported')
            require(str(value.dtype) in DTYPES, f'Unsupported tensor dtype: {value.dtype}')
            key = self.tensor_ids.get(id(value))
            if key is None:
                require(len(self.tensors) < MAX_TENSORS, 'Too many tensors')
                self.bytes += value.numel() * value.element_size()
                require(self.bytes <= MAX_TENSOR_BYTES, 'Encoded tensors exceed 1 GiB limit')
                cpu = value.detach().to(device='cpu', copy=True).contiguous()
                if cpu.is_floating_point():
                    require(bool(torch.isfinite(cpu).all()), 'Tensor contains NaN or Infinity')
                key = f't{len(self.tensors):06d}'
                self.tensor_ids[id(value)] = key
                self.tensors[key] = cpu
            return {'kind': 'tensor', 'key': key}
        kind = None
        if type(value) is self.nested_type:
            kind, values = 'nested_tensor', value.tensors
        elif type(value) is list:
            kind, values = 'list', value
        elif type(value) is tuple:
            kind, values = 'tuple', value
        elif type(value) is dict:
            kind, values = 'dict', value
        require(kind is not None, f'Unsupported cache object {type(value).__module__}.{type(value).__name__}; model/hooks/unknown objects are never serialized')
        ident = id(value)
        require(ident not in self.active, 'Cyclic containers are not supported')
        self.active.add(ident)
        try:
            if kind == 'dict':
                pairs = []
                for key, item in values.items():
                    require(type(key) in (str, int, bool, float) or key is None, 'Dict keys must be JSON scalar values')
                    pairs.append([self.encode(key, depth + 1), self.encode(item, depth + 1)])
                return {'kind': kind, 'items': pairs}
            return {'kind': kind, 'items': [self.encode(v, depth + 1) for v in values]}
        finally:
            self.active.remove(ident)


class Decoder:
    def __init__(self, tensors, nested_type):
        self.tensors = tensors
        self.nested_type = nested_type
        self.used = set()
        self.nodes = 0

    def decode(self, node, depth=0):
        self.nodes += 1
        require(depth <= MAX_DEPTH and self.nodes <= MAX_NODES, 'Cache tree exceeds complexity limit')
        require(type(node) is dict and type(node.get('kind')) is str, 'Malformed typed cache node')
        kind = node['kind']
        if kind == 'none':
            require(set(node) == {'kind'}, 'Malformed None cache node')
            return None
        scalar = {'bool': bool, 'int': int, 'float': float, 'str': str}
        if kind in scalar:
            require(set(node) == {'kind', 'value'} and type(node['value']) is scalar[kind], 'Scalar type mismatch')
            require(kind != 'float' or math.isfinite(node['value']), 'Nonfinite scalar')
            return node['value']
        if kind == 'tensor':
            require(set(node) == {'kind', 'key'} and node['key'] in self.tensors, 'Missing or malformed tensor reference')
            self.used.add(node['key'])
            return self.tensors[node['key']]
        require(kind in {'list', 'tuple', 'dict', 'nested_tensor'}, f'Unknown cache kind {kind}')
        require(set(node) == {'kind', 'items'} and type(node['items']) is list, 'Malformed container node')
        if kind == 'dict':
            out = {}
            for pair in node['items']:
                require(type(pair) is list and len(pair) == 2, 'Malformed dictionary pair')
                key = self.decode(pair[0], depth + 1)
                require(type(key) in (str, int, bool, float) or key is None, 'Unsupported dictionary key')
                require(key not in out, 'Duplicate dictionary key')
                out[key] = self.decode(pair[1], depth + 1)
            return out
        values = [self.decode(x, depth + 1) for x in node['items']]
        if kind == 'nested_tensor':
            require(values and all(type(x) is torch.Tensor for x in values), 'NestedTensor must contain ordinary tensors')
            return self.nested_type(values)
        return tuple(values) if kind == 'tuple' else values


def save_bundle(manifest_path, value, nested_type, metadata=None):
    manifest_path = Path(manifest_path).resolve()
    require(manifest_path.name.endswith('.h3cache.json'), 'Manifest must end .h3cache.json')
    tensor_path = manifest_path.with_name(manifest_path.name[:-len('.h3cache.json')] + '.safetensors')
    require(not manifest_path.exists() and not tensor_path.exists(), 'Cache target already exists; never overwrite')
    encoder = Encoder(nested_type)
    tree = encoder.encode(value)
    require(encoder.tensors, 'Refuse cache without tensors')
    # Metadata is data too; disallow accidental model/runtime objects here.
    metadata_json = json.dumps(metadata or {}, ensure_ascii=False, allow_nan=False)
    require(len(metadata_json.encode('utf-8')) < MAX_JSON_BYTES, 'Metadata too large')
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    temp = tensor_path.with_name(tensor_path.name + '.' + uuid.uuid4().hex + '.tmp')
    safetensors.torch.save_file(encoder.tensors, str(temp), metadata={'format': FORMAT})
    require(temp.stat().st_size <= MAX_TENSOR_BYTES + MAX_JSON_BYTES, 'Tensor file exceeds size limit')
    # Unique writer owns these paths; rename refuses an existing destination on Windows.
    require(not tensor_path.exists(), 'Tensor target appeared during save')
    temp.rename(tensor_path)
    document = {
        'format': FORMAT, 'tensor_file': tensor_path.name, 'tensor_bytes': tensor_path.stat().st_size,
        'tensor_sha256': sha256(tensor_path),
        'tensors': {k: {'shape': list(v.shape), 'dtype': str(v.dtype), 'bytes': v.numel() * v.element_size()} for k, v in encoder.tensors.items()},
        'tree': tree, 'metadata': json.loads(metadata_json),
    }
    body = json.dumps(document, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
    require(len(body.encode('utf-8')) <= MAX_JSON_BYTES, 'Cache manifest too large')
    with manifest_path.open('x', encoding='utf-8') as f:
        f.write(body)
    return {'manifest': str(manifest_path), 'manifest_sha256': sha256(manifest_path),
            'tensor_file': str(tensor_path), 'tensor_sha256': document['tensor_sha256'],
            'tensor_count': len(encoder.tensors), 'tensor_data_bytes': encoder.bytes}


def load_bundle(manifest_path, nested_type, expected_sha=None):
    manifest_path = Path(manifest_path).resolve()
    require(manifest_path.is_file() and 0 < manifest_path.stat().st_size <= MAX_JSON_BYTES, 'Missing/oversized cache manifest')
    actual_sha = sha256(manifest_path)
    if expected_sha is not None:
        require(bool(re.fullmatch(r'[0-9a-f]{64}', expected_sha)) and actual_sha == expected_sha, 'Cache manifest SHA256 mismatch')
    document = json.loads(manifest_path.read_text(encoding='utf-8'))
    require(document.get('format') == FORMAT, 'Unsupported cache format')
    name = document.get('tensor_file')
    require(type(name) is str and name == Path(name).name and not re.search(r'[/\\:]', name), 'Tensor filename must be local to manifest')
    tensor_path = checked_path(manifest_path.parent, name, '.safetensors')
    require(tensor_path.is_file() and tensor_path.stat().st_size == document.get('tensor_bytes') and tensor_path.stat().st_size <= MAX_TENSOR_BYTES + MAX_JSON_BYTES, 'Tensor file size mismatch')
    require(sha256(tensor_path) == document.get('tensor_sha256'), 'Tensor SHA256 mismatch')
    inventory = document.get('tensors')
    require(type(inventory) is dict and 0 < len(inventory) <= MAX_TENSORS, 'Invalid tensor inventory')
    tensors = {}
    total = 0
    with safe_open(str(tensor_path), framework='pt', device='cpu') as handle:
        require(set(handle.keys()) == set(inventory), 'Tensor inventory/key mismatch')
        for key, spec in inventory.items():
            require(type(key) is str and re.fullmatch(r't\d{6}', key), 'Invalid tensor key')
            require(type(spec) is dict and spec.get('dtype') in DTYPES, 'Invalid tensor metadata')
            require(list(handle.get_slice(key).get_shape()) == spec.get('shape'), 'Tensor shape mismatch')
            tensor = handle.get_tensor(key)
            require(str(tensor.dtype) == spec['dtype'] and tensor.numel() * tensor.element_size() == spec.get('bytes'), 'Tensor dtype/size mismatch')
            total += spec['bytes']
            require(total <= MAX_TENSOR_BYTES, 'Decoded cache exceeds data size limit')
            if tensor.is_floating_point():
                require(bool(torch.isfinite(tensor).all()), 'Cached tensor is nonfinite')
            tensors[key] = tensor
    decoder = Decoder(tensors, nested_type)
    result = decoder.decode(document['tree'])
    require(decoder.used == set(tensors), 'Unreferenced tensor payload')
    require(sha256(manifest_path) == actual_sha and sha256(tensor_path) == document['tensor_sha256'], 'Cache changed while reading')
    return result, document


def validate_h3(value, nested_type):
    require(type(value) is dict and set(value) == {'conditioning', 'latent'}, 'Expected conditioning/latent bundle')
    cond, latent = value['conditioning'], value['latent']
    require(type(cond) is list and cond, 'Empty/malformed conditioning')
    require(type(latent) is dict and type(latent.get('samples')) is nested_type, 'H3 latent must contain NestedTensor samples')
    streams = latent['samples'].tensors
    require(len(streams) == 2 and all(type(x) is torch.Tensor for x in streams), 'Expected video/audio tensor pair')
    video, audio = streams
    require(video.ndim == 5 and video.shape[0] == 1 and video.shape[1] == 24, 'Expected batch-one H3 video latent')
    require(video.shape[3] > 0 and video.shape[4] > 0 and video.shape[3] % 2 == 0 and video.shape[4] % 2 == 0,
            'H3 dimensions must be positive multiples of 32 pixels')
    if tuple(video.shape) == MAIN_720P_124_VIDEO_SHAPE:
        frame_count, keyframes, audio_shape = 124, list(MAIN_720P_124_KEYFRAMES), MAIN_720P_124_AUDIO_SHAPE
    elif video.shape[2] == 37:
        # Preserve the original five-second contract and its spatial constraint.
        frame_count, keyframes, audio_shape = 124, [0, 119], (1, 32, 2, 207)
    elif tuple(video.shape) == (1, 24, 17, 46, 80):
        # Reviewed pose C profile; spatial dimensions remain exact.
        frame_count, keyframes, audio_shape = 56, [0], (1, 32, 2, 93)
    elif tuple(video.shape) == (1, 24, 7, 46, 80):
        # Reviewed pose D profile only, not arbitrary short-duration support.
        frame_count, keyframes, audio_shape = 22, [0], (1, 32, 2, 37)
    else:
        # Reviewed reference-only still candidate E; native 5/24*40 rounds to 8.
        require(tuple(video.shape) == (1, 24, 2, 46, 80), 'Unsupported H3 video profile; expected 124 frames or reviewed 1280x736/56, 22, or 5 pose')
        frame_count, keyframes, audio_shape = 5, [], (1, 32, 2, 8)
    require(tuple(audio.shape) == audio_shape, 'Audio shape disagrees with the approved H3 video profile')
    for entry in cond:
        require(type(entry) in (list, tuple) and len(entry) == 2 and type(entry[0]) is torch.Tensor and type(entry[1]) is dict, 'Malformed conditioning entry')
        require(entry[0].ndim == 3 and entry[0].shape[-1] == 5120, 'Expected projected H3 conditioning width 5120')
        options = entry[1]
        require('minimax_token_tags' in options, 'Missing multimodal token tags')
        # ReferenceToVideo alone omits this key. Only profile E allows no guides.
        frames = options.get('minimax_keyframes', [] if frame_count == 5 else None)
        require(type(frames) is list and all(type(f) is dict for f in frames)
                and [f.get('resolved_frame_index') for f in frames] == keyframes,
                f'Expected reviewed H3 keyframes {keyframes}')
        for frame in frames:
            z = frame.get('latent')
            require(type(z) is torch.Tensor and z.ndim == 5 and tuple(z.shape[:3]) == (1, 24, 1) and tuple(z.shape[-2:]) == tuple(video.shape[-2:]), 'Guide latent shape mismatch')
    return {'width': video.shape[-1] * 16, 'height': video.shape[-2] * 16, 'frames': frame_count,
            'video_shape': list(video.shape), 'audio_shape': list(audio.shape), 'conditioning_entries': len(cond),
            'conditioning_shapes': [list(x[0].shape) for x in cond], 'keyframes': keyframes}


def validate_h3_source_graph(prompt, summary):
    """Bind the reviewed payload dimensions and guides to its actual encoding graph.

    Require an explicit aligned length. In particular, a graph declaring 52 must
    not be relabelled as 56 merely because the native H3 node silently rounds up.
    """
    require(type(prompt) is dict and prompt, 'Missing source encoding graph')
    require(type(summary) is dict and summary.get('frames') in (5, 22, 56, 124), 'Unsupported H3 source summary')
    width, height, count = (summary.get(key) for key in ('width', 'height', 'frames'))
    require(type(width) is int and type(height) is int and width > 0 and height > 0
            and width % 32 == 0 and height % 32 == 0, 'Invalid H3 source summary dimensions')
    video_t, audio_t, guide_indices = {5: (2, 8, []), 22: (7, 37, [0]),
                                     56: (17, 93, [0]), 124: (37, 207, [0, 119])}[count]
    require(count == 124 or (width, height) == (1280, 736), 'Unsupported H3 source summary spatial profile')
    require(summary.get('video_shape') == [1, 24, video_t, height // 16, width // 16]
            and summary.get('audio_shape') == [1, 32, 2, audio_t]
            and summary.get('keyframes') == guide_indices,
            'H3 source summary shapes/guides disagree with its declared canvas and frame count')

    def node(key, expected):
        require(type(key) is str and key in prompt, 'Missing source graph node')
        item = prompt[key]
        require(type(item) is dict and item.get('class_type') == expected and type(item.get('inputs')) is dict,
                f'Expected source node {expected}')
        return item['inputs']

    def link(value, output):
        require(type(value) is list and len(value) == 2 and type(value[0]) is str
                and type(value[1]) is int and value[1] == output, 'Unexpected source graph connection')
        return value[0]

    saves = [key for key, value in prompt.items()
             if type(value) is dict and value.get('class_type') == 'ClaritySaveH3Encoded']
    require(len(saves) == 1, 'Source graph must contain exactly one encoded-cache saver')
    save = node(saves[0], 'ClaritySaveH3Encoded')
    source_id = link(save.get('latent'), 1)
    source = node(source_id, 'MiniMaxH3ReferenceToVideo')
    expected = [summary['width'], summary['height'], summary['frames']]
    dimensions = [source.get(key) for key in ('width', 'height', 'length')]
    require(all(type(x) is int for x in dimensions) and dimensions == expected,
            'Source graph width/height/explicit aligned length disagrees with H3 payload')
    current = link(save.get('conditioning'), 0)
    visited, reverse_frames = set(), []
    while current != source_id:
        require(current not in visited and len(visited) < len(summary['keyframes']), 'Unexpected or cyclic guide chain')
        visited.add(current)
        guide = node(current, 'MiniMaxH3AddGuide')
        require(guide.get('latent') == [source_id, 1], 'Guide latent must come from the same H3 reference node')
        index = guide.get('frame_idx')
        require(type(index) is int, 'Guide index must be an explicit integer')
        reverse_frames.append(index)
        current = link(guide.get('positive'), 0)
    require(reverse_frames[::-1] == summary['keyframes'], 'Source guide chain disagrees with H3 payload keyframes')
    return {'reference_node': source_id, 'save_node': saves[0], 'frames': summary['frames'],
            'keyframes': summary['keyframes']}


def validate_h3_metadata(metadata, summary):
    """Check saved summary and canonical source-graph hash before cache reuse."""
    require(type(metadata) is dict and metadata.get('h3') == summary,
            'H3 manifest summary disagrees with tensor payload')
    require(metadata.get('model_objects_serialized') is False, 'Cache must declare data-only serialization')
    prompt = metadata.get('source_prompt')
    require(type(prompt) is dict, 'Cache lacks source encoding graph')
    serialized = json.dumps(prompt, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
    require(hashlib.sha256(serialized.encode('utf-8')).hexdigest() == metadata.get('source_prompt_sha256'),
            'Encoded source prompt SHA256 mismatch')
    return validate_h3_source_graph(prompt, summary)
