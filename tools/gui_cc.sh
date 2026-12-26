#!/bin/sh
# Linux only: the C compiler for the desktop app (`BLOOD_CC`). Needs clang 19 or newer.
# The toolkit names the libraries it needs in inline assembly, which Blood doesn't allow in a package
# from elsewhere. Without __ELF__ it leaves that out, and they are named here instead. The finished
# program looks for wgpu-native in `lib` beside itself, then in /usr/local/lib.
cc=clang
for c in clang-22 clang-21 clang-20 clang-19; do
    if command -v $c >/dev/null; then cc=$c; break; fi
done
# shellcheck disable=SC2016
exec "$cc" -U__ELF__ -DUI_LINUX_HAS_WGPU=1 -Wno-unused-command-line-argument -Wl,-rpath,'$ORIGIN/lib' \
    -L/usr/local/lib -Wl,--no-as-needed -lwgpu_native -lwayland-client -lxkbcommon -lxcb -lxcb-randr \
    -lharfbuzz -lfontconfig -lfreetype "$@"
