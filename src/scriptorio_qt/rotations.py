"""Rotation of the images. Each directory has one `rotations.json` sidecar file. No Qt."""

from pathlib import Path

from .sidecar import Sidecar

ROTATIONS_FILE = "rotations.json"


def _clean_degrees(raw) -> int | None:
    """Degrees clockwise (90, 180 or 270), or None for another value."""
    return raw if raw in (90, 180, 270) else None


ROTATIONS = Sidecar(ROTATIONS_FILE, _clean_degrees)


def read_rotations(directory: Path) -> dict[str, int]:
    """Image name to degrees clockwise. A missing or bad file gives no rotation."""
    return ROTATIONS.read(directory)


def image_rotation(image: Path) -> int:
    return ROTATIONS.get(image) or 0


def set_image_rotation(image: Path, degrees: int) -> None:
    """Write the rotation of one image. A directory without rotations has no file."""
    ROTATIONS.set(image, degrees % 360 or None)
