"""One JSON sidecar file in each directory, from image name to a value. No Qt."""

import json
from pathlib import Path

from .workdir import natural_key


class Sidecar:
    """A per-directory JSON map, for example `tags.json` or `rotations.json`.

    `clean(raw)` returns the value to keep, or None to drop the entry.
    A write replaces the file in one step. An empty map removes the file.
    """

    def __init__(self, file_name: str, clean):
        self.file_name = file_name
        self._clean = clean

    def path(self, directory: Path) -> Path:
        return directory / self.file_name

    def read(self, directory: Path) -> dict:
        """Image name to value, for one directory. A missing or bad file gives an empty map."""
        try:
            data = json.loads(self.path(directory).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if not isinstance(data, dict):
            return {}
        result = {}
        for name, raw in data.items():
            value = self._clean(raw)
            if value is not None:
                result[name] = value
        return result

    def get(self, image: Path):
        """The value of one image, or None."""
        return self.read(image.parent).get(image.name)

    def set(self, image: Path, value) -> None:
        """Write the value of one image. None removes the entry."""
        data = self.read(image.parent)
        if value is None:
            data.pop(image.name, None)
        else:
            data[image.name] = value
        path = self.path(image.parent)
        if not data:
            path.unlink(missing_ok=True)
            return
        ordered = {name: data[name] for name in sorted(data, key=natural_key)}
        temporary = path.with_name(self.file_name + ".tmp")
        temporary.write_text(json.dumps(ordered, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(path)  # the old file stays complete if the write fails
