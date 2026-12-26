import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication, QMessageBox

from scriptorio_qt.adjustments import Adjustments, apply_to_image
from scriptorio_qt.main_window import MainWindow


@pytest.fixture
def window(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    images = tmp_path / "images"
    images.mkdir()
    for name in ("image1.png", "image2.png", "image10.png"):
        image = QImage(40, 30, QImage.Format.Format_RGB32)
        image.fill(QColor(100, 100, 100))
        assert image.save(str(images / name))
    (images / "image2.md").write_text("# two\n", encoding="utf-8")
    win = MainWindow(QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat), tmp_path / "cache")
    win.images_dir = images
    yield win
    win.editor.document().setModified(False)
    win.close()
    app.processEvents()


def label(window, name):
    return window.model.data(window.model.index(str(window.images_dir / name)))


def test_image_in_subdirectory_keeps_root(window):
    window.open_path(window.images_dir.parent)  # no image at this level
    assert window.image_path is None
    assert window.open_path(window.images_dir / "image10.png")
    assert window.root == window.images_dir.parent
    assert [p.name for p in window.images] == ["image1.png", "image2.png", "image10.png"]


def test_root_directory_opens_its_last_image(window):
    root = window.images_dir.parent
    (root / "other").mkdir()
    window.open_path(root)
    window.open_path(window.images_dir / "image10.png")
    window.open_path(root / "other")  # a different root directory, with no image
    assert window.open_path(root)
    assert window.image_path.name == "image10.png"
    (window.images_dir / "image10.png").unlink()  # the last image is not there: no error
    assert window.open_path(root)


def test_search_result_opens_image_and_selects_match(window):
    window.open_path(window.images_dir.parent)
    window.search_edit.setText("TWO")
    window.search()
    window.wait_idle()
    assert window.stack.currentWidget() is window.results and window.results.count() == 2
    assert window.results.item(0).text() == os.path.join("images", "image2.png")
    window._open_result(window.results.item(1))
    assert window.image_path.name == "image2.png"
    assert window.editor.textCursor().selectedText() == "two"
    window.search_edit.clear()
    window.search()
    window.wait_idle()
    assert window.stack.currentWidget() is window.tree


def test_tags_are_saved_immediately_and_filter_the_panel(window):
    window.open_path(window.images_dir.parent)
    window.open_path(window.images_dir / "image2.png")
    window.tag_bar.add("Notaire")
    window.open_path(window.images_dir / "image10.png")
    assert window.tag_bar.combo.itemText(0) == "Notaire"  # proposed for the next image
    window.tag_bar.add("notaire")  # the available spelling wins
    window.tag_bar.add("1755")
    assert (window.images_dir / "tags.json").exists()
    assert window.tag_bar.tags == ["Notaire", "1755"]
    assert not window.editor.document().isModified()

    window.set_filter_tags(["Notaire"])
    window.wait_idle()
    headers = [window.results.item(i).text() for i in range(0, window.results.count(), 2)]
    assert [os.path.basename(h) for h in headers] == ["image2.png", "image10.png"]
    window.search_edit.setText("two")  # the text search and the tags together
    window.search()
    window.wait_idle()
    assert window.results.count() == 2
    window.set_filter_tags(["Notaire", "1755"])
    window.wait_idle()
    assert window.results.count() == 0
    window.search_edit.clear()
    window.search()
    window.wait_idle()
    assert window.results.count() == 2
    window.tag_bar.remove("1755")  # image10 is the open image
    window.wait_idle()
    assert window.results.count() == 0
    window.set_filter_tags([])
    window.wait_idle()
    assert window.stack.currentWidget() is window.tree


