"""Check APK integrity and prepare its exact assets for a desktop smoke run."""
import hashlib
import json
import re
import zipfile
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APK = ROOT / "builds/android/manila-preview-v2.apk"
CACHE = ROOT / ".godot/android-preview"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apk', type=Path, default=APK)
    args = parser.parse_args()
    apk_path = args.apk.resolve()
    with zipfile.ZipFile(apk_path) as apk:
        assert apk.testzip() is None, "Corrupt APK ZIP entry"
        names = apk.namelist()
        native = [p for p in names if p.startswith("lib/") and p.endswith(".so")]
        assert native and all(p.startswith("lib/arm64-v8a/") for p in native)
        assets = [p for p in names if p.startswith("assets/") and not p.endswith("/")]
        assert "assets/project.binary" in names
        # The selected-resource exporter does not reliably collect script preloads.
        # Validate literal preloads of every included script, including old models
        # still referenced by compile-time constants in the main scene.
        missing_preloads = []
        for entry_name in assets:
            relative = entry_name[len('assets/'):]
            if relative.endswith('.gd.remap'):
                relative = relative[:-len('.remap')]
            elif not relative.endswith('.gd'):
                continue
            script = ROOT / relative
            assert script.is_file(), 'Missing audit source: ' + relative
            source = script.read_text(encoding='utf-8-sig')
            for path in re.findall(r'preload\("(res://[^"\n]+)"\)', source):
                entry = 'assets/' + path[6:]
                if not any(entry + suffix in names for suffix in ('', '.import', '.remap')):
                    missing_preloads.append((relative, path))
        assert not missing_preloads, 'Missing script preloads: ' + repr(missing_preloads)
        assert "assets/demo/tropical_harbor_3d/assets/reference/shore_relief_height.json" in names
        for character in ("carmen", "jack", "lakan", "izefia", "kage"):
            assert f"assets/character_preview/cinematic/media/{character}_intro.ogv" in names
        forbidden = [p for p in assets if p.startswith(("assets/docs/", "assets/tools/", "assets/builds/"))
                     or p.endswith((".keystore", ".blend", ".py", ".ps1"))]
        assert not forbidden, forbidden
        missing = []
        texture_count = 0
        for name in assets:
            if not name.endswith(".import"):
                continue
            metadata = apk.read(name).decode("utf-8").rstrip("\0")
            if 'type="CompressedTexture2D"' not in metadata:
                continue
            texture_count += 1
            remaps = re.findall(r'^path(?:\.[a-z0-9_]+)?="res://([^"]+)"', metadata, re.MULTILINE)
            if not remaps or any("assets/" + path not in names for path in remaps):
                missing.append(name)
        assert not missing, "Missing exported texture payloads: " + repr(missing)
        with zipfile.ZipFile(CACHE / "package-resources.zip", "w", compression=zipfile.ZIP_STORED) as output:
            for name in assets:
                output.writestr(name[len("assets/"):], apk.read(name))
        with apk_path.open("rb") as source:
            digest = hashlib.file_digest(source, "sha256").hexdigest()
        report = {"apk": str(apk_path), "bytes": apk_path.stat().st_size, "sha256": digest,
                  "zip_integrity": True, "native_libraries": native, "asset_count": len(assets),
                  "five_character_videos_present": True, "terrain_height_data_present": True,
                  "texture_count": texture_count, "texture_payloads_present": True,
                  "development_files_excluded": True, "literal_script_preloads_present": True,
                  "android_device_tested": False}
        (CACHE / "package-audit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
