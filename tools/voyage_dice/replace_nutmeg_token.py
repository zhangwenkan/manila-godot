"""Prepare transparent cargo art and replace the fourth atlas tile by default."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def prepare_tile(source: Path) -> tuple[Image.Image, dict]:
    """Fit source art into a centered tile while preserving its alpha holes."""
    artwork = Image.open(source).convert("RGBA")
    pixels = np.asarray(artwork).copy()
    alpha = pixels[:, :, 3]
    original_bounds = artwork.getchannel("A").getbbox()

    # Ignore isolated alpha=1 dust while retaining alpha beside the drawn edge.
    core = Image.fromarray(np.uint8(alpha > 1) * 255)
    core_bounds = core.getbbox()
    if core_bounds is None:
        raise ValueError("The supplied artwork has no visible foreground")
    edge_neighborhood = np.asarray(core.filter(ImageFilter.MaxFilter(9))) > 0
    dust = (alpha == 1) & ~edge_neighborhood
    pixels[dust, 3] = 0
    artwork = Image.fromarray(pixels)
    padding = 8
    crop_bounds = (
        max(0, core_bounds[0] - padding),
        max(0, core_bounds[1] - padding),
        min(artwork.width, core_bounds[2] + padding),
        min(artwork.height, core_bounds[3] + padding),
    )
    piece = artwork.crop(crop_bounds)
    scale = 224 / max(piece.size)
    piece_size = tuple(round(dimension * scale) for dimension in piece.size)
    piece = piece.convert("RGBa").resize(piece_size, Image.Resampling.LANCZOS).convert("RGBA")
    tile = Image.new("RGBA", (256, 256))
    placement = ((256 - piece.width) // 2, (256 - piece.height) // 2)
    tile.paste(piece, placement)
    tile_alpha = np.asarray(tile.getchannel("A"))
    border = np.concatenate((tile_alpha[0], tile_alpha[-1], tile_alpha[:, 0], tile_alpha[:, -1]))
    report = {
        "source_size": list(artwork.size),
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "source_alpha_range": [int(alpha.min()), int(alpha.max())],
        "source_nonzero_bounds": list(original_bounds),
        "visible_bounds_alpha_above_1": list(core_bounds),
        "isolated_alpha_1_pixels_removed": int(np.count_nonzero(dust)),
        "crop_bounds": list(crop_bounds),
        "scaled_piece_size": list(piece_size),
        "tile_placement": list(placement),
        "tile_nonzero_bounds": list(tile.getchannel("A").getbbox()),
        "tile_alpha_range": [int(tile_alpha.min()), int(tile_alpha.max())],
        "tile_transparent_pixels": int(np.count_nonzero(tile_alpha == 0)),
        "tile_nonzero_pixels": int(np.count_nonzero(tile_alpha)),
        "tile_border_alpha_max": int(border.max()),
    }
    return tile, report


def replace(source: Path, atlas_path: Path, work_dir: Path) -> None:
    work_dir.mkdir(parents=True, exist_ok=True)
    backup = work_dir / "cargo_tokens.before.png"
    if not backup.exists():
        shutil.copy2(atlas_path, backup)

    atlas = Image.open(atlas_path).convert("RGBA")
    if atlas.size != (1024, 256):
        raise ValueError("Expected a 1024 by 256 four-tile atlas")
    original_pixels = np.asarray(atlas).copy()
    tile, report = prepare_tile(source)
    atlas.paste(tile, (768, 0))
    atlas.save(atlas_path, optimize=True)

    saved_pixels = np.asarray(Image.open(atlas_path).convert("RGBA"))
    unchanged = np.array_equal(saved_pixels[:, :768], original_pixels[:, :768])
    if not unchanged:
        raise ValueError("Another cargo tile changed")
    tile.save(work_dir / "nutmeg-transparent.png")
    preview = Image.new("RGBA", (512, 320), "#1B3D55")
    preview.alpha_composite(tile, (0, 0))
    small = tile.convert("RGBa").resize((48, 48), Image.Resampling.LANCZOS).convert("RGBA")
    preview.alpha_composite(small, (320, 104))
    draw = ImageDraw.Draw(preview)
    draw.text((94, 280), "256 px", fill="white")
    draw.text((324, 164), "48 px", fill="white")
    preview.convert("RGB").save(work_dir / "nutmeg-deep-sea.png")
    report.update({
        "first_three_tiles_pixel_identical": bool(unchanged),
        "first_three_tiles_changed_channels": int(np.count_nonzero(saved_pixels[:, :768] != original_pixels[:, :768])),
        "atlas_size": list(atlas.size),
        "atlas_bytes": atlas_path.stat().st_size,
        "atlas_sha256": hashlib.sha256(atlas_path.read_bytes()).hexdigest(),
        "backup": str(backup.resolve()),
    })
    (work_dir / "nutmeg-replacement.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("atlas", type=Path)
    parser.add_argument("--work-dir", type=Path, required=True)
    args = parser.parse_args()
    replace(args.source, args.atlas, args.work_dir)
