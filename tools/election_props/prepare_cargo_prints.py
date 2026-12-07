"""Prepare three supplied cargo paintings for opaque printing on modeled cards.

All coordinates are native source pixels. The central paintings, their ink
outlines, painted highlights, and painted shadows are copied without resampling.
Only empty paper next to the geometric frame is blended into sampled paper.
"""

import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image


ROOT = Path(__file__).resolve().parents[2]
DOWNLOADS = Path(r"C:/Users/derwyn king/Downloads")
OUTPUT = ROOT / "docs/previews/cargo-cards-simple-20261204"

# The paper boundaries differ between the supplied paintings. In particular,
# ginseng's head and bottom shadow need a much smaller blend than jade used.
CARDS = {
    "silk": {
        "source_name": "丝绸卡-简约卡通风-透明底.png",
        "source_crop": [136, 135, 1401, 1943],
        "inner_frame": [181.5, 413.5, 1356, 1672.5],
        "horizontal_lines": [[177, 201], [402, 425], [1661, 1684], [1878, 1906]],
        "vertical_lines": [[168, 195], [1342, 1370]],
        "field_box": [198, 429, 1338, 1657],
        "blank_paper_blend_pixels": 24,
        "artwork_search_box": [210, 445, 1330, 1645],
        "artwork_green_threshold": 214,
        "preserved_artwork_rectangle": [264, 580, 1268, 1575],
        "header_fill_box": [181, 189, 1356, 1892],
        "field_fill_box": [181, 413, 1356, 1673],
    },
    "ginseng": {
        "source_name": "人参卡-简约卡通风-透明底.png",
        "source_crop": [136, 130, 1400, 1991],
        "inner_frame": [181, 412, 1355.5, 1715],
        "horizontal_lines": [[174, 197], [401, 423], [1704, 1726], [1926, 1949]],
        "vertical_lines": [[168, 194], [1342, 1369]],
        "field_box": [197, 427, 1338, 1700],
        "blank_paper_blend_pixels": 8,
        "artwork_search_box": [205, 440, 1330, 1693],
        "artwork_green_threshold": 225,
        "preserved_artwork_rectangle": [229, 454, 1304, 1691],
        "header_fill_box": [181, 185, 1356, 1938],
        "field_fill_box": [181, 412, 1356, 1715],
    },
    "nutmeg": {
        "source_name": "肉豆蔻卡-简约卡通风-透明底.png",
        "source_crop": [135, 133, 1402, 1943],
        "inner_frame": [180.5, 413, 1357, 1672.5],
        "horizontal_lines": [[177, 200], [402, 424], [1661, 1684], [1879, 1906]],
        "vertical_lines": [[168, 193], [1344, 1370]],
        "field_box": [196, 428, 1340, 1657],
        "blank_paper_blend_pixels": 24,
        "artwork_search_box": [210, 445, 1330, 1645],
        "artwork_green_threshold": 225,
        "preserved_artwork_rectangle": [221, 551, 1295, 1560],
        "header_fill_box": [181, 189, 1357, 1893],
        "field_fill_box": [181, 413, 1357, 1673],
    },
}


def sample_color(pixels, box):
    left, top, right, bottom = box
    sample = pixels[top:bottom, left:right]
    return np.rint(np.median(sample.reshape(-1, 3), axis=0)).astype(np.uint8)


def fill_source_rectangle(canvas, crop, box, color):
    left, top, _, _ = crop
    x0, y0, x1, y1 = box
    canvas[y0 - top:y1 - top, x0 - left:x1 - left] = color


