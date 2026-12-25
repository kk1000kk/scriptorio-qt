from pathlib import Path

from scriptoria_qt.workdir import list_images, neighbor, transcript_path


def test_transcript_path():
    assert transcript_path(Path("images/image1.png")) == Path("images/image1.md")


def test_list_images_natural_order(tmp_path):
    for name in ("image10.png", "image2.JPG", "Image1.png", "image2.md", "notes.txt"):
        (tmp_path / name).touch()
    (tmp_path / "dir.png").mkdir()
    assert [p.name for p in list_images(tmp_path)] == ["Image1.png", "image2.JPG", "image10.png"]


def test_neighbor():
    images = [Path("a.png"), Path("b.png")]
    assert neighbor(images, images[0], 1) == images[1]
    assert neighbor(images, images[0], -1) is None
    assert neighbor(images, images[1], 1) is None
    assert neighbor(images, Path("c.png"), 1) is None
