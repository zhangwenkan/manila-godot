"""Combine the uploaded Q4 parts and verify the original model SHA256. No inference."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil

SIZE = 11388228544
SHA = 'bda3ab221a917b5b6e7ec82011438cf6ed2d1e7ea579cf4f69297c7e3eaa2ba2'
CHUNK_SIZE = 256 * 1024 * 1024
DEFAULT_OUTPUT = '/mnt/workspace/kage-h3-cloud/ComfyUI/models/unet/minimax_h3_fl2va_turbo_Q4_K_M.gguf'


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def digest(path):
    result = hashlib.sha256()
    with Path(path).open('rb') as src:
        for block in iter(lambda: src.read(4 * 1024 * 1024), b''):
            result.update(block)
    return result.hexdigest()


def assemble(parts_dir, output):
    parts_dir, output = Path(parts_dir).resolve(), Path(output).resolve()
    if output.exists():
        require(output.is_file() and output.stat().st_size == SIZE and digest(output) == SHA,
                'Existing output differs; no overwrite performed')
        print(json.dumps({'state': 'verified_existing', 'path': str(output), 'sha256': SHA}), flush=True)
        return
    manifest = json.loads((parts_dir / 'q4-parts.json').read_text(encoding='utf-8'))
    require(manifest.get('bytes') == SIZE and manifest.get('sha256') == SHA,
            'Not the original approved Q4 model manifest')
    parts = manifest.get('parts', [])
    require(len(parts) == (SIZE + CHUNK_SIZE - 1) // CHUNK_SIZE, 'Wrong number of parts')
    for i, item in enumerate(parts):
        name = f'kage-q4.part{i + 1:03d}'
        expected_bytes = min(CHUNK_SIZE, SIZE - i * CHUNK_SIZE)
        path = parts_dir / name
        require(item.get('name') == name and item.get('bytes') == expected_bytes,
                'Unexpected part order or size')
        require(path.is_file() and not path.is_symlink() and path.stat().st_size == expected_bytes,
                f'Missing or incomplete upload: {name}')
    output.parent.mkdir(parents=True, exist_ok=True)
    require(shutil.disk_usage(output.parent).free >= SIZE + 2 * 1024**3,
            'Not enough filesystem space for assembled model plus reserve')
    partial = output.with_name(output.name + '.assembling')
    whole = hashlib.sha256()
    written = 0
    with partial.open('xb') as dst:
        for i, item in enumerate(parts):
            part_hash = hashlib.sha256()
            part_bytes = 0
            with (parts_dir / item['name']).open('rb') as src:
                for block in iter(lambda: src.read(4 * 1024 * 1024), b''):
                    part_bytes += len(block)
                    require(part_bytes <= item['bytes'], 'Uploaded part changed during read')
                    part_hash.update(block)
                    whole.update(block)
                    dst.write(block)
                    written += len(block)
            require(part_bytes == item['bytes'] and part_hash.hexdigest() == item['sha256'],
                    'Part SHA256 mismatch: ' + item['name'])
            print(json.dumps({'verified_part': i + 1, 'total_parts': len(parts), 'bytes': written}), flush=True)
        dst.flush()
        os.fsync(dst.fileno())
    require(written == SIZE and whole.hexdigest() == SHA, 'Whole model SHA256 mismatch; output not published')
    # Publish without replacing any existing destination. Retain source parts.
    os.link(partial, output)
    partial.unlink()
    print(json.dumps({'state': 'verified', 'path': str(output), 'bytes': SIZE,
                      'sha256': SHA, 'uploaded_parts_retained': True, 'gpu_started': False}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--parts-dir', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--output', type=Path, default=Path(DEFAULT_OUTPUT))
    args = parser.parse_args()
    try:
        assemble(args.parts_dir, args.output)
    except (OSError, ValueError, KeyError, RuntimeError) as error:
        parser.exit(2, 'STOPPED: ' + str(error) + '\n')