def prepare_card(name, spec):
    source = DOWNLOADS / spec["source_name"]
    source_image = Image.open(source)
    pixels = np.asarray(source_image.convert("RGB"))
    crop = spec["source_crop"]
    left, top, right, bottom = crop
    cropped = pixels[top:bottom, left:right]

    paper = sample_color(pixels, [300, 450, 700, 540])
    header_paper = sample_color(pixels, [400, 205, 650, 260])
    outer_paper = sample_color(pixels, [145, 500, 162, 1500])
    frame_color = sample_color(pixels, [175, 500, 185, 1500])

    prepared = np.empty_like(cropped)
    prepared[:] = outer_paper
    fill_source_rectangle(prepared, crop, spec["header_fill_box"], header_paper)
    fill_source_rectangle(prepared, crop, spec["field_fill_box"], paper)

    # The preserved rectangle contains every artwork extremity plus eight pixels
    # of spare paper. Ginseng needs a narrower blend to protect its lowest shadow.
    x0, y0, x1, y1 = spec["field_box"]
    yy, xx = np.mgrid[top:bottom, left:right]
    margin = np.minimum.reduce((xx - x0, x1 - 1 - xx, yy - y0, y1 - 1 - yy))
    blend_width = spec["blank_paper_blend_pixels"]
    weight = np.clip(margin / float(blend_width), 0, 1)
    weight = weight * weight * (3 - 2 * weight)
    prepared = np.rint(
        cropped.astype(np.float32) * weight[..., None]
        + prepared.astype(np.float32) * (1 - weight[..., None])
    ).astype(np.uint8)

    x0, y0, x1, y1 = spec["artwork_search_box"]
    search_pixels = pixels[y0:y1, x0:x1]
    art_y, art_x = np.where(search_pixels[..., 1] < spec["artwork_green_threshold"])
    artwork_bbox = [int(art_x.min()) + x0, int(art_y.min()) + y0,
                    int(art_x.max()) + x0 + 1, int(art_y.max()) + y0 + 1]

    x0, y0, x1, y1 = spec["preserved_artwork_rectangle"]
    assert x0 <= artwork_bbox[0] and y0 <= artwork_bbox[1]
    assert x1 >= artwork_bbox[2] and y1 >= artwork_bbox[3]
    exact_source = pixels[y0:y1, x0:x1]
    exact_output = prepared[y0 - top:y1 - top, x0 - left:x1 - left]
    assert np.array_equal(exact_source, exact_output), name
    changed_artwork_pixels = int(np.any(exact_source != exact_output, axis=2).sum())

    target = OUTPUT / f"{name}-printed-face.png"
    Image.fromarray(prepared).save(target)
    saved = np.asarray(Image.open(target))
    assert np.array_equal(saved, prepared)
    report = {
        "source": str(source),
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "source_size": list(source_image.size),
        "source_crop": crop,
        "output": str(target),
        "output_size": [right - left, bottom - top],
        "output_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        "coordinates": "Source pixels, right and bottom bounds exclusive",
        "inner_frame_centerlines": spec["inner_frame"],
        "horizontal_line_y_ranges": spec["horizontal_lines"],
        "vertical_line_x_ranges": spec["vertical_lines"],
        "field_original_pixels_box": spec["field_box"],
        "blank_paper_blend_pixels": blend_width,
        "frame_rgb": frame_color.tolist(),
        "paper_rgb": paper.tolist(),
        "header_footer_rgb": header_paper.tolist(),
        "outer_paper_rgb": outer_paper.tolist(),
        "artwork_bbox_including_painted_shadow": artwork_bbox,
        "preserved_artwork_rectangle": spec["preserved_artwork_rectangle"],
        "checked_artwork_pixel_count": int(exact_source.shape[0] * exact_source.shape[1]),
        "changed_artwork_pixel_count": changed_artwork_pixels,
        "preserved_rgb_sha256": hashlib.sha256(exact_output.tobytes()).hexdigest(),
        "pixel_preservation": "Original RGB pixels copied exactly, including ink, highlights and shadows",
        "alpha_handling": "Opaque RGB print, matching jade. Source alpha discarded without compositing or RGB changes.",
        "frame_handling": "Original perimeter, corner ornaments, cross motifs and cloud motifs removed for geometry",
    }
    return report


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    report = {name: prepare_card(name, spec) for name, spec in CARDS.items()}
    (OUTPUT / "print-check.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
