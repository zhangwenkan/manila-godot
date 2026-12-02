"""Prepare verified 256 MiB upload parts in the user's temporary directory."""
from pathlib import Path
import hashlib
import json
import shutil
import tempfile

SOURCE = Path('E:/AI/minimax-h3-minimal/ComfyUI_windows_portable/ComfyUI/models/unet/minimax_h3_fl2va_turbo_Q4_K_M.gguf')
SIZE = 11388228544
SHA = 'bda3ab221a917b5b6e7ec82011438cf6ed2d1e7ea579cf4f69297c7e3eaa2ba2'
PIECE_SIZE = 256 * 1024 * 1024
HERE = Path(__file__).resolve().parent
DEST = Path(tempfile.gettempdir()) / 'kage-h3-upload-20261129'


def main():
    assert SOURCE.is_file() and SOURCE.stat().st_size == SIZE, 'Source size differs'
    assert shutil.disk_usage(DEST.parent).free >= SIZE + 8 * 1024**3, 'Insufficient temp volume reserve'
    DEST.mkdir(exist_ok=False)
    whole = hashlib.sha256()
    parts = []
    read_bytes = 0
    with SOURCE.open('rb') as source:
        while read_bytes < SIZE:
            name = f'kage-q4.part{len(parts) + 1:03d}'
            part_hash = hashlib.sha256()
            part_bytes = 0
            with (DEST / name).open('xb') as dest:
                while part_bytes < PIECE_SIZE and read_bytes < SIZE:
                    data = source.read(min(4 * 1024 * 1024, PIECE_SIZE - part_bytes, SIZE - read_bytes))
                    assert data, 'Unexpected source EOF'
                    dest.write(data)
                    part_bytes += len(data)
                    read_bytes += len(data)
                    whole.update(data)
                    part_hash.update(data)
            parts.append({'name': name, 'bytes': part_bytes, 'sha256': part_hash.hexdigest()})
            if len(parts) % 8 == 0:
                print(json.dumps({'parts_written': len(parts), 'bytes': read_bytes}), flush=True)
        assert not source.read(1), 'Source grew during read'
    assert read_bytes == SIZE and whole.hexdigest() == SHA, 'Source SHA mismatch'
    # Re-read every copied part before making the upload manifest available.
    for part in parts:
        h = hashlib.sha256()
        with (DEST / part['name']).open('rb') as src:
            for data in iter(lambda: src.read(4 * 1024 * 1024), b''):
                h.update(data)
        assert h.hexdigest() == part['sha256'], 'Written part verification failed'
    manifest = {'model': SOURCE.name, 'bytes': SIZE, 'sha256': SHA,
                'piece_bytes': PIECE_SIZE, 'parts': parts}
    (DEST / 'q4-parts.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    shutil.copyfile(HERE / 'assemble_q4.py', DEST / 'assemble_q4.py')
    receipt = {'folder': str(DEST), 'source': str(SOURCE), 'model_bytes': SIZE, 'sha256': SHA,
               'parts': len(parts), 'files': len(parts) + 2, 'all_written_parts_rehashed': True,
               'original_model_changed': False, 'cloud_uploaded': False}
    (HERE / 'upload-parts-receipt.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(receipt), flush=True)


if __name__ == '__main__':
    main()
