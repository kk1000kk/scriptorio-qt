"""Tags of the images. Each directory has one `tags.json` sidecar file. No Qt."""

import os
from pathlib import Path

from .sidecar import Sidecar
from .workdir import fold, natural_key

TAGS_FILE = "tags.json"


def _clean_tags(raw) -> list[str] | None:
    """The string tags of a list, or None for a value that is not a list."""
    if not isinstance(raw, list):
        return None
    return [tag for tag in raw if isinstance(tag, str)]


TAGS = Sidecar(TAGS_FILE, _clean_tags)


def read_tags(directory: Path) -> dict[str, list[str]]:
    """Image name to tags, for one directory. A missing or bad file gives no tags."""
    return TAGS.read(directory)


def image_tags(image: Path) -> list[str]:
    return TAGS.get(image) or []


def set_image_tags(image: Path, tags: list[str]) -> None:
    """Write the tags of one image. A directory without tags has no file."""
    TAGS.set(image, list(tags) or None)


def all_tags(root: Path, cancelled=lambda: False) -> dict[Path, list[str]]:
    """Each image below the root that has tags. Entries for missing images are ignored.

    This reads the full directory tree. `cancelled()` stops it when it returns True.
    """
    result = {}
    for directory, subdirectories, files in os.walk(root):
        if cancelled():
            break
        subdirectories.sort(key=natural_key)
        if TAGS_FILE not in files:
            continue
        for name, tags in read_tags(Path(directory)).items():
            if tags and name in files:
                result[Path(directory) / name] = tags
    return result


def available_tags(tagged: dict[Path, list[str]]) -> list[str]:
    """The tags in use, in alphabetical order."""
    return sorted({tag for tags in tagged.values() for tag in tags}, key=fold)


def canonical_tag(text: str, available: list[str]) -> str:
    """Clean the text. Use the spelling of an available tag if only case or accents differ."""
    tag = " ".join(text.split())
    return next((known for known in available if fold(known) == fold(tag)), tag)
