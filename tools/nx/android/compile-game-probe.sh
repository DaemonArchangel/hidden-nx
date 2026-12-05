#!/usr/bin/env bash
# Real Android ARM64 translation-unit compile diagnostics, not linked game DLLs.
set -euo pipefail
side="$1"
out="$(realpath -m "$2")"
coverage="${3:-probe}"
shard="${4:-0}"
shards="${5:-1}"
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
for rel in public/mathlib/vector.h public/mathlib/mathlib.h public/tier0/platform.h public/tier0/vprof.h public/tier1/UtlSortVector.h public/saverestoretypes.h game/shared/hl2mp/weapon_physcannon.h; do
  mkdir -p "$up/original/$(dirname "$rel")"
  cp "$src/$rel" "$up/original/$rel"
done
cleanup() {
  cp -R "$up/original/." "$src/"
  cp "$up/ssemath.original" "$header"
  rm -rf "$up"
}
trap cleanup EXIT
git init "$up/engine"
git -C "$up/engine" remote add origin https://github.com/nillerusr/source-engine.git
git -C "$up/engine" sparse-checkout init --no-cone
# Keep local/donor provenance and compiler source selection in agreement.
is_local_support_source() {
  case "$1:$2" in
    donor_tier2:public/materialsystem/MaterialSystemUtil.cpp|donor_vprof:tier0/vprof_platform_nx.cpp|donor_vtf:bitmap/tgaloader_nx.cpp) return 0 ;;
    *) return 1 ;;
  esac
}
# Donor archive lanes fetch only reviewed source paths and public contract
# headers. Compile against Hidden's SDK, not an unrestricted donor include tree.
if [[ "$side" == donor_tier2 || "$side" == donor_tier3 || "$side" == donor_imageformat || "$side" == donor_random || "$side" == donor_vprof || "$side" == donor_dmx || "$side" == donor_particles_core || "$side" == donor_particles_server || "$side" == donor_vtf ]]; then
  [[ "$coverage" == support ]]
  manifest="$root/tools/nx/android/support/$side.txt"
  contract="$root/tools/nx/android/support/$side-headers.txt"
  {
    printf '/common/sse2neon.h\n'
    while IFS= read -r rel; do
      if ! is_local_support_source "$side" "$rel"; then printf '/%s\n' "$rel"; fi
    done < "$manifest"
    sed 's|^|/|' "$contract"
    # The donor's Tier2 factory also references the optional low-level
    # networking interface. Hidden only carries its forward declaration.
    if [[ "$side" == donor_tier2 ]]; then
      printf '/common/networksystem/inetworksystem.h\n'
    elif [[ "$side" == donor_tier3 ]]; then
      printf '/public/tier3/mdlutils.h\n'
    elif [[ "$side" == donor_imageformat ]]; then
      printf '/public/bitmap/imageformat.h\n'
    elif [[ "$side" == donor_random ]]; then
      printf '/public/vstdlib/random.h\n'
    elif [[ "$side" == donor_vprof ]]; then
      printf '/tier0/pch_tier0.h\n/public/tier0/vprof.h\n'
    elif [[ "$side" == donor_dmx ]]; then
      printf '/dmxloader/dmxserializationdictionary.h\n/public/dmxloader/dmxloader.h\n/public/datamodel/idatamodel.h\n'
    elif [[ "$side" == donor_particles_core || "$side" == donor_particles_server ]]; then
      printf '/public/particles/particles.h\n/particles/psheet.h\n/particles/random_floats.h\n/particles/particles_internal.h\n'
    elif [[ "$side" == donor_vtf ]]; then
      printf '/public/vtf/vtf.h\n/public/bitmap/imageformat.h\n/public/tier0/vprof_telemetry.h\n/public/mathlib/compressed_vector.h\n/public/bitmap/float_bm.h\n/vtf/cvtf.h\n/vtf/s3tc_decode.h\n'
    fi
  } | git -C "$up/engine" sparse-checkout set --no-cone --stdin
else
  git -C "$up/engine" sparse-checkout set --no-cone /common/sse2neon.h
fi
git -C "$up/engine" fetch --depth=1 --filter=blob:none origin 9f9a2053b7a449ec8389c3eeaad693aa113396ec
git -C "$up/engine" checkout --detach FETCH_HEAD
test "$(git -C "$up/engine" rev-parse HEAD)" = 9f9a2053b7a449ec8389c3eeaad693aa113396ec
test -s "$up/engine/common/sse2neon.h"
# Validate the Android engine interface revision observed on physical hardware.
if [[ "$side" == server || "$side" == client ]]; then
  ref=87150cc028a77d4a043835613d44bac68466ddba
  git -C "$up/engine" fetch --depth=1 --filter=blob:none origin "$ref"
  test "$(git -C "$up/engine" rev-parse FETCH_HEAD)" = "$ref"
  git -C "$up/engine" show "$ref:public/eiface.h" > "$up/boot-reference-eiface.h"
  python3 "$root/tools/nx/android/verify-boot-interface.py" "$src/public/eiface.h" "$up/boot-reference-eiface.h" | tee "$out/boot-interface-contract.txt"
  git -C "$up/engine" show "$ref:public/filesystem.h" > "$up/boot-reference-filesystem.h"
  python3 "$root/tools/nx/android/verify-boot-interface.py" --filesystem "$src/public/filesystem.h" "$up/boot-reference-filesystem.h" | tee -a "$out/boot-interface-contract.txt"
  git -C "$up/engine" show "$ref:public/ienginevgui.h" > "$up/boot-reference-ienginevgui.h"
  git -C "$up/engine" show "$ref:public/materialsystem/imaterialsystem.h" > "$up/boot-reference-imaterialsystem.h"
  python3 "$root/tools/nx/android/verify-boot-interface.py" --vgui "$src/public/ienginevgui.h" "$up/boot-reference-ienginevgui.h" | tee -a "$out/boot-interface-contract.txt"
  python3 "$root/tools/nx/android/verify-boot-interface.py" --material "$src/public/materialsystem/imaterialsystem.h" "$up/boot-reference-imaterialsystem.h" | tee -a "$out/boot-interface-contract.txt"
