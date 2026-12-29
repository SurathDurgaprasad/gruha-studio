"""Runs tests/test_demo_page.mjs (the demo page's key panel and API calls) in Node, static and with an apiBase."""
import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).parent
DEMO = HERE.parent / "demo"


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
@pytest.mark.parametrize("api", ["", "https://gruha-studio.onrender.com"])
def test_demo_page(api):
    r = subprocess.run(["node", str(HERE / "test_demo_page.mjs"), str(DEMO), *([api] if api else [])],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
