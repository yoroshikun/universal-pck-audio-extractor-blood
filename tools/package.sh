#!/bin/sh
# Pack the built programs for a release, each on its own:
#   dist/pck_extractor-VERSION-SYSTEM.tar.gz        (.zip on Windows)
#   dist/pck_extractor_gui-VERSION-SYSTEM.tar.gz    (.zip on Windows and macOS)
#   tools/package.sh
set -eu
cd "$(dirname "$0")/.."
version_in() { sed -n 's/^ *version: "\(.*\)"$/\1/p' "$1"; }
version=$(version_in package.blood)
[ "$version" = "$(version_in gui/package.blood)" ] || { echo "package.blood and gui/package.blood have different versions" >&2; exit 1; }
arch=$(uname -m)
case $arch in aarch64) arch=arm64 ;; esac
case $(uname -s) in
    Darwin) system=macos-$arch exe= ;;
    Linux) system=linux-$arch exe= ;;
    *) system=windows-x86_64 exe=.exe ;;
esac

pack() { # NAME: dist/NAME becomes an archive
    if [ -n "$exe" ]; then
        rm -f "$1.zip"
        /c/Windows/System32/tar.exe -a -cf "$1.zip" "$1"
    else
        COPYFILE_DISABLE=1 tar -czf "$1.tar.gz" "$1"
    fi
    rm -rf "$1"
}

name=pck_extractor-$version-$system
rm -rf "dist/$name"
mkdir -p "dist/$name/resources/input"
cp "build/pck_extractor$exe" README.md LICENSE "dist/$name/"
cp -R licenses "dist/$name/"
cp resources/config.json "dist/$name/resources/"
(cd dist && pack "$name")

name=pck_extractor_gui-$version-$system
rm -rf "dist/$name"
mkdir -p "dist/$name"
cp README.md LICENSE "dist/$name/"
cp -R licenses "dist/$name/"
case $system in
    macos-*)
        app="dist/$name/PCK Extractor.app/Contents"
        mkdir -p "$app/MacOS" "$app/Resources/fonts"
        cp build/pck_extractor_gui "$app/MacOS/"
        cp gui/assets/fonts/*.ttf "$app/Resources/fonts/"
        cp gui/assets/icon.icns "$app/Resources/"
        sed "s/VERSION/$version/" gui/assets/Info.plist > "$app/Info.plist"
        plutil -lint -s "$app/Info.plist"
        # Signed by nobody in particular: enough to run, not enough for Gatekeeper (see the README).
        # Set SIGN_ID to a Developer ID to sign for real.
        codesign --force --options runtime --sign "${SIGN_ID:--}" "dist/$name/PCK Extractor.app"
        codesign --verify --strict "dist/$name/PCK Extractor.app"
        cd dist
        rm -f "$name.zip"
        ditto -c -k --keepParent --norsrc "$name" "$name.zip"
        rm -rf "$name"
        ;;
    linux-*)
        mkdir "dist/$name/lib" "dist/$name/fonts"
        cp build/pck_extractor_gui gui/assets/icon.png "dist/$name/"
        cp /usr/local/lib/libwgpu_native.so "dist/$name/lib/"
        cp gui/assets/fonts/*.ttf "dist/$name/fonts/"
        cd dist && pack "$name"
        ;;
    *)
        mkdir "dist/$name/fonts"
        cp build/pck_extractor_gui.exe "dist/$name/"
        cp gui/assets/fonts/*.ttf "dist/$name/fonts/"
        powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/windows_app.ps1 \
            "dist/$name/pck_extractor_gui.exe" gui/assets/icon.ico
        cd dist && pack "$name"
        ;;
esac
