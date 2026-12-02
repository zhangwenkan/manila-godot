"""Remove the baked checkerboard from the user-supplied three-dice artwork.

The dice and their white outline retain the source RGB pixels. A closed mask
separates the bright outline and colored artwork from the gray background.
Only the alpha boundary is softened before premultiplied-alpha downsampling.
"""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def extract(source: Path, output: Path, preview_dir: Path, longest_edge: int) -> None:
    original = Image.open(source).convert("RGB")
    pixels = np.asarray(original).astype(np.int16)
    chroma = pixels.max(axis=2) - pixels.min(axis=2)
    foreground = (pixels.min(axis=2) >= 246) | (chroma > 25)

    mask = Image.fromarray(foreground.astype(np.uint8) * 255)
    mask = mask.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
    ImageDraw.floodfill(mask, (0, 0), 128)
    mask = Image.fromarray(np.where(np.asarray(mask) == 128, 0, 255).astype(np.uint8))
    bounds = mask.getbbox()
    if bounds is None:
        raise ValueError("The foreground mask is empty")

    padding = 24
    crop = (
        max(0, bounds[0] - padding),
        max(0, bounds[1] - padding),
        min(original.width, bounds[2] + padding),
        min(original.height, bounds[3] + padding),
    )
    rgba = original.convert("RGBA")
    rgba.putalpha(mask.filter(ImageFilter.GaussianBlur(0.65)))
    rgba = rgba.crop(crop)
    scale = min(1.0, longest_edge / max(rgba.size))
    size = tuple(round(dimension * scale) for dimension in rgba.size)
    rgba = rgba.convert("RGBa").resize(size, Image.Resampling.LANCZOS).convert("RGBA")
    output.parent.mkdir(parents=True, exist_ok=True)
    rgba.save(output, optimize=True)

    preview_dir.mkdir(parents=True, exist_ok=True)
    for name, background in (("dark", "#1B3D55"), ("cream", "#FFF5DA")):
        composite = Image.new("RGBA", rgba.size, background)
        composite.alpha_composite(rgba)
        composite.convert("RGB").save(preview_dir / f"roll-trigger-{name}.png")

    alpha = np.asarray(rgba.getchannel("A"))
    border = np.concatenate((alpha[0], alpha[-1], alpha[:, 0], alpha[:, -1]))
    if border.max() != 0 or alpha.max() != 255 or not np.any(alpha == 0):
        raise ValueError("The output alpha did not pass transparency checks")
    report = {
        "source": str(source.resolve()),
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "source_size": list(original.size),
        "foreground_bounds": list(bounds),
        "crop_bounds": list(crop),
        "output": str(output.resolve()),
        "output_size": list(rgba.size),
        "output_mode": rgba.mode,
        "output_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "output_bytes": output.stat().st_size,
        "transparent_pixels": int(np.count_nonzero(alpha == 0)),
        "opaque_pixels": int(np.count_nonzero(alpha == 255)),
        "edge_pixels": int(np.count_nonzero((alpha > 0) & (alpha < 255))),
        "border_alpha_max": int(border.max()),
        "source_colors_retained": True,
    }
    report_path = preview_dir / "roll-trigger-extraction.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--preview-dir", type=Path, required=True)
    parser.add_argument("--longest-edge", type=int, default=768)
    args = parser.parse_args()
    extract(args.source, args.output, args.preview_dir, args.longest_edge)
