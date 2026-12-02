#!/usr/bin/env python3
"""Read-only SENX installation inventory; no game content or credentials emitted."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys


def inspect_nro(path, root):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        header = stream.read(0x80)
        digest.update(header)
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    size = path.stat().st_size
    record = {"path": path.relative_to(root).as_posix(),
              "size": size, "sha256": digest.hexdigest()}
    if len(header) < 0x80 or header[0x10:0x14] != b"NRO0":
        record["header_valid"] = False
        return record
    version, image_size, flags = struct.unpack_from("<III", header, 0x14)
    sections = {}
    for name, offset in (("text", 0x20), ("rodata", 0x28), ("data", 0x30)):
        start, length = struct.unpack_from("<II", header, offset)
        sections[name] = {"offset": start, "size": length}
    record.update(
        header_valid=(0x80 <= image_size <= size and all(
            s["offset"] + s["size"] <= image_size for s in sections.values())),
        version=version, image_size=image_size, flags=flags,
        sections=sections, bss_size=struct.unpack_from("<I", header, 0x38)[0],
        build_id=header[0x40:0x60].hex())
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Extracted SENX directory")
    args = parser.parse_args()
    root = args.root.resolve()
    if not root.is_dir():
        parser.error("root must be an existing directory")
    report = {"schema": 1, "nros": [], "gameinfo_paths": [], "errors": []}
    for path in sorted(root.rglob("*")):
        if path.is_symlink() or not path.is_file():
            continue
        if path.name.lower() == "gameinfo.txt":
            report["gameinfo_paths"].append(path.relative_to(root).as_posix())
        elif path.suffix.lower() == ".nro":
            try:
                report["nros"].append(inspect_nro(path, root))
            except OSError as exc:
                report["errors"].append({
                    "path": path.relative_to(root).as_posix(),
                    "error": type(exc).__name__})
    print(json.dumps(report, indent=2, ensure_ascii=True))
    if not report["nros"]:
        print("No NRO files found; check the supplied directory.", file=sys.stderr)
    return int(bool(report["errors"]) or not report["nros"] or
               any(not r["header_valid"] for r in report["nros"]))


if __name__ == "__main__":
    sys.exit(main())
