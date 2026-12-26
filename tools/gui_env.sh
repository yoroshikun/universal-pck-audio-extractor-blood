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
        # package from elsewhere, and the toolkit's file dialogs need that header. So the C headers come
        # from the SDK before that: Microsoft's own NuGet package, pinned by SHA-256.
        sdk=10.0.22621
        if [ ! -d vendor/sdk/c/Include ]; then
            mkdir -p vendor/src vendor/sdk
            zip=vendor/src/windows-sdk-$sdk.zip
            [ -f "$zip" ] || curl -fsSL --max-time 300 -o "$zip" \
                "https://api.nuget.org/v3-flatcontainer/microsoft.windows.sdk.cpp/$sdk.3233/microsoft.windows.sdk.cpp.$sdk.3233.nupkg"
            echo "e4efe1768ea61f4f999dbef61b09895320629f975f9ceed8290a9633e0c31623  $zip" | sha256sum -c - >/dev/null || { echo "$zip: wrong checksum" >&2; exit 1; }
            unzip -q "$zip" "c/Include/$sdk.0/ucrt/*" "c/Include/$sdk.0/shared/*" "c/Include/$sdk.0/um/*" "c/Include/$sdk.0/winrt/*" -d vendor/sdk
        fi
        # Visual C++'s own headers are where clang finds them.
        INCLUDE=$(clang -v -E -x c - </dev/null 2>&1 | tr -d '\r' | sed -n 's/^ \([A-Z]:.*MSVC.*\)$/\1/p' | tr '\n' ';')
        for d in ucrt shared um winrt; do INCLUDE="$INCLUDE$(cygpath -w "$PWD/vendor/sdk/c/Include/$sdk.0/$d");"; done
        export INCLUDE
        ;;
esac
