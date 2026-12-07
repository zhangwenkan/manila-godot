"""Prepare the supplied anchor card artwork and a shallow relief height map."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


MAX_RELIEF = 0.00065
RELIEF_HEIGHTS = {"gold_frame": 0.00065, "anchor": 0.00055, "waves": 0.00022}


def image_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fill_enclosed(mask: np.ndarray) -> np.ndarray:
    boundary = Image.fromarray(mask.astype(np.uint8) * 255).copy()
    ImageDraw.floodfill(boundary, (0, 0), 128)
    return np.asarray(boundary) != 128


def filter_mask(mask: np.ndarray, size: int, expand: bool) -> np.ndarray:
    operation = ImageFilter.MaxFilter(size) if expand else ImageFilter.MinFilter(size)
    return np.asarray(Image.fromarray(mask.astype(np.uint8) * 255).filter(operation)) > 0


def shift(array: np.ndarray, dx: int, dy: int) -> np.ndarray:
    padded = np.pad(array, ((abs(dy), abs(dy)), (abs(dx), abs(dx))))
    top, left = abs(dy) - dy, abs(dx) - dx
    return padded[top:top + array.shape[0], left:left + array.shape[1]]


def nearest_edge_colors(rgb: np.ndarray, interior: np.ndarray, target: np.ndarray) -> np.ndarray:
    result = rgb.copy()
    pending = target.copy()
    offsets = [(dx, dy) for dy in range(-6, 7) for dx in range(-6, 7)]
    offsets.sort(key=lambda offset: offset[0] ** 2 + offset[1] ** 2)
    for dx, dy in offsets:
        available = pending & shift(interior, dx, dy)
        if available.any():
            for channel in range(3):
                shifted = shift(rgb[:, :, channel], dx, dy)
                result[:, :, channel][available] = shifted[available]
            pending[available] = False
        if not pending.any():
            break
    if pending.any():
        raise RuntimeError("Could not find a solid perimeter color for all antialiased pixels")
    return result


def extend_edge_colors(rgb: np.ndarray, known: np.ndarray) -> np.ndarray:
    result = rgb.astype(np.float32).copy()
    assigned = known.copy()
    while not assigned.all():
        total = np.zeros_like(result)
        count = np.zeros(assigned.shape, dtype=np.float32)
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            available = shift(assigned, dx, dy)
            count += available
            for channel in range(3):
                total[:, :, channel] += shift(result[:, :, channel], dx, dy) * available
        added = ~assigned & (count > 0)
        result[added] = total[added] / count[added, None]
        assigned[added] = True
    return np.round(result).astype(np.uint8)


def prepare_artwork(source: Path):
    original = Image.open(source).convert("RGB")
    source_pixels = np.asarray(original).astype(np.float32)
    chroma = source_pixels.max(axis=2) - source_pixels.min(axis=2)
    ys, xs = np.where(chroma > 35)
    raw_bounds = (int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1))
    pad = 5
    working_bounds = (raw_bounds[0] - pad, raw_bounds[1] - pad,
                      raw_bounds[2] + pad, raw_bounds[3] + pad)
    crop = original.crop(working_bounds)
    pixels = np.asarray(crop).astype(np.float32)
    silhouette = fill_enclosed((pixels.max(axis=2) - pixels.min(axis=2)) > 35)
    interior = filter_mask(silhouette, 5, False)
    support = filter_mask(silhouette, 5, True)
    edge = support & ~interior
    foreground = nearest_edge_colors(pixels, interior, edge)

    # Neutral checkerboard contributes no chroma. Use nearby opaque brown edge
    # colors to recover coverage without changing any protected interior pixels.
    source_chroma = pixels - pixels.mean(axis=2, keepdims=True)
    foreground_chroma = foreground - foreground.mean(axis=2, keepdims=True)
    coverage = np.sum(source_chroma * foreground_chroma, axis=2) / np.maximum(
        np.sum(foreground_chroma ** 2, axis=2), 1)
    alpha = interior.astype(np.float32)
    alpha[edge] = np.clip(coverage[edge], 0, 1)
    alpha[alpha < 0.1] = 0
    corrected = pixels.copy()
    corrected[edge] = foreground[edge]
    rgba = np.dstack((corrected, alpha * 255)).round().astype(np.uint8)
    rgba[alpha == 0] = 0
    transparent = Image.fromarray(rgba)
    relative_bounds = transparent.getbbox()
    transparent = transparent.crop(relative_bounds)
    bounds = (working_bounds[0] + relative_bounds[0], working_bounds[1] + relative_bounds[1],
              working_bounds[0] + relative_bounds[2], working_bounds[1] + relative_bounds[3])
    rgba = np.asarray(transparent)
    print_pixels = extend_edge_colors(rgba[:, :, :3], rgba[:, :, 3] > 0)
    protected = interior[relative_bounds[1]:relative_bounds[3], relative_bounds[0]:relative_bounds[2]]
    original_crop = np.asarray(original.crop(bounds))
    unchanged = bool(np.array_equal(print_pixels[protected], original_crop[protected]))
    return transparent, Image.fromarray(print_pixels), bounds, raw_bounds, protected, unchanged


def prepare_relief(artwork: Image.Image, alpha: Image.Image):
    pixels = np.asarray(artwork).astype(np.float32)
    red, green, blue = pixels[:, :, 0], pixels[:, :, 1], pixels[:, :, 2]
    height, width = red.shape
    yy, xx = np.mgrid[:height, :width]
    opaque = np.asarray(alpha) > 128

    # The warm inner outline closes around the complete cream/wave panel.
    # Flooding from the center preserves the four connected ornamental corners.
    warm_outline = (red - green > 31) & (red - blue > 60)
    warm_outline = filter_mask(warm_outline, 3, True)
    barrier = Image.fromarray(warm_outline.astype(np.uint8) * 255).copy()
    ImageDraw.floodfill(barrier, (width // 2, int(height * 0.20)), 128)
    inner_panel = np.asarray(barrier) == 128
    frame_candidates = Image.fromarray((opaque & ~inner_panel).astype(np.uint8) * 255).copy()
    ImageDraw.floodfill(frame_candidates, (width // 2, 12), 128)
    frame = np.asarray(frame_candidates) == 128

    anchor = (blue - red > 8) & (green < 190)
    anchor &= (yy > height * 0.25) & (yy < height * 0.665)
    anchor &= (xx > width * 0.20) & (xx < width * 0.80)
    anchor = filter_mask(filter_mask(anchor, 3, True), 3, False)

    waves = (blue - red > 3) & (green - red > 8) & (yy > height * 0.667)
    # Keep painted white wave highlights on the same shallow raised surface.
    for x in range(width):
        water_rows = np.flatnonzero(waves[:, x])
        if water_rows.size:
            waves[water_rows[0]:water_rows[-1] + 1, x] = True
    waves &= inner_panel

    layer_masks = {"gold_frame": frame, "anchor": anchor, "waves": waves}
    relief = np.zeros(red.shape, dtype=np.float32)
    for name, mask in layer_masks.items():
        softened = np.asarray(
            Image.fromarray(mask.astype(np.uint8) * 255).filter(ImageFilter.GaussianBlur(1.3)),
            dtype=np.float32,
        ) / 255
        relief = np.maximum(relief, softened * RELIEF_HEIGHTS[name])

    # Fade relief to the paper surface near the complete rounded silhouette.
    erosion = opaque.copy()
    inset = np.zeros(opaque.shape, dtype=np.float32)
    for _ in range(8):
        erosion = filter_mask(erosion, 3, False)
        erosion[[0, -1], :] = False
        erosion[:, [0, -1]] = False
        inset += erosion / 8
    relief *= inset
    encoded = np.round(np.clip(relief / MAX_RELIEF, 0, 1) * 255).astype(np.uint8)
    mask_preview = np.zeros_like(pixels, dtype=np.uint8)
    mask_preview[frame] = (238, 185, 60)
    mask_preview[anchor] = (55, 80, 135)
    mask_preview[waves] = (66, 175, 182)
    return Image.fromarray(encoded), Image.fromarray(mask_preview), layer_masks


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    shutil.copy2(args.source, args.output / "original.jpg")
    transparent, print_image, bounds, raw_bounds, protected, unchanged = prepare_artwork(args.source)
    transparent.save(args.output / "card-back-transparent.png")
    print_image.save(args.output / "card-back-print.png")
    relief, masks, layer_masks = prepare_relief(print_image, transparent.getchannel("A"))
    relief.save(args.output / "relief-height.png")
    masks.save(args.output / "relief-regions.png")
    record = {
        "source": str(args.source),
        "source_sha256": image_hash(args.source),
        "source_size": list(Image.open(args.source).size),
        "saturated_boundary_bbox_exclusive": raw_bounds,
        "cropped_bbox_exclusive": bounds,
        "output_size": list(transparent.size),
        "width_height_ratio": transparent.width / transparent.height,
        "estimated_outer_corner_radius_source_pixels": [65, 70],
        "interior_preserved_exactly": unchanged,
        "protected_interior_pixel_count": int(protected.sum()),
        "alpha_method": "Exterior flood fill, chroma coverage against neutral checkerboard, edge-only decontamination",
        "print_corner_fill": "Iterative nearest perimeter color extension, no alpha in print image",
        "relief_heights_blender_units": {"cream_paper": 0, **RELIEF_HEIGHTS},
        "relief_encoding": {"0": 0, "255": MAX_RELIEF},
        "relief_transition_sigma_source_pixels": 1.3,
        "relief_outer_edge_fade_source_pixels": 8,
        "relief_region_pixel_counts": {name: int(mask.sum()) for name, mask in layer_masks.items()},
        "outputs": {name: image_hash(args.output / name) for name in (
            "card-back-transparent.png", "card-back-print.png", "relief-height.png", "relief-regions.png")},
    }
    (args.output / "processing-record.json").write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(record, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
