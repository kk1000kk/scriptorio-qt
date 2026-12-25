"""Entry point: scriptorio-qt [IMAGE | DIRECTORY]"""

import sys
from pathlib import Path

from PySide6.QtCore import QSettings, QTimer
from PySide6.QtWidgets import QApplication

from .i18n import set_language
from .main_window import APP_NAME, MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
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
