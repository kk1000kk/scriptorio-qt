# scriptorio-qt

A desktop tool to transcribe scanned documents.
The window shows an image and a Markdown editor for its transcript.
The transcript of `images/page1.png` is `images/page1.md`.

## Install

Get the files from the [releases page](https://github.com/kk1000kk/scriptorio-qt/releases).
In the commands, replace `0.3.0` with the version that you want.

| System | File | How |
| --- | --- | --- |
| Windows | `scriptorio-qt-0.3.0-setup.exe` | Run the installer. |
| Linux, all distributions | `scriptorio-qt-0.3.0-x86_64.AppImage` | `chmod +x scriptorio-qt-0.3.0-x86_64.AppImage`, then run the file. |
| Debian, Ubuntu, Mint | `scriptorio-qt_0.3.0_amd64.deb` | `sudo apt install ./scriptorio-qt_0.3.0_amd64.deb` |
| Linux, no installation | `scriptorio-qt-0.3.0-linux-x86_64.tar.gz` | Extract the archive, then run `scriptorio-qt` in its directory. |
| All systems, with [uv](https://docs.astral.sh/uv/) | none | `uv tool install git+https://github.com/kk1000kk/scriptorio-qt@v0.3.0` |

The Linux packages need a 64-bit Intel or AMD processor and glibc 2.34 or later: Ubuntu 22.04, Debian 12, Fedora 35, or later.
The Windows installer and the Linux packages contain Python and Qt.

Then give a directory of images to the application:

```
scriptorio-qt images/
```

## Run from the source

```
uv run scriptorio-qt images/page1.png
uv run pytest
```

## Make a release

The workflow `.github/workflows/release.yml` makes all the packages on GitHub.

1. Set `version` in `pyproject.toml`, then run `uv lock`.
2. Commit the two files, then run `git push`.
3. Push a tag with the same version: `git tag v0.3.0 && git push origin v0.3.0`.

To get the packages for a test without a release, run the workflow by hand in the Actions tab.
The packages are artifacts of the run.
To make the Linux packages on a Linux computer, run `packaging/linux/build.sh`.

## Credit

scriptorio-qt is a Python and Qt port of Scriptoria by João Marcelo S. Vaz (GPLv3).
The license is GPLv3. Refer to `LICENSE`.
