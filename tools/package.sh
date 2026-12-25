#!/bin/sh
# Pack the built program for a release: dist/pck_extractor-VERSION-SYSTEM.tar.gz (.zip on Windows)
#   tools/package.sh
set -eu
cd "$(dirname "$0")/.."
version=$(sed -n 's/^ *version: "\(.*\)"$/\1/p' package.blood)
arch=$(uname -m)
case $arch in aarch64) arch=arm64 ;; esac
case $(uname -s) in
    Darwin) system=macos-$arch exe= ;;
    Linux) system=linux-$arch exe= ;;
    *) system=windows-x86_64 exe=.exe ;;
esac
name=pck_extractor-$version-$system
rm -rf "dist/$name"
mkdir -p "dist/$name/resources/input"
cp "build/pck_extractor$exe" README.md "dist/$name/"
cp -R licenses "dist/$name/"
cp resources/config.json "dist/$name/resources/"
cd dist
if [ -n "$exe" ]; then
    rm -f "$name.zip"
    powershell -NoProfile -Command "Compress-Archive -Path '$name' -DestinationPath '$name.zip'"
else
    COPYFILE_DISABLE=1 tar -czf "$name.tar.gz" "$name"
fi
rm -rf "$name"
