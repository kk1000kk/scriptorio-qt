"""Tags of the images. Each directory has one `tags.json` file. No Qt."""

import json
import os
from pathlib import Path

from .workdir import fold, natural_key

TAGS_FILE = "tags.json"


def read_tags(directory: Path) -> dict[str, list[str]]:
    """Image name to tags, for one directory. A missing or bad file gives no tags."""
    try:
        data = json.loads((directory / TAGS_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {
        name: [tag for tag in tags if isinstance(tag, str)]
        for name, tags in data.items()
        if isinstance(tags, list)
    }


def image_tags(image: Path) -> list[str]:
    return read_tags(image.parent).get(image.name, [])


def set_image_tags(image: Path, tags: list[str]) -> None:
    """Write the tags of one image. A directory without tags has no file."""
    data = read_tags(image.parent)
    if tags:
        data[image.name] = list(tags)
    else:
        data.pop(image.name, None)
    path = image.parent / TAGS_FILE
    if not data:
        path.unlink(missing_ok=True)
        return
    ordered = {name: data[name] for name in sorted(data, key=natural_key)}
    temporary = path.with_name(TAGS_FILE + ".tmp")
    temporary.write_text(json.dumps(ordered, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)  # the old file stays complete if the write fails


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
