#!/bin/sh
# Build the release programs: build/pck_extractor and build/pck_extractor_gui (.exe on Windows, in Git Bash)
#   tools/build.sh [cli | gui]     # one of them, or both
set -eu
cd "$(dirname "$0")/.."
what=${1:-both}
exe=
case $(uname -s) in MINGW* | MSYS*) exe=.exe ;; esac
[ -f vendor/lib/libmp3lame.a ] || [ -f vendor/lib/mp3lame.lib ] || tools/vendor.sh
mkdir -p build
blood pkg fetch
if [ "$what" != gui ]; then
    blood build pck_extractor.main -o "build/pck_extractor$exe" --opt 3 --lto full
fi
if [ "$what" != cli ]; then
    if [ "$(uname -s)" = Linux ]; then
        [ -f /usr/local/lib/libwgpu_native.so ] || { echo "the desktop app needs wgpu-native: run sudo tools/install_wgpu.sh, or build only the other with tools/build.sh cli" >&2; exit 1; }
        export BLOOD_CC="$PWD/tools/gui_cc.sh"
    fi
    blood build pck_extractor_gui.main -o "build/pck_extractor_gui$exe" --opt 3 --lto full
fi
