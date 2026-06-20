# -*- coding: utf-8 -*-
"""Inspect GIR boundaries (metro + municipal dbf), the existing processed metro ref file,
   and national inventory for face validity. Also enumerate ALL region tokens across the 17
   workbooks to plan the 기초 SIG_CD name->code mapping (and find 기타/미분류 buckets)."""
from __future__ import annotations
import glob, os, re
import pandas as pd
import geopandas as gpd

RAW = "E:/CarbonBalance/data/raw/regional_ghg_2025"
OUT = "E:/CarbonBalance/scripts/preprocess/_inspect_dump4.txt"
lines = []
def p(*a): lines.append(" ".join(str(x) for x in a))

# ---- GIR metro boundary ----
gm = gpd.read_file("E:/CarbonBalance/data/raw/boundaries/metro_gir_2024.shp")
p("METRO GIR boundary columns:", list(gm.columns))
p("  n=", len(gm))
sub = gm[[c for c in gm.columns if c in ("CTPRVN_CD","CTP_KOR_NM","CTP_ENG_NM")]].copy()
sub["CTPRVN_CD"] = sub["CTPRVN_CD"].astype(str)
for _, r in sub.sort_values("CTPRVN_CD").iterrows():
    p("   ", r.to_dict())

# ---- GIR municipal boundary ----
mn = gpd.read_file("E:/CarbonBalance/data/raw/boundaries/municipal_gir_2024.shp")
p("\nMUNICIPAL GIR boundary columns:", list(mn.columns))
p("  n=", len(mn))
keycols = [c for c in mn.columns if c in ("SIG_CD","SIG_KOR_NM","SIG_ENG_NM","CTPRVN_CD","CTP_KOR_NM")]
m2 = mn[keycols].copy()
for c in ("SIG_CD","CTPRVN_CD"):
    if c in m2: m2[c] = m2[c].astype(str)
p("  sample 12 rows:")
for _, r in m2.head(12).iterrows():
    p("   ", r.to_dict())
p("  distinct SIG_KOR_NM count:", m2["SIG_KOR_NM"].nunique() if "SIG_KOR_NM" in m2 else "n/a")

# ---- all region tokens across 17 workbooks ----
files = sorted(glob.glob(os.path.join(RAW, "regional_ghg_2025_*_*.xlsx")))
p("\nREGION tokens per workbook (sido :: [regions]):")
all_basic = {}
for f in files:
    xl = pd.ExcelFile(f)
    toks = sorted({s.rsplit("(",1)[0].split("_",1)[1] for s in xl.sheet_names if s != "바로가기"})
    sido = toks  # contains 광역, 기타, and basics
    base = os.path.basename(f)
    sido_short = None
    # peek a sheet to get the 시도 short name
    for s in xl.sheet_names:
        if s.endswith("광역(vkt)"):
            r = pd.read_excel(xl, s, header=None)
            sido_short = str(r.iat[6,1]).strip()
            break
    basics = [t for t in toks if t not in ("광역","기타")]
    all_basic[sido_short] = basics
    p(f"  {sido_short} ({base}): {len(basics)} basics  +광역 +기타?{'기타' in toks}")

p("\nTotal basic region tokens across all sido:", sum(len(v) for v in all_basic.values()))

# ---- existing processed ref (metro) ----
try:
    ref = pd.read_excel("E:/CarbonBalance/data/processed/metro_emissions_removals_net_by_fuel.xlsx")
    p("\nEXISTING metro_emissions ref columns:", list(ref.columns), " rows=", len(ref))
    p("  head:")
    for _, r in ref.head(6).iterrows():
        p("   ", r.to_dict())
    if "지표" in ref.columns:
        p("  distinct 지표:", sorted(ref["지표"].dropna().unique().tolist()))
    if "연료 구분" in ref.columns:
        p("  distinct 연료 구분:", sorted(ref["연료 구분"].dropna().unique().tolist()))
    if "연도" in ref.columns:
        p("  연도 range:", ref["연도"].min(), ref["연도"].max())
except Exception as e:
    p("\nref read error:", e)

with open(OUT, "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines))
print("WROTE", OUT)
