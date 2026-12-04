#!/usr/bin/env python3
"""Adapt the exact pinned image format implementation to Hidden's enum."""
import pathlib
import re
import sys

path = pathlib.Path(sys.argv[1])
text = path.read_bytes().decode("latin-1")
# The table is indexed by enum + 1, not by the row's name.
pattern = r'(?m)^(\t\{ "ATI1N",.*\n)(\t\{ "ATI2N",.*\n)'
text, n = re.subn(pattern, r"\2\1", text)
if n != 1:
    raise SystemExit("unexpected ATI format table")
# DXT1 one-bit alpha occupies the same eight-byte block as ordinary DXT1.
old = "\t\t\tcase IMAGE_FORMAT_DXT1:\n\t\t\tcase IMAGE_FORMAT_DXT1_RUNTIME:"
new = "\t\t\tcase IMAGE_FORMAT_DXT1:\n\t\t\tcase IMAGE_FORMAT_DXT1_ONEBITALPHA:\n\t\t\tcase IMAGE_FORMAT_DXT1_RUNTIME:"
if text.count(old) != 1:
    raise SystemExit("unexpected DXT1 sizing anchor")
text = text.replace(old, new)
# Assert size and order during the actual ARM64 compilation.
old = "namespace ImageLoader\n{"
if text.count(old) != 1:
    raise SystemExit("unexpected ImageLoader namespace")
text = text.replace(old, """static_assert(IMAGE_FORMAT_ATI2N + 1 == IMAGE_FORMAT_ATI1N, "unexpected ATI enum order");
static_assert(sizeof(g_ImageFormatInfo) / sizeof(g_ImageFormatInfo[0]) == NUM_IMAGE_FORMATS + 1, "format table size mismatch");

namespace ImageLoader
{""")
path.write_bytes(text.encode("latin-1"))
