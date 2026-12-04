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
SHARED_SERVICES = (
    "g_pMemAlloc", "CommandLine_Tier0", "KeyValuesSystem",
    "g_pThreadPool", "DestroyThreadPool", "g_pVCR",
    "g_ClockSpeed", "g_VProfCurrentProfile", "g_pParticleSystemMgr",
)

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

def verify_reference(engine, game, manifest, reference):
    if manifest["revision"] != reference["wrapper_revision"]:
        raise ValueError("wrapper revision does not match reference")
    for role, apk in (("engine", engine), ("game", game)):
        expected = reference[role]
        if apk["sha256"] != expected["sha256"]:
            raise ValueError(f"{role} APK fingerprint mismatch")
        if len(apk["libraries"]) != expected["arm64_modules"]:
            raise ValueError(f"{role} ARM64 module count mismatch")
    base = {m["name"]: m for m in engine["libraries"]}
    css = {m["name"]: m for m in game["libraries"]}
    if len(base) != len(engine["libraries"]) or len(css) != len(game["libraries"]):
        raise ValueError("duplicate reference module")
    for name, expected in reference["replacement_modules"].items():
        m = css.get(name)
        if not m or m["sha256"] != expected["sha256"] or "CreateInterface" not in m["exports"]:
            raise ValueError(f"reference game module mismatch: {name}")
        for key in ("imports", "exports"):
            if key in expected and len(m[key]) != expected[key]:
                raise ValueError(f"reference {key} count mismatch: {name}")
    installed = {**base, **{n: css[n] for n in SIDES.values()}}
    modules = manifest["modules"]
    if len(modules) != reference["expected_loaded_modules"] or len(set(modules)) != len(modules) or any(n not in installed for n in modules):
        raise ValueError("missing or changed wrapper module set")
    allowed = set(reference["relocation_types"])
    for name in modules:
        module = installed[name]
        if set(module["relocation_types"]) - allowed:
            raise ValueError(f"unexpected relocation type: {name}")
        if any("ANDROID" in t or "RELR" in t for t in module["dynamic_tags"]):
            raise ValueError(f"unexpected packed relocations: {name}")
    return {"status": "reference_fingerprints_and_layout_match", "loaded_modules": len(modules)}

# Type/size evidence narrows the risk but cannot establish C++ vtable ABI.
CORE_SERVICE_TYPES = {"CommandLine_Tier0": "FUNC", "KeyValuesSystem": "FUNC",
                      "g_pMemAlloc": "OBJECT", "g_pThreadPool": "OBJECT"}

def core_service_provider_evidence(symbol, providers, installed):
    expected = CORE_SERVICE_TYPES[symbol]
    rows = []
    for name in providers:
        module = installed[name]
        records = module.get("shared_service_symbols")
        if records is None:
            status, exact = "metadata_unavailable", []
        else:
            exact = [r for r in records.get(symbol, []) if r["name"] == symbol
                     and r["section"] != "UND" and r["binding"] in ("GLOBAL", "WEAK")]
            if len(exact) != 1:
                status = "missing_or_ambiguous_exact_definition"
            else:
                entry = exact[0]
                if entry["visibility"] not in ("DEFAULT", "PROTECTED"):
                    status = "nonpublic_definition_review"
                elif entry["kind"] != expected:
                    status = "symbol_type_mismatch"
                elif expected == "OBJECT" and entry["size"] != 8:
                    status = "pointer_storage_size_mismatch"
                else:
                    status = "shape_matches_abi_unverified"
        rows.append({"module": name, "module_sha256": module["sha256"],
                     "expected_type": expected, "expected_size": 8 if expected == "OBJECT" else None,
                     "status": status, "definitions": exact})
    return rows

