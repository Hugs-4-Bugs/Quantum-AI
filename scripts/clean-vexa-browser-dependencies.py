#!/usr/bin/env python3
"""Remove unused Vexa stealth dependencies and humanized-input module for v0.12.28."""
from __future__ import annotations
import argparse
import json
import shutil
import subprocess
from pathlib import Path

TAG = "v0.12.28"

def clean(root: Path) -> None:
    root = root.resolve()
    if not (root / ".git").exists():
        raise RuntimeError("Vexa directory must be a Git checkout.")
    result = subprocess.run(["git", "-C", str(root), "describe", "--tags", "--exact-match", "HEAD"],
                            text=True, capture_output=True, timeout=10)
    if result.returncode or result.stdout.strip() != TAG:
        raise RuntimeError("Expected exact Vexa " + TAG + " checkout.")

    remote_path = root / "core/meetings/modules/remote-browser/package.json"
    join_path = root / "core/meetings/modules/join/package.json"
    remote = json.loads(remote_path.read_text(encoding="utf-8"))
    join = json.loads(join_path.read_text(encoding="utf-8"))
    remote.get("dependencies", {}).pop("puppeteer-extra-plugin-stealth", None)
    remote.get("dependencies", {}).pop("playwright-extra", None)
    join.get("dependencies", {}).pop("puppeteer-extra-plugin-stealth", None)
    join.get("scripts", {})["test"] = join.get("scripts", {}).get("test", "").replace(
        "tsx src/googlemeet/humanized/humanized.test.ts && ", ""
    )
    remote_path.write_text(json.dumps(remote, indent=2) + "\n", encoding="utf-8")
    join_path.write_text(json.dumps(join, indent=2) + "\n", encoding="utf-8")

    humanized = root / "core/meetings/modules/join/src/googlemeet/humanized"
    if humanized.exists():
        shutil.rmtree(humanized)

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vexa-dir", required=True, type=Path)
    args = parser.parse_args()
    try:
        clean(args.vexa_dir)
        print("PASS: unused stealth and humanized-input code/dependencies removed.")
        return 0
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print("FAIL: " + str(exc))
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
