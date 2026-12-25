#!/bin/sh
# Build the release program: build/pck_extractor
set -eu
cd "$(dirname "$0")/.."
[ -f vendor/lib/libmp3lame.a ] || tools/vendor.sh
mkdir -p build
blood build -o build/pck_extractor --opt 3 --lto full
