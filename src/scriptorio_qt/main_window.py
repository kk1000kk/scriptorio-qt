"""Main window: menus, actions, navigation and the save rules."""

import hashlib
import json
import time

from dataclasses import replace
from importlib.metadata import version
from pathlib import Path

from PySide6.QtCore import QDir, QLocale, QSettings, QStandardPaths, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QFont, QIcon, QImageReader, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDockWidget,
    QFileDialog,
    QFileSystemModel,
    QFontDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressDialog,
    QSplitter,
    QStackedWidget,
    QToolButton,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from .adjustments import SliderDialog
from .convert import convert_files, rtf_without_transcript
from .editor import Editor, FindDialog
from .i18n import available_languages, tr
from .image_view import ImageView
from .rotations import image_rotation, set_image_rotation
from .tag_bar import TagBar
from .updater import check_for_updates
from .tags import all_tags, available_tags, image_tags, set_image_tags
from .workdir import IMAGE_EXTENSIONS, TranscriptIndex, fold, list_images, natural_key, neighbor, transcript_path

APP_NAME = "scriptorio-qt"
POSITIONS = ("left", "right", "top", "bottom")
TRANSCRIPT_MARK = "\u2713 "
MAX_RESULTS = 2000
SNIPPET_CONTEXT = 40


