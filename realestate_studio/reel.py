"""Silent 1080x1920 walkthrough reel from the pack's shot list (Pillow frames piped to ffmpeg).

The voice-over lines are in reel-script.txt for the agent to record, or for a text-to-speech step later.
"""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .model import Property

FONTS = Path(__file__).parent / "fonts"
W, H, FPS = 1080, 1920, 24
TEAL, ROSE, WHITE, MINT, SAND = (15, 82, 87), (194, 48, 106), (255, 255, 255), (191, 224, 218), (239, 229, 212)


def _font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


def _wrap(draw, text, font, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font) <= width:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines


def _cover(im, w, h):
    tw, th = im.size
    s = max(w / tw, h / th)
    im = im.resize((int(tw * s) + 1, int(th * s) + 1), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def _secs(timing):
    a, b = re.findall(r"\d+", timing)[:2]
    return int(b) - int(a)


def build_reel(p: Property, pack: dict, photos_dir: Path, out: Path) -> bool:
    ff = shutil.which("ffmpeg")
    if not ff:
        try:                                  # pip install imageio-ffmpeg ships a static ffmpeg
            import imageio_ffmpeg
            ff = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            return False
    serif, bold, semi = _font("YoungSerif-Regular.ttf", 74), _font("Figtree-700.ttf", 96), _font("Figtree-600.ttf", 38)
    tag = (p.agent.agency or p.agent.name)
    proc = subprocess.Popen([ff, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                             "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast",
                             "-crf", "26", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    photo_h = 1240
    for i, shot in enumerate(pack["reel"]):
        n = _secs(shot["timing"]) * FPS
        text = shot["on_screen"]["text"]
        src = photos_dir / shot["photo"] if shot["photo"] else None
        base = Image.open(src).convert("RGB") if src and src.exists() else None
        big = _cover(base, int(W * 1.12), int(photo_h * 1.12)) if base else None
        is_price = text.startswith("₹")
        for f in range(n):
            t = f / max(1, n - 1)
            frame = Image.new("RGB", (W, H), TEAL)
            if big:
                z = 1.12 - 0.1 * t                       # slow push-out
                cw, ch = int(big.width / z), int(big.height / z)
                cw, ch = min(cw, big.width), min(ch, big.height)
                x, y = (big.width - cw) // 2, (big.height - ch) // 2
                frame.paste(big.crop((x, y, x + cw, y + ch)).resize((W, photo_h)), (0, 0))
            d = ImageDraw.Draw(frame)
            a = min(1.0, f / (FPS * 0.4))                # text fades in over 0.4 s
            col = tuple(int(TEAL[k] + (WHITE[k] - TEAL[k]) * a) for k in range(3))
            top = photo_h + 90 if big else 620
            font = bold if is_price else serif
            if big:
                for j, line in enumerate(_wrap(d, text, font, W - 160)):
                    d.text((80, top + j * int(font.size * 1.12)), line, font=font, fill=col)
            else:                                        # end card: who to message, then the number
                d.text((80, top), "Fix a site visit", font=serif, fill=col)
                d.text((80, top + 130), text.replace("WhatsApp ", ""), font=bold, fill=col)
                d.text((80, top + 270), f"WhatsApp {p.agent.name}", font=semi, fill=MINT)
            d.rectangle([80, H - 150, 80 + int((W - 160) * (i + t) / len(pack["reel"])), H - 144], fill=ROSE)
            d.text((80, H - 120), tag, font=semi, fill=MINT)
            proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    return proc.wait() == 0
