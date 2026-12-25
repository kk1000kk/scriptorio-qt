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
    images = [p for p in directory.iterdir() if p.suffix.lower() in IMAGE_EXTENSIONS and p.is_file()]
    return sorted(images, key=lambda p: natural_key(p.name))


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


def fold(text: str) -> str:
    """Lower case without accents. The result has the same length as the text."""
    return "".join(unicodedata.normalize("NFD", char)[0].lower() for char in text)


def search_transcripts(root: Path, query: str) -> list[Match]:
    """Each transcript line below the root that contains the query. Case and accents do not matter."""
    query = fold(query.strip())
    if not query:
        return []
    matches = []
    for directory, subdirectories, _ in os.walk(root):
        subdirectories.sort(key=natural_key)
        for image in list_images(Path(directory)):
            transcript = transcript_path(image)
            try:
                lines = transcript.read_text(encoding="utf-8").split("\n")
            except (OSError, UnicodeDecodeError):
                continue
            for number, line in enumerate(lines):
                column = fold(line).find(query)
                if column >= 0:
                    matches.append(Match(image, number, column, len(query), line))
    return matches
