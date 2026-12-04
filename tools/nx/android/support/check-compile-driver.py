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
# Run the shared architecture overlay against disposable real SDK headers.
# This tests the actual patched inline cycle timer, rather than just a
# separate mock of its algorithm.
architecture = [code for cmd, code in blocks if cmd.strip() == 'python3 - "$src" <<\'PY\'']
if len(architecture) != 1:
    raise SystemExit("architecture overlay missing or duplicated")
with tempfile.TemporaryDirectory() as directory:
    sdk = pathlib.Path(directory)
    for rel in ("public/mathlib/vector.h", "public/mathlib/mathlib.h", "public/tier0/platform.h"):
        target = sdk / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((root / "src" / rel).read_bytes())
    subprocess.run([sys.executable, "-", str(sdk)], input=architecture[0], text=True, check=True)
    platform = (sdk / "public/tier0/platform.h").read_text()
    timer = platform.split("inline uint64 Plat_Rdtsc()", 1)[1].split("#elif defined( _X360 )", 1)[0]
    if "clock_gettime(CLOCK_MONOTONIC, &t) != 0" not in timer or "__builtin_trap();" not in timer or "CLOCK_REALTIME" in timer:
        raise SystemExit("ARM64 fast timer must use checked monotonic nanoseconds")
    if "1000000000ULL" not in timer:
        raise SystemExit("ARM64 fast timer unit mismatch")
# Exercise the real percentage patch and ensure it cannot silently reapply.
with tempfile.TemporaryDirectory() as directory:
    sample = pathlib.Path(directory) / "vprof.cpp"
    sample.write_text("double timeAccountedFor = 100.0 - ( m_Root.GetTotalTimeLessChildren() / m_Root.GetTotalTime() );\nmin( 100.0, timeAccountedFor )\n")
    command = [sys.executable, str(root / "tools/nx/android/support/adapt-vprof-report.py"), str(sample)]
    subprocess.run(command, check=True)
    if "100.0 * ( 1.0 -" not in sample.read_text() or "max( 0.0, min( 100.0," not in sample.read_text():
        raise SystemExit("VProf summary correction missing")
    if subprocess.run(command, capture_output=True).returncode == 0:
        raise SystemExit("VProf summary patch silently reapplied")
print(f"Compile driver: {len(blocks)} Python blocks parsed; VProf overlay, monotonic fast timer and report patch PASS")
