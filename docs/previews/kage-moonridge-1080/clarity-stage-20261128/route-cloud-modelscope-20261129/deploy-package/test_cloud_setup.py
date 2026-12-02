"""CPU/std-library only tests. No torch import, network, package installation or cloud access."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import preflight
import setup_cloud as setup


def wheel(name="safetensors", url="https://files.pythonhosted.org/example.whl", sha="a" * 64):
    return {"metadata": {"name": name, "version": "0.8.0"},
            "download_info": {"url": url, "archive_info": {"hashes": {"sha256": sha}}}}


class SetupTests(unittest.TestCase):
    def test_default_has_no_action(self):
        with patch.object(preflight, "collect", side_effect=AssertionError("probe executed")), \
             patch.object(setup, "install", side_effect=AssertionError("install executed")), \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(setup.main([]), 0)
            self.assertEqual(preflight.main([]), 0)

    def test_plan_has_no_network_or_torch(self):
        with patch.object(setup, "stack", side_effect=AssertionError("torch probe")), \
             patch.object(setup, "run", side_effect=AssertionError("child process")), \
             contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(setup.main(["plan"]), 0)
        self.assertFalse(json.loads(output.getvalue())["default_install"])

    def test_backend_replacements_rejected(self):
        for name in ("torch", "TorchVision", "torchaudio", "triton", "pytorch_triton_cuda", "nvidia-cuda-runtime-cu13", "cuda-bindings", "xformers", "flash_attn"):
            with self.subTest(name=name), self.assertRaisesRegex(RuntimeError, "inherited CUDA"):
                setup.validated_wheels({"install": [wheel(name)]})

    def test_hashed_binary_plan(self):
        result = setup.validated_wheels({"install": [wheel()]})
        self.assertEqual(result, ["safetensors @ https://files.pythonhosted.org/example.whl --hash=sha256:" + "a" * 64])
        self.assertEqual(setup.validated_wheels({"install": []}), [])

    def test_no_sdists_or_plain_http_or_credentials(self):
        for url in ("https://example.com/package.tar.gz", "http://example.com/package.whl", "https://user:secret@example.com/a.whl"):
            with self.subTest(url=url), self.assertRaises(RuntimeError):
                setup.validated_wheels({"install": [wheel(url=url)]})

    def test_hash_mandatory(self):
        for sha in (None, "bad", "z" * 64):
            with self.subTest(sha=sha), self.assertRaisesRegex(RuntimeError, "SHA256"):
                setup.validated_wheels({"install": [wheel(sha=sha)]})

    def test_stack_import_path_change_rejected(self):
        setup.same_stack({"torch_file": "/base/torch.py"}, {"torch_file": "/base/torch.py"})
        with self.assertRaises(RuntimeError):
            setup.same_stack({"torch_file": "/base/torch.py"}, {"torch_file": "/venv/torch.py"})

    def test_cache_tamper_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "__init__.py").write_text("modified", encoding="utf-8")
            (path / "cache_format.py").write_text("modified", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "SHA256 mismatch"):
                setup.verify_cache(path)

    def test_embedded_probes_parse(self):
        for name in ("STACK_PROBE", "IMPORT_PROBE"):
            compile(getattr(setup, name), name, "exec")
        compile(preflight.TORCH_PROBE, "TORCH_PROBE", "exec")

    def test_check_hides_gpu_and_uses_cpu(self):
        self.assertIn('"--cpu"', setup.IMPORT_PROBE)
        self.assertIn('"MiniMaxH3ContextWindows"', setup.IMPORT_PROBE)
        self.assertIn('"LTXVSeparateAVLatent"', setup.IMPORT_PROBE)

    def test_memory_units(self):
        self.assertEqual(preflight.parse_meminfo("MemTotal: 123 kB\nMemAvailable: 9 kB\n"),
                         {"MemTotal": 123 * 1024, "MemAvailable": 9 * 1024})

    def test_finite_cgroup_limits(self):
        self.assertIsNone(preflight.finite_limit("max"))
        self.assertIsNone(preflight.finite_limit(str(2 ** 63 - 4096)))
        self.assertEqual(preflight.finite_limit("4096"), 4096)

    def test_cgroup_parent_limit_is_respected(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            proc = base / "proc"
            (proc / "self").mkdir(parents=True)
            cgroup = base / "cgroup"
            child = cgroup / "child"
            child.mkdir(parents=True)
            (cgroup / "memory.max").write_text("1000")
            (cgroup / "memory.current").write_text("900")
            (child / "memory.max").write_text("max")
            (child / "memory.current").write_text("20")
            (proc / "self/cgroup").write_text("0::/child\n")
            mount_string = cgroup.as_posix().replace(" ", "\\040")
            (proc / "self/mountinfo").write_text(f"1 0 0:1 / {mount_string} rw - cgroup2 cgroup rw\n")
            result = preflight.cgroup_memory(proc)
            self.assertEqual(result["effective_headroom_bytes"], 100)
            self.assertEqual(len(result["levels"]), 2)

    def test_shared_filesystem_not_mistaken_for_quota(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(preflight.shutil, "which", return_value=None):
            result = preflight.storage_info(tmp)
        self.assertEqual(result["personal_quota_source"], "unknown")
        self.assertIsNone(result["effective_known_free_bytes"])
        self.assertTrue(result["filesystem_capacity_is_not_personal_quota"])

    def test_network_read_is_bounded(self):
        class Response:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self, count):
                self.count = count
                return b"x" * count
        response = Response()
        with patch.object(preflight, "urlopen", return_value=response):
            result = preflight.network_probe("https://example.com/metadata")
        self.assertEqual(response.count, 8192)
        self.assertEqual(result["bytes_read"], 8192)

    def test_invalid_quota_fails_before_probe(self):
        with patch.object(preflight, "torch_info", side_effect=AssertionError("torch called")):
            for quota in (float("nan"), float("inf"), -1):
                with self.subTest(quota=quota), self.assertRaises(ValueError):
                    preflight.collect(quota_free_gib=quota)


if __name__ == "__main__":
    unittest.main(verbosity=2)
