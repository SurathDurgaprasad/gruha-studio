import json
import shutil
from pathlib import Path

import pytest

from restudio.factcheck import check_text
from restudio.images import generate_photos
from restudio.reel import (
    REEL_DIR, build_reel_props, probe_video, reel_text, render_reel_ffmpeg, render_reel_remotion,
)


@pytest.fixture(scope="module")
def assets(raw_facts, tmp_path_factory):
    from restudio.facts import Facts
    f = Facts.from_dict(dict(raw_facts))
    d = tmp_path_factory.mktemp("reel")
    photos = generate_photos(f, d)
    return d, photos


def test_props_shape_and_duration(facts, assets):
    d, photos = assets
    props = build_reel_props(facts, photos)
    assert (props["width"], props["height"], props["fps"]) == (1080, 1920, 30)
    total = sum(s["durationInFrames"] for s in props["scenes"])
    assert 15 * 30 <= total <= 30 * 30
    kinds = [s["kind"] for s in props["scenes"]]
    for k in ("intro", "price", "area", "amenities", "cta"):
        assert k in kinds
    for s in props["scenes"]:
        assert (d / s["image"]).exists()
    json.dumps(props, ensure_ascii=False)  # serialisable for --props


def test_props_driven_by_facts(facts, assets):
    _, photos = assets
    facts.price_inr = 9_850_000
    props = build_reel_props(facts, photos)
    price = next(s for s in props["scenes"] if s["kind"] == "price")
    assert price["headline"] == "₹98.5 L"


def test_overlay_text_passes_facts_check(facts, assets):
    _, photos = assets
    text = reel_text(build_reel_props(facts, photos))
    r = check_text(facts, text, "reel")
    assert r.ok, [str(e) for e in r.errors]
    assert "SAMPLE-RERA-0000" in text and "BHK" in text


def test_overlay_wrong_facts_injected_caught(facts, assets):
    _, photos = assets
    props = build_reel_props(facts, photos)
    props["scenes"][1]["sub"] = props["scenes"][1]["sub"].replace("3 BHK", "4 BHK")
    r = check_text(facts, reel_text(props), "reel")
    assert "count_mismatch" in {e.code for e in r.errors}


def _assert_mp4(path: Path):
    info = probe_video(path)
    assert info["codec"] == "h264"
    assert info["pix_fmt"] == "yuv420p"  # broad player / social-platform compatibility
    assert (info["width"], info["height"]) == (1080, 1920)
    assert 15.0 <= info["duration"] <= 30.0
    assert path.stat().st_size < 10 * 1024 * 1024
    return info


@pytest.mark.slow
@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not on PATH")
def test_ffmpeg_render_verified_with_ffprobe(facts, assets, tmp_path):
    d, photos = assets
    out = render_reel_ffmpeg(build_reel_props(facts, photos), d, tmp_path / "reel_ffmpeg.mp4")
    _assert_mp4(out)


@pytest.mark.slow
@pytest.mark.skipif(not (REEL_DIR / "node_modules" / "remotion").exists(), reason="reel/node_modules missing (npm install)")
def test_remotion_render_verified_with_ffprobe(facts, assets, tmp_path):
    d, photos = assets
    out = render_reel_remotion(build_reel_props(facts, photos), d, tmp_path / "reel_remotion.mp4")
    _assert_mp4(out)
