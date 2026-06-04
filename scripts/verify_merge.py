"""Verify E:\\CarbonBalance against the sources, per the merge manifest.

For every source file that should have been copied, confirm the destination file
exists with an identical byte size. Reports any MISSING or SIZE-MISMATCH.

Run:  python scripts/verify_merge.py
"""
from __future__ import annotations

import csv
from pathlib import Path

DST = Path(r"E:\CarbonBalance")
MANIFEST = DST / ".migration" / "merge_manifest.csv"

SKIP_PARTS = {".git", "__pycache__", ".ipynb_checkpoints", ".migration"}


def skip(p: Path) -> bool:
    if any(part in SKIP_PARTS for part in p.parts):
        return True
    return p.name.endswith(".sr.lock") or p.name.startswith("~$")


def main() -> None:
    rows = list(csv.DictReader(MANIFEST.open(encoding="utf-8-sig")))
    checked = ok = missing = mismatch = 0
    problems: list[str] = []

    for r in rows:
        src, dst, status = Path(r["src"]), Path(r["dst"]), r["status"]

        if status == "FILE":
            if not src.exists():
                continue  # source already gone; skip
            checked += 1
            if not dst.exists():
                missing += 1
                problems.append(f"MISSING  {dst}")
            elif dst.stat().st_size != src.stat().st_size:
                mismatch += 1
                problems.append(f"SIZE     {dst}")
            else:
                ok += 1

        elif status.startswith("TREE"):
            if not src.exists():
                continue
            for sf in src.rglob("*"):
                if sf.is_file() and not skip(sf):
                    checked += 1
                    rel = sf.relative_to(src)
                    df = dst / rel
                    if not df.exists():
                        missing += 1
                        problems.append(f"MISSING  {df}")
                    elif df.stat().st_size != sf.stat().st_size:
                        mismatch += 1
                        problems.append(f"SIZE     {df}")
                    else:
                        ok += 1

    print(f"checked={checked}  ok={ok}  MISSING={missing}  SIZE_MISMATCH={mismatch}")
    for p in problems[:50]:
        print("  ", p)
    print("RESULT:", "ALL GOOD ✓" if (missing == 0 and mismatch == 0) else "PROBLEMS ✗")


if __name__ == "__main__":
    main()
