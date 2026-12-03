#!/usr/bin/env bash
# Real Android ARM64 translation-unit compile diagnostics, not linked game DLLs.
set -euo pipefail
side="$1"
out="$(realpath -m "$2")"
root="$(cd "$(dirname "$0")/../../.." && pwd)"
src="$root/src"
mkdir -p "$out/objects"
bin="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/linux-x86_64/bin"
cc="$bin/aarch64-linux-android24-clang++"
test -x "$cc"
"$cc" --version > "$out/compiler.txt"
cp "$ANDROID_NDK_HOME/source.properties" "$out/ndk-version.txt"
up="$(mktemp -d)"
header="$src/public/mathlib/ssemath.h"
cp "$header" "$up/ssemath.original"
for rel in public/mathlib/vector.h public/mathlib/mathlib.h public/tier0/platform.h; do
  mkdir -p "$up/original/$(dirname "$rel")"
  cp "$src/$rel" "$up/original/$rel"
done
cleanup() {
  cp "$up/ssemath.original" "$header"
  cp -R "$up/original/." "$src/"
  rm -rf "$up"
}
trap cleanup EXIT
git init "$up/engine"
git -C "$up/engine" remote add origin https://github.com/nillerusr/source-engine.git
git -C "$up/engine" sparse-checkout init --no-cone
git -C "$up/engine" sparse-checkout set --no-cone /common/sse2neon.h
git -C "$up/engine" fetch --depth=1 --filter=blob:none origin 9f9a2053b7a449ec8389c3eeaad693aa113396ec
git -C "$up/engine" checkout --detach FETCH_HEAD
test "$(git -C "$up/engine" rev-parse HEAD)" = 9f9a2053b7a449ec8389c3eeaad693aa113396ec
test -s "$up/engine/common/sse2neon.h"
sha256sum "$up/engine/common/sse2neon.h" > "$out/simd-header-sha256.txt"
python3 - "$header" <<'PY'
import pathlib, sys
path = pathlib.Path(sys.argv[1])
text = path.read_text()
before = "#if defined( _X360 )\n#include <xboxmath.h>\n#else\n#include <xmmintrin.h>\n#endif"
after = "#if defined( _X360 )\n#include <xboxmath.h>\n#elif defined(__ANDROID__) && defined(__aarch64__)\n#include \"sse2neon.h\"\n#else\n#include <xmmintrin.h>\n#endif"
if text.count(before) != 1:
    raise SystemExit("unexpected SIMD header anchor")
path.write_text(text.replace(before, after))
PY
python3 - "$src" <<'PY'
import pathlib, sys
root = pathlib.Path(sys.argv[1])
for rel, before, after in [["public/mathlib/vector.h","#ifndef _X360\n// For MMX intrinsics\n#include <xmmintrin.h>\n#endif","#if defined(__ANDROID__) && defined(__aarch64__)\n#include \"sse2neon.h\"\n#elif !defined(_X360)\n// For MMX intrinsics\n#include <xmmintrin.h>\n#endif"],["public/mathlib/mathlib.h","// For MMX intrinsics\n#include <xmmintrin.h>","// For MMX intrinsics (or the ARM64 equivalent).\n#if defined(__ANDROID__) && defined(__aarch64__)\n#include \"sse2neon.h\"\n#else\n#include <xmmintrin.h>\n#endif"],["public/mathlib/mathlib.h","FORCEINLINE int RoundFloatToInt(float f)\n{\n#if defined( PLATFORM_INTEL )","FORCEINLINE int RoundFloatToInt(float f)\n{\n#if defined(__ANDROID__) && defined(__aarch64__)\n\treturn _mm_cvtss_si32(_mm_load_ss(&f));\n#elif defined( PLATFORM_INTEL )"],["public/mathlib/mathlib.h","#else  // !X360\n\t\n#if defined( PLATFORM_WINDOWS_PC64 )","#else  // !X360\n\t\n#if defined(__ANDROID__) && defined(__aarch64__)\n\treturn static_cast<unsigned long>(llrintf(f));\n#elif defined( PLATFORM_WINDOWS_PC64 )"],["public/tier0/platform.h","inline uint64 Plat_Rdtsc()\n{\n#if defined( _X360 )","inline uint64 Plat_Rdtsc()\n{\n#if defined(__ANDROID__) && defined(__aarch64__)\n\t// Match pinned Android Source's nanosecond timing convention.\n\tstruct timespec t = {};\n\tclock_gettime(CLOCK_REALTIME, &t);\n\treturn uint64(t.tv_sec) * 1000000000ULL + t.tv_nsec;\n#elif defined( _X360 )"],["public/tier0/platform.h","#else\n\n\tinline void SetupFPUControlWord()\n\t{\n\t\t__volatile unsigned short int __cw;","#elif defined(__ANDROID__) && defined(__aarch64__)\n\t// ARM has no x87 precision control; retain the Android FP environment.\n\tinline void SetupFPUControlWord() {}\n#else\n\n\tinline void SetupFPUControlWord()\n\t{\n\t\t__volatile unsigned short int __cw;"]]:
    path = root / rel
    text = path.read_text()
    if text.count(before) != 1:
        raise SystemExit(f"{rel}: unexpected architecture anchor")
    path.write_text(text.replace(before, after))
    print(f"Applied ARM64 compatibility: {rel}")
