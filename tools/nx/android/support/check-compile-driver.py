#!/usr/bin/env python3
"""Validate embedded Python and architecture overlay anchors without an NDK."""
import ast
import pathlib
import re
import tempfile
import subprocess
import sys

root = pathlib.Path(__file__).resolve().parents[4]
driver = root / "tools/nx/android/compile-game-probe.sh"
text = driver.read_text()
blocks = re.findall(r"^([^\n]*python3 - [^\n]*<<'PY')\n(.*?)^PY$", text, re.M | re.S)
if not blocks or len(blocks) != text.count("<<'PY'"):
    raise SystemExit("unrecognized embedded Python here-document")
for command, code in blocks:
    ast.parse(code, filename=f"{driver}: {command.strip()}")

matches = [code for cmd, code in blocks if 'public/tier0/vprof.h' in cmd]
if len(matches) != 1:
    raise SystemExit("VProf overlay missing or duplicated")
with tempfile.TemporaryDirectory() as directory:
    copy = pathlib.Path(directory) / "vprof.h"
    original = (root / "src/public/tier0/vprof.h").read_bytes()
    copy.write_bytes(original)
    subprocess.run([sys.executable, "-", str(copy)], input=matches[0], text=True, check=True)
    updated = copy.read_text()
    if updated.count("return false; // unsupported hardware counters, not a measurement") != 1:
        raise SystemExit("VProf capability guard missing")
    if "#if defined(__ANDROID__) && defined(__aarch64__)" not in updated:
        raise SystemExit("VProf architecture guard missing")
    if original == copy.read_bytes():
        raise SystemExit("VProf overlay did not change header")
    again = subprocess.run([sys.executable, "-", str(copy)], input=matches[0], text=True, capture_output=True)
    if again.returncode == 0:
        raise SystemExit("VProf overlay silently reapplied")
print(f"Compile driver: {len(blocks)} Python blocks parsed; VProf overlay PASS")
