import hashlib
import io
import json
import os

import pytest

from scriptorio_qt import update

DATA = b"new version" * 1000
SHA = hashlib.sha256(DATA).hexdigest()
PREFIX = update.DOWNLOAD_PREFIX + "v9.9.9/"
RELEASE_JSON = {
    "tag_name": "v9.9.9",
    "body": "notes",
    "html_url": "https://github.com/kk1000kk/scriptorio-qt/releases/tag/v9.9.9",
    "assets": [
        {"name": "scriptorio-qt-9.9.9-setup.exe", "size": len(DATA), "digest": "sha256:" + SHA,
         "browser_download_url": PREFIX + "scriptorio-qt-9.9.9-setup.exe"},
        {"name": "scriptorio-qt-9.9.9-x86_64.AppImage", "size": len(DATA), "digest": None,
         "browser_download_url": PREFIX + "scriptorio-qt-9.9.9-x86_64.AppImage"},
        {"name": "scriptorio-qt_9.9.9_amd64.deb", "size": 1, "digest": "sha256:" + SHA,
         "browser_download_url": PREFIX + "scriptorio-qt_9.9.9_amd64.deb"},
    ],
}


def fake_open(data: bytes):
    return lambda url: io.BytesIO(data)


def test_versions():
    assert update.parse_version("v0.4.0") == (0, 4, 0)
    assert update.is_newer("0.10.0", "0.9.9")
    assert update.is_newer("v1.0", "0.9.9")
    assert not update.is_newer("0.4.0", "0.4.0")
    assert not update.is_newer("0.3.9", "0.4.0")
    assert not update.is_newer("garbage", "0.4.0")


def test_fetch_latest_and_asset_choice():
    release = update.fetch_latest(fake_open(json.dumps(RELEASE_JSON).encode()))
    assert (release.version, release.notes) == ("9.9.9", "notes")
    assert release.asset_for(update.WINDOWS).name == "scriptorio-qt-9.9.9-setup.exe"
    assert release.asset_for(update.APPIMAGE) is None  # no digest: refused
    assert release.asset_for(update.DEB) is None  # cannot update itself
    assert "v9.9.9" in update.manual_command(update.PYTHON, release)
    with pytest.raises(update.UpdateError):
        update.fetch_latest(fake_open(b"not json"))


def test_download_checks_the_sha256(tmp_path):
    asset = update.Asset("file.bin", PREFIX + "file.bin", len(DATA), SHA)
    reports = []
    path = update.download(asset, tmp_path, lambda done, total: reports.append((done, total)), open_url=fake_open(DATA))
    assert path.read_bytes() == DATA and reports[-1] == (len(DATA), len(DATA))

    bad = update.Asset("bad.bin", PREFIX + "bad.bin", len(DATA), "0" * 64)
    with pytest.raises(update.UpdateError):
        update.download(bad, tmp_path, open_url=fake_open(DATA))
    assert update.download(asset, tmp_path, cancelled=lambda: True, open_url=fake_open(DATA)) is None
    assert sorted(p.name for p in tmp_path.iterdir()) == ["file.bin"]  # no partial file stays
    with pytest.raises(update.UpdateError):
        update._open("http://example.com/x")  # HTTPS only


@pytest.mark.skipif(os.name == "nt", reason="AppImage is for Linux")
def test_replace_appimage_keeps_the_path_and_the_mode(tmp_path):
    old = tmp_path / "app.AppImage"
    old.write_bytes(b"old")
    old.chmod(0o755)
    new = tmp_path / "download.AppImage"
    new.write_bytes(b"new")
    new.chmod(0o600)
    update.replace_appimage(new, old)
    assert old.read_bytes() == b"new" and os.access(old, os.X_OK) and not new.exists()


def test_install_type(monkeypatch, tmp_path):
    assert update.install_type() == update.PYTHON  # the tests run from the source
    monkeypatch.setattr(update.sys, "frozen", True, raising=False)
    if os.name != "nt":
        appdir = tmp_path / "AppDir"
        (appdir / "usr").mkdir(parents=True)
        appimage = tmp_path / "x.AppImage"
        appimage.touch()
        monkeypatch.setattr(update.sys, "executable", str(appdir / "usr" / "scriptorio-qt"))
        monkeypatch.delenv("APPIMAGE", raising=False)
        assert update.install_type() == update.TAR
        monkeypatch.setenv("APPDIR", str(appdir))
        monkeypatch.setenv("APPIMAGE", str(appimage))
        assert update.install_type() == update.APPIMAGE and update.can_self_update(update.APPIMAGE)
        monkeypatch.setattr(update.sys, "executable", "/opt/scriptorio-qt/scriptorio-qt")
        assert update.install_type() == update.DEB and not update.can_self_update(update.DEB)
