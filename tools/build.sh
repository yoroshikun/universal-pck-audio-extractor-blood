#!/bin/sh
# Build the release program: build/pck_extractor (.exe on Windows, in Git Bash)
set -eu
cd "$(dirname "$0")/.."
exe=
case $(uname -s) in MINGW* | MSYS*) exe=.exe ;; esac
[ -f vendor/lib/libmp3lame.a ] || [ -f vendor/lib/mp3lame.lib ] || tools/vendor.sh
mkdir -p build
blood pkg fetch
blood build -o "build/pck_extractor$exe" --opt 3 --lto full
