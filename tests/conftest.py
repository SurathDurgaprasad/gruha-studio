import copy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "samples" / "aranya-heights-3bhk.yaml"


@pytest.fixture(scope="session")
def raw_facts():
    import yaml
    return yaml.safe_load(SAMPLE.read_text(encoding="utf-8"))


@pytest.fixture
def facts(raw_facts):
    from restudio.facts import Facts
    return Facts.from_dict(copy.deepcopy(raw_facts))
