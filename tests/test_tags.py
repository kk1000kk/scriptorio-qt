import json

from scriptorio_qt.tags import all_tags, available_tags, canonical_tag, image_tags, read_tags, set_image_tags


def test_set_and_read_tags(tmp_path):
    image = tmp_path / "a.png"
    image.touch()
    set_image_tags(image, ["notaire", "1755"])
    assert json.loads((tmp_path / "tags.json").read_text(encoding="utf-8")) == {"a.png": ["notaire", "1755"]}
    assert image_tags(image) == ["notaire", "1755"]
    set_image_tags(image, [])
    assert not (tmp_path / "tags.json").exists()


def test_bad_file_gives_no_tags(tmp_path):
    (tmp_path / "tags.json").write_text("not json", encoding="utf-8")
    assert read_tags(tmp_path) == {}


def test_all_tags_ignores_missing_images(tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "b.jpg").touch()
    (sub / "tags.json").write_text('{"b.jpg": ["Été", "abc"], "gone.jpg": ["x"]}', encoding="utf-8")
    tagged = all_tags(tmp_path)
    assert tagged == {sub / "b.jpg": ["Été", "abc"]}
    assert available_tags(tagged) == ["abc", "Été"]


def test_canonical_tag():
    assert canonical_tag("  a   revoir ", []) == "a revoir"
    assert canonical_tag("ete", ["Été"]) == "Été"