fi
sha256sum "$up/engine/common/sse2neon.h" > "$out/simd-header-sha256.txt"
python3 "$root/tools/nx/android/support/adapt-contextsort.py" "$src/public/tier1/UtlSortVector.h"
sha256sum "$src/public/tier1/UtlSortVector.h" > "$out/contextsort-header-sha256.txt"
if [[ "$side" == donor_tier2 || "$side" == donor_tier3 || "$side" == donor_imageformat || "$side" == donor_random || "$side" == donor_vprof || "$side" == donor_dmx || "$side" == donor_particles_core || "$side" == donor_particles_server || "$side" == donor_vtf ]]; then
  : > "$out/donor-header-contract.txt"
  while IFS= read -r rel; do
    cmp "$src/$rel" "$up/engine/$rel" || { echo "Donor header mismatch: $rel"; exit 1; }
    printf '%s %s\n' "$(git hash-object "$src/$rel")" "$rel" >> "$out/donor-header-contract.txt"
  done < "$contract"
  if [[ "$side" == donor_tier2 ]]; then
    rel=common/networksystem/inetworksystem.h
    test -s "$up/engine/$rel" || { echo "Missing pinned donor interface: $rel"; exit 1; }
    test ! -e "$src/$rel" && test ! -e "$src/public/networksystem/inetworksystem.h" || {
      echo "Unexpected local networking interface overlap"; exit 1;
    }
    sha256sum "$up/engine/$rel" > "$out/donor-extra-header-sha256.txt"
  fi
  : > "$out/donor-source-sha256.txt"
  while IFS= read -r rel; do
    if is_local_support_source "$side" "$rel"; then
      # Explicit local exception: preserve Hidden's existing implementation.
      test -f "$src/$rel" || { echo "Missing required local source: $rel"; exit 1; }
      printf 'local %s %s\n' "$(git hash-object "$src/$rel")" "$rel" >> "$out/donor-source-sha256.txt"
      echo "Using Hidden local source: $rel"
    else
      test -f "$up/engine/$rel" || { echo "Missing pinned donor source: $rel"; exit 1; }
      test ! -e "$src/$rel" || { echo "Unexpected local/donor source overlap: $rel"; exit 1; }
      sha256sum "$up/engine/$rel" >> "$out/donor-source-sha256.txt"
    fi
  done < "$manifest"
  if [[ "$side" == donor_tier3 ]]; then
    # CMDL differs by Hidden-specific jiggle state. Check both reviewed versions.
    test "$(git hash-object "$src/public/tier3/mdlutils.h")" = 6da78136a14c22bf592acf3118d1a7922c24e9d0
    test "$(git hash-object "$up/engine/public/tier3/mdlutils.h")" = 1e04abd0551f14e74e111529d72506fd4b2ab21e
    test "$(git hash-object "$up/engine/tier3/mdlutils.cpp")" = afe87294170bbfea31b7a43e17f862e413b4e6c4
    python3 "$root/tools/nx/android/support/adapt-mdlutils.py" "$up/engine/tier3/mdlutils.cpp"
    sha256sum "$up/engine/tier3/mdlutils.cpp" > "$out/adapted-mdlutils-sha256.txt"
  elif [[ "$side" == donor_imageformat ]]; then
    test "$(git hash-object "$src/public/bitmap/imageformat.h")" = 394e8bc65553fdcab838bb3da9a9d284806ac61f
    test "$(git hash-object "$up/engine/public/bitmap/imageformat.h")" = 1f78b07807f4ae4e98d148393cce1aea1c05c95c
    test "$(git hash-object "$up/engine/bitmap/imageformat.cpp")" = 6e2c99c183f481f12a631cba8523a9409927691a
    python3 "$root/tools/nx/android/support/adapt-imageformat.py" "$up/engine/bitmap/imageformat.cpp"
    sha256sum "$up/engine/bitmap/imageformat.cpp" > "$out/adapted-imageformat-sha256.txt"
  elif [[ "$side" == donor_random ]]; then
    # Same class fields/signatures; donor differs only in pragma guards.
    test "$(git hash-object "$src/public/vstdlib/random.h")" = fdfd09c60614d1302a3cc8c1f28dfad0f3227ac5
    test "$(git hash-object "$up/engine/public/vstdlib/random.h")" = 6909a107e7a1802cd81b83e816e163d89a9ffc6d
    test "$(git hash-object "$up/engine/vstdlib/random.cpp")" = e8a757aa0a18a3ae8dd61760c982b0a46d1961b8
    python3 "$root/tools/nx/android/support/adapt-random.py" "$up/engine/vstdlib/random.cpp"
    sha256sum "$up/engine/vstdlib/random.cpp" > "$out/adapted-random-sha256.txt"
  elif [[ "$side" == donor_vprof ]]; then
    # Hidden enables VProf and uses full-width target thread IDs. Compile
    # against Hidden's actual declarations, never the donor's class layout.
    test "$(git hash-object "$src/public/tier0/vprof.h")" = 154a131c8b8b47d9b1a09bc09dad61b3d43ff8bc
    test "$(git hash-object "$up/engine/public/tier0/vprof.h")" = 4dbdc3cfed324bdcca24c81a56cff019ad732f12
    test "$(git hash-object "$up/engine/tier0/vprof.cpp")" = 4b3d78b89646e69b675e75547eac49cbe3ca335b
    test "$(git hash-object "$up/engine/tier0/pch_tier0.h")" = 7ab8288975b6b2e67e7cb2f1b9a9588d0e55b3a7
    sha256sum "$up/engine/tier0/pch_tier0.h" > "$out/donor-extra-header-sha256.txt"
    python3 "$root/tools/nx/android/support/adapt-vprof-report.py" "$up/engine/tier0/vprof.cpp"
    sha256sum "$up/engine/tier0/vprof.cpp" > "$out/adapted-vprof-sha256.txt"
  elif [[ "$side" == donor_vtf ]]; then
    # Preserve Hidden's VTF 7.4 declarations and on-disk layout.
    test "$(git hash-object "$src/public/vtf/vtf.h")" = 87e571e31ad234cfb68a03c97f1892f4f238a1c8
    test "$(git hash-object "$up/engine/public/vtf/vtf.h")" = 977d79dfc56e826ebc45cfc3e2cc0a1be8e1e820
    test "$(git hash-object "$src/public/bitmap/imageformat.h")" = 394e8bc65553fdcab838bb3da9a9d284806ac61f
    test "$(git hash-object "$up/engine/public/bitmap/imageformat.h")" = 1f78b07807f4ae4e98d148393cce1aea1c05c95c
    test "$(git hash-object "$src/public/tier0/vprof_telemetry.h")" = 74dcb284e11c17e5c64195e1778f0a2ca89b3eca
    test "$(git hash-object "$up/engine/public/tier0/vprof_telemetry.h")" = 278b7de0d387f0889d4bdfbbac9b0eadec8d061c
    test "$(git hash-object "$up/engine/vtf/vtf.cpp")" = 0dad472231312936d1c3cb17194e210ebaed081e
    test "$(git hash-object "$up/engine/vtf/convert_x360.cpp")" = b0e0ee31af54cdcada74cd161ec0ac5cf1ddb9c0
    test "$(git hash-object "$up/engine/vtf/cvtf.h")" = ebf6adbf93dae41904a045595e11f4720b9acf6f
    test "$(git hash-object "$up/engine/vtf/s3tc_decode.h")" = 5cee891978a259e9859c70c3e6883154bc2b3cc7
    test "$(git hash-object "$up/engine/bitmap/resample.cpp")" = e27885c9e613c17d6dc8b0c21f5825a5d36ab749
    test "$(git hash-object "$up/engine/bitmap/ImageByteSwap.cpp")" = 44fc5fa662727289b3f45ad5a39fd0e0e6e67e05
    test "$(git hash-object "$up/engine/bitmap/colorconversion.cpp")" = 72325520d6fdb9369a3cfeef9650db1d83173383
    test "$(git hash-object "$up/engine/bitmap/float_bm.cpp")" = f10264ec39c94dbcabfc2e3778257497d6d274e8
    python3 "$root/tools/nx/android/support/adapt-float-bm-runtime.py" "$up/engine/bitmap/float_bm.cpp"
    sha256sum "$up/engine/bitmap/float_bm.cpp" > "$out/adapted-float-bm-sha256.txt"
    test "$(git hash-object "$up/engine/bitmap/float_bm2.cpp")" = 2e113c71733766575623aa190a2e984f23fab927
    test "$(git hash-object "$up/engine/bitmap/tgawriter.cpp")" = d1324fbca0762134f098b69034e036c3b2098041
    python3 "$root/tools/nx/android/support/adapt-tgawriter.py" "$up/engine/bitmap/tgawriter.cpp"
    test "$(git hash-object "$src/public/bitmap/float_bm.h")" = f191a0943cac7d248a9286ca2b93cfac1c36af60
    test "$(git hash-object "$up/engine/public/bitmap/float_bm.h")" = ec538b0c11eb9936d7a6864d890c7bc8594a2318
    # Independently reviewed third-party revision, not a floating submodule checkout.
    mkdir -p "$up/thirdparty"
    git -C "$up/thirdparty" init
    git -C "$up/thirdparty" remote add origin https://github.com/nillerusr/source-thirdparty.git
    git -C "$up/thirdparty" sparse-checkout set --no-cone /stb/stb_dxt.h
    git -C "$up/thirdparty" fetch --depth=1 --filter=blob:none origin 3b2f5275072a0acdbac410f14f750b690b9b4c13
    git -C "$up/thirdparty" checkout --detach FETCH_HEAD
    test "$(git -C "$up/thirdparty" rev-parse HEAD)" = 3b2f5275072a0acdbac410f14f750b690b9b4c13
    test "$(git hash-object "$up/thirdparty/stb/stb_dxt.h")" = 2fa84fa3d1835069e602b518904b7b2d91b7c492
    sha256sum "$up/thirdparty/stb/stb_dxt.h" > "$out/stb-dxt-sha256.txt"
    python3 "$root/tools/nx/android/support/adapt-resample.py" "$up/engine/bitmap/resample.cpp"
    sha256sum "$up/engine/bitmap/resample.cpp" > "$out/adapted-resample-sha256.txt"
    test "$(git hash-object "$src/public/mathlib/compressed_vector.h")" = ad2f95d1de8adfde10047fb15fb120e7f5da2bf1
    test "$(git hash-object "$up/engine/public/mathlib/compressed_vector.h")" = 78233beaeb2c30028673054ba4d12b75bb344a95
    python3 "$root/tools/nx/android/support/adapt-vtf.py" "$up/engine/vtf/vtf.cpp"
    sha256sum "$up/engine/vtf/vtf.cpp" > "$out/adapted-vtf-sha256.txt"
    sha256sum "$up/engine/vtf/"*.h > "$out/donor-extra-header-sha256.txt"
  elif [[ "$side" == donor_dmx ]]; then
    # The loader header differs only in pragma guards. Hidden's datamodel
    # deliberately widens handles; compile against its own interface.
    test "$(git hash-object "$src/public/dmxloader/dmxloader.h")" = 3cebf326503745e19415e86cbfb85a4bf2a9c682
    test "$(git hash-object "$up/engine/public/dmxloader/dmxloader.h")" = 54815ae50ba690c9d161cdef91a369e3eee9b684
    test "$(git hash-object "$src/public/datamodel/idatamodel.h")" = 5ff6bf2cf65714f914a4550d3ab66636ec4e6428
    test "$(git hash-object "$up/engine/public/datamodel/idatamodel.h")" = 16f2c73c32e60b5d18e5c3b17155dbdd490afc66
    test "$(git hash-object "$up/engine/dmxloader/dmxserializationdictionary.h")" = 547aa10b2eb74a218e57fdaaf6515749553bf3ce
    test "$(git hash-object "$up/engine/dmxloader/dmxattribute.cpp")" = 293cce8b14c41708efc2cfd18b5ccfc2b1c6af10
    test "$(git hash-object "$up/engine/dmxloader/dmxelement.cpp")" = 7537590f869fb37a5e37e1a310e8ed4d89bec9d1
    test "$(git hash-object "$up/engine/dmxloader/dmxloader.cpp")" = 2083f3fecced669cae11659bd46bfb663219172b
    test "$(git hash-object "$up/engine/dmxloader/dmxloadertext.cpp")" = d933a3be7330d5c8ec2ffdfefea591833f6dd4f9
    test "$(git hash-object "$up/engine/dmxloader/dmxserializationdictionary.cpp")" = 4e30efaef3aff3b55712728aa8f415fcfdcce50c
    sha256sum "$up/engine/dmxloader/dmxserializationdictionary.h" > "$out/donor-extra-header-sha256.txt"
  elif [[ "$side" == donor_particles_core || "$side" == donor_particles_server ]]; then
    # Hidden's particle layout is newer. Never replace it with donor headers.
    test "$(git hash-object "$src/public/particles/particles.h")" = 3a7977f4993692b5af43995a4c7b96c030b4529a
    test "$(git hash-object "$up/engine/public/particles/particles.h")" = 3fb9dfdf7f16e4d02faf96e22d7840aa1f0d8977
    test "$(git hash-object "$up/engine/particles/particles.cpp")" = 73acbeb0430a7e4de327cbd5a9532109faff3e26
    test "$(git hash-object "$up/engine/particles/addbuiltin_ops.cpp")" = b583b6ab71ad63cd833c5803caed1e18b4624eb2
    test "$(git hash-object "$up/engine/particles/builtin_particle_emitters.cpp")" = 8e1c7286cfeba1376386cf34c6b65734165e6e36
    test "$(git hash-object "$up/engine/particles/builtin_particle_forces.cpp")" = 1495526cec00631181f291e47c0bea6e933d8046
    test "$(git hash-object "$up/engine/particles/builtin_constraints.cpp")" = 5658972e14b1b42709165b97ceb5e85ca74fa8d1
    test "$(git hash-object "$up/engine/particles/builtin_initializers.cpp")" = bdfde7bc949e1025f582b0c02632203429285e69
    test "$(git hash-object "$up/engine/particles/builtin_particle_ops.cpp")" = 0d8acdff42df8a8b7e8753cf45a4a4fed3efb9f8
    test "$(git hash-object "$up/engine/particles/builtin_particle_render_ops.cpp")" = 966b1550988d882b8bfe2beefc35c347d68489d1
    test "$(git hash-object "$up/engine/particles/psheet.h")" = 9614f75c9f548f2c1349f144049908d20a28520c
    test "$(git hash-object "$up/engine/particles/psheet.cpp")" = dfd243b7b3251d5c0d06eca2571df8f068d29c2e
    test "$(git hash-object "$up/engine/particles/particle_sort.cpp")" = ecc5bb82ff43147c12122f52fc7bdf750116d622
    test "$(git hash-object "$up/engine/particles/random_floats.h")" = 8054e3da6a416bf9d73ba143c2a5471b10e03562
    test "$(git hash-object "$up/engine/particles/particles_internal.h")" = c327cbf0eafee5c00e8827e6c299e170fca41370
    sha256sum "$up/engine/particles/"*.h > "$out/donor-extra-header-sha256.txt"
    python3 "$root/tools/nx/android/support/adapt-particles-core.py" "$up/engine/particles/particles.cpp"
    sha256sum "$up/engine/particles/particles.cpp" > "$out/adapted-particles-core-sha256.txt"
    python3 "$root/tools/nx/android/support/adapt-particle-sheet.py" "$up/engine/particles/psheet.cpp"
    sha256sum "$up/engine/particles/psheet.cpp" > "$out/adapted-particle-sheet-sha256.txt"
    python3 "$root/tools/nx/android/support/adapt-particle-sort.py" "$up/engine/particles/particle_sort.cpp" "$up/engine/particles/builtin_particle_render_ops.cpp"
    sha256sum "$up/engine/particles/particle_sort.cpp" "$up/engine/particles/builtin_particle_render_ops.cpp" > "$out/adapted-particle-sort-sha256.txt"
  fi
