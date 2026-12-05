#!/usr/bin/env python3
"""Model raw ELF name lookup in pinned CSS NX so_util.c, not runtime ABI."""
import argparse
import hashlib
import json
import pathlib
import struct
import zipfile
from collections import Counter

SIDES = ("libclient.so", "libserver.so")
RELOCATIONS = {257: "ABS64", 1025: "GLOB_DAT", 1026: "JUMP_SLOT"}

def elf(data):
    # Pinned loader uses section headers, .dynsym/.dynstr and .rela.dyn/.rela.plt.
    # GNU version decorations printed by readelf are not bytes in st_name.
    if data[:6] != b"\x7fELF\x02\x01" or struct.unpack_from("<HH", data, 16) != (3, 183):
        raise ValueError("expected AArch64 little-endian ET_DYN")
    phoff = struct.unpack_from("<Q", data, 32)[0]
    phentsize, phnum = struct.unpack_from("<HH", data, 54)
    if phentsize != 56 or not phnum or phoff + phnum * phentsize > len(data):
        raise ValueError("unsupported program headers")
    ends = []
    for i in range(phnum):
        typ, flags, pos, va, pa, filesz, memsz, align = struct.unpack_from("<IIQQQQQQ", data, phoff + i * phentsize)
        if typ == 1:
            if filesz > memsz or pos + filesz > len(data):
                raise ValueError("invalid load segment")
            ends.append(va + memsz)
    if not ends:
        raise ValueError("no PT_LOAD")
    load_bytes = (max(ends) + 4095) & ~4095
    off = struct.unpack_from("<Q", data, 40)[0]
    entsize, count, strings = struct.unpack_from("<HHH", data, 58)
    if entsize != 64 or not count or strings >= count:
        raise ValueError("unsupported section table")
    def bounds(offset, size):
        if offset + size > len(data):
            raise ValueError("section outside ELF")
        return data[offset:offset + size]
    sections = [struct.unpack_from("<IIQQQQIIQQ", bounds(off + i*64, 64)) for i in range(count)]
    def contents(s):
        return bounds(s[4], s[5])
    def name(table, index):
        if index >= len(table):
            raise ValueError("invalid string offset")
        end = table.index(0, index)
        return table[index:end].decode("utf-8")
    shstrings = contents(sections[strings])
    names = [name(shstrings, s[0]) for s in sections]
    if names.count(".dynsym") != 1 or names.count(".dynstr") != 1:
        raise ValueError("missing unique dynamic tables")
    symindex = names.index(".dynsym")
    symsec = sections[symindex]
    if symsec[9] != 24 or symsec[5] % 24 or symsec[6] != names.index(".dynstr"):
        raise ValueError("unexpected dynamic symbol table")
    dynstr = contents(sections[symsec[6]])
    symbols = []
    exports = {}
    for n, info, other, shndx, value, size in struct.iter_unpack("<IBBHQQ", contents(symsec)):
        row = {"name": name(dynstr, n), "binding": info >> 4, "kind": info & 15,
               "visibility": other & 3, "defined": bool(shndx), "size": size}
        symbols.append(row)
        # Upstream accepts any non-local defined symbol, not just DEFAULT/GLOBAL.
        if shndx and info >> 4 and row["name"]:
            exports.setdefault(row["name"], row)
    imports = {}
    for section, s in zip(names, sections):
        if section not in (".rela.dyn", ".rela.plt"):
            continue
        if s[9] != 24 or s[5] % 24 or s[6] != symindex:
            raise ValueError("unexpected relocation table")
        for offset, info, addend in struct.iter_unpack("<QQq", contents(s)):
            typ, index = info & 0xffffffff, info >> 32
            if typ not in RELOCATIONS:
                continue
            sym = symbols[index]
            if sym["defined"]:
                continue
            key = (sym["name"], sym["binding"], sym["kind"])
            row = imports.setdefault(key, {**sym, "relocations": {}, "nonzero_addends": 0})
            label = RELOCATIONS[typ]
            row["relocations"][label] = row["relocations"].get(label, 0) + 1
            row["nonzero_addends"] += bool(addend)
    return {"exports": exports, "imports": list(imports.values()), "load_bytes": load_bytes}

def digest(data):
    return hashlib.sha256(data).hexdigest()

