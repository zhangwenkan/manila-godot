#!/usr/bin/env python3
"""Read-only cloud checks. No action, network or torch import on invocation without a subcommand."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from urllib.request import Request, urlopen

GIB = 1024 ** 3
DEFAULT_ROOT = "/mnt/workspace/kage-h3-cloud"
NETWORK_PROBES = {
    "github": "https://api.github.com/repos/Comfy-Org/ComfyUI/git/commits/2c75dc1b379a59e0880619d029607af5169a62ef",
    "huggingface_metadata": "https://huggingface.co/api/models/ChrisColeTech/minimax-h3-turbo-GGUF/revision/490f6dca88bd4ee9aac76a0055e5ee5793a18237",
}
TORCH_PROBE = r'''
import importlib.metadata as m, json, sys
r = {"python": sys.version, "python_version_info": list(sys.version_info[:3]), "executable": sys.executable}
try:
    import torch
    r.update(torch_version=torch.__version__, torch_file=torch.__file__, cuda_version=torch.version.cuda,
             hip_version=getattr(torch.version, "hip", None), cuda_available=torch.cuda.is_available())
    r["devices"] = []
    if r["cuda_available"]:
        for i in range(torch.cuda.device_count()):
            p = torch.cuda.get_device_properties(i)
            free, total = torch.cuda.mem_get_info(i)
            r["devices"].append(dict(index=i, name=p.name, total_bytes=p.total_memory,
                                     free_bytes=free, runtime_total_bytes=total,
                                     capability=list(torch.cuda.get_device_capability(i))))
    r["torchvision"] = m.version("torchvision")
except Exception as e:
    r["error"] = type(e).__name__ + ": " + str(e)
print("CLOUD_PREFLIGHT_JSON=" + json.dumps(r))
'''


def read_text(path):
    try:
        return Path(path).read_text(encoding="utf-8").strip()
    except OSError:
        return None


def command(args, timeout=30):
    try:
        result = subprocess.run(args, text=True, capture_output=True, timeout=timeout, check=False)
        return {"returncode": result.returncode, "stdout": result.stdout[-32768:], "stderr": result.stderr[-8192:]}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"returncode": None, "error": str(exc)}


def parse_meminfo(text):
    result = {}
    for line in text.splitlines():
        key, _, value = line.partition(":")
        words = value.split()
        if words and words[0].isdigit():
            result[key] = int(words[0]) * (1024 if len(words) > 1 and words[1] == "kB" else 1)
    return result


def finite_limit(text):
    if text is None or text == "max":
        return None
    value = int(text)
    if value < 0:
        raise ValueError("Negative cgroup memory limit")
    return value if value < 2 ** 60 else None


def reclaimable_inactive_file(stat_text, used, v2):
    """Estimate a conservative reclaimable portion, never treating all cache as free."""
    result = {"estimated_reclaimable_bytes": 0, "reclaimable_estimate_valid": False,
              "stat_scope": None, "stat_counters": {}, "stat_fallback_reason": None}
    if stat_text is None:
        result["stat_fallback_reason"] = "memory.stat unavailable; raw headroom retained"
        return result
    try:
        counters = {}
        for line in stat_text.splitlines():
            fields = line.split()
            if len(fields) != 2 or fields[0] in counters:
                raise ValueError("malformed or duplicate memory.stat counter")
            counters[fields[0]] = fields[1]
        # Never combine recursive total_* with local-only counters.
        prefix = "" if v2 or not any(k.startswith("total_") for k in counters) else "total_"
        names = ("inactive_file", "dirty", "writeback", "shmem")
        if v2:
            names = ("inactive_file", "file_dirty", "file_writeback", "shmem")
        values = {}
        for name in names:
            key = prefix + name
            raw = counters[key]
            if not raw.isascii() or not raw.isdecimal():
                raise ValueError("invalid memory.stat counter: " + key)
            values[key] = int(raw)
        inactive, dirty, writeback, shmem = values.values()
        result.update(stat_scope="recursive" if v2 or prefix else "local_only",
                      stat_counters=values,
                      estimated_reclaimable_bytes=min(used, max(0, inactive - dirty - writeback - shmem)),
                      reclaimable_estimate_valid=True)
    except (KeyError, ValueError) as exc:
        result["stat_fallback_reason"] = str(exc) + "; raw headroom retained"
    return result


def memory_level(path, v2, cap_raw, used_raw, stat_text):
    result = {"path": str(path), "version": 2 if v2 else 1,
              "limit_bytes": None, "current_bytes": None,
              "headroom_bytes": 0, "available_estimate_bytes": 0,
              "capacity_valid": False}
    try:
        if cap_raw is None or used_raw is None:
            raise ValueError("Missing cgroup memory limit or usage")
        if cap_raw != "max" and (not cap_raw.isascii() or not cap_raw.isdecimal()):
            raise ValueError("Invalid cgroup memory limit")
        if cap_raw == "max" and not v2:
            raise ValueError("Unexpected v1 unlimited marker")
        if not used_raw.isascii() or not used_raw.isdecimal():
            raise ValueError("Invalid cgroup memory usage")
        cap, used = finite_limit(cap_raw), int(used_raw)
        estimate = reclaimable_inactive_file(stat_text, used, v2)
        result.update(estimate)
        # Subtract usage before clamping; over-limit usage is not free headroom.
        raw = None if cap is None else max(0, cap - used)
        available = None if cap is None else min(cap, max(0, cap - used + estimate["estimated_reclaimable_bytes"]))
        result.update(limit_bytes=cap, current_bytes=used, headroom_bytes=raw,
                      available_estimate_bytes=available, capacity_valid=True)
    except ValueError as exc:
        result.update(estimated_reclaimable_bytes=0, reclaimable_estimate_valid=False,
                      capacity_error=str(exc), stat_fallback_reason="Invalid capacity; zero availability retained")
    return result


def parse_mounts(text):
    result = []
    for line in text.splitlines():
        before, sep, after = line.partition(" - ")
        fields, extra = before.split(), after.split()
        if sep and len(fields) >= 5 and len(extra) >= 3:
            unescape = lambda s: s.replace("\\040", " ").replace("\\011", "\t").replace("\\134", "\\")
            result.append({"root": unescape(fields[3]), "mount": unescape(fields[4]),
                           "fstype": extra[0], "source": unescape(extra[1]), "options": extra[2]})
    return result


def cgroup_memory(proc_root=Path("/proc"), sys_root=Path("/sys/fs/cgroup")):
    """Consider finite parent caps too; df/host RAM alone can overstate a container's resources."""
    entries = read_text(proc_root / "self/cgroup") or ""
    mounts = parse_mounts(read_text(proc_root / "self/mountinfo") or "")
    choices = []
    for line in entries.splitlines():
        bits = line.split(":", 2)
        if len(bits) != 3:
            continue
        _, controllers, relative = bits
        for m in mounts:
            v2 = controllers == "" and m["fstype"] == "cgroup2"
            v1 = "memory" in controllers.split(",") and m["fstype"] == "cgroup" and "memory" in m["options"].split(",")
            if not (v2 or v1):
                continue
            mount = Path(m["mount"]).resolve()
            try:
                suffix = Path(relative).relative_to(m["root"])
            except ValueError:
                suffix = Path(relative.lstrip("/"))
            current = (mount / suffix).resolve()
            if current != mount and mount not in current.parents:
                current = mount
            choices.append((current, mount, v2))
    if not choices and (sys_root / "memory.max").exists():
        choices.append((sys_root, sys_root, True))
    levels = []
    for current, mount, v2 in choices:
        while current == mount or mount in current.parents:
            cap_name, used_name = (("memory.max", "memory.current") if v2 else ("memory.limit_in_bytes", "memory.usage_in_bytes"))
            cap_raw, used_raw = read_text(current / cap_name), read_text(current / used_name)
            if cap_raw is not None or used_raw is not None:
                level = memory_level(current, v2, cap_raw, used_raw, read_text(current / "memory.stat"))
                level["events"] = read_text(current / "memory.events") if v2 else None
                levels.append(level)
            if current == mount:
                break
            current = current.parent
    finite = [x["headroom_bytes"] for x in levels if x["headroom_bytes"] is not None]
    estimated = [x["available_estimate_bytes"] for x in levels if x["available_estimate_bytes"] is not None]
    return {"levels": levels, "effective_headroom_bytes": min(finite) if finite else None,
            "effective_available_bytes": min(estimated) if estimated else None,
            "availability_is_estimate": True,
            "note": "Raw headroom is retained. Availability estimates only inactive file pages minus dirty, writeback and shmem; missing/invalid counters add no reclaimable memory. This is not a peak-memory guarantee."}


