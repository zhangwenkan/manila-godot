from pathlib import Path
import importlib.util
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE.parent / 'deploy-package'
spec = importlib.util.spec_from_file_location('memory_delivery', HERE / 'fix_cloud_memory.py')
fix = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fix)


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.package = Path(self.tmp.name) / 'package'
        self.work = Path(self.tmp.name) / 'run'
        self.package.mkdir()
        self.work.mkdir()
        for name in fix.PAYLOAD:
            (self.package / name).write_bytes((ORIGINAL / name).read_bytes())

    def test_plan_does_not_write(self):
        result = fix.perform(self.package, self.work)
        self.assertEqual(result['state'], 'plan')
        self.assertEqual(len(list(self.package.iterdir())), 2)

    def test_apply_backups_and_idempotence(self):
        result = fix.perform(self.package, self.work, True)
        self.assertEqual(result['state'], 'applied')
        for name, item in fix.PAYLOAD.items():
            self.assertEqual(fix.sha((self.package / name).read_bytes()), item['after'])
            self.assertEqual(fix.sha((self.package / (name + '.before-memory-accounting-20261129')).read_bytes()), item['before'])
        self.assertEqual(fix.perform(self.package, self.work, True)['state'], 'already_applied')

    def test_unknown_second_file_rejected_before_first_changes(self):
        (self.package / 'run_cloud.py').write_text('user changes')
        with self.assertRaisesRegex(RuntimeError, 'Unrecognized'):
            fix.perform(self.package, self.work, True)
        self.assertEqual(len(list(self.package.iterdir())), 2)
        self.assertEqual(fix.sha((self.package / 'preflight.py').read_bytes()), fix.PAYLOAD['preflight.py']['before'])

    def test_half_applied_state_resumes_without_overwriting_backup(self):
        name = 'preflight.py'
        backup = self.package / (name + '.before-memory-accounting-20261129')
        backup.write_bytes((self.package / name).read_bytes())
        (self.package / name).write_bytes(fix.decode_payload()[name])
        result = fix.perform(self.package, self.work, True)
        self.assertEqual(result['state'], 'applied')
        self.assertEqual(fix.sha(backup.read_bytes()), fix.PAYLOAD[name]['before'])

    def test_jobs_or_lock_refuse_update(self):
        (self.work / 'jobs' / 'sample').mkdir(parents=True)
        with self.assertRaisesRegex(RuntimeError, 'Existing generation jobs'):
            fix.perform(self.package, self.work, True)
        (self.work / 'jobs' / 'sample').rmdir()
        (self.work / '.controller.lock').write_text('active')
        with self.assertRaisesRegex(RuntimeError, 'Controller active'):
            fix.perform(self.package, self.work, True)
        self.assertEqual(len(list(self.package.iterdir())), 2)

    def test_conflicting_backup_retained_and_no_update(self):
        backup = self.package / 'preflight.py.before-memory-accounting-20261129'
        backup.write_text('unrelated')
        with self.assertRaisesRegex(RuntimeError, 'backup differs'):
            fix.perform(self.package, self.work, True)
        self.assertEqual(backup.read_text(), 'unrelated')
        self.assertEqual(fix.sha((self.package / 'preflight.py').read_bytes()), fix.PAYLOAD['preflight.py']['before'])


if __name__ == '__main__':
    unittest.main()
