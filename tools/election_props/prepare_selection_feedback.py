"""Raster masks projected onto the existing cargo, table and confirmation surfaces."""
from pathlib import Path

import numpy as np
from PIL import Image


OUTPUT = Path(__file__).resolve().parents[2] / 'demo/tropical_harbor_3d/assets/auction'
RESOLUTION = 512
coordinates = (np.arange(RESOLUTION) + .5) / RESOLUTION - .5
x, y = np.meshgrid(coordinates, coordinates)


def rounded_distance(width, depth, radius, extent):
    qx = np.abs(x * extent[0]) - (width / 2 - radius)
    qy = np.abs(y * extent[1]) - (depth / 2 - radius)
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - radius


def save(name, color, alpha):
    pixels = np.empty((RESOLUTION, RESOLUTION, 4), dtype=np.uint8)
    pixels[:, :, :3] = np.clip(color, 0, 255)
    pixels[:, :, 3] = np.clip(alpha * 255, 0, 255)
    Image.fromarray(pixels).save(OUTPUT / name)


def border(name, width, depth, radius, extent, line_width):
    distance = np.abs(rounded_distance(width, depth, radius, extent))
    antialias = max(extent) / RESOLUTION
    ink = np.clip((line_width / 2 + .0035 - distance) / antialias, 0, 1)
    cream = np.clip((line_width / 2 - distance) / antialias, 0, 1)
    dark = np.array([62, 43, 28])
    bright = np.array([255, 239, 186])
    color = dark + cream[:, :, None] * (bright - dark)
    save(name + '.png', color, ink)
    save(name + '_emission.png', bright * cream[:, :, None], ink)


border('cargo_selection_border', .280, .280, .029, (.324, .324), .012)
seal_distance = np.abs(np.hypot(x * .302, y * .302) - .098)
seal_glow = np.exp(-(seal_distance / .0032) ** 2)
seal_color = np.array([255, 216, 122]) * seal_glow[:, :, None]
save('submit_selection_border.png', seal_color, seal_glow)
save('submit_selection_border_emission.png', seal_color, seal_glow)
distance = rounded_distance(.302, .302, .038, (.40, .40))
glow = np.exp(-np.maximum(distance, 0) ** 2 / (.018 ** 2))
save('cargo_selection_glow.png', np.array([255, 220, 139]) * glow[:, :, None], glow * .58)
distance = np.abs(rounded_distance(.302, .302, .032, (.35, .35)))
corner = np.clip((.005 - distance) / .0007, 0, 1)
corner *= np.clip((np.minimum(np.abs(x), np.abs(y)) - .24) / .04, 0, 1)
save('cargo_selection_corners.png', np.array([255, 244, 207]) * corner[:, :, None], corner)
print('Saved six selection projection masks at', OUTPUT)
