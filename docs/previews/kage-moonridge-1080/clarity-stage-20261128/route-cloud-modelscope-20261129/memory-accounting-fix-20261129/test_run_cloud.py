"""CPU/offline tests for one-time submission, history isolation and media trimming."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import uuid
import shutil

SPEC = importlib.util.spec_from_file_location('run_cloud', Path(__file__).with_name('run_cloud.py'))
cloud = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cloud)


class FakeAPI:
    def __init__(self, fail_post=False):
        self.calls = []
        self.fail_post = fail_post

    def call(self, route, data=None):
        self.calls.append((route, data))
        if route == '/queue':
            return {'queue_running': [], 'queue_pending': []}
        if route == '/object_info':
            return {item['class_type']: {'input': {'required': {}}} for item in cloud.sample_graph('fixture', 'windowed').values()}
        if route == '/prompt':
            if self.fail_post:
                raise TimeoutError('response lost after possible acceptance')
            return {'prompt_id': data['prompt_id'], 'number': 0}
        raise AssertionError(route)


class ContractTests(unittest.TestCase):
    def test_default_is_help_and_no_service(self):
        with patch.object(cloud, 'Runner', side_effect=AssertionError('must not initialize')):
            self.assertEqual(cloud.main([]), 0)

    def test_full_clip_changes_only_window_model_connections(self):
        windowed = cloud.sample_graph('test', 'windowed')
        full = cloud.sample_graph('test', 'full')
        self.assertNotIn('303', full)
        self.assertEqual(full['126']['inputs']['model'], ['127', 0])
        self.assertEqual(full['124']['inputs']['model'], ['127', 0])
        for key in full.keys() - {'126', '124'}:
            self.assertEqual(full[key], windowed[key])
        self.assertEqual(full['302']['inputs']['manifest_sha256'], cloud.CACHE_SHA)

    def test_traversal_and_symlink_escape_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for value in ('../foreign', '/etc/passwd', 'C:/foreign', 'sub\\foreign', 'a/../../foreign'):
                with self.subTest(value=value), self.assertRaises(RuntimeError):
                    cloud.safe_relative(root, value)
            self.assertEqual(cloud.safe_relative(root, 'a/b'), (root / 'a/b').resolve())

    def test_history_rejects_wrong_uuid_or_graph(self):
        graph = cloud.sample_graph('test', 'windowed')
        job = {'prompt_id': str(uuid.uuid4()), 'graph': graph}
        entry = {'prompt': [0, job['prompt_id'], graph], 'status': {'status_str': 'success', 'completed': True,
                 'messages': [['execution_success', {'prompt_id': job['prompt_id']}]]}}
        self.assertEqual(cloud.history_graph(entry, job), 'success')
        entry['prompt'][1] = str(uuid.uuid4())
        with self.assertRaises(RuntimeError): cloud.history_graph(entry, job)
        entry['prompt'][1] = job['prompt_id']
        entry['prompt'][2] = {}
        with self.assertRaises(RuntimeError): cloud.history_graph(entry, job)

    def test_interrupted_success_label_is_not_success(self):
        job = {'prompt_id': str(uuid.uuid4()), 'graph': {}}
        entry = {'prompt': [0, job['prompt_id'], {}], 'status': {'status_str': 'success', 'completed': True,
                 'messages': [['execution_interrupted', {'prompt_id': job['prompt_id']}]]}}
        self.assertEqual(cloud.history_graph(entry, job), 'interrupted')

    def test_output_must_belong_to_saved_job_prefix(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            graph = cloud.sample_graph('owned', 'windowed')
            folder = root / 'kage-cloud/owned/sample'
            folder.mkdir(parents=True)
            (folder / 'video_00001_.latent').write_bytes(b'x')
            entry = {'outputs': {'202': {'latents': [{'type': 'output', 'subfolder': 'kage-cloud/owned/sample',
                                                     'filename': 'video_00001_.latent'}]}}}
            self.assertEqual(len(cloud.output_files(entry, graph, '202', 'latents', root, '.latent')), 1)
            entry['outputs']['202']['latents'][0]['subfolder'] = 'kage-cloud/foreign/sample'
            with self.assertRaises(RuntimeError): cloud.output_files(entry, graph, '202', 'latents', root, '.latent')

    def test_uncertain_post_is_recorded_once_and_cannot_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            api = FakeAPI(fail_post=True)
            runner = cloud.Runner(root, root / 'ComfyUI', root / 'run', api=api)
            graph = cloud.sample_graph('fixture', 'windowed')
            with patch.object(runner, 'identity', return_value={'pid': 1, 'created': 2}), \
                    patch.object(cloud, 'resource_gate', return_value={}):
                result = runner.submit('sample', graph)
                self.assertEqual(result['state'], 'submission_unknown')
                with self.assertRaises(RuntimeError): runner.submit('sample', graph)
            self.assertEqual(sum(route == '/prompt' for route, _ in api.calls), 1)
            job = cloud.read(root / 'run/jobs/sample/job.json')
            payload = cloud.read(root / 'run/jobs/sample/request.json')
            self.assertEqual(job['prompt_id'], payload['prompt_id'])
            self.assertEqual(job['request_sha256'], cloud.digest(root / 'run/jobs/sample/request.json'))

    def test_job_files_exist_before_any_post(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            api = FakeAPI()
            original = api.call
            def intercepted(route, data=None):
                if route == '/prompt':
                    job = cloud.read(root / 'run/jobs/sample/job.json')
                    self.assertEqual(job['prompt_id'], data['prompt_id'])
                    self.assertEqual(job['state'], 'submission_pending')
                return original(route, data)
            api.call = intercepted
            runner = cloud.Runner(root, root / 'ComfyUI', root / 'run', api=api)
            with patch.object(runner, 'identity', return_value={'pid': 1, 'created': 2}), \
                    patch.object(cloud, 'resource_gate', return_value={}):
                self.assertEqual(runner.submit('sample', cloud.sample_graph('fixture', 'windowed'))['state'], 'submitted')

    def test_cached_graph_does_not_require_encoder(self):
        kinds = {item['class_type'] for item in cloud.sample_graph('x', 'windowed').values()}
        self.assertNotIn('CLIPLoader', kinds)
        self.assertNotIn('ClipProjApply', kinds)

    def test_decode_requires_verified_sample(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runner = cloud.Runner(root, root, root / 'run', api=FakeAPI())
            with patch.object(runner, 'plan', return_value={'run_id': 'test'}), patch.object(runner, 'check', return_value={}):
                with self.assertRaises(FileNotFoundError): runner.decode()
            self.assertEqual(runner.api.calls, [])

    def test_lock_never_erases_foreign_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cloud.write_new(root / '.controller.lock', {'pid': 123, 'token': 'existing'})
            with self.assertRaises(RuntimeError):
                with cloud.mutation_lock(root): pass
            self.assertEqual(cloud.read(root / '.controller.lock')['token'], 'existing')

    def test_server_success_without_outputs_is_not_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            api = FakeAPI()
            runner = cloud.Runner(root, root, root / 'run', api=api)
            graph = cloud.sample_graph('fixture', 'windowed')
            with patch.object(runner, 'identity', return_value={'pid': 1, 'created': 2}), \
                    patch.object(cloud, 'resource_gate', return_value={}):
                result = runner.submit('sample', graph)
            job = cloud.read(root / 'run/jobs/sample/job.json')
            entry = {'prompt': [0, job['prompt_id'], graph], 'outputs': {},
                     'status': {'status_str': 'success', 'completed': True, 'messages': [['execution_success', {}]]}}
            api.call = lambda route, data=None: {job['prompt_id']: entry}
            with patch.object(runner, 'identity', return_value={'pid': 1, 'created': 2}), \
                    patch.object(runner, 'job', return_value=job), patch.object(cloud, 'resource_snapshot', return_value={}):
                self.assertEqual(runner.status('sample')['state'], 'completed_unverified')
            self.assertFalse((root / 'run/jobs/sample/audit.json').exists())

    def test_new_service_process_cannot_claim_old_job(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runner = cloud.Runner(root, root, root / 'run', api=FakeAPI())
            job = {'prompt_id': str(uuid.uuid4()), 'state': 'submitted', 'service': {'pid': 1, 'created': 2}}
            with patch.object(runner, 'job', return_value=job), patch.object(runner, 'identity', return_value={'pid': 2, 'created': 3}):
                with self.assertRaises(RuntimeError): runner.status('sample')
            self.assertEqual(runner.api.calls, [])

    def test_live_registry_catches_missing_model_choice(self):
        graph = {'1': cloud.node('VAELoader', vae_name='expected.safetensors')}
        info = {'VAELoader': {'input': {'required': {'vae_name': [['different.safetensors']]}}}}
        with self.assertRaises(RuntimeError): cloud.graph_live_check(graph, info)

    def test_resource_snapshot_uses_nested_container_headroom(self):
        import psutil
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            mount = root / 'cgroup'
            leaf = mount / 'parent/leaf'
            leaf.mkdir(parents=True)
            for folder, cap, used in ((mount, 'max', 0), (leaf.parent, 8 * 2**30, 6 * 2**30),
                                       (leaf, 6 * 2**30, 2 * 2**30)):
                (folder / 'memory.max').write_text(str(cap))
                (folder / 'memory.current').write_text(str(used))
            helper = cloud.preflight_module()
            original = helper.read_text
            def read(path):
                value = Path(path).as_posix()
                if value == '/proc/self/cgroup': return '0::/parent/leaf'
                if value == '/proc/self/mountinfo':
                    escaped_mount = mount.as_posix().replace(' ', r'\040')
                    return f'35 25 0:32 / {escaped_mount} rw - cgroup2 cgroup rw'
                return original(path)
            with patch.object(helper, 'read_text', side_effect=read), \
                    patch.object(psutil, 'virtual_memory', return_value=SimpleNamespace(available=27 * 2**30)):
                result = cloud.resource_snapshot(root)
            self.assertEqual(result['available_ram_gib'], 2)
            self.assertEqual(result['cgroup']['effective_headroom_bytes'], 2 * 2**30)
            self.assertEqual(len(result['cgroup']['levels']), 3)

    def test_prepare_rejects_nonempty_jobs_even_without_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'run/jobs/sample').mkdir(parents=True)
            runner = cloud.Runner(root, root, root / 'run', api=FakeAPI())
            with self.assertRaisesRegex(RuntimeError, 'Existing run'):
                runner.prepare()
            self.assertTrue((root / 'run/jobs/sample').is_dir())
            self.assertEqual(runner.api.calls, [])

    def test_free_waits_for_observed_release_before_decode(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runner = cloud.Runner(root, root, root, api=FakeAPI())
            calls = []
            states = iter([(12, 11), (0, 23)])
            def api(route, data=None):
                calls.append(route)
                if route == '/queue': return {'queue_running': [], 'queue_pending': []}
                if route == '/free': return {}
                if route == '/system_stats':
                    reserved, free = next(states)
                    return {'devices': [{'type': 'cuda', 'vram_total': 24 * 2**30,
                            'vram_free': free * 2**30, 'torch_vram_total': reserved * 2**30,
                            'torch_vram_free': 0}]}
                raise AssertionError(route)
            runner.api.call = api
            with patch.object(runner, 'identity', return_value={'pid': 1, 'created': 2}), \
                    patch.object(cloud.time, 'sleep') as sleep:
                result = runner.unload_before_decode()
            self.assertTrue(result['memory_release_observed'])
            self.assertEqual(len(result['observations']), 2)
            self.assertEqual(calls.count('/free'), 1)
            self.assertNotIn('/prompt', calls)
            sleep.assert_called_once_with(1)

    def test_free_timeout_never_submits_decode(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runner = cloud.Runner(root, root, root, api=FakeAPI())
            calls = []
            def api(route, data=None):
                calls.append(route)
                if route == '/queue': return {'queue_running': [], 'queue_pending': []}
                if route == '/free': return {}
                if route == '/system_stats':
                    return {'devices': [{'type': 'cuda', 'vram_total': 24 * 2**30,
                            'vram_free': 10 * 2**30, 'torch_vram_total': 12 * 2**30,
                            'torch_vram_free': 0}]}
                raise AssertionError(route)
            runner.api.call = api
            with patch.object(runner, 'identity', return_value={'pid': 1, 'created': 2}), \
                    patch.object(cloud.time, 'monotonic', side_effect=[0, 46]):
                with self.assertRaisesRegex(RuntimeError, 'no decode submitted'):
                    runner.unload_before_decode()
            self.assertNotIn('/prompt', calls)

    def test_approved_cache_can_prepare_without_cuda_or_network(self):
        import torch
        packaged = Path(__file__).resolve().parent
        cache_root = packaged / 'cache'
        nodes_root = packaged / 'custom_nodes/clarity_h3_cache'
        if not (cache_root / (cloud.CACHE_NAME + '.h3cache.json')).is_file():
            repository = next((root for root in Path(__file__).resolve().parents
                               if (root / '.godot/clarity-lab/runtime/output/h3cache').is_dir()), None)
            if repository is None:
                self.skipTest('Neither packaged nor original F cache is present')
            cache_root = repository / '.godot/clarity-lab/runtime/output/h3cache'
            nodes_root = repository / '.godot/clarity-lab/runtime/custom_nodes/clarity_h3_cache'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            package = root / 'package'
            (package / 'cache').mkdir(parents=True)
            shutil.copytree(nodes_root, package / 'custom_nodes/clarity_h3_cache', ignore=shutil.ignore_patterns('__pycache__'))
            for suffix in ('.h3cache.json', '.safetensors'):
                shutil.copyfile(cache_root / (cloud.CACHE_NAME + suffix), package / 'cache' / (cloud.CACHE_NAME + suffix))
            runner = cloud.Runner(package, root / 'ComfyUI', root / 'run', api=FakeAPI())
            # setup_cloud.install creates these before Runner.prepare.
            for directory in ('input', 'output', 'logs', 'jobs'):
                (root / 'run' / directory).mkdir(parents=True)
            with patch.object(torch.cuda, '_lazy_init', side_effect=AssertionError('GPU initialization forbidden')), \
                    patch.object(cloud, 'resource_gate', return_value={}):
                result = runner.prepare()
            self.assertEqual(result['guides'], [0, 119])
            self.assertEqual(result['mode'], 'windowed')
            self.assertEqual(result['gpu_tasks_submitted'], 0)
            self.assertEqual(runner.api.calls, [])
            with self.assertRaises(RuntimeError): runner.prepare()


class MediaTests(unittest.TestCase):
    def test_five_second_remux_keeps_aac_payload_and_pcm(self):
        import av
        import numpy as np
        from fractions import Fraction
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / 'source.mp4'
            # Tiny CPU fixture: 124 frames and at least 5.17 seconds of generated AAC.
            with av.open(str(source), 'w') as output:
                video = output.add_stream('libx264', rate=24)
                video.width, video.height, video.pix_fmt = 64, 64, 'yuv420p'
                audio = output.add_stream('aac', rate=32000)
                audio.layout = 'stereo'
                samples = np.sin(np.arange(166400, dtype=np.float32) * np.float32(0.071)) * np.float32(0.02)
                for index in range(124):
                    frame = av.VideoFrame.from_ndarray(np.full((64, 64, 3), index % 255, dtype=np.uint8), format='rgb24')
                    frame.pts, frame.time_base = index, Fraction(1, 24)
                    for packet in video.encode(frame): output.mux(packet)
                for packet in video.encode(None): output.mux(packet)
                for start in range(0, len(samples), 1024):
                    values = np.stack([samples[start:start + 1024]] * 2)
                    frame = av.AudioFrame.from_ndarray(values, format='fltp', layout='stereo')
                    frame.sample_rate, frame.pts, frame.time_base = 32000, start, Fraction(1, 32000)
                    for packet in audio.encode(frame): output.mux(packet)
                for packet in audio.encode(None): output.mux(packet)
            video_only = root / 'video.mp4'
            with av.open(str(source)) as inp, av.open(str(video_only), 'w') as out:
                stream = inp.streams.video[0]
                target = out.add_stream_from_template(stream)
                for packet in inp.demux(stream):
                    if packet.size and packet.pts * packet.time_base < 5:
                        packet.stream = target
                        out.mux(packet)
            result = root / 'result.mp4'
            cloud.remux_five_seconds(video_only, source, result)
            self.assertEqual(cloud.audio_prefix(source), cloud.audio_prefix(result))
            original, final = cloud.audio_inventory(source), cloud.audio_inventory(result)
            self.assertEqual(final['duration'], '5')
            expected = []
            for item in original['packets']:
                if Fraction(item['pts']) < 5:
                    item = dict(item)
                    item['duration'] = str(min(Fraction(item['duration']), 5 - Fraction(item['pts'])))
                    expected.append(item)
            self.assertEqual(final['packets'], expected)


if __name__ == '__main__':
    unittest.main(verbosity=2)
