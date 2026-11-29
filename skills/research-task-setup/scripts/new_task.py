#!/usr/bin/env python3
"""Scaffold a scored task from the bundled demo: task.md, evaluate.py, and program_0."""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "assets"
FILES = {
    "task.md": "task.md",
    "evaluate.py": "evaluate.py",
    "program_spec.toml": "program_0/program_spec.toml",
    "program.py": "program_0/src/program.py",
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task_dir", help="Directory to create the task in")
    args = parser.parse_args()

    root = Path(args.task_dir).expanduser().resolve()
    existing = [target for target in FILES.values() if (root / target).exists()]
    if existing:
        print(f"error: refusing to overwrite: {', '.join(existing)}", file=sys.stderr)
        return 1
    for source, target in FILES.items():
        destination = root / target
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ASSETS / source, destination)
        print(f"wrote {destination}")
    print("\nNext: replace the TODO blocks, then run check_task.py with --run --expect correct")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