def torch_info(python=sys.executable):
    result = command([str(python), "-B", "-c", TORCH_PROBE], timeout=60)
    for line in result.get("stdout", "").splitlines():
        if line.startswith("CLOUD_PREFLIGHT_JSON="):
            info = json.loads(line.partition("=")[2])
            info["probe_returncode"] = result["returncode"]
            return info
    return {"error": "Torch probe did not return structured data", "process": result}


def network_probe(url):
    # Only metadata endpoints; body read is capped even if a server ignores Range.
    try:
        request = Request(url, headers={"User-Agent": "KageCloudPreflight/1.0", "Range": "bytes=0-8191"})
        with urlopen(request, timeout=15) as response:
            body = response.read(8192)
            return {"ok": 200 <= response.status < 300, "status": response.status,
                    "bytes_read": len(body), "url": url,
                    "note": "Metadata reachability only; this does not prove multi-GB model/CDN transfer."}
    except Exception as exc:
        return {"ok": False, "url": url, "error": type(exc).__name__ + ": " + str(exc)}


def storage_info(root, quota_free_gib=None):
    target = Path(root).expanduser().resolve()
    existing = target
    while not existing.exists() and existing != existing.parent:
        existing = existing.parent
    usage = shutil.disk_usage(existing)
    mounts = parse_mounts(read_text("/proc/self/mountinfo") or "")
    matching = [m for m in mounts if target == Path(m["mount"]) or Path(m["mount"]) in target.parents]
    mount = max(matching, key=lambda m: len(m["mount"])) if matching else None
    quota = command(["quota", "-sp"], timeout=10) if shutil.which("quota") else {"available": False}
    declared = int(quota_free_gib * GIB) if quota_free_gib is not None else None
    return {"root": str(target), "existing_ancestor": str(existing), "mount": mount,
            "filesystem_total_bytes": usage.total, "filesystem_available_bytes": usage.free,
            "filesystem_capacity_is_not_personal_quota": True,
            "quota_command": quota, "personal_quota_free_bytes": declared,
            "personal_quota_source": "operator_supplied" if declared is not None else "unknown",
            "effective_known_free_bytes": min(usage.free, declared) if declared is not None else None,
            "note": "A shared NAS showing 1 PB does not establish your account quota. No write test performed."}


