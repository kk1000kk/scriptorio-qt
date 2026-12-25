"""Main window: menus, actions, navigation and the save rules."""

from dataclasses import replace
from importlib.metadata import version
from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QAction, QActionGroup, QFont, QIcon, QImageReader, QKeySequence
from PySide6.QtWidgets import (
    QDialog,
    QDockWidget,
    QFileDialog,
    QFontDialog,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QSplitter,
)

from .adjustments import SliderDialog
from .editor import Editor, FindDialog
from .image_view import ImageView
from .workdir import IMAGE_EXTENSIONS, list_images, neighbor, transcript_path

APP_NAME = "scriptoria-qt"
POSITIONS = ("left", "right", "top", "bottom")
TRANSCRIPT_MARK = "\u2713 "
NO_MARK = "    "

QImageReader.setAllocationLimit(0)  # A scan can be larger than the default limit of Qt.


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.image_path: Path | None = None
        self.images: list[Path] = []
        self.settings = QSettings(APP_NAME, APP_NAME)

        self.view = ImageView()
        self.editor = Editor()
        self.editor.setEnabled(False)
        self.splitter = QSplitter()
        self.splitter.addWidget(self.view)
        self.splitter.addWidget(self.editor)
        self.setCentralWidget(self.splitter)

        self.image_list = QListWidget()
        self.image_list.currentItemChanged.connect(self._list_item_changed)
        self.dock = QDockWidget("Images")
        self.dock.setObjectName("images_dock")
        self.dock.setWidget(self.image_list)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.dock)

        self.find_dialog = FindDialog(self.editor, self)
        self._make_actions()
        self._make_menus()
        self._restore_settings()

        self.editor.document().modificationChanged.connect(self.setWindowModified)
        self.editor.undoAvailable.connect(self.act_undo.setEnabled)
        self.editor.redoAvailable.connect(self.act_redo.setEnabled)
        for action in (self.act_cut, self.act_copy, self.act_delete):
            self.editor.copyAvailable.connect(action.setEnabled)
        self.editor.textChanged.connect(self._update_actions)
        self.find_dialog.search_changed.connect(self._update_actions)
        self._update_title()
        self._update_actions()

    # ----- actions and menus -------------------------------------------------

    def _action(self, text, slot, shortcut=None, icon=None, enabled=True) -> QAction:
        action = QAction(text, self)
        action.triggered.connect(lambda: slot())
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
        if icon:
            action.setIcon(QIcon.fromTheme(icon))
        action.setEnabled(enabled)
        return action

    def _make_actions(self) -> None:
        std = QKeySequence.StandardKey
        a = self._action
        self.act_open = a("&Open...", self.open_dialog, std.Open, "document-open")
        self.act_save = a("&Save", self.save, std.Save, "document-save")
        self.act_exit = a("E&xit", self.close, "Ctrl+Q", "application-exit")

        self.act_previous = a("&Previous Image", lambda: self.go(-1), "Alt+Left", "go-previous")
        self.act_next = a("&Next Image", lambda: self.go(1), "Alt+Right", "go-next")
        self.act_zoom_in = a("Zoom &In", self.view.zoom_in, "Ctrl++", "zoom-in")
        self.act_zoom_out = a("Zoom &Out", self.view.zoom_out, "Ctrl+-", "zoom-out")
        self.act_fit = a("&Fit to Window", self.view.fit, "Ctrl+9", "zoom-fit-best")
        self.act_actual = a("&Actual Size", self.view.actual_size, "Ctrl+0", "zoom-original")
        self.act_brightness = a("&Brightness/Contrast...", self.brightness_contrast)
        self.act_color = a("&Color Balance...", self.color_balance)

        self.act_undo = a("&Undo", self.editor.undo, std.Undo, "edit-undo", False)
        self.act_redo = a("&Redo", self.editor.redo, std.Redo, "edit-redo", False)
        self.act_cut = a("Cu&t", self.editor.cut, std.Cut, "edit-cut", False)
        self.act_copy = a("&Copy", self.editor.copy, std.Copy, "edit-copy", False)
        self.act_paste = a("&Paste", self.editor.paste, std.Paste, "edit-paste")
        self.act_delete = a(
            "&Delete", lambda: self.editor.textCursor().removeSelectedText(), None, "edit-delete", False
        )
        self.act_select_all = a("Select &All", self.editor.selectAll, std.SelectAll, "edit-select-all")
        self.act_find = a("&Find...", lambda: self.find_dialog.open_for(False), std.Find, "edit-find")
        self.act_find_next = a("Find &Next", lambda: self.find_dialog.find(False), "F3")
        self.act_find_previous = a("Find Pre&vious", lambda: self.find_dialog.find(True), "Shift+F3")
        self.act_replace = a(
            "&Replace...", lambda: self.find_dialog.open_for(True), "Ctrl+H", "edit-find-replace"
        )
        self.act_font = a("Change F&ont...", self.change_font, None, "preferences-desktop-font")
        self.act_about = a("&About", self.about, None, "help-about")

        self.position_group = QActionGroup(self)
        self.position_actions = {}
        for position in POSITIONS:
            action = QAction(position.capitalize(), self, checkable=True)
            action.triggered.connect(lambda _=False, p=position: self.set_image_position(p))
            self.position_group.addAction(action)
            self.position_actions[position] = action

    def _make_menus(self) -> None:
        bar = self.menuBar()
        menu = bar.addMenu("&File")
        menu.addActions([self.act_open, self.act_save])
        menu.addSeparator()
        menu.addAction(self.act_exit)

        menu = bar.addMenu("&Image")
        menu.addActions([self.act_previous, self.act_next])
        menu.addSeparator()
        menu.addActions([self.act_zoom_in, self.act_zoom_out, self.act_fit, self.act_actual])
        menu.addSeparator()
        menu.addActions([self.act_brightness, self.act_color])

        menu = bar.addMenu("&Text")
        menu.addActions([self.act_undo, self.act_redo])
        menu.addSeparator()
        menu.addActions([self.act_cut, self.act_copy, self.act_paste, self.act_delete, self.act_select_all])
        menu.addSeparator()
        menu.addActions([self.act_find, self.act_find_next, self.act_find_previous, self.act_replace])
        menu.addSeparator()
        menu.addAction(self.act_font)

        menu = bar.addMenu("&Options")
        menu.addMenu("Image &Position").addActions(self.position_group.actions())
        menu.addAction(self.dock.toggleViewAction())

        bar.addMenu("&Help").addAction(self.act_about)

        toolbar = self.addToolBar("Main")
        toolbar.setObjectName("main_toolbar")
        toolbar.addActions([self.act_open, self.act_save])
        toolbar.addSeparator()
        toolbar.addActions([self.act_previous, self.act_next])
        toolbar.addSeparator()
        toolbar.addActions([self.act_zoom_in, self.act_zoom_out, self.act_fit, self.act_actual])
        toolbar.addSeparator()
        toolbar.addActions([self.act_undo, self.act_redo, self.act_find, self.act_replace])

    def _update_actions(self) -> None:
        has_image = self.image_path is not None
        has_text = has_image and not self.editor.document().isEmpty()
        has_search = has_text and bool(self.find_dialog.search_text())
        for action in (
            self.act_save, self.act_zoom_in, self.act_zoom_out, self.act_fit, self.act_actual,
            self.act_brightness, self.act_color, self.act_paste, self.act_select_all,
        ):
            action.setEnabled(has_image)
        for action in (self.act_find, self.act_replace):
            action.setEnabled(has_text)
        for action in (self.act_find_next, self.act_find_previous):
            action.setEnabled(has_search)
        current = self.image_path
        self.act_previous.setEnabled(has_image and neighbor(self.images, current, -1) is not None)
        self.act_next.setEnabled(has_image and neighbor(self.images, current, 1) is not None)

    def _update_title(self) -> None:
        name = f"{self.image_path.name}[*] - {APP_NAME}" if self.image_path else f"{APP_NAME}[*]"
        self.setWindowTitle(name)

    # ----- settings ----------------------------------------------------------

    def _restore_settings(self) -> None:
        s = self.settings
        if s.contains("geometry"):
            self.restoreGeometry(s.value("geometry"))
            self.restoreState(s.value("state"))
        else:
            self.resize(1200, 800)
        self.set_image_position(s.value("image_position", "left"))
        if s.contains("splitter"):
            self.splitter.restoreState(s.value("splitter"))
        font = QFont("monospace")
        font.setStyleHint(QFont.StyleHint.Monospace)
        if s.contains("font"):
            font.fromString(s.value("font"))
        self.editor.setFont(font)

    def _save_settings(self) -> None:
        s = self.settings
        s.setValue("geometry", self.saveGeometry())
        s.setValue("state", self.saveState())
        s.setValue("splitter", self.splitter.saveState())
        s.setValue("image_position", self.image_position)
        s.setValue("font", self.editor.font().toString())

    def set_image_position(self, position: str) -> None:
        if position not in POSITIONS:
            position = "left"
        self.image_position = position
        vertical = position in ("top", "bottom")
        self.splitter.setOrientation(Qt.Orientation.Vertical if vertical else Qt.Orientation.Horizontal)
        self.splitter.insertWidget(0 if position in ("left", "top") else 1, self.view)
        self.position_actions[position].setChecked(True)

    def change_font(self) -> None:
        ok, font = QFontDialog.getFont(self.editor.font(), self)
        if ok:
            self.editor.setFont(font)

    # ----- image and transcript ----------------------------------------------

    def open_dialog(self) -> None:
        patterns = " ".join(f"*{ext}" for ext in IMAGE_EXTENSIONS)
        start = str(self.image_path.parent) if self.image_path else self.settings.value("last_dir", "")
        name, _ = QFileDialog.getOpenFileName(self, "Open Image", start, f"Images ({patterns});;All files (*)")
        if name:
            self.open_path(Path(name))

    def open_path(self, path: Path) -> bool:
        """Open an image, or the first image of a directory."""
        path = Path(path).absolute()
        if path.is_dir():
            images = list_images(path)
            if not images:
                QMessageBox.warning(self, APP_NAME, f'The directory "{path}" contains no image.')
                return False
            path = images[0]
        return self.open_image(path)

    def open_image(self, path: Path) -> bool:
        """Open an image and its transcript. Return False if the current image stays."""
        if not self.maybe_save():
            self._select_current()
            return False
        reader = QImageReader(str(path))
        reader.setAutoTransform(True)
        image = reader.read()
        if image.isNull():
            QMessageBox.warning(self, APP_NAME, f'Cannot read the image "{path}".\n{reader.errorString()}')
            self._select_current()
            return False
        transcript = transcript_path(path)
        try:
            text = transcript.read_text(encoding="utf-8") if transcript.exists() else ""
        except (OSError, UnicodeDecodeError) as error:
            QMessageBox.warning(self, APP_NAME, f'Cannot read the transcript "{transcript}".\n{error}')
            self._select_current()
            return False
        keep_zoom = self.view.has_image()
        self.image_path = path
        self.view.set_image(image, keep_zoom=keep_zoom)
        self.editor.setEnabled(True)
        self.editor.setPlainText(text)
        self.editor.document().setModified(False)
        self.setWindowModified(False)
        self.settings.setValue("last_dir", str(path.parent))
        self._fill_list()
        self._update_title()
        self._update_actions()
        self.editor.setFocus()
        return True

    def save(self) -> bool:
        """Write the transcript. An empty editor makes no new file."""
        if self.image_path is None:
            return True
        transcript = transcript_path(self.image_path)
        text = self.editor.toPlainText()
        if text or transcript.exists():
            try:
                transcript.write_text(text, encoding="utf-8")
            except OSError as error:
                QMessageBox.critical(self, APP_NAME, f'Cannot write the transcript "{transcript}".\n{error}')
                return False
        self.editor.document().setModified(False)
        self._mark_current()
        return True

    def maybe_save(self) -> bool:
        """Ask about unsaved changes. Return False if the user cancels."""
        if self.image_path is None or not self.editor.document().isModified():
            return True
        buttons = QMessageBox.StandardButton
        answer = QMessageBox.question(
            self,
            APP_NAME,
            f'The transcript of "{self.image_path.name}" has unsaved changes.\nDo you want to save them?',
            buttons.Save | buttons.Discard | buttons.Cancel,
            buttons.Save,
        )
        if answer == buttons.Save:
            return self.save()
        return answer == buttons.Discard

    def closeEvent(self, event) -> None:
        if self.maybe_save():
            self._save_settings()
            event.accept()
        else:
            event.ignore()

    # ----- navigation --------------------------------------------------------

    def go(self, step: int) -> None:
        if self.image_path is None:
            return
        target = neighbor(self.images, self.image_path, step)
        if target is not None:
            self.open_image(target)

    def _fill_list(self) -> None:
        self.images = list_images(self.image_path.parent)
        if self.image_path not in self.images:  # for example, an extension that is not in the list
            self.images.append(self.image_path)
        self.image_list.blockSignals(True)
        self.image_list.clear()
        for image in self.images:
            mark = TRANSCRIPT_MARK if transcript_path(image).exists() else NO_MARK
            item = QListWidgetItem(mark + image.name)
            item.setData(Qt.ItemDataRole.UserRole, image)
            self.image_list.addItem(item)
        self.image_list.blockSignals(False)
        self._select_current()

    def _select_current(self) -> None:
        if self.image_path in self.images:
            self.image_list.blockSignals(True)
            self.image_list.setCurrentRow(self.images.index(self.image_path))
            self.image_list.blockSignals(False)

    def _mark_current(self) -> None:
        if self.image_path in self.images:
            item = self.image_list.item(self.images.index(self.image_path))
            mark = TRANSCRIPT_MARK if transcript_path(self.image_path).exists() else NO_MARK
            item.setText(mark + self.image_path.name)

    def _list_item_changed(self, item, _previous) -> None:
        if item is not None:
            self.open_image(item.data(Qt.ItemDataRole.UserRole))

    # ----- adjustments -------------------------------------------------------

    def _adjust(self, title: str, fields: dict[str, str]) -> None:
        before = self.view.adjustments
        dialog = SliderDialog(title, [(label, getattr(before, name)) for name, label in fields.items()], self)
        dialog.changed.connect(
            lambda values: self.view.set_adjustments(replace(self.view.adjustments, **dict(zip(fields, values))))
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            self.view.set_adjustments(before)

    def brightness_contrast(self) -> None:
        self._adjust("Brightness/Contrast", {"brightness": "Brightness", "contrast": "Contrast"})

    def color_balance(self) -> None:
        self._adjust("Color Balance", {"red": "Red", "green": "Green", "blue": "Blue"})

    # ----- help --------------------------------------------------------------

    def about(self) -> None:
        QMessageBox.about(
            self,
            f"About {APP_NAME}",
            f"<b>{APP_NAME}</b> {version(APP_NAME)}"
            "<p>A tool to transcribe scanned documents.</p>"
            "<p>A Python and Qt port of Scriptoria, copyright 2010 João Marcelo S. Vaz.</p>"
            "<p>This program is free software under the GNU General Public License, version 3 or later. "
            "It comes with no warranty.</p>",
        )
