#!/usr/bin/env bash
set -euo pipefail
mode="$1"
out="$(realpath -m "$2")"
repo="$(cd "$(dirname "$0")/../../.." && pwd)"
case "$mode" in baseline|candidate|hidden|probe|constructor|exitprobe|boot) ;; *) exit 2;; esac
mkdir -p "$out"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
fetch_pin() {
  git init "$2"
  git -C "$2" remote add origin "$1"
  git -C "$2" fetch --depth=1 origin "$3"
  git -C "$2" checkout --detach FETCH_HEAD
  test "$(git -C "$2" rev-parse HEAD)" = "$3"
}
src="$work/css_nx"
hl2="$work/hl2_nx"
fetch_pin https://github.com/NaGaa95/css_nx.git "$src" 941fbb0c296fd3be58c03719a9db2f1d1c798986
git -C "$src" rev-parse HEAD > "$out/css-revision.txt"
cp "$src/LICENSE" "$out/css-license.txt"
dkp-pacman -Q > "$out/toolchain-packages.txt"
"$DEVKITPRO/devkitA64/bin/aarch64-none-elf-g++" --version > "$out/compiler.txt"
if [[ "$mode" != baseline ]]; then
  fetch_pin https://github.com/NaGaa95/hl2_nx.git "$hl2" 46158455bda776e654811a4c65fea6ac3cec1fde
  git -C "$hl2" rev-parse HEAD > "$out/hl2-revision.txt"
  cp "$hl2/LICENSE" "$out/hl2-license.txt"
  python3 "$repo/tools/nx/android/apply-hl2-improvements.py" "$src" "$hl2" | tee "$out/overlay.log"
  python3 "$repo/tools/nx/android/apply-tls-generation.py" "$src" | tee -a "$out/overlay.log"
  python3 "$repo/tools/nx/android/apply-wide-imports.py" --source "$src" --output "$out/candidate-host-imports.json" | tee -a "$out/overlay.log"
  if [[ "$mode" == hidden || "$mode" == probe || "$mode" == constructor || "$mode" == exitprobe || "$mode" == boot ]]; then
    python3 "$repo/tools/nx/android/apply-hidden-launcher.py" "$src" | tee -a "$out/overlay.log"
  fi
  if [[ "$mode" == probe || "$mode" == constructor || "$mode" == exitprobe || "$mode" == boot ]]; then
    loader_args=()
    if [[ "$mode" == boot ]]; then loader_args+=(--game-data); fi
    python3 "$repo/tools/nx/android/apply-loader-probe.py" "$src" "${loader_args[@]}" | tee -a "$out/overlay.log"
  fi
  if [[ "$mode" == constructor || "$mode" == exitprobe || "$mode" == boot ]]; then
    python3 "$repo/tools/nx/android/apply-constructor-probe.py" "$src" | tee -a "$out/overlay.log"
  fi
  if [[ "$mode" == exitprobe ]]; then
    python3 "$repo/tools/nx/android/apply-exit-probe.py" "$src" | tee -a "$out/overlay.log"
  fi
  if [[ "$mode" == boot ]]; then
    python3 "$repo/tools/nx/android/apply-boot-probe.py" "$src" | tee -a "$out/overlay.log"
  fi
  git -C "$src" diff > "$out/overlay.diff.txt"
  git -C "$src" status --short >> "$out/overlay.log"
fi
# Preserve upstream Switch 1 FastLoad logic and stock gameplay clock restoration.
grep -Fq 'cpu_boost(1);' "$src/source/main.c"
grep -Fq 'cpu_boost(0);' "$src/source/main.c"
grep -Fq 'socketInitializeDefault()' "$src/source/main.c"
make -C "$src" SWITCH2=0 -j2 2>&1 | tee "$out/build.log"
test -s "$src/css_nx.nro"
test -s "$src/css_nx.elf"
prefix="$DEVKITPRO/devkitA64/bin/aarch64-none-elf-"
"$prefix"readelf -h "$src/css_nx.elf" > "$out/elf-header.txt"
grep -q AArch64 "$out/elf-header.txt"
"$prefix"nm -n -C "$src/css_nx.elf" > "$out/symbols.txt"
if [[ "$mode" != baseline ]]; then
  grep -Eq '[[:space:]][Tt][[:space:]]+archive_cache_read$' "$out/symbols.txt"
  grep -Eq '[[:space:]][Tt][[:space:]]+archive_stdio_setup$' "$out/symbols.txt"
  python3 - "$out" <<'PY'
