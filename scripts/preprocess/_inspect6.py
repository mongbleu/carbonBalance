# -*- coding: utf-8 -*-
"""Confirm 229/229 basic resolution with GIR aliases (세종시->세종특별자치시, 군위군->GIR 경북),
   and inspect national inventory ('06) for national-Σ face validity (total emissions by year)."""
from __future__ import annotations
import glob, os
import pandas as pd
import geopandas as gpd

RAW = "E:/CarbonBalance/data/raw/regional_ghg_2025"
OUT = "E:/CarbonBalance/scripts/preprocess/_inspect_dump6.txt"
lines = []
def p(*a): lines.append(" ".join(str(x) for x in a))

SIDO2CODE = {"서울":"11","부산":"26","대구":"27","인천":"28","광주":"29","대전":"30","울산":"31",
    "세종":"36","경기":"41","강원":"42","충북":"43","충남":"44","전북":"45","전남":"46",
    "경북":"47","경남":"48","제주":"50"}
# name aliases (workbook name -> GIR SIG_KOR_NM). GIR is the reference.
NAME_ALIAS = {"세종시": "세종특별자치시"}

mn = gpd.read_file("E:/CarbonBalance/data/raw/boundaries/municipal_gir_2024.shp")
mn["SIG_CD"] = mn["SIG_CD"].astype(str); mn["CTPRVN_CD"] = mn["CTPRVN_CD"].astype(str)
# build two maps: (ctprvn,name)->sig  and name->[sig] (for cross-province vintage like 군위군)
by_pair = {(r.CTPRVN_CD, r.SIG_KOR_NM): r.SIG_CD for r in mn.itertuples()}
by_name = {}
for r in mn.itertuples():
    by_name.setdefault(r.SIG_KOR_NM, []).append((r.CTPRVN_CD, r.SIG_CD))

def resolve(sido_short, raw_name):
    cc = SIDO2CODE[sido_short]
    nm = NAME_ALIAS.get(raw_name, raw_name)
    if (cc, nm) in by_pair:
        return cc, by_pair[(cc, nm)], "pair"
    # vintage: name exists under a DIFFERENT province in GIR -> conform to GIR
    if nm in by_name and len(by_name[nm]) == 1:
        gcc, gsig = by_name[nm][0]
        return gcc, gsig, f"vintage(wb={cc}->gir={gcc})"
    return cc, None, "UNMATCHED"

files = sorted(glob.glob(os.path.join(RAW, "regional_ghg_2025_*_*.xlsx")))
total = matched = 0
unmatched = []
reassigned = []
seen_sig = set()
for f in files:
    xl = pd.ExcelFile(f)
    sido_short = None
    for s in xl.sheet_names:
        if s.endswith("광역(vkt)"):
            sido_short = str(pd.read_excel(xl, s, header=None).iat[6,1]).strip(); break
    basics = sorted({s.rsplit("(",1)[0].split("_",1)[1] for s in xl.sheet_names
                     if s != "바로가기"})
    basics = [b for b in basics if b not in ("광역","기타")]
    for b in basics:
        total += 1
        gcc, sig, how = resolve(sido_short, b)
        if sig is None:
            unmatched.append((sido_short, b))
        else:
            matched += 1; seen_sig.add(sig)
            if how.startswith("vintage"):
                reassigned.append((sido_short, b, gcc, sig, how))

p(f"basic resolution (excl 광역/기타): total={total} matched={matched} unmatched={len(unmatched)}")
p(f"distinct SIG_CD covered: {len(seen_sig)} / GIR 229")
p("unmatched:", unmatched)
p("vintage-reassigned (GIR conform):")
for t in reassigned: p("   ", t)
p("GIR SIG not covered by any workbook basic:", sorted(set(mn.SIG_CD) - seen_sig))

# ---- national inventory '06 ----
nip = "E:/CarbonBalance/data/raw/national_inventory/national_ghg_inventory_1990_2023_ipcc2006.xlsx"
xl = pd.ExcelFile(nip)
p("\nNATIONAL inventory '06 sheets:", xl.sheet_names[:20])
for sh in xl.sheet_names[:3]:
    df = pd.read_excel(xl, sh, header=None, nrows=14)
    p(f"\n--- sheet {sh!r} shape rows shown ---")
    for i in range(min(12, len(df))):
        row = [("" if pd.isna(df.iat[i,j]) else str(df.iat[i,j])[:18]) for j in range(min(12, df.shape[1]))]
        p(f"  r{i}:", " | ".join(row))

with open(OUT, "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines))
print("WROTE", OUT)
