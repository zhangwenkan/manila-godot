#!/usr/bin/env python3
"""Explicit, sequential HF downloads for the three cached-F models. Stdlib only.

No command defaults to help. plan and verify never access the network or write.
download requires personally confirmed remaining storage quota, separate from df.
No tokens, mirrors, uploads, automatic retries, inference, or model conversion.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from decimal import Decimal, InvalidOperation
import hashlib
from http.client import HTTPException
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import sys
import time
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

DEFAULT_ROOT = Path('/mnt/workspace/kage-h3-cloud/ComfyUI/models')
MODELS_FILE = Path(__file__).with_name('models.json')
GIB = 1024 ** 3
HEADROOM = 6 * GIB
CHUNK = 1024 * 1024
ALLOWED_HOSTS = frozenset({
    'huggingface.co', 'cdn-lfs.huggingface.co', 'cdn-lfs.hf.co',
    'cdn-lfs-us-1.hf.co', 'cdn-lfs-eu-1.hf.co',
    'cas-bridge.xethub.hf.co', 'transfer.xethub.hf.co',
})
EXPECTED_PATHS = frozenset({
    'unet/minimax_h3_fl2va_turbo_Q4_K_M.gguf',
    'vae/minimax_h3_video_vae_int8_convrot.safetensors',
    'vae/minimax_h3_audio_vae_fp32.safetensors',
})


class FetchError(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise FetchError(message)


def emit(value):
    print(json.dumps(value, ensure_ascii=False), flush=True)


def digest(path):
    result = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(8 * CHUNK), b''):
            result.update(block)
    return result.hexdigest()


def validate_url(url, initial=False):
    try:
        parsed = urlsplit(url)
        port = parsed.port
    except ValueError as exc:
        raise FetchError('Malformed HTTPS source or redirect') from exc
    require(parsed.scheme == 'https' and parsed.hostname in ALLOWED_HOSTS
            and parsed.username is None and parsed.password is None
            and port in (None, 443) and not parsed.fragment,
            'Source or redirect is outside the reviewed official HF HTTPS hosts')
    if initial:
        require(parsed.hostname == 'huggingface.co' and not parsed.query,
                'Initial model source must be a public HF resolve URL without credentials/query')
    return url


class OfficialRedirect(HTTPRedirectHandler):
    max_redirections = 8

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def make_opener():
    # Do not consume proxy credentials or HF tokens from the environment.
    return build_opener(ProxyHandler({}), OfficialRedirect())


def load_models(path=MODELS_FILE):
    doc = json.loads(Path(path).read_text(encoding='utf-8'))
    models = doc.get('models')
    require(doc.get('schema') == 'kage-cached-f-models-v1'
            and isinstance(models, list) and len(models) == 3,
            'Expected the reviewed three-model cached-F manifest')
    require({m.get('path') for m in models if isinstance(m, dict)} == EXPECTED_PATHS,
            'Model set must contain only the three cached-F model paths')
    for model in models:
        relative = model['path']
        require('\\' not in relative and ':' not in relative
                and not PurePosixPath(relative).is_absolute()
                and '..' not in PurePosixPath(relative).parts,
                'Unsafe model path')
        require(type(model.get('bytes')) is int and model['bytes'] > 0,
                'Invalid expected model size')
        require(isinstance(model.get('sha256'), str)
                and re.fullmatch('[0-9a-f]{64}', model['sha256']), 'Invalid SHA256')
        require(model.get('cached_F_required') is True, 'Unexpected optional model')
        validate_url(model['url'], initial=True)
        require(model['url'] == 'https://huggingface.co/' + model['repo']
                + '/resolve/' + model['revision'] + '/' + model['repo_path'],
                'URL disagrees with its recorded source')
    require(sum(m['bytes'] for m in models) == doc.get('total_bytes'),
            'Manifest total byte count mismatch')
    return models


def paths_for(root, model):
    root = Path(root).absolute()
    relative = PurePosixPath(model['path'])
    require(not relative.is_absolute() and '..' not in relative.parts
            and '\\' not in model['path'] and ':' not in model['path'], 'Unsafe model path')
    target = root.joinpath(*relative.parts)
    part = target.with_name(target.name + '.part')
    metadata = target.with_name(target.name + '.part.json')
    for candidate in (target, part, metadata):
        require(candidate.resolve().is_relative_to(root.resolve()), 'Path escapes model root')
        current = candidate
        while current != root:
            require(not current.is_symlink(), 'Symlinks under the model root are not accepted')
            current = current.parent
    return target, part, metadata


def partial_identity(model):
    return {key: model[key] for key in ('path', 'url', 'bytes', 'sha256')}


def inspect_model(root, model, hash_files=False):
    target, part, metadata = paths_for(root, model)
    if target.exists():
        require(target.is_file() and target.stat().st_size == model['bytes'],
                f'Existing destination has different size; will not overwrite: {target}')
        if hash_files:
            require(digest(target) == model['sha256'],
                    f'Existing destination SHA256 differs; will not overwrite: {target}')
        return {'path': model['path'], 'state': 'verified' if hash_files else 'present_unverified',
                'bytes_present': model['bytes'], 'remaining_bytes': 0}
    if metadata.exists():
        require(metadata.is_file() and metadata.stat().st_size <= 16384,
                'Invalid partial metadata file')
        require(json.loads(metadata.read_text(encoding='utf-8')) == partial_identity(model),
                f'Partial metadata does not match this model: {metadata}')
    present = 0
    if part.exists():
        require(part.is_file() and metadata.is_file(),
                f'Partial file needs matching .part.json provenance: {part}')
        present = part.stat().st_size
        require(present <= model['bytes'], f'Partial file is oversized: {part}')
        if present == model['bytes'] and hash_files:
            require(digest(part) == model['sha256'],
                    f'Complete partial has wrong SHA256; retained for inspection: {part}')
    return {'path': model['path'], 'state': 'complete_partial' if present == model['bytes']
            else ('partial' if present else 'missing'), 'bytes_present': present,
            'remaining_bytes': model['bytes'] - present}


def plan(models, root, hash_files=False):
    states = [inspect_model(root, model, hash_files) for model in models]
    remaining = sum(state['remaining_bytes'] for state in states)
    return {'root': str(Path(root).absolute()), 'network_accessed': False,
            'complete_files_sha_verified': hash_files, 'models': states,
            'remaining_download_bytes': remaining, 'reserve_bytes': HEADROOM,
            'minimum_confirmed_personal_quota_free_gib': (remaining + HEADROOM) / GIB,
            'quota_note': 'Confirm your actual personal remaining quota in the cloud console. '
                          'NAS/filesystem df free space is not your personal quota.'}


def quota_bytes(value):
    try:
        number = Decimal(str(value))
    except InvalidOperation as exc:
        raise FetchError('Quota must be a finite nonnegative GiB number') from exc
    require(number.is_finite() and number >= 0, 'Quota must be a finite nonnegative GiB number')
    return int(number * GIB)


def filesystem_free(root):
    existing = Path(root).absolute()
    while not existing.exists():
        require(existing != existing.parent, 'No accessible filesystem ancestor')
        existing = existing.parent
    return shutil.disk_usage(existing).free


def check_capacity(root, remaining, confirmed_quota):
    needed = remaining + HEADROOM
    require(confirmed_quota >= needed,
            f'Confirmed PERSONAL quota needs at least {needed / GIB:.3f} GiB '
            f'({remaining / GIB:.3f} GiB remaining models + 6 GiB reserve); '
            'df/NAS free space cannot substitute for personal quota')
    require(filesystem_free(root) >= needed,
            'Filesystem free capacity is also insufficient; no download started')


@contextmanager
def writer_lock(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    path = root / '.fetch-models.lock'
    require(not path.is_symlink(), 'Lock path is a symlink')
    try:
        stream = path.open('x', encoding='utf-8')
    except FileExistsError as exc:
        raise FetchError('Another downloader lock exists; inspect it, do not launch a second writer') from exc
    try:
        with stream:
            json.dump({'pid': os.getpid(), 'created_unix': time.time()}, stream)
            stream.flush()
            os.fsync(stream.fileno())
        yield
    finally:
        path.unlink()


def validate_response(response, start, total):
    validate_url(response.geturl())
    status = response.getcode()
    headers = response.headers
    content_type = headers.get('Content-Type', '').split(';', 1)[0].strip().lower()
    require(not (content_type.startswith('text/') or content_type in
                 {'application/xhtml+xml', 'application/json', 'application/xml'}),
            'Server returned text/HTML/JSON/XML instead of model bytes')
    require(headers.get('Content-Encoding', 'identity').lower() in ('', 'identity'),
            'Compressed transfer is incompatible with exact byte-range verification')
    length = headers.get('Content-Length')
    require(length is not None and re.fullmatch(r'\d+', length.strip())
            and int(length) == total - start, 'Response Content-Length does not match remaining model bytes')
    if start or status == 206:
        require(status == 206, 'Server ignored resume Range; original partial is retained')
        match = re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)', headers.get('Content-Range', '').strip())
        require(match is not None and tuple(map(int, match.groups())) == (start, total - 1, total),
                'Response Content-Range does not exactly match requested offset/end/total')
    else:
        require(status == 200 and not headers.get('Content-Range'), 'Unexpected full-download HTTP status/range')


def publish_verified(part, target, model):
    require(part.stat().st_size == model['bytes'] and digest(part) == model['sha256'],
            f'Download SHA256/size mismatch; unverified .part retained: {part}')
    # link is atomic and fails if destination exists; POSIX rename could overwrite.
    try:
        os.link(part, target)
    except FileExistsError as exc:
        raise FetchError(f'Destination appeared concurrently; not overwritten: {target}') from exc
    except OSError as exc:
        raise FetchError('Filesystem does not support safe no-overwrite hard-link publication; '
                         'verified .part retained, no copy or overwrite attempted') from exc
    part.unlink()


def download_one(model, root, opener):
    state = inspect_model(root, model, hash_files=True)
    if state['state'] == 'verified':
        emit({'event': 'verified_skip', 'path': model['path']})
        return 0
    target, part, metadata = paths_for(root, model)
    if state['state'] == 'complete_partial':
        publish_verified(part, target, model)
        metadata.unlink()
        emit({'event': 'verified_published', 'path': model['path'], 'downloaded_bytes': 0})
        return 0
    target.parent.mkdir(parents=True, exist_ok=True)
    if not metadata.exists():
        with metadata.open('x', encoding='utf-8') as stream:
            json.dump(partial_identity(model), stream, indent=2)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
    start = state['bytes_present']
    headers = {'Accept-Encoding': 'identity', 'User-Agent': 'kage-cached-f-fetch/1'}
    if start:
        headers['Range'] = f'bytes={start}-'
    request = Request(validate_url(model['url'], initial=True), headers=headers, method='GET')
    received = 0
    last_report = time.monotonic()
    with opener.open(request, timeout=60) as response:
        validate_response(response, start, model['bytes'])
        # No byte is appended before status, length and Content-Range validation.
        with part.open('r+b' if part.exists() else 'xb') as stream:
            require(os.fstat(stream.fileno()).st_size == start, 'Partial changed before transfer')
            stream.seek(start)
            try:
                while True:
                    block = response.read(CHUNK)
                    if not block:
                        break
                    if start == 0 and received == 0:
                        prefix = block[:512].lstrip(b'\xef\xbb\xbf \t\r\n').lower()
                        require(not prefix.startswith((b'<!doctype html', b'<html', b'<?xml', b'<error')),
                                'HTML/XML error body disguised as binary; no bytes accepted')
                    require(start + received + len(block) <= model['bytes'],
                            'Response body exceeds expected model size')
                    stream.write(block)
                    received += len(block)
                    if time.monotonic() - last_report >= 5:
                        emit({'event': 'progress', 'path': model['path'],
                              'bytes': start + received, 'total': model['bytes']})
                        last_report = time.monotonic()
            finally:
                stream.flush()
                os.fsync(stream.fileno())
    require(start + received == model['bytes'], 'Incomplete response; partial retained for explicit later resume')
    publish_verified(part, target, model)
    metadata.unlink()
    emit({'event': 'verified_download', 'path': model['path'], 'downloaded_bytes': received,
          'sha256': model['sha256']})
    return received


def download(models, root, quota_free_gib, opener=None):
    root = Path(root).absolute()
    confirmed = quota_bytes(quota_free_gib)
    report = plan(models, root, hash_files=True)
    check_capacity(root, report['remaining_download_bytes'], confirmed)
    emit({'event': 'preflight', **report, 'confirmed_personal_quota_free_gib': confirmed / GIB})
    with writer_lock(root):
        # Recheck after obtaining single-writer ownership; conflicting files abort first.
        report = plan(models, root, hash_files=True)
        check_capacity(root, report['remaining_download_bytes'], confirmed)
        connection = opener if opener is not None else make_opener()
        consumed = 0
        for model in models:
            left = sum(inspect_model(root, item)['remaining_bytes'] for item in models)
            check_capacity(root, left, confirmed - consumed)
            consumed += download_one(model, root, connection)
        final = plan(models, root, hash_files=True)
        require(all(item['state'] == 'verified' for item in final['models']), 'Final verification failed')
        emit({'event': 'all_verified', 'downloaded_bytes': consumed, 'models': final['models']})
    return final


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command')
    for command in ('plan', 'verify', 'download'):
        child = sub.add_parser(command)
        child.add_argument('--root', type=Path, default=DEFAULT_ROOT, help='ComfyUI models root')
        if command == 'download':
            child.add_argument('--quota-free-gib', required=True,
                               help='Actual PERSONAL remaining quota confirmed in cloud console, not df')
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    try:
        models = load_models()
        if args.command == 'download':
            download(models, args.root, args.quota_free_gib)
        else:
            report = plan(models, args.root, hash_files=args.command == 'verify')
            emit(report)
            if args.command == 'verify':
                require(all(item['state'] == 'verified' for item in report['models']),
                        'One or more final model files are missing; verify never downloads or promotes partials')
        return 0
    except (FetchError, OSError, HTTPException, ValueError, KeyError) as exc:
        print(f'{type(exc).__name__}: {exc}', file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print('Interrupted; partial retained. No automatic retry.', file=sys.stderr)
        return 130


if __name__ == '__main__':
    raise SystemExit(main())
