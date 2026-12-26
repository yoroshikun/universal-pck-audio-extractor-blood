#!/bin/sh
# Run every test. After tools/build.sh.
#   tools/test.sh
set -eu
cd "$(dirname "$0")/.."
[ "$(uname -s)" != Linux ] || export BLOOD_CC="$PWD/tools/gui_cc.sh"
blood test
# Uses the desktop app from start to finish, out of sight, or on screen with DRIVE=--window.
mkdir -p build
exe=
case $(uname -s) in MINGW* | MSYS*) exe=.exe ;; esac
blood build pck_extractor_gui.drive.main -o "build/drive$exe"
rm -rf build/visit
# Windows programs need C:/ paths.
here=$(pwd -W 2>/dev/null || pwd)
# shellcheck disable=SC2086
"build/drive$exe" "$here/tests/fixtures" "$here/build/visit" ${DRIVE:-}
rm -rf build/visit/converted build/visit/long.pck
