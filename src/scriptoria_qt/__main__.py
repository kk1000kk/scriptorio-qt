"""Entry point: scriptoria-qt [IMAGE | DIRECTORY]"""

import sys
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from .main_window import APP_NAME, MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    window = MainWindow()
    window.show()
    arguments = app.arguments()[1:]
    if arguments:
        # The view must have its final size before it fits the image.
        QTimer.singleShot(0, lambda: window.open_path(Path(arguments[0])))
    elif (root := window.settings.value("root")) and Path(root).is_dir():
        window.set_root(Path(root))  # the explorer of the last session
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