fi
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
for rel, before, after in [["public/mathlib/vector.h","#ifndef _X360\n// For MMX intrinsics\n#include <xmmintrin.h>\n#endif","#if defined(__ANDROID__) && defined(__aarch64__)\n#include \"sse2neon.h\"\n#elif !defined(_X360)\n// For MMX intrinsics\n#include <xmmintrin.h>\n#endif"],["public/mathlib/mathlib.h","// For MMX intrinsics\n#include <xmmintrin.h>","// For MMX intrinsics (or the ARM64 equivalent).\n#if defined(__ANDROID__) && defined(__aarch64__)\n#include \"sse2neon.h\"\n#else\n#include <xmmintrin.h>\n#endif"],["public/mathlib/mathlib.h","FORCEINLINE int RoundFloatToInt(float f)\n{\n#if defined( PLATFORM_INTEL )","FORCEINLINE int RoundFloatToInt(float f)\n{\n#if defined(__ANDROID__) && defined(__aarch64__)\n\treturn _mm_cvtss_si32(_mm_load_ss(&f));\n#elif defined( PLATFORM_INTEL )"],["public/mathlib/mathlib.h","#else  // !X360\n\t\n#if defined( PLATFORM_WINDOWS_PC64 )","#else  // !X360\n\t\n#if defined(__ANDROID__) && defined(__aarch64__)\n\treturn static_cast<unsigned long>(llrintf(f));\n#elif defined( PLATFORM_WINDOWS_PC64 )"],["public/tier0/platform.h","inline uint64 Plat_Rdtsc()\n{\n#if defined( _X360 )","inline uint64 Plat_Rdtsc()\n{\n#if defined(__ANDROID__) && defined(__aarch64__)\n\t// Pinned wrapper maps CLOCK_MONOTONIC to armGetSystemTick.\n\t// Nanosecond units unchanged; never subtract wall-clock timestamps.\n\tstruct timespec t = {};\n\tif (clock_gettime(CLOCK_MONOTONIC, &t) != 0)\n\t\t__builtin_trap();\n\treturn uint64(t.tv_sec) * 1000000000ULL + t.tv_nsec;\n#elif defined( _X360 )"],["public/tier0/platform.h","#else\n\n\tinline void SetupFPUControlWord()\n\t{\n\t\t__volatile unsigned short int __cw;","#elif defined(__ANDROID__) && defined(__aarch64__)\n\t// ARM has no x87 precision control; retain the Android FP environment.\n\tinline void SetupFPUControlWord() {}\n#else\n\n\tinline void SetupFPUControlWord()\n\t{\n\t\t__volatile unsigned short int __cw;"]]:
    path = root / rel
    text = path.read_text()
    if text.count(before) != 1:
        raise SystemExit(f"{rel}: unexpected architecture anchor")
    path.write_text(text.replace(before, after))
    print(f"Applied ARM64 compatibility: {rel}")
PY
# ARM64 has no supported Pentium 4 performance event backend. Preserve
# the class layout and software timing, but never enable unsupported PME.
python3 - "$src/public/tier0/vprof.h" <<'PY'
import pathlib, sys
path = pathlib.Path(sys.argv[1])
text = path.read_text()
before = "bool UsePME( void )\t\t\t\t\t\t{ return ( m_bPMEInit && m_bPMEEnabled ); }"
after = """bool UsePME( void ) {
#if defined(__ANDROID__) && defined(__aarch64__)
        return false; // unsupported hardware counters, not a measurement
#else
        return ( m_bPMEInit && m_bPMEEnabled );
#endif
    }"""
if text.count(before) != 1:
    raise SystemExit("unexpected VProf hardware availability anchor")
path.write_text(text.replace(before, after))
PY
python3 - "$src/public/saverestoretypes.h" <<'PY'
import pathlib, sys
path = pathlib.Path(sys.argv[1])
text = path.read_text()
for before, after in [["#if !defined( _rotr ) && defined( COMPILER_GCC )\n#include <x86intrin.h>\n#endif","#if !defined( _rotr ) && defined( COMPILER_GCC ) && !(defined(__ANDROID__) && defined(__aarch64__))\n#include <x86intrin.h>\n#endif"],["\twhile ( *pszToken )\n\t\thash = _rotr( hash, 4 ) ^ *pszToken++;","\twhile ( *pszToken )\n#if defined(__ANDROID__) && defined(__aarch64__)\n\t\thash = ((hash >> 4) | (hash << 28)) ^ *pszToken++;\n#else\n\t\thash = _rotr( hash, 4 ) ^ *pszToken++;\n#endif"]]:
    if text.count(before) != 1:
        raise SystemExit("unexpected save/restore hash anchor")
    text = text.replace(before, after)
path.write_text(text)
PY
# The HL2MP header resolves before the similarly named HL2 server header.
# Declare the existing HL2MP server implementation, not a new stub.
python3 - "$src/game/shared/hl2mp/weapon_physcannon.h" <<'PY'
import pathlib, sys
path = pathlib.Path(sys.argv[1])
text = path.read_text()
anchor = "CBaseEntity *PhysCannonGetHeldEntity( CBaseCombatWeapon *pActiveWeapon );"
if text.count(anchor) != 1 or "PhysCannonAccountableForObject" in text:
    raise SystemExit("unexpected HL2MP physcannon declaration anchor")
path.write_text(text.replace(anchor, anchor + "\n\n#if defined(__ANDROID__) && defined(__aarch64__) && !defined(CLIENT_DLL)\nbool PhysCannonAccountableForObject( CBaseCombatWeapon *pPhysCannon, CBaseEntity *pObject );\n#endif"))
PY
# Catch all direct SDK SSE/MMX includes, not just the first header reached.
# Restrict to our first-party source trees; do not shadow NDK headers or
# claim support for AVX instructions. Unsupported intrinsics still fail CI.
python3 - "$src" "$up/original" "$out/simd-include-audit.txt" <<'PY'
import pathlib, re, shutil, sys
root, backup, report = map(pathlib.Path, sys.argv[1:])
pattern = re.compile(r'^([ \t]*#[ \t]*include[ \t]+)[<"](mmintrin|xmmintrin|emmintrin|pmmintrin|tmmintrin|smmintrin|nmmintrin|wmmintrin)\.h[>"]([ \t]*(?://[^\n]*)?)$', re.M)
rows = []
for directory in ("public", "common", "game", "tier1", "mathlib", "vgui2"):
    for path in sorted((root / directory).rglob("*")):
        if not path.is_file() or path.suffix.lower() not in (".h", ".hpp", ".inl", ".c", ".cpp", ".cc"):
            continue
        raw = path.read_bytes()
        # Preserve original bytes and line endings, including legacy encodings.
        text = raw.decode("latin-1")
        rel = path.relative_to(root)
        # Already adapted explicitly; their x86 includes are in guarded else branches.
        if str(rel) in ("public/mathlib/ssemath.h", "public/mathlib/vector.h", "public/mathlib/mathlib.h"):
            continue
        def adapt(match):
            rows.append(f"{rel}:{text.count(chr(10), 0, match.start()) + 1}: {match.group(2)}.h")
            line = match.group(0)
            return '#if defined(__ANDROID__) && defined(__aarch64__)\n#include "sse2neon.h"\n#else\n' + line + '\n#endif'
        changed = pattern.sub(adapt, text)
        if changed != text:
            saved = backup / rel
            if not saved.exists():
                saved.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, saved)
            path.write_bytes(changed.encode("latin-1"))
report.write_text("\n".join(rows) + "\n")
print(report.read_text(), end="")
if not any(row.startswith("public/mathlib/vector4d.h:") for row in rows):
    raise SystemExit("expected vector4d SSE include not found")
PY
# Android offline target has no external desktop MumbleLink POSIX shared-memory
# service. Keep the optional game-system interface, but do not attach to it.
# Do not define USE_SDL solely to expose a new IVEngineClient virtual slot:
# the real Android engine vtable is not yet verified.
if [[ "$side" == client ]]; then
  python3 - "$src" "$up/original" <<'PY'
import pathlib, shutil, sys
root, backup = map(pathlib.Path, sys.argv[1:])
def patch(rel, edits):
    path = root / rel
    saved = backup / rel
    if not saved.exists():
        saved.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, saved)
    text = path.read_bytes().decode("latin-1")
    for old, new in edits:
        if text.count(old) != 1:
            raise SystemExit(f"{rel}: unexpected Android client anchor: {old!r}")
        text = text.replace(old, new)
    path.write_bytes(text.encode("latin-1"))
    print(f"Applied Android client compatibility: {rel}")
patch("game/client/mumble.cpp", [
    ('ConVar sv_mumble_positionalaudio( "sv_mumble_positionalaudio", "1", FCVAR_REPLICATED, "Allows players using Mumble to have support for positional audio." );',
     '#if defined(__ANDROID__) && defined(__aarch64__)\nConVar sv_mumble_positionalaudio( "sv_mumble_positionalaudio", "0", FCVAR_REPLICATED, "External MumbleLink positional audio is unavailable on Android." );\n#else\nConVar sv_mumble_positionalaudio( "sv_mumble_positionalaudio", "1", FCVAR_REPLICATED, "Allows players using Mumble to have support for positional audio." );\n#endif'),
    ('#elif defined( POSIX )\n\tchar memname[256];',
     '#elif defined( POSIX ) && !(defined(__ANDROID__) && defined(__aarch64__))\n\tchar memname[256];'),
    ('#elif defined( POSIX )\n\tif ( g_pMumbleMemory )',
     '#elif defined( POSIX ) && !(defined(__ANDROID__) && defined(__aarch64__))\n\tif ( g_pMumbleMemory )'),
])
patch("game/client/in_mouse.cpp", [
    ('#if !defined( PLATFORM_WINDOWS )\n\t\tint dx, dy;\n\t\tengine->GetMouseDelta( dx, dy, true );',
     '#if !defined( PLATFORM_WINDOWS ) && !(defined(__ANDROID__) && defined(__aarch64__))\n\t\tint dx, dy;\n\t\tengine->GetMouseDelta( dx, dy, true );'),
    ('#if defined( PLATFORM_WINDOWS )\n\t\tint current_posx, current_posy;',
     '#if defined( PLATFORM_WINDOWS ) || (defined(__ANDROID__) && defined(__aarch64__))\n\t\t// Use the existing VGUI cursor-position path for non-raw input.\n\t\t// Raw input still uses IInputSystem::GetRawMouseAccumulators.\n\t\tint current_posx, current_posy;'),
])
PY
fi
# Steam Cloud is unavailable for offline Hidden-NX; preserve the local
# achievement file and all existing gameplay/statistics code. Steam Timeline
# is independently optional and must not register online event listeners.
if [[ "$side" == client || "$side" == server ]]; then
  python3 - "$src" "$up/original" "$side" <<'PY'
import pathlib, shutil, sys
root, backup = map(pathlib.Path, sys.argv[1:3])
side = sys.argv[3]
guard = b" && !(defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN))"
def patch(rel, edits, expected_import=None):
    path = root / rel
    data = path.read_bytes()
    if guard in data:
        raise SystemExit(f"{rel}: offline optional Steam overlay already applied")
    nl = b"\r\n" if b"\r\n" in data else b"\n"
    if expected_import and data.count(expected_import) != 2:
        raise SystemExit(f"{rel}: unexpected Steam Cloud call sites")
    changed = data
    for old, new, expected in edits:
        old, new = old.replace(b"\n", nl), new.replace(b"\n", nl)
        if changed.count(old) != expected:
            raise SystemExit(f"{rel}: unexpected offline optional Steam anchor")
        changed = changed.replace(old, new)
    saved = backup / rel
    if not saved.exists():
        saved.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, saved)
    path.write_bytes(changed)
    print(f"Applied offline optional Steam compatibility: {rel}")
cloud = [b"    if ( bPersistToSteamCloud )\n    {\n#ifndef NO_STEAM",
         b"    if ( m_bPersistToSteamCloud )\n    {\n#ifndef NO_STEAM"]
patch("game/shared/achievementmgr.cpp",
      [(a, a.replace(b"#ifndef NO_STEAM", b"#if !defined(NO_STEAM)" + guard), 1) for a in cloud],
      b"SteamAPI_GetHSteamPipe()")
if side == "client":
    patch("game/client/steamshare.cpp", [
        (b"#if !defined( _X360 ) && !defined( NO_STEAM )",
         b"#if !defined( _X360 ) && !defined( NO_STEAM )" + guard, 1),
        (b"#if !defined( NO_STEAM )", b"#if !defined( NO_STEAM )" + guard, 2),
    ])
PY
fi
# Achievement stat delivery is a Steam-only asynchronous service. Keep
# local state, existing eligibility checks and other achievement logic;
# remove only the paired callback members, construction and definitions.
if [[ "$side" == client || "$side" == server ]]; then
  python3 - "$src" "$up/original" "$side" <<'PY'
