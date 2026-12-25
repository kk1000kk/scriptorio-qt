"""Markdown source editor with find and replace."""

import re

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat, QTextCursor, QTextDocument
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QGridLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
)

from .i18n import tr


def _format(color: str | None = None, bold: bool = False, italic: bool = False) -> QTextCharFormat:
    fmt = QTextCharFormat()
    if color:
        fmt.setForeground(QColor(color))
    if bold:
        fmt.setFontWeight(QFont.Weight.Bold)
    fmt.setFontItalic(italic)
    return fmt


class MarkdownHighlighter(QSyntaxHighlighter):
    """Colors for the common Markdown marks. The colors are readable on light and dark themes."""

    CODE = _format("#2e8b57")
    LINE_RULES = [
        (re.compile(r"^\s{0,3}#{1,6}\s.*$"), _format("#2a7ae2", bold=True)),
        (re.compile(r"^\s{0,3}>.*$"), _format("#808080", italic=True)),
        (re.compile(r"^\s*([-*+]|\d+[.)])\s"), _format("#d2691e", bold=True)),
        (re.compile(r"^\s{0,3}([-*_])(\s*\1){2,}\s*$"), _format("#808080")),
    ]
    INLINE_RULES = [
        (re.compile(r"(\*\*|__)(?=\S).+?(?<=\S)\1"), _format(bold=True)),
        (re.compile(r"(?<![*\w])\*(?=[^\s*]).+?(?<=[^\s*])\*(?!\*)"), _format(italic=True)),
        (re.compile(r"(?<![_\w])_(?=[^\s_]).+?(?<=[^\s_])_(?![_\w])"), _format(italic=True)),
        (re.compile(r"!?\[[^\]]*\]\([^)]*\)"), _format("#8a2be2")),
        (re.compile(r"`[^`]+`"), CODE),
    ]

    def highlightBlock(self, text: str) -> None:
        in_fence = self.previousBlockState() == 1
        if text.lstrip().startswith(("```", "~~~")):
            self.setFormat(0, len(text), self.CODE)
            self.setCurrentBlockState(0 if in_fence else 1)
            return
        if in_fence:
            self.setFormat(0, len(text), self.CODE)
            self.setCurrentBlockState(1)
            return
        self.setCurrentBlockState(0)
        for pattern, fmt in self.LINE_RULES + self.INLINE_RULES:
            for match in pattern.finditer(text):
                self.setFormat(match.start(), match.end() - match.start(), fmt)