import json, pathlib, re, sys
out = pathlib.Path(sys.argv[1])
manifest = json.loads((out / "candidate-host-imports.json").read_text())
actual = set(re.findall(r"^[0-9a-fA-F]+\s+[TtWw]\s+(\w+)$", (out / "symbols.txt").read_text(), re.M))
wide = "wcslen wcschr wcsncpy wcscat wcsstr iswspace wcstod wcsncmp wcstol wcstoll towupper towlower wcsncat mbstowcs wcstombs iswalnum iswcntrl iswdigit wmemchr wmemcmp wcstoul wcstoull wcstof wcstold".split()
missing = set(wide) - actual
if missing or not set(wide).issubset(manifest["host_imports"]):
    raise SystemExit(f"wide import native symbol verification failed: {sorted(missing)}")
print("24 native wide-character symbols verified in Switch ELF")
PY
fi
if [[ "$mode" == constructor || "$mode" == exitprobe || "$mode" == boot ]]; then
  cp "$src/css_nx.nro" "$out/hidden_nx.nro"
  "$prefix"strings "$src/css_nx.elf" > "$out/launcher-strings.txt"
  grep -Fq "INIT PROBE COMPLETE" "$out/launcher-strings.txt"
  grep -Fq "INIT PROBE ctor begin" "$out/launcher-strings.txt"
  if [[ "$mode" == exitprobe ]]; then
    grep -Fq "EXIT PROBE native TLS restored" "$out/launcher-strings.txt"
    grep -Fq "EXIT PROBE libnx real entry" "$out/launcher-strings.txt"
    grep -Fq "EXIT PROBE userAppExit PASS" "$out/launcher-strings.txt"
  fi
  if [[ "$mode" == boot ]]; then
    grep -Fq "BOOT PROBE LauncherMainAndroid begin" "$out/launcher-strings.txt"
    grep -Fq "BOOT PROBE setArgs PASS" "$out/launcher-strings.txt"
    grep -Fq "BOOT PROBE first SDL GL swap returned" "$out/launcher-strings.txt"
    grep -Fxq "hidden2013/gameinfo.txt" "$out/launcher-strings.txt"
    cp "$src/css_nx.elf" "$out/hidden_nx.elf"
  fi
  grep -Fxq "/switch/hidden_nx" "$out/launcher-strings.txt"
elif [[ "$mode" == probe ]]; then
  cp "$src/css_nx.nro" "$out/hidden_nx.nro"
  "$prefix"strings "$src/css_nx.elf" > "$out/launcher-strings.txt"
  grep -Fq "PROBE COMPLETE" "$out/launcher-strings.txt"
  grep -Fxq "/switch/hidden_nx" "$out/launcher-strings.txt"
elif [[ "$mode" == hidden ]]; then
  cp "$src/css_nx.nro" "$out/hidden_nx.nro"
  "$prefix"strings "$src/css_nx.elf" > "$out/launcher-strings.txt"
  grep -Fxq "/switch/hidden_nx" "$out/launcher-strings.txt"
  grep -Fxq "hidden2013/gameinfo.txt" "$out/launcher-strings.txt"
  grep -Fxq "hidden2013/legacy/maps" "$out/launcher-strings.txt"
else
  cp "$src/css_nx.nro" "$out/"
fi
find "$src" -name '*.map' -exec cp '{}' "$out/" \;
(cd "$out" && sha256sum *.nro > SHA256SUMS.txt)
