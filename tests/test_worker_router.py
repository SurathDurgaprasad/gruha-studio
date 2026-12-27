"""Runs tests/test_worker.mjs (the Cloudflare Worker's routing) in Node."""
import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_worker_router():
    r = subprocess.run(["node", str(Path(__file__).with_name("test_worker.mjs"))], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
