#!/usr/bin/env bash
# Makes the Linux packages in dist/:
#   scriptorio-qt-<version>-linux-x86_64.tar.gz
#   scriptorio-qt-<version>-x86_64.AppImage
#   scriptorio-qt_<version>_amd64.deb
# Run it from the repository root: packaging/linux/build.sh
# It needs uv, dpkg-deb and a network connection (for PyInstaller and appimagetool).
set -euo pipefail

NAME=scriptorio-qt
VERSION=$(uv version --short)
HERE=packaging/linux
ICON=src/scriptorio_qt/icon.png
APP=dist/$NAME            # the directory that PyInstaller makes
WORK=build/linux

rm -rf "$APP" "$WORK"
mkdir -p "$WORK" dist

echo "== PyInstaller"
# --no-editable puts the package in the environment, where PyInstaller finds its data files.
uv sync --locked --no-editable
uv run --no-sync --with pyinstaller pyinstaller \
    --noconfirm --clean --windowed \
    --name "$NAME" \
    --collect-data scriptorio_qt \
    --copy-metadata "$NAME" \
    --workpath "$WORK/pyinstaller" --specpath "$WORK" \
    packaging/windows/launcher.py

echo "== tar.gz"
TAR_ROOT=$WORK/tar/$NAME-$VERSION
mkdir -p "$WORK/tar"
cp -a "$APP" "$TAR_ROOT"
cp LICENSE "$HERE/$NAME.desktop" "$TAR_ROOT/"
cp "$ICON" "$TAR_ROOT/$NAME.png"
tar -C "$WORK/tar" --owner=0 --group=0 -czf "dist/$NAME-$VERSION-linux-x86_64.tar.gz" "$NAME-$VERSION"

echo "== AppImage"
APPDIR=$WORK/AppDir
mkdir -p "$APPDIR/usr/lib"
cp -a "$APP" "$APPDIR/usr/lib/$NAME"
cp "$HERE/$NAME.desktop" "$APPDIR/"
cp "$ICON" "$APPDIR/$NAME.png"
cat > "$APPDIR/AppRun" <<'APPRUN'
#!/bin/sh
exec "$(dirname "$(readlink -f "$0")")/usr/lib/scriptorio-qt/scriptorio-qt" "$@"
APPRUN
chmod +x "$APPDIR/AppRun"
TOOL=$WORK/appimagetool
curl -fsSL -o "$TOOL" https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
chmod +x "$TOOL"
# --appimage-extract-and-run: the tool is an AppImage. This runs it without FUSE.
ARCH=x86_64 "$TOOL" --appimage-extract-and-run --no-appstream "$APPDIR" "dist/$NAME-$VERSION-x86_64.AppImage"

echo "== deb"
DEB=$WORK/deb
mkdir -p "$DEB/DEBIAN" "$DEB/opt" "$DEB/usr/bin" "$DEB/usr/share/applications" \
    "$DEB/usr/share/icons/hicolor/256x256/apps" "$DEB/usr/share/doc/$NAME"
cp -a "$APP" "$DEB/opt/$NAME"
ln -s "/opt/$NAME/$NAME" "$DEB/usr/bin/$NAME"
cp "$HERE/$NAME.desktop" "$DEB/usr/share/applications/"
cp "$ICON" "$DEB/usr/share/icons/hicolor/256x256/apps/$NAME.png"
cp LICENSE "$DEB/usr/share/doc/$NAME/copyright"
cat > "$DEB/DEBIAN/control" <<CONTROL
Package: $NAME
Version: $VERSION
Section: graphics
Priority: optional
Architecture: amd64
Installed-Size: $(du -sk "$DEB/opt" | cut -f1)
Depends: libc6 (>= 2.34), libegl1, libgl1, libfontconfig1, libdbus-1-3, libxkbcommon-x11-0, libxcb-cursor0
Maintainer: Came Yon <tight.pear9891@fastmail.com>
Homepage: https://github.com/kk1000kk/scriptorio-qt
Description: Transcribe scanned documents
 An image viewer beside a Markdown editor. The transcript of an image
 is a Markdown file with the same name in the same directory.
CONTROL
chmod -R u=rwX,go=rX "$DEB"
dpkg-deb --build --root-owner-group "$DEB" "dist/${NAME}_${VERSION}_amd64.deb"

# Put the editable installation back for development.
if [ -z "${CI:-}" ]; then uv sync --quiet; fi

echo "== done"
ls -lh dist/*.tar.gz dist/*.AppImage dist/*.deb
