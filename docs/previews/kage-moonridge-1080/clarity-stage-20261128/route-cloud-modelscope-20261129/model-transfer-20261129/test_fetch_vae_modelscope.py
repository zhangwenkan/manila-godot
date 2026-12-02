import contextlib
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import fetch_vae_modelscope as fetch


class Response(io.BytesIO):
    def __init__(self, body, model, start=0, status=None, headers=None):
        super().__init__(body)
        self.url = model['url']
        self.status = status or (206 if start else 200)
        self.headers = {'Content-Length': str(model['bytes'] - start),
                        'Content-Type': 'application/octet-stream'}
        if start:
            self.headers['Content-Range'] = f'bytes {start}-{model["bytes"] - 1}/{model["bytes"]}'
        if headers:
            self.headers.update(headers)

    def geturl(self):
        return self.url

    def getcode(self):
        return self.status


class Opener:
    def __init__(self, response):
        self.response = response
        self.requests = []

    def open(self, request, timeout):
        self.requests.append(request)
        return self.response


class Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.body = b'0123456789abcdef' * 40
        self.model = dict(fetch.MODELS[0], bytes=len(self.body),
                          sha256=hashlib.sha256(self.body).hexdigest())
        self.output = contextlib.redirect_stdout(io.StringIO())
        self.output.__enter__()

    def tearDown(self):
        self.output.__exit__(None, None, None)
        self.temp.cleanup()

    def partial(self, body):
        target, part, meta = fetch.paths_for(self.root, self.model)
        target.parent.mkdir(parents=True, exist_ok=True)
        part.write_bytes(body)
        meta.write_text(json.dumps(fetch.partial_identity(self.model)), encoding='utf-8')
        return target, part, meta

    def test_help_is_no_io(self):
        with patch.object(fetch, 'load_models', side_effect=AssertionError('unexpected IO')):
            self.assertEqual(fetch.main([]), 0)

    def test_constants_are_exact_two_fixed_sources(self):
        self.assertEqual(len(fetch.MODELS), 2)
        self.assertEqual(sum(m['bytes'] for m in fetch.MODELS), 3416319992)
        self.assertIn('28f23183b0ec49739a0c01184f04384e5470042e', fetch.MODELS[0]['url'])
        self.assertIn('dcdcca14e93e72d8cba0b6312771cf0779e85cc1', fetch.MODELS[1]['url'])
        self.assertEqual(fetch.MODELS[0]['sha256'], '52a2c8c73583c86e4f41cdcce3a6ad0ea562987bc0bf3d60a0cef5f5c8e60c0e')
        self.assertEqual(fetch.MODELS[1]['sha256'], '8e505d95dd1561d47abd43d4238fd40d9bb1ae9e147ed0a4cba778d76ae4db48')

    def test_plan_no_writes(self):
        missing = self.root / 'new'
        result = fetch.plan([self.model], missing)
        self.assertFalse(missing.exists())
        self.assertEqual(result['remaining_download_bytes'], len(self.body))

    def test_verify_never_promotes_or_networks(self):
        target, part, meta = self.partial(self.body)
        with patch.object(fetch, 'load_models', return_value=[self.model]), \
                patch.object(fetch, 'make_opener', side_effect=AssertionError('network')), \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(fetch.main(['verify', '--root', str(self.root)]), 1)
        self.assertTrue(part.exists())
        self.assertFalse(target.exists())

    def test_full_download_hash_and_publish(self):
        opener = Opener(Response(self.body, self.model))
        fetch.download_one(self.model, self.root, opener)
        target, part, meta = fetch.paths_for(self.root, self.model)
        self.assertEqual(target.read_bytes(), self.body)
        self.assertFalse(part.exists())
        self.assertFalse(meta.exists())

    def test_correct_resume(self):
        target, part, meta = self.partial(self.body[:17])
        opener = Opener(Response(self.body[17:], self.model, start=17))
        fetch.download_one(self.model, self.root, opener)
        self.assertEqual(opener.requests[0].get_header('Range'), 'bytes=17-')
        self.assertEqual(target.read_bytes(), self.body)

    def test_ignored_resume_preserves_partial(self):
        target, part, meta = self.partial(self.body[:17])
        opener = Opener(Response(self.body, self.model, status=200))
        with self.assertRaises(fetch.FetchError):
            fetch.download_one(self.model, self.root, opener)
        self.assertEqual(part.read_bytes(), self.body[:17])
        self.assertFalse(target.exists())

    def test_wrong_range_preserves_partial(self):
        target, part, meta = self.partial(self.body[:17])
        opener = Opener(Response(self.body[17:], self.model, start=17,
                                headers={'Content-Range': f'bytes 18-639/{len(self.body)}'}))
        with self.assertRaises(fetch.FetchError):
            fetch.download_one(self.model, self.root, opener)
        self.assertEqual(part.read_bytes(), self.body[:17])

    def test_short_response_retained(self):
        opener = Opener(Response(self.body[:100], self.model))
        with self.assertRaises(fetch.FetchError):
            fetch.download_one(self.model, self.root, opener)
        target, part, meta = fetch.paths_for(self.root, self.model)
        self.assertEqual(part.read_bytes(), self.body[:100])
        self.assertFalse(target.exists())

    def test_wrong_hash_never_published(self):
        wrong = b'x' * len(self.body)
        with self.assertRaises(fetch.FetchError):
            fetch.download_one(self.model, self.root, Opener(Response(wrong, self.model)))
        target, part, meta = fetch.paths_for(self.root, self.model)
        self.assertFalse(target.exists())
        self.assertEqual(part.read_bytes(), wrong)

    def test_existing_wrong_final_not_overwritten(self):
        target, part, meta = fetch.paths_for(self.root, self.model)
        target.parent.mkdir()
        target.write_bytes(b'x' * len(self.body))
        opener = Opener(Response(self.body, self.model))
        with self.assertRaises(fetch.FetchError):
            fetch.download_one(self.model, self.root, opener)
        self.assertEqual(opener.requests, [])
        self.assertEqual(target.read_bytes(), b'x' * len(self.body))

    def test_complete_partial_publishes_without_network(self):
        target, part, meta = self.partial(self.body)
        opener = Opener(None)
        fetch.download_one(self.model, self.root, opener)
        self.assertEqual(opener.requests, [])
        self.assertEqual(target.read_bytes(), self.body)

    def test_final_appears_never_overwritten(self):
        target, part, meta = self.partial(self.body)
        target.write_bytes(b'other')
        with self.assertRaises(fetch.FetchError):
            fetch.publish_verified(part, target, self.model)
        self.assertEqual(target.read_bytes(), b'other')
        self.assertTrue(part.exists())

    def test_html_rejected(self):
        opener = Opener(Response(b'ignored', self.model, headers={'Content-Type': 'text/html'}))
        with self.assertRaises(fetch.FetchError):
            fetch.download_one(self.model, self.root, opener)
        target, part, meta = fetch.paths_for(self.root, self.model)
        self.assertFalse(target.exists())
        self.assertFalse(part.exists())

    def test_provenance_required(self):
        target, part, meta = self.partial(self.body[:5])
        meta.write_text('{}', encoding='utf-8')
        with self.assertRaises(fetch.FetchError):
            fetch.download_one(self.model, self.root, Opener(None))
        self.assertEqual(part.read_bytes(), self.body[:5])


if __name__ == '__main__':
    unittest.main(verbosity=2)
