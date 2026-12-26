#!/bin/sh
# Linux only: install wgpu-native, which draws the desktop app's window, into /usr/local. Blood lets a
# package read C headers only from the system's own places, so it can't be in vendor/. Pinned by SHA-256.
# Needs curl and unzip.
#   sudo tools/install_wgpu.sh
set -eu
version=v29.0.1.1
case $(uname -m) in
    aarch64) arch=aarch64 sum=015fcdf1dbae82e614a783cc38017e5399ae0927a889fe9b69c9b664bc61b47a ;;
    x86_64) arch=x86_64 sum=95a4d90c071005a98d03eab348beaa6b07e16eb00d1dcdb9f8348f75eb97ec5a ;;
    *) echo "no wgpu-native for $(uname -m)" >&2; exit 1 ;;
esac
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
curl -fsSL --max-time 300 -o "$tmp/wgpu.zip" \
    "https://github.com/gfx-rs/wgpu-native/releases/download/$version/wgpu-linux-$arch-release.zip"
echo "$sum  $tmp/wgpu.zip" | sha256sum -c - >/dev/null || { echo "wgpu-native: wrong checksum" >&2; exit 1; }
unzip -q "$tmp/wgpu.zip" -d "$tmp/wgpu"
mkdir -p /usr/local/include/webgpu /usr/local/lib
install -m 644 "$tmp"/wgpu/include/webgpu/*.h /usr/local/include/webgpu/
install -m 755 "$tmp/wgpu/lib/libwgpu_native.so" /usr/local/lib/
ldconfig
