from pathlib import Path

from scriptorio_qt.workdir import list_images, neighbor, search_transcripts, transcript_path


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


def test_search_transcripts(tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    (tmp_path / "a.png").touch()
    (tmp_path / "a.md").write_text("first line\nle Député du roy\n", encoding="utf-8")
    (sub / "b.JPG").touch()
    (sub / "b.md").write_text("un depute\n", encoding="utf-8")
    (sub / "orphan.md").write_text("depute without image\n", encoding="utf-8")
    matches = search_transcripts(tmp_path, " DEPUTE ")
    assert [(m.image.name, m.line, m.column, m.length) for m in matches] == [("a.png", 1, 3, 6), ("b.JPG", 0, 3, 6)]
    assert search_transcripts(tmp_path, "  ") == []


def test_fold_keeps_the_length():
    from scriptorio_qt.workdir import fold

    assert fold("Député ÀÉÎÕÜ çœ İ ß") == "depute aeiou cœ i ß"
    assert len(fold("İ ß ﬁ Ǆ")) == len("İ ß ﬁ Ǆ")


def test_index_reads_a_changed_transcript_again(tmp_path):
    import os

    from scriptorio_qt.workdir import TranscriptIndex

    (tmp_path / "a.png").touch()
    transcript = tmp_path / "a.md"
    transcript.write_text("le député\n", encoding="utf-8")
    index = TranscriptIndex()
    assert [m.text for m in index.search(tmp_path, "depute")] == ["le député"]
    assert [m.text for m in index.search(tmp_path, "DEPUTE")] == ["le député"]  # from the cache
    transcript.write_text("un notaire\n", encoding="utf-8")
    os.utime(transcript, ns=(1, 1))  # a change that the size does not show
    assert index.search(tmp_path, "depute") == []
    assert [m.text for m in index.search(tmp_path, "notaire")] == ["un notaire"]
    assert index.search(tmp_path, "notaire", cancelled=lambda: True) is None
