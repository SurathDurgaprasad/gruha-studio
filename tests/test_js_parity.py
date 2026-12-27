"""The demo form's JavaScript writer must write exactly what the Python writer writes."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from realestate_studio.model import Property  # noqa: E402
from realestate_studio.writer import TemplateWriter  # noqa: E402
from realestate_studio.guard import check_line  # noqa: E402

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="node not installed")


def run_js(facts: dict, lines: list[str]):
    js = (f"const R=require({json.dumps(str(ROOT / 'realestate_studio/web/writer.js'))});"
          f"const p={json.dumps(facts)};"
          f"console.log(JSON.stringify({{pack:R.write(p),checks:{json.dumps(lines)}.map(l=>R.checkLine(l,p))}}))")
    return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)


def variants():
    base = json.loads((ROOT / "sample/neeladri-1204.json").read_text())
    rent = dict(base, listing_type="Rent", price_inr=65000, price_note="", project_name="", facing="", floor=None)
    plot = dict(base, property_type="Plot", bhk=None, carpet_sqft=None, super_builtup_sqft=None, plot_sqyd=240,
                highlights=[], photos=[], bathrooms=None, balconies=None, price_inr=9500000)
    return [base, rent, plot]


@pytest.mark.parametrize("facts", variants())
def test_js_matches_python(facts):
    p = Property.from_dict(facts)
    lines = ["Gated community near the metro", "₹1.42 Cr, 1,340 sq ft", "Guaranteed returns", "Swimming pool and gym"]
    out = run_js(p.to_dict(), lines)
    assert out["pack"] == json.loads(json.dumps(TemplateWriter().write(p)))
    assert [bool(x) for x in out["checks"]] == [bool(check_line(l, p)) for l in lines]
