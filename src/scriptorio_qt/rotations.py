"""Rotation of the images. Each directory has one `rotations.json` file. No Qt."""

import json
from pathlib import Path

from .workdir import natural_key

ROTATIONS_FILE = "rotations.json"


def read_rotations(directory: Path) -> dict[str, int]:
    """Image name to degrees clockwise (90, 180 or 270). A missing or bad file gives no rotation."""
    try:
        data = json.loads((directory / ROTATIONS_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {name: degrees for name, degrees in data.items() if degrees in (90, 180, 270)}


def image_rotation(image: Path) -> int:
    return read_rotations(image.parent).get(image.name, 0)


def set_image_rotation(image: Path, degrees: int) -> None:
    """Write the rotation of one image. A directory without rotations has no file."""
    data = read_rotations(image.parent)
    degrees %= 360
    if degrees:
        data[image.name] = degrees
    else:
        data.pop(image.name, None)
    path = image.parent / ROTATIONS_FILE
    if not data:
        path.unlink(missing_ok=True)
        return
    ordered = {name: data[name] for name in sorted(data, key=natural_key)}
    temporary = path.with_name(ROTATIONS_FILE + ".tmp")
    temporary.write_text(json.dumps(ordered, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)  # the old file stays complete if the write fails
