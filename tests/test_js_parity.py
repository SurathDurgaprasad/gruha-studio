"""The demo form's JavaScript (web/writer.js) must write exactly what the Python writer writes, and its
facts guard must report exactly the problems guard.py reports."""
import json
import shutil
import subprocess
import sys

import pytest

from guard_cases import ACCEPTED, GOOD, MUTATIONS, RISKY, ROOT, rich_facts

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
    odd = dict(rich_facts(), price_inr=11250000, rera="Not applicable", agent=dict(base["agent"], email=""))
    return [base, rent, plot, rich_facts(), odd]


LINES = ([GOOD] + [GOOD.replace(a, b) for a, b, _ in MUTATIONS] + ACCEPTED + RISKY
         + ["Gated community near the metro", "₹1.42 Cr, 1,340 sq ft", "Guaranteed returns", "Swimming pool and gym",
            "Plot of 240 sq yd (2,160 sq ft, 200.7 sq m) at ₹95 L.", "Rent ₹65,000 per month.", "Price ₹1.13 Cr.",
            "1.2 km to Metro station; Botanical Garden 3 km", "Ground plus 18 floors, 2 lifts"])


@pytest.mark.parametrize("facts", variants(), ids=["base", "rent", "plot", "rich", "odd"])
def test_js_matches_python(facts):
    p = Property.from_dict(facts)
    out = run_js(p.to_dict(), LINES)
    assert out["pack"] == json.loads(json.dumps(TemplateWriter().write(p)))
    for line, js in zip(LINES, out["checks"]):
        assert js == check_line(line, p), line
