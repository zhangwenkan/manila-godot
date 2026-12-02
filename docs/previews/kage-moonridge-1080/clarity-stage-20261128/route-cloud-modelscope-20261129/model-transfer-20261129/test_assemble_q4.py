import contextlib
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import assemble_q4 as target


class AssemblyChecks(unittest.TestCase):
    def fixture(self, directory):
        data = b'GGUF-test-data'
        parts = []
        for index, start in enumerate(range(0, len(data), 8), 1):
            part = data[start:start + 8]
            name = f'kage-q4.part{index:03d}'
            (directory / name).write_bytes(part)
            parts.append({'name': name, 'bytes': len(part), 'sha256': hashlib.sha256(part).hexdigest()})
        sha = hashlib.sha256(data).hexdigest()
        (directory / 'q4-parts.json').write_text(json.dumps({'bytes': len(data), 'sha256': sha, 'parts': parts}))
        return data, sha

    def test_correct_parts_and_idempotent_verified_output(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data, sha = self.fixture(root)
            output = root / 'out/model.gguf'
            with patch.multiple(target, SIZE=len(data), SHA=sha, CHUNK_SIZE=8), contextlib.redirect_stdout(io.StringIO()):
                target.assemble(root, output)
                target.assemble(root, output)
            self.assertEqual(output.read_bytes(), data)
            self.assertTrue((root / 'kage-q4.part001').is_file())
            self.assertFalse(output.with_name(output.name + '.assembling').exists())

    def test_corrupt_part_never_publishes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data, sha = self.fixture(root)
            (root / 'kage-q4.part001').write_bytes(b'XXXXXXXX')
            output = root / 'out/model.gguf'
            with patch.multiple(target, SIZE=len(data), SHA=sha, CHUNK_SIZE=8):
                with self.assertRaisesRegex(RuntimeError, 'Part SHA256 mismatch'):
                    target.assemble(root, output)
            self.assertFalse(output.exists())

    def test_existing_different_model_not_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data, sha = self.fixture(root)
            output = root / 'model.gguf'
            output.write_bytes(b'original')
            with patch.multiple(target, SIZE=len(data), SHA=sha, CHUNK_SIZE=8):
                with self.assertRaisesRegex(RuntimeError, 'no overwrite'):
                    target.assemble(root, output)
            self.assertEqual(output.read_bytes(), b'original')

    def test_missing_part_before_output_creation(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data, sha = self.fixture(root)
            (root / 'kage-q4.part002').unlink()
            output = root / 'out/model.gguf'
            with patch.multiple(target, SIZE=len(data), SHA=sha, CHUNK_SIZE=8):
                with self.assertRaisesRegex(RuntimeError, 'Missing or incomplete'):
                    target.assemble(root, output)
            self.assertFalse(output.parent.exists())


if __name__ == '__main__':
    unittest.main()
