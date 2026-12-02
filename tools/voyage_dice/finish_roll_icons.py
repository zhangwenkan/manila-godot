"""Outline the transparent Blender render for use over the ivory HUD card."""
from pathlib import Path
import sys

from PIL import Image, ImageFilter
import numpy as np


def finish(source, destination):
    image = Image.open(source).convert("RGBA")
    cell = image.width // 3
    assert image.size == (3 * cell, 4 * cell)
    atlas = Image.new("RGBA", image.size)
    rng = np.random.default_rng(2718)
    for row, ink in enumerate(("#204d39", "#213f61", "#795824", "#643b2e")):
        for column in range(3):
            x, y = column * cell, row * cell
            tile = image.crop((x, y, x+cell, y+cell))
            alpha = tile.getchannel("A")
            # Slightly heavier on the shadow side, narrowing at the lit corners.
            yy, xx = np.indices((cell, cell)) / cell
            pressure = np.clip(.13 + .62*yy + .19*xx + .22*np.sin(xx*13 + yy*9 + column), 0, 1)
            weight = Image.fromarray((pressure * 255).astype("uint8"))
            outline = Image.composite(alpha.filter(ImageFilter.MaxFilter(17)),
                                      alpha.filter(ImageFilter.MaxFilter(7)), weight)
            for color, mask in (("#fff9e3", outline.filter(ImageFilter.MaxFilter(9))), (ink, outline)):
                stroke = Image.new("RGBA", tile.size, color)
                stroke.putalpha(mask)
                atlas.alpha_composite(stroke, (x,y))
            pixels = np.array(tile)
            wash = 2.6*np.sin(xx*8 + row)*np.cos(yy*9 + column) + rng.normal(0, 1.3, (cell,cell))
            pixels[:, :, :3] = np.clip(pixels[:, :, :3] + wash[:, :, None], 0, 255).astype("uint8")
            tile = Image.fromarray(pixels)
            atlas.alpha_composite(tile, (x, y))
    atlas.resize((768, 1024), Image.Resampling.LANCZOS).save(destination, optimize=True)


if __name__ == "__main__":
    finish(Path(sys.argv[1]), Path(sys.argv[2]))
