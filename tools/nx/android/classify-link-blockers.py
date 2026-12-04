#!/usr/bin/env python3
"""Regression-only classification of an unsuccessful strict linker invocation."""
import argparse
import json
import pathlib
import re

PREFIX = "ld.lld: error: undefined symbol: "
DRIVER = re.compile(r"clang\+\+: error: linker command failed with exit code 1(?: \(use -v to see invocation\))?")

def classify(log, raw, baseline):
    names = set()
    other = []
    drivers = 0
    for line in log.splitlines():
        line = line.strip()
        if line.startswith(PREFIX):
            names.add(line[len(PREFIX):])
        elif DRIVER.fullmatch(line):
            drivers += 1
        elif re.search(r"\b(?:error|fatal error):", line, re.I) or re.search(r"\b(?:segmentation fault|killed|aborted|stack dump)\b", line, re.I):
            other.append(line)
    new = sorted(names - set(baseline["known_undefined"]))
    raw_names = {line.strip() for line in raw.splitlines() if line.strip()}
    count = len(raw_names)
    reasons = []
    if new:
        reasons.append("new undefined symbols: " + "; ".join(new))
    if other:
        reasons.append("other linker errors: " + "; ".join(other))
    if not names or drivers != 1:
        reasons.append("unrecognized linker failure")
    # An exact reviewed raw inventory catches name substitutions even when
    # the count falls. Standard runtime imports still require explicit review.
    if "reviewed_raw_undefined" in baseline:
        new_raw = sorted(raw_names - set(baseline["reviewed_raw_undefined"]))
        if new_raw:
            reasons.append("new raw undefined names: " + "; ".join(new_raw))
    if count > baseline["max_raw_undefined"]:
        reasons.append(f"raw undefined count increased: {count}")
    return reasons, len(names), count

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("side", choices=["client", "server"])
    p.add_argument("out", type=pathlib.Path)
    a = p.parse_args()
    baseline = json.loads(pathlib.Path(__file__).with_name("known-link-blockers.json").read_text())["sides"][a.side]
    reasons, count, raw = classify((a.out / "shared-link.log").read_text(), (a.out / "remaining-after-support.txt").read_text(), baseline)
    status = "REGRESSION" if reasons else "BLOCKED: known unresolved dependencies; NOT a linked or runnable build"
    message = f"{status}; strict undefined diagnostics={count}; raw unresolved={raw}"
    print(message)
    for reason in reasons:
        print(reason)
    (a.out / "dependency-regression.txt").write_text(message + "\n" + "\n".join(reasons) + "\n")
    return int(bool(reasons))

if __name__ == "__main__":
    raise SystemExit(main())
