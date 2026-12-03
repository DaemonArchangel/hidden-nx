#!/usr/bin/env python3
"""Local, read-only APK ARM64 metadata inventory. No APK data is committed."""
import argparse
import hashlib
import json
import pathlib
import re
import struct
import subprocess
import tempfile
import zipfile

def inspect(apk, readelf):
    result = {"apk": apk.name, "sha256": hashlib.file_digest(apk.open("rb"), "sha256").hexdigest(), "libraries": []}
    seen = set()
    with zipfile.ZipFile(apk) as z, tempfile.TemporaryDirectory() as tmp:
        for info in sorted(z.infolist(), key=lambda i: i.filename):
            if not re.fullmatch(r"lib/arm64-v8a/[^/]+\.so", info.filename):
                continue
            name = pathlib.PurePosixPath(info.filename).name
            if name in seen or info.file_size > 256 * 1024 * 1024:
                raise ValueError(f"duplicate or oversized library: {name}")
            seen.add(name)
            data = z.read(info)
            if len(data) < 64 or data[:6] != b"\x7fELF\x02\x01" or struct.unpack_from("<HH", data, 16) != (3, 183):
                raise ValueError(f"not AArch64 ELF64 ET_DYN: {name}")
            path = pathlib.Path(tmp) / "module.so"
            path.write_bytes(data)
            def run(*flags):
                return subprocess.check_output([readelf, *flags, str(path)], text=True, errors="replace")
            dynamic = run("-dW")
            symbols = run("--dyn-syms", "-W")
            reloc = run("-rW")
            result["libraries"].append({
                "name": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                "needed": re.findall(r"\(NEEDED\).*?\[(.*?)\]", dynamic),
                "soname": re.findall(r"\(SONAME\).*?\[(.*?)\]", dynamic),
                "dynamic_tags": sorted(set(re.findall(r"\(([A-Z0-9_]+)\)", dynamic))),
                "relocation_types": sorted(set(re.findall(r"\bR_AARCH64_[A-Z0-9_]+\b", reloc))),
                "imports": sorted(set(re.findall(r"^\s*\d+:\s+\S+\s+\d+\s+\S+\s+\S+\s+\S+\s+UND\s+(\S+)", symbols, re.M))),
                "exports": sorted(set(re.findall(r"^\s*\d+:\s+\S+\s+\d+\s+\S+\s+(?:GLOBAL|WEAK)\s+\S+\s+(?!UND\b)\S+\s+(\S+)", symbols, re.M))),
            })
    if not result["libraries"]:
        raise ValueError(f"no ARM64 libraries in {apk}")
    return result

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("apks", nargs="+", type=pathlib.Path)
    p.add_argument("--readelf", default="readelf", help="GNU or LLVM readelf executable")
    p.add_argument("--output", required=True, type=pathlib.Path)
    a = p.parse_args()
    a.output.write_text(json.dumps([inspect(x, a.readelf) for x in a.apks], indent=2) + "\n")
if __name__ == "__main__":
    main()
