# scriptorio-qt

A desktop tool to transcribe scanned documents.
The window shows an image and a Markdown editor for its transcript.
The transcript of `images/page1.png` is `images/page1.md`.

## Install

```
uv tool install .
scriptorio-qt images/
```

## Run from the source

```
uv run scriptorio-qt images/page1.png
uv run pytest
```

## Credit

scriptorio-qt is a Python and Qt port of Scriptoria by João Marcelo S. Vaz (GPLv3).
The license is GPLv3. Refer to `LICENSE`.