class ExplorerModel(QFileSystemModel):
    """Directories and images. The name of an image with a transcript has a mark."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFilter(QDir.Filter.AllDirs | QDir.Filter.Files | QDir.Filter.NoDotAndDotDot)
        self.setNameFilters([f"*{ext}" for ext in IMAGE_EXTENSIONS])
        self.setNameFilterDisables(False)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        value = super().data(index, role)
        if role == Qt.ItemDataRole.DisplayRole and index.column() == 0 and not self.isDir(index):
            if transcript_path(Path(self.filePath(index))).exists():
                return TRANSCRIPT_MARK + value
        return value

QImageReader.setAllocationLimit(0)  # A scan can be larger than the default limit of Qt.


class ConvertWorker(QThread):
    """Finds or converts RTF files in a thread, so that the window stays active.

    With `paths=None` it finds the RTF files below the root. With a list, it converts the list.
    """

    progress = Signal(int, int)  # done, total. The total is 0 during the scan.

    def __init__(self, root: Path, paths: list[Path] | None = None, parent=None):
        super().__init__(parent)
        self.root = root
        self.paths = paths
        self.result = None
        self._last_report = 0.0

    def _report(self, done: int, total: int = 0) -> None:
        now = time.monotonic()
        if now - self._last_report >= 0.1 or done == total:  # no more than 10 signals each second
            self._last_report = now
            self.progress.emit(done, total)

    def run(self) -> None:
        if self.paths is None:
            self.result = rtf_without_transcript(self.root, self._report, self.isInterruptionRequested)
        else:
            self.result = convert_files(self.paths, self._report, self.isInterruptionRequested)


class TagsWorker(QThread):
    """Reads all the tags below the root directory, one time for each root directory."""

    def __init__(self, root: Path, parent=None):
        super().__init__(parent)
        self.root = root
        self.tagged: dict[Path, list[str]] = {}

    def run(self) -> None:
        self.tagged = all_tags(self.root, self.isInterruptionRequested)


class IndexWorker(QThread):
    """Makes the transcript index agree with the disk, one time for each root directory."""

    progress = Signal(int)  # transcripts examined

    def __init__(self, index: TranscriptIndex, parent=None):
        super().__init__(parent)
        self.index = index
        self._last_report = 0.0

    def _report(self, count: int) -> None:
        now = time.monotonic()
        if now - self._last_report >= 0.2:
            self._last_report = now
            self.progress.emit(count)

    def run(self) -> None:
        self.index.load()  # the text of the last session: searches work immediately
        self.index.refresh(self.isInterruptionRequested, self._report)


class SearchWorker(QThread):
    """Searches the transcript index in a thread. The search reads no file."""

    def __init__(self, index: TranscriptIndex, query: str, parent=None):
        super().__init__(parent)
        self.index, self.query = index, query
        self.matches = None  # stays None if the search is cancelled

    def run(self) -> None:
        self.matches = self.index.search(self.query, self.isInterruptionRequested)


class MainWindow(QMainWindow):
    def __init__(self, settings: QSettings | None = None, cache_dir: Path | None = None):
        super().__init__()
        self.image_path: Path | None = None
        self.images: list[Path] = []
        self.root: Path | None = None
        self.settings = settings or QSettings(APP_NAME, APP_NAME)

        self.view = ImageView()
        self.editor = Editor()
        self.tag_bar = TagBar()
        self.tag_bar.tags_changed.connect(self._set_tags)
        self.filter_tags: list[str] = []
        # The tags below the root directory. A thread reads them one time. Then the
        # application keeps them current, with no more read of the directory tree.
        self._tagged: dict[Path, list[str]] = {}
        self._tag_edits: dict[Path, list[str]] = {}  # changes made while the thread reads
        self._tags_worker: TagsWorker | None = None
        # The text of the transcripts below the root directory, for the search.
        self._cache_dir = cache_dir or Path(
            QStandardPaths.writableLocation(QStandardPaths.StandardLocation.CacheLocation)
        )
        self._index: TranscriptIndex | None = None
        self._index_worker: IndexWorker | None = None
        self._index_label = QLabel()
        self.statusBar().addPermanentWidget(self._index_label)
        self._search_worker: SearchWorker | None = None
        self.text_panel = QWidget()
        self.text_panel.setEnabled(False)
        text_layout = QVBoxLayout(self.text_panel)
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.addWidget(self.tag_bar)
        text_layout.addWidget(self.editor)
        self.splitter = QSplitter()
        self.splitter.addWidget(self.view)
        self.splitter.addWidget(self.text_panel)
        self.setCentralWidget(self.splitter)

        self.model = ExplorerModel(self)
        self.tree = QTreeView()
        self.tree.setModel(self.model)
        self.tree.setHeaderHidden(True)
        for column in range(1, self.model.columnCount()):
            self.tree.hideColumn(column)
        self.tree.selectionModel().currentChanged.connect(self._tree_current_changed)
        self.dock = QDockWidget(tr("Explorer"))
        self.dock.setObjectName("images_dock")
        self.search_edit = QLineEdit(placeholderText=tr("Search the transcripts..."), clearButtonEnabled=True)
        self.results = QListWidget()
        self.results.setWordWrap(True)
        self.results.itemClicked.connect(self._open_result)
        self.results.itemActivated.connect(self._open_result)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.tree)
        self.stack.addWidget(self.results)
        # Search one time after the user stops typing.
        self._search_timer = QTimer(self, singleShot=True, interval=300)
        self._search_timer.timeout.connect(self.search)
        self.search_edit.textChanged.connect(self._search_timer.start)
        self.search_edit.returnPressed.connect(self.search)
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        self.tags_button = QToolButton(
            text=tr("Tags"), toolTip=tr("Show only the images that have all the selected tags")
        )
        self.tags_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.tags_menu = QMenu(self.tags_button)
        self.tags_menu.aboutToShow.connect(self._fill_tags_menu)
        self.tags_button.setMenu(self.tags_menu)
        search_row = QHBoxLayout()
        search_row.addWidget(self.search_edit)
        search_row.addWidget(self.tags_button)
        layout.addLayout(search_row)
        layout.addWidget(self.stack)
        self.dock.setWidget(panel)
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
        self.act_open = a(tr("&Open..."), self.open_dialog, std.Open, "document-open")
        self.act_open_folder = a(tr("Open &Folder..."), self.open_folder_dialog, "Ctrl+Shift+O", "folder-open")
        self.act_save = a(tr("&Save"), self.save, std.Save, "document-save")
        self.act_convert = a(tr("&Convert RTF Transcripts..."), self.convert_rtf, None, "document-import")
        self.act_convert.setToolTip(tr("Make a Markdown transcript for each RTF file below the root directory"))
        self.act_exit = a(tr("E&xit"), self.close, "Ctrl+Q", "application-exit")

        self.act_previous = a(tr("&Previous Image"), lambda: self.go(-1), "Alt+Left", "go-previous")
        self.act_next = a(tr("&Next Image"), lambda: self.go(1), "Alt+Right", "go-next")
        self.act_zoom_in = a(tr("Zoom &In"), self.view.zoom_in, "Ctrl++", "zoom-in")
        self.act_zoom_out = a(tr("Zoom &Out"), self.view.zoom_out, "Ctrl+-", "zoom-out")
        self.act_fit = a(tr("&Fit to Window"), self.view.fit, "Ctrl+9", "zoom-fit-best")
        self.act_actual = a(tr("&Actual Size"), self.view.actual_size, "Ctrl+0", "zoom-original")
        self.act_rotate_left = a(tr("Rotate &Left"), lambda: self.rotate(-90), "Ctrl+Shift+R", "object-rotate-left")
        self.act_rotate_right = a(tr("Rotate &Right"), lambda: self.rotate(90), "Ctrl+R", "object-rotate-right")
        self.act_brightness = a(tr("&Brightness/Contrast..."), self.brightness_contrast)
        self.act_color = a(tr("&Color Balance..."), self.color_balance)

        self.act_undo = a(tr("&Undo"), self.editor.undo, std.Undo, "edit-undo", False)
        self.act_redo = a(tr("&Redo"), self.editor.redo, std.Redo, "edit-redo", False)
        self.act_cut = a(tr("Cu&t"), self.editor.cut, std.Cut, "edit-cut", False)
        self.act_copy = a(tr("&Copy"), self.editor.copy, std.Copy, "edit-copy", False)
        self.act_paste = a(tr("&Paste"), self.editor.paste, std.Paste, "edit-paste")
        self.act_delete = a(
            tr("&Delete"), lambda: self.editor.textCursor().removeSelectedText(), None, "edit-delete", False
        )
        self.act_select_all = a(tr("Select &All"), self.editor.selectAll, std.SelectAll, "edit-select-all")
        self.act_find = a(tr("&Find..."), lambda: self.find_dialog.open_for(False), std.Find, "edit-find")
        self.act_find_next = a(tr("Find &Next"), lambda: self.find_dialog.find(False), "F3")
        self.act_find_previous = a(tr("Find Pre&vious"), lambda: self.find_dialog.find(True), "Shift+F3")
        self.act_replace = a(
            tr("&Replace..."), lambda: self.find_dialog.open_for(True), "Ctrl+H", "edit-find-replace"
        )
        self.act_search = a(tr("&Search Transcripts..."), self.focus_search, "Ctrl+Shift+F", "system-search")
        self.act_font = a(tr("Change F&ont..."), self.change_font, None, "preferences-desktop-font")
        self.act_about = a(tr("&About"), self.about, None, "help-about")
        self.act_update = a(
            tr("Check for &Updates..."), lambda: check_for_updates(self), None, "system-software-update"
        )

        self.position_group = QActionGroup(self)
        self.position_actions = {}
        labels = {"left": tr("Left"), "right": tr("Right"), "top": tr("Top"), "bottom": tr("Bottom")}
        for position in POSITIONS:
            action = QAction(labels[position], self, checkable=True)
            action.triggered.connect(lambda _=False, p=position: self.set_image_position(p))
            self.position_group.addAction(action)
            self.position_actions[position] = action

    def _make_menus(self) -> None:
        bar = self.menuBar()
        menu = bar.addMenu(tr("&File"))
        menu.addActions([self.act_open, self.act_open_folder, self.act_save])
        menu.addSeparator()
        menu.addAction(self.act_convert)
        menu.addSeparator()
        menu.addAction(self.act_exit)

        menu = bar.addMenu(tr("&Image"))
        menu.addActions([self.act_previous, self.act_next])
        menu.addSeparator()
        menu.addActions([self.act_zoom_in, self.act_zoom_out, self.act_fit, self.act_actual])
        menu.addSeparator()
        menu.addActions([self.act_rotate_left, self.act_rotate_right])
        menu.addSeparator()
        menu.addActions([self.act_brightness, self.act_color])

        menu = bar.addMenu(tr("&Text"))
        menu.addActions([self.act_undo, self.act_redo])
        menu.addSeparator()
        menu.addActions([self.act_cut, self.act_copy, self.act_paste, self.act_delete, self.act_select_all])
        menu.addSeparator()
        menu.addActions([self.act_find, self.act_find_next, self.act_find_previous, self.act_replace])
        menu.addAction(self.act_search)
        menu.addSeparator()
        menu.addAction(self.act_font)

        menu = bar.addMenu(tr("&Options"))
        menu.addMenu(tr("Image &Position")).addActions(self.position_group.actions())
        menu.addAction(self.dock.toggleViewAction())
        language_menu = menu.addMenu(tr("&Language"))
        language_group = QActionGroup(self)
        current = self.settings.value("language", "")
        for code in [""] + available_languages():
            name = tr("System language")
            if code:
                name = "English" if code == "en" else QLocale(code).nativeLanguageName().capitalize()
            action = language_menu.addAction(name)
            action.setCheckable(True)
            action.setChecked(code == current)
            action.triggered.connect(lambda _=False, c=code: self.set_language(c))
            language_group.addAction(action)

        bar.addMenu(tr("&Help")).addActions([self.act_update, self.act_about])

        toolbar = self.addToolBar(tr("Main"))
        toolbar.setObjectName("main_toolbar")
        toolbar.addActions([self.act_open, self.act_open_folder, self.act_save, self.act_convert])
        toolbar.addSeparator()
        toolbar.addActions([self.act_previous, self.act_next])
        toolbar.addSeparator()
        toolbar.addActions([self.act_zoom_in, self.act_zoom_out, self.act_fit, self.act_actual])
        toolbar.addActions([self.act_rotate_left, self.act_rotate_right])
        toolbar.addSeparator()
        toolbar.addActions([self.act_undo, self.act_redo, self.act_find, self.act_replace])

    def _update_actions(self) -> None:
        has_image = self.image_path is not None
        self.act_convert.setEnabled(self.root is not None)
        has_text = has_image and not self.editor.document().isEmpty()
        has_search = has_text and bool(self.find_dialog.search_text())
        for action in (
            self.act_save, self.act_zoom_in, self.act_zoom_out, self.act_fit, self.act_actual,
            self.act_rotate_left, self.act_rotate_right,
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
        else:
            self.splitter.setSizes([10000, 10000])  # two equal parts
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

    def set_language(self, code: str) -> None:
        self.settings.setValue("language", code)
        QMessageBox.information(self, APP_NAME, tr("The language changes when you start the application again."))

    def change_font(self) -> None:
        ok, font = QFontDialog.getFont(self.editor.font(), self)
        if ok:
            self.editor.setFont(font)

    # ----- image and transcript ----------------------------------------------

    def open_dialog(self) -> None:
        patterns = " ".join(f"*{ext}" for ext in IMAGE_EXTENSIONS)
        start = str(self.image_path.parent) if self.image_path else str(self.root or "")
        name, _ = QFileDialog.getOpenFileName(
            self, tr("Open Image"), start, f"{tr('Images')} ({patterns});;{tr('All files')} (*)"
        )
        if name:
            self.open_path(Path(name))

    def open_folder_dialog(self) -> None:
        start = str(self.root) if self.root else self.settings.value("root", "")
        name = QFileDialog.getExistingDirectory(self, tr("Open Folder"), start)
        if name:
            self.open_path(Path(name))

    def set_root(self, directory: Path) -> None:
        """Make the directory the top of the explorer."""
        self.root = directory
        self.tree.setRootIndex(self.model.setRootPath(str(directory)))
        self.dock.setWindowTitle(f"{tr('Explorer')} - {directory.name}")
        self.settings.setValue("root", str(directory))
        self._stop_workers()
        name = hashlib.sha256(str(directory).encode("utf-8")).hexdigest()[:16]
        self._index = TranscriptIndex(directory, self._cache_dir / f"index-{name}.sqlite")
        self._start_index()
        self._tagged, self._tag_edits = {}, {}
        self._tags_worker = TagsWorker(directory, self)
        self._tags_worker.finished.connect(lambda worker=self._tags_worker: self._tags_read(worker))
        self._tags_worker.start()
        self.filter_tags = []
        self.tags_button.setText(tr("Tags"))
        self.search_edit.clear()
        self.search()

    def open_path(self, path: Path) -> bool:
        """Open an image. A directory becomes the root, and its first image opens."""
        path = Path(path).absolute()
        if not path.is_dir():
            return self.open_image(path)
        self.set_root(path)
        last = self._last_images().get(str(path))
        if last and Path(last).is_file() and self.open_image(Path(last)):
            return True
        images = list_images(path)
        return self.open_image(images[0]) if images else True

    def _last_images(self) -> dict[str, str]:
        """The last open image of each root directory."""
        try:
            return dict(json.loads(self.settings.value("last_images", "{}")))
        except (TypeError, ValueError):
            return {}

    def open_image(self, path: Path) -> bool:
        """Open an image and its transcript. Return False if the current image stays."""
        if not self.maybe_save():
            self._select_current()
            return False
        reader = QImageReader(str(path))
        reader.setAutoTransform(True)
        image = reader.read()
        if image.isNull():
            QMessageBox.warning(self, APP_NAME, tr('Cannot read the image "{path}".').format(path=path) + "\n" + reader.errorString())
            self._select_current()
            return False
        transcript = transcript_path(path)
        try:
            text = transcript.read_text(encoding="utf-8") if transcript.exists() else ""
        except (OSError, UnicodeDecodeError) as error:
            QMessageBox.warning(self, APP_NAME, tr('Cannot read the transcript "{path}".').format(path=transcript) + f"\n{error}")
            self._select_current()
            return False
        keep_zoom = self.view.has_image()
        self.image_path = path
        self.view.rotation = image_rotation(path)
        self.view.set_image(image, keep_zoom=keep_zoom)
        self.text_panel.setEnabled(True)
        self.editor.setPlainText(text)
        self.editor.document().setModified(False)
        self.setWindowModified(False)
        if self.root is None or not path.is_relative_to(self.root):
            self.set_root(path.parent)
        self.images = list_images(path.parent)
        self._show_tags()
        last_images = self._last_images()
        last_images[str(self.root)] = str(path)
        self.settings.setValue("last_images", json.dumps(last_images))
        self._select_current()
        self._update_title()
        self._update_actions()
        self.editor.setFocus()
        return True

    def rotate(self, degrees: int) -> None:
        """Turn the view of the open image and write its rotation immediately."""
        if self.image_path is None:
            return
        self.view.rotate_by(degrees)
        try:
            set_image_rotation(self.image_path, self.view.rotation)
        except OSError as error:
            QMessageBox.critical(self, APP_NAME, tr("Cannot write the rotation.") + f"\n{error}")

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
                QMessageBox.critical(self, APP_NAME, tr('Cannot write the transcript "{path}".').format(path=transcript) + f"\n{error}")
                return False
        self.editor.document().setModified(False)
        self._mark_current()
        if self._index is not None:
            self._index.update_file(self.image_path)  # the search sees the new text
        return True

    def maybe_save(self) -> bool:
        """Ask about unsaved changes. Return False if the user cancels."""
        if self.image_path is None or not self.editor.document().isModified():
            return True
        buttons = QMessageBox.StandardButton
        answer = QMessageBox.question(
            self,
            APP_NAME,
            tr('The transcript of "{name}" has unsaved changes.\nDo you want to save them?').format(
                name=self.image_path.name
            ),
            buttons.Save | buttons.Discard | buttons.Cancel,
            buttons.Save,
        )
        if answer == buttons.Save:
            return self.save()
        return answer == buttons.Discard

    def _run_with_progress(self, worker, label: str):
        """Run the worker behind a progress dialog. Return (result, cancelled).

        The worker is a thread with a `progress(done, total)` signal and a `result`.
        """
        dialog = QProgressDialog(label.format(done=0, total=0), tr("Cancel"), 0, 0, self)
        dialog.setWindowTitle(APP_NAME)
        dialog.setWindowModality(Qt.WindowModality.WindowModal)
        dialog.setMinimumDuration(0)
        dialog.setAutoClose(False)
        dialog.setAutoReset(False)

        def show_progress(done: int, total: int) -> None:
            dialog.setLabelText(label.format(done=done, total=total))
            if total:
                dialog.setRange(0, total)
                dialog.setValue(done)

        worker.progress.connect(show_progress)
        worker.finished.connect(dialog.accept)
        dialog.canceled.connect(worker.requestInterruption)
        worker.start()
        dialog.exec()
        worker.wait()  # after Cancel, the worker completes the current file first
        return worker.result, dialog.wasCanceled()

    def convert_rtf(self) -> None:
        """Make a Markdown transcript for each RTF file below the root directory that has none."""
        if self.root is None or not self.maybe_save():
            return
        pending, cancelled = self._run_with_progress(
            ConvertWorker(self.root, None, self), tr("Looking for RTF files...\n{done} found")
        )
        if cancelled:
            return
        if not pending:
            QMessageBox.information(self, APP_NAME, tr("No RTF file without a transcript is below the root directory."))
            return
        question = tr(
            "Convert {count} RTF files below \"{root}\" to Markdown transcripts?\n"
            "Only the text stays. The RTF files and the existing transcripts do not change."
        ).format(count=len(pending), root=self.root)
        buttons = QMessageBox.StandardButton
        if QMessageBox.question(self, APP_NAME, question, buttons.Yes | buttons.No, buttons.Yes) != buttons.Yes:
            return
        result, _ = self._run_with_progress(
            ConvertWorker(self.root, pending, self), tr("Converting the RTF files...\n{done} of {total}")
        )
        message = tr("{count} transcripts made.").format(count=result.converted)
        if result.cancelled:
            message += "\n" + tr("You stopped the conversion. Start it again to convert the other files.")
        if result.empty:
            message += "\n" + tr("{count} RTF files have no text.").format(count=result.empty)
        if result.failed:
            message += "\n" + tr("{count} RTF files failed:").format(count=len(result.failed))
            message += "".join(f"\n{path.relative_to(self.root)}" for path in result.failed[:20])
        QMessageBox.information(self, APP_NAME, message)
        if self.image_path is not None:
            self.open_image(self.image_path)  # its transcript is possibly new
        self.tree.viewport().update()
        self._start_index()  # the new transcripts. The search runs again at the end.

    def _start_index(self) -> None:
        """Read the changes of the root directory into the transcript index, in a thread."""
        self._stop_index()
        worker = IndexWorker(self._index, self)
        worker.progress.connect(
            lambda count: self._index_label.setText(tr("Reading the transcripts... {count}").format(count=count))
        )
        worker.finished.connect(lambda worker=worker: self._index_done(worker))
        self._index_worker = worker
        self._index_label.setText(tr("Reading the transcripts... {count}").format(count=0))
        worker.start()

    def _index_done(self, worker: IndexWorker) -> None:
        if worker is self._index_worker:
            self._index_worker = None
            self._index_label.clear()
            if self.search_edit.text().strip():
                self.search()  # the result with the complete index
        worker.deleteLater()

    def _stop_index(self) -> None:
        if self._index_worker is not None:
            self._index_worker.requestInterruption()
            self._index_worker.wait()
            self._index_worker = None
            self._index_label.clear()

    def _stop_workers(self) -> None:
        self._stop_search()
        self._stop_index()
        if self._tags_worker is not None:
            self._tags_worker.requestInterruption()
            self._tags_worker.wait()
            self._tags_worker = None

    def wait_idle(self) -> None:
        """Wait for the background work and show its results. For the tests."""
        while True:
            workers = [w for w in (self._tags_worker, self._index_worker, self._search_worker) if w is not None]
            for worker in workers:
                worker.wait()
            QApplication.processEvents()  # a result can start a new worker
            if not workers:
                break

    def closeEvent(self, event) -> None:
        if self.maybe_save():
            self._stop_workers()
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

    def _select_current(self) -> None:
        """Show the open image as the current item of the explorer."""
        if self.image_path is None:
            return
        index = self.model.index(str(self.image_path))
        selection = self.tree.selectionModel()
        selection.blockSignals(True)
        self.tree.setCurrentIndex(index)
        selection.blockSignals(False)
        self.tree.scrollTo(index)
        self.tree.viewport().update()

    def _mark_current(self) -> None:
        index = self.model.index(str(self.image_path))
        self.model.dataChanged.emit(index, index)

    def _tree_current_changed(self, index, _previous) -> None:
        path = Path(self.model.filePath(index))
        if self.model.isDir(index) or path == self.image_path:
            return
        if not self.open_image(path):
            # The view can finish its own selection after this signal.
            QTimer.singleShot(0, self._select_current)

    # ----- search ------------------------------------------------------------

    def focus_search(self) -> None:
        self.dock.show()
        self.search_edit.setFocus()
        self.search_edit.selectAll()

    def _stop_search(self) -> None:
        if self._search_worker is not None:
            self._search_worker.requestInterruption()
            self._search_worker.wait()  # no longer than the read of one file
            self._search_worker = None

    def search(self) -> None:
        """Show the explorer, or the images that agree with the search text and the selected tags."""
        self._search_timer.stop()
        self._stop_search()
        query = self.search_edit.text().strip()
        if self.root is None or not (query or self.filter_tags):
            self.results.clear()
            self.stack.setCurrentWidget(self.tree)
            self.statusBar().clearMessage()
            return
        if not query:
            self._show_results("", [])  # tags only: the answer is in memory
            return
        worker = SearchWorker(self._index, query, self)
        worker.finished.connect(lambda worker=worker: self._search_done(worker))
        self._search_worker = worker
        worker.start()

    def _search_done(self, worker: SearchWorker) -> None:
        if worker is self._search_worker:  # not a search that a newer one replaced
            self._search_worker = None
            if worker.matches is not None:
                self._show_results(worker.query, worker.matches)
        worker.deleteLater()

    def _show_results(self, query: str, matches: list) -> None:
        self.results.clear()
        tagged = self._tagged
        wanted = {fold(tag) for tag in self.filter_tags}
        with_tags = [image for image, tags in tagged.items() if wanted <= {fold(tag) for tag in tags}]
        header_font = self.results.font()
        header_font.setBold(True)

        def add_row(text, image, match=None, header=False):
            item = QListWidgetItem(text if header else "    " + text)
            if header:
                item.setFont(header_font)
                item.setBackground(self.palette().alternateBase())
            item.setData(Qt.ItemDataRole.UserRole, (image, match))
            self.results.addItem(item)

        if query:
            if wanted:
                allowed = set(with_tags)
                matches = [match for match in matches if match.image in allowed]
            previous = None
            for match in matches[:MAX_RESULTS]:
                if match.image != previous:  # one header row for each image, then its matches
                    previous = match.image
                    add_row(str(match.image.relative_to(self.root)), match.image, match, header=True)
                start = max(0, match.column - SNIPPET_CONTEXT)
                end = match.column + match.length + SNIPPET_CONTEXT
                more = "..." if end < len(match.text) else ""
                add_row(("..." if start else "") + match.text[start:end].strip() + more, match.image, match)
            count, images = len(matches), len({match.image for match in matches})
            message = tr('{count} lines in {images} transcripts contain "{query}".').format(
                count=count, images=images, query=query
            )
        else:
            with_tags.sort(key=lambda image: natural_key(str(image)))
            for image in with_tags[:MAX_RESULTS]:
                add_row(str(image.relative_to(self.root)), image, header=True)
                add_row(", ".join(tagged[image]), image)
            count = len(with_tags)
            message = tr("{count} images.").format(count=count)
        if wanted:
            message += " " + tr("Tags:") + " " + ", ".join(self.filter_tags) + "."
        if count > MAX_RESULTS:
            message += " " + tr("The list shows the first {count}.").format(count=MAX_RESULTS)
        self.stack.setCurrentWidget(self.results)
        self.statusBar().showMessage(message)

    def _open_result(self, item) -> None:
        image, match = item.data(Qt.ItemDataRole.UserRole)
        if image != self.image_path and not self.open_image(image):
            return
        if match is not None:
            self.editor.select_range(match.line, match.column, match.length)
        self.editor.setFocus()

    # ----- tags --------------------------------------------------------------

    def _tags_read(self, worker: TagsWorker) -> None:
        """The thread read all the tags of the root directory."""
        if worker is not self._tags_worker:
            return  # the root directory changed
        self._tags_worker = None
        self._tagged = worker.tagged
        self._apply_tag_edits(self._tag_edits)
        self._tag_edits = {}
        if self.image_path is not None:
            self._show_tags()
        if self.filter_tags:
            self.search()

    def _apply_tag_edits(self, edits: dict[Path, list[str]]) -> None:
        for image, tags in edits.items():
            if tags:
                self._tagged[image] = tags
            else:
                self._tagged.pop(image, None)

    def _show_tags(self) -> None:
        # The tags of the open image come from one small file. The available tags come from memory.
        tags = image_tags(self.image_path)
        self._apply_tag_edits({self.image_path: tags})
        self.tag_bar.set_tags(tags, available_tags(self._tagged))

    def _set_tags(self, tags: list[str]) -> None:
        """Write the tags of the open image immediately."""
        try:
            set_image_tags(self.image_path, tags)
        except OSError as error:
            QMessageBox.critical(self, APP_NAME, tr("Cannot write the tags.") + f"\n{error}")
        if self._tags_worker is not None:
            self._tag_edits[self.image_path] = image_tags(self.image_path)
        self._show_tags()
        if self.filter_tags:
            self.search()

    def _fill_tags_menu(self) -> None:
        self.tags_menu.clear()
        available = available_tags(self._tagged)
        if not available:
            self.tags_menu.addAction(tr("No image has a tag")).setEnabled(False)
            return
        for tag in available:
            action = self.tags_menu.addAction(tag)
            action.setCheckable(True)
            action.setChecked(tag in self.filter_tags)
            action.toggled.connect(lambda checked, t=tag: self.toggle_filter_tag(t, checked))
        self.tags_menu.addSeparator()
        self.tags_menu.addAction(tr("Clear the tag filter"), lambda: self.set_filter_tags([]))

    def toggle_filter_tag(self, tag: str, checked: bool) -> None:
        tags = [t for t in self.filter_tags if t != tag]
        self.set_filter_tags(tags + [tag] if checked else tags)

    def set_filter_tags(self, tags: list[str]) -> None:
        self.filter_tags = list(tags)
        self.tags_button.setText(f"{tr('Tags')} ({len(tags)})" if tags else tr("Tags"))
        self.search()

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
        self._adjust(tr("Brightness/Contrast"), {"brightness": tr("Brightness"), "contrast": tr("Contrast")})

    def color_balance(self) -> None:
        self._adjust(tr("Color Balance"), {"red": tr("Red"), "green": tr("Green"), "blue": tr("Blue")})

    # ----- help --------------------------------------------------------------

    def about(self) -> None:
        QMessageBox.about(
            self,
            tr("About {name}").format(name=APP_NAME),
            f"<b>{APP_NAME}</b> {version(APP_NAME)}<p>"
            + tr("A tool to transcribe scanned documents.")
            + "</p><p>"
            + tr("A Python and Qt port of Scriptoria, copyright 2010 João Marcelo S. Vaz.")
            + "</p><p>"
            + tr(
                "This program is free software under the GNU General Public License, version 3 or later. "
                "It comes with no warranty."
            )
            + "</p>",
        )
