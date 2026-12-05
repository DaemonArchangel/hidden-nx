#!/usr/bin/env python3
"""Verify a completed trusted coverage run before reusing its object artifacts."""
import argparse
import json
import pathlib
import re

WORKFLOW_ID = 440126086
WORKFLOW_NAME = "Hidden-NX Android ARM64 full game object coverage"
BRANCH = "nx-android-compat"

def verify(data, repository, run_id):
    if not re.fullmatch(r"[0-9]+", run_id):
        raise ValueError("invalid coverage run ID")
    if not (
        data.get("id") == int(run_id)
        and data.get("workflow_id") == WORKFLOW_ID
        and data.get("name") == WORKFLOW_NAME
        and data.get("head_branch") == BRANCH
        and (data.get("head_repository") or {}).get("full_name") == repository
        and (data.get("repository") or {}).get("full_name") == repository
        and data.get("event") == "push"
        and data.get("status") == "completed"
        and data.get("conclusion") == "success"
        and re.fullmatch(r"[0-9a-f]{40}", data.get("head_sha") or "")
    ):
        raise ValueError("not a successful same-repository coverage push")
    return data["head_sha"]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("metadata", type=pathlib.Path)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    print(verify(json.loads(args.metadata.read_text()), args.repository, args.run_id))

if __name__ == "__main__":
    main()