import pathlib, shutil, sys
root, backup = map(pathlib.Path, sys.argv[1:3])
old_guard = b"#if !defined(NO_STEAM)"
target_guard = old_guard + b" && !(defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN))"
for rel, anchors in (
    ("game/shared/achievementmgr.h", ("#if !defined(NO_STEAM)\n\tSTEAM_CALLBACK( CAchievementMgr, Steam_OnUserStatsReceived, UserStatsReceived_t, m_CallbackUserStatsReceived );",)),
    ("game/shared/achievementmgr.cpp", ("#if !defined(NO_STEAM)\n, m_CallbackUserStatsReceived( this, &CAchievementMgr::Steam_OnUserStatsReceived ),", "#if !defined(NO_STEAM)\n//-----------------------------------------------------------------------------\n// Purpose: called when stat download is complete")),
):
    path = root / rel
    data = path.read_bytes()
    nl = b"\r\n" if b"\r\n" in data else b"\n"
    changed = data
    for value in anchors:
        anchor = value.encode("ascii").replace(b"\n", nl)
        if changed.count(anchor) != 1:
            raise SystemExit(f"{rel}: unexpected offline achievement callback anchor")
        changed = changed.replace(anchor, anchor.replace(old_guard, target_guard, 1), 1)
    saved = backup / rel
    # The Cloud overlay may already have saved the pristine .cpp.
    if not saved.exists():
        saved.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, saved)
    path.write_bytes(changed)
    print(f"Applied offline achievement stat callback isolation: {rel}")
PY
fi
# Steam invite callbacks are untrusted online inputs; fail closed offline.
# Avatar controls retain their default image path without Steam callbacks.
if [[ "$side" == client ]]; then
  python3 - "$src" "$up/original" <<'PY'
import pathlib, shutil, sys
root, backup = map(pathlib.Path, sys.argv[1:])
for rel, edits in (
    ("game/shared/secure_command_line.h", (
        ("\tSTEAM_CALLBACK( CSecureLaunchSystem, OnNewUrlLaunchParameters, NewUrlLaunchParameters_t );\n\tSTEAM_CALLBACK( CSecureLaunchSystem, OnGameRichPresenceJoinRequested, GameRichPresenceJoinRequested_t );", "#if !(defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN))\n\tSTEAM_CALLBACK( CSecureLaunchSystem, OnNewUrlLaunchParameters, NewUrlLaunchParameters_t );\n\tSTEAM_CALLBACK( CSecureLaunchSystem, OnGameRichPresenceJoinRequested, GameRichPresenceJoinRequested_t );\n#else\n\tvoid OnNewUrlLaunchParameters( NewUrlLaunchParameters_t * );\n\tvoid OnGameRichPresenceJoinRequested( GameRichPresenceJoinRequested_t *pCallback );\n#endif"),
    )),
    ("game/shared/secure_command_line.cpp", (
        ("void CSecureLaunchSystem::OnNewUrlLaunchParameters( NewUrlLaunchParameters_t * )\n{\n\tint nBytes = steamapicontext->SteamApps()->GetLaunchCommandLine( nullptr, 0 );\n\tCUtlString strBuffer;\n\tstrBuffer.SetLength( nBytes );\n\n\tint nBytesWritten = steamapicontext->SteamApps()->GetLaunchCommandLine( strBuffer.GetForModify(), nBytes );\n\tAssert( nBytes == nBytesWritten );\n\t\n\tCSteamID steamIDUnknown( ~0u, steamapicontext->SteamUtils()->GetConnectedUniverse(), k_EAccountTypeIndividual );\n\t( *m_pfnUnsafeCmdLineProcessor )( strBuffer.Get(), nBytesWritten, steamIDUnknown );\n}", "void CSecureLaunchSystem::OnNewUrlLaunchParameters( NewUrlLaunchParameters_t * )\n{\n#if !(defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN))\n\tint nBytes = steamapicontext->SteamApps()->GetLaunchCommandLine( nullptr, 0 );\n\tCUtlString strBuffer;\n\tstrBuffer.SetLength( nBytes );\n\n\tint nBytesWritten = steamapicontext->SteamApps()->GetLaunchCommandLine( strBuffer.GetForModify(), nBytes );\n\tAssert( nBytes == nBytesWritten );\n\t\n\tCSteamID steamIDUnknown( ~0u, steamapicontext->SteamUtils()->GetConnectedUniverse(), k_EAccountTypeIndividual );\n\t( *m_pfnUnsafeCmdLineProcessor )( strBuffer.Get(), nBytesWritten, steamIDUnknown );\n#else\n\t// No Steam-sourced launch commands are accepted in the offline target.\n#endif\n}"),
        ("void CSecureLaunchSystem::OnGameRichPresenceJoinRequested( GameRichPresenceJoinRequested_t *pCallback )\n{\n\tif ( !pCallback || !pCallback->m_rgchConnect[0] )\n\t\treturn;\n\n\tchar const *szConCommand = pCallback->m_rgchConnect;\n\n\t//\n\t// Work around Steam Overlay bug that it doesn't replace %20 characters\n\t//\n\tCFmtStr fmtCommand;\n\tif ( strstr( szConCommand, \"%20\" ) )\n\t{\n\t\tfmtCommand.AppendFormat( \"%s\", szConCommand );\n\t\twhile ( char *pszReplace = strstr( fmtCommand.Access(), \"%20\" ) )\n\t\t{\n\t\t\t*pszReplace = ' ';\n\t\t\tQ_memmove( pszReplace + 1, pszReplace + 3, Q_strlen( pszReplace + 3 ) + 1 );\n\t\t}\n\t\tszConCommand = fmtCommand.Access();\n\t}\n\n\tint nBufferSize = V_strlen( szConCommand ) + 1;\n\n\t( *m_pfnUnsafeCmdLineProcessor )( szConCommand, nBufferSize, pCallback->m_steamIDFriend );\n}", "void CSecureLaunchSystem::OnGameRichPresenceJoinRequested( GameRichPresenceJoinRequested_t *pCallback )\n{\n#if !(defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN))\n\tif ( !pCallback || !pCallback->m_rgchConnect[0] )\n\t\treturn;\n\n\tchar const *szConCommand = pCallback->m_rgchConnect;\n\n\t//\n\t// Work around Steam Overlay bug that it doesn't replace %20 characters\n\t//\n\tCFmtStr fmtCommand;\n\tif ( strstr( szConCommand, \"%20\" ) )\n\t{\n\t\tfmtCommand.AppendFormat( \"%s\", szConCommand );\n\t\twhile ( char *pszReplace = strstr( fmtCommand.Access(), \"%20\" ) )\n\t\t{\n\t\t\t*pszReplace = ' ';\n\t\t\tQ_memmove( pszReplace + 1, pszReplace + 3, Q_strlen( pszReplace + 3 ) + 1 );\n\t\t}\n\t\tszConCommand = fmtCommand.Access();\n\t}\n\n\tint nBufferSize = V_strlen( szConCommand ) + 1;\n\n\t( *m_pfnUnsafeCmdLineProcessor )( szConCommand, nBufferSize, pCallback->m_steamIDFriend );\n#else\n\t// No Steam-sourced launch commands are accepted in the offline target.\n#endif\n}"),
    )),
    ("game/client/vgui_avatarimage.h", (
        ("\tCCallback<CAvatarImage, PersonaStateChange_t, false> m_sPersonaStateChangedCallback;", "#if !(defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN))\n\tCCallback<CAvatarImage, PersonaStateChange_t, false> m_sPersonaStateChangedCallback;\n#endif"),
    )),
    ("game/client/vgui_avatarimage.cpp", (
        (": m_sPersonaStateChangedCallback( this, &CAvatarImage::OnPersonaStateChanged )", "#if !(defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN))\n: m_sPersonaStateChangedCallback( this, &CAvatarImage::OnPersonaStateChanged )\n#endif"),
        ("\tm_sPersonaStateChangedCallback.Unregister();", "#if !(defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN))\n\tm_sPersonaStateChangedCallback.Unregister();\n#endif"),
        ("bool CAvatarImage::SetAvatarSteamID( CSteamID steamIDUser, EAvatarSize avatarSize /*= k_EAvatarSize32x32 */ )\n{\n\tClearAvatarSteamID();\n\n\tm_SteamID = steamIDUser;\n\t// misyl: We determine this in UpdateAvatarImageSize.\n\t//m_AvatarSize = avatarSize;\n\tm_bLoadPending = true;\n\n\tm_sPersonaStateChangedCallback.Register( this, &CAvatarImage::OnPersonaStateChanged );\n\n\tif ( m_bSetDesiredSize )\n\t{\n\t\tLoadAvatarImage();\n\t}\n\tUpdateFriendStatus();\n\n\treturn m_bValid;\n}", "bool CAvatarImage::SetAvatarSteamID( CSteamID steamIDUser, EAvatarSize avatarSize /*= k_EAvatarSize32x32 */ )\n{\n#if !(defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN))\n\tClearAvatarSteamID();\n\n\tm_SteamID = steamIDUser;\n\t// misyl: We determine this in UpdateAvatarImageSize.\n\t//m_AvatarSize = avatarSize;\n\tm_bLoadPending = true;\n\n\tm_sPersonaStateChangedCallback.Register( this, &CAvatarImage::OnPersonaStateChanged );\n\n\tif ( m_bSetDesiredSize )\n\t{\n\t\tLoadAvatarImage();\n\t}\n\tUpdateFriendStatus();\n\n\treturn m_bValid;\n#else\n\tClearAvatarSteamID();\n\treturn false;\n#endif\n}"),
        ("void CAvatarImage::OnPersonaStateChanged( PersonaStateChange_t *info )\n{\n\tif ( ( info->m_ulSteamID == m_SteamID.ConvertToUint64() ) && ( info->m_nChangeFlags & k_EPersonaChangeAvatar ) )\n\t{\n\t\t// Mark us as invalid.\n\t\tm_bValid = false;\n\t\tm_bLoadPending = true;\n\n\t\t// Poll\n\t\tUpdateAvatarImageSize();\n\t\tLoadAvatarImage();\n\t}\n}", "void CAvatarImage::OnPersonaStateChanged( PersonaStateChange_t *info )\n{\n#if !(defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN))\n\tif ( ( info->m_ulSteamID == m_SteamID.ConvertToUint64() ) && ( info->m_nChangeFlags & k_EPersonaChangeAvatar ) )\n\t{\n\t\t// Mark us as invalid.\n\t\tm_bValid = false;\n\t\tm_bLoadPending = true;\n\n\t\t// Poll\n\t\tUpdateAvatarImageSize();\n\t\tLoadAvatarImage();\n\t}\n#else\n\t// No persona callback is registered in the offline target.\n#endif\n}"),
        ("void CAvatarImage::LoadAvatarImage()\n{\n\tUpdateAvatarImageSize();\n\n#ifdef CSS_PERF_TEST\n\treturn;\n#endif\n\t// attempt to retrieve the avatar image from Steam\n\tif ( m_bLoadPending && steamapicontext->SteamFriends() && steamapicontext->SteamUtils() && gpGlobals->curtime >= m_fNextLoadTime )\n\t{\n\t\tif ( !steamapicontext->SteamFriends()->RequestUserInformation( m_SteamID, false ) )\n\t\t{\n\t\t\tint iAvatar = 0;\n\t\t\tswitch( m_AvatarSize )\n\t\t\t{\n\t\t\t\tcase k_EAvatarSize32x32: \n\t\t\t\t\tiAvatar = steamapicontext->SteamFriends()->GetSmallFriendAvatar( m_SteamID );\n\t\t\t\t\tbreak;\n\t\t\t\tcase k_EAvatarSize64x64: \n\t\t\t\t\tiAvatar = steamapicontext->SteamFriends()->GetMediumFriendAvatar( m_SteamID );\n\t\t\t\t\tbreak;\n\t\t\t\tcase k_EAvatarSize184x184: \n\t\t\t\t\tiAvatar = steamapicontext->SteamFriends()->GetLargeFriendAvatar( m_SteamID );\n\t\t\t\t\tbreak;\n\t\t\t}\n\n\t\t\t//Msg( \"Got avatar %d for SteamID %llud (%s)\\n\", iAvatar, m_SteamID.ConvertToUint64(), steamapicontext->SteamFriends()->GetFriendPersonaName( m_SteamID ) );\n\n\t\t\tif ( iAvatar > 0 ) // if its zero, user doesn't have an avatar.  If -1, Steam is telling us that it's fetching it\n\t\t\t{\n\t\t\t\tuint32 wide = 0, tall = 0;\n\t\t\t\tif ( steamapicontext->SteamUtils()->GetImageSize( iAvatar, &wide, &tall ) && wide > 0 && tall > 0 )\n\t\t\t\t{\n\t\t\t\t\tint destBufferSize = wide * tall * 4;\n\t\t\t\t\tbyte *rgbDest = (byte*)stackalloc( destBufferSize );\n\t\t\t\t\tif ( steamapicontext->SteamUtils()->GetImageRGBA( iAvatar, rgbDest, destBufferSize ) )\n\t\t\t\t\t\tInitFromRGBA( iAvatar, rgbDest, wide, tall );\n\t\t\t\t\t\n\t\t\t\t\tstackfree( rgbDest );\n\t\t\t\t}\n\t\t\t}\n\t\t}\n\n\t\tif ( m_bValid )\n\t\t{\n\t\t\t// if we have a valid image, don't attempt to load it again\n\t\t\tm_bLoadPending = false;\n\t\t}\n\t\telse\n\t\t{\n\t\t\t// otherwise schedule another attempt to retrieve the image\n\t\t\tm_fNextLoadTime = gpGlobals->curtime + 1.0f;\n\t\t}\n\t}\n}", "void CAvatarImage::LoadAvatarImage()\n{\n#if !(defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN))\n\tUpdateAvatarImageSize();\n\n#ifdef CSS_PERF_TEST\n\treturn;\n#endif\n\t// attempt to retrieve the avatar image from Steam\n\tif ( m_bLoadPending && steamapicontext->SteamFriends() && steamapicontext->SteamUtils() && gpGlobals->curtime >= m_fNextLoadTime )\n\t{\n\t\tif ( !steamapicontext->SteamFriends()->RequestUserInformation( m_SteamID, false ) )\n\t\t{\n\t\t\tint iAvatar = 0;\n\t\t\tswitch( m_AvatarSize )\n\t\t\t{\n\t\t\t\tcase k_EAvatarSize32x32: \n\t\t\t\t\tiAvatar = steamapicontext->SteamFriends()->GetSmallFriendAvatar( m_SteamID );\n\t\t\t\t\tbreak;\n\t\t\t\tcase k_EAvatarSize64x64: \n\t\t\t\t\tiAvatar = steamapicontext->SteamFriends()->GetMediumFriendAvatar( m_SteamID );\n\t\t\t\t\tbreak;\n\t\t\t\tcase k_EAvatarSize184x184: \n\t\t\t\t\tiAvatar = steamapicontext->SteamFriends()->GetLargeFriendAvatar( m_SteamID );\n\t\t\t\t\tbreak;\n\t\t\t}\n\n\t\t\t//Msg( \"Got avatar %d for SteamID %llud (%s)\\n\", iAvatar, m_SteamID.ConvertToUint64(), steamapicontext->SteamFriends()->GetFriendPersonaName( m_SteamID ) );\n\n\t\t\tif ( iAvatar > 0 ) // if its zero, user doesn't have an avatar.  If -1, Steam is telling us that it's fetching it\n\t\t\t{\n\t\t\t\tuint32 wide = 0, tall = 0;\n\t\t\t\tif ( steamapicontext->SteamUtils()->GetImageSize( iAvatar, &wide, &tall ) && wide > 0 && tall > 0 )\n\t\t\t\t{\n\t\t\t\t\tint destBufferSize = wide * tall * 4;\n\t\t\t\t\tbyte *rgbDest = (byte*)stackalloc( destBufferSize );\n\t\t\t\t\tif ( steamapicontext->SteamUtils()->GetImageRGBA( iAvatar, rgbDest, destBufferSize ) )\n\t\t\t\t\t\tInitFromRGBA( iAvatar, rgbDest, wide, tall );\n\t\t\t\t\t\n\t\t\t\t\tstackfree( rgbDest );\n\t\t\t\t}\n\t\t\t}\n\t\t}\n\n\t\tif ( m_bValid )\n\t\t{\n\t\t\t// if we have a valid image, don't attempt to load it again\n\t\t\tm_bLoadPending = false;\n\t\t}\n\t\telse\n\t\t{\n\t\t\t// otherwise schedule another attempt to retrieve the image\n\t\t\tm_fNextLoadTime = gpGlobals->curtime + 1.0f;\n\t\t}\n\t}\n#else\n\tm_bLoadPending = false;\n#endif\n}"),
        ("void CAvatarImage::UpdateFriendStatus( void )\n{\n\tif ( !m_SteamID.IsValid() )\n\t\treturn;\n\n\tif ( steamapicontext->SteamFriends() && steamapicontext->SteamUtils() )\n\t\tm_bFriend = steamapicontext->SteamFriends()->HasFriend( m_SteamID, k_EFriendFlagImmediate );\n}", "void CAvatarImage::UpdateFriendStatus( void )\n{\n#if !(defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN))\n\tif ( !m_SteamID.IsValid() )\n\t\treturn;\n\n\tif ( steamapicontext->SteamFriends() && steamapicontext->SteamUtils() )\n\t\tm_bFriend = steamapicontext->SteamFriends()->HasFriend( m_SteamID, k_EFriendFlagImmediate );\n#else\n\tm_bFriend = false;\n#endif\n}"),
    )),
):
    path = root / rel
    data = path.read_bytes()
    nl = b"\r\n" if b"\r\n" in data else b"\n"
    if b"// No Steam-sourced launch commands are accepted in the offline target." in data or b"#if !(defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN))" in data:
        raise SystemExit(f"{rel}: offline client callback overlay already applied")
    changed = data
    for old, new in edits:
        old = old.encode("latin-1").replace(b"\n", nl)
        new = new.encode("latin-1").replace(b"\n", nl)
        if changed.count(old) != 1:
            raise SystemExit(f"{rel}: unexpected offline client callback anchor")
        changed = changed.replace(old, new, 1)
    saved = backup / rel
    if not saved.exists():
        saved.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, saved)
    path.write_bytes(changed)
    print(f"Applied offline client callback isolation: {rel}")
