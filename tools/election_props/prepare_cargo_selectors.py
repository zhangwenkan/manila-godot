"""Crop the approved cargo paintings for the small wooden selection markers."""
import json
from pathlib import Path

from PIL import Image, ImageOps


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / 'docs/previews/cargo-selectors-20261205'
PAINTINGS = {
    'jade': ('jade-card-simple-20261204', (117, 503, 1160, 1408), (94, 330)),
    'silk': ('cargo-cards-simple-20261204', (128, 445, 1132, 1440), (90, 315)),
    'ginseng': ('cargo-cards-simple-20261204', (93, 324, 1168, 1561), (90, 310)),
    'nutmeg': ('cargo-cards-simple-20261204', (86, 418, 1160, 1427), (90, 315)),
}


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    report = {}
    for name, (directory, rectangle, sample) in PAINTINGS.items():
        source = ROOT / 'docs/previews' / directory / (name + '-printed-face.png')
        original = Image.open(source).convert('RGB')
        paper = original.getpixel(sample)
        painting = original.crop(rectangle)
        painting = ImageOps.contain(painting, (448, 448), Image.Resampling.LANCZOS)
        marker = Image.new('RGB', (512, 512), paper)
        marker.paste(painting, ((512 - painting.width) // 2, (512 - painting.height) // 2))
        marker.save(OUTPUT / (name + '-marker.png'))
        report[name] = {'source': str(source), 'crop': rectangle, 'paper_rgb': paper,
                        'artwork_size': painting.size, 'texture_size': marker.size}
    (OUTPUT / 'print-check.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
