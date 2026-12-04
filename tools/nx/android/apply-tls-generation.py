#!/usr/bin/env python3
"""Replace only the exact pinned CS:S TLS region in the candidate wrapper."""
import pathlib
import subprocess
import sys

css = pathlib.Path(sys.argv[1])
path = css / "source/libc_shim.c"
replacement = pathlib.Path(__file__).with_name("tls-key-generation.inc").read_text()
original = subprocess.check_output(
    ["git", "-C", str(css), "show", "941fbb0c296fd3be58c03719a9db2f1d1c798986:source/libc_shim.c"]
).decode("utf-8")
text = path.read_text()
start = "#define FAKE_KEYS_MAX 128\n"
end = "// ---------------------------------------------------------------------------\n// pthread extras: rwlocks and semaphores via pointer indirection"
def region(source):
    if source.count(start) != 1 or source.count(end) != 1:
        raise SystemExit("TLS overlay anchor mismatch")
    return source[source.index(start):source.index(end)]
old = region(original)
if region(text) != old or text.count(old) != 1:
    raise SystemExit("TLS overlay region changed since pinned source")
path.write_text(text.replace(old, replacement.rstrip() + "\n\n", 1))
print("Candidate TLS generation tags applied; 128-key and public API retained.")
