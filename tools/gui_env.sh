# shellcheck shell=sh
# Sets up the compiler for the desktop app. For build.sh and test.sh, from the root:
#   . tools/gui_env.sh
case $(uname -s) in
    Linux)
        [ -f /usr/local/lib/libwgpu_native.so ] || { echo "the desktop app needs wgpu-native: run sudo tools/install_wgpu.sh, or build only the other with tools/build.sh cli" >&2; exit 1; }
        export BLOOD_CC="$PWD/tools/gui_cc.sh"
        ;;
    MINGW* | MSYS*)
        # From Windows SDK 26100 on, <wchar.h> brings in inline assembly, which Blood doesn't allow in a
        # package from elsewhere, and the toolkit's file dialogs need that header. So take the newest
        # SDK without it. These are clang's own folders, with another SDK version.
        kits="/c/Program Files (x86)/Windows Kits/10/Include" sdk=
        for v in $(ls "$kits"); do
            if [ -f "$kits/$v/ucrt/wchar.h" ] && [ -f "$kits/$v/um/windows.h" ] && ! grep -q '<intrin.h>' "$kits/$v/ucrt/wchar.h"; then sdk=$v; fi
        done
        [ -n "$sdk" ] || { echo "the desktop app needs an older Windows SDK: winget install Microsoft.WindowsSDK.10.0.22621" >&2; exit 1; }
        INCLUDE=$(clang -v -E -x c - </dev/null 2>&1 | tr -d '\r' | sed -n 's/^ \([A-Z]:.*\)$/\1/p' | grep -e MSVC -e 'Windows Kits' |
            sed "s/\(Include.\)10\.[0-9.]*/\1$sdk/" | tr '\n' ';')
        export INCLUDE
        echo "Windows SDK $sdk: $INCLUDE"
        ;;
esac
