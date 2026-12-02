#!/usr/bin/env python3
"""Download only the two pinned ModelScope VAEs. Python standard library only.
No arguments show help. plan/verify are local and read-only; download is explicit.
Resume requires matching provenance and exact HTTP Range. Final SHA256 is mandatory.
Personal storage quota was confirmed in the cloud console (0.41 GB used / 100 GB).
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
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
GIB = 1024 ** 3
HEADROOM = GIB
CHUNK = 1024 * 1024
MODELS = (
    {
        'path': 'vae/minimax_h3_video_vae_int8_convrot.safetensors',
        'url': 'https://modelscope.cn/api/v1/models/Comfy-Org/MiniMax-H3/repo?Revision=28f23183b0ec49739a0c01184f04384e5470042e&FilePath=vae%2Fminimax_h3_video_vae_int8_convrot.safetensors',
        'bytes': 2811065184,
        'sha256': '52a2c8c73583c86e4f41cdcce3a6ad0ea562987bc0bf3d60a0cef5f5c8e60c0e',
    },
    {
        'path': 'vae/minimax_h3_audio_vae_fp32.safetensors',
        'url': 'https://modelscope.cn/api/v1/models/Comfy-Org/MiniMax-H3/repo?Revision=dcdcca14e93e72d8cba0b6312771cf0779e85cc1&FilePath=vae%2Fminimax_h3_audio_vae_fp32.safetensors',
        'bytes': 605254808,
        'sha256': '8e505d95dd1561d47abd43d4238fd40d9bb1ae9e147ed0a4cba778d76ae4db48',
    },
)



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
    require(parsed.scheme == 'https' and (parsed.hostname == 'modelscope.cn' or (parsed.hostname or '').endswith('.modelscope.cn'))
            and parsed.username is None and parsed.password is None
            and port in (None, 443) and not parsed.fragment,
            'Source or redirect is outside ModelScope HTTPS hosts')
    if initial:
        require(url in {model['url'] for model in MODELS},
                'Initial URL must be one of the two reviewed fixed ModelScope sources')
    return url


class OfficialRedirect(HTTPRedirectHandler):
    max_redirections = 8

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def make_opener():
    # Public URLs only; do not consume proxy credentials from the environment.
    return build_opener(ProxyHandler({}), OfficialRedirect())


def load_models():
    return [dict(model) for model in MODELS]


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
            'quota_note': 'Personal console quota already confirmed: 0.41 GB used / 100 GB.'}



def filesystem_free(root):
    existing = Path(root).absolute()
    while not existing.exists():
        require(existing != existing.parent, 'No accessible filesystem ancestor')
        existing = existing.parent
    return shutil.disk_usage(existing).free


def check_capacity(root, remaining):
    require(filesystem_free(root) >= remaining + HEADROOM,
            'Filesystem free capacity is insufficient for remaining VAE bytes plus 1 GiB reserve')



@contextmanager
def writer_lock(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    path = root / '.fetch-vae-modelscope.lock'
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
    headers = {'Accept-Encoding': 'identity', 'User-Agent': 'kage-vae-modelscope-fetch/1'}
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


def download(models, root, opener=None):
    root = Path(root).absolute()
    report = plan(models, root, hash_files=True)
    check_capacity(root, report['remaining_download_bytes'])
    emit({'event': 'preflight', **report})
    with writer_lock(root):
        # Recheck after obtaining single-writer ownership; conflicting files abort first.
        report = plan(models, root, hash_files=True)
        check_capacity(root, report['remaining_download_bytes'])
        connection = opener if opener is not None else make_opener()
        consumed = 0
        for model in models:
            left = sum(inspect_model(root, item)['remaining_bytes'] for item in models)
            check_capacity(root, left)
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
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    try:
        models = load_models()
        if args.command == 'download':
            download(models, args.root)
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
