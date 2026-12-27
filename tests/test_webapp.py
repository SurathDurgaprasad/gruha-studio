import base64
import json
import sys
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from realestate_studio.webapp import make_handler  # noqa: E402


def _post(url, body):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_form_publish_flow(tmp_path):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(tmp_path))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"
    try:
        page = urllib.request.urlopen(base + "/").read().decode()
        assert "window.RES_API=true" in page
        facts = json.loads((ROOT / "sample/neeladri-1204.json").read_text())
        img = "data:image/jpeg;base64," + base64.b64encode((ROOT / "sample/photos/exterior.jpg").read_bytes()).decode()
        facts["photos"] = [{"file": "exterior.jpg", "caption": "Tower B"}]
        code, out = _post(base + "/api/publish", {"facts": facts, "approved_by": "Ravi", "images": {"exterior.jpg": img}})
        assert code == 200, out
        assert "brochure.pdf" in out["files"] and "content" not in out
        code, inl = _post(base + "/api/publish?inline=1", {"facts": facts, "approved_by": "Ravi", "images": {"exterior.jpg": img}})
        assert code == 200 and base64.b64decode(inl["content"]["brochure.pdf"])[:5] == b"%PDF-"
        assert urllib.request.urlopen(base + "/health").status == 200
        pdf = urllib.request.urlopen(base + out["base"] + "brochure.pdf").read()
        assert pdf[:5] == b"%PDF-"
        # path tricks and fake images are refused
        code, out = _post(base + "/api/publish", {"facts": facts, "approved_by": "Ravi", "images": {"../x.jpg": img}})
        assert code == 400
        code, out = _post(base + "/api/publish", {"facts": facts, "approved_by": "Ravi",
                                                  "images": {"a.jpg": "data:image/jpeg;base64," + base64.b64encode(b"not an image").decode()}})
        assert code == 400
        facts["rera"] = ""
        code, out = _post(base + "/api/publish", {"facts": facts, "approved_by": "Ravi", "images": {}})
        assert code == 400 and "RERA" in out["error"]
        try:
            urllib.request.urlopen(base + "/out/../../etc/passwd")
            assert False
        except urllib.error.HTTPError as e:
            assert e.code == 404
    finally:
        srv.shutdown()
