#!/usr/bin/env python3
"""Strict-link preparation using authorized, fingerprint-pinned real engine DSOs."""
import argparse
import hashlib
import importlib.util
import json
import pathlib
import re
import subprocess
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent

def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

audit = load("compare-apk-abi")
inventory = load("inventory-apks")

def choose_providers(engine, game, manifest, unresolved, visible):
    installed = {m["name"]: m for m in engine["libraries"]}
    installed.update({m["name"]: m for m in game["libraries"] if m["name"] in audit.SIDES.values()})
    selected = {}
    for symbol in sorted(audit.CORE_SERVICE_TYPES):
        if unresolved.get(symbol) != "U" or symbol in visible:
            raise ValueError(f"{symbol}: expected strong unresolved import, not local definition")
        if symbol in manifest["host_imports"]:
            raise ValueError(f"{symbol}: wrapper host precedence requires review")
        exact = []
        for name in manifest["modules"]:
            exports = installed[name]["exports"]
            if any(x.startswith(symbol + "@") for x in exports):
                raise ValueError(f"{symbol}: versioned export requires review in {name}")
            if symbol in exports:
                exact.append(name)
        if len(exact) != 1 or exact[0] in audit.SIDES.values():
            raise ValueError(f"{symbol}: expected one unchanged engine provider, found {exact}")
        evidence = audit.core_service_provider_evidence(symbol, exact, installed)[0]
        if evidence["status"] != "shape_matches_abi_unverified":
            raise ValueError(f"{symbol}: {evidence['status']} in {exact[0]}")
        if evidence["definitions"][0]["binding"] != "GLOBAL":
            raise ValueError(f"{symbol}: weak provider requires ownership review")
        if installed[exact[0]]["soname"] != exact:
            raise ValueError(f"{symbol}: provider SONAME does not match wrapper module")
        selected[symbol] = evidence
    order = [n for n in manifest["modules"] if n in {e["module"] for e in selected.values()}]
    return selected, order


def lookup_context(engine, game, manifest):
    # Original game modules are review hints, never actual providers.
    sides = set(audit.SIDES.values())
    base = {m["name"]: m for m in engine["libraries"]}
    originals = {m["name"]: m for m in game["libraries"]}
    return {"modules": manifest["modules"], "host": manifest["host_imports"],
            "unchanged": {n: {"exports": base[n]["exports"], "imports": base[n]["imports"]}
                          for n in manifest["modules"] if n not in sides},
            "original_exports": {n: originals[n]["exports"] for n in audit.SIDES.values()}}

def dynamic_lookup(symbols, module, context):
    """Final ELF lookup forecast, not a loader/ABI certificate."""
    from collections import Counter, defaultdict
    imports, exported = [], set()
    for line in symbols.splitlines():
        fields = line.split()
        if len(fields) < 8 or not re.fullmatch(r"\d+:", fields[0]):
            continue
        _, _, _, kind, binding, visibility, section, name = fields[:8]
        if section == "UND":
            imports.append((name, kind, binding))
        elif binding in ("GLOBAL", "WEAK") and visibility in ("DEFAULT", "PROTECTED"):
            exported.add(name)
    host = set(context["host"])
    providers = defaultdict(list)
    for n in context["modules"]:
        if n in context["unchanged"]:
            for name in context["unchanged"][n]["exports"]:
                providers[name].append(n)
    peer = next(n for n in audit.SIDES.values() if n != module)
    peer_exports = set(context["original_exports"][peer])
    rows = []
    for name, kind, binding in sorted(imports):
        base = name.split("@", 1)[0]
        choices = [n for n in providers[base] if n != module]
        winner = "wrapper_host_table" if base in host else choices[0] if choices else None
        if name != base:
            status = "versioned_import_review"
        elif binding not in ("GLOBAL", "WEAK"):
            status = "binding_review"
        elif winner == "wrapper_host_table":
            status = "host_name_match"
        elif winner:
            status = "unchanged_module_name_match"
        elif base in peer_exports:
            status = "peer_candidate_export_required"
        else:
            status = "no_exact_provider"
        rows.append({"symbol": name, "kind": kind, "binding": binding, "status": status,
                     "provisional_base_lookup": winner, "unchanged_owners": choices,
                     "peer_original_export": base in peer_exports})
    original = set(context["original_exports"][module])
    reverse = []
    for consumer in context["modules"]:
        if consumer not in context["unchanged"]:
            continue
        for name in sorted(set(context["unchanged"][consumer]["imports"]) & original):
            if name in host or any(n != consumer for n in providers[name]):
                continue
            status = ("candidate_export_present" if name in exported else
                      "peer_candidate_export_required" if name in peer_exports else
                      "candidate_export_missing")
            if "@" in name:
                status = "versioned_reverse_import_review"
            reverse.append({"consumer": consumer, "symbol": name, "status": status})
    return {"module": module, "import_counts": dict(Counter(r["status"] for r in rows)),
            "imports": rows, "exports": sorted(exported), "reverse_imports": reverse,
            "limitations": ["Exact dynamic names are not ABI evidence.",
                            "Version suffixes shown by readelf require raw loader-name review.",
                            "The other Hidden candidate is not yet evaluated.",
                            "Weak unresolved imports are not presumed safe.",
                            "Provider names alone do not prove public visibility or loader behavior."]}


