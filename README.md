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

## Windows installer

The workflow `.github/workflows/windows-installer.yml` makes `scriptorio-qt-<version>-setup.exe` on GitHub.
It uses PyInstaller and the Inno Setup script `packaging/windows/scriptorio-qt.iss`.

- To get an installer for a test, run the workflow by hand in the Actions tab. The installer is an artifact of the run.
- To make a release, set `version` in `pyproject.toml`, run `uv lock`, commit, then push a tag with the same version: `git tag v0.1.0 && git push origin v0.1.0`.
