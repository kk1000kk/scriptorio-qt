"""Images of a working directory and their transcript paths. No Qt."""

import os
import re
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


class TranscriptIndex:
    """Search of the transcripts below a root directory.

    The index keeps the folded text of each transcript in memory. A later search reads
    a file again only if its size or its change time is different. This is important
    with many files on a slow disk.
    """

    MAX_CACHE_CHARS = 300_000_000  # above this limit, the index reads the files each time

    def __init__(self):
        self._cache: dict[str, tuple[tuple[int, int], str]] = {}
        self._chars = 0

    def _folded(self, entry: os.DirEntry) -> tuple[str, str | None] | None:
        """The folded text of a transcript, and its text if this call read the file."""
        try:
            status = entry.stat()  # from the directory list on Windows: no disk request
            stamp = (status.st_mtime_ns, status.st_size)
            cached = self._cache.get(entry.path)
            if cached is not None and cached[0] == stamp:
                return cached[1], None
            with open(entry.path, encoding="utf-8") as file:
                text = file.read()
        except (OSError, UnicodeDecodeError):
            return None
        folded = fold(text)
        if cached is not None:
            self._chars -= len(cached[1])
            del self._cache[entry.path]
        if self._chars + len(folded) <= self.MAX_CACHE_CHARS:
            self._cache[entry.path] = (stamp, folded)
            self._chars += len(folded)
        return folded, text

    def _transcripts(self, root: Path, cancelled):
        """Each (directory, image name, transcript entry) below the root, directory by directory."""
        pending = [str(root)]
        while pending and not cancelled():
            directory = pending.pop()
            try:
                with os.scandir(directory) as entries:
                    entries = list(entries)
            except OSError:
                continue
            by_name = {entry.name.casefold(): entry for entry in entries}
            subdirectories = [entry.path for entry in entries if entry.is_dir(follow_symlinks=False)]
            pending.extend(sorted(subdirectories, key=natural_key, reverse=True))
            names = [entry.name for entry in entries if os.path.splitext(entry.name)[1].lower() in IMAGE_EXTENSIONS]
            for name in sorted(names, key=natural_key):
                transcript = by_name.get((os.path.splitext(name)[0] + ".md").casefold())
                if transcript is not None:
                    yield directory, name, transcript

    def search(self, root: Path, query: str, cancelled=_never, progress=None) -> list[Match] | None:
        """Each transcript line below the root that contains the query. Case and accents do not matter.

        `progress(count)` reports the number of transcripts examined. The result is None
        if `cancelled()` returned True.
        """
        query = fold(query.strip())
        if not query:
            return []
        matches = []
        for count, (directory, name, entry) in enumerate(self._transcripts(root, cancelled), 1):
            if progress is not None:
                progress(count)
            found = self._folded(entry)
            if found is None or query not in found[0]:
                continue
            folded, text = found
            if text is None:  # the folded text came from the cache: read the file for the result text
                try:
                    with open(entry.path, encoding="utf-8") as file:
                        text = file.read()
                except (OSError, UnicodeDecodeError):
                    continue
            image = Path(directory, name)
            lines = text.split("\n")
            for number, line in enumerate(folded.split("\n")):
                column = line.find(query)
                if column >= 0 and number < len(lines):
                    matches.append(Match(image, number, column, len(query), lines[number]))
        return None if cancelled() else matches


def search_transcripts(root: Path, query: str) -> list[Match]:
    """Each transcript line below the root that contains the query. Case and accents do not matter."""
    return TranscriptIndex().search(root, query)
