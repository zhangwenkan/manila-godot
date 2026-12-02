"""CPU only: tiny local fixtures and fake HTTP responses, no sockets or GPU."""
import contextlib
from email.message import Message
import hashlib
from http.client import IncompleteRead
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from urllib.request import Request

import fetch_models as fetch


class Response(io.BytesIO):
    def __init__(self, data, status=200, headers=None,
                 url='https://cas-bridge.xethub.hf.co/official-object'):
        super().__init__(data)
        self.status = status
        self.headers = Message()
        for key, value in (headers or {'Content-Length': str(len(data)),
                                     'Content-Type': 'application/octet-stream'}).items():
            self.headers[key] = value
        self.url = url

    def getcode(self):
        return self.status

    def geturl(self):
        return self.url


class FetchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / 'models'
        self.data = b'GGUF' + bytes(range(128)) * 3
        self.model = {'path': 'unet/test.gguf', 'bytes': len(self.data),
                      'sha256': hashlib.sha256(self.data).hexdigest(),
                      'url': 'https://huggingface.co/owner/model/resolve/pinned/test.gguf'}
        self.capacity = patch.object(fetch, 'filesystem_free', return_value=100 * fetch.GIB)
        self.capacity.start()
        self.quiet = contextlib.redirect_stdout(io.StringIO())
        self.quiet.__enter__()

    def tearDown(self):
        self.quiet.__exit__(None, None, None)
        self.capacity.stop()
        self.temp.cleanup()

    def partial(self, size):
        target, part, metadata = fetch.paths_for(self.root, self.model)
        part.parent.mkdir(parents=True)
        part.write_bytes(self.data[:size])
        metadata.write_text(json.dumps(fetch.partial_identity(self.model)), encoding='utf-8')
        return target, part, metadata

    def run_download(self, response=None, quota='7', opener=None):
        opener = opener or Mock()
        if response is not None:
            opener.open.return_value = response
        result = fetch.download([self.model], self.root, quota, opener=opener)
        return result, opener

    def test_default_help_no_manifest_no_network_no_writes(self):
        with patch.object(fetch, 'make_opener', side_effect=AssertionError('network')) as net, \
             patch.object(fetch, 'load_models', side_effect=AssertionError('manifest')):
            self.assertEqual(fetch.main([]), 0)
        net.assert_not_called()
        self.assertFalse(self.root.exists())

    def test_plan_is_read_only_and_reports_real_remaining_plus_reserve(self):
        target, part, metadata = self.partial(100)
        before = (part.read_bytes(), metadata.read_bytes())
        with patch.object(fetch, 'make_opener', side_effect=AssertionError('network')):
            report = fetch.plan([self.model], self.root)
        self.assertEqual(report['remaining_download_bytes'], len(self.data) - 100)
        self.assertEqual(report['reserve_bytes'], 6 * fetch.GIB)
        self.assertEqual(before, (part.read_bytes(), metadata.read_bytes()))
        self.assertFalse(target.exists())

    def test_full_download_verifies_and_publishes(self):
        result, opener = self.run_download(Response(self.data))
        target, part, metadata = fetch.paths_for(self.root, self.model)
        self.assertEqual(target.read_bytes(), self.data)
        self.assertFalse(part.exists())
        self.assertFalse(metadata.exists())
        self.assertEqual(result['models'][0]['state'], 'verified')
        request = opener.open.call_args.args[0]
        self.assertEqual(request.get_header('Accept-encoding'), 'identity')
        self.assertIsNone(request.get_header('Authorization'))
        self.assertFalse((self.root / '.fetch-models.lock').exists())

    def test_resume_validates_exact_content_range(self):
        target, part, _ = self.partial(100)
        response = Response(self.data[100:], status=206, headers={
            'Content-Length': str(len(self.data) - 100),
            'Content-Range': f'bytes 100-{len(self.data)-1}/{len(self.data)}'})
        _, opener = self.run_download(response)
        self.assertEqual(opener.open.call_args.args[0].get_header('Range'), 'bytes=100-')
        self.assertEqual(target.read_bytes(), self.data)
        self.assertFalse(part.exists())

    def test_resume_ignored_range_does_not_append_or_restart(self):
        target, part, _ = self.partial(100)
        with self.assertRaises(fetch.FetchError):
            self.run_download(Response(self.data))
        self.assertEqual(part.read_bytes(), self.data[:100])
        self.assertFalse(target.exists())

    def test_wrong_range_offset_end_or_total_rejected(self):
        target, part, _ = self.partial(100)
        for content_range in ('bytes 0-387/388', 'bytes 100-386/388',
                              'bytes 100-387/389', 'bytes 100-387/*', ''):
            with self.subTest(content_range=content_range), self.assertRaises(fetch.FetchError):
                self.run_download(Response(self.data[100:], status=206, headers={
                    'Content-Length': str(len(self.data)-100), 'Content-Range': content_range}))
            self.assertEqual(part.read_bytes(), self.data[:100])
        self.assertFalse(target.exists())

    def test_wrong_content_length_rejected_before_write(self):
        with self.assertRaises(fetch.FetchError):
            self.run_download(Response(self.data, headers={'Content-Length': '100'}))
        target, part, _ = fetch.paths_for(self.root, self.model)
        self.assertFalse(target.exists())
        self.assertFalse(part.exists())

    def test_missing_content_length_is_not_silently_accepted(self):
        with self.assertRaises(fetch.FetchError):
            self.run_download(Response(self.data, headers={'Content-Type': 'application/octet-stream'}))

    def test_html_content_type_rejected(self):
        with self.assertRaises(fetch.FetchError):
            self.run_download(Response(self.data, headers={
                'Content-Length': str(len(self.data)), 'Content-Type': 'text/html; charset=utf-8'}))
        self.assertFalse(fetch.paths_for(self.root, self.model)[1].exists())

    def test_disguised_html_body_rejected(self):
        body = b'  <!DOCTYPE html>' + b'x' * (len(self.data) - 17)
        self.assertEqual(len(body), len(self.data))
        with self.assertRaises(fetch.FetchError):
            self.run_download(Response(body))
        target, part, _ = fetch.paths_for(self.root, self.model)
        self.assertFalse(target.exists())
        self.assertEqual(part.stat().st_size, 0)

    def test_compressed_transfer_rejected(self):
        with self.assertRaises(fetch.FetchError):
            self.run_download(Response(self.data, headers={
                'Content-Length': str(len(self.data)), 'Content-Encoding': 'gzip'}))

    def test_sha_failure_does_not_publish_or_overwrite(self):
        bad = b'x' * len(self.data)
        with self.assertRaises(fetch.FetchError):
            self.run_download(Response(bad))
        target, part, _ = fetch.paths_for(self.root, self.model)
        self.assertFalse(target.exists())
        self.assertEqual(part.read_bytes(), bad)
        opener = Mock()
        with self.assertRaises(fetch.FetchError):
            self.run_download(opener=opener)
        opener.open.assert_not_called()

    def test_existing_verified_file_skipped_but_sha_rechecked(self):
        target, _, _ = fetch.paths_for(self.root, self.model)
        target.parent.mkdir(parents=True)
        target.write_bytes(self.data)
        _, opener = self.run_download()
        opener.open.assert_not_called()
        target.write_bytes(b'x' * len(self.data))
        with self.assertRaises(fetch.FetchError):
            self.run_download(opener=opener)
        self.assertEqual(target.read_bytes(), b'x' * len(self.data))
        opener.open.assert_not_called()

    def test_existing_wrong_size_refused_before_network(self):
        target, _, _ = fetch.paths_for(self.root, self.model)
        target.parent.mkdir(parents=True)
        target.write_bytes(b'keep')
        opener = Mock()
        with self.assertRaises(fetch.FetchError):
            self.run_download(opener=opener)
        opener.open.assert_not_called()
        self.assertEqual(target.read_bytes(), b'keep')

    def test_complete_partial_promoted_only_after_full_sha_no_network(self):
        target, part, _ = self.partial(len(self.data))
        _, opener = self.run_download()
        opener.open.assert_not_called()
        self.assertEqual(target.read_bytes(), self.data)
        self.assertFalse(part.exists())

    def test_partial_without_provenance_is_refused(self):
        _, part, metadata = self.partial(100)
        metadata.unlink()
        with self.assertRaises(fetch.FetchError):
            self.run_download()
        self.assertEqual(part.stat().st_size, 100)

    def test_stale_partial_provenance_refused(self):
        _, _, metadata = self.partial(100)
        metadata.write_text('{}', encoding='utf-8')
        with self.assertRaises(fetch.FetchError):
            self.run_download()

    def test_oversize_partial_refused(self):
        _, part, _ = self.partial(100)
        part.write_bytes(self.data + b'x')
        with self.assertRaises(fetch.FetchError):
            self.run_download()

    def test_short_read_preserves_partial_for_manual_resume(self):
        opener = Mock()
        opener.open.return_value = Response(self.data[:100], headers={'Content-Length': str(len(self.data))})
        with self.assertRaises(fetch.FetchError):
            self.run_download(opener=opener)
        opener.open.assert_called_once()
        self.assertEqual(fetch.paths_for(self.root, self.model)[1].read_bytes(), self.data[:100])

    def test_network_error_is_not_retried(self):
        opener = Mock()
        opener.open.side_effect = OSError('simulated outage')
        with self.assertRaises(OSError):
            self.run_download(opener=opener)
        opener.open.assert_called_once()
        self.assertFalse((self.root / '.fetch-models.lock').exists())

    def test_read_exception_retains_completed_chunks_and_no_retry(self):
        response = Response(self.data, headers={'Content-Length': str(len(self.data))})
        response.read = Mock(side_effect=[self.data[:100], IncompleteRead(b'short')])
        opener = Mock()
        opener.open.return_value = response
        with self.assertRaises(IncompleteRead):
            self.run_download(opener=opener)
        opener.open.assert_called_once()
        self.assertEqual(fetch.paths_for(self.root, self.model)[1].read_bytes(), self.data[:100])
        self.assertFalse((self.root / '.fetch-models.lock').exists())

    def test_excess_body_refused_before_oversized_bytes_are_written(self):
        response = Response(self.data + b'x', headers={'Content-Length': str(len(self.data))})
        with self.assertRaises(fetch.FetchError):
            self.run_download(response)
        target, part, _ = fetch.paths_for(self.root, self.model)
        self.assertFalse(target.exists())
        self.assertEqual(part.stat().st_size, 0)

    def test_safe_publish_failure_retains_verified_part(self):
        target, part, _ = self.partial(len(self.data))
        with patch.object(fetch.os, 'link', side_effect=OSError('hardlinks unsupported')), \
             self.assertRaises(fetch.FetchError):
            fetch.publish_verified(part, target, self.model)
        self.assertFalse(target.exists())
        self.assertEqual(part.read_bytes(), self.data)

    def test_insufficient_personal_quota_blocks_despite_large_df(self):
        opener = Mock()
        with self.assertRaises(fetch.FetchError):
            self.run_download(quota='6', opener=opener)
        self.assertFalse(self.root.exists())
        opener.open.assert_not_called()

    def test_exact_remaining_quota_accounts_for_part(self):
        self.partial(100)
        report = fetch.plan([self.model], self.root)
        quota = report['minimum_confirmed_personal_quota_free_gib']
        response = Response(self.data[100:], status=206, headers={
            'Content-Length': str(len(self.data)-100),
            'Content-Range': f'bytes 100-{len(self.data)-1}/{len(self.data)}'})
        self.run_download(response, quota=quota + 0.000001)

    def test_small_df_also_blocks_even_with_personal_quota(self):
        with patch.object(fetch, 'filesystem_free', return_value=1), self.assertRaises(fetch.FetchError):
            self.run_download()
        self.assertFalse(self.root.exists())

    def test_invalid_quota_values_rejected(self):
        for value in ('NaN', 'Infinity', '-1', 'junk'):
            with self.subTest(value=value), self.assertRaises(fetch.FetchError):
                fetch.quota_bytes(value)

    def test_no_overwrite_if_destination_appears_at_publication(self):
        target, part, _ = self.partial(len(self.data))
        target.write_bytes(b'other')
        with self.assertRaises(fetch.FetchError):
            fetch.publish_verified(part, target, self.model)
        self.assertEqual(target.read_bytes(), b'other')
        self.assertTrue(part.exists())

    def test_lock_prevents_second_writer(self):
        self.root.mkdir()
        lock = self.root / '.fetch-models.lock'
        lock.write_text('existing writer', encoding='utf-8')
        opener = Mock()
        with self.assertRaises(fetch.FetchError):
            self.run_download(opener=opener)
        self.assertEqual(lock.read_text(encoding='utf-8'), 'existing writer')
        opener.open.assert_not_called()

    def test_redirects_only_to_reviewed_https_hosts(self):
        allowed = 'https://cdn-lfs-us-1.hf.co/repos/object?X-Amz-Signature=example'
        self.assertEqual(fetch.validate_url(allowed), allowed)
        for url in ('http://huggingface.co/a', 'https://hf-mirror.com/a',
                    'https://huggingface.co.evil.example/a', 'https://huggingface.co@evil.example/a',
                    'https://user:secret@huggingface.co/a', 'https://127.0.0.1/a',
                    'https://huggingface.co:444/a'):
            with self.subTest(url=url), self.assertRaises(fetch.FetchError):
                fetch.OfficialRedirect().redirect_request(
                    Request(self.model['url']), None, 302, 'Found', {}, url)

    def test_final_response_unknown_host_rejected(self):
        with self.assertRaises(fetch.FetchError):
            self.run_download(Response(self.data, url='https://mirror.example/model'))

    def test_path_traversal_rejected(self):
        for path in ('../elsewhere', '/outside', 'x/../../outside', 'x\\outside', 'C:/outside'):
            with self.subTest(path=path), self.assertRaises(fetch.FetchError):
                fetch.paths_for(self.root, {**self.model, 'path': path})

    def test_real_manifest_has_exact_three_cached_models_and_no_prefix(self):
        models = fetch.load_models()
        self.assertEqual({model['path'] for model in models}, fetch.EXPECTED_PATHS)
        self.assertEqual(sum(model['bytes'] for model in models), 14804548536)
        self.assertTrue(all(not model['path'].startswith('models/') for model in models))

    def test_verify_reports_missing_and_never_connects(self):
        with patch.object(fetch, 'load_models', return_value=[self.model]), \
             patch.object(fetch, 'make_opener', side_effect=AssertionError('network')), \
             contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(fetch.main(['verify', '--root', str(self.root)]), 1)
        self.assertFalse(self.root.exists())


if __name__ == '__main__':
    unittest.main()
