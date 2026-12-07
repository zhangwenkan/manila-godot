"""Prepare the supplied jade illustration for the existing modeled card frame."""
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path(r'C:/Users/derwyn king/Downloads/翡翠卡-简约卡通风-透明底.png')
OUTPUT = ROOT / 'docs/previews/jade-card-simple-20261204'
image = Image.open(SOURCE).convert('RGB')
pixels = np.asarray(image, dtype=np.float32)
left, top, right, bottom = 135, 137, 1400, 1940
cropped = pixels[top:bottom, left:right]
yy, xx = np.mgrid[top:bottom, left:right]
# Preserve the whole illustration and its drawn shadows at native resolution.
# Only empty paper near the frame blends into one consistent mint paper color.
margin = np.minimum.reduce((xx - 207, 1330 - xx, yy - 438, 1646 - yy))
weight = np.clip(margin / 42.0, 0, 1)
weight = weight * weight * (3 - 2 * weight)
paper_samples = np.concatenate((pixels[470:570, 260:1250].reshape(-1, 3),
                                pixels[1560:1630, 260:1250].reshape(-1, 3)))
paper = np.median(paper_samples, axis=0)
prepared = np.rint(cropped * weight[..., None] + paper * (1 - weight[..., None])).astype(np.uint8)
target = OUTPUT / 'jade-printed-face.png'
Image.fromarray(prepared).save(target)
art_region = np.s_[640-top:1545-top, 252-left:1295-left]
assert np.array_equal(prepared[art_region], cropped.astype(np.uint8)[art_region])
report = {
    'source': str(SOURCE),
    'source_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
    'output': str(target),
    'size': [right-left, bottom-top],
    'artwork_pixels': 'exact source pixels, including illustrated highlights and shadows',
    'preserved_source_rectangle': [252, 640, 1295, 1545],
    'paper_rgb': paper.tolist(),
    'sha256': hashlib.sha256(target.read_bytes()).hexdigest(),
}
(OUTPUT / 'print-check.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(report, ensure_ascii=False, indent=2))