PY
fi
# Text filters must consult the existing client context, not initialize a
# second Steam SDK interface. Keep filtering if available and the original
# null-interface fallback (including Unicode conversion).
if [[ "$side" == client ]]; then
  python3 - "$src" "$up/original" <<'PY'
import pathlib, shutil, sys
root, backup = map(pathlib.Path, sys.argv[1:])
rel = "game/shared/util_shared.cpp"
path = root / rel
data = path.read_bytes()
nl = b"\r\n" if b"\r\n" in data else b"\n"
def lines(value):
    return value.encode("ascii").replace(b"\n", nl)
start = lines("#ifdef CLIENT_DLL\nchar *UTIL_GetFilteredPlayerName( int iPlayerIndex, char *pszName )")
end = lines("#endif // CLIENT_DLL\n\nchar* ReadAndAllocStringValue")
if data.count(start) != 1 or data.count(end) != 1 or b"GetTextFilterSteamUtils" in data:
    raise SystemExit("unexpected offline text filtering scope")
i = data.index(start)
j = data.index(end, i)
body = data[i:j]
old_if = b"\tif ( SteamUtils() )"
old_call = b"SteamUtils()->FilterText("
if body.count(old_if) != 3 or body.count(old_call) != 3:
    raise SystemExit("unexpected offline text filtering call sites")
body = body.replace(start, lines("#ifdef CLIENT_DLL\n// Use the existing game context, rather than an independent Steam SDK lookup.\n// On the offline target this may be null; the existing fallback stays intact.\nstatic ISteamUtils *GetTextFilterSteamUtils()\n{\n#if defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN)\n\treturn steamapicontext ? steamapicontext->SteamUtils() : NULL;\n#else\n\treturn SteamUtils();\n#endif\n}\n\nchar *UTIL_GetFilteredPlayerName( int iPlayerIndex, char *pszName )"), 1)
body = body.replace(old_if, lines("\tISteamUtils *pTextFilter = GetTextFilterSteamUtils();\n\tif ( pTextFilter )"))
body = body.replace(old_call, b"pTextFilter->FilterText(")
changed = data[:i] + body + data[j:]
saved = backup / rel
if not saved.exists():
    saved.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(path, saved)
path.write_bytes(changed)
print("Applied client context text filtering compatibility")
PY
fi
# The offline Hidden client must not initialize or register logon callbacks
# against the desktop Steam SDK. Scope to CClientSteamContext, not NO_STEAM
# globally: other game/engine Steam consumers remain subject to ABI review.
if [[ "$side" == client ]]; then
  python3 - "$src" "$up/original" <<'PY'
import pathlib, shutil, sys
root, backup = map(pathlib.Path, sys.argv[1:])
guard = b" && !(defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN))"
for rel, compact, spaced in (
    ("game/client/clientsteamcontext.h", 1, 0),
    ("game/client/clientsteamcontext.cpp", 2, 2),
):
    path = root / rel
    data = path.read_bytes()
    newline = b"\r\n" if b"\r\n" in data else b"\n"
    def lines(value):
        return value.encode("ascii").replace(b"\n", newline)
    changed = data
    if guard in data:
        raise SystemExit("offline Steam context overlay already applied")
    for anchor, expected in ((b"#if !defined(NO_STEAM)", compact),
                             (b"#if !defined( NO_STEAM )", spaced)):
        if changed.count(anchor) != expected:
            raise SystemExit(f"{rel}: unexpected offline Steam context guard")
        changed = changed.replace(anchor, anchor + guard)
    if rel.endswith(".cpp"):
        # Keep a well-defined disconnected identity and retain delegate API.
        old = lines("\tm_nAppID = 0;")
        if changed.count(old) != 1:
            raise SystemExit("unexpected Steam context identity initializer")
        changed = changed.replace(old, old + lines("\n\tm_nUniverse = k_EUniverseInvalid;"))
        # UpdateLoggedOnState is private; no Steam calls in offline builds,
        # including any future internal caller of the method.
        old = lines("void CClientSteamContext::UpdateLoggedOnState()\n{")
        end = lines("}\n\n#if !defined(NO_STEAM)") + guard
        if changed.count(old) != 1 or changed.count(end) != 1:
            raise SystemExit("unexpected Steam context update anchor")
        changed = changed.replace(old, old + lines("\n#if !(defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN))"))
        changed = changed.replace(end, lines("#else\n\tm_bLoggedOn = false;\n#endif\n") + end)
    saved = backup / rel
    if not saved.exists():
        saved.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, saved)
    path.write_bytes(changed)
    print(f"Applied offline client Steam context: {rel}")
PY
fi
# The only private particle pool creation is TF_CLIENT_DLL/IsX360.
# Hidden-NX retains the shared parallel processor; it never owns those pools.
if [[ "$side" == client ]]; then
  python3 - "$src" "$up/original" <<'PY'
