import json
import shutil

import pytest
import yaml

from restudio.cli import main
from restudio.copywriting import TemplateCopyProvider
from restudio.pipeline import GenerationError, check_output_dir, generate
from conftest import SAMPLE


@pytest.fixture(scope="module")
def outdir(tmp_path_factory):
    out = tmp_path_factory.mktemp("out")
    res = generate(SAMPLE, out, reel_engine="none", pdf=False)
    assert res.report.ok
    return out


def test_generate_writes_all_text_assets(outdir):
    for name in ["index.html", "brochure.html", "captions.json", "captions.md",
                 "reel_props.json", "factcheck_report.json", "manifest.json"]:
        assert (outdir / name).exists(), name
    caps = json.loads((outdir / "captions.json").read_text(encoding="utf-8"))
    assert set(caps) == {"instagram", "facebook", "whatsapp", "portal"}
    rep = json.loads((outdir / "factcheck_report.json").read_text(encoding="utf-8"))
    assert rep["ok"] is True and rep["documents_checked"] >= 11


class WrongPriceProvider(TemplateCopyProvider):
    def generate(self, f):
        b = super().generate(f)
        b["instagram"][0] = b["instagram"][0].replace("₹1.25 Cr", "₹1.05 Cr")
        b["whatsapp"][1] += " Best deal in town, guaranteed returns!"
        return b


def test_generation_fails_on_fact_error_and_writes_no_assets(tmp_path):
    with pytest.raises(GenerationError) as ei:
        generate(SAMPLE, tmp_path, copy_provider=WrongPriceProvider(), reel_engine="none", pdf=False)
    codes = {e.code for e in ei.value.report.errors}
    assert {"price_mismatch", "risky_claim"} <= codes
    assert not (tmp_path / "index.html").exists()
    assert not (tmp_path / "captions.json").exists()
    rep = json.loads((tmp_path / "factcheck_report.json").read_text(encoding="utf-8"))
    assert rep["ok"] is False


def _write_facts(tmp_path, **changes):
    data = yaml.safe_load(SAMPLE.read_text(encoding="utf-8"))
    data.update(changes)
    p = tmp_path / "facts_wrong.yaml"
    p.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    return p


@pytest.mark.parametrize("changes,code", [
    ({"price_inr": 13_500_000}, "price_mismatch"),
    ({"carpet_area_sqft": 1400}, "area_mismatch"),
    ({"bathrooms": 2}, "count_mismatch"),
    ({"facing": "West"}, "facing_mismatch"),
    ({"possession": "2028-06"}, "possession_mismatch"),
    ({"registration_number": "SAMPLE-RERA-9999"}, "registration_mismatch"),
    ({"maintenance_inr_per_month": 3000}, "price_mismatch"),
    ({"floor": 9}, "floor_mismatch"),
])
def test_outputs_checked_against_injected_wrong_facts(outdir, tmp_path, changes, code):
    rep = check_output_dir(_write_facts(tmp_path, **changes), outdir)
    assert not rep.ok
    assert code in {e.code for e in rep.errors}
    docs = {e.doc for e in rep.errors}
    assert {"page", "brochure", "reel"} & docs  # caught across asset types, not just captions


def test_removed_amenity_is_caught(outdir, tmp_path):
    data = yaml.safe_load(SAMPLE.read_text(encoding="utf-8"))
    data["amenities"] = [a for a in data["amenities"] if a != "Swimming pool"]
    p = tmp_path / "f.yaml"
    p.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    rep = check_output_dir(p, outdir)
    assert "unlisted_amenity" in {e.code for e in rep.errors}


def test_cli_generate_and_check(tmp_path, capsys):
    out = tmp_path / "cli"
    assert main(["generate", str(SAMPLE), "--out", str(out), "--reel", "none", "--no-pdf"]) == 0
    assert "FACTS CHECK PASSED" in capsys.readouterr().out
    assert main(["check", str(SAMPLE), "--out", str(out)]) == 0
    wrong = _write_facts(tmp_path, price_inr=11_000_000)
    assert main(["check", str(wrong), "--out", str(out)]) == 1
    assert "price_mismatch" in capsys.readouterr().out


def test_cli_anthropic_without_key_fails_cleanly(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    rc = main(["generate", str(SAMPLE), "--out", str(tmp_path / "x"), "--copy", "anthropic", "--reel", "none", "--no-pdf"])
    assert rc == 2
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err


@pytest.mark.slow
@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg missing")
def test_full_generate_with_pdf_and_ffmpeg_reel(tmp_path):
    res = generate(SAMPLE, tmp_path, reel_engine="ffmpeg", pdf=True)
    assert res.report.ok
    man = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert man["reel"]["engine"] == "ffmpeg"
    assert man["reel"]["probe"]["width"] == 1080 and man["reel"]["probe"]["height"] == 1920
    assert 15 <= man["reel"]["probe"]["duration"] <= 30
    assert "brochure.pdf" in man["factcheck"]["documents"]
