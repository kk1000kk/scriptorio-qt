"""Images of a working directory and their transcript paths. No Qt."""

import os
import re
import sqlite3
import threading
import unicodedata
from dataclasses import dataclass
from pathlib import Path

IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".gif", ".webp")


def natural_key(name: str) -> list:
    """Sort key that puts `image2` before `image10`."""
    return [int(part) if part.isdigit() else part.casefold() for part in re.split(r"(\d+)", name)]


def list_images(directory: Path) -> list[Path]:
    """Images of the directory, in natural order."""
    # scandir knows if an entry is a file from the directory list. No disk request for each file.
    with os.scandir(directory) as entries:
        names = [
            entry.name
            for entry in entries
            if os.path.splitext(entry.name)[1].lower() in IMAGE_EXTENSIONS and entry.is_file()
        ]
    return [directory / name for name in sorted(names, key=natural_key)]


def transcript_path(image: Path) -> Path:
    """Same directory, same basename, `.md` extension."""
    return image.with_suffix(".md")


def neighbor(images: list[Path], current: Path, step: int) -> Path | None:
    """The image `step` places from `current`, or None at an end of the list."""
    try:
        index = images.index(current) + step
    except ValueError:
        return None
    return images[index] if 0 <= index < len(images) else None


@dataclass(frozen=True)
class Match:
    image: Path
    line: int  # 0-based line of the transcript
    column: int
    length: int
    text: str  # the full line


class _FoldTable(dict):
    """Character code to folded character, filled when a character is first seen."""

    def __missing__(self, code: int) -> str:
        folded = unicodedata.normalize("NFD", chr(code))[0].lower()
        self[code] = folded if len(folded) == 1 else chr(code)
        return self[code]


_FOLD_TABLE = _FoldTable()


def fold(text: str) -> str:
    """Lower case without accents. The result has the same length as the text."""
    return text.lower() if text.isascii() else text.translate(_FOLD_TABLE)


def _never() -> bool:
    return False


class _Entry:
    """One transcript in the index."""

    __slots__ = ("path", "directory", "name", "stamp", "text", "folded", "key")

    def __init__(self, path: str, directory: str, name: str, stamp: tuple[int, int], text: str | None, root: str):
        self.path = path  # the transcript file
        self.directory = directory
        self.name = name  # the image file
        self.stamp = stamp  # change time and size of the transcript file
        self.text = text  # None if the memory limit does not let the index keep it
        self.folded = None if text is None else fold(text)
        relative = os.path.relpath(directory, root)
        parts = [] if relative == "." else relative.split(os.sep)
        # The images of a directory come before the images of its subdirectories.
        self.key = ([natural_key(part) for part in parts], natural_key(name))


