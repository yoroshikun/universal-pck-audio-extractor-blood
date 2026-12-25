#!/bin/sh
# Build the static C libraries the extractor links (LAME, libvorbis, libogg) into vendor/lib.
# Sources are pinned by SHA-256. Needs curl and clang, and about 10 seconds. On Linux also make, patch
# and xz. On Windows, run it in Git Bash with LLVM on PATH.
#   tools/vendor.sh
# LAME is built here rather than taken from Homebrew because that is about 13% faster: no
# hardening flags, no analyzer hooks, and no decoder, which would pull in libmpg123.
set -eu
cd "$(dirname "$0")/.."
root=$PWD
export MACOSX_DEPLOYMENT_TARGET="${MACOSX_DEPLOYMENT_TARGET:-15.0}"
cc=${CC:-clang} ar=ar windows=
case $(uname -s) in MINGW* | MSYS*) windows=1 ar=llvm-ar ;; esac
sha256=sha256sum
command -v sha256sum >/dev/null || sha256="shasum -a 256"
mkdir -p vendor/src vendor/lib

fetch() { # NAME URL SHA256
    [ -f "vendor/src/$1" ] || curl -fsSL --max-time 120 -o "vendor/src/$1" "$2"
    echo "$3  vendor/src/$1" | $sha256 -c - >/dev/null || { echo "$1: wrong checksum" >&2; exit 1; }
    tar -xf "vendor/src/$1" -C vendor/src
}
fetch lame-4.1.tar.gz https://downloads.sourceforge.net/project/lame/lame/4.1/lame-4.1.tar.gz \
    9e429838b6f7d222c1c8b13aba22adf51a3dbb5e85ef835a1a9dc3d17967bb11
fetch libogg-1.3.6.tar.gz https://ftp.osuosl.org/pub/xiph/releases/ogg/libogg-1.3.6.tar.gz \
    83e6704730683d004d20e21b8f7f55dcb3383cdf84c0daedf30bde175f774638
fetch libvorbis-1.3.7.tar.xz https://ftp.osuosl.org/pub/xiph/releases/vorbis/libvorbis-1.3.7.tar.xz \
    b33cc4934322bcbf6efcbacf49e3ca01aadbea4114ec9589d1b1e9d20f72954b

# About 11% less time encoding, with the same MP3s bit for bit.
patch -s -p1 -d vendor/src/lame-4.1 < tools/lame.patch

# archive NAME FLAGS FILE...
archive() {
    flags=$2 dir=vendor/obj/$1
    name=lib$1.a
    [ -z "$windows" ] || name=$1.lib
    shift 2
    mkdir -p "$dir"
    for c in "$@"; do
        # shellcheck disable=SC2086
        $cc -O3 -DNDEBUG -w $flags -c "$c" -o "$dir/$(basename "$c" .c).o" || exit 1
    done
    rm -f "vendor/lib/$name"
    $ar rcs "vendor/lib/$name" "$dir"/*.o 2>/dev/null
}

# LAME's own flags include -ffast-math, as in every release build. That makes its output depend on
# the compiler's choices: profile-guided or link-time optimization changes most MP3s.
build_lame() {
    mkdir -p vendor/obj/lame
    cd vendor/obj/lame
    # C23 would need the newest glibc, and so would _GNU_SOURCE below.
    [ "$(uname -s)" != Linux ] || export ac_cv_prog_cc_c23=no
    CC=$cc ../../src/lame-4.1/configure -q --disable-shared --disable-frontend --disable-decoder \
        --disable-analyzer-hooks --disable-hardening --disable-dependency-tracking >configure.log 2>&1
    [ "$(uname -s)" != Linux ] || sed -i '/define _GNU_SOURCE/d' config.h
    make -C libmp3lame -j4 >make.log 2>&1
    cp -f libmp3lame/.libs/libmp3lame.a "$root/vendor/lib/"
}
# On Windows there is no configure. This is LAME's own config for it, without the approximate
# logarithm, which the other systems don't use either. Blood's programs need AVX2 anyway, so LAME is
# built for it and doesn't have to ask the processor.
build_lame_windows() {
    lame=vendor/src/lame-4.1
    mkdir -p vendor/obj/config
    grep -v -e USE_FAST_LOG -e HAVE_AVX512_INTRINSICS $lame/configMS.h > vendor/obj/config/config.h
    set --
    for f in "$lame"/libmp3lame/*.c "$lame"/libmp3lame/vector/xmm*.c "$lame"/libmp3lame/vector/avx2*.c; do
        case $f in */mpglib_interface.c) ;; *) set -- "$@" "$f" ;; esac
    done
    archive mp3lame "-std=gnu17 -mavx2 -ffast-math -fomit-frame-pointer -DHAVE_CONFIG_H -Ivendor/obj/config \
        -I$lame -I$lame/include -I$lame/libmp3lame" "$@"
}
if [ -n "$windows" ]; then build_lame_windows; else (build_lame); fi || { echo "LAME didn't build: see vendor/obj/lame/*.log" >&2; exit 1; }

ogg=vendor/src/libogg-1.3.6
vorbis=vendor/src/libvorbis-1.3.7/lib
# What libogg's configure would write. Only Linux reads it.
{
    echo '#include <stdint.h>'
    for bits in 16 32 64; do
        echo "typedef int${bits}_t ogg_int${bits}_t; typedef uint${bits}_t ogg_uint${bits}_t;"
    done
} > $ogg/include/ogg/config_types.h
archive ogg "-I$ogg/include" "$ogg/src/bitwise.c" "$ogg/src/framing.c"
set --
for f in mdct smallft block envelope window lsp lpc analysis synthesis psy info floor1 floor0 \
    res0 mapping0 registry codebook sharedbook lookup bitrate; do
    set -- "$@" "$vorbis/$f.c"
done
# Rounding depends on these flags. They are Homebrew's, and with them the decoded samples are the
# same as those of the official vgmstream-cli; with -O3 some are 1 apart.
archive vorbis "-Os -ffast-math -I$ogg/include -I$vorbis/../include -I$vorbis" "$@"
rm -f vendor/lib/libmpg123.a
ls -l vendor/lib