def collect(root=DEFAULT_ROOT, network=False, quota_free_gib=None, python=sys.executable):
    if quota_free_gib is not None and (not math.isfinite(quota_free_gib) or quota_free_gib < 0):
        raise ValueError("Personal free quota must be a finite, non-negative GiB number.")
    memory = parse_meminfo(read_text("/proc/meminfo") or "")
    cgroup = cgroup_memory()
    candidates = [x for x in (memory.get("MemAvailable"), cgroup["effective_available_bytes"]) if x is not None]
    available = min(candidates) if candidates else None
    torch = torch_info(python)
    storage = storage_info(root, quota_free_gib)
    errors, warnings = [], []
    if platform.system() != "Linux":
        errors.append("This deployment is Linux only.")
    if tuple(torch.get("python_version_info", (0, 0))) < (3, 12):
        errors.append("Pinned original numpy/scipy/av versions require Python >= 3.12; review dependencies before using an older image.")
    if not torch.get("cuda_available") or not torch.get("cuda_version") or torch.get("hip_version") or torch.get("error"):
        errors.append("A working inherited NVIDIA CUDA PyTorch + torchvision is required.")
    devices = torch.get("devices", [])
    if devices and max(x["total_bytes"] for x in devices) < 20 * GIB:
        errors.append("Less than 20 GiB device VRAM: review this A10 baseline before installing.")
    if available is None or available < 8 * GIB:
        errors.append("Effective available RAM is unknown or below the 8 GiB setup floor.")
    elif available < 20 * GIB:
        warnings.append("Less than 20 GiB effective available RAM; stage memory needs still require a real smoke test.")
    if storage["personal_quota_source"] == "unknown":
        warnings.append("Personal persistent-storage quota is not verified; filesystem df is not sufficient.")
    if storage["filesystem_available_bytes"] < 5 * GIB:
        errors.append("Filesystem reports less than 5 GiB free for environment setup.")
    if quota_free_gib is not None and quota_free_gib < 5:
        errors.append("Declared personal quota has less than 5 GiB free for setup.")
    probes = {name: network_probe(url) for name, url in NETWORK_PROBES.items()} if network else {}
    if any(not result["ok"] for result in probes.values()):
        warnings.append("Some metadata endpoints are unreachable; downloads are not ready.")
    return {"time_utc": datetime.now(timezone.utc).isoformat(), "action": "preflight", "read_only": True,
            "python": sys.version, "platform": platform.platform(), "host_meminfo_bytes": memory,
            "cgroup": cgroup, "effective_available_ram_bytes": available, "torch": torch,
            "nvidia_smi": command(["nvidia-smi", "--query-gpu=name,memory.total,memory.free,driver_version", "--format=csv,noheader,nounits"]),
            "storage": storage, "network": probes, "errors": errors, "warnings": warnings,
            "host_checks_ok": not errors, "generation_stability_verified": False,
            "large_model_download_ready": False,
            "download_readiness_note": "Metadata probes cannot prove model CDN transfer or sufficient model+environment+output quota; model downloader must check its exact plan."}


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action")
    check = sub.add_parser("preflight", help="Read hardware and limits; no model loading or file writes unless --out is given")
    check.add_argument("--root", default=DEFAULT_ROOT)
    check.add_argument("--network", action="store_true", help="Allow two small GitHub/HF metadata GET requests")
    check.add_argument("--quota-free-gib", type=float, help="Actual account free quota from the platform; never copy NAS df capacity")
    check.add_argument("--out", type=Path)
    return p


def main(argv=None):
    p = parser()
    args = p.parse_args(argv)
    if args.action is None:
        p.print_help()
        return 0
    if args.quota_free_gib is not None and (not math.isfinite(args.quota_free_gib) or args.quota_free_gib < 0):
        p.error("--quota-free-gib must be finite and non-negative")
    result = collect(args.root, args.network, args.quota_free_gib)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    print(text)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
    return 0 if result["host_checks_ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
