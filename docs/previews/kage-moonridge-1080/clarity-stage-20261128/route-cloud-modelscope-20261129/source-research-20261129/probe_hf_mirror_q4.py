"""Bounded public mirror probe: HEAD then Range bytes=0-15; never downloads weights."""
import datetime
import json
import time
from pathlib import Path
from urllib.parse import urlsplit

import requests

URL = (
    "https://hf-mirror.com/ChrisColeTech/minimax-h3-turbo-GGUF/resolve/"
    "490f6dca88bd4ee9aac76a0055e5ee5793a18237/"
    "split/diffusion_models/minimax_h3_fl2va_turbo_Q4_K_M.gguf"
)
SIZE = 11388228544
SHA256 = "bda3ab221a917b5b6e7ec82011438cf6ed2d1e7ea579cf4f69297c7e3eaa2ba2"


def safe_url(value):
    parts = urlsplit(value)
    return {"scheme": parts.scheme, "host": parts.hostname, "path": parts.path}


def main():
    report = {
        "checked_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "third_party_mirror": True,
        "initial_url": URL,
        "expected_size": SIZE,
        "expected_original_sha256": SHA256,
        "full_file_hash_verified": False,
        "credentials_used": False,
        "proxy_environment_used": False,
        "attempts": [],
    }
    session = requests.Session()
    session.trust_env = False
    session.max_redirects = 3
    for method in ("HEAD", "GET"):
        headers = {"Accept-Encoding": "identity", "User-Agent": "Q4-source-metadata-probe/1.0"}
        if method == "GET":
            headers["Range"] = "bytes=0-15"
        item = {"method": method, "requested_range": headers.get("Range"), "model_body_bytes_read": 0}
        start = time.monotonic()
        try:
            with session.request(method, URL, headers=headers, stream=True,
                                 timeout=(8, 12), allow_redirects=True) as response:
                item.update({
                    "status": response.status_code,
                    "content_length": response.headers.get("Content-Length"),
                    "content_range": response.headers.get("Content-Range"),
                    "content_type": response.headers.get("Content-Type"),
                    "content_encoding": response.headers.get("Content-Encoding"),
                    "etag": response.headers.get("ETag"),
                    "final_url_without_query": safe_url(response.url),
                    "redirects": [
                        {"status": previous.status_code, "url_without_query": safe_url(previous.url)}
                        for previous in response.history
                    ],
                })
                expected_range = "bytes 0-15/" + str(SIZE)
                if method == "GET" and response.status_code == 206 and response.headers.get("Content-Range") == expected_range:
                    if response.headers.get("Content-Encoding", "identity") not in ("identity", ""):
                        item["body_not_read_reason"] = "Unexpected content encoding"
                    else:
                        prefix = response.raw.read(16, decode_content=False)
                        item["model_body_bytes_read"] = len(prefix)
                        item["prefix_hex"] = prefix.hex()
                        item["gguf_magic"] = prefix[:4] == b"GGUF"
                        item["bounded_range_probe_passed"] = len(prefix) == 16 and prefix[:4] == b"GGUF"
                elif method == "GET":
                    item["body_not_read_reason"] = "Status/range does not exactly match the bounded request; body deliberately not read"
        except Exception as exc:
            item["error_type"] = type(exc).__name__
            # Exception text may contain redirect signatures, so do not retain it.
            item["error_note"] = "Network request failed; full exception omitted to avoid signed redirect URLs"
        item["elapsed_seconds"] = round(time.monotonic() - start, 3)
        report["attempts"].append(item)
        print(json.dumps(item, ensure_ascii=False), flush=True)
    session.close()
    report["model_body_bytes_read_total"] = sum(a["model_body_bytes_read"] for a in report["attempts"])
    report["usable_bounded_probe"] = any(a.get("bounded_range_probe_passed") for a in report["attempts"])
    output = Path(__file__).with_name("hf-mirror-q4-probe.json")
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"report": str(output), "usable_bounded_probe": report["usable_bounded_probe"],
                      "model_body_bytes_read_total": report["model_body_bytes_read_total"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
