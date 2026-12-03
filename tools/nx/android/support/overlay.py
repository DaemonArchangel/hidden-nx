#!/usr/bin/env python3
"""Temporary, exact-anchor support-library corrections for Android ARM64."""
import pathlib
import shutil
import sys

root, backup = map(pathlib.Path, sys.argv[1:3])
side = sys.argv[3]
def patch(rel, edits):
    path = root / rel
    saved = backup / rel
    if not saved.exists():
        saved.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, saved)
    # Preserve legacy source encoding and line endings.
    raw = path.read_bytes().decode("latin-1")
    for old, new in edits:
        if raw.count(old) != 1:
            raise SystemExit(f"{rel}: unexpected support anchor: {old!r}")
        raw = raw.replace(old, new)
    path.write_bytes(raw.encode("latin-1"))
    print(f"Applied support compatibility: {rel}")

if side == "tier1":
    patch("tier1/checksum_md5.cpp", [
        ("    register unsigned int a, b, c, d;", "    unsigned int a, b, c, d;"),
    ])
    patch("tier1/reliabletimer.cpp", [
        ("int64 CReliableTimer::sm_nPerformanceFrequency = 0;",
         "int64 CReliableTimer::sm_nPerformanceFrequency = 1000000; // monotonic microseconds"),
        ("#else\n\t// calculate performance frequency the first time we use a timer",
         "#elif defined(__ANDROID__) && defined(__aarch64__)\n\t// Fixed microsecond frequency is initialized before any timer exists.\n#else\n\t// calculate performance frequency the first time we use a timer"),
        ("#else\n\tuint64 un64;",
         "#elif defined(__ANDROID__) && defined(__aarch64__)\n\tstruct timespec t = {};\n\tif (clock_gettime(CLOCK_MONOTONIC, &t) != 0)\n\t\tError(\"CReliableTimer: CLOCK_MONOTONIC failed\\n\");\n\treturn int64(t.tv_sec) * 1000000 + t.tv_nsec / 1000;\n#else\n\tuint64 un64;"),
    ])
    patch("tier1/pathmatch.cpp", [
        ('#define DEBUG_BREAK() __asm__ __volatile__ ( "int $3" )',
         '#if defined(__ANDROID__) && defined(__aarch64__)\n#define DEBUG_BREAK() raise(SIGTRAP)\n#else\n#define DEBUG_BREAK() __asm__ __volatile__ ( "int $3" )\n#endif'),
    ])
    patch("tier1/strtools.cpp", [
        ("#include <iconv.h>",
         '#if defined(__ANDROID__) && defined(__aarch64__)\n#include "ucs2-iconv.h"\n#define iconv_t hidden_nx_unicode::Descriptor\n#define iconv_open hidden_nx_unicode::open\n#define iconv hidden_nx_unicode::convert\n#define iconv_close hidden_nx_unicode::close\n#else\n#include <iconv.h>\n#endif'),
        ("\tsize_t nLenUnicde = cubDestSizeInBytes;\n\tsize_t nMaxUTF8 = cubDestSizeInBytes;",
         "\t// UCS-2 source is NUL-terminated; do not read the UTF-32 output byte count from it.\n\tsize_t count = 0;\n\tconst size_t cap = cubDestSizeInBytes / sizeof(wchar_t);\n\twhile (count + 1 < cap && pUCS2[count]) ++count;\n\tif (count + 1 < cap) ++count; // include terminator if reached\n\tsize_t nLenUnicde = count * sizeof(ucs2);\n\tsize_t nMaxUTF8 = cubDestSizeInBytes;"),
    ])
elif side == "mathlib":
    # Existing generic implementations and pointer initialization are real
    # math routines, not stubs. Keep NEON-translated vector intrinsics elsewhere.
    patch("mathlib/mathlib_base.cpp", [
        ("#if !defined( _X360 )\n\t// Grab the processor information:",
         "#if !defined( _X360 ) && !(defined(__ANDROID__) && defined(__aarch64__))\n\t// Grab the processor information:"),
    ])
