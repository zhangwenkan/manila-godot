#!/usr/bin/env python3
"""Explicit cloud setup/check; defaults to help. Never downloads models or starts a server."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from urllib.parse import urlsplit

import preflight

PACKAGE = Path(__file__).resolve().parent
SOURCES = {
    "ComfyUI": ("https://github.com/Comfy-Org/ComfyUI.git", "2c75dc1b379a59e0880619d029607af5169a62ef"),
    "ComfyUI-GGUF-Loader": ("https://github.com/ChrisColeTech/ComfyUI-GGUF-Loader.git", "109a281b1a49570cb708f8543efea6383baba40a"),
    "ComfyUI-ClipProj": ("https://github.com/nicolab28/ComfyUI-ClipProj.git", "c01ba8fb8f41b4f2094dbd0b185cdc238fb6134c"),
}
CACHE_HASHES = {
    "__init__.py": "f3e7f34a19a3c471cb5ff527c668cb6c8f150f7f4c3e17c3e82bf713a6ddb48f",
    "cache_format.py": "9a303efa22c5f0ccb31570b177f54d065f14a0609106262422d8079a939b4b70",
}
PROTECTED_NAMES = {"torch", "torchvision", "torchaudio", "triton", "pytorch-triton", "pytorch-triton-rocm", "xformers", "flash-attn"}
STACK_PROBE = r'''
import importlib.metadata as m, json, torch
d = {}
for x in m.distributions():
    name = x.metadata.get("Name", "").lower().replace("_", "-").replace(".", "-")
    if name in {"torch", "torchvision", "torchaudio", "triton", "xformers", "flash-attn"} or name.startswith(("nvidia-", "pytorch-triton", "cuda-")):
        d[name] = x.version
print("CLOUD_STACK_JSON=" + json.dumps({"packages": d, "torch_version": torch.__version__,
      "torch_file": torch.__file__, "cuda_version": torch.version.cuda, "hip_version": getattr(torch.version, "hip", None)}))
'''
IMPORT_PROBE = r'''
import asyncio, importlib.util, json, os, pathlib, sys
app = pathlib.Path(sys.argv[1])
with_clipproj = sys.argv[2] == "1"
sys.path.insert(0, str(app))
sys.argv = ["cloud_cpu_node_check", "--cpu", "--disable-api-nodes"]
import comfy.options
comfy.options.enable_args_parsing()
import torch, torchvision, av, PIL, numpy, imageio_ffmpeg
import nodes
async def inspect():
    await nodes.init_public_apis()
    files = ["nodes_context_windows.py", "nodes_audio.py", "nodes_video.py", "nodes_custom_sampler.py", "nodes_lt.py"]
    loaded = {}
    for name in files:
        path = app / "comfy_extras" / name
        loaded[name] = await nodes.load_custom_node(str(path), module_parent="comfy_extras") if path.exists() else False
    for name in ["ComfyUI-GGUF-Loader", "clarity_h3_cache"] + (["ComfyUI-ClipProj"] if with_clipproj else []):
        loaded[name] = await nodes.load_custom_node(str(app / "custom_nodes" / name))
    required = ["UnetLoaderGGUFAdvanced", "RandomNoise", "BasicGuider", "KSamplerSelect", "BasicScheduler",
                "SamplerCustomAdvanced", "LTXVSeparateAVLatent", "SaveLatent", "ClarityLoadH3Encoded",
                "ClaritySaveH3Encoded", "MiniMaxH3ContextWindows", "VAELoader", "LoadLatent", "VAEDecodeAudio",
                "VAEDecode", "CreateVideo", "SaveVideo", "SaveImage", "SaveAudio"]
    if with_clipproj:
        required.extend(["ClipProjLoader", "ClipProjApply"])
    missing = [name for name in required if name not in nodes.NODE_CLASS_MAPPINGS]
    result = {"loaded": loaded, "missing_required": missing, "registered_nodes": sorted(nodes.NODE_CLASS_MAPPINGS),
              "torchvision": torchvision.__version__, "cpu_only": True, "model_loaded": False,
              "ffmpeg": imageio_ffmpeg.get_ffmpeg_exe()}
    print("CLOUD_IMPORT_JSON=" + json.dumps(result))
    return 0 if not missing and all(loaded.values()) else 3
raise SystemExit(asyncio.run(inspect()))
'''


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    sha = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(chunk)
    return sha.hexdigest()


def normalized(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def protected(name):
    name = normalized(name)
    return name in PROTECTED_NAMES or name.startswith(("nvidia-", "pytorch-triton", "cuda-"))


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def run(argv, *, cwd=None, env=None, timeout=None):
    print("+ " + " ".join(map(str, argv)), flush=True)
    subprocess.run(list(map(str, argv)), cwd=cwd, env=env, check=True, timeout=timeout)


def capture(argv, *, cwd=None, env=None, timeout=120):
    return subprocess.check_output(list(map(str, argv)), cwd=cwd, env=env, text=True, timeout=timeout).strip()


def marked_json(text, marker):
    lines = [line[len(marker):] for line in text.splitlines() if line.startswith(marker)]
    require(len(lines) == 1, "Expected one structured probe response: " + marker)
    return json.loads(lines[0])


def stack(python, env=None):
    return marked_json(capture([python, "-B", "-c", STACK_PROBE], env=env), "CLOUD_STACK_JSON=")


def root_path(value):
    root = Path(value).expanduser().resolve()
    workspace = Path("/mnt/workspace").resolve()
    require(sys.platform.startswith("linux"), "Install/check only supports Linux. No changes made.")
    require(root != workspace and workspace in root.parents, "Deployment root must be a child of /mnt/workspace.")
    for relative in (".venv", "ComfyUI", "ComfyUI/custom_nodes", "ComfyUI/models", "run", "run/input", "run/output", "run/jobs", "run/logs", "run/cache"):
        candidate = (root / relative).resolve()
        require(root in candidate.parents, "Managed path escapes deployment root through a symlink: " + relative)
    return root


def environment(root):
    env = os.environ.copy()
    env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8", PYTHONNOUSERSITE="1",
               PIP_DISABLE_PIP_VERSION_CHECK="1", PIP_NO_INPUT="1", PIP_NO_CACHE_DIR="1",
               HF_HUB_DISABLE_TELEMETRY="1", HF_HOME=str(root / "run/cache/huggingface"),
               TORCH_HOME=str(root / "run/cache/torch"), XDG_CACHE_HOME=str(root / "run/cache"))
    # Never inherit a local path override or force a backend the cloud does not have.
    env.pop("PYTHONPATH", None)
    env.pop("PIP_TARGET", None)
    env.pop("PIP_PREFIX", None)
    env.pop("PIP_USER", None)
    return env


@contextmanager
def setup_lock(root):
    path = root / ".setup.lock"
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        os.write(fd, str(os.getpid()).encode())
        yield
    finally:
        os.close(fd)
        path.unlink()


def source_path(root, name):
    return root / "ComfyUI" if name == "ComfyUI" else root / "ComfyUI/custom_nodes" / name


def verify_source(path, expected):
    require((path / ".git").exists(), "Not an intact pinned Git checkout: " + str(path))
    actual = capture(["git", "-C", path, "rev-parse", "HEAD"])
    require(actual == expected, f"Unexpected commit at {path}: {actual}")
    run(["git", "-C", path, "diff", "--exit-code", "HEAD", "--"])
    return actual


def fetch_source(root, name):
    url, commit = SOURCES[name]
    path = source_path(root, name)
    require(root in path.resolve().parents, "Source checkout escapes deployment root.")
    if path.exists():
        require((path / ".git").exists(), "Existing source directory is not this managed checkout: " + str(path))
        require(capture(["git", "-C", path, "remote", "get-url", "origin"]) == url, "Existing checkout has another origin.")
        head = subprocess.run(["git", "-C", str(path), "rev-parse", "--verify", "HEAD"], text=True, capture_output=True)
        if head.returncode == 0:
            verify_source(path, commit)
            return
        require(not [item for item in path.iterdir() if item.name != ".git"], "Incomplete checkout has files; inspect before retrying.")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        run(["git", "init", path])
        run(["git", "-C", path, "remote", "add", "origin", url])
    run(["git", "-C", path, "fetch", "--depth", "1", "origin", commit])
    run(["git", "-C", path, "checkout", "--detach", "FETCH_HEAD"])
    verify_source(path, commit)


def verify_cache(directory):
    require(directory.is_dir(), "Missing packaged cache nodes: " + str(directory))
    for name, sha in CACHE_HASHES.items():
        path = directory / name
        require(path.is_file() and digest(path) == sha, "Cache node SHA256 mismatch: " + str(path))


def validated_wheels(report):
    lines = []
    for entry in report.get("install", []):
        metadata = entry["metadata"]
        name = metadata["name"]
        require(bool(re.fullmatch(r"[A-Za-z0-9_.-]+", name)), "Invalid wheel distribution name.")
        require(not protected(name), "Refusing pip plan that changes inherited CUDA stack: " + name)
        download = entry.get("download_info", {})
        url = download.get("url", "")
        parts = urlsplit(url)
        require(parts.scheme == "https" and parts.path.endswith(".whl") and not parts.username and not parts.password,
                "Only reviewed credential-free HTTPS binary wheels may be installed: " + name)
        sha = download.get("archive_info", {}).get("hashes", {}).get("sha256")
        require(bool(sha and re.fullmatch(r"[0-9a-fA-F]{64}", sha)), "Wheel lacks SHA256: " + name)
        require("\n" not in url and "\r" not in url, "Unsafe wheel URL")
        lines.append(f"{name} @ {url} --hash=sha256:{sha}")
    return lines


def same_stack(before, after):
    require(before == after, "Inherited torch/CUDA package versions or torch import path changed; stop before generation.")


def install(args):
    root = root_path(args.root)
    cache_source = PACKAGE / "custom_nodes/clarity_h3_cache"
    verify_cache(cache_source)
    require(shutil.which("git"), "git is required in the cloud image.")
    before = stack(sys.executable)
    require(before["cuda_version"] and not before["hip_version"], "Run setup with the existing CUDA PyTorch interpreter.")
    require("torchvision" in before["packages"], "The base image must supply a matching torchvision; do not auto-replace torch.")
    state = preflight.collect(args.root, network=False, quota_free_gib=args.quota_free_gib)
    require(state["host_checks_ok"], "Preflight blocked installation: " + "; ".join(state["errors"]))
    root.mkdir(parents=True, exist_ok=True)
    with setup_lock(root):
        for directory in ("run/input", "run/output", "run/jobs", "run/logs", "run/cache"):
            (root / directory).mkdir(parents=True, exist_ok=True)
        logs = root / "run/logs"
        write_json(logs / "setup-state.json", {"time_utc": datetime.now(timezone.utc).isoformat(),
                   "root": str(root), "with_clipproj": args.with_clipproj, "installed": False,
                   "phase": "installing", "node_check_required": True})
        write_json(logs / "setup-preflight.json", state)
        env = environment(root)
        venv = root / ".venv"
        python = venv / "bin/python"
        if not venv.exists():
            run([sys.executable, "-m", "venv", "--system-site-packages", venv], env=env)
        require(python.is_file(), "Incomplete venv; inspect it manually, no automatic deletion.")
        config = (venv / "pyvenv.cfg").read_text(encoding="utf-8")
        require("include-system-site-packages = true" in config, "Existing venv does not inherit system packages.")
        same_stack(before, stack(python, env))
        write_json(logs / "inherited-cuda-stack.json", before)
        for name in ["ComfyUI", "ComfyUI-GGUF-Loader"] + (["ComfyUI-ClipProj"] if args.with_clipproj else []):
            fetch_source(root, name)
        constraints = logs / "inherited-cuda-constraints.txt"
        constraints.write_text("\n".join(f"{name}=={version}" for name, version in sorted(before["packages"].items())) + "\n", encoding="utf-8")
        report_path = logs / "pip-dry-run.json"
        run([python, "-m", "pip", "install", "--dry-run", "--report", report_path, "--only-binary=:all:",
             "--constraint", constraints, "--requirement", PACKAGE / "requirements-cloud.txt"], env=env)
        report = json.loads(report_path.read_text(encoding="utf-8"))
        wheels = validated_wheels(report)
        plan = logs / "reviewed-wheel-install.txt"
        plan.write_text("\n".join(wheels) + "\n", encoding="utf-8")
        if wheels:
            # Reuse the hashed resolver result, without resolving again or touching the base environment.
            run([python, "-m", "pip", "install", "--no-deps", "--require-hashes", "--only-binary=:all:",
                 "--report", logs / "pip-install.json", "--requirement", plan], env=env)
        same_stack(before, stack(python, env))
        cache_target = root / "ComfyUI/custom_nodes/clarity_h3_cache"
        require(root in cache_target.resolve().parents, "Cache node path escapes deployment root.")
        if cache_target.exists():
            verify_cache(cache_target)
        else:
            shutil.copytree(cache_source, cache_target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        verify_cache(cache_target)
        write_json(logs / "setup-state.json", {"time_utc": datetime.now(timezone.utc).isoformat(),
                   "root": str(root), "with_clipproj": args.with_clipproj, "sources": SOURCES,
                   "installed": True, "node_check_required": True, "models_downloaded": False,
                   "server_started": False, "generation_run": False})
        print("Installation finished. Run setup_cloud.py check before downloading models or starting a service.")


def check(args):
    root = root_path(args.root)
    python = root / ".venv/bin/python"
    require(python.is_file(), "No cloud venv at " + str(python))
    state_path = root / "run/logs/setup-state.json"
    require(state_path.is_file(), "No completed setup-state.json; inspect installation failure first.")
    state = json.loads(state_path.read_text(encoding="utf-8"))
    require(state.get("installed") is True, "Previous install did not complete; check setup logs before proceeding.")
    for name in ["ComfyUI", "ComfyUI-GGUF-Loader"] + (["ComfyUI-ClipProj"] if state["with_clipproj"] else []):
        verify_source(source_path(root, name), SOURCES[name][1])
    verify_cache(root / "ComfyUI/custom_nodes/clarity_h3_cache")
    baseline = json.loads((root / "run/logs/inherited-cuda-stack.json").read_text(encoding="utf-8"))
    env = environment(root)
    same_stack(baseline, stack(python, env))
    env.update(CUDA_VISIBLE_DEVICES="", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    result = subprocess.run([str(python), "-B", "-c", IMPORT_PROBE, str(root / "ComfyUI"), "1" if state["with_clipproj"] else "0"],
                            cwd=root / "ComfyUI", env=env, text=True, capture_output=True, timeout=180)
    (root / "run/logs/cpu-node-check.log").write_text(result.stdout + "\n" + result.stderr, encoding="utf-8")
    details = marked_json(result.stdout, "CLOUD_IMPORT_JSON=")
    write_json(root / "run/logs/cpu-node-check.json", {"returncode": result.returncode, **details})
    require(result.returncode == 0, "CPU node import check failed; see run/logs/cpu-node-check.log.")
    state.update(node_check_required=False, node_check_time_utc=datetime.now(timezone.utc).isoformat(),
                 generation_stability_verified=False)
    write_json(state_path, state)
    print(json.dumps(details, ensure_ascii=False, indent=2))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action")
    plan = sub.add_parser("plan", help="Show fixed sources/layout; no network or installation")
    plan.add_argument("--root", default=preflight.DEFAULT_ROOT)
    probe = sub.add_parser("preflight", help="Read-only CUDA/memory/storage checks")
    probe.add_argument("--root", default=preflight.DEFAULT_ROOT)
    probe.add_argument("--network", action="store_true")
    probe.add_argument("--quota-free-gib", type=float)
    installer = sub.add_parser("install", help="Explicitly download pinned source and install H3 wheels into a new/inherited cloud venv")
    installer.add_argument("--root", default=preflight.DEFAULT_ROOT)
    installer.add_argument("--with-clipproj", action="store_true", help="Needed only for re-encoding; cached-F first run does not require it")
    installer.add_argument("--quota-free-gib", type=float)
    verifier = sub.add_parser("check", help="Check fixed sources/CUDA stack and CPU-only node imports; no service or model load")
    verifier.add_argument("--root", default=preflight.DEFAULT_ROOT)
    args = parser.parse_args(argv)
    if args.action is None:
        parser.print_help()
        return 0
    if args.action == "plan":
        print(json.dumps({"root": args.root, "sources": SOURCES, "cache_sha256": CACHE_HASHES,
                          "requirements": str(PACKAGE / "requirements-cloud.txt"), "torch_policy": "inherit and freeze; never install or upgrade",
                          "default_network": False, "default_install": False, "public_port_opened": False}, indent=2))
    elif args.action == "preflight":
        result = preflight.collect(args.root, args.network, args.quota_free_gib)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["host_checks_ok"] else 2
    elif args.action == "install":
        install(args)
    elif args.action == "check":
        check(args)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, ValueError, subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as exc:
        print("BLOCKED: " + str(exc), file=sys.stderr)
        raise SystemExit(2)