def combined_lookup(client, server, manifest, ref):
    """Compare same-reference final candidates; names are not ABI proof."""
    from collections import Counter
    modules = manifest["modules"]
    host = set(manifest["host_imports"])
    sides = audit.SIDES
    reports = {"client": client, "server": server}
    for side, report in reports.items():
        if report["status"] != "strict_reference_link_shape_pass_runtime_abi_unverified":
            raise ValueError(f"{side}: final reference link has not passed")
        if report["candidate_loader_lookup"]["module"] != sides[side]:
            raise ValueError(f"{side}: candidate module mismatch")
        for role in ("engine", "game"):
            if report[f"reference_{role}_sha256"] != ref[role]["sha256"]:
                raise ValueError(f"{side}: reference fingerprint mismatch")
        if report["wrapper_revision"] != manifest["revision"]:
            raise ValueError(f"{side}: wrapper revision mismatch")
    for key in ("lookup_context_sha256", "services", "provider_order"):
        if client[key] != server[key]:
            raise ValueError(f"candidate reports disagree on {key}")
    lookups = {sides[s]: r["candidate_loader_lookup"] for s, r in reports.items()}
    exports = {name: set(row["exports"]) for name, row in lookups.items()}
    rows, reverse = [], {}
    for module, lookup in lookups.items():
        peer = next(n for n in lookups if n != module)
        for item in lookup["imports"]:
            name = item["symbol"]
            choices = set(item["unchanged_owners"])
            if name in exports[peer]:
                choices.add(peer)
            ordered = [n for n in modules if n != module and n in choices]
            winner = "wrapper_host_table" if name in host else ordered[0] if ordered else None
            if "@" in name:
                status = "versioned_import_review"
            elif item["binding"] not in ("GLOBAL", "WEAK"):
                status = "binding_review"
            elif winner is None:
                status = "missing_weak_review" if item["binding"] == "WEAK" else "missing_strong_review"
            elif len(ordered) + int(name in host) > 1:
                status = "multiple_provider_review"
            else:
                status = "exact_name_match"
            if name in audit.CORE_SERVICE_TYPES:
                if winner != client["services"][name]["module"] or status != "exact_name_match":
                    raise ValueError(f"{module}: core service ownership conflict: {name}")
            rows.append({"consumer": module, "symbol": name, "binding": item["binding"],
                         "status": status, "provisional_winner": winner, "module_owners": ordered})
        for item in lookup["reverse_imports"]:
            consumer, name = item["consumer"], item["symbol"]
            owners = [n for n in modules if n in exports and n != consumer and name in exports[n]]
            status = ("versioned_reverse_import_review" if "@" in name else
                      "multiple_provider_review" if len(owners) > 1 else
                      "exact_name_match" if owners else "missing_reverse_export_review")
            reverse[(consumer, name)] = {"consumer": consumer, "symbol": name,
                                        "status": status, "candidate_owners": owners}
    reverse_rows = [reverse[k] for k in sorted(reverse)]
    counts = dict(Counter(r["status"] for r in rows + reverse_rows))
    return {"status": "combined_name_review_runtime_abi_unverified",
            "reference_engine_sha256": ref["engine"]["sha256"],
            "reference_game_sha256": ref["game"]["sha256"],
            "wrapper_revision": manifest["revision"],
            "counts": counts, "imports": rows, "reverse_imports": reverse_rows,
            "limitations": ["Only candidate imports and original reverse obligations without unchanged alternatives are evaluated.",
                            "Versioned symbols require raw loader-name review.",
                            "Name matches are not visibility, relocation, vtable or ABI proof.",
                            "Missing or ambiguous non-core names require review before runtime admission."]}