import pathlib, shutil, sys
root, backup = map(pathlib.Path, sys.argv[1:])
rel = "game/client/particlemgr.cpp"
path = root / rel
data = path.read_bytes()
newline = b"\r\n" if b"\r\n" in data else b"\n"
def lines(value):
    return value.encode("ascii").replace(b"\n", newline)
creation = lines("#ifdef TF_CLIENT_DLL\n\tif ( IsX360() )")
old = lines("\tif ( m_pThreadPool[0] )\n\t{\n\t\tm_pThreadPool[0]->Stop();\n\t\tDestroyThreadPool( m_pThreadPool[0] );\n\t\tm_pThreadPool[0] = NULL;\n\t}\n\tif ( m_pThreadPool[1] )\n\t{\n\t\tm_pThreadPool[1]->Stop();\n\t\tDestroyThreadPool( m_pThreadPool[1] );\n\t\tm_pThreadPool[1] = NULL;\n\t}")
if b"Hidden never creates the Xbox TF private pools." in data or data.count(creation) != 1 or data.count(old) != 1:
    raise SystemExit("unexpected private particle pool ownership anchor")
if data.count(b"CreateThreadPool()") != 2 or data.count(b"DestroyThreadPool(") != 2:
    raise SystemExit("additional private particle pool lifecycle requires review")
if data.count(b"m_pThreadPool[0] = 0;") != 1 or data.count(b"m_pThreadPool[1] = 0;") != 1:
    raise SystemExit("private particle pool initialization changed")
new = lines("#if !(defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN) && !defined(TF_CLIENT_DLL))\n") + old + lines("\n#else\n\t// Hidden never creates the Xbox TF private pools. The shared pool is engine-owned.\n\tAssert( !m_pThreadPool[0] && !m_pThreadPool[1] );\n#endif")
saved = backup / rel
if not saved.exists():
    saved.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(path, saved)
path.write_bytes(data.replace(old, new, 1))
print("Applied Hidden-NX private particle pool teardown isolation")
PY
fi
# Offline listen-server gameplay does not require Steam identity, authentication
# or stats. Retain the real context objects (zeroed by their constructors),
# shutdown/level transitions, and all engine-owned services.
if [[ "$side" == server ]]; then
  python3 - "$src" "$up/original" <<'PY'
import pathlib, shutil, sys
root, backup = map(pathlib.Path, sys.argv[1:])
rel = "game/server/gameinterface.cpp"
path = root / rel
data = path.read_bytes()
nl = b"\r\n" if b"\r\n" in data else b"\n"
guard = b" && !(defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN))"
def lines(value):
    return value.encode("ascii").replace(b"\n", nl)
init = lines("#ifndef _X360\n\ts_SteamAPIContext.Init();\n\ts_SteamGameServerAPIContext.Init();\n#endif")
activated = lines("void CServerGameDLL::GameServerSteamAPIActivated( void )\n{\n#ifndef NO_STEAM")
if guard in data or data.count(init) != 1 or data.count(activated) != 1:
    raise SystemExit("unexpected offline server Steam context anchor")
changed = data.replace(init, init.replace(b"#ifndef _X360", b"#if !defined(_X360)" + guard))
changed = changed.replace(activated, activated.replace(b"#ifndef NO_STEAM", b"#if !defined(NO_STEAM)" + guard))
saved = backup / rel
if not saved.exists():
    saved.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(path, saved)
path.write_bytes(changed)
print("Applied offline server Steam context activation isolation")
PY
fi
# Hidden-NX 1.0 is an offline game, not a Source VCR recording/playback
# target. Scope this to the three audited server TUs; do not define NO_VCR
# globally (its calendar fallback returns invalid zeroed dates).
if [[ "$side" == server ]]; then
  python3 - "$src" "$up/original" <<'PY'
import pathlib, shutil, sys
root, backup = map(pathlib.Path, sys.argv[1:])
for rel, old, new, expected in (
    ("game/server/ai_basenpc.cpp", b" && VCRGetMode() == VCR_Disabled", b" /* Hidden-NX: offline, no VCR replay */", 2),
    ("game/server/physics_main.cpp", b"if ( VCRGetMode() != VCR_Disabled )\n\t\tthinkLimit = 0;", b"// Hidden-NX offline: preserve the configured physics think limit.", 1),
    ("game/server/vscript_server.cpp",
     b"\ttm timeValue;\n\tVCRHook_LocalTime( &timeValue ); \t// Calls time and gives you localtime's result.",
     b"\ttm timeValue = {};\n\tconst time_t now = time( NULL );\n\tif ( now == time_t(-1) || !Plat_localtime( &now, &timeValue ) )\n\t\treturn; // No valid calendar value; leave the script table untouched.\n\t// Hidden-NX offline calendar (no VCR replay).",
     1),
):
    path = root / rel
    data = path.read_bytes()
    # Normalize CRLF only in the anchor, preserving original source bytes.
    if b"\r\n" in data:
        old, new = old.replace(b"\n", b"\r\n"), new.replace(b"\n", b"\r\n")
    if data.count(old) != expected:
        raise SystemExit(f"{rel}: unexpected offline VCR anchor")
    saved = backup / rel
    if not saved.exists():
        saved.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, saved)
    changed = data.replace(old, new)
    # Exact reviewed call sites only. Additional calls require a fresh audit.
    if b"VCRGetMode()" in changed or b"VCRHook_LocalTime(" in changed:
        raise SystemExit(f"{rel}: additional VCR call requires review")
    path.write_bytes(changed)
    print(f"Applied offline VCR compatibility: {rel}")
PY
fi
# Offline Steam HTML is not a usable browser on Switch. Apply its header
# and implementation in ALL compile lanes, including support archives that
# remove HIDDEN, so the locally built C++ class layout remains consistent.
python3 - "$src" "$up/original" <<'PY'
import pathlib, re, shutil, sys
root, backup = map(pathlib.Path, sys.argv[1:])
guard = "#if !(defined(__ANDROID__) && defined(__aarch64__))"
def patch(rel, transform):
    path = root / rel
    raw = path.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    original = raw.decode("latin-1").replace("\r\n", "\n")
    def once(old, new, text):
        if text.count(old) != 1:
            raise SystemExit(f"{rel}: unexpected offline HTML anchor: {old[:100]!r}")
        return text.replace(old, new, 1)
    changed = transform(original, once)
    if changed == original:
        raise SystemExit(f"{rel}: offline HTML overlay did not change source")
    saved = backup / rel
    if not saved.exists():
        saved.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, saved)
    path.write_bytes(changed.replace("\n", nl).encode("latin-1"))
    print(f"Applied offline HTML compatibility: {rel}")
def header(text, once):
    pattern = r"^\tSTEAM_CALLBACK\( HTML, (\w+), (\w+), (\w+) \);$"
    matches = list(re.finditer(pattern, text, re.M))
    if len(matches) != 21 or guard in text:
        raise SystemExit("unexpected offline HTML callback declarations")
    old = "\n".join(m.group(0) for m in matches)
    plain = "\n".join("\tvoid " + m.group(1) + "( " + m.group(2) + " *pCallback );" for m in matches)
    text = once(old, guard + "\n" + old + "\n#else\n" + plain + "\n#endif", text)
    old = "\tCCallResult< HTML, HTML_BrowserReady_t > m_SteamCallResultBrowserReady;"
    return once(old, guard + "\n" + old + "\n#endif", text)
def implementation(text, once):
    old = "HTML::HTML(Panel *parent, const char *name, bool allowJavaScript, bool bPopupWindow) : Panel(parent, name), \nm_NeedsPaint( this, &HTML::BrowserNeedsPaint ),\nm_StartRequest( this, &HTML::BrowserStartRequest ),\nm_URLChanged( this, &HTML::BrowserURLChanged ),\nm_FinishedRequest( this, &HTML::BrowserFinishedRequest ),\nm_LinkInNewTab( this, &HTML::BrowserOpenNewTab ),\nm_ChangeTitle( this, &HTML::BrowserSetHTMLTitle ),\nm_NewWindow( this, &HTML::BrowserPopupHTMLWindow ),\nm_FileLoadDialog( this, &HTML::BrowserFileLoadDialog ),\nm_SearchResults( this, &HTML::BrowserSearchResults ),\nm_CloseBrowser( this, &HTML::BrowserClose ),\nm_HorizScroll( this, &HTML::BrowserHorizontalScrollBarSizeResponse ),\nm_VertScroll( this, &HTML::BrowserVerticalScrollBarSizeResponse ),\nm_LinkAtPosResp( this, &HTML::BrowserLinkAtPositionResponse ),\nm_JSAlert( this, &HTML::BrowserJSAlert ),\nm_JSConfirm( this, &HTML::BrowserJSConfirm ),\nm_CanGoBackForward( this, &HTML::BrowserCanGoBackandForward ),\nm_SetCursor( this, &HTML::BrowserSetCursor ),\nm_StatusText( this, &HTML::BrowserStatusText ),\nm_ShowTooltip( this, &HTML::BrowserShowToolTip ),\nm_UpdateTooltip( this, &HTML::BrowserUpdateToolTip ),\nm_HideTooltip( this, &HTML::BrowserHideToolTip )\n{"
    prefix, rest = old.split(", \n", 1)
    text = once(old, prefix + "\n" + guard + "\n,\n" + rest[:-2] + "\n#endif\n{", text)
    old = "\tm_SteamAPIContext.Init();\n\tif ( m_SteamAPIContext.SteamHTMLSurface() )\n\t{\n\t\tm_SteamAPIContext.SteamHTMLSurface()->Init();\n\t\tSteamAPICall_t hSteamAPICall = m_SteamAPIContext.SteamHTMLSurface()->CreateBrowser( surface()->GetWebkitHTMLUserAgentString(), NULL );\n\t\tm_SteamCallResultBrowserReady.Set( hSteamAPICall, this, &HTML::OnBrowserReady );\n\t}\n\telse\n\t{\n\t\tWarning(\"Unable to access SteamHTMLSurface\");\n\t}"
    text = once(old, guard + "\n" + old + "\n#else\n\tWarning(\"Steam HTML browser unavailable on Hidden-NX\\n\");\n#endif", text)
    old = "void HTML::PostURL(const char *URL, const char *pchPostData, bool force)\n{"
    text = once(old, old + "\n#if defined(__ANDROID__) && defined(__aarch64__)\n\t// No browser will become ready; do not enqueue a request.\n\treturn;\n#endif", text)
    for name in ("StopLoading", "Refresh"):
        old = "bool HTML::" + name + "()\n{"
        text = once(old, old + "\n#if defined(__ANDROID__) && defined(__aarch64__)\n\treturn false;\n#endif", text)
    return text
def motd(text, once):
    old = "\tif ( ( bAllowUserToDisable && cl_disablehtmlmotd.GetBool() ) || !mode->IsHTMLInfoPanelAllowed() )"
    new = "\tif ( ( bAllowUserToDisable && cl_disablehtmlmotd.GetBool() ) || !mode->IsHTMLInfoPanelAllowed()\n#if defined(__ANDROID__) && defined(__aarch64__)\n\t\t|| !m_pHTMLMessage->SteamHTMLSurface()\n#endif\n\t)"
    text = once(old, new, text)
    old = "\t\t// User has disabled HTML TextWindows. Show the fallback as text only."
    return once(old, old + "\n#if defined(__ANDROID__) && defined(__aarch64__)\n\t\tm_pHTMLMessage->SetVisible( false );\n\t\tm_bShownURL = false;\n\t\tShowText( \"HTML content is unavailable in Hidden-NX.\" );\n#endif", text)
