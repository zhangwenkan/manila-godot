"""Prepare a local ComfyUI /prompt request for a Manila character intro."""

import argparse
import json
import secrets
import uuid
from pathlib import Path, PurePosixPath


TEMPLATE = Path(__file__).with_name("minimax-h3.api.json")


def build_graph(take, direction, opening, identity, closing, prop=None, seed=None):
    if not take or take.strip() != take or take in (".", "..") or any(
        ord(char) < 32 or char in '<>:"/\\|?*' for char in take
    ) or take.endswith("."):
        raise ValueError("Use a file-safe take name, without a directory or extension separator at the end.")
    if not direction.strip():
        raise ValueError("The direction file is empty.")
    if seed is None:
        seed = secrets.randbits(63)
    if not 0 <= seed <= 2**64 - 1:
        raise ValueError("The noise seed must be an unsigned 64-bit integer.")

    graph = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    inputs = graph["131"]["inputs"]
    inputs["prompt"] = direction.strip()
    graph["129"]["inputs"]["noise_seed"] = seed
    images = {"142": opening, "145": identity, "146": closing}
    if prop:
        images["148"] = prop
        inputs["ref_images.ref_image_2"] = ["148", 0]
    for node_id, filename in images.items():
        relative = PurePosixPath(filename.replace("\\", "/"))
        if not relative.name or relative.is_absolute() or ".." in relative.parts or ":" in filename:
            raise ValueError(f"Expected an image name relative to ComfyUI/input, got {filename!r}.")
        graph[node_id] = {"class_type": "LoadImage", "inputs": {"image": relative.as_posix()}}
    graph["92"]["inputs"]["filename_prefix"] = f"video/{take}"
    graph["143"]["inputs"]["filename_prefix"] = f"{take}/frame"
    graph["144"]["inputs"]["filename_prefix"] = f"audio/{take}"
    return graph


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--take", required=True, help="Unique output label for this take")
    parser.add_argument("--direction", required=True, type=Path, help="Completed UTF-8 shot direction")
    for field in ("opening", "identity", "closing", "prop"):
        parser.add_argument(f"--{field}", required=field != "prop", help=f"ComfyUI input image for {field}")
    parser.add_argument("--seed", type=int, help="Defaults to a fresh seed, recorded in the request")
    parser.add_argument("--out", required=True, type=Path, help="New API request JSON in the working take folder")
    args = parser.parse_args()
    try:
        direction = args.direction.read_text(encoding="utf-8-sig")
        graph = build_graph(args.take, direction, args.opening, args.identity, args.closing, args.prop, args.seed)
        prompt_id = str(uuid.uuid4())
        request = {"prompt_id": prompt_id, "prompt": graph}
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("x", encoding="utf-8") as output:
            json.dump(request, output, indent=2, ensure_ascii=False)
            output.write("\n")
    except (ValueError, OSError) as error:
        parser.exit(1, f"{error}\n")
    print(f"{args.out}\nprompt_id={prompt_id}\nseed={graph['129']['inputs']['noise_seed']}")


if __name__ == "__main__":
    main()
