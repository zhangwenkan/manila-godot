"""Serve only the phone preview APK and its download page on a private LAN."""
from __future__ import annotations

import argparse
import hashlib
import html
import ipaddress
import json
import secrets
import shutil
import sys
from urllib.parse import urlparse
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "builds" / "android"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bind", required=True, help="Computer's private LAN IPv4 address")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--apk", default="manila-preview-v2.apk", help="APK filename in builds/android")
    parser.add_argument("--reuse-url", action="store_true", help="Keep the existing QR address on the same host/port")
    args = parser.parse_args()
    address = ipaddress.ip_address(args.bind)
    if address.version != 4 or not address.is_private or address.is_loopback:
        parser.error("Use the computer's private LAN IPv4 address")
    if Path(args.apk).name != args.apk or not args.apk.endswith('.apk'):
        parser.error('--apk must be an APK filename')
    apk_path = PUBLIC / args.apk
    if not apk_path.is_file():
        parser.error(f"Build the APK first: {apk_path}")

    sys.path.insert(0, str(ROOT / ".godot/android-preview/python-packages"))
    import qrcode

    with apk_path.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    token = secrets.token_urlsafe(16)
    if args.reuse_url:
        prior = json.loads((PUBLIC / "download-server.json").read_text(encoding='utf-8'))
        old_url = urlparse(prior['url'])
        if old_url.hostname != args.bind or old_url.port != args.port:
            parser.error('Existing QR uses a different host/port')
        token = old_url.path.strip('/')
        if not token or any(c not in 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-' for c in token):
            parser.error('Invalid saved QR token')
    prefix = f"/{token}/"
    url = f"http://{args.bind}:{args.port}{prefix}"
    size = apk_path.stat().st_size
    page = f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>马尼拉 · 手机预览</title><style>
body{{font:18px/1.7 system-ui,sans-serif;background:#102d36;color:#fff3d5;
max-width:620px;margin:10vh auto;padding:24px}} h1{{line-height:1.2}}
a{{display:block;background:#ffd18b;color:#182f36;text-decoration:none;
font-weight:700;padding:18px 24px;border-radius:12px;text-align:center}}
small{{color:#b9cfce}} code{{overflow-wrap:anywhere;font-size:12px}}
</style><h1>马尼拉<br>安卓手机预览</h1>
<p>横屏 16:9 · 港口场景与角色选择 · ARM64 安装包</p>
<a href="{html.escape(args.apk)}" download>下载修复版 APK · {size / 1048576:.1f} MB</a>
<p>修复启动灰屏，可直接覆盖安装已有预览版。</p>
<ol><li>下载后打开 APK，按手机提示允许浏览器安装此应用。</li>
<li>打开「马尼拉·手机预览」，横屏体验。</li>
<li>港口顶部点「Select Character」进入选人页面。</li></ol>
<p>安装后可离线运行。此版本供效果预览，真机性能尚待确认。</p>
<small>如果在微信内无法下载，请选择「在浏览器打开」。<br>
手机和电脑须连接同一 Wi-Fi，下载时保持电脑开启。</small>
<p><small>SHA-256<br><code>{html.escape(digest)}</code></small></p></html>""".encode("utf-8")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.respond(send_body=True)

        def do_HEAD(self) -> None:
            self.respond(send_body=False)

        def respond(self, send_body: bool) -> None:
            if self.path == prefix:
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(page)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                if send_body:
                    self.wfile.write(page)
            elif self.path == prefix + args.apk:
                self.send_response(200)
                self.send_header("Content-Type", "application/vnd.android.package-archive")
                self.send_header("Content-Disposition", f'attachment; filename="{args.apk}"')
                self.send_header("Content-Length", str(size))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                if send_body:
                    try:
                        with apk_path.open("rb") as source:
                            shutil.copyfileobj(source, self.wfile, 1024 * 1024)
                    except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
                        pass
            else:
                self.send_error(404)

    server = ThreadingHTTPServer((args.bind, args.port), Handler)
    qrcode.make(url).save(PUBLIC / "phone-install-qr.png")
    record = {"url": url, "bind": args.bind, "port": args.port,
              "started": datetime.now().astimezone().isoformat(),
              "apk_file": args.apk, "apk_bytes": size, "apk_sha256": digest}
    (PUBLIC / "download-server.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    (PUBLIC / "index.html").write_bytes(page)
    print(json.dumps(record), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
