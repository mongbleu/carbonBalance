# -*- coding: utf-8 -*-
"""Inspect the GIR regional GHG workbooks: sheet names, header rows, unit cell, categories.
Writes a UTF-8 dump (terminal Hangul is mangled to CP949)."""
from __future__ import annotations
import glob, os
import pandas as pd

RAW = "E:/CarbonBalance/data/raw/regional_ghg_2025"
OUT = "E:/CarbonBalance/scripts/preprocess/_inspect_dump.txt"

files = sorted(glob.glob(os.path.join(RAW, "regional_ghg_2025_*_*.xlsx")))
lines = []
def p(*a):
    lines.append(" ".join(str(x) for x in a))

p("FILES:", len(files))
for f in files:
    p(" -", os.path.basename(f))

# ---- 1) sheet names for a small file (sejong) and a big one (seoul) ----
for fn in ["regional_ghg_2025_08_sejong.xlsx", "regional_ghg_2025_01_seoul.xlsx"]:
    f = os.path.join(RAW, fn)
    xl = pd.ExcelFile(f)
    p("\n" + "=" * 70)
    p("WORKBOOK:", fn, " nsheets=", len(xl.sheet_names))
    p("SHEETS:")
    for s in xl.sheet_names:
        p("   ", repr(s))

# ---- 2) full raw dump of the metro (광역) vkt sheet of sejong ----
f = os.path.join(RAW, "regional_ghg_2025_08_sejong.xlsx")
xl = pd.ExcelFile(f)
# find the 광역 vkt sheet
metro_vkt = [s for s in xl.sheet_names if s.endswith("광역(vkt)") or ("광역" in s and "vkt" in s)]
p("\n" + "=" * 70)
p("SEJONG metro vkt candidate sheets:", metro_vkt)
target = metro_vkt[0] if metro_vkt else None
if target:
    raw = pd.read_excel(xl, sheet_name=target, header=None)
    p("SHEET:", repr(target), " shape=", raw.shape)
    p("--- first 30 rows x up to 40 cols (repr of each cell) ---")
    for i in range(min(30, len(raw))):
        row = []
        for j in range(min(40, raw.shape[1])):
            v = raw.iat[i, j]
            if pd.isna(v):
                row.append(".")
            else:
                s = str(v)
                row.append(s if len(s) <= 14 else s[:12] + "..")
        p(f"r{i:02d}|", " | ".join(row))

    # list distinct category values in col 0 (after header)
    p("\n--- distinct col0 categories (Direct block) ---")
    cats = []
    for i in range(len(raw)):
        v = raw.iat[i, 0]
        if isinstance(v, str) and v.strip():
            cats.append(v.strip())
    for c in cats:
        p("   ", repr(c))

# ---- 3) basic sheet names of sejong: which 기초 names appear? ----
p("\n" + "=" * 70)
p("SEJONG all sheet names categorised:")
for s in xl.sheet_names:
    p("   ", repr(s))

with open(OUT, "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines))
print("WROTE", OUT)
