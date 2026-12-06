#!/usr/bin/env python3
"""Vendor the core package into the Apify Actor (the Actor build context is its own folder).

    python scripts/build_actor.py          # sync
    python scripts/build_actor.py --check  # verify the vendored copy is identical
"""
from __future__ import annotations

import filecmp
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "b2b_feed"
DST = ROOT / "apify_actor" / "src" / "b2b_feed"
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store")


def files(root: Path) -> list[Path]:
    out = []
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(root)
        if "__pycache__" in rel.parts or p.suffix in (".pyc", ".pyo"):
            continue
        out.append(rel)
    return sorted(out)


def check() -> int:
    if not DST.exists():
        print("FAIL: vendored copy missing — run python scripts/build_actor.py")
        return 1
    src_files, dst_files = files(SRC), files(DST)
    missing = [str(p) for p in src_files if p not in dst_files]
    extra = [str(p) for p in dst_files if p not in src_files]
    changed = [str(p) for p in src_files if p in dst_files and not filecmp.cmp(SRC / p, DST / p, shallow=False)]
    if missing or extra or changed:
        print(f"FAIL: out of sync (missing={missing} extra={extra} changed={changed})")
        return 1
    print(f"OK: {len(src_files)} files in sync")
    return 0


def sync() -> int:
    if DST.exists():
        shutil.rmtree(DST)
    DST.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(SRC, DST, ignore=IGNORE)
    n = len(files(DST))
    print(f"Synced {n} files -> {DST.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(check() if "--check" in sys.argv else sync())
