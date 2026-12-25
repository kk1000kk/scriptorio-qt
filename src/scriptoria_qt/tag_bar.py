"""The tags of the open image, with a field to add a tag."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QToolButton, QWidget

from .i18n import tr
from .tags import canonical_tag
from .workdir import fold


class TagBar(QWidget):
    tags_changed = Signal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.tags: list[str] = []
        self.available: list[str] = []
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(QLabel(tr("Tags:")))
        self._chips = QHBoxLayout()
        layout.addLayout(self._chips)
        self.combo = QComboBox(editable=True)
        self.combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.combo.setMinimumWidth(160)
        self.combo.lineEdit().setPlaceholderText(tr("Add a tag..."))
        self.combo.textActivated.connect(self.add)
        self.combo.lineEdit().returnPressed.connect(lambda: self.add(self.combo.currentText()))
        layout.addWidget(self.combo)
        layout.addStretch(1)

    def set_tags(self, tags: list[str], available: list[str]) -> None:
        """Show the tags of the image. The list proposes the other available tags."""
        self.tags = list(tags)
        self.available = list(available)
        while self._chips.count():
            self._chips.takeAt(0).widget().deleteLater()
        for tag in self.tags:
            chip = QToolButton(text=f"{tag}  \u00d7", toolTip=tr('Remove the tag "{tag}"').format(tag=tag))
            chip.clicked.connect(lambda _=False, t=tag: self.remove(t))
            self._chips.addWidget(chip)
        self.combo.blockSignals(True)
        self.combo.clear()
        self.combo.addItems([tag for tag in self.available if tag not in self.tags])
        self.combo.setCurrentIndex(-1)
        self.combo.clearEditText()
        self.combo.blockSignals(False)

    def add(self, text: str) -> None:
        tag = canonical_tag(text, self.available)
        self.combo.clearEditText()
        if tag and fold(tag) not in [fold(t) for t in self.tags]:
            self.tags_changed.emit(self.tags + [tag])

    def remove(self, tag: str) -> None:
        self.tags_changed.emit([t for t in self.tags if t != tag])
