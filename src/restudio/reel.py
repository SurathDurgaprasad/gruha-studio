"""Vertical 1080x1920 reel: props built from the facts file, rendered by Remotion
(primary) or an ffmpeg + Pillow pipeline (fallback). Verified with ffprobe."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

from .browser import find_chromium
from .copywriting import disclosure_line, key_numbers
from .facts import Facts
from .images import font

REEL_DIR = Path(__file__).resolve().parents[2] / "reel"
FPS, W, H = 30, 1080, 1920
INK = (29, 59, 63)
MARIGOLD = (213, 154, 30)
PAPER = (251, 252, 250)


class ReelError(RuntimeError):
    pass


def _pick(photos: list[dict], *kinds: str) -> dict:
    for k in kinds:
        for p in photos:
            if p["kind"] == k or p["id"] == k:
                return p
    return photos[0]


def build_reel_props(f: Facts, photos: list[dict]) -> dict:
    k = key_numbers(f)
    lm = sorted(f.landmarks, key=lambda l: l.distance_km)
    sec = lambda s: int(round(s * FPS))  # noqa: E731
    scenes = [
        {"kind": "intro", "photo": _pick(photos, "exterior"), "seconds": 3.5,
         "kicker": "New listing", "headline": f.project, "sub": f"{f.locality}, {f.city}", "items": []},
        {"kind": "price", "photo": _pick(photos, "living"), "seconds": 3.5,
         "kicker": "Price", "headline": k["price"], "sub": f"{f.bhk} BHK | {k['floor']}", "items": []},
        {"kind": "area", "photo": _pick(photos, "bedroom"), "seconds": 3.5,
         "kicker": "Carpet area", "headline": k["carpet"],
         "sub": f"Built-up {k['built']} | {f.facing}-facing", "items": []},
        {"kind": "amenities", "photo": _pick(photos, "pool", "amenities"), "seconds": 4,
         "kicker": "Amenities", "headline": f.amenities[0], "sub": "", "items": f.amenities[1:4]},
        {"kind": "location", "photo": _pick(photos, "balcony"), "seconds": 3.5,
         "kicker": "Nearby", "headline": f"{lm[0].name} {lm[0].distance_km:g} km",
         "sub": "", "items": [f"{x.name} {x.distance_km:g} km" for x in lm[1:3]]},
        {"kind": "cta", "photo": _pick(photos, "kitchen"), "seconds": 4.5,
         "kicker": f"Possession {f.possession_label}", "headline": "Book a site visit",
         "sub": f"{f.agent.name} | {f.agent.phone}", "items": [f.agent.email]},
    ]
    out = []
    for i, s in enumerate(scenes):
        p = s.pop("photo")
        out.append({"id": f"s{i + 1}-{s['kind']}", "image": p["portrait"], "durationInFrames": sec(s.pop("seconds")),
                    "zoomFrom": 1.0 if i % 2 == 0 else 1.14, "zoomTo": 1.14 if i % 2 == 0 else 1.0, **s})
    return {"fps": FPS, "width": W, "height": H, "project": f.project,
            "disclosure": disclosure_line(f), "scenes": out}


def reel_text(props: dict) -> str:
    """Every string shown on screen, one line per overlay (for the FACTS CHECK)."""
    lines = []
    for s in props["scenes"]:
        lines += [s["kicker"], s["headline"], s["sub"], *s["items"]]
    lines.append(props["disclosure"])
    return "\n".join(x for x in lines if x)


def total_seconds(props: dict) -> float:
    return sum(s["durationInFrames"] for s in props["scenes"]) / props["fps"]


# ---- ffprobe ---------------------------------------------------------------------------
def probe_video(path: str | Path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=codec_name,width,height,pix_fmt,r_frame_rate:format=duration,size", "-of", "json", str(path)],
        capture_output=True, text=True, check=True)
    data = json.loads(out.stdout)
    st = data["streams"][0]
    return {"codec": st["codec_name"], "width": int(st["width"]), "height": int(st["height"]),
            "pix_fmt": st.get("pix_fmt"), "fps": st.get("r_frame_rate"),
            "duration": float(data["format"]["duration"]), "size": int(data["format"]["size"])}


# ---- ffmpeg fallback ---------------------------------------------------------------------
def _wrap(d: ImageDraw.ImageDraw, text: str, ft, width: int) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=ft) <= width or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    return lines + ([cur] if cur else [])


def overlay_png(scene: dict, disclosure: str, path: Path) -> Path:
    """Transparent 1080x1920 overlay with the scene's text panel (mirrors the Remotion layout)."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # bottom gradient for legibility
    for y in range(H // 2, H):
        a = int(200 * (y - H // 2) / (H // 2))
        d.line([(0, y), (W, y)], fill=(18, 36, 38, a))
    x, maxw = 90, W - 180
    k_ft, h_ft, s_ft, i_ft = font(46), font(104 if len(scene["headline"]) < 16 else 84), font(52), font(46)
    head = _wrap(d, scene["headline"], h_ft, maxw)
    block = 70 + len(head) * (h_ft.size + 12) + (70 if scene["sub"] else 0) + 64 * len(scene["items"])
    y = H - 260 - block
    d.rectangle((x, y, x + 120, y + 10), fill=MARIGOLD)
    d.text((x, y + 26), scene["kicker"], font=k_ft, fill=MARIGOLD)
    y += 96
    for line in head:
        d.text((x, y), line, font=h_ft, fill=PAPER)
        y += h_ft.size + 12
    if scene["sub"]:
        d.text((x, y + 8), scene["sub"], font=s_ft, fill=(232, 236, 231))
        y += 74
    for it in scene["items"]:
        d.rectangle((x, y + 22, x + 16, y + 38), fill=MARIGOLD)
        d.text((x + 36, y + 6), it, font=i_ft, fill=PAPER)
        y += 64
    if scene["kind"] == "cta":
        ft = font(30)
        lines = _wrap(d, disclosure, ft, maxw)
        yy = H - 90 - len(lines) * 38
        for line in lines:
            d.text((x, yy), line, font=ft, fill=(232, 236, 231))
            yy += 38
    img.save(path)
    return path


def render_reel_ffmpeg(props: dict, assets_dir: str | Path, out_mp4: str | Path, crf: int = 27) -> Path:
    if not shutil.which("ffmpeg"):
        raise ReelError("ffmpeg not found on PATH")
    assets_dir, out_mp4 = Path(assets_dir), Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="reel-") as tmp:
        tmp = Path(tmp)
        clips = []
        for i, s in enumerate(props["scenes"]):
            n = s["durationInFrames"]
            dur = n / FPS
            ov = overlay_png(s, props["disclosure"], tmp / f"ov{i}.png")
            z0, z1 = s["zoomFrom"], s["zoomTo"]
            zoom = f"{z0}+({z1}-{z0})*on/{n - 1}"
            # Ken Burns: zoom between z0/z1 with a gentle horizontal drift
            drift = "+1" if i % 2 == 0 else "-1"
            vf = (f"[0:v]scale={W * 2}:{H * 2},zoompan=z='{zoom}':"
                  f"x='(iw-iw/zoom)/2{drift}*on*0.6':y='(ih-ih/zoom)/2':d={n}:s={W}x{H}:fps={FPS},"
                  f"fade=t=in:st=0:d=0.3[bg];"
                  f"[1:v]format=rgba,fade=t=in:st=0.35:d=0.45:alpha=1[ov];"
                  f"[bg][ov]overlay=0:0:shortest=1,scale=out_range=tv,format=yuv420p[v]")
            clip = tmp / f"clip{i}.mp4"
            cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(assets_dir / s["image"]),
                   "-loop", "1", "-framerate", str(FPS), "-t", f"{dur:.3f}", "-i", str(ov),
                   "-filter_complex", vf, "-map", "[v]", "-frames:v", str(n), "-r", str(FPS),
                   "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p", str(clip)]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode:
                raise ReelError(f"ffmpeg scene {i} failed: {r.stderr[-800:]}")
            clips.append(clip)
        lst = tmp / "list.txt"
        lst.write_text("".join(f"file '{c.as_posix()}'\n" for c in clips), encoding="utf-8")
        r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                            "-c", "copy", "-movflags", "+faststart", str(out_mp4)], capture_output=True, text=True)
        if r.returncode:
            raise ReelError(f"ffmpeg concat failed: {r.stderr[-800:]}")
    return out_mp4


