"""The web studio: the same form as the demo, with Write with Claude and Publish switched on.

python3 -m realestate_studio serve --work work --port 8780   ->  http://127.0.0.1:8780/

On a computer it binds to 127.0.0.1. The Hugging Face Space (Dockerfile) binds to 0.0.0.0 so the
GitHub Pages front end can call it.

Bring your own key: POST /api/draft writes Claude copy with the key in the visitor's X-Anthropic-Key
header. The key is used for that one request and is never stored, logged or sent back. Without the
header the studio answers in template mode. A server-wide ANTHROPIC_API_KEY is ignored here unless
USE_SERVER_KEY=1 is set, so a public demo never spends its owner's money.
"""
from __future__ import annotations

import base64
import io
import json
import mimetypes
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image

from .approval import NotApproved, approve
from .model import Property
from .pipeline import draft, publish
from .writer import PreviewedWriter

DEMO = Path(__file__).resolve().parent.parent / "demo"
MAX_BODY = 40 * 1024 * 1024
MAX_PHOTOS = 20
SAFE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,80}\.(jpe?g|png|webp)$", re.I)
KEY_HEADER = "X-Anthropic-Key"
KEY_SHAPE = re.compile(r"^[A-Za-z0-9_\-]{20,300}$")
# Browsers on these origins may call the API: the GitHub Pages front end and a local copy.
PAGES_ORIGIN = "https://surathdurgaprasad.github.io"
LOCAL_ORIGIN = re.compile(r"^http://(localhost|127\.0\.0\.1)(:\d{1,5})?$")


def allowed_origin(origin: str | None) -> str | None:
    if not origin:
        return None
    extra = {o.strip().rstrip("/") for o in os.environ.get("CORS_ORIGINS", "").split(",") if o.strip()}
    if origin == PAGES_ORIGIN or origin in extra or LOCAL_ORIGIN.match(origin):
        return origin
    return None


def use_server_key() -> bool:
    """The server's own credentials are used for web requests only when the owner opts in."""
    return os.environ.get("USE_SERVER_KEY", "") == "1"


class RateLimit:
    """A small per-client limit on the POST endpoints (default 30 requests in 10 minutes)."""

    def __init__(self, limit: int, window: float = 600.0):
        self.limit, self.window, self.hits, self.lock = limit, window, {}, threading.Lock()

    def allow(self, who: str) -> bool:
        if self.limit <= 0:
            return True
        now = time.monotonic()
        with self.lock:
            recent = [t for t in self.hits.get(who, []) if now - t < self.window]
            if len(self.hits) > 5000:                      # forget idle clients
                self.hits = {k: v for k, v in self.hits.items() if v and now - v[-1] < self.window}
            ok = len(recent) < self.limit
            if ok:
                recent.append(now)
            self.hits[who] = recent
            return ok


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


def handle_draft(body: dict, work: Path, api_key: str | None) -> dict:
    """Draft a pack. With the visitor's key (or the opted-in server key) Claude writes it; otherwise
    the template writer does. Every line goes through the facts check either way."""
    p = Property.from_dict(body["facts"])
    if api_key:
        writer = "claude"
    elif use_server_key():
        writer, api_key = "claude", None              # the SDK's own credentials
    else:
        writer = "template"
    r = draft(p, work / "drafts" / p.fingerprint(), writer, api_key=api_key)
    if not r["ok"]:
        raise NotApproved("The facts are incomplete; fix the fields marked in pink")
    meta = r["pack"]["meta"]
    return {"pack": r["pack"], "rejected": r["rejected"], "writer": meta.get("writer"),
            "note": meta.get("writer_note", ""),
            "mode": "claude" if meta.get("writer") == "claude" else "template"}


def handle_publish(body: dict, work: Path, inline: bool = False) -> dict:
    p = Property.from_dict(body["facts"])
    photos_dir = work / "uploads" / p.fingerprint()
    _save_images(body.get("images", {}), photos_dir)
    for ph in p.photos:                               # images were re-saved as .jpg
        ph.file = Path(ph.file).stem + ".jpg"
    out = work / "listings" / p.fingerprint()
    previewed = body.get("pack")                      # Claude copy the agent previewed and approved
    r = draft(p, out, PreviewedWriter(previewed) if isinstance(previewed, dict) else "template")
    if not r["ok"]:
        raise NotApproved("The facts are incomplete; fix the fields marked in pink")
    approve(out, p, str(body.get("approved_by", "")))
    m = publish(p, photos_dir, out)
    res = {"id": p.fingerprint(), "files": m["files"], "base": f"/out/{p.fingerprint()}/publish/",
           "held_back": m["held_back_lines"]}
    if inline:
        res["content"] = _inline(out / "publish")
    return res


def make_handler(work: Path, rate_limit: int | None = None):
    limiter = RateLimit(int(os.environ.get("RATE_LIMIT", "30")) if rate_limit is None else rate_limit)

    class H(BaseHTTPRequestHandler):
        def _cors(self):
            origin = allowed_origin(self.headers.get("Origin"))
            if origin:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", f"Content-Type, {KEY_HEADER}")
                self.send_header("Access-Control-Max-Age", "600")
            self.send_header("Vary", "Origin")

        def _send(self, code, data: bytes, ctype="application/json"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store" if ctype == "application/json" else "public, max-age=300")
            self._cors()
            self.end_headers()
            self.wfile.write(data)

        def _client(self) -> str:
            fwd = self.headers.get("X-Forwarded-For", "")
            return fwd.split(",")[0].strip() or self.client_address[0]

        def _key(self) -> str | None:
            """The visitor's key for this request only. Not kept anywhere after the request."""
            k = (self.headers.get(KEY_HEADER) or "").strip()
            if not k:
                return None
            if not KEY_SHAPE.match(k):
                raise ValueError("That doesn't look like a Claude API key. Check it in the key panel.")
            return k

        def do_OPTIONS(self):
            self._send(204, b"")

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
            if path not in ("/api/publish", "/api/draft"):
                return self._send(404, b'{"error":"not found"}')
            try:
                n = int(self.headers.get("Content-Length", 0))
            except ValueError:
                n = -1
            if n <= 0 or n > MAX_BODY:
                return self._send(413, b'{"error":"Upload is empty or larger than 40 MB"}')
            if not limiter.allow(self._client()):
                return self._send(429, b'{"error":"Too many requests. Wait a few minutes and try again."}')
            try:
                body = json.loads(self.rfile.read(n))
                if not isinstance(body, dict):
                    raise ValueError("Expected a JSON object")
                if path == "/api/draft":
                    res = handle_draft(body, work, self._key())
                else:
                    res = handle_publish(body, work, inline="inline=1" in query)
                self._send(200, json.dumps(res).encode())
            except (ValueError, KeyError, TypeError, AttributeError, NotApproved, OSError) as e:
                # str(e) of these comes from our own checks and the facts model; none carries a header
                self._send(400, json.dumps({"error": str(e) or type(e).__name__}).encode())

        def log_message(self, *a):
            pass

    return H


def serve(work: Path, port: int = 8780, host: str = "127.0.0.1"):
    """host stays 127.0.0.1 on a computer; the Hugging Face Space container passes 0.0.0.0."""
    work.mkdir(parents=True, exist_ok=True)
    srv = ThreadingHTTPServer((host, port), make_handler(work))
    print(f"Studio running at http://{host}:{port}/  (work folder: {work})", flush=True)
    srv.serve_forever()