def combine_reports(args):
    manifest = json.loads((ROOT / "wrapper-symbol-contract.json").read_text())
    ref = json.loads((ROOT / "apk-reference-contract.json").read_text())
    result = combined_lookup(json.loads(args.client.read_text()), json.loads(args.server.read_text()), manifest, ref)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print("Combined candidate lookup review:", json.dumps(result["counts"], sort_keys=True))

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def verify_inputs(args, ref, manifest):
    for role in ("engine", "game"):
        if digest(getattr(args, role)) != ref[role]["sha256"]:
            raise ValueError(f"{role}: reference APK fingerprint mismatch")
    engine = inventory.inspect(args.engine, args.readelf)
    game = inventory.inspect(args.game, args.readelf)
    verification = audit.verify_reference(engine, game, manifest, ref)
    return engine, game, verification

def preflight(args, ref=None, manifest=None):
    # Expected imports from the locked regression baseline, not actual object
    # evidence. The later strict link rechecks the real compiled objects.
    if ref is None:
        ref = json.loads((ROOT / "apk-reference-contract.json").read_text())
    if manifest is None:
        manifest = json.loads((ROOT / "wrapper-symbol-contract.json").read_text())
    engine, game, verification = verify_inputs(args, ref, manifest)
    expected = {name: "U" for name in audit.CORE_SERVICE_TYPES}
    selected, order = choose_providers(engine, game, manifest, expected, set())
    report = {"status": "reference_inputs_and_core_provider_shapes_pass_link_unverified",
              "reference": verification, "wrapper_revision": manifest["revision"],
              "reference_engine_sha256": engine["sha256"],
              "reference_game_sha256": game["sha256"],
              "services": selected, "provider_order": order}
    args.report.write_text(json.dumps(report, indent=2) + "\n")
    for symbol, evidence in selected.items():
        print(f"Reference core provider: {symbol} -> {evidence['module']}")
    print("Reference input fingerprints, layout and provider shape PASS; actual linkage unverified")

def prepare(args, ref=None, manifest=None):
    # Optional contracts are for isolated Python tests only. The CLI always
    # uses the committed reference fingerprints and pinned wrapper manifest.
    if ref is None:
        ref = json.loads((ROOT / "apk-reference-contract.json").read_text())
    if manifest is None:
        manifest = json.loads((ROOT / "wrapper-symbol-contract.json").read_text())
    engine, game, verification = verify_inputs(args, ref, manifest)
    selected, order = choose_providers(engine, game, manifest,
        audit.nm_names(args.unresolved.read_text()), set(args.visible.read_text().splitlines()))
    args.directory.mkdir(parents=True, exist_ok=False)
    expected = {m["name"]: m for m in engine["libraries"]}
    with zipfile.ZipFile(args.engine) as archive:
        for name in order:
            if not re.fullmatch(r"lib[A-Za-z0-9_+.\-]+\.so", name):
                raise ValueError("unexpected provider name")
            entry = archive.getinfo("lib/arm64-v8a/" + name)
            if entry.file_size != expected[name]["bytes"]:
                raise ValueError(f"provider size changed: {name}")
            data = archive.read(entry)
            if hashlib.sha256(data).hexdigest() != expected[name]["sha256"]:
                raise ValueError(f"provider fingerprint changed: {name}")
            (args.directory / name).write_bytes(data)
    # Private work directory only; never upload the full reference inventory.
    context = json.dumps(lookup_context(engine, game, manifest), sort_keys=True)
    (args.directory / "lookup-context.json").write_text(context)
    report = {"reference": verification, "reference_engine_sha256": engine["sha256"],
              "reference_game_sha256": game["sha256"], "services": selected,
              "wrapper_revision": manifest["revision"],
              "lookup_context_sha256": hashlib.sha256(context.encode()).hexdigest(),
              "provider_order": order, "status": "real_providers_selected_abi_unverified"}
    args.report.write_text(json.dumps(report, indent=2) + "\n")
    args.order.write_text("\n".join(order) + "\n")
    for symbol, e in selected.items():
        print(f"Real provider: {symbol} -> {e['module']} ({e['status']})")