# ---- Remotion -----------------------------------------------------------------------------
def _npx() -> str:
    exe = shutil.which("npx.cmd") or shutil.which("npx")
    if not exe:
        raise ReelError("npx not found (Node.js required for Remotion)")
    return exe


def render_reel_remotion(props: dict, assets_dir: str | Path, out_mp4: str | Path,
                         reel_dir: Path = REEL_DIR, timeout: int = 1800) -> Path:
    if not (reel_dir / "node_modules" / "remotion").exists():
        raise ReelError(f"Remotion not installed: run `npm install` in {reel_dir}")
    assets_dir, out_mp4 = Path(assets_dir).resolve(), Path(out_mp4).resolve()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as fh:
        json.dump(props, fh, ensure_ascii=False)
        props_file = fh.name
    cmd = [_npx(), "remotion", "render", "src/index.ts", "PropertyReel", str(out_mp4),
           f"--props={props_file}", f"--public-dir={assets_dir}", "--codec=h264", "--crf=26", "--pixel-format=yuv420p", "--color-space=bt709",
           "--concurrency=2", "--log=error"]
    exe = os.environ.get("RESTUDIO_CHROMIUM") or find_chromium()
    if exe:  # use the preinstalled Playwright headless shell; never download a browser
        cmd.append(f"--browser-executable={exe}")
    try:
        r = subprocess.run(cmd, cwd=reel_dir, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout)
    finally:
        os.unlink(props_file)
    if r.returncode or not out_mp4.exists():
        raise ReelError(f"Remotion render failed (exit {r.returncode}): {(r.stderr or r.stdout)[-1500:]}")
    return out_mp4


def render_reel(props: dict, assets_dir: str | Path, out_mp4: str | Path, engine: str = "auto") -> tuple[Path, str, str]:
    """Returns (path, engine_used, note). engine: auto | remotion | ffmpeg."""
    if engine in ("auto", "remotion"):
        try:
            return render_reel_remotion(props, assets_dir, out_mp4), "remotion", ""
        except (ReelError, subprocess.TimeoutExpired) as e:
            if engine == "remotion":
                raise
            note = f"Remotion unavailable, used ffmpeg fallback: {str(e)[:300]}"
            return render_reel_ffmpeg(props, assets_dir, out_mp4), "ffmpeg", note
    if engine == "ffmpeg":
        return render_reel_ffmpeg(props, assets_dir, out_mp4), "ffmpeg", ""
    raise ReelError(f"unknown reel engine '{engine}'")
