#!/usr/bin/env python3
"""Compare real Hidden link diagnostics with locally inventoried Android APKs.
Metadata only. Does not link, execute or certify binary compatibility.
"""
import argparse
import json
import pathlib
import zipfile
from collections import defaultdict

SIDES = {"client": "libclient.so", "server": "libserver.so"}

def nm_names(text):
    result = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        kind, name = line.split(None, 1)
        if kind not in ("U", "w", "v"):
            raise ValueError(f"unexpected undefined nm record: {line}")
        result[name] = kind
    return result

def diagnostic(path, filename="support-unresolved.txt", optional=False):
    with zipfile.ZipFile(path) as z:
        entries = [n for n in z.namelist() if pathlib.PurePosixPath(n).name == filename]
        if optional and not entries:
            return None
        if len(entries) != 1:
            raise ValueError(f"{path}: expected exactly one {filename}")
        entry = entries[0]
        if z.getinfo(entry).file_size > 4 * 1024 * 1024:
            raise ValueError("unexpected diagnostic size")
        raw = z.read(entry).decode("utf-8")
        if filename == "support-unresolved.txt":
            return nm_names(raw)
        return set(raw.splitlines())

def compare(engine, game, unresolved, manifest, visible=None):
    # Mirror documented APK overlay order; baseline CS:S game modules are
    # deliberately removed from providers since Hidden replaces both of them.
    def index(apk):
        libs = apk["libraries"]
        result = {m["name"]: m for m in libs}
        if len(result) != len(libs):
            raise ValueError("duplicate library name")
        return result
    base = index(engine)
    css = index(game)
    for name in SIDES.values():
        if name not in css:
            raise ValueError(f"missing baseline game library: {name}")
    installed = {**base, **{name: css[name] for name in SIDES.values()}}
    providers = defaultdict(list)
    aliases = defaultdict(set)
    for name in manifest["modules"]:
        if name in SIDES.values() or name not in installed:
            continue
        for symbol in installed[name]["exports"]:
            providers[symbol].append(name)
            if "@" in symbol:
                aliases[symbol.split("@", 1)[0]].add(name)
    host = set(manifest["host_imports"])
    report = {}
    for side, names in unresolved.items():
        categories = defaultdict(list)
        for symbol, kind in sorted(names.items()):
            row = {"symbol": symbol, "binding": "strong" if kind == "U" else "weak"}
            if symbol in host:
                category = "wrapper_host_table"
            elif symbol in providers:
                category = "external_engine_export"
                row["providers"] = providers[symbol]
            elif symbol in aliases:
                category = "versioned_export_review"
                row["providers"] = sorted(aliases[symbol])
            else:
                category = "not_found_in_external_providers"
            categories[category].append(row)
        report[side] = {
            "baseline_module": css[SIDES[side]]["sha256"],
            "counts": {k: len(v) for k, v in sorted(categories.items())},
            "symbols": dict(categories),
        }
    # Reverse dependencies: unchanged modules may import symbols from the
    # original game modules. Compare only exact names; do not normalize versions
    # or assume a relocatable definition will become an exported dynamic symbol.
    baseline = defaultdict(list)
    for side, name in SIDES.items():
        for symbol in css[name]["exports"]:
            baseline[symbol].append(side)
    reverse = []
    for name in manifest["modules"]:
        if name in SIDES.values() or name not in installed:
            continue
        for symbol in sorted(set(installed[name].get("imports", []))):
            if symbol not in baseline or symbol in host or symbol in providers:
                continue
            row = {"consumer": name, "symbol": symbol, "baseline_providers": baseline[symbol]}
            if visible is None or any(visible.get(s) is None for s in SIDES):
                row["status"] = "candidate_visibility_unavailable"
            else:
                row["candidate_providers"] = [s for s in SIDES if symbol in visible[s]]
                row["status"] = "candidate_definition_present" if row["candidate_providers"] else "candidate_definition_missing"
            reverse.append(row)
    reverse_counts = defaultdict(int)
    for row in reverse:
        reverse_counts[row["status"]] += 1
    return {
        "wrapper_revision": manifest["revision"],
        "engine_apk_sha256": engine["sha256"],
        "game_apk_sha256": game["sha256"],
        "missing_wrapper_modules": [n for n in manifest["modules"] if n not in installed],
        "candidate_import_audit": report,
        "reverse_import_audit": {"counts": dict(sorted(reverse_counts.items())), "symbols": reverse},
        "limitations": [
            "Pre-final-link names include compiler/runtime imports that may be resolved by NDK libraries.",
            "Baseline client/server are excluded as providers; cross-candidate imports not evaluated.",
            "Weak symbols are not assumed safe: pinned wrapper taints unresolved relocations.",
            "Versioned export aliases are not counted as resolved.",
            "Export name matches do not prove ABI, allocator, interface layout or relocation compatibility.",
            "Wrapper host table presence does not establish correct behavior or successful linking.",
            "Reverse audit covers exact-name baseline game exports used by unchanged loaded modules without another exact provider; pre-link visible definitions are not final exports.",
        ],
    }

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("inventory", type=pathlib.Path, help="inventory-apks.py JSON, engine first, CS:S second")
    p.add_argument("--client", required=True, type=pathlib.Path, help="client diagnostic ZIP")
    p.add_argument("--server", required=True, type=pathlib.Path, help="server diagnostic ZIP")
    p.add_argument("--output", required=True, type=pathlib.Path)
    a = p.parse_args()
    engine, game = json.loads(a.inventory.read_text())
    manifest = json.loads(pathlib.Path(__file__).with_name("wrapper-symbol-contract.json").read_text())
    visible = {s: diagnostic(getattr(a, s), "candidate-visible-definitions.txt", optional=True) for s in SIDES}
    result = compare(engine, game, {s: diagnostic(getattr(a, s)) for s in SIDES}, manifest, visible)
    a.output.write_text(json.dumps(result, indent=2) + "\n")
    for side, row in result["candidate_import_audit"].items():
        print(side, json.dumps(row["counts"], sort_keys=True))
    print("Reverse imports:", json.dumps(result["reverse_import_audit"]["counts"], sort_keys=True))
    print("Missing wrapper modules:", result["missing_wrapper_modules"])

if __name__ == "__main__":
    main()
