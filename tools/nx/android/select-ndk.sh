#!/usr/bin/env bash
# Select exactly r27c; tolerate transient SDK download failures, not bad tools.
set -euo pipefail
sdk="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}"
: "${sdk:?Android SDK path required}"
ndk="$sdk/ndk/27.2.12479018"
bin="$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin"
ready() {
    [[ -f "$ndk/source.properties" ]] &&
    grep -Eq '^Pkg\.Revision[[:space:]]*=[[:space:]]*27\.2\.12479018[[:space:]]*$' "$ndk/source.properties" &&
    [[ -x "$bin/aarch64-linux-android24-clang++" && -x "$bin/llvm-readelf" && -x "$bin/llvm-nm" && -x "$bin/llvm-ar" && -x "$bin/llvm-objcopy" && -x "$bin/ld.lld" ]] &&
    "$bin/aarch64-linux-android24-clang++" --version >/dev/null
}
if ! ready; then
    installed=false
    for attempt in 1 2 3; do
        echo "Installing pinned Android NDK r27c (attempt $attempt/3)"
        if timeout --kill-after=15s 6m "$sdk/cmdline-tools/latest/bin/sdkmanager" "ndk;27.2.12479018" && ready; then
            installed=true
            break
        fi
        if [[ "$attempt" != 3 ]]; then
            echo "NDK installation incomplete; retrying pinned package"
            sleep "$((attempt * 15))"
        fi
    done
    if [[ "$installed" != true ]]; then
        echo "Pinned Android NDK unavailable after three attempts" >&2
        exit 1
    fi
fi
ready
echo "ANDROID_NDK_HOME=$ndk" >> "${GITHUB_ENV:?GITHUB_ENV required}"