patch("public/vgui_controls/HTML.h", header)
patch("vgui2/vgui_controls/HTML.cpp", implementation)
patch("game/client/game_controls/vguitextwindow.cpp", motd)
PY
# Apply only support-library fixes; all modified SDK sources are restored.
if [[ "$coverage" == support ]]; then
  python3 "$root/tools/nx/android/support/overlay.py" "$src" "$up/original" "$side"
  if [[ "$side" == scratchalloc_nx ]]; then
    c++ -std=c++17 -O1 -g -Wall -Wextra -Werror -pthread -fsanitize=address,undefined -fno-sanitize-recover=all "$root/tools/nx/android/support/test-scratchalloc.cpp" -o "$up/test-scratchalloc"
    "$up/test-scratchalloc" | tee "$out/scratchalloc-regression.txt"
  fi
  if [[ "$side" == platformclock_nx ]]; then
    c++ -std=c++17 -O2 -Wall -Wextra -Werror -pthread -fsanitize=undefined -fno-sanitize-recover=all -DHIDDEN_NX_CPU_MONITORING_HOST_TEST "$root/tools/nx/android/support/test-platformclock.cpp" "$src/tier0/cpumonitoring_nx.cpp" -o "$up/test-platformclock"
    "$up/test-platformclock" | tee "$out/platformclock-regression.txt"
  fi
  if [[ "$side" == tier1 ]]; then
    # Host regression exercises the same header compiled into Tier1 below.
    c++ -std=c++17 -Wall -Wextra -Werror "$root/tools/nx/android/support/test-ucs2.cpp" -o "$up/test-ucs2"
    "$up/test-ucs2" | tee "$out/ucs2-regression.txt"
  fi
fi
set -- -std=gnu++17 -O1 -g -fPIC -fsigned-char -fvisibility=hidden -Wno-narrowing -ferror-limit=40 \
  -DPLATFORM_64BITS=1 -DLINUX=1 -D_LINUX=1 -DPOSIX=1 -D_POSIX=1 -DGNUC=1 -DCOMPILER_GCC=1 \
  -DNDEBUG -DHL2MP -DHIDDEN -DNEXT_BOT -DVECTOR -DINCLUDED_STEAM2_USERID_STRUCTS \
  -DVERSION_SAFE_STEAM_API_INTERFACES -DDISABLE_STEAM=1 -D_DLL_EXT=.so \
  -I"$up/engine/common" -I"$src/common" -I"$src/public" -I"$src/public/tier0" -I"$src/public/tier1" \
  -I"$src/public/tier2" -I"$src/public/vstdlib" -I"$src/game/shared" -I"$src/game/shared/hidden" \
  -I"$src/game/shared/hl2" -I"$src/game/shared/hl2mp" -I"$src/game/shared/econ" \
  -I"$src/thirdparty/protobuf-2.6.1/src" -I"$src/utils/common"
case "$side" in
tier1|mathlib|vgui_controls|matsys_controls|datatables|choreoobjects|jigglebones_client|donor_tier2|donor_tier3|p4helpers_nx|donor_imageformat|threadfastmutex_nx|threadlocal_nx|threadspinrwlock_nx|threadrwlock_nx|threadevent_nx|workerprotocol_nx|threadlifecycle_nx|donor_random|platformclock_nx|scratchalloc_nx|donor_vprof|donor_dmx|donor_particles_core|donor_particles_server|donor_vtf)
  [[ "$coverage" == support ]]
  # Support libraries are built without client/server game-specific defines.
  args=()
  for arg in "$@"; do
    case "$arg" in -DHL2MP|-DHIDDEN|-DNEXT_BOT|-DVECTOR|-DINCLUDED_STEAM2_USERID_STRUCTS|-DVERSION_SAFE_STEAM_API_INTERFACES) ;; *) args+=("$arg");; esac
  done
  set -- "${args[@]}" -DTIER1_STATIC_LIB=1 -I"$root/tools/nx/android/support" -I"$src" -I"$src/mathlib" -I"$src/public/mathlib" -I"$src/thirdparty" -I"$src/vgui2/include" -I"$src/vgui2/controls"
  if [[ "$side" == mathlib ]]; then set -- "$@" -DMATHLIB_LIB=1; fi
  if [[ "$side" == donor_dmx ]]; then set -- "$@" -DDMXLOADER_LIB=1; fi
  if [[ "$side" == donor_vtf ]]; then set -- "$@" -I"$up/thirdparty/stb"; fi
  if [[ "$side" == donor_particles_server ]]; then set -- "$@" -DSWDS; fi
  # Isolate exception-free profiler candidate; do not change game-wide flags.
  if [[ "$side" == donor_vprof ]]; then set -- "$@" -fno-exceptions; fi
  if [[ "$side" == jigglebones_client ]]; then
    # Preserve the existing client debug controls as well as real simulation.
    set -- "$@" -DCLIENT_DLL -DHL2_CLIENT_DLL -DNO_STRING_T -I"$src/game/client" -I"$src/game/client/hl2" -I"$src/game/client/hl2mp"
  fi
  units="$(cat "$root/tools/nx/android/support/$side.txt")"
  test -n "$units"
  printf '%s\n' $units > "$out/support-source-list.txt"
  ;;
client)
  set -- "$@" -DCLIENT_DLL -DHL2_CLIENT_DLL -DNO_STRING_T \
    -I"$src/game/client" -I"$src/game/client/hidden" -I"$src/game/client/hl2" -I"$src/game/client/hl2/elements" \
    -I"$src/game/client/hl2mp" -I"$src/game/client/hl2mp/ui" -I"$src/game/client/game_controls" \
    -I"$src/vgui2/include" -I"$src/vgui2/controls"
  units="game/shared/hidden/hidden_cvars.cpp game/client/hidden/c_hidden_player.cpp game/client/hidden/hidden_gameui.cpp game/shared/hidden/hidden_gamerules.cpp game/client/cdll_client_int.cpp game/client/in_mouse.cpp game/client/mumble.cpp"
  ;;
server)
  set -- "$@" -DGAME_DLL -DHL2_DLL -DSWDS -I"$src/game/server" -I"$src/game/server/hidden" \
    -I"$src/game/server/hl2" -I"$src/game/server/hl2mp" -I"$src/game/server/NextBot"
  units="game/shared/hidden/hidden_cvars.cpp game/server/hidden/hidden_player.cpp game/server/hidden/bot/hidden_nbot.cpp game/server/hidden/bot/hidden_nbot_behavior.cpp game/shared/hidden/hidden_gamerules.cpp game/server/gameinterface.cpp"
  ;;
*) exit 2;;
esac
if [[ "$coverage" == full ]]; then
  [[ "$shard" =~ ^[0-9]+$ && "$shards" =~ ^[1-9][0-9]*$ ]]
  (( shard < shards ))
  python3 "$root/tools/nx/android/inventory-game-vpc.py" "$src" "$side" > "$out/full-source-list.txt"
  awk -v i="$shard" -v n="$shards" '(NR-1)%n==i' "$out/full-source-list.txt" > "$out/shard-source-list.txt"
  test -s "$out/shard-source-list.txt"
  units="$(cat "$out/shard-source-list.txt")"
  if [[ "$side" == server ]]; then
    mkdir -p "$out/generated"
    for name in vscript_server spawn_helper; do
      python3 "$src/devtools/bin/texttoarray.py" "$src/game/server/$name.nut" "g_Script_$name" > "$out/generated/${name}_nut.h"
    done
    set -- "$@" -I"$out/generated"
  fi
elif [[ "$coverage" != probe && "$coverage" != support ]]; then
  exit 2
fi
printf '%s\n' "$@" > "$out/flags.txt"
printf 'source\tresult\n' > "$out/summary.tsv"
failed=0
for unit in $units; do
  name="${unit//\//__}"
  compiler="$cc"
  flags=("$@")
  if [[ "$unit" == *.c ]]; then
    compiler="$bin/aarch64-linux-android24-clang"
    flags=()
    for arg in "$@"; do
      case "$arg" in -std=gnu++17|-Wno-narrowing) ;; *) flags+=("$arg");; esac
    done
    flags+=(-std=gnu11)
  fi
  # Tegra X1 implements ARMv8.0 exclusive loads/stores. Keep the object-ID
  # counter self-contained rather than importing an outlined atomic helper.
  if [[ "$side" == tier1 && "$unit" == tier1/uniqueid.cpp ]]; then
    flags+=(-mno-outline-atomics)
  fi
  source="$src/$unit"
  if [[ "$side" == donor_tier2 || "$side" == donor_tier3 || "$side" == donor_imageformat || "$side" == donor_random || "$side" == donor_vprof || "$side" == donor_dmx || "$side" == donor_particles_core || "$side" == donor_particles_server || "$side" == donor_vtf ]]; then
    if ! is_local_support_source "$side" "$unit"; then
      source="$up/engine/$unit"
    fi
  fi
  if "$compiler" "${flags[@]}" -c "$source" -o "$out/objects/$name.o" > "$out/$name.log" 2>&1 &&
     "$bin/llvm-readelf" -h "$out/objects/$name.o" >> "$out/$name.log" &&
     grep -q AArch64 "$out/$name.log"; then
    printf '%s\tPASS\n' "$unit" >> "$out/summary.tsv"
    "$bin/llvm-nm" -u "$out/objects/$name.o" > "$out/$name-undefined.txt"
    if [[ "$side" == vgui_controls && "$unit" == vgui2/vgui_controls/HTML.cpp ]]; then
      if grep -E '[[:space:]](SteamAPI_|SteamInternal_)' "$out/$name-undefined.txt"; then
        echo "Unexpected offline HTML Steam import" >&2
        failed=1
      else
        echo "Offline HTML browser import audit PASS"
      fi
    fi
    if [[ "$unit" == game/shared/achievementmgr.cpp ]]; then
      if grep -Eq "[[:space:]]SteamAPI_(RegisterCallback|UnregisterCallback)$" "$out/$name-undefined.txt"; then
        echo "Unexpected Steam achievement callback import" >&2
        failed=1
      else
        echo "Offline achievement callback import audit PASS: $side"
      fi
      if grep -Eq "[[:space:]]SteamAPI_GetHSteamPipe$" "$out/$name-undefined.txt"; then
        echo "Unexpected Steam Cloud pipe import" >&2
        failed=1
      else
        echo "Offline achievement cloud pipe import audit PASS: $side"
      fi
    fi
    if [[ "$side" == client && "$unit" == game/client/steamshare.cpp ]]; then
      if grep -E '[[:space:]](SteamAPI_|SteamInternal_)' "$out/$name-undefined.txt"; then
        echo "Unexpected Steam Timeline import" >&2
        failed=1
      else
        echo "Offline Steam Timeline import audit PASS"
      fi
    fi
    if [[ "$side" == client ]]; then
      case "$unit" in
        game/shared/secure_command_line.cpp|game/client/vgui_avatarimage.cpp)
          if grep -E '[[:space:]](SteamAPI_|SteamInternal_)' "$out/$name-undefined.txt"; then
            echo "Unexpected offline client callback import: $unit" >&2
            failed=1
          else
            echo "Offline client callback import audit PASS: $unit"
          fi
          ;;
      esac
    fi
    if [[ "$side" == client && "$unit" == game/shared/util_shared.cpp ]]; then
      if grep -E '[[:space:]](SteamAPI_|SteamInternal_)' "$out/$name-undefined.txt"; then
        echo "Unexpected independent Steam text filter import" >&2
        failed=1
      else
        echo "Client context text filter import audit PASS"
      fi
    fi
    if [[ "$side" == client && "$unit" == game/client/clientsteamcontext.cpp ]]; then
      if grep -E '[[:space:]](SteamAPI_|SteamInternal_)' "$out/$name-undefined.txt"; then
        echo "Unexpected online Steam context import" >&2
        failed=1
      else
        echo "Offline client Steam context import audit PASS"
      fi
    fi
    if [[ "$side" == client && "$unit" == game/client/particlemgr.cpp ]]; then
      if grep -Eq "[[:space:]]DestroyThreadPool$" "$out/$name-undefined.txt"; then
        echo "Unexpected private particle pool teardown import" >&2
        failed=1
      else
        echo "Private particle pool teardown import audit PASS"
      fi
    fi
    if [[ "$side" == server && "$unit" == game/server/gameinterface.cpp ]]; then
      if grep -E '[[:space:]](SteamAPI_|SteamGameServer_|SteamInternal_)' "$out/$name-undefined.txt"; then
        echo "Unexpected offline server Steam context import" >&2
        failed=1
      else
        echo "Offline server Steam context import audit PASS"
      fi
    fi
    if [[ "$side" == server ]]; then
      case "$unit" in
        game/server/ai_basenpc.cpp|game/server/physics_main.cpp|game/server/vscript_server.cpp)
          if grep -Eq "[[:space:]]g_pVCR$" "$out/$name-undefined.txt"; then
            echo "Unexpected VCR global dependency in $unit" >&2
            failed=1
          else
            echo "Offline VCR import audit PASS: $unit"
          fi
          ;;
      esac
    fi
    if [[ "$side" == tier1 && "$unit" == tier1/uniqueid.cpp ]]; then
      if grep -E '[[:space:]]__aarch64_' "$out/$name-undefined.txt"; then
        echo "Unexpected outlined atomic dependency in ARM64 object IDs" >&2
        failed=1
      else
        echo "ARM64 object ID atomic import audit PASS"
      fi
    fi
  else
    printf '%s\tFAIL\n' "$unit" >> "$out/summary.tsv"
    echo "First compiler diagnostics for $unit:"
    grep -m 15 -E 'error:|fatal error:' "$out/$name.log" || true
    if [[ "$coverage" == probe ]]; then tail -n 20 "$out/$name.log"; fi
    failed=1
  fi
