"""Build the small Kage deployment package locally; never runs cloud software."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import zipfile

HERE = Path(__file__).resolve().parent
PROJECT = next(p for p in HERE.parents if (p / 'project.godot').is_file())
PACKAGE = HERE / 'deploy-package'
FPLAN = HERE.parent / 'generation-plan/main-720p-f'


def digest(p):
    h = hashlib.sha256()
    with p.open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def copy_verified(source, relative, expected=None):
    source, dest = Path(source), PACKAGE / relative
    before = digest(source)
    if expected and before != expected:
        raise RuntimeError('Source hash mismatch: ' + str(source))
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        if digest(dest) != before:
            raise RuntimeError('Existing package file differs: ' + str(dest))
    else:
        with source.open('rb') as src, dest.open('xb') as dst:
            shutil.copyfileobj(src, dst)
    if digest(dest) != before:
        raise RuntimeError('Copied file mismatch: ' + str(dest))


def stage():
    migration = json.loads((HERE / 'migration-manifest.json').read_text(encoding='utf-8'))
    cache = migration['cache']
    cache_src = PROJECT / cache['manifest']
    copy_verified(cache_src, 'cache/' + cache_src.name, cache['manifest_sha256'])
    copy_verified(cache_src.parent / cache['tensor_file'], 'cache/' + cache['tensor_file'], cache['tensor_sha256'])
    for name, sha in migration['software'][3]['files'].items():
        copy_verified(PROJECT / '.godot/clarity-lab/runtime/custom_nodes/clarity_h3_cache' / name,
                      'custom_nodes/clarity_h3_cache/' + name, sha)
    for name in ('encode.api.json', 'sample.TEMPLATE.api.json', 'director.txt'):
        copy_verified(FPLAN / name, 'source/' + name)
    for item in migration['references']:
        copy_verified(FPLAN / item['file'], 'references/' + item['file'], item['sha256'])
    print('Verified cache, source graphs and references copied. No cloud action.')


def bundle():
    required = ['README.md', 'run_cloud.py', 'setup_cloud.py', 'preflight.py',
                'requirements-cloud.txt', 'fetch_models.py', 'models.json', 'FETCH_MODELS.md']
    for name in required:
        if not (PACKAGE / name).is_file():
            raise RuntimeError('Missing required package file: ' + name)
    selected = [PACKAGE / name for name in required]
    for folder in ['cache', 'custom_nodes/clarity_h3_cache', 'source', 'references']:
        selected.extend(p for p in (PACKAGE / folder).rglob('*') if p.is_file()
                        and '__pycache__' not in p.parts and p.suffix != '.pyc')
    inventory = {'format': 1, 'purpose': 'Kage F encoded cache deployment; no installed models or cloud job',
                 'local_checks_do_not_establish_cloud_success': True,
                 'files': [{'path': p.relative_to(PACKAGE).as_posix(), 'bytes': p.stat().st_size,
                            'sha256': digest(p)} for p in sorted(selected)]}
    manifest = PACKAGE / 'package-files.json'
    manifest.write_text(json.dumps(inventory, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    target = HERE / 'kage-h3-cloud-deploy.zip'
    if target.exists():
        raise RuntimeError('Existing archive is not overwritten')
    with zipfile.ZipFile(target, 'x', zipfile.ZIP_DEFLATED, compresslevel=5) as archive:
        for p in selected + [manifest]:
            archive.write(p, 'kage-h3-deploy/' + p.relative_to(PACKAGE).as_posix())
    with zipfile.ZipFile(target) as archive:
        if archive.testzip() is not None:
            raise RuntimeError('Archive CRC failed')
        for item in inventory['files']:
            data = archive.read('kage-h3-deploy/' + item['path'])
            if len(data) != item['bytes'] or hashlib.sha256(data).hexdigest() != item['sha256']:
                raise RuntimeError('Archive file mismatch: ' + item['path'])
    receipt = {'path': str(target), 'bytes': target.stat().st_size, 'sha256': digest(target),
               'files': len(selected) + 1, 'crc_and_all_file_sha256_verified': True,
               'cloud_upload': False, 'cloud_install': False, 'gpu_run': False}
    (HERE / 'package-receipt.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(receipt))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['stage', 'bundle'])
    args = parser.parse_args()
    stage() if args.action == 'stage' else bundle()
