"""Invalidate only derived import checksums for textures missing from an APK.

Run after the exporter and project editor have exited. This preserves source
images and import settings; Godot rebuilds the requested cache entries next run.
"""
import argparse
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / ".godot/android-preview"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    entries = []
    imported = (ROOT / ".godot/imported").resolve()
    with zipfile.ZipFile(ROOT / "builds/android/manila-preview.apk") as apk:
        for name in apk.namelist():
            if not name.endswith(".import"):
                continue
            metadata = apk.read(name).decode("utf-8").rstrip("\0")
            if 'type="CompressedTexture2D"' not in metadata or re.search(r'^path(?:\.[a-z0-9_]+)?=', metadata, re.M):
                continue
            relative = name.removeprefix("assets/")
            source_import = (ROOT / relative).resolve()
            assert source_import.is_relative_to(ROOT)
            current = source_import.read_text(encoding="utf-8")
            match = re.search(r'^path\.s3tc="res://\.godot/imported/([^"]+)\.s3tc\.ctex"', current, re.M)
            assert match, relative
            checksum = (imported / (match[1] + ".md5")).resolve()
            assert checksum.parent == imported and checksum.suffix == ".md5"
            entries.append({"source_import": relative, "cache_checksum": str(checksum),
                            "checksum_contents": checksum.read_text() if checksum.exists() else None})
    report = {"applied": args.apply, "count": len(entries), "entries": entries}
    (CACHE / "targeted-reimport.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if args.apply:
        for entry in entries:
            Path(entry["cache_checksum"]).unlink(missing_ok=True)
    print(json.dumps({"applied": args.apply, "count": len(entries)}))


if __name__ == "__main__":
    main()
