#!/usr/bin/env bash
# Audit real game object linkage. No fake providers or runnable payload.
set -euo pipefail
root="$(cd "$(dirname "$0")/../../.." && pwd)"
side="$1"
inputs="$(realpath "$2")"
out="$(realpath -m "$3")"
mode="${4:-strict}"
case "$mode" in regression|strict|strict-reference) ;; *) echo "Invalid link mode: $mode"; exit 2;; esac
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
   # Avoid grep -q closing LLVM stdout early under set -o pipefail.
   if ! "$bin/llvm-readelf" -h "$name" > "$out/current-object-header.txt" 2>> "$out/object-verification.log"; then
     echo "readelf failed: $name" | tee -a "$out/object-verification.log" >&2
     exit 1
   fi
   if ! grep -Eq 'Machine:.*AArch64' "$out/current-object-header.txt" ||
      ! grep -Eq 'Type:.*REL' "$out/current-object-header.txt"; then
     echo "non-AArch64 or non-relocatable object: $name" | tee -a "$out/object-verification.log" >&2
     exit 1
   fi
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
 # Verify actual same-run SDK archives before lazy extraction.
 # dt_recv/dt_send now compile with game side flags. Keep standalone
 # datatables as a compile regression, not a redundant link provider.
 # Reviewed Android donor subsets, compiled against Hidden headers.
 libraries=(tier1 mathlib choreoobjects donor_tier2 donor_tier3 p4helpers_nx threadfastmutex_nx threadlocal_nx threadspinrwlock_nx threadrwlock_nx threadevent_nx workerprotocol_nx threadlifecycle_nx donor_random platformclock_nx scratchalloc_nx donor_vprof)
 if [[ "$side" == client ]]; then
   libraries+=(vgui_controls matsys_controls jigglebones_client donor_imageformat donor_dmx donor_particles_core donor_vtf)
 else
   libraries+=(donor_dmx donor_particles_server)
 fi
 archives=()
 : > "$out/support-archive-sha256.txt"
 : > "$out/support-archive-definitions.txt"
 : > "$out/support-archive-references.txt"
 for lib in "${libraries[@]}"; do
   archive="$inputs/hidden-support-$lib-archive/lib$lib.a"
   test -s "$archive"
   "$bin/llvm-ar" t "$archive" > "$out/$lib-members.txt"
   sed 's|/|__|g; s/$/.o/' "$root/tools/nx/android/support/$lib.txt" | LC_ALL=C sort > "$out/$lib-expected.txt"
   LC_ALL=C sort "$out/$lib-members.txt" > "$out/$lib-actual.txt"
   diff -u "$out/$lib-expected.txt" "$out/$lib-actual.txt"
   "$bin/llvm-readelf" -h "$archive" > "$out/$lib-headers.txt"
   test "$(grep -c 'Machine:.*AArch64' "$out/$lib-headers.txt")" = "$(wc -l < "$out/$lib-members.txt")"
   test "$(grep -c 'Type:.*REL' "$out/$lib-headers.txt")" = "$(wc -l < "$out/$lib-members.txt")"
   sha256sum "$archive" >> "$out/support-archive-sha256.txt"
   "$bin/llvm-nm" --defined-only --extern-only --print-file-name "$archive" >> "$out/support-archive-definitions.txt"
   "$bin/llvm-nm" --undefined-only --print-file-name "$archive" >> "$out/support-archive-references.txt"
   archives+=("$archive")
 done
 # Grouped archive extraction resolves circular SDK dependencies without
 # forcing unused code into the game or masking unresolved imports.
 if "$bin/ld.lld" -r --error-limit=0 -Map="$out/support-link-map.txt" -o "$out/work/game-with-support.o" "$out/work/game-relocatable.o" --start-group "${archives[@]}" --end-group > "$out/support-link.log" 2>&1; then
   echo "support-relocatable PASS" | tee -a "$out/link-summary.txt"
 else
   echo "support-relocatable FAIL" | tee -a "$out/link-summary.txt"
   sed -n '1,100p' "$out/support-link.log"
   exit 1
 fi
 # Preserve the original strict link, and create a second support partial link
 # with only the random translation unit's initialization priority corrected.
 # The donor archive was validated above; never rewrite the source artifact.
 if [[ "$mode" == strict-reference && "${HIDDEN_NX_RANDOM_INIT_PRIORITY:-0}" == 1 ]]; then
   priority="$out/work/random-init-priority"
   mkdir "$priority"
   original="$inputs/hidden-support-donor_random-archive/libdonor_random.a"
   member=vstdlib__random.cpp.o
   test "$("$bin/llvm-ar" t "$original")" = "$member"
   "$bin/llvm-ar" p "$original" "$member" > "$priority/original.o"
   "$bin/llvm-readelf" -SW "$priority/original.o" > "$out/random-init-original-sections.txt"
   "$bin/llvm-nm" --defined-only "$priority/original.o" > "$out/random-init-original-symbols.txt"
   grep -Eq '[[:space:]]t[[:space:]]+_GLOBAL__sub_I_random\.cpp$' "$out/random-init-original-symbols.txt"
   grep -Eq '[[:space:]]\.init_array[[:space:]]+INIT_ARRAY[[:space:]].*[[:space:]]000008[[:space:]]' "$out/random-init-original-sections.txt"
   "$bin/llvm-objcopy" --rename-section .init_array=.init_array.00101 "$priority/original.o" "$priority/$member"
   "$bin/llvm-readelf" -SW "$priority/$member" > "$out/random-init-priority-sections.txt"
   grep -Eq '[[:space:]]\.init_array\.00101[[:space:]]+INIT_ARRAY[[:space:]].*[[:space:]]000008[[:space:]]' "$out/random-init-priority-sections.txt"
   "$bin/llvm-readelf" -rW "$priority/$member" > "$out/random-init-priority-relocations.txt"
   "$bin/llvm-ar" rcs "$priority/libdonor_random.a" "$priority/$member"
   sha256sum "$original" "$priority/libdonor_random.a" "$priority/original.o" "$priority/$member" > "$out/random-init-provenance.txt"
   priority_archives=()
   for archive in "${archives[@]}"; do
     if [[ "$archive" == "$original" ]]; then
       priority_archives+=("$priority/libdonor_random.a")
     else
       priority_archives+=("$archive")
     fi
   done
   "$bin/ld.lld" -r --error-limit=0 -Map="$out/support-priority-link-map.txt" -o "$out/work/game-with-support-priority.o" "$out/work/game-relocatable.o" --start-group "${priority_archives[@]}" --end-group > "$out/support-priority-link.log" 2>&1
   "$bin/llvm-readelf" -SW "$out/work/game-with-support-priority.o" > "$out/support-priority-sections.txt"
   grep -Eq '[[:space:]]\.init_array\.00101[[:space:]]+INIT_ARRAY[[:space:]]' "$out/support-priority-sections.txt"
   echo "$side random initializer priority partial link PASS"
 fi
 "$bin/llvm-nm" --undefined-only "$out/work/game-with-support.o" > "$out/support-unresolved.txt"
 "$bin/llvm-nm" --undefined-only --demangle "$out/work/game-with-support.o" > "$out/support-unresolved-demangled.txt"
 # Expose exact raw import names and binding for metadata-only APK comparison.
 echo "BEGIN RAW CANDIDATE IMPORTS ($side)"
 cat "$out/support-unresolved.txt"
 echo "END RAW CANDIDATE IMPORTS ($side)"
 # Collect externally visible definitions before final shared linking.
 # This is a candidate export set, not a dynamic symbol table or ABI proof.
 "$bin/llvm-readelf" --symbols --wide "$out/work/game-with-support.o" |
   awk '$5 ~ /^(GLOBAL|WEAK)$/ && $6 ~ /^(DEFAULT|PROTECTED)$/ && $7 != "UND" && NF >= 8 {print $8}' |
   LC_ALL=C sort -u > "$out/candidate-visible-definitions.txt"
 test -s "$out/candidate-visible-definitions.txt"
 if grep -Fxq CreateInterface "$out/candidate-visible-definitions.txt"; then
   echo "CreateInterface candidate visibility PASS" | tee -a "$out/link-summary.txt"
 else
   echo "CreateInterface candidate visibility FAIL" | tee -a "$out/link-summary.txt"
   exit 1
 fi
 python3 - "$out" <<'PY'