done
cat "$out/summary.tsv"
if [[ "$coverage" == support && "$failed" == 0 ]]; then
  "$bin/llvm-ar" rcs "$out/lib$side.a" "$out"/objects/*.o
  "$bin/llvm-ar" t "$out/lib$side.a" > "$out/archive-members.txt"
  "$bin/llvm-nm" --defined-only --extern-only "$out/lib$side.a" > "$out/archive-definitions.txt"
  "$bin/llvm-nm" --undefined-only "$out/lib$side.a" > "$out/archive-references.txt"
  test "$(wc -l < "$out/archive-members.txt")" = "$(wc -l < "$out/support-source-list.txt")"
  if [[ "$side" == platformclock_nx ]]; then
    for name in GetCPUFrequencyResults SetCPUMonitoringInterval; do
      grep -Eq "[[:space:]]T[[:space:]]+$name$" "$out/archive-definitions.txt"
    done
    echo "CPU monitoring unavailable-result ABI providers present"
  fi
  if [[ "$side" == donor_vprof ]]; then
    # Fail if profiling was inadvertently compiled out. Audit exact imports
    # before the game link; do not rely on Android's shared libc++ for this path.
    "$bin/llvm-nm" --defined-only --extern-only --demangle "$out/lib$side.a" > "$out/vprof-definitions-demangled.txt"
    "$bin/llvm-nm" --undefined-only --demangle "$out/lib$side.a" > "$out/vprof-references-demangled.txt"
    for name in 'g_VProfCurrentProfile' 'CVProfNode::EnterScope()' 'CVProfNode::ExitScope()' 'CVProfNode::GetSubNode(char const*, int, char const*, int)' 'CVProfile::OutputReport(int, char const*, int)' 'CVProfile::FindOrCreateCounter(char const*, CounterGroup_t)'; do
      grep -Fq "$name" "$out/vprof-definitions-demangled.txt"
    done
    "$bin/ld.lld" -r --error-limit=0 -o "$up/vprof-combined.o" "$out/objects/"*.o
    "$bin/llvm-nm" --undefined-only --demangle "$up/vprof-combined.o" > "$out/vprof-combined-references.txt"
    if grep -E 'CL2Cache::|[[:space:]]vtune$|__libcpp_verbose_abort' "$out/vprof-combined-references.txt"; then
      echo "VProf platform provider resolution failed" >&2
      exit 1
    fi
    "$bin/llvm-nm" --undefined-only "$up/vprof-combined.o" > "$out/vprof-combined-raw.txt"
    python3 - "$out/vprof-combined-raw.txt" <<'PY'
import pathlib, sys
# Exact references observed in 144988265146, minus the locally resolved
# fatal handler and plus the already reviewed vsnprintf used to log it.
expected = set("Msg ThreadGetCurrentId _ZdaPv _ZdlPv _Znam _Znwm __cxa_atexit __dso_handle abort clock_gettime g_ClockSpeedMillisecondsMultiplier memcpy memmove strcasecmp strcmp strcpy strlen vsnprintf".split())
actual = {line.split()[-1] for line in pathlib.Path(sys.argv[1]).read_text().splitlines() if line.strip()}
unexpected = actual - expected
if unexpected:
    raise SystemExit(f"Unexpected VProf imports: {sorted(unexpected)}")
print("VProf exact combined import audit PASS")
PY
    echo "VProf real profiling definitions and platform providers present; admitted to game link audit"
    cat "$out/vprof-combined-references.txt"
  elif [[ "$side" == donor_vtf ]]; then
    "$bin/llvm-nm" --defined-only --extern-only --demangle "$out/lib$side.a" > "$out/vtf-definitions-demangled.txt"
    for name in 'CreateVTFTexture()' 'DestroyVTFTexture(IVTFTexture*)' 'CVTFTexture::Unserialize(' 'ImageLoader::ResampleRGBA32323232F(ImageLoader::ResampleInfo_t const&)' 'ImageLoader::PreConvertSwapImageData(' 'ImageLoader::PostConvertSwapImageData(' 'ImageLoader::IsFormatValidForConversion(ImageFormat)' 'ImageLoader::ConvertImageFormat(' 'ImageLoader::RotateImage180(' 'ImageLoader::RotateImageLeft(' 'ImageLoader::FlipImageVertically(' 'ImageLoader::FlipImageHorizontally(' 'ImageLoader::NormalizeNormalMapRGBA8888(' 'FloatBitMap_t::CompressTo8Bits(float)' 'FloatBitMap_t::FloatBitMap_t(int, int)' 'FloatBitMap_t::~FloatBitMap_t()' 'TGALoader::GetInfo(char const*' 'TGALoader::Load(unsigned char*, char const*' 'TGAWriter::WriteToBuffer('; do
      grep -Fq "$name" "$out/vtf-definitions-demangled.txt"
    done
    "$bin/ld.lld" -r --error-limit=0 -o "$up/vtf-combined.o" "$out/objects/"*.o
    "$bin/llvm-nm" --undefined-only --demangle "$up/vtf-combined.o" > "$out/vtf-combined-references.txt"
    "$bin/llvm-nm" --undefined-only "$up/vtf-combined.o" > "$out/vtf-combined-raw.txt"
    if grep -F 'ImageLoader::ResampleRGBA32323232F(' "$out/vtf-combined-references.txt"; then
      echo "Unresolved float RGBA resampling provider" >&2
      exit 1
    fi
    if grep -E 'ImageLoader::(ConvertImageFormat|RotateImage180|RotateImageLeft|FlipImageVertically|FlipImageHorizontally|NormalizeNormalMapRGBA8888)\(|FloatBitMap_t::(CompressTo8Bits|~FloatBitMap_t)\(|TGALoader::(GetInfo|Load)\(|std::nothrow' "$out/vtf-combined-references.txt"; then
      echo "Unresolved bitmap provider or unsupported nothrow import" >&2
      exit 1
    fi
    if grep -E '[[:space:]](exit|_exit)$' "$out/vtf-combined-raw.txt"; then
      echo "Unexpected process termination import in runtime texture archive" >&2
      exit 1
    fi
    echo "VTF and bitmap conversion providers present; admitted to client link audit"
    cat "$out/vtf-combined-references.txt"
  elif [[ "$side" == donor_dmx ]]; then
    "$bin/llvm-nm" --defined-only --extern-only --demangle "$out/lib$side.a" > "$out/dmx-definitions-demangled.txt"
    for name in 'CDmxElement::GetAttribute(char const*) const' 'CDmxElement::HasAttribute(char const*) const'; do
      grep -Fq "$name" "$out/dmx-definitions-demangled.txt"
    done
    "$bin/ld.lld" -r --error-limit=0 -o "$up/dmx-combined.o" "$out/objects/"*.o
    "$bin/llvm-nm" --undefined-only --demangle "$up/dmx-combined.o" > "$out/dmx-combined-references.txt"
    "$bin/llvm-nm" --undefined-only "$up/dmx-combined.o" > "$out/dmx-combined-raw.txt"
    echo "DMX real element lookup definitions present; admitted to client game link audit"
    cat "$out/dmx-combined-references.txt"
  elif [[ "$side" == donor_particles_core || "$side" == donor_particles_server ]]; then
    "$bin/llvm-nm" --defined-only --extern-only --demangle "$out/lib$side.a" > "$out/particles-definitions-demangled.txt"
    for name in 'g_pParticleSystemMgr' 's_pRandomFloats' 'CParticleCollection::Simulate(float, bool)' 'CParticleSystemMgr::Init(IParticleSystemQuery*)' 'CParticleSystemMgr::AddBuiltinSimulationOperators()' 'CParticleSystemMgr::AddBuiltinRenderingOperators()' 'AddBuiltInParticleEmitters()' 'AddBuiltInParticleForceGenerators()' 'AddBuiltInParticleConstraints()' 'AddBuiltInParticleInitializers()' 'AddBuiltInParticleOperators()' 'AddBuiltInParticleRenderers()' 'CSheet::CSheet(CUtlBuffer&)' 'CSheet::~CSheet()' 'CParticleCollection::GetRenderList(IMatRenderContext*, bool, int*, CParticleVisibilityData*)' 'CParticleSystemMgr::RecreateDictionary()'; do
      grep -Fq "$name" "$out/particles-definitions-demangled.txt"
    done
    "$bin/ld.lld" -r --error-limit=0 -o "$up/particles-combined.o" "$out/objects/"*.o
    "$bin/llvm-nm" --undefined-only --demangle "$up/particles-combined.o" > "$out/particles-combined-references.txt"
    "$bin/llvm-nm" --undefined-only "$up/particles-combined.o" > "$out/particles-combined-raw.txt"
    if grep -E '[[:space:]]AddBuiltInParticle(Emitters|ForceGenerators|Constraints|Initializers|Operators|Renderers)\(\)' "$out/particles-combined-references.txt"; then
      echo "Unresolved built-in particle registration" >&2
      exit 1
    fi
    if grep -E '[[:space:]]CSheet::(CSheet|~CSheet)\(' "$out/particles-combined-references.txt"; then
      echo "Unresolved particle sheet provider" >&2
      exit 1
    fi
    if grep -F 'CParticleCollection::GetRenderList(' "$out/particles-combined-references.txt"; then
      echo "Unresolved particle render list" >&2
      exit 1
    fi
    if grep -E '[[:space:]]pthread_once$' "$out/particles-combined-raw.txt"; then
      echo "Unexpected particle render list once dependency" >&2
      exit 1
    fi
    if [[ "$side" == donor_particles_server ]]; then
      echo "Dedicated-server particle and DMX providers admitted to server game link audit"
    else
      echo "Particle core, six builtin families, sheet, render list and dictionary providers present; admitted to client game link audit"
    fi
    cat "$out/particles-combined-references.txt"
  fi
fi
exit "$failed"
