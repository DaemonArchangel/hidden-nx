#!/usr/bin/env python3
"""Verify priority initialization from the actual linked AArch64 ELF, not map guesses."""
import argparse
import hashlib
import json
import pathlib
import struct

def inspect(path, side, require_priority):
    data = path.read_bytes()
    if data[:6] != b"\x7fELF\x02\x01" or struct.unpack_from("<HH", data, 16) != (3, 183):
        raise ValueError("expected AArch64 little-endian ET_DYN")
    off = struct.unpack_from("<Q", data, 40)[0]
    entsize, count, names_idx = struct.unpack_from("<HHH", data, 58)
    if entsize != 64 or not count or names_idx >= count or off + count * entsize > len(data):
        raise ValueError("bad section table")
    sections = [struct.unpack_from("<IIQQQQIIQQ", data, off + i * 64) for i in range(count)]
    def content(sec):
        if sec[4] + sec[5] > len(data):
            raise ValueError("section out of bounds")
        return data[sec[4]:sec[4]+sec[5]]
    def cstr(table, offset):
        return table[offset:table.index(b"\0", offset)].decode()
    names = [cstr(content(sections[names_idx]), s[0]) for s in sections]
    def section(name):
        if names.count(name) != 1:
            raise ValueError("missing unique " + name)
        return sections[names.index(name)]
    arr = section(".init_array")
    syms = section(".symtab")
    if arr[1] != 14 or arr[5] % 8 or syms[9] != 24 or syms[5] % 24:
        raise ValueError("unexpected init array or symbol table")
    strings = content(sections[syms[6]])
    functions = {}
    for n, info, other, shndx, value, size in struct.iter_unpack("<IBBHQQ", content(syms)):
        if shndx and info & 15 == 2:
            name = cstr(strings, n)
            if name.startswith("_GLOBAL__sub_I_"):
                functions.setdefault(value, set()).add(name)
    pointers = list(struct.unpack("<" + "Q" * (arr[5] // 8), content(arr)))
    seen = set()
    for s in sections:
        if s[1] != 4 or s[9] != 24:
            continue
        for addr, info, addend in struct.iter_unpack("<QQq", content(s)):
            if not arr[3] <= addr < arr[3] + arr[5]:
                continue
            if (addr - arr[3]) % 8 or info != 1027 or addr in seen:
                raise ValueError("unexpected init array relocation")
            seen.add(addr)
            pointers[(addr-arr[3])//8] = addend
    rows = [{"index": i, "address": hex(v), "symbols": sorted(functions.get(v, set()))}
            for i, v in enumerate(pointers)]
    rng = [r for r in rows if "_GLOBAL__sub_I_random.cpp" in r["symbols"]]
    consumers = [r for r in rows if any("entitylist" in n.lower() for n in r["symbols"])]
    if len(rng) != 1 or not consumers:
        raise ValueError("missing unique random initializer or entity-list consumers")
    if side == "client" and not any("_GLOBAL__sub_I_cliententitylist.cpp" in r["symbols"] for r in consumers):
        raise ValueError("missing exact observed client initializer")
    if require_priority and any(rng[0]["index"] >= r["index"] for r in consumers):
        raise ValueError("random initializer still follows entity list")
    return {"sha256": hashlib.sha256(data).hexdigest(), "side": side,
            "init_array_entries": len(rows), "random": rng[0], "entity_lists": consumers,
            "initializers": rows}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--side", choices=("client", "server"), required=True)
    p.add_argument("--elf", type=pathlib.Path, required=True)
    p.add_argument("--output", type=pathlib.Path, required=True)
    p.add_argument("--require-priority", action="store_true")
    a = p.parse_args()
    report = inspect(a.elf, a.side, a.require_priority)
    a.output.write_text(json.dumps(report, indent=2) + "\n")
    print("INIT ORDER", a.side, "random", report["random"], "entity lists", report["entity_lists"],
          "entries", report["init_array_entries"], "sha256", report["sha256"])
if __name__ == "__main__":
    main()
