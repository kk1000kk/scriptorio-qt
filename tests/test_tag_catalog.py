from pathlib import Path

import pytest

from scriptorio_qt.tag_catalog import TagCatalog
from scriptorio_qt.tags import set_image_tags


@pytest.fixture
def root(tmp_path):
    (tmp_path / "a.jpg").touch()
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "b.jpg").touch()
    set_image_tags(tmp_path / "a.jpg", ["Old"])
    set_image_tags(sub / "b.jpg", ["Été"])
    return tmp_path


def test_refresh_reads_the_tree(root):
    catalog = TagCatalog(root)
    assert catalog.available() == []
    catalog.refresh()
    assert catalog.available() == ["Été", "Old"]
    assert catalog.images_with([]) == {root / "a.jpg": ["Old"], root / "sub" / "b.jpg": ["Été"]}


def test_images_with_matches_accent_free(root):
    catalog = TagCatalog(root)
    catalog.refresh()
    assert list(catalog.images_with(["ete"])) == [root / "sub" / "b.jpg"]
    assert catalog.images_with(["ete", "Old"]) == {}


def test_set_image_tags_writes_through(root):
    catalog = TagCatalog(root)
    catalog.refresh()
    catalog.set_image_tags(root / "a.jpg", ["New"])
    assert catalog.available() == ["Été", "New"]
    assert (root / "tags.json").exists()
    catalog.set_image_tags(root / "a.jpg", [])
    assert catalog.available() == ["Été"]
    assert not (root / "tags.json").exists()


def test_edit_during_refresh_survives_publish(root):
    catalog = TagCatalog(root)
    edited = False

    def edit_on_second_call():
        # The scan calls this one time for each directory. The root directory is
        # scanned first, so the second call edits an image that the scan saw.
        nonlocal edited
        if edited:
            catalog.set_image_tags(root / "a.jpg", ["New"])
        edited = True
        return False

    catalog.refresh(edit_on_second_call)
    assert catalog.images_with([])[root / "a.jpg"] == ["New"]


def test_failed_write_keeps_memory_on_the_disk_state(root, monkeypatch):
    catalog = TagCatalog(root)
    catalog.refresh()

    def broken_write(self, *args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(Path, "write_text", broken_write)
    with pytest.raises(OSError):
        catalog.set_image_tags(root / "a.jpg", ["New"])
    monkeypatch.undo()
    assert catalog.images_with([])[root / "a.jpg"] == ["Old"]
