"""Entry point: scriptorio-qt [IMAGE | DIRECTORY]"""

import sys
from importlib.resources import files
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from .i18n import set_language
from .main_window import APP_NAME, MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    if QStandardPaths.locate(QStandardPaths.StandardLocation.ApplicationsLocation, f"{APP_NAME}.desktop"):
        app.setDesktopFileName(APP_NAME)  # links the window to scriptorio-qt.desktop
        # Without the installed desktop file, the name only makes the portal warn.
    app.setWindowIcon(QIcon(str(files(__package__).joinpath("icon.png"))))
    if QIcon.themeName() in ("", "hicolor"):  # no desktop theme: hicolor alone has no action icons
        QIcon.setFallbackThemeName("breeze")
    set_language(QSettings(APP_NAME, APP_NAME).value("language", ""), app)
    window = MainWindow()
    window.show()
    # With no argument, start from the root directory of the last session.
    target = next(iter(app.arguments()[1:]), None) or window.settings.value("root")
    if target and Path(target).exists():
        # The view must have its final size before it fits the image.
        QTimer.singleShot(0, lambda: window.open_path(Path(target)))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
