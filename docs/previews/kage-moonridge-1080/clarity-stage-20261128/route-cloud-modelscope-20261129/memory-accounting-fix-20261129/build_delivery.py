"""Build a standalone, exact-version updater; no network or cloud execution."""
from pathlib import Path
import base64
import hashlib
import json
import zlib

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE.parent / 'deploy-package'
payload = {}
for name in ('preflight.py', 'run_cloud.py'):
    before, after = (ORIGINAL / name).read_bytes(), (HERE / name).read_bytes()
    payload[name] = {'before': hashlib.sha256(before).hexdigest(),
                     'after': hashlib.sha256(after).hexdigest(),
                     'data': base64.b64encode(zlib.compress(after, 9)).decode('ascii')}

BODY = r'''
import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import types
import uuid
import zlib


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def decode_payload():
    result = {}
    for name, item in PAYLOAD.items():
        data = zlib.decompress(base64.b64decode(item['data']))
        require(sha(data) == item['after'], 'Embedded update hash mismatch: ' + name)
        compile(data, name, 'exec')
        result[name] = data
    return result


def cpu_self_check(data):
    module = types.ModuleType('kage_memory_update_cpu_check')
    exec(compile(data, 'preflight.py', 'exec'), module.__dict__)
    stat = 'total_inactive_file 11567390720\ntotal_dirty 540672\ntotal_writeback 0\ntotal_shmem 8515584\n'
    sample = module.memory_level('/sample', False, '30064771072', '25289875456', stat)
    require(sample['headroom_bytes'] == 4774895616, 'CPU raw-memory check failed')
    require(sample['available_estimate_bytes'] == 16333230080, 'CPU estimated-memory check failed')
    fallback = module.memory_level('/sample', False, '30064771072', '25289875456', '')
    require(fallback['available_estimate_bytes'] == 4774895616, 'CPU fallback check failed')
    return module


def inspect(package, work):
    require(package.is_dir() and not package.is_symlink(), 'Expected real deployment package directory')
    require(not (work / '.controller.lock').exists(), 'Controller active/locked; wait and inspect before updating')
    jobs = work / 'jobs'
    require(not jobs.exists() or (jobs.is_dir() and not any(jobs.iterdir())),
            'Existing generation jobs found; this pre-generation update will not alter that run')
    rows = []
    for name, item in PAYLOAD.items():
        target = package / name
        require(target.is_file() and not target.is_symlink(), 'Missing or linked target: ' + name)
        current = sha(target.read_bytes())
        require(current in (item['before'], item['after']), 'Unrecognized source version; no changes: ' + name)
        backup = package / (name + '.before-memory-accounting-20261129')
        if backup.exists():
            require(backup.is_file() and not backup.is_symlink() and sha(backup.read_bytes()) == item['before'],
                    'Existing backup differs; no changes: ' + backup.name)
        elif current == item['after']:
            raise RuntimeError('Updated source has no verified original backup: ' + name)
        rows.append({'name': name, 'state': 'updated' if current == item['after'] else 'original',
                     'current_sha256': current, 'new_sha256': item['after'], 'backup': backup.name})
    return rows


def save_new(path, data):
    with path.open('xb') as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def perform(package, work, apply=False):
    package, work = Path(package), Path(work)
    updated = decode_payload()
    module = cpu_self_check(updated['preflight.py'])
    rows = inspect(package, work)
    report = {'state': 'plan', 'files': rows, 'cpu_self_check': 'passed',
              'gpu_task_submitted': False, 'service_restart_required': False}
    if not apply:
        return report
    # All versions and backups were validated before any mutation.
    for row in rows:
        if row['state'] == 'original':
            source = package / row['name']
            data = source.read_bytes()
            require(sha(data) == PAYLOAD[row['name']]['before'], 'Source changed during update')
            backup = package / row['backup']
            if not backup.exists():
                save_new(backup, data)
    for row in rows:
        if row['state'] == 'original':
            target = package / row['name']
            require(sha(target.read_bytes()) == PAYLOAD[row['name']]['before'], 'Source changed during update')
            temporary = target.with_name(target.name + '.memory-update-' + uuid.uuid4().hex + '.tmp')
            save_new(temporary, updated[row['name']])
            os.replace(temporary, target)
    for name, item in PAYLOAD.items():
        require(sha((package / name).read_bytes()) == item['after'], 'Updated file verification failed: ' + name)
    report.update(state='already_applied' if all(r['state'] == 'updated' for r in rows) else 'applied',
                  applied_utc=datetime.now(timezone.utc).isoformat(),
                  unchanged=['model files', 'workflow/plan', 'cache', 'service', '4 GiB start floor', '1 GiB / three sample interruption guard'])
    # CPU-only telemetry, no model hashing, Torch import, or service requests.
    cg = module.cgroup_memory()
    available = module.parse_meminfo(module.read_text('/proc/meminfo') or '').get('MemAvailable')
    estimates = [v for v in (available, cg['effective_available_bytes']) if v is not None]
    report['resources'] = {'available_ram_gib_estimate': min(estimates) / 2**30 if estimates else None,
                           'raw_cgroup_headroom_gib': cg['effective_headroom_bytes'] / 2**30 if cg['effective_headroom_bytes'] is not None else None,
                           'cgroup': cg}
    receipt = package / ('memory-accounting-20261129-' + uuid.uuid4().hex[:8] + '.json')
    save_new(receipt, (json.dumps(report, indent=2) + '\n').encode('utf-8'))
    report['receipt'] = str(receipt)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('plan', 'apply'), nargs='?', default='plan')
    parser.add_argument('--package-dir', type=Path, default=Path('/mnt/workspace/kage-h3-deploy'))
    parser.add_argument('--work-dir', type=Path, default=Path('/mnt/workspace/kage-h3-cloud/run'))
    args = parser.parse_args()
    try:
        print(json.dumps(perform(args.package_dir, args.work_dir, args.action == 'apply'), indent=2))
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(2, 'STOPPED: ' + str(error) + '\n')


if __name__ == '__main__':
    main()
'''
script = '#!/usr/bin/env python3\n"""Correct only Kage cloud memory accounting; keeps backups; does not start video generation."""\n'
script += 'PAYLOAD = ' + repr(payload) + '\n' + BODY
target = HERE / 'fix_cloud_memory.py'
target.write_text(script, encoding='utf-8', newline='\n')
print(json.dumps({'path': str(target), 'bytes': target.stat().st_size,
                  'sha256': hashlib.sha256(target.read_bytes()).hexdigest(),
                  'versions': {k: {x: v[x] for x in ('before', 'after')} for k, v in payload.items()}}, indent=2))
