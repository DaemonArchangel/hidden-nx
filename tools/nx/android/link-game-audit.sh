#!/usr/bin/env bash
# Audit real game object linkage. No fake providers or runnable payload.
set -euo pipefail
side="$1"
inputs="$(realpath "$2")"
out="$(realpath -m "$3")"
case "$side" in client|server) ;; *) exit 2;; esac
mkdir -p "$out" "$out/work"
bin="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/linux-x86_64/bin"
cc="$bin/aarch64-linux-android24-clang++"
"$cc" --version > "$out/compiler.txt"
# Each shard produces a tar of its stripped-debug, unmodified code objects.
# Verify the full source accounting and all object names again at the link boundary.
python3 - "$side" "$inputs" "$out" <<'PY'
import pathlib, sys, tarfile, shutil
side, inputs, out = sys.argv[1], pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
expected = None
seen = set()
for i in range(4):
    root = inputs / f"hidden-objects-{side}-{i}"
    paths = (root / "full-source-list.txt").read_text().splitlines()
    if expected is None:
        expected = paths
    if paths != expected:
        raise SystemExit("source inventory mismatch")
    shard = paths[i::4]
    rows = (root / "summary.tsv").read_text().splitlines()
    if rows != ["source\tresult"] + [p + "\tPASS" for p in shard]:
        raise SystemExit(f"non-green or mismatched shard {i}")
    names = {p.replace("/", "__") + ".o" for p in shard}
    with tarfile.open(root / "objects.tar.gz", "r:gz") as archive:
        members = archive.getmembers()
        if len(members) != len(names) or {m.name for m in members} != names:
            raise SystemExit(f"object inventory mismatch {i}")
        for m in members:
            if not m.isfile() or m.name in seen or "/" in m.name or "\\" in m.name:
                raise SystemExit("invalid object member")
            seen.add(m.name)
            with archive.extractfile(m) as src, (out / "work" / m.name).open("wb") as dst:
                shutil.copyfileobj(src, dst)
if len(seen) != len(expected):
    raise SystemExit("incomplete object coverage")
(out / "object-list.txt").write_text("\n".join(sorted(seen)) + "\n")
print(f"{side}: {len(seen)} verified game objects")
PY
# Response files avoid shell argument length limits.
(
 cd "$out/work"
 while IFS= read -r name; do
   "$bin/llvm-readelf" -h "$name" | grep -q 'AArch64'
   printf '%s\n' "$name"
 done < "$out/object-list.txt" > "$out/objects.rsp"
 "$bin/llvm-nm" --defined-only --extern-only --print-file-name @"$out/objects.rsp" > "$out/definitions.txt"
 "$bin/llvm-nm" --undefined-only --print-file-name @"$out/objects.rsp" > "$out/references.txt"
 # First combine real game objects to detect duplicate strong definitions and
 # derive actual unresolved references after intra-game symbol resolution.
 if "$bin/ld.lld" -r --error-limit=0 -o "$out/work/game-relocatable.o" @"$out/objects.rsp" > "$out/relocatable.log" 2>&1; then
   echo "relocatable PASS" | tee "$out/link-summary.txt"
   "$bin/llvm-nm" --undefined-only "$out/work/game-relocatable.o" > "$out/unresolved.txt"
   "$bin/llvm-nm" --undefined-only --demangle "$out/work/game-relocatable.o" > "$out/unresolved-demangled.txt"
   "$bin/llvm-readelf" -h "$out/work/game-relocatable.o" > "$out/relocatable-header.txt"
 else
   echo "relocatable FAIL" | tee "$out/link-summary.txt"
   sed -n '1,100p' "$out/relocatable.log"
   exit 1
 fi
 # First strict shared-library link attempt, only NDK system libraries.
 # Source SDK support and exact Android engine DSOs are not yet supplied.
 # Do not suppress undefined references and do not publish this output as a game DLL.
 if "$cc" -shared -Wl,--no-undefined,--error-limit=0,--pack-dyn-relocs=none -Wl,-soname,lib"$side".so -o "$out/work/lib$side.so" "$out/work/game-relocatable.o" -lm -ldl -lz -llog > "$out/shared-link.log" 2>&1; then
   echo "shared-link PASS (ABI/runtime unverified)" | tee -a "$out/link-summary.txt"
   "$bin/llvm-readelf" -h -d -r -W "$out/work/lib$side.so" > "$out/shared-elf.txt"
   "$bin/llvm-nm" -D --defined-only "$out/work/lib$side.so" > "$out/shared-exports.txt"
   grep -Eq '[[:space:]]T[[:space:]]+CreateInterface$' "$out/shared-exports.txt"
 else
   echo "shared-link FAIL (unresolved SDK/engine dependencies or linker errors)" | tee -a "$out/link-summary.txt"
   sed -n '1,100p' "$out/shared-link.log"
   exit 1
 fi
)
