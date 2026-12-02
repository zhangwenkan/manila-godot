"""Remove the retained blue sky in the moving ear-to-collar background gap."""
import importlib.util
import json
import shutil
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

BASE = Path(__file__).resolve().parent
WORK = BASE / "take-a"
spec = importlib.util.spec_from_file_location("lakan_export", BASE / "finish.py")
export = importlib.util.module_from_spec(spec)
spec.loader.exec_module(export)
helpers = export.helpers


def main():
    verification_path = WORK / "verification.json"
    original_record = helpers.load(verification_path)
    if "ending_refinement" in original_record:
        raise RuntimeError("The refined export is already recorded")
    backup = WORK / "before-refinement"
    backup.mkdir(exist_ok=True)
    for name in ("candidate.mp4", "verification.json", *export.ARTIFACTS):
        destination = backup / name
        if destination.exists():
            assert helpers.digest(destination) == helpers.digest(WORK / name)
        else:
            shutil.copy2(WORK / name, destination)
    job = helpers.load(WORK / "job.json")
    pattern, native_audio, _ = helpers.sources(job)
    history = helpers.load(WORK / "history.json")
    output = Path("E:/AI/minimax-h3-minimal/ComfyUI_windows_portable/ComfyUI/output")
    frame_folder = WORK / "refined-frames"
    mask_folder = WORK / "refinement-masks"
    frame_folder.mkdir(exist_ok=True)
    mask_folder.mkdir(exist_ok=True)
    changes = []
    examples = []
    for index, entry in enumerate(history["outputs"]["143"]["images"][:120]):
        source = output / entry["subfolder"] / entry["filename"]
        original = Image.open(source).convert("RGB")
        rgb = np.asarray(original, dtype=np.float32)
        result = rgb.copy()
        alpha = np.zeros((480, 640), dtype=np.float32)
        if index >= 97:
            # This narrow reviewed region follows only the picture-left ear,
            # nape and collar gap during the final camera move.
            x0, y0, x1, y1 = 320, 186, 389, 247
            local = rgb[y0:y1, x0:x1]
            red, green, blue = np.moveaxis(local, -1, 0)
            blue_pixels = (green - red > 5) & (blue - red > 17) & (blue > 90)
            if np.count_nonzero(blue_pixels) > 5:
                samples = local[blue_pixels]
                sky = np.median(samples[samples[:, 1] >= np.percentile(samples[:, 1], 65)], axis=0)
                fraction = np.clip((blue - green + 3) / max(float(sky[2] - sky[1] + 3), 1), 0, 1)
                fraction *= np.clip((green - red - 1) / 9, 0, 1)
                fraction *= np.clip((blue - 55) / 65, 0, 1)
                progress = np.clip((index - 96) / 8, 0, 1)
                progress = progress * progress * (3 - 2 * progress)
                fraction *= progress
                # Sample the genuine defocused scenery immediately to the
                # left of this gap at each height, retaining its changing tone.
                background_rows = np.median(rgb[y0:y1, 275:295], axis=1)
                replacement = np.repeat(background_rows[:, None, :], x1 - x0, axis=1)
                result[y0:y1, x0:x1] += fraction[:, :, None] * (replacement - sky)
                alpha[y0:y1, x0:x1] = fraction
        corrected = np.uint8(np.clip(np.rint(result), 0, 255))
        changed = np.any(corrected != np.uint8(rgb), axis=-1)
        assert not changed[:186].any() and not changed[247:].any()
        assert not changed[:, :320].any() and not changed[:, 389:].any()
        ys, xs = np.where(changed)
        changes.append({
            "frame": index,
            "changed_pixels": int(changed.sum()),
            "bbox_inclusive": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())] if len(xs) else None,
            "source_sha256": helpers.digest(source),
        })
        Image.fromarray(corrected).save(frame_folder / f"frame_{index + 1:05d}.png")
        Image.fromarray(np.uint8(np.rint(alpha * 255))).save(mask_folder / f"mask_{index:03d}.png")
        if index in (97, 100, 104, 108, 112, 116, 119):
            examples.append((index, original, Image.fromarray(corrected)))

    sheet = Image.new("RGB", (1000, 7 * 260), "#24221e")
    draw = ImageDraw.Draw(sheet)
    for row, (index, before, after) in enumerate(examples):
        y = row * 260
        draw.text((8, y + 4), f"frame {index} / before / after / full frame", fill="white")
        box = (320, 175, 400, 255)
        sheet.paste(before.crop(box).resize((240, 240), Image.Resampling.NEAREST), (0, y + 20))
        sheet.paste(after.crop(box).resize((240, 240), Image.Resampling.NEAREST), (250, y + 20))
        sheet.paste(after.resize((320, 240)), (510, y + 20))
    sheet.save(WORK / "hair-refinement-review.jpg", quality=96)

    temporary = WORK / "refined.writing.mp4"
    export.media.encode(frame_folder / "frame_%05d.png", native_audio, temporary, original_record["applied_gain_db"])
    frames, levels = export.media.verify(temporary)
    audio = export.media.measure_audio(temporary)
    assert audio["true_peak_dbtp"] <= export.PEAK_LIMIT_DBTP
    export.review(frames, export.media.read_references())
    temporary.replace(WORK / "candidate.mp4")
    report = {
        "method": "Local blue-sky contribution replacement restricted to the reviewed ear-to-collar gap, with an 8-frame onset and per-frame sampling of the actual adjacent defocused background.",
        "processed_frame_indices": [97, 119],
        "allowed_bounds_exclusive": [320, 186, 389, 247],
        "changed_pixels_total": sum(item["changed_pixels"] for item in changes),
        "frames": changes,
        "before_candidate_sha256": original_record["sha256"],
        "after_candidate_sha256": helpers.digest(WORK / "candidate.mp4"),
        "submitted_inputs_unchanged": all(helpers.digest(WORK / (name + ".png")) == expected for name, expected in job["inputs"].items()),
        "source_request_unchanged": helpers.digest(WORK / "request.json") == job["request_sha256"],
        "script_sha256": helpers.digest(Path(__file__)),
    }
    (WORK / "ending-refinement.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    updated = dict(original_record)
    updated.update(sha256=report["after_candidate_sha256"], encoded_audio_first_five_seconds=audio, **levels)
    updated["review_artifacts"] = {name: helpers.digest(WORK / name) for name in export.ARTIFACTS}
    updated["ending_refinement"] = {
        "report": "ending-refinement.json", "sha256": helpers.digest(WORK / "ending-refinement.json"),
        "before_candidate_sha256": original_record["sha256"],
        "method": report["method"], "changed_pixels_total": report["changed_pixels_total"],
    }
    verification_path.write_text(json.dumps(updated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"sha256": updated["sha256"], "changed_pixels_total": report["changed_pixels_total"], "audio": audio}))


if __name__ == "__main__":
    main()
