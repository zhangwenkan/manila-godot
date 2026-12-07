"""Install the supplied anchor card artwork into the shared cargo print atlas."""
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageChops


def main():
    root = Path(__file__).resolve().parents[2]
    source = root / 'docs/previews/anchor-card-back-20261204/card-back-print.png'
    target = root / 'demo/tropical_harbor_3d/assets/auction/cargo_card_print.png'
    atlas = Image.open(target).convert('RGBA')
    width = atlas.width // 5
    assert atlas.width % 5 == 0
    fronts = atlas.crop((0, 0, width * 4, atlas.height))
    back = Image.open(source).convert('RGBA')
    assert back.getextrema()[3] == (255, 255)
    back = back.resize((width, atlas.height), Image.Resampling.LANCZOS)
    atlas.paste(back, (width * 4, 0))
    atlas.save(target)
    installed = Image.open(target).convert('RGBA')
    assert ImageChops.difference(fronts, installed.crop((0, 0, width * 4, atlas.height))).getbbox() is None
    report = {'atlas_size': atlas.size, 'tile_size': back.size,
              'fronts_unchanged': True, 'back_opaque': True,
              'atlas_sha256': hashlib.sha256(target.read_bytes()).hexdigest()}
    (source.parent / 'asset-check.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
