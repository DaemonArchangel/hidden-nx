#!/usr/bin/env bash
# Experimental comparison only. Keep the proven strict shared-runtime candidate.
set -euo pipefail
root="$(cd "$(dirname "$0")/../../.." && pwd)"
side="$1"
out="$(realpath "$2")"
manifest="$(realpath "$3")"
case "$side" in client|server) ;; *) exit 2;; esac
bin="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/linux-x86_64/bin"
cc="$bin/aarch64-linux-android24-clang++"
work="$out/work/static-cxx"
mkdir "$work"
providers="$out/work/reference-providers"
args=(-Wl,--no-as-needed)
while IFS= read -r n; do
  [[ "$n" =~ ^lib[A-Za-z0-9_.+-]+\.so$ ]]
  test -s "$providers/$n"
  args+=("$providers/$n")
done < "$out/reference-provider-order.txt"
args+=(-Wl,--as-needed)
test -s "$out/work/game-with-support-priority.o"
test -s "$out/work/lib$side.so"
# Original shared strict link remains unmodified for comparison.
python3 "$root/tools/nx/android/verify-init-order.py" --side "$side" --elf "$out/work/lib$side.so" --output "$out/original-init-order.json"
# Let the pinned clang driver choose its matching libc++/libc++abi static
# archives. Hide archive exports from other Source modules to avoid accidental
# cross-module C++ runtime interposition; game-with-support.o is not an archive.
"$cc" -### -shared -static-libstdc++ -Wl,--exclude-libs,ALL \
  -Wl,--no-undefined,--error-limit=0,--pack-dyn-relocs=none \
  -Wl,-soname,lib"$side".so -o "$work/lib$side.so" \
  "$out/work/game-with-support-priority.o" "${args[@]}" -lm -ldl -lz -llog \
  > "$out/static-cxx-driver.txt" 2>&1
if ! "$cc" -shared -static-libstdc++ -Wl,--exclude-libs,ALL \
  -Wl,--no-undefined,--error-limit=0,--pack-dyn-relocs=none \
  -Wl,-soname,lib"$side".so -Wl,-Map,"$out/static-cxx-map.txt" \
  -o "$work/lib$side.so" "$out/work/game-with-support-priority.o" "${args[@]}" \
  -lm -ldl -lz -llog > "$out/static-cxx-link.log" 2>&1; then
  cat "$out/static-cxx-link.log"
  exit 1
fi
python3 "$root/tools/nx/android/verify-init-order.py" --side "$side" --elf "$work/lib$side.so" --output "$out/static-init-order.json" --require-priority
cp "$out/reference-provider-plan.json" "$out/static-cxx-provider-plan.json"
python3 "$root/tools/nx/android/prepare-core-providers.py" check \
  --candidate "$work/lib$side.so" --report "$out/static-cxx-provider-plan.json" \
  --directory "$providers" --module "lib$side.so"
"$bin/llvm-readelf" -h -d -r -W "$work/lib$side.so" > "$out/static-cxx-elf.txt"
"$bin/llvm-nm" -D --defined-only "$work/lib$side.so" > "$out/static-cxx-exports.txt"
grep -Eq '[[:space:]]T[[:space:]]+CreateInterface$' "$out/static-cxx-exports.txt"
if grep -Eq '\(NEEDED\).*\[libc\+\+_shared\.so\]' "$out/static-cxx-elf.txt"; then
  echo "Static variant unexpectedly needs shared libc++" >&2
  exit 1
fi
python3 "$root/tools/nx/android/raw-loader-audit.py" inspect \
  --engine "$HIDDEN_NX_ENGINE_APK" --game "$HIDDEN_NX_GAME_APK" \
  --candidate "$work/lib$side.so" --module "lib$side.so" \
  --manifest "$manifest" --reference "$root/tools/nx/android/apk-reference-contract.json" \
  --output "$out/static-cxx-loader-review.json"
printf '%s static C++ experimental strict link PASS; original=%s bytes variant=%s bytes\n' \
  "$side" "$(stat -c %s "$out/work/lib$side.so")" "$(stat -c %s "$work/lib$side.so")"
