import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication, QMessageBox

from scriptoria_qt.adjustments import Adjustments, apply_to_image
from scriptoria_qt.main_window import MainWindow


@pytest.fixture
def window(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path / "settings"))
    images = tmp_path / "images"
    images.mkdir()
    for name in ("image1.png", "image2.png", "image10.png"):
        image = QImage(40, 30, QImage.Format.Format_RGB32)
        image.fill(QColor(100, 100, 100))
        assert image.save(str(images / name))
    (images / "image2.md").write_text("# two\n", encoding="utf-8")
    win = MainWindow()
    win.images_dir = images
    yield win
    win.editor.document().setModified(False)
    win.close()
    app.processEvents()


def test_open_directory_loads_first_image_and_transcript(window):
    assert window.open_path(window.images_dir)
    assert window.image_path.name == "image1.png"
    assert window.editor.toPlainText() == ""
    assert [window.image_list.item(i).text().strip() for i in range(3)] == [
        "image1.png", "\u2713 image2.png", "image10.png",
    ]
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
    assert window.image_list.item(0).text().startswith("\u2713")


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
    window.image_list.setCurrentRow(1)  # a click on image2 in the side list
    assert window.image_path.name == image
    assert window.image_list.currentRow() == window.images.index(window.image_path)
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
