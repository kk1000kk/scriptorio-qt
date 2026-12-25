"""Images of a working directory and their transcript paths. No Qt."""

import re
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
