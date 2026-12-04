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

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def prepare(args, ref=None, manifest=None):
    # Optional contracts are for isolated Python tests only. The CLI always
    # uses the committed reference fingerprints and pinned wrapper manifest.
    if ref is None:
        ref = json.loads((ROOT / "apk-reference-contract.json").read_text())
    if manifest is None:
        manifest = json.loads((ROOT / "wrapper-symbol-contract.json").read_text())
    for role in ("engine", "game"):
        if digest(getattr(args, role)) != ref[role]["sha256"]:
            raise ValueError(f"{role}: reference APK fingerprint mismatch")
    engine = inventory.inspect(args.engine, args.readelf)
    game = inventory.inspect(args.game, args.readelf)
    verification = audit.verify_reference(engine, game, manifest, ref)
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
    report = {"reference": verification, "reference_engine_sha256": engine["sha256"],
              "reference_game_sha256": game["sha256"], "services": selected,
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
    records = inventory.service_symbols(read("--dyn-syms", "-W"))
    for symbol in audit.CORE_SERVICE_TYPES:
        exact = records[symbol]
        if len(exact) != 1 or exact[0]["name"] != symbol or exact[0]["section"] != "UND" or exact[0]["binding"] != "GLOBAL":
            raise ValueError(f"{symbol}: candidate must retain one strong dynamic import")
    dynamic = read("-dW")
    needed = re.findall(r"\(NEEDED\).*?\[(.*?)\]", dynamic)
    if not set(report["provider_order"]).issubset(needed):
        raise ValueError("candidate lost required provider DT_NEEDED entries")
    tags = set(re.findall(r"\(([A-Z0-9_]+)\)", dynamic))
    if any("ANDROID" in t or "RELR" in t for t in tags):
        raise ValueError("candidate has unsupported packed relocations")
    reloc = set(re.findall(r"\bR_AARCH64_[A-Z0-9_]+\b", read("-rW")))
    if reloc - set(ref["relocation_types"]):
        raise ValueError(f"candidate has unsupported relocations: {sorted(reloc)}")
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
    for name in ("candidate", "report"):
        p.add_argument("--" + name, required=True, type=pathlib.Path)
    p.add_argument("--readelf", default="readelf")
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args)
    else:
        check_candidate(args)

if __name__ == "__main__":
    main()
