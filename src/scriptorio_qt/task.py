"""Background work for the window.

`TaskWorker` runs one cancellable function in a thread, behind a modal
progress dialog. `LatestTask` is one background slot of the window: a new
run stops the former run, and only the latest result reaches the caller.
"""

import time

from PySide6.QtCore import QObject, QThread, Signal

THROTTLE = 0.1  # seconds between two progress signals: no more than ten each second


class TaskWorker(QThread):
    """Runs `fn(cancelled, progress)` in a thread.

    `progress(done, total=0)` is throttled and comes out of the `progress`
    signal. The return value goes into `result`. An exception goes into
    `error`, and the caller shows it.
    """

    progress = Signal(int, int)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self._fn = fn
        self.result = None
        self.error: Exception | None = None
        self._last = 0.0

    def _report(self, done: int, total: int = 0) -> None:
        now = time.monotonic()
        if now - self._last >= THROTTLE or done == total:
            self._last = now
            self.progress.emit(done, total)

    def run(self) -> None:
        try:
            self.result = self._fn(self.isInterruptionRequested, self._report)
        except Exception as error:  # the caller reads it from `error`
            self.error = error


class LatestTask(QObject):
    """One background slot of the window.

    `run(fn, done, progress)` stops the former run, then starts
    `fn(cancelled, progress)` in a thread. `done(result)` runs in the main
    thread, only when the run is still the latest. A stopped or replaced
    run gives no callback.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._worker: TaskWorker | None = None

    @property
    def running(self) -> bool:
        return self._worker is not None

    def run(self, fn, done, progress=None) -> None:
        self.stop()
        worker = TaskWorker(fn, self)
        if progress is not None:
            worker.progress.connect(progress)
        worker.finished.connect(lambda worker=worker, done=done: self._finish(worker, done))
        self._worker = worker
        worker.start()

    def _finish(self, worker: TaskWorker, done) -> None:
        stale = worker is not self._worker
        error, result = worker.error, worker.result
        worker.deleteLater()
        if stale:
            return
        self._worker = None
        if error is not None:
            raise error  # no slot function raises on purpose: make the fault visible
        done(result)

    def stop(self) -> None:
        """Stop the run. The function completes its current step first."""
        if self._worker is not None:
            self._worker.requestInterruption()
            self._worker.wait()
            self._worker = None

    def wait(self) -> None:
        """Wait for the thread. For the tests. The `done` callback comes with the event loop."""
        if self._worker is not None:
            self._worker.wait()
