# -*- coding: utf-8 -*-
"""Verify the CSV space-truncation: are 2023/2024 cells like '(복' actually truncated
in the file, or is it a quoting artifact? Dump raw bytes of suspicious rows and the
exact column count + the raw line for KOSEPCO 영흥 row across all 3 years.
"""
import csv, glob, os

RAW = "data/raw/EPSIS"
OUT = "scripts/preprocess/_inspect_epsis3.txt"
lines = []
def p(*a): lines.append(" ".join(str(x) for x in a))

for f in sorted(glob.glob(os.path.join(RAW, "*.csv"))):
    p("=" * 70); p("FILE:", os.path.basename(f))
    with open(f, encoding="cp949", newline="") as fh:
        rows = list(csv.reader(fh))
    p("  total rows:", len(rows))
    # column-count distribution
    from collections import Counter
    cc = Counter(len(r) for r in rows)
    p("  col-count distribution:", dict(cc))
    # show the 내연력복합화력 block (cols 7,8) for first ~10 data rows verbatim
    p("  --- rows 2..12: cols [0],[7](내연plant),[8](내연gen) verbatim ---")
    for i in range(2, min(13, len(rows))):
        r = rows[i]
        c0 = r[0] if len(r) > 0 else "<none>"
        c7 = r[7] if len(r) > 7 else "<MISSING>"
        c8 = r[8] if len(r) > 8 else "<MISSING>"
        p(f"    row{i} ncol={len(r)} | c0={c0!r} | c7={c7!r} | c8={c8!r}")

with open(OUT, "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines))
print("wrote", OUT)
