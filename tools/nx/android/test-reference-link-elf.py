#!/usr/bin/env python3
"""NDK ELF transport regression: isolated fixtures, never game link providers.

Build tiny real AArch64 DSOs in a temporary directory. Exercise the same
inventory, provider selection, extraction, strict link and postlink checks
used for actual reference APKs. No binaries persist or enter game artifacts.
"""
import argparse
import hashlib
import importlib.util
import json
import pathlib
import subprocess
import tempfile
import types
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("prepare", ROOT / "prepare-core-providers.py")
prepare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prepare)

def must_fail(fn, expected):
    try:
        fn()
    except ValueError as e:
        if expected not in str(e):
            raise
    else:
        raise AssertionError("unexpected success: " + expected)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cc", required=True)
    p.add_argument("--nm", required=True)
    p.add_argument("--readelf", default="readelf")
    a = p.parse_args()
    with tempfile.TemporaryDirectory(prefix="hidden-reference-elf-test-") as tmp:
        work = pathlib.Path(tmp)

        def run(*args):
            return subprocess.check_output([str(x) for x in args], text=True)

        def compile_c(name, source, extra=()):
            src = work / (name + ".c")
            out = work / name
            src.write_text(source)
            run(a.cc, "-fPIC", "-O1", *extra, src, "-o", out)
            return out

        def dso(name, source):
            return compile_c(name, source, ("-shared", "-nostdlib",
                "-Wl,--no-undefined,--pack-dyn-relocs=none,-soname," + name))

        tier0 = dso("libfixture_tier0.so", """
static int state;
void *g_pMemAlloc = &state;
void *CommandLine_Tier0(void) { return &state; }
""")
        vstdlib = dso("libfixture_vstdlib.so", """
static int state;
void *g_pThreadPool = &state;
void *KeyValuesSystem(void) { return &state; }
""")
        originals = [dso(n, "void *CreateInterface(void) { return 0; }")
                     for n in ("libclient.so", "libserver.so")]
        def pack(name, libraries):
            path = work / name
            with zipfile.ZipFile(path, "w") as z:
                for lib in libraries:
                    z.write(lib, "lib/arm64-v8a/" + lib.name)
            return path
        engine = pack("fixture-engine.apk", [tier0, vstdlib])
        game = pack("fixture-game.apk", originals)
        ei = prepare.inventory.inspect(engine, a.readelf)
        gi = prepare.inventory.inspect(game, a.readelf)
        manifest = {"revision": "isolated-fixture", "modules": [
            tier0.name, vstdlib.name, "libclient.so", "libserver.so"], "host_imports": []}
        reference = {
            "wrapper_revision": manifest["revision"],
            "engine": {"sha256": ei["sha256"], "arm64_modules": 2},
            "game": {"sha256": gi["sha256"], "arm64_modules": 2},
            "replacement_modules": {m["name"]: {"sha256": m["sha256"],
                "imports": len(m["imports"]), "exports": len(m["exports"])}
                for m in gi["libraries"]},
            "expected_loaded_modules": 4,
            "relocation_types": ["R_AARCH64_ABS64", "R_AARCH64_GLOB_DAT",
                                 "R_AARCH64_JUMP_SLOT", "R_AARCH64_RELATIVE"],
        }
        obj = compile_c("candidate.o", """
extern void *g_pMemAlloc, *g_pThreadPool;
extern void *CommandLine_Tier0(void), *KeyValuesSystem(void);
int CreateInterface(void) {
    return (g_pMemAlloc == CommandLine_Tier0()) +
           (g_pThreadPool == KeyValuesSystem());
}
""", ("-c",))
        raw = work / "unresolved.txt"
        raw.write_text(run(a.nm, "--undefined-only", obj))
        visible = work / "visible.txt"
        visible.write_text("CreateInterface\n")
        args = types.SimpleNamespace(engine=engine, game=game, readelf=a.readelf,
            unresolved=raw, visible=visible, directory=work / "extracted",
            report=work / "report.json", order=work / "order.txt")
        wrong = dict(reference, engine=dict(reference["engine"], sha256="0" * 64))
        must_fail(lambda: prepare.prepare(args, wrong, manifest), "fingerprint mismatch")
        assert not args.directory.exists()
        prepare.prepare(args, reference, manifest)
        order = args.order.read_text().splitlines()
        assert order == [tier0.name, vstdlib.name]
        for lib in (tier0, vstdlib):
            assert hashlib.sha256((args.directory / lib.name).read_bytes()).digest() == hashlib.sha256(lib.read_bytes()).digest()
        candidate = work / "candidate.so"
        base = [a.cc, "-shared", "-nostdlib",
                "-Wl,--no-undefined,--pack-dyn-relocs=none,-soname,libclient.so",
                str(obj), "-o", str(candidate)]
        failure = subprocess.run(base, capture_output=True, text=True)
        assert failure.returncode != 0 and "undefined symbol" in failure.stderr
        providers = [str(args.directory / n) for n in order]
        run(*base, "-Wl,--no-as-needed", *providers, "-Wl,--as-needed")
        check = types.SimpleNamespace(candidate=candidate, report=args.report, readelf=a.readelf)
        prepare.check_candidate(check, reference)
        report = json.loads(args.report.read_text())
        assert report["status"] == "strict_reference_link_shape_pass_runtime_abi_unverified"
        assert set(order).issubset(report["candidate_needed"])
        assert set(report["candidate_relocation_types"]).issubset(reference["relocation_types"])
        check.candidate = originals[0]
        must_fail(lambda: prepare.check_candidate(check, reference), "candidate must retain")
        print("AArch64 fixture: fingerprint rejection, real ELF inventory, exact provider extraction, strict link and dynamic import verification PASS")
        print("Fixture only; actual Android reference APKs and game modules were not linked by this test.")

if __name__ == "__main__":
    main()