def inspect(args):
    manifest = json.loads(args.manifest.read_text())
    ref = json.loads(args.reference.read_text())
    if manifest["revision"] != ref["wrapper_revision"]:
        raise ValueError("wrapper revision mismatch")
    for role in ("engine", "game"):
        with getattr(args, role).open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() != ref[role]["sha256"]:
                raise ValueError("reference fingerprint mismatch")
    module = args.module
    peer = next(n for n in SIDES if n != module)
    unchanged, original = {}, {}
    with zipfile.ZipFile(args.engine) as engine, zipfile.ZipFile(args.game) as game:
        for n in manifest["modules"]:
            source = game if n in SIDES else engine
            data = source.read("lib/arm64-v8a/" + n)
            (original if n in SIDES else unchanged)[n] = elf(data)
    data = args.candidate.read_bytes()
    candidate = elf(data)
    host = set(manifest["host_imports"])
    def owners(name, consumer, pool):
        return [n for n in manifest["modules"] if n != consumer and n in pool and name in pool[n]["exports"]]
    policy = manifest.get("optional_weak_null")
    def optional_null(item):
        return bool(policy and module in policy["modules"] and
                    item["name"] == policy["name"] and item["binding"] == 2 and
                    item["kind"] in (0, 2) and
                    set(item["relocations"]) == {policy["relocation"]} and
                    item["nonzero_addends"] == 0)
    rows = []
    for item in candidate["imports"]:
        name = item["name"]
        rows.append({**item, "host": name in host, "optional_weak_null": optional_null(item),
                     "unchanged_owners": owners(name, module, unchanged),
                     "original_peer_export": name in original[peer]["exports"]})
    # Reverse review covers imports from unchanged modules that formerly
    # required this original game module OR may be intercepted by this candidate.
    reverse = []
    original_pool = {**unchanged, **original}
    relevant = set(original[module]["exports"]) | set(candidate["exports"])
    for consumer, inventory in unchanged.items():
        for item in inventory["imports"]:
            name = item["name"]
            if name not in relevant:
                continue
            old = owners(name, consumer, original_pool)
            reverse.append({**item, "consumer": consumer, "host": name in host,
                            "unchanged_owners": owners(name, consumer, unchanged),
                            "original_owners": old})
    result = {"module": module, "candidate_sha256": digest(data),
              "reference_engine_sha256": ref["engine"]["sha256"],
              "reference_game_sha256": ref["game"]["sha256"],
              "wrapper_revision": manifest["revision"], "modules": manifest["modules"],
              "host_manifest_sha256": digest(args.manifest.read_bytes()),
              "unchanged_load_bytes": {n: m["load_bytes"] for n, m in unchanged.items()},
              "candidate_load_bytes": candidate["load_bytes"],
              "imports": rows, "reverse": reverse, "exports": sorted(candidate["exports"])}
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(module, "raw relocated import names:", len(rows), "reverse review rows:", len(reverse))

def combine(args):
    reports = [json.loads(p.read_text()) for p in (args.client, args.server)]
    if [r["module"] for r in reports] != list(SIDES):
        raise ValueError("wrong candidate roles")
    for key in ("reference_engine_sha256", "reference_game_sha256", "wrapper_revision", "modules", "host_manifest_sha256", "unchanged_load_bytes"):
        if reports[0][key] != reports[1][key]:
            raise ValueError("inconsistent reports: " + key)
    exports = {r["module"]: set(r["exports"]) for r in reports}
    order = reports[0]["modules"]
    def resolve(row, consumer):
        choices = set(row["unchanged_owners"])
        choices.update(n for n, names in exports.items() if n != consumer and row["name"] in names)
        owners = [n for n in order if n in choices]
        winner = "wrapper_host_table" if row["host"] else owners[0] if owners else None
        return {**row, "consumer": consumer, "owners": owners, "winner": winner,
                "status": ("optional_weak_null" if row.get("optional_weak_null") else
                           "missing_weak" if row["binding"] == 2 else "missing_strong") if not winner else
                          "multiple_names" if len(owners) + int(row["host"]) > 1 else "name_match"}
    rows = [resolve(row, r["module"]) for r in reports for row in r["imports"]]
    reverse = {}
    for r in reports:
        for row in r["reverse"]:
            key = (row["consumer"], row["name"], row["binding"], row["kind"])
            current = resolve(row, row["consumer"])
            old = "wrapper_host_table" if row["host"] else row["original_owners"][0] if row["original_owners"] else None
            current["original_winner"] = old
            current["winner_changed"] = old != current["winner"]
            if key in reverse and reverse[key] != current:
                raise ValueError("inconsistent reverse row")
            reverse[key] = current
    counts = dict(Counter(r["status"] for r in rows))
    print("Raw candidate relocation lookup:", json.dumps(counts, sort_keys=True))
    for row in rows:
        if row["status"] == "multiple_names":
            print("RAW MULTIPLE", row["consumer"], row["name"], "winner", row["winner"], "owners", row["owners"])
        if row["status"].startswith("missing"):
            print("RAW MISSING", row["consumer"], row["name"], row["status"], row["relocations"])
    for row in reverse.values():
        if row["winner_changed"]:
            print("RAW REVERSE CHANGE", row["consumer"], row["name"], row["original_winner"], "->", row["winner"])
    load_sizes = {**reports[0]["unchanged_load_bytes"], **{r["module"]: r["candidate_load_bytes"] for r in reports}}
    total = sum(load_sizes.values())
    reserve = 128 * 1024 * 1024
    print("MODULE POOL", total, "bytes required;", reserve, "bytes reserved;", reserve - total, "bytes headroom")
    args.output.write_text(json.dumps({"status": "raw_name_review_not_runtime_abi",
        "module_pool": {"load_bytes": load_sizes, "total": total, "reserve": reserve, "headroom": reserve - total},
        "counts": counts, "imports": rows, "reverse": list(reverse.values()),
        "candidate_hashes": {r["module"]: r["candidate_sha256"] for r in reports},
        "wrapper_revision": reports[0]["wrapper_revision"],
        "limitations": ["Host table name does not establish nonzero address or correct implementation.",
                        "Raw lookup ignores GNU symbol versions as the wrapper does; ABI not proven.",
                        "Missing weak relocations are tainted except for the explicit candidate memfd_create null policy.",
                        "Only candidate imports and affected original reverse imports reviewed."]}, indent=2) + "\n")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    a = sub.add_parser("inspect")
    for key in ("engine", "game", "candidate", "manifest", "reference", "output"):
        a.add_argument("--" + key, type=pathlib.Path, required=True)
    a.add_argument("--module", choices=SIDES, required=True)
    a = sub.add_parser("combine")
    for key in ("client", "server", "output"):
        a.add_argument("--" + key, type=pathlib.Path, required=True)
    args = p.parse_args()
    (inspect if args.command == "inspect" else combine)(args)

if __name__ == "__main__":
    main()
