#!/usr/bin/env python3
"""Source-level interface audit. Not a preprocessed ABI/vtable proof."""
import argparse
import difflib
import json
from pathlib import Path
import re

PIN = "9f9a2053b7a449ec8389c3eeaad693aa113396ec"
HEADERS = {
    "public/eiface.h": {
        "IVEngineServer": "INTERFACEVERSION_VENGINESERVER",
        "IServerGameDLL": "INTERFACEVERSION_SERVERGAMEDLL",
        "IServerGameClients": "INTERFACEVERSION_SERVERGAMECLIENTS",
    },
    "public/cdll_int.h": {
        "IVEngineClient013": "VENGINE_CLIENT_INTERFACE_VERSION_13",
        "IVEngineClient": "VENGINE_CLIENT_INTERFACE_VERSION",
        "IBaseClientDLL": "CLIENT_DLL_INTERFACE_VERSION",
    },
    "public/materialsystem/imaterialsystem.h": {
        "IMaterialSystem": "MATERIAL_SYSTEM_INTERFACE_VERSION",
    },
    "public/filesystem.h": {
        "IBaseFileSystem": "BASEFILESYSTEM_INTERFACE_VERSION",
        "IFileSystem": "FILESYSTEM_INTERFACE_VERSION",
    },
}

def normalize(s):
    return re.sub(r"\s*([(),*&=])\s*", r"\1", re.sub(r"\s+", " ", s)).strip()

def declarations(source, name, macro):
    source = re.sub(r"/\*[\s\S]*?\*/|//[^\n]*", "", source)
    v = re.search(r'(?m)^\s*#\s*define\s+' + re.escape(macro) + r'\s+"([^"]+)"', source)
    m = re.search(r"\b(?:class|abstract_class)\s+" + re.escape(name) + r"\b([^;{]*)\{", source)
    if not m or not v:
        raise ValueError(f"missing class or version macro: {name}/{macro}")
    i, depth = m.end(), 1
    j = i
    while j < len(source) and depth:
        depth += (source[j] == "{") - (source[j] == "}")
        j += 1
    if depth:
        raise ValueError(f"unterminated class: {name}")
    body = source[i:j-1]
    methods = [normalize(x.group()) for x in re.finditer(r"\bvirtual\s+[^;{}]+(?:;|\{)", body)]
    if not methods:
        raise ValueError(f"no explicit virtual declarations: {name}")
    return {"version": v.group(1), "bases": normalize(m.group(1)), "methods": methods}

def compare(game, engine):
    result = []
    for header, classes in HEADERS.items():
        g = (game / header).read_text(encoding="utf-8", errors="strict")
        e = (engine / header).read_text(encoding="utf-8", errors="strict")
        for name, macro in classes.items():
            a, b = declarations(g, name, macro), declarations(e, name, macro)
            edits = []
            for tag, i, j, k, l in difflib.SequenceMatcher(None, a["methods"], b["methods"], autojunk=False).get_opcodes():
                if tag != "equal":
                    edits.append({"kind": tag, "game_index": i, "engine_index": k,
                                  "game": a["methods"][i:j], "engine": b["methods"][k:l]})
            result.append({"header": header, "class": name, "game_version": a["version"],
                           "engine_version": b["version"], "game_bases": a["bases"],
                           "engine_bases": b["bases"], "game_declarations": len(a["methods"]),
                           "engine_declarations": len(b["methods"]), "edits": edits,
                           "text_match": a == b})
    return result

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game-src", type=Path, default=Path(__file__).resolve().parents[2] / "src")
    p.add_argument("--engine-root", type=Path, required=True)
    p.add_argument("--strict", action="store_true", help="fail if any audited declaration or version differs")
    args = p.parse_args()
    result = compare(args.game_src, args.engine_root)
    print(json.dumps({"expected_engine_pin": PIN,
                      "scope": "Raw explicit virtual declarations, all conditional branches; no preprocessing, inherited slot expansion, compiler ABI or layout verification.",
                      "interfaces": result}, indent=2))
    return int(args.strict and not all(i["text_match"] for i in result))

if __name__ == "__main__":
    raise SystemExit(main())
