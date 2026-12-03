#!/usr/bin/env python3
"""Pinned HL2 improvements, keeping the real CS:S socket bridge intact."""
import pathlib
import re
import shutil
import subprocess
import sys

css, hl2 = map(pathlib.Path, sys.argv[1:3])
for root, pin in ((css, "941fbb0c296fd3be58c03719a9db2f1d1c798986"),
                  (hl2, "46158455bda776e654811a4c65fea6ac3cec1fde")):
    actual = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    if actual != pin:
        raise SystemExit(f"unexpected revision: {root} {actual}")
    if subprocess.check_output(["git", "-C", str(root), "status", "--porcelain"]):
        raise SystemExit(f"checkout must be clean: {root}")

def replace_once(text, before, after):
    if text.count(before) != 1:
        raise SystemExit(f"unexpected anchor: {before[:100]!r}")
    return text.replace(before, after, 1)

def function(text, name):
    pattern = r"^(?:int|size_t|FILE \*)\s*" + re.escape(name) + r"\([^\n]*\) \{\n.*?^\}"
    matches = re.findall(pattern, text, flags=re.M | re.S)
    if len(matches) != 1:
        raise SystemExit(f"unexpected function count {name}: {len(matches)}")
    return matches[0]

# Cache and stdio integration are a unit: invalidate writes/removes/renames,
# forget streams on close or buffering changes, preserve ungetc semantics.
for name in ("archive_cache.c", "archive_cache.h", "archive_io.c", "archive_io.h"):
    shutil.copyfile(hl2 / "source" / name, css / "source" / name)
path = css / "source/libc_shim.c"
original = path.read_text()
donor = (hl2 / "source/libc_shim.c").read_text()
text = replace_once(original, '#include "dl_emu.h"', '#include "dl_emu.h"\n#include "archive_io.h"\n#include "archive_cache.h"')
for name in ("open_fake", "fread_fake", "fclose_fake", "ungetc_fake", "freopen_fake", "setvbuf_fake", "fopen_fake"):
    text = replace_once(text, function(original, name), function(donor, name))
# Real network code and thread implementation must remain the CS:S versions.
if function(text, "socket_fake") != function(original, "socket_fake"):
    raise SystemExit("socket bridge unexpectedly changed")
path.write_text(text)

path = css / "source/imports.c"
text = path.read_text()
donor = (hl2 / "source/imports.c").read_text()
block = donor[donor.index("static int remove_cached("):donor.index("extern uintptr_t __cxa_atexit;")]
text = replace_once(text, '#include "video_player.h"', '#include "video_player.h"\n#include "archive_cache.h"\n\n' + block.rstrip())
for name in ("remove", "unlink", "rename"):
    text = replace_once(text, '{ "' + name + '", (uintptr_t)&' + name + ' }',
                        '{ "' + name + '", (uintptr_t)&' + name + '_cached }')
path.write_text(text)

# HL2 improves startup video content inheritance; its default lookup also
# searches the shared hl2 directory when starting a non-HL2 game.
shutil.copyfile(hl2 / "source/video_player.c", css / "source/video_player.c")
print("Integrated HL2 bounded VPK cache, stdio/invalidation hooks and shared startup video fallback.")
print("Retained CS:S real socket bridge, game module order, FastLoad, SDL/EGL/sRGB and gamma handling.")
