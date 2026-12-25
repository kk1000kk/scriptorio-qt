"""Help > Check for Updates: the dialogs around update.py."""

from importlib.metadata import version

from PySide6.QtCore import QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QMessageBox

from . import update
from .i18n import tr

APP_NAME = "scriptorio-qt"
MEGABYTE = 1024 * 1024


class TaskWorker(QThread):
    """Runs `task(report, cancelled)` in a thread. `report(done, total)` shows progress."""

    progress = Signal(int, int)

    def __init__(self, task, parent=None):
        super().__init__(parent)
        self._task = task
        self.result = None
        self.error: Exception | None = None

    def run(self) -> None:
        try:
            self.result = self._task(self.progress.emit, self.isInterruptionRequested)
        except Exception as error:  # shown to the user by the caller
            self.error = error


def check_for_updates(window) -> None:
    """Ask GitHub for the latest release, then offer the update."""
    current = version(APP_NAME)
    worker = TaskWorker(lambda report, cancelled: update.fetch_latest(), window)
    release, cancelled = window._run_with_progress(worker, tr("Looking for a new version..."))
    if cancelled:
        return
    if worker.error is not None:
        QMessageBox.warning(window, APP_NAME, tr("Cannot get the latest version.") + f"\n{worker.error}")
        return
    if not update.is_newer(release.version, current):
        QMessageBox.information(
            window, APP_NAME, tr("You have the latest version ({version}).").format(version=current)
        )
        return

    kind = update.install_type()
    asset = release.asset_for(kind) if update.can_self_update(kind) else None
    box = QMessageBox(window)
    box.setWindowTitle(APP_NAME)
    box.setIcon(QMessageBox.Icon.Information)
    box.setText(
        tr("Version {latest} is available. You have version {current}.").format(
            latest=release.version, current=current
        )
    )
    if release.notes:
        box.setDetailedText(release.notes)
    update_button = None
    if asset is not None:
        box.setInformativeText(
            tr("The application downloads {name} ({size} MB), then starts the new version.").format(
                name=asset.name, size=round(asset.size / MEGABYTE)
            )
        )
        update_button = box.addButton(tr("Update now"), QMessageBox.ButtonRole.AcceptRole)
    else:
        command = update.manual_command(kind, release)
        text = tr("This install type cannot update itself. Get the new version from the release page.")
        if command:
            text += "\n\n" + tr("Command:") + "\n" + command
        box.setInformativeText(text)
    page_button = box.addButton(tr("Open the release page"), QMessageBox.ButtonRole.ActionRole)
    box.addButton(QMessageBox.StandardButton.Cancel)
    box.exec()
    if box.clickedButton() is page_button:
        QDesktopServices.openUrl(QUrl(release.page))
    elif update_button is not None and box.clickedButton() is update_button:
        _download_and_apply(window, kind, asset)


def _download_and_apply(window, kind: str, asset: update.Asset) -> None:
    try:
        directory = update.download_directory(kind)
    except OSError as error:
        QMessageBox.warning(window, APP_NAME, tr("The update failed.") + f"\n{error}")
        return

    def task(report, cancelled):
        megabytes = lambda done, total: report(done // MEGABYTE, max(1, total // MEGABYTE))
        return update.download(asset, directory, megabytes, cancelled)

    worker = TaskWorker(task, window)
    new_file, cancelled = window._run_with_progress(worker, tr("Downloading the new version...\n{done} of {total} MB"))
    if worker.error is not None:
        QMessageBox.warning(window, APP_NAME, tr("The update failed.") + f"\n{worker.error}")
        return
    if cancelled or new_file is None:
        return
    if not window.maybe_save():  # the application closes next
        new_file.unlink(missing_ok=True)
        return
    try:
        update.apply_update(kind, new_file)
    except Exception as error:
        QMessageBox.warning(window, APP_NAME, tr("The update failed.") + f"\n{error}")
        return
    window.close()
