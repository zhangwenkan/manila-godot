import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

SPEC = importlib.util.spec_from_file_location('compact', Path(__file__).with_name('finish_cloud_compact.py'))
compact = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(compact)


class FinishTests(unittest.TestCase):
    def case(self, sample='success', submit='submitted', monitor='success', duplicate=False, correct_id=True):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        (root / 'run/logs').mkdir(parents=True)
        (root / 'run/jobs/sample').mkdir(parents=True)
        (root / 'run/jobs/sample/job.json').write_text(json.dumps({'prompt_id': '474ceaad-a4eb-4153-9217-0e881aa9caed' if correct_id else 'another'}))
        self.calls = []
        def require(ok, msg):
            if not ok:
                raise RuntimeError(msg)
        def status(stage):
            self.calls.append('audit')
            return {'stage': stage, 'state': sample}
        def decode():
            self.calls.append('decode')
            require(not duplicate, 'Stage already has a job')
            return {'stage': 'decode', 'state': submit}
        def watch(stage, interval):
            self.assertEqual(interval, 5)
            self.calls.append('monitor')
            for _ in range(10):
                c.emit({'stage': stage, 'state': 'running', 'resources': {'available_ram_gib': 12.42}})
            c.emit({'stage': stage, 'state': monitor})
            return {'stage': stage, 'state': monitor}
        def export(runner):
            self.calls.append('export')
            return {'state': 'technical_export_success_visual_review_pending'}
        c = SimpleNamespace(DEFAULT_ROOT=root, read=lambda p: json.loads(p.read_text()), require=require,
                            Runner=lambda *a: SimpleNamespace(status=status, decode=decode, monitor=watch), export=export)
        return c

    def test_success_only_exports_after_audit_and_decode(self):
        c = self.case()
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            compact.finish(c)
        self.assertEqual(self.calls, ['audit', 'decode', 'monitor', 'export'])
        self.assertEqual(output.getvalue().count('"running"'), 1)
        log = next((c.DEFAULT_ROOT / 'run/logs').glob('*.jsonl')).read_text()
        self.assertEqual(log.count('"running"'), 10)

    def test_failed_sample_audit_does_not_submit(self):
        c = self.case(sample='completed_unverified')
        with self.assertRaisesRegex(RuntimeError, 'Sample audit'):
            compact.finish(c)
        self.assertEqual(self.calls, ['audit'])

    def test_unknown_submission_does_not_retry(self):
        c = self.case(submit='submission_unknown')
        with self.assertRaisesRegex(RuntimeError, 'not confirmed'):
            compact.finish(c)
        self.assertEqual(self.calls, ['audit', 'decode'])

    def test_guard_or_missing_or_failed_decode_does_not_export(self):
        for state in ('resource_guard_requested', 'missing_from_queue_and_history', 'completed_unverified', 'error', 'interrupted'):
            with self.subTest(state=state):
                c = self.case(monitor=state)
                with self.assertRaisesRegex(RuntimeError, 'Decode not technically'):
                    compact.finish(c)
                self.assertNotIn('export', self.calls)

    def test_existing_decode_job_not_resubmitted(self):
        c = self.case(duplicate=True)
        with self.assertRaisesRegex(RuntimeError, 'already has'):
            compact.finish(c)
        self.assertEqual(self.calls, ['audit', 'decode'])

    def test_wrong_sample_id_refused(self):
        c = self.case(correct_id=False)
        with self.assertRaisesRegex(RuntimeError, 'Unexpected sample'):
            compact.finish(c)
        self.assertEqual(self.calls, [])


if __name__ == '__main__':
    unittest.main()
