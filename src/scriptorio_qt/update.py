"""Find and get a newer release of the application. No Qt.

The releases are on GitHub. Only two install types can update themselves:
the Windows installer and the AppImage. The others get instructions.
"""

import hashlib
import json
import os
import ssl
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

REPOSITORY = "kk1000kk/scriptorio-qt"
API_URL = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
DOWNLOAD_PREFIX = f"https://github.com/{REPOSITORY}/releases/download/"
TIMEOUT = 20  # seconds, for each network operation
CHUNK = 256 * 1024

WINDOWS, APPIMAGE, DEB, TAR, PYTHON = "windows", "appimage", "deb", "tar", "python"
SELF_UPDATE = {WINDOWS: "-setup.exe", APPIMAGE: ".AppImage"}  # install type to file name ending


class UpdateError(Exception):
    pass


@dataclass(frozen=True)
class Asset:
    name: str
    url: str
    size: int
    sha256: str  # empty if GitHub gives no digest


@dataclass(frozen=True)
class Release:
    version: str  # without the "v"
    notes: str
    page: str
    assets: list[Asset] = field(default_factory=list)

    def asset_for(self, kind: str) -> Asset | None:
        """The file that updates this install type, or None. A file with no digest is refused."""
        ending = SELF_UPDATE.get(kind)
        for asset in self.assets:
            if ending and asset.name.endswith(ending) and asset.sha256 and asset.url.startswith(DOWNLOAD_PREFIX):
                return asset
        return None


def parse_version(text: str) -> tuple[int, ...]:
    """"v0.4.0" gives (0, 4, 0). Text that is not a number counts as 0."""
    parts = text.strip().lstrip("vV").split(".")
    return tuple(int(part) if part.isdigit() else 0 for part in parts)


def is_newer(latest: str, current: str) -> bool:
    return parse_version(latest) > parse_version(current)


def install_type() -> str:
    """How this copy of the application was installed."""
    if not getattr(sys, "frozen", False):
        return PYTHON  # uv tool install, or the source
    if sys.platform == "win32":
        return WINDOWS
    executable = os.path.realpath(sys.executable)
    appdir, appimage = os.environ.get("APPDIR"), os.environ.get("APPIMAGE")
    if appdir and appimage and executable.startswith(os.path.realpath(appdir) + os.sep) and os.path.isfile(appimage):
        return APPIMAGE
    if executable.startswith("/opt/scriptorio-qt/"):
        return DEB
    return TAR


def _open(url: str):
    """Open an HTTPS address. Use the certificates of the system, then those of certifi."""
    if not url.startswith("https://"):
        raise UpdateError(f"Not an HTTPS address: {url}")
    request = urllib.request.Request(
        url, headers={"User-Agent": "scriptorio-qt", "Accept": "application/vnd.github+json"}
    )
    try:
        return urllib.request.urlopen(request, timeout=TIMEOUT)
    except urllib.error.URLError as error:
        if not isinstance(error.reason, ssl.SSLCertVerificationError):
            raise
    # A packaged Python does not always find the certificates of the system.
    import certifi

    context = ssl.create_default_context(cafile=certifi.where())
    return urllib.request.urlopen(request, timeout=TIMEOUT, context=context)


def parse_release(data: dict) -> Release:
    assets = []
    for item in data.get("assets", []):
        digest = str(item.get("digest") or "")
        assets.append(
            Asset(
                name=str(item.get("name", "")),
                url=str(item.get("browser_download_url", "")),
                size=int(item.get("size") or 0),
                sha256=digest[7:].lower() if digest.startswith("sha256:") else "",
            )
        )
    return Release(
        version=str(data["tag_name"]).lstrip("vV"),
        notes=str(data.get("body") or ""),
        page=str(data.get("html_url") or f"https://github.com/{REPOSITORY}/releases"),
        assets=assets,
    )


