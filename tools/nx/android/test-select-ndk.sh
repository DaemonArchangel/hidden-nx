#!/usr/bin/env bash
# Offline test of preinstalled, transient-download and persistent-failure paths.
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
export ANDROID_HOME="$tmp/sdk" GITHUB_ENV="$tmp/env" MOCK_COUNT="$tmp/count" MOCK_MODE=retry
mkdir -p "$ANDROID_HOME/cmdline-tools/latest/bin" "$tmp/mock-bin"
printf '#!/usr/bin/env bash\nexit 0\n' > "$tmp/mock-bin/sleep"
chmod +x "$tmp/mock-bin/sleep"
export PATH="$tmp/mock-bin:$PATH"
cat > "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" <<'MOCK'
#!/usr/bin/env bash
set -eu
test "$1" = 'ndk;27.2.12479018'
n=0
if [[ -f "$MOCK_COUNT" ]]; then n="$(cat "$MOCK_COUNT")"; fi
n=$((n + 1))
echo "$n" > "$MOCK_COUNT"
if [[ "$MOCK_MODE" == fail || "$n" == 1 ]]; then exit 1; fi
ndk="$ANDROID_HOME/ndk/27.2.12479018"
bin="$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin"
mkdir -p "$bin"
echo 'Pkg.Revision = 27.2.12479018' > "$ndk/source.properties"
for tool in aarch64-linux-android24-clang++ llvm-readelf llvm-nm llvm-ar llvm-objcopy ld.lld; do
    printf '#!/usr/bin/env bash\nexit 0\n' > "$bin/$tool"
    chmod +x "$bin/$tool"
done
MOCK
chmod +x "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager"
bash "$root/select-ndk.sh"
test "$(cat "$MOCK_COUNT")" = 2
grep -Fx "ANDROID_NDK_HOME=$ANDROID_HOME/ndk/27.2.12479018" "$GITHUB_ENV"
bash "$root/select-ndk.sh"
test "$(cat "$MOCK_COUNT")" = 2
echo 'Pkg.Revision = 27.1.0' > "$ANDROID_HOME/ndk/27.2.12479018/source.properties"
export MOCK_MODE=fail
if bash "$root/select-ndk.sh"; then
    echo "Unexpected successful installation" >&2
    exit 1
fi
test "$(cat "$MOCK_COUNT")" = 5
echo 'NDK selection retry tests PASS'