PY
set -- -std=gnu++17 -O1 -g -fPIC -fsigned-char -fvisibility=hidden -Wno-narrowing -ferror-limit=40 \
  -DPLATFORM_64BITS=1 -DLINUX=1 -D_LINUX=1 -DPOSIX=1 -D_POSIX=1 -DGNUC=1 -DCOMPILER_GCC=1 \
  -DNDEBUG -DHL2MP -DHIDDEN -DNEXT_BOT -DVECTOR -DINCLUDED_STEAM2_USERID_STRUCTS \
  -DVERSION_SAFE_STEAM_API_INTERFACES -DDISABLE_STEAM=1 '-D_DLL_EXT=".so"' \
  -I"$up/engine/common" -I"$src/common" -I"$src/public" -I"$src/public/tier0" -I"$src/public/tier1" \
  -I"$src/public/tier2" -I"$src/public/vstdlib" -I"$src/game/shared" -I"$src/game/shared/hidden" \
  -I"$src/game/shared/hl2" -I"$src/game/shared/hl2mp" -I"$src/game/shared/econ" \
  -I"$src/thirdparty/protobuf-2.6.1/src" -I"$src/utils/common"
case "$side" in
client)
  set -- "$@" -DCLIENT_DLL -DHL2_CLIENT_DLL -DNO_STRING_T \
    -I"$src/game/client" -I"$src/game/client/hidden" -I"$src/game/client/hl2" -I"$src/game/client/hl2/elements" \
    -I"$src/game/client/hl2mp" -I"$src/game/client/hl2mp/ui" -I"$src/game/client/game_controls" \
    -I"$src/vgui2/include" -I"$src/vgui2/controls"
  units="game/shared/hidden/hidden_cvars.cpp game/client/hidden/c_hidden_player.cpp game/client/hidden/hidden_gameui.cpp game/shared/hidden/hidden_gamerules.cpp game/client/cdll_client_int.cpp"
  ;;
server)
  set -- "$@" -DGAME_DLL -DHL2_DLL -DSWDS -I"$src/game/server" -I"$src/game/server/hidden" \
    -I"$src/game/server/hl2" -I"$src/game/server/hl2mp" -I"$src/game/server/NextBot"
  units="game/shared/hidden/hidden_cvars.cpp game/server/hidden/hidden_player.cpp game/server/hidden/bot/hidden_nbot.cpp game/server/hidden/bot/hidden_nbot_behavior.cpp game/shared/hidden/hidden_gamerules.cpp game/server/gameinterface.cpp"
  ;;
*) exit 2;;
esac
printf '%s\n' "$@" > "$out/flags.txt"
printf 'source\tresult\n' > "$out/summary.tsv"
failed=0
for unit in $units; do
  name="$(basename "$unit" .cpp)"
  if "$cc" "$@" -c "$src/$unit" -o "$out/objects/$name.o" > "$out/$name.log" 2>&1 &&
     "$bin/llvm-readelf" -h "$out/objects/$name.o" >> "$out/$name.log" &&
     grep -q AArch64 "$out/$name.log"; then
    printf '%s\tPASS\n' "$unit" >> "$out/summary.tsv"
    "$bin/llvm-nm" -u "$out/objects/$name.o" > "$out/$name-undefined.txt"
  else
    printf '%s\tFAIL\n' "$unit" >> "$out/summary.tsv"
    tail -n 60 "$out/$name.log"
    failed=1
  fi
done
cat "$out/summary.tsv"
exit "$failed"