import pathlib, sys
out = pathlib.Path(sys.argv[1])
def names(path):
    return {line.split(None, 1)[1] for line in path.read_text().splitlines() if line.strip()}
before = names(out / "unresolved.txt")
after = names(out / "support-unresolved.txt")
for file, values in [("resolved-by-support.txt", before-after), ("introduced-by-support.txt", after-before), ("remaining-after-support.txt", after)]:
    (out / file).write_text("".join(name + "\n" for name in sorted(values)))
message = f"game-only unresolved={len(before)}; resolved={len(before-after)}; new={len(after-before)}; remaining={len(after)}"
print(message)
with (out / "link-summary.txt").open("a") as f:
    print(message, file=f)
PY
 # Strict shared-library link still requires all real engine/SDK providers.
 provider_args=()
 if [[ "$mode" == strict-reference ]]; then
   : "${HIDDEN_NX_ENGINE_APK:?authorized reference engine APK required}"
   : "${HIDDEN_NX_GAME_APK:?authorized reference game APK required}"
   python3 "$root/tools/nx/android/prepare-core-providers.py" prepare \
     --engine "$HIDDEN_NX_ENGINE_APK" --game "$HIDDEN_NX_GAME_APK" \
     --unresolved "$out/support-unresolved.txt" --visible "$out/candidate-visible-definitions.txt" \
     --directory "$out/work/reference-providers" --report "$out/reference-provider-plan.json" \
     --order "$out/reference-provider-order.txt"
   provider_args+=(-Wl,--no-as-needed)
   while IFS= read -r name; do
     provider_args+=("$out/work/reference-providers/$name")
   done < "$out/reference-provider-order.txt"
   provider_args+=(-Wl,--as-needed)
 fi
 if "$cc" -shared -Wl,--no-undefined,--error-limit=0,--pack-dyn-relocs=none -Wl,-soname,lib"$side".so -o "$out/work/lib$side.so" "$out/work/game-with-support.o" "${provider_args[@]}" -lm -ldl -lz -llog > "$out/shared-link.log" 2>&1; then
   if [[ "$mode" == strict-reference ]]; then
     python3 "$root/tools/nx/android/prepare-core-providers.py" check \
       --candidate "$out/work/lib$side.so" --report "$out/reference-provider-plan.json" \
       --directory "$out/work/reference-providers" --module "lib$side.so"
   fi
   echo "shared-link PASS (ABI/runtime unverified)" | tee -a "$out/link-summary.txt"
   "$bin/llvm-readelf" -h -d -r -W "$out/work/lib$side.so" > "$out/shared-elf.txt"
   "$bin/llvm-nm" -D --defined-only "$out/work/lib$side.so" > "$out/shared-exports.txt"
   grep -Eq '[[:space:]]T[[:space:]]+CreateInterface$' "$out/shared-exports.txt"
 else
   echo "shared-link FAIL (unresolved SDK/engine dependencies or linker errors)" | tee -a "$out/link-summary.txt"
   # Surface the full unique strict-link error inventory in CI, while keeping
   # complete reference diagnostics in the artifact.
   grep -E '(^|[[:space:]])(ld.lld|clang\+\+): error:' "$out/shared-link.log" > "$out/strict-link-errors.txt" || true
   cat "$out/strict-link-errors.txt"
   rm -f "$out/work/lib$side.so"
   if [[ "$mode" == regression ]]; then
     python3 "$root/tools/nx/android/classify-link-blockers.py" "$side" "$out"
     echo "Development dependency regression check PASS; final shared link BLOCKED" | tee -a "$out/link-summary.txt"
     if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
       printf "### %s: final shared link BLOCKED\n\nKnown unresolved dependencies only; **no runnable library produced**. Strict link was attempted and failed.\n" "$side" >> "$GITHUB_STEP_SUMMARY"
     fi
     exit 0
   fi
   exit 1
 fi
)
