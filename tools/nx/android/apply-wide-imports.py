#!/usr/bin/env python3
"""Add reviewed newlib wide-character imports to the Switch 1 wrapper."""
import argparse
import json
import pathlib
import re

WIDE = (
    "wcslen", "wcschr", "wcsncpy", "wcscat", "wcsstr", "iswspace",
    "wcstod", "wcsncmp", "wcstol", "wcstoll", "towupper", "towlower",
    "wcsncat", "mbstowcs", "wcstombs", "iswalnum", "iswcntrl", "iswdigit",
    "wmemchr", "wmemcmp", "wcstoul", "wcstoull", "wcstof", "wcstold",
)
ROOT = pathlib.Path(__file__).resolve().parent

def overlay_manifest(original):
    if original["revision"] != "941fbb0c296fd3be58c03719a9db2f1d1c798986":
        raise ValueError("unexpected wrapper revision")
    if set(WIDE) & set(original["host_imports"]):
        raise ValueError("new wide import already exists")
    return {**original, "host_imports": sorted(set(original["host_imports"]) | set(WIDE)),
            "optional_weak_null": {"name": "memfd_create", "modules": ["libclient.so", "libserver.so"], "relocation": "GLOB_DAT", "zero_addend": True},
            "note": "Projected Switch 1 candidate host table plus narrowly scoped optional weak-null relocation policy. Native wrapper build independently verifies implementation."}

def apply(source, output):
    path = source / "source/imports.c"
    text = path.read_text()
    header = "#include <wchar.h>"
    anchor = '  { "wcscmp", (uintptr_t)&wcscmp },'
    if text.count(header) != 1 or text.count(anchor) != 1:
        raise ValueError("unexpected pinned import table anchors")
    for n in WIDE:
        if re.search(r'\{\s*"' + re.escape(n) + r'"\s*,', text):
            raise ValueError("duplicate import: " + n)
    # Android AArch64 and devkitA64 must agree on wide scalar/storage size.
    # Use the actual newlib implementation, never a placeholder.
    text = text.replace(header, header + "\n#include <wctype.h>\n#include <float.h>\n"
        '_Static_assert(sizeof(wchar_t) == 4, "Android wide-character ABI");\n'
        '_Static_assert(sizeof(wint_t) == 4, "Android wide classification ABI");\n'
        '_Static_assert(sizeof(long) == 8, "Android LP64 ABI");\n'
        '_Static_assert(sizeof(long double) == 16 && LDBL_MANT_DIG == 113, "Android binary128 ABI");', 1)
    additions = "\n".join(f'  {{ "{n}", (uintptr_t)&{n} }},' for n in WIDE)
    text = text.replace(anchor, anchor + "\n" + additions, 1)
    path.write_text(text)
    actual = set(re.findall(r'\{\s*"([^"]+)"\s*,', text))
    original = json.loads((ROOT / "wrapper-symbol-contract.json").read_text())
    projected = overlay_manifest(original)
    # The pinned table may contain additional conditional records; require the
    # entire reviewed baseline and each added entry to be present in source.
    if not set(projected["host_imports"]).issubset(actual):
        raise ValueError("projected imports not present in wrapper source")
    loader = source / "source/so_util.c"
    text = loader.read_text()
    anchor = '#include "error.h"'
    branch = '              } else {\n                missing++;'
    if text.count(anchor) != 1 or text.count(branch) != 1:
        raise ValueError("unexpected optional relocation overlay anchors")
    text = text.replace(anchor, anchor + '\n#include "optional-memfd.inc"', 1)
    text = text.replace(branch, '''              } else if (hidden_optional_memfd_null(mod->name, name,
                         ELF64_ST_BIND(sym->st_info), ELF64_ST_TYPE(sym->st_info),
                         type, rels[j].r_addend)) {
                *ptr = 0;
                debugPrintf("%s: optional weak memfd_create unavailable\\n", mod->name);
              } else {
                missing++;''', 1)
    (source / "source/optional-memfd.inc").write_text((ROOT / "optional-memfd.inc").read_text())
    loader.write_text(text)
    output.write_text(json.dumps(projected, indent=2) + "\n")
    print("Integrated", len(WIDE), "native wide-character imports (32-bit wchar_t/wint_t, LP64 asserted)")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=pathlib.Path)
    p.add_argument("--output", type=pathlib.Path, required=True)
    a = p.parse_args()
    if a.source:
        apply(a.source, a.output)
    else:
        original = json.loads((ROOT / "wrapper-symbol-contract.json").read_text())
        a.output.write_text(json.dumps(overlay_manifest(original), indent=2) + "\n")
if __name__ == "__main__":
    main()
