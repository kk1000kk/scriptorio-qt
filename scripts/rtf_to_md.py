"""Convert each RTF transcript below a directory to a Markdown transcript.

Usage: python scripts/rtf_to_md.py DIRECTORY

Only the text stays. The RTF file stays. An existing .md file stays as it is.
Needs pandoc.
"""

import subprocess
import sys
from pathlib import Path

root = Path(sys.argv[1])
made = skipped = 0
for rtf in sorted(root.rglob("*.rtf")):
    md = rtf.with_suffix(".md")
    if md.exists():
        skipped += 1
        continue
    text = subprocess.run(
        ["pandoc", "-f", "rtf", "-t", "plain", "--wrap=none", str(rtf)],
        check=True, capture_output=True, text=True, encoding="utf-8",
    ).stdout
    md.write_text(text, encoding="utf-8")
    made += 1
print(f"{made} transcripts made, {skipped} skipped because the .md file exists")
