"""The reel renders as a phone-ready video. Skips where no ffmpeg is installed (on PATH or via imageio-ffmpeg)."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from realestate_studio.guard import guard_pack  # noqa: E402
from realestate_studio.model import Property  # noqa: E402
from realestate_studio.reel import _secs, build_reel  # noqa: E402
from realestate_studio.writer import TemplateWriter  # noqa: E402


def _have_ffmpeg() -> bool:
    if shutil.which("ffmpeg"):
        return True
    try:
        import imageio_ffmpeg  # noqa: F401
        return True
    except ImportError:
        return False


@pytest.mark.skipif(not _have_ffmpeg(), reason="ffmpeg not installed (install it, or pip install imageio-ffmpeg)")
def test_reel_is_vertical_h264(tmp_path):
    p = Property.load(ROOT / "sample/neeladri-1204.json")
    pack = TemplateWriter().write(p)
    guard_pack(pack, p)
    out = tmp_path / "reel.mp4"
    assert build_reel(p, pack, ROOT / "sample/photos", out)
    assert 0 < out.stat().st_size < 10_000_000
    if not shutil.which("ffprobe"):
        pytest.skip("ffprobe not installed; the file was written but its format was not checked")
    probe = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,pix_fmt,width,height:format=duration",
         "-of", "json", str(out)], capture_output=True, text=True, check=True).stdout)
    s = probe["streams"][0]
    assert (s["codec_name"], s["pix_fmt"], s["width"], s["height"]) == ("h264", "yuv420p", 1080, 1920)
    want = sum(_secs(sh["timing"]) for sh in pack["reel"])
    assert 15 <= want <= 30 and abs(float(probe["format"]["duration"]) - want) < 0.5
