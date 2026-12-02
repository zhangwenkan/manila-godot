#!/usr/bin/env python3
"""Explicit, recoverable execution of the reviewed Kage F encoded cache.

No installation, downloads, service startup or inference on import. Run --help.
prepare/check are local CPU checks. sample/decode each submit exactly one job.
status/monitor only query the saved UUID; failed or uncertain jobs are not retried.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
from fractions import Fraction
from functools import lru_cache
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
import uuid


DEFAULT_ROOT = Path('/mnt/workspace/kage-h3-cloud')
CACHE_NAME = 'Kage_MainF_20261128_1280x736_F124_encoded_00001_'
CACHE_SHA = '3f8e9e609921248d64931cc4d8fa53864a1c22833a545311746f48e11e067e25'
TENSOR_SHA = '28044de60f759b5d695244cffb349df8392d3bdc3d786a27c76baf1aa2cf8255'
SOURCE_SHA = '78a300490beac860e337bc07c6d3c2fe0db18d2e59ac46bfd0c8d30c12aaa80d'
NODE_HASHES = {'__init__.py': 'f3e7f34a19a3c471cb5ff527c668cb6c8f150f7f4c3e17c3e82bf713a6ddb48f',
               'cache_format.py': '9a303efa22c5f0ccb31570b177f54d065f14a0609106262422d8079a939b4b70'}
MODELS = {
    'unet/minimax_h3_fl2va_turbo_Q4_K_M.gguf': (11388228544, 'bda3ab221a917b5b6e7ec82011438cf6ed2d1e7ea579cf4f69297c7e3eaa2ba2'),
    'vae/minimax_h3_video_vae_int8_convrot.safetensors': (2811065184, '52a2c8c73583c86e4f41cdcce3a6ad0ea562987bc0bf3d60a0cef5f5c8e60c0e'),
    'vae/minimax_h3_audio_vae_fp32.safetensors': (605254808, '8e505d95dd1561d47abd43d4238fd40d9bb1ae9e147ed0a4cba778d76ae4db48'),
}
SHAPES = {'video': [1, 24, 37, 46, 80], 'audio': [1, 32, 2, 207]}
TERMINAL = {'success', 'error', 'interrupted', 'rejected'}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def digest(path):
    result = hashlib.sha256()
    with Path(path).open('rb') as handle:
        for data in iter(lambda: handle.read(4 * 1024 * 1024), b''):
            result.update(data)
    return result.hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False)


def object_sha(value):
    return hashlib.sha256(canonical(value).encode('utf-8')).hexdigest()


def write_new(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write('\n')
        handle.flush()
        os.fsync(handle.fileno())


def update(path, value):
    path = Path(path)
    temporary = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
    write_new(temporary, value)
    os.replace(temporary, path)


def emit(value):
    print(json.dumps(value, ensure_ascii=False, allow_nan=False), flush=True)


def record(path):
    path = Path(path).resolve()
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': digest(path)}


def verify_record(item):
    path = Path(item['path'])
    require(path.is_file() and path.stat().st_size == item['bytes'] and digest(path) == item['sha256'],
            'Recorded source/output changed: ' + str(path))
    return path


def safe_relative(root, relative):
    require(isinstance(relative, str) and relative and '\\' not in relative and ':' not in relative,
            'Unsafe relative path')
    item = Path(relative)
    require(not item.is_absolute() and '..' not in item.parts, 'Path traversal rejected')
    root = Path(root).resolve()
    target = (root / item).resolve()
    require(target.is_relative_to(root), 'Path escapes its root')
    return target


def copy_once(source, target):
    source, target = Path(source), Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        require(target.is_file() and digest(target) == digest(source), 'Existing destination differs: ' + str(target))
    else:
        with source.open('rb') as src, target.open('xb') as dst:
            shutil.copyfileobj(src, dst)
        require(digest(target) == digest(source), 'Copy verification failed')
    return record(target)


@contextmanager
def mutation_lock(work):
    work.mkdir(parents=True, exist_ok=True)
    path = work / '.controller.lock'
    token = uuid.uuid4().hex
    try:
        write_new(path, {'pid': os.getpid(), 'token': token, 'created': now()})
    except FileExistsError:
        raise RuntimeError('Controller lock exists. Inspect its PID and saved jobs; it is never deleted automatically.')
    try:
        yield
    finally:
        if path.exists() and read(path).get('token') == token:
            path.unlink()


@lru_cache(maxsize=1)
def preflight_module():
    spec = importlib.util.spec_from_file_location('cloud_resource_preflight', Path(__file__).with_name('preflight.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def resource_snapshot(work):
    import psutil
    host_available = psutil.virtual_memory().available
    available = host_available
    # Use the same /proc/self membership and ancestor-limit resolution as setup.
    cgroup = preflight_module().cgroup_memory()
    headroom = cgroup['effective_headroom_bytes']
    estimated = cgroup.get('effective_available_bytes', headroom)
    if estimated is not None:
        available = min(available, estimated)
    location = Path(work)
    while not location.exists():
        location = location.parent
    return {'observed_at': now(), 'available_ram_gib': available / 2**30,
            'raw_available_ram_gib': min(host_available, headroom) / 2**30 if headroom is not None else host_available / 2**30,
            'host_available_ram_gib': host_available / 2**30,
            'ram_availability_is_estimate': True,
            'disk_free_gib': shutil.disk_usage(location).free / 2**30,
            'disk_quota_verified': False, 'cgroup': cgroup}


def resource_gate(work, ram=4, disk=3):
    observed = resource_snapshot(work)
    require(observed['available_ram_gib'] >= ram, 'Insufficient available RAM for this explicit stage')
    require(observed['disk_free_gib'] >= disk, 'Insufficient work-volume free space; personal NAS quota still requires separate confirmation')
    return observed


class CpuNested:
    def __init__(self, tensors):
        self.tensors = tensors


def cache_module(package):
    directory = package / 'custom_nodes/clarity_h3_cache'
    for name, expected in NODE_HASHES.items():
        require(digest(directory / name) == expected, 'Cache node source differs: ' + name)
    spec = importlib.util.spec_from_file_location('cloud_h3_cache_data', directory / 'cache_format.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def inspect_cache(package, path):
    require(digest(path) == CACHE_SHA, 'Not the approved F cache manifest')
    document = read(path)
    tensor = safe_relative(path.parent, document['tensor_file'])
    require(tensor.name == CACHE_NAME + '.safetensors' and tensor.stat().st_size == 59027984
            and digest(tensor) == TENSOR_SHA, 'F tensor cache differs')
    fmt = cache_module(package)
    value, document = fmt.load_bundle(path, CpuNested, expected_sha=CACHE_SHA)
    summary = fmt.validate_h3(value, CpuNested)
    fmt.validate_h3_metadata(document['metadata'], summary)
    require([summary.get(k) for k in ('width', 'height', 'frames')] == [1280, 736, 124]
            and summary['keyframes'] == [0, 119], 'F canvas/guides differ')
    require(summary['video_shape'] == SHAPES['video'] and summary['audio_shape'] == SHAPES['audio'], 'F latent shapes differ')
    require(document['metadata']['source_prompt_sha256'] == SOURCE_SHA, 'F encoded director prompt differs')
    return {'manifest': record(path), 'tensor': record(tensor), 'summary': summary,
            'source_prompt_sha256': SOURCE_SHA, 'cache_is_encoded_conditioning_not_sample_checkpoint': True}


def node(kind, **inputs):
    return {'class_type': kind, 'inputs': inputs}


def sample_graph(run_id, mode):
    require(mode in ('windowed', 'full'), 'Unknown sampling mode')
    model = ['303', 0] if mode == 'windowed' else ['127', 0]
    graph = {
        '127': node('UnetLoaderGGUFAdvanced', unet_name='minimax_h3_fl2va_turbo_Q4_K_M.gguf', dequant_dtype='default', patch_dtype='default', patch_on_device=False),
        '129': node('RandomNoise', noise_seed=11270431),
        '126': node('BasicGuider', model=model, conditioning=['302', 0]),
        '123': node('KSamplerSelect', sampler_name='res_multistep'),
        '124': node('BasicScheduler', scheduler='simple', steps=8, denoise=1, model=model),
        '125': node('SamplerCustomAdvanced', noise=['129', 0], guider=['126', 0], sampler=['123', 0], sigmas=['124', 0], latent_image=['302', 1]),
        '201': node('LTXVSeparateAVLatent', av_latent=['125', 0]),
        '202': node('SaveLatent', samples=['201', 0], filename_prefix=f'kage-cloud/{run_id}/sample/video'),
        '203': node('SaveLatent', samples=['201', 1], filename_prefix=f'kage-cloud/{run_id}/sample/audio'),
        '302': node('ClarityLoadH3Encoded', cache_manifest='h3cache/' + CACHE_NAME + '.h3cache.json', manifest_sha256=CACHE_SHA),
    }
    if mode == 'windowed':
        graph['303'] = node('MiniMaxH3ContextWindows', model=['127', 0], context_length=56, context_overlap=22,
                            fuse_method='pyramid', freenoise=False, split_conds_to_windows=False)
    return graph


def decode_graph(run_id, video_name, audio_name):
    return {
        '119': node('VAELoader', vae_name='minimax_h3_video_vae_int8_convrot.safetensors'),
        '120': node('VAELoader', vae_name='minimax_h3_audio_vae_fp32.safetensors'),
        '211': node('LoadLatent', latent=video_name), '212': node('LoadLatent', latent=audio_name),
        '121': node('VAEDecodeAudio', samples=['212', 0], vae=['120', 0]),
        '122': node('VAEDecode', samples=['211', 0], vae=['119', 0]),
        '130': node('CreateVideo', fps=24, bit_depth=8, images=['122', 0], audio=['121', 0]),
        '92': node('SaveVideo', filename_prefix=f'kage-cloud/{run_id}/decode/source', format='mp4', **{'format.codec': 'h264'}, video=['130', 0]),
        '143': node('SaveImage', filename_prefix=f'kage-cloud/{run_id}/decode/frames/frame', images=['122', 0]),
        '144': node('SaveAudio', filename_prefix=f'kage-cloud/{run_id}/decode/generated', audio=['121', 0]),
    }


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise RuntimeError('Local API redirect refused')


class LocalAPI:
    def __init__(self, port):
        require(1024 <= port <= 65535, 'Invalid local API port')
        self.port = port
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def call(self, route, data=None):
        require(re.fullmatch(r'/(queue|prompt|system_stats|object_info|free|interrupt|history/[0-9a-f-]{36})', route), 'Unexpected API route')
        encoded = None if data is None else json.dumps(data).encode('utf-8')
        request = Request(f'http://127.0.0.1:{self.port}' + route, data=encoded,
                          headers={'Content-Type': 'application/json'}, method='GET' if encoded is None else 'POST')
        with self.opener.open(request, timeout=40) as response:
            payload = response.read(16 * 1024 * 1024 + 1)
            require(len(payload) <= 16 * 1024 * 1024, 'API response too large')
            return json.loads(payload) if payload else {}


def flag_value(command, name, default=None):
    for index, arg in enumerate(command):
        if arg == name:
            require(index + 1 < len(command), 'Malformed service argument: ' + name)
            return command[index + 1]
        if arg.startswith(name + '='):
            return arg.split('=', 1)[1]
    return default


def service_identity(comfy, work, port):
    import psutil
    candidates = []
    main = (comfy / 'main.py').resolve()
    for process in psutil.process_iter(['pid', 'cmdline', 'create_time']):
        try:
            command = process.info['cmdline'] or []
            if not any(Path(value).resolve() == main for value in command if value.endswith('main.py')):
                continue
            if flag_value(command, '--port', '8188') != str(port):
                continue
            require(flag_value(command, '--listen', '127.0.0.1') == '127.0.0.1', 'Service must listen only on 127.0.0.1')
            for flag, expected in [('--input-directory', work / 'input'), ('--output-directory', work / 'output')]:
                value = flag_value(command, flag)
                require(value is not None and Path(value).resolve() == expected.resolve(), 'Service path mismatch: ' + flag)
            model_path = Path(flag_value(command, '--models-directory', str(comfy / 'models'))).resolve()
            require(model_path == (comfy / 'models').resolve(), 'Unexpected service model directory')
            base = flag_value(command, '--base-directory')
            require(base is None or Path(base).resolve() == comfy.resolve(), 'Unexpected service base directory changes custom-node lookup')
            candidates.append({'pid': process.pid, 'created': process.info['create_time'], 'command': command})
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    require(len(candidates) == 1, 'Expected one identifiable local ComfyUI service for these directories/port')
    return candidates[0]


def graph_live_check(graph, info):
    for key, item in graph.items():
        kind = item['class_type']
        require(kind in info, 'Node is not registered: ' + kind)
        for value in item['inputs'].values():
            if isinstance(value, list):
                require(len(value) == 2 and value[0] in graph and type(value[1]) is int and value[1] >= 0,
                        'Invalid graph link at node ' + key)
        required = info[kind].get('input', {}).get('required', {})
        for field, spec in required.items():
            # Dynamic inputs (e.g. SaveVideo format.codec) are validated by ComfyUI.
            require(field in item['inputs'], f'Missing required input: {kind}.{field}')
            if isinstance(spec, list) and spec and isinstance(spec[0], list):
                value = item['inputs'][field]
                if not isinstance(value, list):
                    require(value in spec[0], f'Unavailable choice: {kind}.{field}={value}')


def history_graph(entry, job):
    prompt = entry.get('prompt', [])
    require(len(prompt) >= 3 and prompt[1] == job['prompt_id'] and prompt[2] == job['graph'],
            'History UUID/graph does not match the saved one-time submission')
    messages = entry.get('status', {}).get('messages', [])
    if any(item[0] == 'execution_interrupted' for item in messages):
        return 'interrupted'
    if any(item[0] == 'execution_error' for item in messages):
        return 'error'
    status = entry.get('status', {})
    if status.get('status_str') == 'success' and status.get('completed') is True:
        require(any(item[0] == 'execution_success' for item in messages), 'History lacks execution_success')
        return 'success'
    return status.get('status_str', 'unknown_history')


def output_files(entry, graph, node_id, kind, output_root, suffix):
    records = entry.get('outputs', {}).get(node_id, {}).get(kind, [])
    require(isinstance(records, list) and records, 'Missing output: ' + node_id + '.' + kind)
    prefix = graph[node_id]['inputs']['filename_prefix']
    wanted_parent, wanted_name = Path(prefix).parent, Path(prefix).name + '_'
    results = []
    for item in records:
        require(item.get('type') == 'output' and isinstance(item.get('filename'), str), 'Unexpected output locator')
        name, subfolder = item['filename'], item.get('subfolder', '')
        require(Path(name).name == name and '/' not in name and '\\' not in name and ':' not in name, 'Unsafe output filename')
        require(Path(subfolder) == wanted_parent and name.startswith(wanted_name) and name.endswith(suffix), 'Output is outside this job prefix')
        path = safe_relative(output_root, (Path(subfolder) / name).as_posix())
        require(path.is_file(), 'History output file is missing')
        results.append(path)
    require(len(results) == len(set(results)), 'Duplicate output locators')
    return results


def inspect_latent(path, role):
    import torch
    from safetensors import safe_open
    item = record(path)
    require(item['bytes'] <= 64 * 1024 * 1024, 'Unexpectedly large latent')
    with safe_open(str(path), framework='pt', device='cpu') as handle:
        require(set(handle.keys()) == {'latent_tensor', 'latent_format_version_0'}, 'Unexpected latent format')
        require(handle.get_slice('latent_tensor').get_shape() == SHAPES[role], 'Wrong latent shape: ' + role)
        tensor, marker = handle.get_tensor('latent_tensor'), handle.get_tensor('latent_format_version_0')
        require(marker.numel() == 0 and tensor.dtype in {torch.float16, torch.bfloat16, torch.float32}, 'Unexpected latent dtype/version')
        require(bool(torch.isfinite(tensor).all()), 'Latent contains nonfinite values')
    verify_record(item)
    return {**item, 'role': role, 'shape': SHAPES[role], 'finite': True, 'loadlatent_multiplier': 1.0}


def inspect_media(path, size, frames, exact_seconds=None):
    import av
    timestamps = []
    with av.open(str(path)) as media:
        require(len(media.streams.video) == 1 and len(media.streams.audio) == 1, 'Expected one video and one generated audio stream')
        stream = media.streams.video[0]
        require(stream.average_rate == Fraction(24), 'Wrong video FPS')
        if exact_seconds is not None:
            require(media.duration == exact_seconds * av.time_base and stream.duration * stream.time_base == exact_seconds,
                    'Output duration is not exact')
        for frame in media.decode(video=0):
            require([frame.width, frame.height] == size and frame.pts is not None, 'Video geometry/PTS mismatch')
            timestamps.append(Fraction(frame.pts) * frame.time_base)
    require(timestamps == [Fraction(i, 24) for i in range(frames)], 'Video frame count/timeline mismatch')
    total, first, end, sr, count = 0, None, None, None, 0
    with av.open(str(path)) as media:
        audio = media.streams.audio[0]
        sr = audio.codec_context.sample_rate
        require(sr == 32000 and audio.codec_context.channels == 2, 'Unexpected H3 audio rate/channels')
        for frame in media.decode(audio=0):
            require(frame.pts is not None and frame.sample_rate == sr, 'Audio timestamp/rate mismatch')
            stamp = Fraction(frame.pts) * frame.time_base
            require(end is None or abs(stamp - end) <= Fraction(1, sr), 'Audio discontinuity')
            if first is None:
                first = stamp
            end = stamp + Fraction(frame.samples, sr)
            total += frame.samples
            count += 1
    require(count and abs(first) <= Fraction(1, sr) and total >= 5 * sr, 'Audio does not cover five seconds from zero')
    target = Fraction(frames, 24)
    require(abs(Fraction(total, sr) - target) <= Fraction(1024, sr) + Fraction(1, 100), 'Audio duration differs beyond codec padding')
    return {'frames': frames, 'fps': 24, 'size': size, 'video_pts_exact': True, 'audio_decode_success': True,
            'audio_rate': sr, 'audio_samples_per_channel': total, 'audio_pts_contiguous': True}


def audit_history(entry, job, output_root):
    if job['stage'] == 'sample':
        records = {}
        for role, key in [('video', '202'), ('audio', '203')]:
            paths = output_files(entry, job['graph'], key, 'latents', output_root, '.latent')
            require(len(paths) == 1, 'Expected one sampled latent per stream')
            records[role] = inspect_latent(paths[0], role)
        return {'stage': 'sample', 'prompt_id': job['prompt_id'], 'latents': records, 'technical_success': True,
                'visual_and_audio_review': 'not decoded yet'}
    from PIL import Image
    images = output_files(entry, job['graph'], '143', 'images', output_root, '.png')
    videos = output_files(entry, job['graph'], '92', 'images', output_root, '.mp4')
    require(len(images) == 124 and len(videos) == 1, 'Expected 124 decoded PNGs and one MP4')
    frames = []
    for index, path in enumerate(images):
        with Image.open(path) as image:
            require(image.format == 'PNG' and image.size == (1280, 736) and image.mode in ('RGB', 'RGBA'), 'Wrong decoded PNG')
            image.load()
        frames.append({'index': index, **record(path)})
    media = inspect_media(videos[0], [1280, 736], 124)
    return {'stage': 'decode', 'prompt_id': job['prompt_id'], 'images': frames, 'video': record(videos[0]),
            'media': media, 'technical_success': True, 'visual_and_audio_review': 'pending'}


class Runner:
    def __init__(self, package, comfy, work, port=8191, api=None):
        self.package, self.comfy, self.work = map(lambda p: Path(p).resolve(), (package, comfy, work))
        self.port, self.api = port, api or LocalAPI(port)

    def plan(self):
        plan = read(self.work / 'plan.json')
        require(plan['comfy_dir'] == str(self.comfy) and plan['work_dir'] == str(self.work) and plan['port'] == self.port,
                'Arguments differ from prepared plan')
        require(read(self.work / 'sample.graph.json') == sample_graph(plan['run_id'], plan['mode']), 'Prepared sample graph changed')
        require(plan['cache_manifest_sha256'] == CACHE_SHA, 'Plan cache changed')
        return plan

    def prepare(self, mode='windowed'):
        with mutation_lock(self.work):
            jobs = self.work / 'jobs'
            require(not (self.work / 'plan.json').exists()
                    and (not jobs.exists() or (jobs.is_dir() and not any(jobs.iterdir()))),
                    'Existing run cannot be prepared/replaced; inspect its saved jobs')
            resource_gate(self.work)
            cache = inspect_cache(self.package, self.package / 'cache' / (CACHE_NAME + '.h3cache.json'))
            for directory in ('input', 'output', 'logs', 'jobs'):
                (self.work / directory).mkdir(exist_ok=True)
            destination = self.work / 'output/h3cache'
            copy_once(cache['manifest']['path'], destination / (CACHE_NAME + '.h3cache.json'))
            copy_once(cache['tensor']['path'], destination / (CACHE_NAME + '.safetensors'))
            run_id = datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:8]
            graph = sample_graph(run_id, mode)
            write_new(self.work / 'sample.graph.json', graph)
            plan = {'prepared': now(), 'run_id': run_id, 'mode': mode, 'comfy_dir': str(self.comfy), 'work_dir': str(self.work),
                    'port': self.port, 'cache_manifest_sha256': CACHE_SHA, 'source_prompt_sha256': SOURCE_SHA,
                    'native': [1280, 736, 124, 24], 'delivery': [1280, 720, 120, 24], 'guides': [0, 119],
                    'seed': 11270431, 'steps': 8, 'cache': cache, 'sample_graph_sha256': object_sha(graph),
                    'sampling_starts_from_noise': True, 'full_clip_stability_verified': False, 'gpu_tasks_submitted': 0}
            write_new(self.work / 'plan.json', plan)
            return plan

    def check(self, live=False):
        plan = self.plan()
        observed_before = resource_gate(self.work)
        source = self.comfy / 'comfyui_version.py'
        require('__version__ = "0.44.0"' in source.read_text(encoding='utf-8'), 'Expected fixed ComfyUI 0.44.0')
        for name, expected in NODE_HASHES.items():
            require(digest(self.comfy / 'custom_nodes/clarity_h3_cache' / name) == expected, 'Installed cache node differs')
        checked = []
        for relative, (size, expected) in MODELS.items():
            path = self.comfy / 'models' / relative
            require(path.is_file() and path.stat().st_size == size and digest(path) == expected, 'Missing/different model: ' + relative)
            checked.append({'path': relative, 'bytes': size, 'sha256': expected})
        cache = inspect_cache(self.package, self.work / 'output/h3cache' / (CACHE_NAME + '.h3cache.json'))
        result = {'checked': now(), 'models': checked, 'cache': cache, 'resources_before_hash': observed_before, 'mode': plan['mode'],
                  'no_inference_performed': True}
        if live:
            result['service'] = self.identity()
            result['system_stats'] = self.api.call('/system_stats')
            graph_live_check(read(self.work / 'sample.graph.json'), self.api.call('/object_info'))
        result['resources'] = resource_gate(self.work)
        return result

    def identity(self):
        return service_identity(self.comfy, self.work, self.port)

    def empty_queue(self):
        queue = self.api.call('/queue')
        require(queue.get('queue_running') == [] and queue.get('queue_pending') == [], 'Service queue is not empty')
        return queue

    def unload_before_decode(self):
        identity = self.identity()
        self.empty_queue()
        self.api.call('/free', {'unload_models': True, 'free_memory': True})
        deadline = time.monotonic() + 45
        observations = []
        while True:
            current = self.identity()
            require(current['pid'] == identity['pid'] and current['created'] == identity['created'],
                    'Service changed while awaiting model unload')
            self.empty_queue()
            stats = self.api.call('/system_stats')
            devices = [d for d in stats.get('devices', []) if d.get('type') == 'cuda']
            require(len(devices) == 1, 'Expected exactly one CUDA device for the reviewed A10 run')
            gpu = devices[0]
            required = ('vram_total', 'vram_free', 'torch_vram_total', 'torch_vram_free')
            require(all(type(gpu.get(k)) in (int, float) and gpu[k] >= 0 for k in required),
                    'Missing CUDA memory telemetry')
            allocated = gpu['torch_vram_total'] - gpu['torch_vram_free']
            observations.append({'time': now(), 'device': gpu})
            if (0 <= allocated <= 512 * 2**20 and gpu['torch_vram_total'] <= 2**30
                    and gpu['vram_free'] >= gpu['vram_total'] - 2 * 2**30):
                return {'service': identity, 'observations': observations,
                        'memory_release_observed': True}
            require(time.monotonic() < deadline,
                    'Model unload not verified within 45s; no decode submitted. Inspect service/memory before continuing')
            time.sleep(1)

    def submit(self, stage, graph, dependencies=None):
        require(stage in ('sample', 'decode'), 'Invalid submission stage')
        folder = self.work / 'jobs' / stage
        require(not folder.exists(), 'Stage already has a job; use status/monitor, never repeat POST')
        identity = self.identity()
        self.empty_queue()
        graph_live_check(graph, self.api.call('/object_info'))
        observed = resource_gate(self.work)
        prompt_id = str(uuid.uuid4())
        payload = {'prompt': graph, 'prompt_id': prompt_id, 'client_id': 'kage-cloud-' + prompt_id}
        folder.mkdir(parents=True)
        write_new(folder / 'request.json', payload)
        job = {'stage': stage, 'prompt_id': prompt_id, 'state': 'submission_pending', 'created': now(), 'graph': graph,
               'request_sha256': digest(folder / 'request.json'), 'service': identity, 'resources_before': observed,
               'dependencies': dependencies or {}, 'no_automatic_resubmission': True}
        write_new(folder / 'job.json', job)
        try:
            response = self.api.call('/prompt', payload)
            job['response'] = response
            require(response.get('prompt_id') == prompt_id, 'Server returned a different UUID')
            job.update(state='submitted', submitted=now())
        except HTTPError as error:
            job.update(state='rejected' if 400 <= error.code < 500 else 'submission_unknown', error=str(error))
        except Exception as error:
            job.update(state='submission_unknown', error=repr(error))
        update(folder / 'job.json', job)
        return {key: job[key] for key in ('stage', 'prompt_id', 'state', 'no_automatic_resubmission')}

    def sample(self):
        with mutation_lock(self.work):
            self.plan()
            require(not (self.work / 'jobs/sample').exists(), 'Sample job already exists; inspect it')
            self.check()
            return self.submit('sample', read(self.work / 'sample.graph.json'))

    def job(self, stage):
        require(stage in ('sample', 'decode'), 'Invalid stage')
        plan = self.plan()
        folder = self.work / 'jobs' / stage
        job = read(folder / 'job.json')
        require(job.get('stage') == stage and re.fullmatch(r'[0-9a-f-]{36}', job.get('prompt_id', '')), 'Invalid saved job')
        require(digest(folder / 'request.json') == job['request_sha256'], 'Saved request changed')
        payload = read(folder / 'request.json')
        require(payload['prompt'] == job['graph'] and payload['prompt_id'] == job['prompt_id'], 'Job/request differs')
        if stage == 'sample':
            require(job['graph'] == sample_graph(plan['run_id'], plan['mode']), 'Submitted sample differs from the reviewed cloud plan')
        else:
            dependencies = job['dependencies']
            for role in ('video', 'audio'):
                path = verify_record(dependencies['latents'][role])
                require(path.parent == (self.work / 'input').resolve(), 'Decode latent escaped its input directory')
            expected = decode_graph(plan['run_id'], Path(dependencies['latents']['video']['path']).name,
                                    Path(dependencies['latents']['audio']['path']).name)
            require(job['graph'] == expected, 'Submitted decode differs from verified latents')
        return job

    def status(self, stage):
        with mutation_lock(self.work):
            return self._status(stage)

    def _status(self, stage):
        require(stage in ('sample', 'decode'), 'Invalid stage')
        folder = self.work / 'jobs' / stage
        job = self.job(stage)
        if job['state'] == 'rejected':
            return {'stage': stage, 'prompt_id': job['prompt_id'], 'state': 'rejected', 'error': job.get('error')}
        identity = self.identity()
        require(identity['pid'] == job['service']['pid'] and identity['created'] == job['service']['created'],
                'Service process changed. Inspect saved history; do not resubmit')
        entry = self.api.call('/history/' + job['prompt_id']).get(job['prompt_id'])
        if entry:
            state = history_graph(entry, job)
            update(folder / 'history.json', entry)
            if state == 'success':
                try:
                    audit = audit_history(entry, job, self.work / 'output')
                    update(folder / 'audit.json', audit)
                    job['audit_sha256'] = digest(folder / 'audit.json')
                except Exception as error:
                    state = 'completed_unverified'
                    job['verification_error'] = repr(error)
            job.update(state=state, last_checked=now())
            update(folder / 'job.json', job)
        else:
            queue = self.api.call('/queue')
            state = next((label for key, label in [('queue_running', 'running'), ('queue_pending', 'pending')]
                          if any(len(row) > 1 and row[1] == job['prompt_id'] for row in queue.get(key, []))), 'missing_from_queue_and_history')
        return {'stage': stage, 'prompt_id': job['prompt_id'], 'state': state,
                'verification_error': job.get('verification_error'), 'resources': resource_snapshot(self.work)}

    def successful_audit(self, stage):
        folder = self.work / 'jobs' / stage
        job = self.job(stage)
        require(job['state'] == 'success' and digest(folder / 'audit.json') == job.get('audit_sha256'),
                'Stage is not technically verified; run status first: ' + stage)
        require(history_graph(read(folder / 'history.json'), job) == 'success', 'Saved history is not successful')
        audit = read(folder / 'audit.json')
        require(audit.get('technical_success') and audit['prompt_id'] == job['prompt_id'], 'Audit does not match job')
        return audit

    def decode(self):
        with mutation_lock(self.work):
            plan = self.plan()
            require(not (self.work / 'jobs/decode').exists(), 'Decode job already exists; inspect it')
            self.check()
            audit = self.successful_audit('sample')
            latents = {}
            for role in ('video', 'audio'):
                source = verify_record(audit['latents'][role])
                inspect_latent(source, role)
                name = f"KageCloud_{audit['prompt_id']}_{role}.latent"
                latents[role] = copy_once(source, self.work / 'input' / name)
            graph = decode_graph(plan['run_id'], Path(latents['video']['path']).name, Path(latents['audio']['path']).name)
            unloaded = self.unload_before_decode()
            return self.submit('decode', graph, {'sample_prompt_id': audit['prompt_id'], 'latents': latents,
                                                'unload_requested_before_decode': True,
                                                'unload_verified_before_decode': unloaded})

    def monitor(self, stage, interval=5):
        require(2 <= interval <= 30, 'Monitor interval must be 2..30 seconds')
        lows = {'ram': 0, 'disk': 0}
        while True:
            try:
                report = self.status(stage)
            except Exception as error:
                return {'state': 'monitor_stopped_unresolved', 'error': repr(error), 'action': 'Inspect saved job; never resubmit'}
            emit(report)
            if report['state'] not in ('running', 'pending'):
                return report
            resources = report['resources']
            lows['ram'] = lows['ram'] + 1 if resources['available_ram_gib'] < 1 else 0
            lows['disk'] = lows['disk'] + 1 if resources['disk_free_gib'] < 2 else 0
            if max(lows.values()) >= 3:
                with mutation_lock(self.work):
                    folder = self.work / 'jobs' / stage
                    job = read(folder / 'job.json')
                    identity = self.identity()
                    require(identity['pid'] == job['service']['pid'] and identity['created'] == job['service']['created'], 'Guard service mismatch')
                    queue = self.api.call('/queue')
                    prompt_id = job['prompt_id']
                    guard = {'time': now(), 'prompt_id': prompt_id, 'resources': resources, 'consecutive_low_samples': lows}
                    if any(row[1] == prompt_id for row in queue['queue_running']):
                        self.api.call('/interrupt', {'prompt_id': prompt_id})
                        guard['action'] = 'targeted_interrupt_requested'
                    elif any(row[1] == prompt_id for row in queue['queue_pending']):
                        self.api.call('/queue', {'delete': [prompt_id]})
                        guard['action'] = 'only_own_pending_uuid_removal_requested'
                        refreshed = self.api.call('/queue')
                        if any(row[1] == prompt_id for row in refreshed['queue_running']):
                            self.api.call('/interrupt', {'prompt_id': prompt_id})
                            guard['action'] = 'pending_to_running_race_targeted_interrupt_requested'
                    else:
                        guard['action'] = 'none_job_no_longer_queued'
                    write_new(folder / ('resource-guard-' + uuid.uuid4().hex[:8] + '.json'), guard)
                    return {'state': 'resource_guard_requested', **guard, 'action_next': 'Query status; no automatic restart or resubmission'}
            time.sleep(interval)


def audio_inventory(path):
    import av
    with av.open(str(path)) as media:
        require(len(media.streams.audio) == 1, 'Expected one audio stream')
        stream = media.streams.audio[0]
        require(stream.codec_context.name == 'aac', 'Expected AAC for unchanged-payload audio trimming')
        packets = []
        for packet in media.demux(stream):
            if not packet.size:
                continue
            require(packet.pts is not None and packet.dts is not None and packet.duration > 0, 'Invalid audio packet timeline')
            packets.append({'pts': str(Fraction(packet.pts) * packet.time_base), 'dts': str(Fraction(packet.dts) * packet.time_base),
                            'duration': str(Fraction(packet.duration) * packet.time_base), 'sha256': hashlib.sha256(bytes(packet)).hexdigest(), 'bytes': packet.size})
        return {'packets': packets, 'rate': stream.codec_context.sample_rate, 'channels': stream.codec_context.channels,
                'extradata_sha256': hashlib.sha256(stream.codec_context.extradata or b'').hexdigest(),
                'duration': str(stream.duration * stream.time_base) if stream.duration is not None else None}


def audio_prefix(path):
    import av
    import numpy as np
    arrays, samples = [], 0
    with av.open(str(path)) as media:
        stream = media.streams.audio[0]
        rate, channels = stream.codec_context.sample_rate, stream.codec_context.channels
        for frame in media.decode(audio=0):
            arrays.append(frame.to_ndarray())
            samples += frame.samples
    require(arrays and samples >= 5 * rate, 'Audio is shorter than five seconds')
    pcm = np.concatenate(arrays, axis=1)
    require(pcm.shape == (channels, samples), 'Unexpected audio sample layout')
    return hashlib.sha256(np.ascontiguousarray(pcm[:, :5 * rate]).tobytes()).hexdigest()


def remux_five_seconds(video, source_audio, target):
    import av
    require(not target.exists(), 'Remux target exists')
    with av.open(str(video)) as vsrc, av.open(str(source_audio)) as asrc, \
            av.open(str(target), 'w', format='mp4', options={'movflags': '+faststart'}) as dst:
        vs, aus = vsrc.streams.video[0], asrc.streams.audio[0]
        vd, ad = dst.add_stream_from_template(vs), dst.add_stream_from_template(aus)
        def packets(container, stream, destination, audio):
            for packet in container.demux(stream):
                if not packet.size:
                    continue
                require(packet.pts is not None and packet.dts is not None, 'Missing remux timestamps')
                if Fraction(packet.pts) * packet.time_base >= 5:
                    continue
                if audio:
                    remaining = Fraction(5, 1) / packet.time_base - packet.pts
                    require(remaining.denominator == 1 and packet.duration > 0, 'Audio trim not sample aligned')
                    packet.duration = min(packet.duration, int(remaining))
                stamp = Fraction(packet.dts) * packet.time_base
                packet.stream = destination
                yield stamp, packet
        vp, ap = iter(packets(vsrc, vs, vd, False)), iter(packets(asrc, aus, ad, True))
        v, a = next(vp, None), next(ap, None)
        while v is not None or a is not None:
            if a is None or (v is not None and v[0] <= a[0]):
                dst.mux(v[1])
                v = next(vp, None)
            else:
                dst.mux(a[1])
                a = next(ap, None)


def export(runner):
    from PIL import Image
    import imageio_ffmpeg
    with mutation_lock(runner.work):
        runner.plan()
        audit = runner.successful_audit('decode')
        require(len(audit['images']) == 124, 'Missing source PNGs')
        resource_gate(runner.work, ram=3, disk=3)
        target_dir = runner.work / 'delivery'
        require(not target_dir.exists(), 'Delivery already attempted; inspect its report, never overwrite')
        source_video = verify_record(audit['video'])
        source_audio, source_pcm = audio_inventory(source_video), audio_prefix(source_video)
        target_dir.mkdir()
        report = {'state': 'exporting', 'created': now(), 'decode_prompt_id': audit['prompt_id'],
                  'source_video': audit['video'], 'frames': 120, 'fps': 24, 'size': [1280, 720],
                  'audio_reencoded': False, 'visual_and_listening_review': 'pending'}
        try:
            crops = target_dir / 'cropped-png'
            crops.mkdir()
            crop_records = []
            for index, item in enumerate(audit['images'][:120]):
                require(item['index'] == index, 'Source PNG order changed')
                path = verify_record(item)
                with Image.open(path) as source:
                    require(source.size == (1280, 736), 'Source size changed')
                    cropped = source.crop((0, 8, 1280, 728))
                    destination = crops / f'{index:04}.png'
                    cropped.save(destination)
                    with Image.open(destination) as checked:
                        require(checked.size == (1280, 720) and checked.tobytes() == cropped.tobytes(), 'Crop pixels changed')
                crop_records.append(record(destination))
            video_only = target_dir / 'video-only.mp4'
            command = [imageio_ffmpeg.get_ffmpeg_exe(), '-hide_banner', '-nostdin', '-n', '-loglevel', 'warning', '-xerror',
                       '-framerate', '24', '-start_number', '0', '-i', str(crops / '%04d.png'), '-map', '0:v:0',
                       '-frames:v', '120', '-an', '-c:v', 'libx264', '-preset', 'slow', '-crf', '16', '-threads', '2',
                       '-pix_fmt', 'yuv420p', '-map_metadata', '-1', '-movflags', '+faststart', str(video_only)]
            with (target_dir / 'export.log').open('xb') as log:
                result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=log, stderr=log, check=False)
            require(result.returncode == 0, 'CPU encoding failed; see delivery/export.log')
            partial = target_dir / 'preview.partial.mp4'
            remux_five_seconds(video_only, source_video, partial)
            media = inspect_media(partial, [1280, 720], 120, exact_seconds=5)
            final_audio = audio_inventory(partial)
            expected = []
            for item in source_audio['packets']:
                start = Fraction(item['pts'])
                if start < 5:
                    item = dict(item)
                    item['duration'] = str(min(Fraction(item['duration']), 5 - start))
                    expected.append(item)
            require(final_audio['packets'] == expected and final_audio['duration'] == '5', 'Generated audio packets/timing changed')
            require(all(final_audio[k] == source_audio[k] for k in ('rate', 'channels', 'extradata_sha256')), 'Audio format changed')
            require(audio_prefix(partial) == source_pcm, 'First five seconds of generated audio samples changed')
            verify_record(audit['video'])
            for item in audit['images'] + crop_records:
                verify_record(item)
            final = target_dir / 'preview-1280x720-5s.mp4'
            require(not final.exists(), 'Final file already exists')
            partial.rename(final)
            report.update(state='technical_export_success_visual_review_pending', video=record(final), media=media,
                          crops=crop_records, audio_payloads_and_first_5s_pcm_preserved=True, crop_pixels_exact=True)
        except BaseException as error:
            report.update(state='failed', error=repr(error))
            raise
        finally:
            write_new(target_dir / 'export.json', report)
        return report


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--package-dir', type=Path, default=Path(__file__).resolve().parent)
    cli.add_argument('--comfy-dir', type=Path, default=DEFAULT_ROOT / 'ComfyUI')
    cli.add_argument('--work-dir', type=Path, default=DEFAULT_ROOT / 'run')
    cli.add_argument('--port', type=int, default=8191)
    sub = cli.add_subparsers(dest='action')
    prep = sub.add_parser('prepare', help='CPU-only cache verification and new immutable plan; no service calls')
    prep.add_argument('--mode', choices=['windowed', 'full'], default='windowed')
    check = sub.add_parser('check', help='Hash models/cache and inspect local environment; no inference')
    check.add_argument('--live', action='store_true', help='Also inspect the existing loopback service and registered nodes')
    sub.add_parser('sample', help='Submit one new sample job; cannot resubmit an existing stage')
    sub.add_parser('decode', help='Submit decode only after sample status has verified saved latents')
    sub.add_parser('export', help='CPU exact crop/encode/remux only after verified decode')
    for action in ('status', 'monitor'):
        stage = sub.add_parser(action)
        stage.add_argument('--stage', choices=['sample', 'decode'], required=True)
        if action == 'monitor':
            stage.add_argument('--interval', type=int, default=5)
    return cli


def main(argv=None):
    cli = parser()
    args = cli.parse_args(argv)
    if not args.action:
        cli.print_help()
        return 0
    runner = Runner(args.package_dir, args.comfy_dir, args.work_dir, args.port)
    try:
        if args.action == 'prepare': result = runner.prepare(args.mode)
        elif args.action == 'check': result = runner.check(args.live)
        elif args.action == 'sample': result = runner.sample()
        elif args.action == 'decode': result = runner.decode()
        elif args.action == 'status': result = runner.status(args.stage)
        elif args.action == 'monitor': result = runner.monitor(args.stage, args.interval)
        else: result = export(runner)
        emit(result)
        if result.get('state') in {'submission_unknown', 'rejected', 'error', 'interrupted', 'failed', 'completed_unverified', 'monitor_stopped_unresolved'}:
            return 2
        return 0
    except KeyboardInterrupt:
        emit({'state': 'controller_stopped', 'gpu_job_not_automatically_cancelled': True,
              'next': 'Use status/monitor with saved job; do not submit again'})
        return 130
    except Exception as error:
        emit({'state': 'action_failed', 'action': args.action, 'error': repr(error), 'no_automatic_retry': True})
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
