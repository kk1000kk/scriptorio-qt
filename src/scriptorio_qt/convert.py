"""Conversion of old RTF transcripts to Markdown transcripts. No Qt."""

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from striprtf.striprtf import rtf_to_text

from .workdir import transcript_path


# ----- fast path ---------------------------------------------------------------
# striprtf examines each character with one regular expression match: about 1 ms for
# a file of 3 kB. That is minutes for 100 000 files. Most transcripts are simple RTF
# files from a RichEdit control (WordPad). `_simple_rtf_to_text` reads these with one
# match for each run of text. It gives the same result as striprtf, or None when the
# file has something that it does not know. Then striprtf reads the file.

_HEADER_GROUPS = re.compile(r"\{\\fonttbl(?:\{[^{}]*\})*\}|\{\\colortbl[^{}]*\}")
_CHARSET = re.compile(r"\\fcharset(\d+)")
_CODEPAGE = re.compile(r"\\ansicpg(\d+)")
_TOKEN = re.compile(
    r"\\([a-z]{1,32})(-?\d{1,10})?[ ]?|\\'([0-9a-f]{2})|\\([^a-z])|([{}])|([\r\n]+)|([^\\{}\r\n]+)",
    re.IGNORECASE,
)
# Control words that give no text and do not change how the text is read.
_SILENT_WORDS = frozenset(
    "rtf ansi ansicpg deff deflang deflangfe viewkind uc pard plain f fs cf highlight lang "
    "b i ul ulnone strike sl slmult sa sb li ri fi ql qr qc qj nowidctlpar".split()
)
_TEXT_WORDS = {"par": "\n", "line": "\n", "tab": "\t"}
_TEXT_CHARS = {"{": "{", "}": "}", "\\": "\\", "~": "\xa0", "-": "\xad", "_": "\u2011"}


def _simple_rtf_to_text(text: str) -> str | None:
    """The text of a simple RTF file, or None if the file is not simple."""
    if not text.startswith("{\\rtf"):
        return None
    codepage = _CODEPAGE.search(text)
    if codepage is None or codepage.group(1) != "1252":
        return None
    if any(charset != "0" for charset in _CHARSET.findall(text)):
        return None
    text = _HEADER_GROUPS.sub("", text)
    out = []
    hexes = ""
    position = 1  # after the "{" that opens the document
    while position < len(text):
        match = _TOKEN.match(text, position)
        if match is None:
            return None
        position = match.end()
        word, _, hex_pair, char, brace, _, run = match.groups()
        if hex_pair:
            hexes += hex_pair
            continue
        if hexes:
            out.append(bytes.fromhex(hexes).decode("cp1252", errors="replace"))
            hexes = ""
        if brace == "}":
            return "".join(out)  # the document is closed. The text after it is ignored.
        if brace:
            return None  # a group that this function does not know
        if run:
            out.append(run)
        elif word:
            if word in _TEXT_WORDS:
                out.append(_TEXT_WORDS[word])
            elif word not in _SILENT_WORDS:
                return None
        elif char:
            if char not in _TEXT_CHARS:
                return None
            out.append(_TEXT_CHARS[char])
    return None  # no closing brace


def rtf_to_text_fast(data: bytes) -> str:
    """The plain text of an RTF file. Same result as striprtf, faster for simple files."""
    # An RTF file is ASCII. Characters with accents are escapes.
    text = data.decode("cp1252", errors="replace")
    simple = _simple_rtf_to_text(text)
    return simple if simple is not None else rtf_to_text(text, errors="replace")


def rtf_to_markdown(data: bytes) -> str:
    """The text of an RTF file. The formatting is lost. A blank line divides the paragraphs."""
    paragraphs = [paragraph.strip() for paragraph in rtf_to_text_fast(data).split("\n")]
    paragraphs = [paragraph for paragraph in paragraphs if paragraph]
    return "\n\n".join(paragraphs) + "\n" if paragraphs else ""


def _never() -> bool:
    return False


def rtf_without_transcript(root: Path, found=None, cancelled=_never) -> list[Path]:
    """Each RTF file below the root that has no `.md` file beside it.

    The scan reads each directory one time and asks the disk nothing about a single file.
    This is important on a slow disk. `found(count)` reports progress after each directory.
    `cancelled()` stops the scan when it returns True.
    """
    result = []
    for directory, _, files in os.walk(root):
        if cancelled():
            break
        # Compare without case: a FAT or NTFS disk does not see a difference between a.md and A.MD.
        names = {name.casefold() for name in files}
        for name in files:
            stem, extension = os.path.splitext(name)
            if extension.lower() == ".rtf" and (stem + ".md").casefold() not in names:
                result.append(Path(directory, name))
        if found is not None:
            found(len(result))
    return result


@dataclass
class ConversionResult:
    converted: int = 0
    empty: int = 0  # RTF files with no text: no transcript is made
    failed: list[Path] = field(default_factory=list)
    cancelled: bool = False


def convert_files(paths: list[Path], progress=None, cancelled=_never) -> ConversionResult:
    """Make a Markdown transcript for each RTF file of the list. No existing file changes.

    Each file costs one read and one write. `progress(done, total)` reports after each file.
    `cancelled()` stops the work when it returns True. The transcripts already made stay.
    """
    result = ConversionResult()
    for done, rtf in enumerate(paths):
        if cancelled():
            result.cancelled = True
            break
        try:
            text = rtf_to_markdown(rtf.read_bytes())
            if not text:
                result.empty += 1
            else:
                # "x" refuses to write if the file exists now.
                with open(transcript_path(rtf), "x", encoding="utf-8", newline="\n") as file:
                    file.write(text)
                result.converted += 1
        except Exception:  # one bad file must not stop the others
            result.failed.append(rtf)
        if progress is not None:
            progress(done + 1, len(paths))
    return result


def convert_rtf_transcripts(root: Path) -> ConversionResult:
    """Make a Markdown transcript for each RTF file below the root that has none."""
    return convert_files(rtf_without_transcript(root))
