"""CPU-only resource-accounting regression; no network, model reads or GPU work."""
import importlib.util
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


preflight = load('fixed_preflight', 'preflight.py')
runner_module = load('fixed_runner', 'run_cloud.py')
GIB = 2**30


def stat(inactive=0, dirty=0, writeback=0, shmem=0, v2=False, total=True):
    names = ('inactive_file', 'file_dirty', 'file_writeback', 'shmem') if v2 else ('inactive_file', 'dirty', 'writeback', 'shmem')
    prefix = 'total_' if total and not v2 else ''
    return '\n'.join(f'{prefix}{name} {value}' for name, value in zip(names, (inactive, dirty, writeback, shmem)))


def level(limit=1000, used=900, text=None, v2=False):
    return preflight.memory_level('/fixture', v2, str(limit), str(used), text)


class AccountingTests(unittest.TestCase):
    def test_observed_cloud_v1_case_exact_bytes(self):
        result = level(30064771072, 25289875456, stat(11567390720, 540672, 0, 8515584))
        self.assertEqual(result['headroom_bytes'], 4774895616)
        self.assertEqual(result['estimated_reclaimable_bytes'], 11558334464)
        self.assertEqual(result['available_estimate_bytes'], 16333230080)
        self.assertTrue(result['reclaimable_estimate_valid'])

    def test_total_counters_preferred_and_never_mixed(self):
        text = stat(600, 20, 30, 50) + '\n' + stat(900, 0, 0, 0, total=False)
        self.assertEqual(level(text=text)['available_estimate_bytes'], 600)
        partial = text.replace('total_writeback 30\n', '')
        result = level(text=partial)
        self.assertEqual(result['available_estimate_bytes'], 100)
        self.assertFalse(result['reclaimable_estimate_valid'])

    def test_v1_local_only_fallback_requires_all_fields(self):
        result = level(text=stat(600, 20, 30, 50, total=False))
        self.assertEqual(result['available_estimate_bytes'], 600)
        self.assertEqual(result['stat_scope'], 'local_only')

    def test_v2_uses_file_dirty_and_file_writeback(self):
        result = level(text=stat(600, 20, 30, 50, v2=True), v2=True)
        self.assertEqual(result['available_estimate_bytes'], 600)
        wrong_names = stat(600, 20, 30, 50, total=False)
        self.assertEqual(level(text=wrong_names, v2=True)['available_estimate_bytes'], 100)

    def test_dirty_writeback_shmem_excluded_and_zero_clamped(self):
        self.assertEqual(level(text=stat(300, 100, 100, 100))['available_estimate_bytes'], 100)
        self.assertEqual(level(text=stat(300, 200, 200, 200))['estimated_reclaimable_bytes'], 0)
        self.assertEqual(level(1000, 100, stat(900))['estimated_reclaimable_bytes'], 100)
        self.assertEqual(level(1000, 100, stat(900))['available_estimate_bytes'], 1000)

    def test_missing_malformed_or_negative_stat_keeps_raw(self):
        samples = [None, '', 'total_inactive_file 800', stat(600, -1), stat('NaN'),
                   stat(600).replace('total_shmem 0', 'total_shmem 1.5'),
                   stat(600) + '\ntotal_shmem 0', stat(600).replace('total_dirty 0', 'total_dirty True')]
        for text in samples:
            with self.subTest(text=text):
                result = level(text=text)
                self.assertEqual(result['estimated_reclaimable_bytes'], 0)
                self.assertEqual(result['available_estimate_bytes'], 100)
                self.assertFalse(result['reclaimable_estimate_valid'])

    def test_invalid_limit_or_usage_is_zero_not_unlimited(self):
        for cap, used in [('broken', '900'), ('-1', '900'), ('1000', '-1'),
                          ('1000', 'NaN'), ('1000', 'True'), (None, '900'), ('1000', None)]:
            with self.subTest(cap=cap, used=used):
                result = preflight.memory_level('/fixture', True, cap, used, stat(600, v2=True))
                self.assertEqual(result['headroom_bytes'], 0)
                self.assertEqual(result['available_estimate_bytes'], 0)
                self.assertFalse(result['capacity_valid'])
        self.assertEqual(level(0, 900, stat(600))['available_estimate_bytes'], 0)

    def test_unlimited_v1_and_v2_do_not_create_zero_parent_cap(self):
        self.assertIsNone(level('max', 900, stat(600, v2=True), v2=True)['available_estimate_bytes'])
        self.assertIsNone(level(2**63 - 4096, 900, stat(600))['available_estimate_bytes'])
        self.assertFalse(level('max', 900, stat(600))['capacity_valid'])

    def test_usage_over_limit_uses_unclamped_deficit(self):
        self.assertEqual(level(1000, 1200, stat(300))['available_estimate_bytes'], 100)
        self.assertEqual(level(1000, 1200, stat(100))['available_estimate_bytes'], 0)
        for used in (0, 1, 999, 1000, 1200):
            for inactive in (0, 100, 1000, 2000):
                result = level(1000, used, stat(inactive))
                self.assertGreaterEqual(result['available_estimate_bytes'], 0)
                self.assertLessEqual(result['available_estimate_bytes'], 1000)
                self.assertGreaterEqual(result['available_estimate_bytes'], result['headroom_bytes'])

    def test_nested_parent_estimate_is_effective_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            proc = root / 'proc'
            (proc / 'self').mkdir(parents=True)
            mount = root / 'cgroup'
            leaf = mount / 'parent/leaf'
            leaf.mkdir(parents=True)
            for folder, cap, used, cached in ((mount, 'max', 0, 0), (leaf.parent, 8000, 7000, 1000),
                                             (leaf, 6000, 5000, 4000)):
                (folder / 'memory.max').write_text(str(cap))
                (folder / 'memory.current').write_text(str(used))
                (folder / 'memory.stat').write_text(stat(cached, v2=True))
            (proc / 'self/cgroup').write_text('0::/parent/leaf')
            escaped = mount.as_posix().replace(' ', r'\040')
            (proc / 'self/mountinfo').write_text(f'1 0 0:1 / {escaped} rw - cgroup2 cgroup rw')
            result = preflight.cgroup_memory(proc)
            self.assertEqual(result['effective_headroom_bytes'], 1000)
            self.assertEqual(result['effective_available_bytes'], 2000)
            self.assertEqual(len(result['levels']), 3)
            (leaf.parent / 'memory.max').write_text('broken')
            self.assertEqual(preflight.cgroup_memory(proc)['effective_available_bytes'], 0)


