# -*- coding: utf-8 -*-
"""Deeper inspect: Indirect block structure, 기초 sheet, LULUCF/산림지 rows, blank-col separator,
   and the exact column index where the right (Indirect) block starts. Also dump 총배출량/순배출량/
   LULUCF/산림지 values for sejong metro vkt to verify 검산 (총 - 흡수 = 순)."""
from __future__ import annotations
import glob, os
import pandas as pd

RAW = "E:/CarbonBalance/data/raw/regional_ghg_2025"
OUT = "E:/CarbonBalance/scripts/preprocess/_inspect_dump2.txt"
lines = []
def p(*a): lines.append(" ".join(str(x) for x in a))

f = os.path.join(RAW, "regional_ghg_2025_08_sejong.xlsx")
xl = pd.ExcelFile(f)

# ---- metro vkt: full Direct col0 + right-block col positions ----
raw = pd.read_excel(xl, sheet_name="세종_광역(vkt)", header=None)
p("SHEET 세종_광역(vkt) shape:", raw.shape)
# header row 5
hdr = [str(raw.iat[5, j]).strip() for j in range(raw.shape[1])]
p("\nHEADER row5 cells (idx: val):")
for j, v in enumerate(hdr):
    p(f"  col{j:02d}: {v!r}")

# find blank separator columns (all NaN in data region rows 6..)
p("\nColumns entirely-NaN in data rows 6..end (separators):")
for j in range(raw.shape[1]):
    col = raw.iloc[6:, j]
    if col.isna().all():
        p("  sep col", j)

# Direct LULUCF / 산림지 / 총배출량 / 순배출량 rows: show col0 + 2010 + 2023
p("\nDirect block key rows (col0 | 2010(col3) | 2023(col16)):")
for i in range(6, len(raw)):
    c0 = raw.iat[i, 0]
    if isinstance(c0, str) and c0.strip() in ("총배출량", "순배출량", "LULUCF", "A. 산림지"):
        p(f"  r{i}: {c0.strip()!r:18} 2010={raw.iat[i,3]}  2023={raw.iat[i,16]}")

# Indirect block: what's the col index of 2nd '구분'? and its categories
gubun_cols = [j for j, v in enumerate(hdr) if v == "구분"]
p("\n'구분' header columns:", gubun_cols)
if len(gubun_cols) >= 2:
    rc = gubun_cols[1]
    p("Indirect block starts at col", rc, "; its col0 categories:")
    for i in range(6, len(raw)):
        c = raw.iat[i, rc]
        if isinstance(c, str) and c.strip():
            p(f"   r{i}: {c.strip()!r}")

# ---- 기초 sheet (세종시) header + col1/col2 (광역/기초 names) ----
raw2 = pd.read_excel(xl, sheet_name="세종_세종시(vkt)", header=None)
p("\n" + "="*60)
p("SHEET 세종_세종시(vkt) shape:", raw2.shape)
p("row5:", [str(raw2.iat[5, j]).strip() for j in range(5)])
p("row6 (총배출량?): col0..2 =", [str(raw2.iat[6, j]).strip() for j in range(3)])
# distinct region (col2) values in this sheet
regset = set()
for i in range(6, len(raw2)):
    v = raw2.iat[i, 2]
    if isinstance(v, str) and v.strip():
        regset.add(v.strip())
p("distinct col2(기초/region) in 세종시 sheet:", sorted(regset))

# ---- 기타 sheet: region name ----
raw3 = pd.read_excel(xl, sheet_name="세종_기타(vkt)", header=None)
p("\nSHEET 세종_기타(vkt): row6 col0..2 =", [str(raw3.iat[6, j]).strip() for j in range(3)])
regset3 = set()
for i in range(6, len(raw3)):
    v = raw3.iat[i, 2]
    if isinstance(v, str) and v.strip():
        regset3.add(v.strip())
p("distinct col2(region) in 기타 sheet:", sorted(regset3))

# ---- A bigger province (gyeonggi) sheet names to see 기초 naming ----
fg = os.path.join(RAW, "regional_ghg_2025_09_gyeonggi.xlsx")
xg = pd.ExcelFile(fg)
basics = sorted({s.rsplit("(",1)[0].split("_",1)[1] for s in xg.sheet_names if s != "바로가기"})
p("\nGYEONGGI distinct region tokens (시도_<region>(...)):")
for b in basics:
    p("   ", repr(b))

with open(OUT, "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines))
print("WROTE", OUT)