def test_convert_rtf_shows_new_transcript_of_open_image(window, monkeypatch):
    (window.images_dir / "image1.rtf").write_bytes(rb"{\rtf1\ansi old text\par}")
    window.open_path(window.images_dir / "image1.png")
    monkeypatch.setattr(QMessageBox, "question", lambda *args, **kwargs: QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(QMessageBox, "information", lambda *args, **kwargs: None)
    window.convert_rtf()
    assert window.editor.toPlainText() == "old text\n"
    assert label(window, "image1.png") == "\u2713 image1.png"


def test_open_directory_loads_first_image_and_transcript(window):
    assert window.open_path(window.images_dir)
    assert window.image_path.name == "image1.png"
    assert window.editor.toPlainText() == ""
    assert window.root == window.images_dir
    assert [p.name for p in window.images] == ["image1.png", "image2.png", "image10.png"]
    assert label(window, "image1.png") == "image1.png"
    assert label(window, "image2.png") == "\u2713 image2.png"
    window.go(1)
    assert window.image_path.name == "image2.png"
    assert window.editor.toPlainText() == "# two\n"
    assert not window.editor.document().isModified()


def test_save_writes_beside_image_and_empty_makes_no_file(window):
    window.open_path(window.images_dir / "image1.png")
    assert window.save()
    assert not (window.images_dir / "image1.md").exists()
    window.editor.insertPlainText("hello")
    assert window.isWindowModified()
    assert window.save()
    assert (window.images_dir / "image1.md").read_text(encoding="utf-8") == "hello"
    assert label(window, "image1.png") == "\u2713 image1.png"


@pytest.mark.parametrize(
    "answer, image, saved",
    [
        (QMessageBox.StandardButton.Save, "image2.png", True),
        (QMessageBox.StandardButton.Discard, "image2.png", False),
        (QMessageBox.StandardButton.Cancel, "image1.png", False),
    ],
)
def test_unsaved_changes_prompt(window, monkeypatch, answer, image, saved):
    window.open_path(window.images_dir / "image1.png")
    window.editor.insertPlainText("draft")
    monkeypatch.setattr(QMessageBox, "question", lambda *args, **kwargs: answer)
    index = window.model.index(str(window.images_dir / "image2.png"))
    window.tree.setCurrentIndex(index)  # a click on image2 in the explorer
    QApplication.processEvents()
    assert window.image_path.name == image
    # Qt gives the path with "/" on all systems. Compare paths, not text.
    assert Path(window.model.filePath(window.tree.currentIndex())) == window.image_path
    assert (window.images_dir / "image1.md").exists() == saved


def test_find_and_replace_all(window):
    window.open_path(window.images_dir / "image1.png")
    window.editor.insertPlainText("abc Abc abcd")
    assert window.editor.find_text("abc", backward=True)
    assert window.editor.replace_all("abc", "x", case=True, words=True) == 1
    assert window.editor.toPlainText() == "x Abc abcd"
    window.editor.undo()
    assert window.editor.toPlainText() == "abc Abc abcd"


def test_apply_to_image_does_not_change_source():
    QApplication.instance() or QApplication([])
    source = QImage(2, 2, QImage.Format.Format_RGB32)
    source.fill(QColor(100, 100, 100))
    result = apply_to_image(source, Adjustments(brightness=20, red=10))
    assert result.pixelColor(1, 1).getRgb()[:3] == (130, 120, 120)
    assert source.pixelColor(1, 1).getRgb()[:3] == (100, 100, 100)


def test_check_for_updates_dialogs(window, monkeypatch):
    from scriptorio_qt import update, updater

    shown = []
    monkeypatch.setattr(QMessageBox, "information", lambda parent, title, text: shown.append(text))
    monkeypatch.setattr(QMessageBox, "warning", lambda parent, title, text: shown.append(text))
    monkeypatch.setattr(QMessageBox, "exec", lambda box: shown.append(box.text() + "|" + box.informativeText()))

    monkeypatch.setattr(update, "fetch_latest", lambda: update.Release("0.0.1", "", "https://example.com"))
    updater.check_for_updates(window)
    assert "latest version" in shown[-1]

    monkeypatch.setattr(update, "fetch_latest", lambda: update.Release("999.0.0", "notes", "https://example.com"))
    updater.check_for_updates(window)
    assert "999.0.0" in shown[-1] and "uv tool install --force" in shown[-1]  # the tests run from the source

    def fail():
        raise update.UpdateError("no network")

    monkeypatch.setattr(update, "fetch_latest", fail)
    updater.check_for_updates(window)
    assert "no network" in shown[-1]


def test_rotation_belongs_to_one_image_and_stays_between_sessions(window, tmp_path):
    import json

    path = window.images_dir / "image1.png"
    stored = window.images_dir / "rotations.json"
    before = path.read_bytes()
    window.open_path(path)
    size = lambda win=window: (win.view._item.pixmap().width(), win.view._item.pixmap().height())
    assert size() == (40, 30)
    window.act_rotate_right.trigger()
    assert size() == (30, 40) and json.loads(stored.read_text(encoding="utf-8")) == {"image1.png": 90}
    window.go(1)  # the next image has no rotation
    assert size() == (40, 30) and window.view.rotation == 0
    window.go(-1)
    assert size() == (30, 40) and window.view.rotation == 90
    assert path.read_bytes() == before  # the image file does not change

    again = MainWindow(QSettings(str(tmp_path / "settings2.ini"), QSettings.Format.IniFormat), tmp_path / "cache2")
    again.open_path(path)  # a new session
    assert size(again) == (30, 40)
    again.close()

    window.act_rotate_left.trigger()  # back to 0: no file
    assert size() == (40, 30) and not stored.exists()
    window.act_rotate_left.trigger()
    assert json.loads(stored.read_text(encoding="utf-8")) == {"image1.png": 270}
    stored.write_text("not json", encoding="utf-8")  # a bad file gives no rotation
    window.go(1)
    window.go(-1)
    assert window.view.rotation == 0