class TranscriptIndex:
    """The text of all the transcripts below a root directory, in memory.

    A search reads no file. `refresh` reads the directory tree one time and reads only
    the transcripts that are new or changed. With a database file, the text stays on
    the disk between sessions, so the next start reads only the directory lists.
    """

    MAX_CHARS = 300_000_000  # above this limit, the index keeps no text and a search reads the file
    SCHEMA = 1
    PUBLISH_EVERY = 5000  # during a refresh, a search sees the new transcripts in steps of this size

    def __init__(self, root: Path, database: Path | None = None):
        self.root = Path(root)
        self.database = database
        self._entries: dict[str, _Entry] = {}
        self._ordered: tuple[dict, list[_Entry]] | None = None
        self._lock = threading.Lock()
        self._refreshing = False
        self._edits: dict[str, _Entry | None] = {}  # changes by update_file during a refresh

    def __len__(self) -> int:
        return len(self._entries)

    # ----- database ------------------------------------------------------------

    def _connect(self) -> sqlite3.Connection:
        self.database.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(str(self.database), timeout=30)
        if connection.execute("PRAGMA user_version").fetchone()[0] != self.SCHEMA:
            connection.execute("DROP TABLE IF EXISTS transcripts")
            connection.execute(
                "CREATE TABLE transcripts (path TEXT PRIMARY KEY, directory TEXT, name TEXT,"
                " mtime INTEGER, size INTEGER, text TEXT)"
            )
            connection.execute(f"PRAGMA user_version = {self.SCHEMA}")
            connection.commit()
        return connection

    def _write(self, changed: list[_Entry], removed: list[str] = ()) -> None:
        """Save changes to the database. A database error only costs speed at the next start."""
        if self.database is None or not (changed or removed):
            return
        try:
            connection = self._connect()
            with connection:
                connection.executemany(
                    "INSERT OR REPLACE INTO transcripts VALUES (?, ?, ?, ?, ?, ?)",
                    [(e.path, e.directory, e.name, e.stamp[0], e.stamp[1], e.text) for e in changed],
                )
                connection.executemany("DELETE FROM transcripts WHERE path = ?", [(path,) for path in removed])
            connection.close()
        except (sqlite3.Error, OSError):
            pass

    def load(self) -> None:
        """Read the index of the last session from the database."""
        if self.database is None or not self.database.exists():
            return
        entries = {}
        try:
            connection = self._connect()
            root = str(self.root)
            for path, directory, name, mtime, size, text in connection.execute("SELECT * FROM transcripts"):
                entries[path] = _Entry(path, directory, name, (mtime, size), text, root)
            connection.close()
        except (sqlite3.Error, OSError, ValueError):
            try:
                self.database.unlink()  # a damaged file: make it again
            except OSError:
                pass
            return
        self._publish(entries)

    # ----- refresh -------------------------------------------------------------

    def _publish(self, entries: dict[str, _Entry]) -> None:
        with self._lock:
            for path, entry in self._edits.items():
                if entry is None:
                    entries.pop(path, None)
                else:
                    entries[path] = entry
            self._entries = entries

    def _walk(self, cancelled):
        """Each (directory, image name, transcript entry) below the root."""
        pending = [str(self.root)]
        while pending and not cancelled():
            directory = pending.pop()
            try:
                with os.scandir(directory) as entries:
                    entries = list(entries)
            except OSError:
                continue
            by_name = {entry.name.casefold(): entry for entry in entries}
            pending.extend(entry.path for entry in entries if entry.is_dir(follow_symlinks=False))
            for entry in entries:
                stem, extension = os.path.splitext(entry.name)
                if extension.lower() in IMAGE_EXTENSIONS:
                    transcript = by_name.get((stem + ".md").casefold())
                    if transcript is not None:
                        yield directory, entry.name, transcript

    def _read(self, path: str, directory: str, name: str, stamp: tuple[int, int], chars: int) -> _Entry | None:
        try:
            with open(path, encoding="utf-8") as file:
                text = file.read()
        except (OSError, UnicodeDecodeError):
            return None
        if chars + len(text) > self.MAX_CHARS:
            text = None
        return _Entry(path, directory, name, stamp, text, str(self.root))

    def refresh(self, cancelled=_never, progress=None) -> bool:
        """Make the index agree with the disk. Return False if `cancelled()` stopped it.

        This reads each directory list one time. It reads a transcript only if the file
        is new, or if its size or change time is different. `progress(count)` reports
        the number of transcripts examined.
        """
        with self._lock:
            self._refreshing = True
            self._edits = {}
        old = self._entries
        new: dict[str, _Entry] = {}
        changed: list[_Entry] = []
        chars = 0
        try:
            for count, (directory, name, transcript) in enumerate(self._walk(cancelled), 1):
                try:
                    status = transcript.stat()  # from the directory list on Windows: no disk request
                except OSError:
                    continue
                stamp = (status.st_mtime_ns, status.st_size)
                entry = old.get(transcript.path)
                if entry is None or entry.stamp != stamp:
                    entry = self._read(transcript.path, directory, name, stamp, chars)
                    if entry is None:
                        continue
                    changed.append(entry)
                new[transcript.path] = entry
                chars += len(entry.text or "")
                if progress is not None:
                    progress(count)
                if len(changed) >= 1000:
                    self._write(changed)
                    changed = []
                if count % self.PUBLISH_EVERY == 0:
                    self._publish({**old, **new})
            if cancelled():
                self._write(changed)
                self._publish({**old, **new})
                return False
            self._write(changed, [path for path in old if path not in new])
            self._publish(new)
            return True
        finally:
            with self._lock:
                self._refreshing = False
                self._edits = {}

    def update_file(self, image: Path) -> None:
        """Read the transcript of one image again, after the application wrote it."""
        path = str(transcript_path(image))
        try:
            status = os.stat(path)
            entry = self._read(path, str(image.parent), image.name, (status.st_mtime_ns, status.st_size), 0)
        except OSError:
            entry = None
        with self._lock:
            entries = dict(self._entries)
            if entry is None:
                entries.pop(path, None)
            else:
                entries[path] = entry
            self._entries = entries
            if self._refreshing:
                self._edits[path] = entry
        if entry is None:
            self._write([], [path])
        else:
            self._write([entry])

    # ----- search --------------------------------------------------------------

    def _in_order(self) -> list[_Entry]:
        entries = self._entries
        ordered = self._ordered
        if ordered is None or ordered[0] is not entries:
            ordered = (entries, sorted(entries.values(), key=lambda entry: entry.key))
            self._ordered = ordered
        return ordered[1]

    def search(self, query: str, cancelled=_never) -> list[Match] | None:
        """Each transcript line that contains the query. Case and accents do not matter.

        The result is None if `cancelled()` returned True.
        """
        query = fold(query.strip())
        if not query:
            return []
        matches = []
        for number, entry in enumerate(self._in_order()):
            if number % 2000 == 0 and cancelled():
                return None
            text, folded = entry.text, entry.folded
            if folded is None:  # above the memory limit: read the file
                try:
                    with open(entry.path, encoding="utf-8") as file:
                        text = file.read()
                except (OSError, UnicodeDecodeError):
                    continue
                folded = fold(text)
            if query not in folded:
                continue
            image = Path(entry.directory, entry.name)
            lines = text.split("\n")
            for line_number, line in enumerate(folded.split("\n")):
                column = line.find(query)
                if column >= 0:
                    matches.append(Match(image, line_number, column, len(query), lines[line_number]))
        return matches


def search_transcripts(root: Path, query: str) -> list[Match]:
    """Each transcript line below the root that contains the query. Case and accents do not matter."""
    index = TranscriptIndex(root)
    index.refresh()
    return index.search(query)
