"""The Tag catalog: the tags of all the images below the root directory. No Qt.

A background scan fills the catalog one time for each root directory. Each tag
edit writes through it: first the sidecar file, then the memory. An edit that
lands during a scan also goes into a journal, and the publish step replays the
journal over the scan result. This is the shape of `TranscriptIndex`.
"""

import threading
from pathlib import Path

from . import tags as tags_files
from .workdir import fold


def _never() -> bool:
    return False


class TagCatalog:
    def __init__(self, root: Path):
        self.root = Path(root)
        self._tagged: dict[Path, list[str]] = {}
        self._lock = threading.Lock()
        self._refreshing = False
        self._edits: dict[Path, list[str]] = {}  # changes made while a scan runs

    def refresh(self, cancelled=_never) -> None:
        """Read the directory tree one time. Run this in a worker thread.

        `cancelled()` stops the scan when it returns True.
        """
        with self._lock:
            self._refreshing = True
            self._edits = {}
        try:
            scanned = tags_files.all_tags(self.root, cancelled)
            with self._lock:
                for image, tags in self._edits.items():
                    if tags:
                        scanned[image] = tags
                    else:
                        scanned.pop(image, None)
                self._tagged = scanned
        finally:
            with self._lock:
                self._refreshing = False
                self._edits = {}

    def _apply(self, image: Path, tags: list[str]) -> None:
        """Put the tags of one image into the memory. The caller holds the lock."""
        if tags:
            self._tagged[image] = tags
        else:
            self._tagged.pop(image, None)
        if self._refreshing:
            self._edits[image] = tags

    def image_tags(self, image: Path) -> list[str]:
        """The tags of one image, from its sidecar file. The memory follows the file."""
        tags = tags_files.image_tags(image)
        with self._lock:
            self._apply(image, tags)
        return tags

    def set_image_tags(self, image: Path, tags: list[str]) -> None:
        """Write the tags of one image, file first. An OSError comes from the file write.

        Also after a failed write, the memory agrees with the disk.
        """
        try:
            tags_files.set_image_tags(image, tags)
        finally:
            written = tags_files.image_tags(image)
            with self._lock:
                self._apply(image, written)

    def available(self) -> list[str]:
        """The tags in use below the root directory, in alphabetical order."""
        with self._lock:
            return tags_files.available_tags(self._tagged)

    def images_with(self, tags: list[str]) -> dict[Path, list[str]]:
        """Each tagged image that has all the given tags. Case and accents do not matter."""
        wanted = {fold(tag) for tag in tags}
        with self._lock:
            return {
                image: list(image_tags)
                for image, image_tags in self._tagged.items()
                if wanted <= {fold(tag) for tag in image_tags}
            }
