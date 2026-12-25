#!/bin/sh
# Build the static C libraries the extractor links (LAME, libvorbis, libogg) into vendor/lib.
# Sources are pinned by SHA-256. Needs curl and the Xcode command line tools, and about 10 seconds.
#   tools/vendor.sh
# LAME is built here rather than taken from Homebrew because that is about 13% faster: no
# hardening flags, no analyzer hooks, and no decoder, which would pull in libmpg123.
set -eu
cd "$(dirname "$0")/.."
root=$PWD
export MACOSX_DEPLOYMENT_TARGET="${MACOSX_DEPLOYMENT_TARGET:-15.0}"
mkdir -p vendor/src vendor/lib

fetch() { # NAME URL SHA256
    [ -f "vendor/src/$1" ] || curl -fsSL --max-time 120 -o "vendor/src/$1" "$2"
    echo "$3  vendor/src/$1" | shasum -a 256 -c - >/dev/null || { echo "$1: wrong checksum" >&2; exit 1; }
    tar -xf "vendor/src/$1" -C vendor/src
}
fetch lame-4.1.tar.gz https://downloads.sourceforge.net/project/lame/lame/4.1/lame-4.1.tar.gz \
    9e429838b6f7d222c1c8b13aba22adf51a3dbb5e85ef835a1a9dc3d17967bb11
fetch libogg-1.3.6.tar.gz https://ftp.osuosl.org/pub/xiph/releases/ogg/libogg-1.3.6.tar.gz \
    83e6704730683d004d20e21b8f7f55dcb3383cdf84c0daedf30bde175f774638
fetch libvorbis-1.3.7.tar.xz https://ftp.osuosl.org/pub/xiph/releases/vorbis/libvorbis-1.3.7.tar.xz \
    b33cc4934322bcbf6efcbacf49e3ca01aadbea4114ec9589d1b1e9d20f72954b

# archive NAME FLAGS FILE...
archive() {
    name=$1 flags=$2 dir=vendor/obj/$1
    shift 2
    mkdir -p "$dir"
    for c in "$@"; do
        # shellcheck disable=SC2086
        cc -O3 -DNDEBUG -w $flags -c "$c" -o "$dir/$(basename "$c" .c).o"
    done
    rm -f "vendor/lib/$name"
    ar rcs "vendor/lib/$name" "$dir"/*.o 2>/dev/null
}

# LAME's own flags include -ffast-math, as in every release build.
build_lame() {
    mkdir -p vendor/obj/lame
    cd vendor/obj/lame
    ../../src/lame-4.1/configure -q --disable-shared --disable-frontend --disable-decoder \
        --disable-analyzer-hooks --disable-hardening --disable-dependency-tracking >configure.log 2>&1
    make -C libmp3lame -j4 >make.log 2>&1
    cp -f libmp3lame/.libs/libmp3lame.a "$root/vendor/lib/"
}
(build_lame) || { echo "LAME didn't build: see vendor/obj/lame/*.log" >&2; exit 1; }

ogg=vendor/src/libogg-1.3.6
vorbis=vendor/src/libvorbis-1.3.7/lib
archive libogg.a "-I$ogg/include" "$ogg/src/bitwise.c" "$ogg/src/framing.c"
set --
for f in mdct smallft block envelope window lsp lpc analysis synthesis psy info floor1 floor0 \
    res0 mapping0 registry codebook sharedbook lookup bitrate; do
    set -- "$@" "$vorbis/$f.c"
done
# Rounding depends on these flags. They are Homebrew's, and with them the decoded samples are the
# same as those of the official vgmstream-cli; with -O3 some are 1 apart.
archive libvorbis.a "-Os -ffast-math -I$ogg/include -I$vorbis/../include -I$vorbis" "$@"
rm -f vendor/lib/libmpg123.a
ls -l vendor/lib
