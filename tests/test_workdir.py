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


def test_index_follows_the_disk_and_survives_a_restart(tmp_path, monkeypatch):
    import builtins
    import os

    from scriptorio_qt.workdir import TranscriptIndex

    root = tmp_path / "root"
    (root / "sub").mkdir(parents=True)
    for name in ("a.png", "b.png", "sub/c.png", "sub/d.png"):
        (root / name).touch()
    (root / "a.md").write_text("le député\n", encoding="utf-8")
    (root / "sub" / "c.md").write_text("un depute\n", encoding="utf-8")
    (root / "orphan.md").write_text("depute without image\n", encoding="utf-8")
    database = tmp_path / "cache" / "index.sqlite"

    index = TranscriptIndex(root, database)
    counts = []
    assert index.refresh(progress=counts.append) and counts == [1, 2]
    assert [m.image.name for m in index.search("DEPUTE")] == ["a.png", "c.png"]

    # a changed file, a new file and a deleted file
    (root / "a.md").write_text("un notaire\n", encoding="utf-8")
    os.utime(root / "a.md", ns=(1, 1))  # the size is the same: the change time shows the change
    (root / "b.md").write_text("le depute b\n", encoding="utf-8")
    (root / "sub" / "c.md").unlink()
    assert index.refresh()
    assert [m.image.name for m in index.search("depute")] == ["b.png"]
    assert [m.text for m in index.search("notaire")] == ["un notaire"]

    # a new session reads the text from the database, not from the transcript files
    again = TranscriptIndex(root, database)
    again.load()
    assert [m.image.name for m in again.search("depute")] == ["b.png"]
    real_open = builtins.open
    opened = []
    monkeypatch.setattr(builtins, "open", lambda file, *a, **k: opened.append(str(file)) or real_open(file, *a, **k))
    assert again.refresh() and len(again) == 2
    assert [path for path in opened if path.endswith(".md")] == []
    monkeypatch.undo()

    # the application saved a transcript
    (root / "sub" / "d.md").write_text("depute d\n", encoding="utf-8")
    again.update_file(root / "sub" / "d.png")
    assert [m.image.name for m in again.search("depute")] == ["b.png", "d.png"]
    (root / "b.md").unlink()
    again.update_file(root / "b.png")
    assert [m.image.name for m in again.search("depute")] == ["d.png"]
    assert again.search("depute", cancelled=lambda: True) is None

    # a damaged database is made again
    database.write_bytes(b"not a database")
    damaged = TranscriptIndex(root, database)
    damaged.load()
    assert damaged.refresh() and len(damaged) == 2
