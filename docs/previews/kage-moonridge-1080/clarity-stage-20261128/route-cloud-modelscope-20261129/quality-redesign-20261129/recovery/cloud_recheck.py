#!/usr/bin/env python3
"""One short read-only cloud recovery check; only a new recovery report is written.

Standard library only. No model hashing/loading, downloads, service start, POST,
job submission, process termination, package installation or external requests.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import socket
import stat
import subprocess
import sys
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
import uuid

GIB = 1024 ** 3
DEFAULT_ROOT = Path('/mnt/workspace/kage-h3-cloud')
DEFAULT_DEPLOY = Path('/mnt/workspace/kage-h3-deploy')
DEFAULT_OUT = Path('/mnt/workspace/kage-h3-recovery')
JSON_LIMIT = 2 * 1024 ** 2
UUID = re.compile(r'[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}')
SHA = re.compile(r'[0-9a-f]{64}')
MODELS = (
    ('unet/minimax_h3_fl2va_turbo_Q4_K_M.gguf', 11388228544, 'bda3ab221a917b5b6e7ec82011438cf6ed2d1e7ea579cf4f69297c7e3eaa2ba2'),
    ('vae/minimax_h3_video_vae_int8_convrot.safetensors', 2811065184, '52a2c8c73583c86e4f41cdcce3a6ad0ea562987bc0bf3d60a0cef5f5c8e60c0e'),
    ('vae/minimax_h3_audio_vae_fp32.safetensors', 605254808, '8e505d95dd1561d47abd43d4238fd40d9bb1ae9e147ed0a4cba778d76ae4db48'),
)
STATES = {'success', 'completed', 'failed', 'error', 'interrupted', 'execution_interrupted',
          'submitted', 'running', 'pending', 'submission_pending', 'submission_unknown',
          'completed_unverified', 'rejected', 'technical_export_success_visual_review_pending'}


def error_kind(exc):
    # Do not echo arbitrary exception bodies, terminal output, tokens or prompts.
    return {'type': type(exc).__name__, 'errno': getattr(exc, 'errno', None)}


def read_text(path, limit=65536):
    try:
        with Path(path).open('rb') as handle:
            data = handle.read(limit + 1)
        if len(data) > limit:
            return None, 'too_large'
        return data.decode('utf-8-sig'), None
    except (OSError, UnicodeError) as exc:
        return None, error_kind(exc)


def read_json(path):
    text, error = read_text(path, JSON_LIMIT)
    if error:
        return None, error
    try:
        value = json.loads(text)
        return (value, None) if isinstance(value, dict) else (None, 'expected_object')
    except (ValueError, RecursionError) as exc:
        return None, error_kind(exc)


def file_info(path):
    try:
        value = Path(path).stat()
        return {'exists': True, 'regular_file': stat.S_ISREG(value.st_mode),
                'directory': stat.S_ISDIR(value.st_mode), 'bytes': value.st_size,
                'mtime_ns': value.st_mtime_ns}
    except OSError as exc:
        return {'exists': False, 'error': error_kind(exc)}


def valid_uuid(value):
    return value.lower() if isinstance(value, str) and UUID.fullmatch(value) else None


def state_name(value):
    return value if isinstance(value, str) and value in STATES else 'unknown'


def numeric(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def python_probe(path):
    if not path.is_file():
        return {'state': 'missing', 'packages_or_gpu_imported': False}
    try:
        process = subprocess.run([str(path), '-I', '-S', '-B', '-c',
                                  "import sys; print('.'.join(map(str,sys.version_info[:3])))"],
                                 stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=4, check=False)
        version = process.stdout.strip()
        ok = process.returncode == 0 and re.fullmatch(r'\d+\.\d+\.\d+', version) is not None
        return {'state': 'interpreter_runs' if ok else 'probe_failed',
                'version': version if ok else None, 'packages_or_gpu_imported': False}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {'state': 'probe_failed', 'error': error_kind(exc), 'packages_or_gpu_imported': False}


def environment_info(root, deploy):
    config, cfg_error = read_text(root / '.venv/pyvenv.cfg')
    cfg = {}
    for line in (config or '').splitlines():
        key, sep, value = line.partition('=')
        key, value = key.strip(), value.strip()
        if sep and key in ('version', 'include-system-site-packages') and re.fullmatch(r'[0-9A-Za-z. -]{1,40}', value):
            cfg[key] = value
    version, version_error = read_text(root / 'ComfyUI/comfyui_version.py')
    match = re.search(r'''__version__\s*=\s*["']([0-9A-Za-z.+-]{1,40})["']''', version or '')
    return {'root': str(root), 'root_exists': root.is_dir(), 'deploy': str(deploy),
            'deploy_exists': deploy.is_dir(), 'venv_python': file_info(root / '.venv/bin/python'),
            'venv_python_probe': python_probe(root / '.venv/bin/python'),
            'venv_config': cfg, 'venv_config_error': cfg_error,
            'comfy_main': file_info(root / 'ComfyUI/main.py'),
            'comfy_version': match.group(1) if match else None, 'comfy_version_error': version_error,
            'deploy_scripts': {name: file_info(deploy / name) for name in ('setup_cloud.py', 'fetch_models.py', 'run_cloud.py')},
            'python_running_check': sys.version.split()[0],
            'package_imports_or_abi_validated': False}


def model_path_matches(value, relative):
    if not isinstance(value, str):
        return False
    value = value.replace('\\', '/')
    return value == relative or value.endswith('/ComfyUI/models/' + relative)


def receipt_summary(path):
    value, error = read_json(path)
    result = {'path': str(path), 'read_error': error, 'historical_only': True, 'claims': []}
    if value is None:
        return result
    items = value.get('models', [])
    if not isinstance(items, list):
        result['read_error'] = 'invalid_models_list'
        return result
    for relative, size, expected in MODELS:
        for item in items[:100]:
            if not isinstance(item, dict) or not model_path_matches(item.get('path'), relative):
                continue
            digest = item.get('sha256')
            digest = digest if isinstance(digest, str) and SHA.fullmatch(digest) else None
            explicitly_verified = (value.get('complete_files_sha_verified') is True and item.get('state') == 'verified')
            checked_record = isinstance(value.get('checked'), str) and value.get('no_inference_performed') is True
            claim = 'historical_sha_verification_claim' if explicitly_verified or (checked_record and digest) else 'expected_hash_or_unverified_record'
            result['claims'].append({'model': relative, 'claim': claim, 'sha256_recorded': digest,
                                     'recorded_sha_matches_expected': digest == expected if digest else None,
                                     'bytes_recorded': numeric(item.get('bytes', item.get('bytes_present'))),
                                     'current_sha_verified_by_recheck': False})
    return result


def models_info(root, deploy, extra_receipts=()):
    files = []
    for relative, size, digest in MODELS:
        info = file_info(root / 'ComfyUI/models' / relative)
        info.update(path=relative, expected_bytes=size, expected_sha256=digest,
                    size_matches=info.get('regular_file') is True and info.get('bytes') == size,
                    current_sha_verified=False)
        files.append(info)
    # Fixed, shallow candidates only. The original verify CLI may have printed
    # its result without saving a receipt; missing receipts do not imply damage.
    candidates = [root / 'models-verified.json', root / 'model-verification.json',
                  root / 'run/models-verified.json', root / 'run/model-verification.json',
                  root / 'run/check.json', root / 'run/check-live.json',
                  root / 'run/logs/check.json', root / 'run/logs/check-live.json',
                  deploy / 'models-verified.json', deploy / 'model-verification.json',
                  deploy / 'check-live.json', *extra_receipts]
    receipts = []
    for path in dict.fromkeys(map(Path, candidates)):
        receipts.append(receipt_summary(path))
    manifest, manifest_error = read_json(deploy / 'models.json')
    manifest_rows = manifest.get('models', []) if manifest else []
    manifest_matches = isinstance(manifest_rows, list) and all(any(
        isinstance(x, dict) and x.get('path') == relative and x.get('bytes') == size and x.get('sha256') == digest
        for x in manifest_rows) for relative, size, digest in MODELS)
    return {'files': files, 'expected_manifest_matches': manifest_matches, 'manifest_error': manifest_error,
            'receipts': receipts, 'fresh_sha_check_performed': False,
            'note': 'Size and historical receipts are not a fresh content verification. No model bytes were read.'}


def memory_stat(text, used, v2):
    result = {'reclaimable_estimate_bytes': 0, 'reclaimable_estimate_valid': False}
    try:
        counters = {}
        for line in (text or '').splitlines():
            key, value = line.split()
            if key in counters or not value.isascii() or not value.isdecimal():
                raise ValueError()
            counters[key] = int(value)
        prefix = '' if v2 or not any(k.startswith('total_') for k in counters) else 'total_'
        names = ('inactive_file', 'file_dirty', 'file_writeback', 'shmem') if v2 else ('inactive_file', 'dirty', 'writeback', 'shmem')
        chosen = {prefix + name: counters[prefix + name] for name in names}
        inactive, dirty, writeback, shmem = chosen.values()
        result.update(reclaimable_estimate_bytes=min(used, max(0, inactive-dirty-writeback-shmem)),
                      reclaimable_estimate_valid=True, counters=chosen)
    except (KeyError, ValueError):
        result['fallback'] = 'Missing or invalid counters; use raw headroom only'
    return result


def memory_level(path, v2):
    cap_name, used_name = ('memory.max', 'memory.current') if v2 else ('memory.limit_in_bytes', 'memory.usage_in_bytes')
    cap, cap_error = read_text(path / cap_name)
    used, used_error = read_text(path / used_name)
    result = {'path': str(path), 'version': 2 if v2 else 1}
    if cap_error and used_error:
        return None
    try:
        cap, used = (cap or '').strip(), (used or '').strip()
        if not used.isascii() or not used.isdecimal():
            raise ValueError()
        if not ((v2 and cap == 'max') or (cap.isascii() and cap.isdecimal())):
            raise ValueError()
        limit = None if cap == 'max' or int(cap) >= 2 ** 60 else int(cap)
        used = int(used)
        stat_text, _ = read_text(path / 'memory.stat')
        result.update(memory_stat(stat_text, used, v2))
        result.update(capacity_valid=True, limit_bytes=limit, current_bytes=used,
                      raw_headroom_bytes=None if limit is None else max(0, limit-used),
                      available_estimate_bytes=None if limit is None else min(limit, max(0, limit-used+result['reclaimable_estimate_bytes'])))
    except ValueError:
        result.update(capacity_valid=False, raw_headroom_bytes=0, available_estimate_bytes=0)
    return result


def memory_info(proc_root=Path('/proc'), cgroup_root=Path('/sys/fs/cgroup')):
    text, _ = read_text(proc_root / 'meminfo')
    host = {}
    for line in (text or '').splitlines():
        match = re.fullmatch(r'(MemTotal|MemAvailable|SwapTotal|SwapFree):\s+(\d+)\s+kB', line)
        if match:
            host[match.group(1)] = int(match.group(2)) * 1024
    memberships, _ = read_text(proc_root / 'self/cgroup')
    mounts, _ = read_text(proc_root / 'self/mountinfo', 262144)
    choices = []
    unescape = lambda s: s.replace('\\040', ' ').replace('\\011', '\t').replace('\\134', '\\')
    for line in (memberships or '').splitlines():
        parts = line.split(':', 2)
        if len(parts) != 3:
            continue
        _, controllers, relative = parts
        for mountline in (mounts or '').splitlines():
            before, sep, after = mountline.partition(' - ')
            fields, tail = before.split(), after.split()
            if not sep or len(fields) < 5 or len(tail) < 3:
                continue
            v2 = not controllers and tail[0] == 'cgroup2'
            v1 = 'memory' in controllers.split(',') and tail[0] == 'cgroup' and 'memory' in tail[2].split(',')
            if not (v2 or v1):
                continue
            mount = Path(unescape(fields[4])).resolve()
            try:
                suffix = Path(relative).relative_to(unescape(fields[3]))
            except ValueError:
                suffix = Path(relative.lstrip('/'))
            current = (mount / suffix).resolve()
            if current != mount and mount not in current.parents:
                current = mount
            choices.append((current, mount, v2))
    if not choices:
        if (cgroup_root / 'memory.max').is_file():
            choices.append((cgroup_root, cgroup_root, True))
        elif (cgroup_root / 'memory/memory.limit_in_bytes').is_file():
            choices.append((cgroup_root / 'memory', cgroup_root / 'memory', False))
    levels, seen = [], set()
    for current, mount, v2 in choices:
        for _ in range(64):
            if current not in seen:
                level = memory_level(current, v2)
                if level:
                    levels.append(level)
                seen.add(current)
            if current == mount or mount not in current.parents:
                break
            current = current.parent
    def minimum(key):
        values = [x[key] for x in levels if x.get(key) is not None]
        return min(values) if values else None
    available = [x for x in (host.get('MemAvailable'), minimum('available_estimate_bytes')) if x is not None]
    return {'host_bytes': host, 'cgroup_levels': levels, 'cgroup_detected': bool(levels),
            'cgroup_raw_headroom_bytes': minimum('raw_headroom_bytes'),
            'effective_available_estimate_bytes': min(available) if available else None,
            'availability_is_estimate': True, 'cgroup_cap_unverified': not levels,
            'note': 'Parent caps and host MemAvailable are combined conservatively. Only inactive_file minus dirty/writeback/shmem is estimated reclaimable. This is not a run or peak-memory guarantee.'}


def gpu_info():
    args = ['nvidia-smi', '--query-gpu=index,name,memory.total,memory.free,memory.used,driver_version', '--format=csv,noheader,nounits']
    try:
        process = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=6, check=False)
        if process.returncode:
            return {'method': 'nvidia-smi', 'state': 'unavailable', 'returncode': process.returncode}
        devices = []
        for row in list(csv.reader(process.stdout[:16384].splitlines()))[:16]:
            if len(row) != 6:
                continue
            index, name, total, free, used, driver = (x.strip() for x in row)
            devices.append({'index': int(index), 'name': name[:120], 'total_bytes': int(float(total)*1024**2),
                            'free_bytes': int(float(free)*1024**2), 'used_bytes': int(float(used)*1024**2), 'driver': driver[:40]})
        return {'method': 'nvidia-smi', 'state': 'observed' if devices else 'unparsed', 'devices': devices,
                'torch_imported': False, 'model_loaded': False}
    except (OSError, subprocess.TimeoutExpired, ValueError) as exc:
        return {'method': 'nvidia-smi', 'state': 'unavailable', 'error': error_kind(exc), 'torch_imported': False}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def queue_info():
    result = {'host': '127.0.0.1', 'port': 8191, 'listening': False, 'service_identity_verified': False}
    try:
        with socket.create_connection(('127.0.0.1', 8191), timeout=0.8):
            result['listening'] = True
    except OSError as exc:
        result.update(state='not_listening_or_unreachable', error=error_kind(exc), queue_http_requested=False)
        return result
    try:
        opener = build_opener(ProxyHandler({}), NoRedirect())
        request = Request('http://127.0.0.1:8191/queue', method='GET', headers={'Accept': 'application/json'})
        with opener.open(request, timeout=2) as response:
            raw = response.read(JSON_LIMIT+1)
        if len(raw) > JSON_LIMIT:
            raise ValueError('oversized queue response')
        data = json.loads(raw)
        if not isinstance(data, dict) or not all(isinstance(data.get(k), list) for k in ('queue_running', 'queue_pending')):
            raise ValueError('unexpected queue response')
        result.update(state='queue_observed', queue_http_requested=True)
        for key in ('queue_running', 'queue_pending'):
            rows = data[key]
            result[key+'_count'] = len(rows)
            result[key+'_prompt_ids'] = [valid_uuid(row[1]) for row in rows[:100]
                                        if isinstance(row, (list, tuple)) and len(row) > 1 and valid_uuid(row[1])]
        return result
    except Exception as exc:
        result.update(state='queue_unavailable', queue_http_requested=True, error=error_kind(exc))
        return result


def artifact_info(record, output_root):
    if not isinstance(record, dict) or not isinstance(record.get('path'), str):
        return {'state': 'no_record'}
    try:
        path = Path(record['path']).resolve()
        relative = path.relative_to(output_root.resolve())
        info = file_info(path)
        info.update(relative_path=relative.as_posix(), bytes_recorded=numeric(record.get('bytes')),
                    size_matches_record=info.get('regular_file') is True and info.get('bytes') == record.get('bytes'),
                    current_sha_verified=False)
        return info
    except (OSError, ValueError):
        return {'state': 'outside_expected_output_root_not_read'}


def jobs_info(root):
    result = {'historical_records_only': True, 'fresh_media_or_sha_audit_performed': False, 'stages': []}
    for stage in ('sample', 'decode'):
        folder = root / 'run/jobs' / stage
        job, error = read_json(folder / 'job.json')
        row = {'stage': stage, 'job_read_error': error}
        if job is None:
            result['stages'].append(row)
            continue
        identity = valid_uuid(job.get('prompt_id'))
        row.update(prompt_id=identity, recorded_state=state_name(job.get('state')))
        history, hist_error = read_json(folder / 'history.json')
        row['history_read_error'] = hist_error
        if history:
            if identity and identity in history and isinstance(history[identity], dict):
                history = history[identity]
            prompt, status = history.get('prompt'), history.get('status', {})
            match = bool(identity and isinstance(prompt, list) and len(prompt)>1 and prompt[1] == identity)
            messages = status.get('messages', []) if isinstance(status, dict) else []
            messages = messages if isinstance(messages, list) else []
            interrupted = any(isinstance(x, list) and x and x[0] in ('execution_interrupted', 'execution_error') for x in messages)
            row.update(history_uuid_matches=match,
                       history_recorded_status=state_name(status.get('status_str')) if isinstance(status, dict) else 'unknown',
                       history_completed=status.get('completed') is True if isinstance(status, dict) else False,
                       history_has_failure_event=interrupted,
                       history_graph_matches_job=bool(match and len(prompt)>2 and prompt[2] == job.get('graph')))
        audit, audit_error = read_json(folder / 'audit.json')
        row['audit_read_error'] = audit_error
        if audit:
            matched = identity is not None and valid_uuid(audit.get('prompt_id')) == identity
            row.update(audit_uuid_matches=matched, audit_recorded_technical_success=audit.get('technical_success') is True)
            if matched:
                if stage == 'sample' and isinstance(audit.get('latents'), dict):
                    row['latent_files'] = {key: artifact_info(audit['latents'].get(key), root / 'run/output') for key in ('video', 'audio')}
                elif stage == 'decode':
                    row['video_file'] = artifact_info(audit.get('video'), root / 'run/output')
                    row['recorded_image_count'] = len(audit['images']) if isinstance(audit.get('images'), list) else None
        result['stages'].append(row)
    export, error = read_json(root / 'run/delivery/export.json')
    result['export'] = {'read_error': error}
    if export:
        result['export'].update(recorded_state=state_name(export.get('state')), frames=numeric(export.get('frames')),
                                fps=numeric(export.get('fps')), video=artifact_info(export.get('video'), root / 'run/delivery'))
    return result


def collect(root=DEFAULT_ROOT, deploy=DEFAULT_DEPLOY, receipts=()):
    root, deploy = Path(root).resolve(), Path(deploy).resolve()
    report = {'schema': 'kage-cloud-recheck-v1', 'time_utc': datetime.now(timezone.utc).isoformat(),
              'check_read_only': True, 'new_report_is_only_write': True, 'no_workload_mutation': True,
              'model_loading_performed': False, 'external_network_accessed': False,
              'generation_readiness_or_stability_guaranteed': False}
    for name, function in (('environment', lambda: environment_info(root, deploy)),
                           ('models', lambda: models_info(root, deploy, receipts)),
                           ('memory', memory_info), ('gpu', gpu_info),
                           ('service', queue_info), ('jobs', lambda: jobs_info(root))):
        try:
            report[name] = function()
        except Exception as exc:
            report[name] = {'section_error': error_kind(exc)}
    return report


def write_report(report, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / (datetime.now(timezone.utc).strftime('recheck-%Y%m%dT%H%M%S-%fZ-') + uuid.uuid4().hex[:8] + '.json')
    with path.open('x', encoding='utf-8') as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
        handle.write('\n')
    return path


def compact(report, saved, save_error=None):
    mem, gpu, service = (report.get(k, {}) for k in ('memory', 'gpu', 'service'))
    gib = lambda value: round(value/GIB, 3) if isinstance(value, (int, float)) else None
    models = report.get('models', {})
    return {'event': 'cloud_recheck', 'report': str(saved) if saved else None, 'report_save_error': save_error,
            'root_exists': report.get('environment', {}).get('root_exists'),
            'venv_python_exists': report.get('environment', {}).get('venv_python', {}).get('exists'),
            'venv_python_state': report.get('environment', {}).get('venv_python_probe', {}).get('state'),
            'comfy_version': report.get('environment', {}).get('comfy_version'),
            'model_sizes_match': [x.get('size_matches') for x in models.get('files', [])],
            'fresh_model_sha_verified': False,
            'historical_verified_claims': sum(c.get('claim') == 'historical_sha_verification_claim'
                for r in models.get('receipts', []) for c in r.get('claims', [])),
            'ram_raw_headroom_gib': gib(mem.get('cgroup_raw_headroom_bytes')),
            'ram_available_estimate_gib': gib(mem.get('effective_available_estimate_bytes')),
            'ram_cgroup_cap_unverified': mem.get('cgroup_cap_unverified'),
            'gpu': [{'name': d['name'], 'free_gib': gib(d['free_bytes']), 'total_gib': gib(d['total_bytes'])} for d in gpu.get('devices', [])],
            'gpu_state': gpu.get('state'), 'service': service.get('state'),
            'running': service.get('queue_running_count'), 'pending': service.get('queue_pending_count'),
            'saved_jobs': [{'stage': j['stage'], 'uuid': j.get('prompt_id'), 'recorded_state': j.get('recorded_state'),
                            'matching_audit_success_claim': bool(j.get('audit_uuid_matches') and j.get('audit_recorded_technical_success')),
                            'history_failure_event': j.get('history_has_failure_event')} for j in report.get('jobs', {}).get('stages', [])],
            'workload_started_or_changed': False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=DEFAULT_ROOT)
    parser.add_argument('--deploy-dir', type=Path, default=DEFAULT_DEPLOY)
    parser.add_argument('--out-dir', type=Path, default=DEFAULT_OUT)
    parser.add_argument('--receipt', type=Path, action='append', default=[], help='Optional exact saved verification JSON; no scanning')
    args = parser.parse_args(argv)
    if len(args.receipt) > 8:
        parser.error('At most eight exact receipt files')
    report = collect(args.root, args.deploy_dir, args.receipt)
    saved, save_error = None, None
    try:
        saved = write_report(report, args.out_dir)
    except OSError as exc:
        save_error = error_kind(exc)
    print(json.dumps(compact(report, saved, save_error), ensure_ascii=False, separators=(',', ':')))
    return 0 if saved else 2


if __name__ == '__main__':
    raise SystemExit(main())
