from PIL import Image

from restudio.images import generate_photos


def test_generates_landscape_and_portrait_per_photo(facts, tmp_path):
    out = generate_photos(facts, tmp_path)
    assert [p["id"] for p in out] == [p.id for p in facts.photos]
    for p in out:
        land = Image.open(tmp_path / p["landscape"])
        port = Image.open(tmp_path / p["portrait"])
        assert land.size == (1600, 1066)
        assert port.size == (1080, 1920)
        assert (tmp_path / p["landscape"]).stat().st_size < 600_000


def test_photos_are_distinct_and_deterministic(facts, tmp_path):
    a = generate_photos(facts, tmp_path / "a")
    b = generate_photos(facts, tmp_path / "b")
    bytes_a = [(tmp_path / "a" / p["landscape"]).read_bytes() for p in a]
    bytes_b = [(tmp_path / "b" / p["landscape"]).read_bytes() for p in b]
    assert bytes_a == bytes_b
    assert len(set(bytes_a)) == len(bytes_a)


def test_default_photos_when_facts_has_none(facts, tmp_path):
    facts.photos = []
    out = generate_photos(facts, tmp_path)
    assert len(out) >= 4
