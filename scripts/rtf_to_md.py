"""Convert each RTF transcript below a directory to a Markdown transcript.

Usage: uv run python scripts/rtf_to_md.py DIRECTORY

Only the text stays. The RTF file stays. An existing .md file stays as it is.
The application does the same with File > Convert RTF Transcripts.
"""

import sys
from pathlib import Path

from scriptorio_qt.convert import convert_rtf_transcripts

result = convert_rtf_transcripts(Path(sys.argv[1]))
print(f"{result.converted} transcripts made, {result.empty} empty RTF files, {len(result.failed)} failures")
for path in result.failed:
    print(f"  failed: {path}")
