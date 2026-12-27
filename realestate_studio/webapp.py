"""Local studio: the same form as the demo, with Publish switched on. Binds to 127.0.0.1 only.

python3 -m realestate_studio serve --work work --port 8780   ->  http://127.0.0.1:8780/
"""
from __future__ import annotations

import base64
import io
import json
import mimetypes
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image

from .approval import NotApproved, approve
from .model import Property
from .pipeline import draft, publish

DEMO = Path(__file__).resolve().parent.parent / "demo"
MAX_BODY = 40 * 1024 * 1024
MAX_PHOTOS = 20
SAFE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,80}\.(jpe?g|png|webp)$", re.I)


def _save_images(images: dict, folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    if len(images) > MAX_PHOTOS:
        raise ValueError(f"At most {MAX_PHOTOS} photos")
    for name, data_url in images.items():
        if not SAFE.match(name):
            raise ValueError(f"Photo name not allowed: {name}")
        head, _, b64 = str(data_url).partition(",")
        if not head.startswith("data:image/"):
            raise ValueError(f"{name} is not an image")
        raw = base64.b64decode(b64, validate=True)
        im = Image.open(io.BytesIO(raw))
        im.verify()                                  # rejects files that only claim to be images
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        im.thumbnail((2400, 2400))
        im.save(folder / (Path(name).stem + ".jpg"), quality=88)


def _inline(folder: Path) -> dict:
    """Every published file as base64, for a caller (the Cloudflare Worker) that stores them elsewhere."""
    return {str(f.relative_to(folder)): base64.b64encode(f.read_bytes()).decode()
            for f in sorted(folder.rglob("*")) if f.is_file()}


def handle_publish(body: dict, work: Path, inline: bool = False) -> dict:
    p = Property.from_dict(body["facts"])
    photos_dir = work / "uploads" / p.fingerprint()
    _save_images(body.get("images", {}), photos_dir)
    for ph in p.photos:                               # images were re-saved as .jpg
        ph.file = Path(ph.file).stem + ".jpg"
    out = work / "listings" / p.fingerprint()
    r = draft(p, out)
    if not r["ok"]:
        raise NotApproved("The facts are incomplete; fix the fields marked in pink")
    approve(out, p, str(body.get("approved_by", "")))
    m = publish(p, photos_dir, out)
    res = {"id": p.fingerprint(), "files": m["files"], "base": f"/out/{p.fingerprint()}/publish/",
           "held_back": m["held_back_lines"]}
    if inline:
        res["content"] = _inline(out / "publish")
    return res


def make_handler(work: Path):
    class H(BaseHTTPRequestHandler):
        def _send(self, code, data: bytes, ctype="application/json"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/health":
                return self._send(200, b'{"ok":true}')
            if path in ("/", "/index.html"):
                html = (DEMO / "index.html").read_text(encoding="utf-8")
                html = html.replace('<script src="writer.js"></script>', '<script>window.RES_API=true</script><script src="writer.js"></script>')
                return self._send(200, html.encode(), "text/html; charset=utf-8")
            if path.startswith("/out/"):
                base, rel = (work / "listings").resolve(), path[len("/out/"):]
            else:
                base, rel = DEMO.resolve(), path.lstrip("/")
            target = (base / rel).resolve()
            if base not in target.parents or not target.is_file():
                return self._send(404, b'{"error":"not found"}')
            self._send(200, target.read_bytes(), mimetypes.guess_type(target.name)[0] or "application/octet-stream")

        def do_POST(self):
            path, _, query = self.path.partition("?")
            if path != "/api/publish":
                return self._send(404, b'{"error":"not found"}')
            n = int(self.headers.get("Content-Length", 0))
            if n > MAX_BODY:
                return self._send(413, b'{"error":"Upload is too large"}')
            try:
                res = handle_publish(json.loads(self.rfile.read(n)), work, inline="inline=1" in query)
                self._send(200, json.dumps(res).encode())
            except (ValueError, KeyError, NotApproved, OSError) as e:
                self._send(400, json.dumps({"error": str(e)}).encode())

        def log_message(self, *a):
            pass

    return H


def serve(work: Path, port: int = 8780, host: str = "127.0.0.1"):
    """host stays 127.0.0.1 on a computer; the container passes 0.0.0.0 because only its Worker can reach it."""
    work.mkdir(parents=True, exist_ok=True)
    srv = ThreadingHTTPServer((host, port), make_handler(work))
    print(f"Studio running at http://{host}:{port}/  (work folder: {work})", flush=True)
    srv.serve_forever()