def check_candidate(args, ref=None):
    report = json.loads(args.report.read_text())
    if ref is None:
        ref = json.loads((ROOT / "apk-reference-contract.json").read_text())
    def read(*flags):
        return subprocess.check_output([args.readelf, *flags, str(args.candidate)], text=True)
    symbols = read("--dyn-syms", "-W")
    records = inventory.service_symbols(symbols)
    for symbol in audit.CORE_SERVICE_TYPES:
        exact = records[symbol]
        if len(exact) != 1 or exact[0]["name"] != symbol or exact[0]["section"] != "UND" or exact[0]["binding"] != "GLOBAL":
            raise ValueError(f"{symbol}: candidate must retain one strong dynamic import")
    dynamic = read("-dW")
    sonames = re.findall(r"\(SONAME\).*?\[(.*?)\]", dynamic)
    if sonames != [args.module]:
        raise ValueError("candidate SONAME does not match requested game side")
    needed = re.findall(r"\(NEEDED\).*?\[(.*?)\]", dynamic)
    if not set(report["provider_order"]).issubset(needed):
        raise ValueError("candidate lost required provider DT_NEEDED entries")
    tags = set(re.findall(r"\(([A-Z0-9_]+)\)", dynamic))
    if any("ANDROID" in t or "RELR" in t for t in tags):
        raise ValueError("candidate has unsupported packed relocations")
    reloc = set(re.findall(r"\bR_AARCH64_[A-Z0-9_]+\b", read("-rW")))
    if reloc - set(ref["relocation_types"]):
        raise ValueError(f"candidate has unsupported relocations: {sorted(reloc)}")
    context_text = (args.directory / "lookup-context.json").read_text()
    if hashlib.sha256(context_text.encode()).hexdigest() != report["lookup_context_sha256"]:
        raise ValueError("lookup context fingerprint mismatch")
    context = json.loads(context_text)
    report["candidate_loader_lookup"] = dynamic_lookup(symbols, args.module, context)
    print("Provisional candidate loader lookup:", json.dumps(report["candidate_loader_lookup"]["import_counts"], sort_keys=True))
    report["candidate_needed"] = needed
    report["candidate_relocation_types"] = sorted(reloc)
    report["status"] = "strict_reference_link_shape_pass_runtime_abi_unverified"
    args.report.write_text(json.dumps(report, indent=2) + "\n")
    print("Reference-linked candidate dynamic import and relocation shape PASS; runtime ABI unverified")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare")
    for name in ("engine", "game", "unresolved", "visible", "directory", "report", "order"):
        p.add_argument("--" + name, required=True, type=pathlib.Path)
    p.add_argument("--readelf", default="readelf")
    p = sub.add_parser("check")
    for name in ("candidate", "report", "directory"):
        p.add_argument("--" + name, required=True, type=pathlib.Path)
    p.add_argument("--readelf", default="readelf")
    p.add_argument("--module", required=True, choices=tuple(audit.SIDES.values()))
    p = sub.add_parser("preflight")
    for name in ("engine", "game", "report"):
        p.add_argument("--" + name, required=True, type=pathlib.Path)
    p.add_argument("--readelf", default="readelf")
    p = sub.add_parser("combine")
    for name in ("client", "server", "output"):
        p.add_argument("--" + name, required=True, type=pathlib.Path)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args)
    elif args.command == "check":
        check_candidate(args)
    elif args.command == "preflight":
        preflight(args)
    else:
        combine_reports(args)

if __name__ == "__main__":
    main()
