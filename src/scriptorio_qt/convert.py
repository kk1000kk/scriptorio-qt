"""Conversion of old RTF transcripts to Markdown transcripts. No Qt."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from striprtf.striprtf import rtf_to_text

from .workdir import natural_key, transcript_path


def rtf_to_markdown(data: bytes) -> str:
    """The text of an RTF file. The formatting is lost. A blank line divides the paragraphs."""
    # An RTF file is ASCII. Characters with accents are escapes that striprtf decodes.
    text = rtf_to_text(data.decode("cp1252", errors="replace"), errors="replace")
    paragraphs = [paragraph.strip() for paragraph in text.split("\n")]
    paragraphs = [paragraph for paragraph in paragraphs if paragraph]
    return "\n\n".join(paragraphs) + "\n" if paragraphs else ""


def rtf_without_transcript(root: Path) -> list[Path]:
    """Each RTF file below the root that has no `.md` file beside it."""
    found = []
    for directory, subdirectories, files in os.walk(root):
        subdirectories.sort(key=natural_key)
        for name in sorted(files, key=natural_key):
            path = Path(directory) / name
            if path.suffix.lower() == ".rtf" and not transcript_path(path).exists():
                found.append(path)
    return found


@dataclass
class ConversionResult:
    converted: int = 0
    empty: int = 0  # RTF files with no text: no transcript is made
    failed: list[Path] = field(default_factory=list)


def convert_rtf_transcripts(root: Path) -> ConversionResult:
    """Make a Markdown transcript for each RTF file that has none. No existing file changes."""
    result = ConversionResult()
    for rtf in rtf_without_transcript(root):
        try:
            text = rtf_to_markdown(rtf.read_bytes())
            if not text:
                result.empty += 1
                continue
            # "x" refuses to write if the file exists now.
            with open(transcript_path(rtf), "x", encoding="utf-8", newline="\n") as file:
                file.write(text)
            result.converted += 1
        except Exception:  # one bad file must not stop the others
            result.failed.append(rtf)
    return result