class IntegrationTests(unittest.TestCase):
    def test_runner_uses_estimate_but_retains_raw_and_host_caps(self):
        import psutil
        with tempfile.TemporaryDirectory() as tmp:
            helper = SimpleNamespace(cgroup_memory=lambda: {'effective_headroom_bytes': 2 * GIB,
                                                            'effective_available_bytes': 15 * GIB})
            with patch.object(runner_module, 'preflight_module', return_value=helper), \
                    patch.object(psutil, 'virtual_memory', return_value=SimpleNamespace(available=12 * GIB)):
                result = runner_module.resource_snapshot(Path(tmp))
            self.assertEqual(result['available_ram_gib'], 12)
            self.assertEqual(result['raw_available_ram_gib'], 2)
            self.assertEqual(result['host_available_ram_gib'], 12)
            self.assertIn('observed_at', result)

    def test_four_gib_start_threshold_unchanged(self):
        for available, allowed in [(3.999, False), (4, True), (15.2, True)]:
            with self.subTest(available=available), patch.object(runner_module, 'resource_snapshot', return_value={
                    'available_ram_gib': available, 'raw_available_ram_gib': 0.2, 'disk_free_gib': 10}):
                if allowed:
                    self.assertEqual(runner_module.resource_gate(Path('.'))['available_ram_gib'], available)
                else:
                    with self.assertRaises(RuntimeError): runner_module.resource_gate(Path('.'))

    def test_check_reports_after_hash_snapshot_and_rejects_low_after_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'comfyui_version.py').write_text('__version__ = "0.44.0"')
            runner = runner_module.Runner(root, root, root)
            calls = []
            snapshots = iter([{'available_ram_gib': 20}, {'available_ram_gib': 15}])
            def gate(path):
                calls.append('resource')
                return next(snapshots)
            def inspect(*args):
                calls.append('hash-cache')
                return {}
            with patch.object(runner, 'plan', return_value={'mode': 'windowed'}), \
                    patch.object(runner_module, 'NODE_HASHES', {}), patch.object(runner_module, 'MODELS', {}), \
                    patch.object(runner_module, 'resource_gate', side_effect=gate), \
                    patch.object(runner_module, 'inspect_cache', side_effect=inspect):
                result = runner.check()
            self.assertEqual(calls, ['resource', 'hash-cache', 'resource'])
            self.assertEqual(result['resources_before_hash']['available_ram_gib'], 20)
            self.assertEqual(result['resources']['available_ram_gib'], 15)
            with patch.object(runner, 'plan', return_value={'mode': 'windowed'}), \
                    patch.object(runner_module, 'NODE_HASHES', {}), patch.object(runner_module, 'MODELS', {}), \
                    patch.object(runner_module, 'resource_gate', side_effect=[{}, RuntimeError('low after hash')]), \
                    patch.object(runner_module, 'inspect_cache', return_value={}):
                with self.assertRaisesRegex(RuntimeError, 'low after hash'): runner.check()

    def test_failed_resource_gate_cannot_create_or_post_job(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            api = SimpleNamespace(call=lambda *a, **k: self.fail('no API call allowed'))
            runner = runner_module.Runner(root, root, root / 'work', api=api)
            with patch.object(runner, 'plan', return_value={}), \
                    patch.object(runner, 'check', side_effect=RuntimeError('low RAM')):
                with self.assertRaisesRegex(RuntimeError, 'low RAM'): runner.sample()
            self.assertFalse((root / 'work/jobs/sample').exists())

    def test_monitor_keeps_three_consecutive_rule_and_recovery_reset(self):
        for readings, interrupts in [([0.2, 0.3, 0.4], 1), ([0.2, 1, 0.2, 0.2], 0), ([15, 15, 15], 0)]:
            with self.subTest(readings=readings), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                folder = root / 'jobs/sample'
                folder.mkdir(parents=True)
                job = {'prompt_id': 'owned', 'service': {'pid': 1, 'created': 2}}
                (folder / 'job.json').write_text(json.dumps(job))
                calls = []
                def api(route, data=None):
                    calls.append((route, data))
                    if route == '/queue': return {'queue_running': [[0, 'owned']], 'queue_pending': []}
                    if route == '/interrupt': return {}
                    self.fail('unexpected API call ' + route)
                runner = runner_module.Runner(root, root, root, api=SimpleNamespace(call=api))
                reports = [{'state': 'running', 'resources': {'available_ram_gib': value,
                            'raw_available_ram_gib': 0.01, 'disk_free_gib': 10}} for value in readings]
                reports.append({'state': 'success'})
                with patch.object(runner, 'status', side_effect=reports), \
                        patch.object(runner, 'identity', return_value={'pid': 1, 'created': 2}), \
                        patch.object(runner_module.time, 'sleep'), patch.object(runner_module, 'emit'):
                    result = runner.monitor('sample')
                self.assertEqual(sum(route == '/interrupt' for route, _ in calls), interrupts)
                self.assertEqual(result['state'], 'resource_guard_requested' if interrupts else 'success')


if __name__ == '__main__':
    unittest.main(verbosity=2)
