import json
from pathlib import Path

import pytest

from scriptorio_qt.sidecar import Sidecar


def _clean(raw):
    return raw if isinstance(raw, str) else None


@pytest.fixture
def sidecar():
    return Sidecar("values.json", _clean)


def test_set_and_read(tmp_path, sidecar):
    image = tmp_path / "a.png"
    sidecar.set(image, "one")
    assert sidecar.get(image) == "one"
    assert sidecar.read(tmp_path) == {"a.png": "one"}


def test_empty_map_deletes_file(tmp_path, sidecar):
    image = tmp_path / "a.png"
    sidecar.set(image, "one")
    sidecar.set(image, None)
    assert not (tmp_path / "values.json").exists()


def test_bad_json_reads_as_empty(tmp_path, sidecar):
    (tmp_path / "values.json").write_text("not json", encoding="utf-8")
    assert sidecar.read(tmp_path) == {}
    (tmp_path / "values.json").write_text("[1, 2]", encoding="utf-8")
    assert sidecar.read(tmp_path) == {}


def test_clean_drops_bad_values(tmp_path, sidecar):
    (tmp_path / "values.json").write_text('{"a.png": "good", "b.png": 5}', encoding="utf-8")
    assert sidecar.read(tmp_path) == {"a.png": "good"}


def test_entries_in_natural_order(tmp_path, sidecar):
    for name in ("image10.png", "image2.png", "image1.png"):
        sidecar.set(tmp_path / name, "x")
    text = (tmp_path / "values.json").read_text(encoding="utf-8")
    data = json.loads(text)
    assert list(data) == ["image1.png", "image2.png", "image10.png"]
    assert text.endswith("\n")


def test_failed_write_keeps_the_old_file(tmp_path, sidecar, monkeypatch):
    image = tmp_path / "a.png"
    sidecar.set(image, "one")

    def broken_write(self, *args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(Path, "write_text", broken_write)
    with pytest.raises(OSError):
        sidecar.set(image, "two")
    monkeypatch.undo()
    assert sidecar.get(image) == "one"
    assert not (tmp_path / "values.json.tmp").exists()


def test_set_keeps_the_other_entries(tmp_path, sidecar):
    sidecar.set(tmp_path / "a.png", "one")
    sidecar.set(tmp_path / "b.png", "two")
    sidecar.set(tmp_path / "a.png", None)
    assert sidecar.read(tmp_path) == {"b.png": "two"}
