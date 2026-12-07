"""Remove the exterior white matte and build the five-face cargo card atlas."""

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps


SOURCES = (
    ("jade", "翡翠卡-手绘卡通风.png"),
    ("silk", "丝绸卡-手绘卡通风.png"),
    ("ginseng", "人参卡-手绘卡通风.png"),
    ("nutmeg", "肉豆蔻卡-手绘卡通风.png"),
)
# Matches the physical CardFace proportions of 0.23 by 0.35 units.
TILE_SIZE = (460, 700)


def transparent_card(source: Path) -> Image.Image:
    rgb = Image.open(source).convert("RGB")
    pixels = np.asarray(rgb, dtype=np.float32)
    border = Image.fromarray(np.uint8(pixels.min(axis=2) < 200) * 255).copy()
    ImageDraw.floodfill(border, (0, 0), 128)
    silhouette = Image.fromarray(np.uint8(np.asarray(border) != 128) * 255)

    # Retain enclosed cream borders and highlights. Unmatte only the outer edge.
    support = np.asarray(silhouette.filter(ImageFilter.MaxFilter(3))) > 0
    interior = np.asarray(silhouette.filter(ImageFilter.MinFilter(3))) > 0
    edge = support & ~interior
    foreground = np.asarray(rgb.filter(ImageFilter.MinFilter(5)), dtype=np.float32)
    coverage = np.clip((255 - pixels) / np.maximum(255 - foreground, 1), 0, 1).mean(axis=2)
    alpha = interior.astype(np.float32)
    alpha[edge] = coverage[edge]
    pixels[edge] = np.clip(
        (pixels[edge] - 255 * (1 - alpha[edge, None]))
        / np.maximum(alpha[edge, None], 0.001),
        0, 255,
    )
    rgba = np.dstack((pixels, alpha * 255)).round().astype(np.uint8)
    rgba[alpha == 0] = 0
    return Image.fromarray(rgba)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("previous_atlas", type=Path)
    parser.add_argument("atlas", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    previous = Image.open(args.previous_atlas).convert("RGBA")
    back_width = previous.width // 5
    back = previous.crop((back_width * 4, 0, previous.width, previous.height))
    atlas = Image.new("RGBA", (TILE_SIZE[0] * 5, TILE_SIZE[1]))
    preview = Image.new("RGBA", (TILE_SIZE[0] * 4, TILE_SIZE[1]), "#657d84")

    for index, (cargo, filename) in enumerate(SOURCES):
        card = transparent_card(args.source / filename)
        card.save(args.output / f"{cargo}.png")
        bounds = card.getbbox()
        cropped = card.crop(bounds)
        fitted = ImageOps.contain(cropped, (TILE_SIZE[0] - 12, TILE_SIZE[1] - 12), Image.Resampling.LANCZOS)
        tile = Image.new("RGBA", TILE_SIZE)
        tile.paste(fitted, ((TILE_SIZE[0] - fitted.width) // 2, (TILE_SIZE[1] - fitted.height) // 2))
        atlas.paste(tile, (index * TILE_SIZE[0], 0))
        preview.alpha_composite(tile, (index * TILE_SIZE[0], 0))
        print(cargo, "bounds", bounds, "tile artwork", fitted.size)

    atlas.paste(back.resize(TILE_SIZE, Image.Resampling.LANCZOS), (4 * TILE_SIZE[0], 0))
    atlas.save(args.atlas)
    preview.convert("RGB").save(args.output / "cards-preview.png")
    print("Atlas", atlas.size, atlas.mode)


if __name__ == "__main__":
    main()