def audit_shared_services(installed, manifest, unresolved, visible):
    """Flag ownership risks without treating pre-link definitions as exports."""
    modules = manifest["modules"]
    host = set(manifest["host_imports"])
    side_by_module = {name: side for side, name in SIDES.items()}
    known = visible is not None and all(visible.get(s) is not None for s in SIDES)
    rows = []
    for symbol in SHARED_SERVICES:
        external = [name for name in modules if name not in side_by_module
                    and name in installed and symbol in installed[name]["exports"]]
        original = [name for name in modules if name in installed
                    and symbol in installed[name]["exports"]]
        candidate = [name for name in modules if name in side_by_module and
                     visible is not None and visible.get(side_by_module[name]) is not None
                     and symbol in visible[side_by_module[name]]]
        imports = [s for s in SIDES if symbol in unresolved.get(s, {})]
        external_consumers = [name for name in modules if name not in side_by_module
                              and name in installed and symbol in installed[name].get("imports", [])]
        order = [name for name in modules if name in external or name in candidate]
        # Host first, then load order excluding importer. Local linked
        # references can bypass lookup entirely.
        provisional = {}
        for side in imports:
            choices = [name for name in order if name != SIDES[side]]
            provisional[side] = ("wrapper_host_table" if symbol in host else
                                 choices[0] if choices else None)
        risks = []
        if candidate and (external or symbol in host or len(candidate) > 1):
            risks.append("possible_split_ownership")
        if len(external) > 1:
            risks.append("multiple_external_providers")
        if not known:
            risks.append("candidate_visibility_incomplete")
        if known and not order and symbol not in host and (imports or external_consumers):
            risks.append("no_exact_provider_in_inventory")
        if any(name not in order for name in original if name in side_by_module):
            risks.append("original_game_provider_not_retained" if known else "original_game_provider_needs_review")
        rows.append({"symbol": symbol, "host_table": symbol in host,
                     "original_providers": original, "external_providers": external,
                     "candidate_visible_definitions": candidate,
                     "candidate_visibility_complete": known,
                     "candidate_importers": imports, "external_importers": external_consumers,
                     "provisional_lookup_for_candidate_imports": provisional,
                     "review_flags": risks,
                     "core_provider_evidence": core_service_provider_evidence(symbol, external, installed)
                     if symbol in CORE_SERVICE_TYPES else []})
    return rows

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
        "shared_service_ownership_audit": audit_shared_services(installed, manifest, unresolved, visible),
        "limitations": [
            "Pre-final-link names include compiler/runtime imports that may be resolved by NDK libraries.",
            "Baseline client/server are excluded as providers; cross-candidate imports not evaluated.",
            "Weak symbols are not assumed safe: pinned wrapper taints unresolved relocations.",
            "Versioned export aliases are not counted as resolved.",
            "Export name matches do not prove ABI, allocator, interface layout or relocation compatibility.",
            "Wrapper host table presence does not establish correct behavior or successful linking.",
            "Shared-service lookup is provisional: host first, then pinned module load order excluding importer. Local definitions may bind directly; candidate visibility is pre-link only. Versioned names and actual ABI ownership require separate review.",
            "Reverse audit covers exact-name baseline game exports used by unchanged loaded modules without another exact provider; pre-link visible definitions are not final exports.",
        ],
    }

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("inventory", type=pathlib.Path, help="inventory-apks.py JSON, engine first, CS:S second")
    p.add_argument("--client", required=True, type=pathlib.Path, help="client diagnostic ZIP")
    p.add_argument("--server", required=True, type=pathlib.Path, help="server diagnostic ZIP")
    p.add_argument("--output", required=True, type=pathlib.Path)
    p.add_argument("--require-reference", action="store_true", help="require exact reviewed APK fingerprints and wrapper layout")
    a = p.parse_args()
    engine, game = json.loads(a.inventory.read_text())
    manifest = json.loads(pathlib.Path(__file__).with_name("wrapper-symbol-contract.json").read_text())
    visible = {s: diagnostic(getattr(a, s), "candidate-visible-definitions.txt", optional=True) for s in SIDES}
    result = compare(engine, game, {s: diagnostic(getattr(a, s)) for s in SIDES}, manifest, visible)
    if a.require_reference:
        reference = json.loads(pathlib.Path(__file__).with_name("apk-reference-contract.json").read_text())
        result["reference_verification"] = verify_reference(engine, game, manifest, reference)
    a.output.write_text(json.dumps(result, indent=2) + "\n")
    for side, row in result["candidate_import_audit"].items():
        print(side, json.dumps(row["counts"], sort_keys=True))
    print("Reverse imports:", json.dumps(result["reverse_import_audit"]["counts"], sort_keys=True))
    print("Missing wrapper modules:", result["missing_wrapper_modules"])
    for row in result["shared_service_ownership_audit"]:
        print("Shared service:", row["symbol"], "external:", row["external_providers"],
              "candidate:", row["candidate_visible_definitions"], "review:", row["review_flags"])
        for evidence in row["core_provider_evidence"]:
            print("  Provider shape:", evidence["module"], evidence["status"])

if __name__ == "__main__":
    main()