def fetch_latest(open_url=_open) -> Release:
    """Ask GitHub for the latest release."""
    try:
        with open_url(API_URL) as response:
            return parse_release(json.load(response))
    except UpdateError:
        raise
    except Exception as error:  # network, JSON and missing fields
        raise UpdateError(str(error)) from error


def download(asset: Asset, directory: Path, progress=None, cancelled=lambda: False, open_url=_open) -> Path | None:
    """Get the file and compare its SHA-256 value with the value from GitHub.

    The result is the path of the file, or None if `cancelled()` returned True.
    A file with a wrong SHA-256 value is deleted, and UpdateError is raised.
    """
    if not asset.sha256:
        raise UpdateError("GitHub gives no SHA-256 value for this file.")
    target = directory / (asset.name + ".part")
    digest = hashlib.sha256()
    done = 0
    try:
        with open_url(asset.url) as response, open(target, "wb") as file:
            while True:
                if cancelled():
                    break
                chunk = response.read(CHUNK)
                if not chunk:
                    break
                file.write(chunk)
                digest.update(chunk)
                done += len(chunk)
                if progress is not None:
                    progress(done, asset.size)
        if cancelled():
            target.unlink(missing_ok=True)
            return None
        if digest.hexdigest() != asset.sha256:
            raise UpdateError("The downloaded file has a wrong SHA-256 value. It is damaged or changed.")
    except UpdateError:
        target.unlink(missing_ok=True)
        raise
    except Exception as error:
        target.unlink(missing_ok=True)
        raise UpdateError(str(error)) from error
    final = directory / asset.name
    target.replace(final)
    return final


def download_directory(kind: str) -> Path:
    """Where the new file goes. The AppImage must be on the same disk as the file that it replaces."""
    if kind == APPIMAGE:
        return Path(os.environ["APPIMAGE"]).resolve().parent
    return Path(tempfile.mkdtemp(prefix="scriptorio-qt-update-"))


def can_self_update(kind: str) -> bool:
    if kind == WINDOWS:
        return True
    if kind == APPIMAGE:
        appimage = Path(os.environ["APPIMAGE"]).resolve()
        return os.access(appimage.parent, os.W_OK) and os.access(appimage, os.W_OK)
    return False


def _clean_environment() -> dict[str, str]:
    """The environment for a new, independent copy of the application."""
    environment = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith("_PYI") and name not in ("APPIMAGE", "APPDIR", "OWD", "ARGV0")
    }
    # PyInstaller changes LD_LIBRARY_PATH and keeps the original value.
    original = environment.pop("LD_LIBRARY_PATH_ORIG", None)
    environment.pop("LD_LIBRARY_PATH", None)
    if original:
        environment["LD_LIBRARY_PATH"] = original
    environment["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return environment


def replace_appimage(new_file: Path, appimage: Path) -> None:
    """Put the new file in the place of the AppImage. The path of the AppImage stays the same."""
    os.chmod(new_file, os.stat(appimage).st_mode | 0o111)
    os.replace(new_file, appimage)


def apply_update(kind: str, new_file: Path) -> None:
    """Start the new version. The caller must close the application immediately after this."""
    if kind == WINDOWS:
        os.startfile(new_file)  # the installer replaces the old version
    elif kind == APPIMAGE:
        appimage = Path(os.environ["APPIMAGE"]).resolve()
        replace_appimage(new_file, appimage)
        subprocess.Popen([str(appimage)], env=_clean_environment(), start_new_session=True)
    else:
        raise UpdateError(f"The install type {kind} cannot update itself.")


def manual_command(kind: str, release: Release) -> str:
    """The command that updates an install type that cannot update itself."""
    if kind == PYTHON:
        return f"uv tool install --force git+https://github.com/{REPOSITORY}@v{release.version}"
    if kind == DEB:
        return f"sudo apt install ./scriptorio-qt_{release.version}_amd64.deb"
    return ""
