"""Locate a Chromium for Playwright without running `playwright install`.

Order: $RESTUDIO_CHROMIUM -> Playwright's own expected browser -> any preinstalled
ms-playwright chromium-headless-shell / chromium build (newest first)."""
from __future__ import annotations

import glob
import os
from pathlib import Path


def _cache_roots() -> list[Path]:
    roots = []
    if os.environ.get("PLAYWRIGHT_BROWSERS_PATH"):
        roots.append(Path(os.environ["PLAYWRIGHT_BROWSERS_PATH"]))
    if os.environ.get("LOCALAPPDATA"):
        roots.append(Path(os.environ["LOCALAPPDATA"]) / "ms-playwright")
    roots += [Path.home() / ".cache" / "ms-playwright", Path.home() / "Library" / "Caches" / "ms-playwright"]
    return roots


PATTERNS = [
    "chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell.exe",
    "chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell",
    "chromium-*/chrome-win*/chrome.exe",
    "chromium-*/chrome-linux*/chrome",
    "chromium-*/chrome-mac*/Chromium.app/Contents/MacOS/Chromium",
]


def find_chromium() -> str | None:
    env = os.environ.get("RESTUDIO_CHROMIUM")
    if env and Path(env).exists():
        return env
    for root in _cache_roots():
        for pat in PATTERNS:
            hits = sorted(glob.glob(str(root / pat)), reverse=True)
            hits = [h for h in hits if Path(h).is_file()]
            if hits:
                return hits[0]
    return None


def chromium_launch_kwargs() -> dict:
    exe = find_chromium()
    return {"executable_path": exe} if exe else {}