class Editor(QPlainTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._highlighter = MarkdownHighlighter(self.document())

    @staticmethod
    def _flags(case: bool, words: bool, backward: bool = False) -> QTextDocument.FindFlag:
        flags = QTextDocument.FindFlag(0)
        if case:
            flags |= QTextDocument.FindFlag.FindCaseSensitively
        if words:
            flags |= QTextDocument.FindFlag.FindWholeWords
        if backward:
            flags |= QTextDocument.FindFlag.FindBackward
        return flags

    def find_text(self, text: str, case: bool = False, words: bool = False, backward: bool = False) -> bool:
        """Select the next match. The search continues from the other end of the text."""
        if not text:
            return False
        flags = self._flags(case, words, backward)
        if self.find(text, flags):
            return True
        cursor = self.textCursor()
        edge = QTextCursor(self.document())
        edge.movePosition(QTextCursor.MoveOperation.End if backward else QTextCursor.MoveOperation.Start)
        self.setTextCursor(edge)
        if self.find(text, flags):
            return True
        self.setTextCursor(cursor)
        return False

    def select_range(self, line: int, column: int, length: int) -> None:
        """Select a part of a line and show it."""
        block = self.document().findBlockByNumber(line)
        if not block.isValid():
            return
        cursor = QTextCursor(block)
        cursor.setPosition(block.position() + min(column, block.length() - 1))
        cursor.movePosition(QTextCursor.MoveOperation.Right, QTextCursor.MoveMode.KeepAnchor, length)
        self.setTextCursor(cursor)
        self.centerCursor()

    def replace_selection(self, text: str, replacement: str, case: bool = False) -> bool:
        """Replace the selection if it is a match."""
        selected = self.textCursor().selectedText()
        same = selected == text if case else selected.casefold() == text.casefold()
        if not (text and same):
            return False
        self.textCursor().insertText(replacement)
        return True

    def replace_all(self, text: str, replacement: str, case: bool = False, words: bool = False) -> int:
        """Replace each match as one undo step. Return the number of replacements."""
        if not text:
            return 0
        flags = self._flags(case, words)
        edit = QTextCursor(self.document())
        edit.beginEditBlock()
        count = 0
        cursor = self.document().find(text, 0, flags)
        while not cursor.isNull():
            cursor.insertText(replacement)
            count += 1
            cursor = self.document().find(text, cursor, flags)
        edit.endEditBlock()
        return count


class FindDialog(QDialog):
    """Find and replace. The dialog stays open while the user edits."""

    search_changed = Signal()

    def __init__(self, editor: Editor, parent=None):
        super().__init__(parent)
        self.editor = editor
        self.setWindowTitle(tr("Find and Replace"))
        self.find_edit = QLineEdit()
        self.replace_edit = QLineEdit()
        self.case_box = QCheckBox(tr("Match &case"))
        self.words_box = QCheckBox(tr("&Whole words"))
        self._buttons = [
            (QPushButton(tr("Find &Next")), lambda: self.find(False)),
            (QPushButton(tr("Find &Previous")), lambda: self.find(True)),
            (QPushButton(tr("&Replace")), self.replace),
            (QPushButton(tr("Replace &All")), self.replace_all),
        ]
        layout = QGridLayout(self)
        layout.addWidget(QLabel(tr("Find:")), 0, 0)
        layout.addWidget(self.find_edit, 0, 1)
        layout.addWidget(QLabel(tr("Replace with:")), 1, 0)
        layout.addWidget(self.replace_edit, 1, 1)
        layout.addWidget(self.case_box, 2, 1)
        layout.addWidget(self.words_box, 3, 1)
        for row, (button, slot) in enumerate(self._buttons):
            button.clicked.connect(slot)
            layout.addWidget(button, row, 2)
        self._buttons[0][0].setDefault(True)
        self.find_edit.textChanged.connect(self._update)
        self._update()

    def search_text(self) -> str:
        return self.find_edit.text()

    def _update(self) -> None:
        for button, _ in self._buttons:
            button.setEnabled(bool(self.search_text()))
        self.search_changed.emit()

    def open_for(self, replace: bool) -> None:
        selected = self.editor.textCursor().selectedText()
        if selected and "\u2029" not in selected:
            self.find_edit.setText(selected)
        self.show()
        self.raise_()
        self.activateWindow()
        (self.replace_edit if replace and self.search_text() else self.find_edit).setFocus()
        self.find_edit.selectAll()

    def _not_found(self) -> None:
        QMessageBox.information(self, self.windowTitle(), tr('Search string "{text}" not found.').format(text=self.search_text()))

    def find(self, backward: bool) -> bool:
        found = self.editor.find_text(
            self.search_text(), self.case_box.isChecked(), self.words_box.isChecked(), backward
        )
        if not found:
            self._not_found()
        return found

    def replace(self) -> None:
        self.editor.replace_selection(self.search_text(), self.replace_edit.text(), self.case_box.isChecked())
        self.find(False)

    def replace_all(self) -> None:
        count = self.editor.replace_all(
            self.search_text(), self.replace_edit.text(), self.case_box.isChecked(), self.words_box.isChecked()
        )
        if count:
            QMessageBox.information(self, self.windowTitle(), tr("Replaced {count} occurrence(s).").format(count=count))
        else:
            self._not_found()
