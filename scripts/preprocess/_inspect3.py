# -*- coding: utf-8 -*-
"""Verify 검산 identity 순 = 총 + LULUCF (and vs 산림지) across several sheets/years,
   and confirm Indirect block has no 총배출량/순배출량/LULUCF rows. Check vkt vs fuel
   difference for 총배출량 (the (vkt) vs (연료) standard distinction)."""
from __future__ import annotations
import glob, os
import pandas as pd

RAW = "E:/CarbonBalance/data/raw/regional_ghg_2025"
OUT = "E:/CarbonBalance/scripts/preprocess/_inspect_dump3.txt"
lines = []
def p(*a): lines.append(" ".join(str(x) for x in a))

YEARS = list(range(2010, 2024))

def direct_block(raw):
    # rows>=6, cols 0..16 (col0=cat,1=sido,2=region,3..16=years)
    d = {}
    for i in range(6, len(raw)):
        c0 = raw.iat[i, 0]
        if isinstance(c0, str) and c0.strip():
            d[c0.strip()] = [raw.iat[i, 3 + k] for k in range(14)]
    return d

def check_file(f, sheet):
    xl = pd.ExcelFile(f)
    if sheet not in xl.sheet_names:
        return
    raw = pd.read_excel(xl, sheet_name=sheet, header=None)
    d = direct_block(raw)
    tot = d.get("총배출량"); net = d.get("순배출량")
    lulucf = d.get("LULUCF"); forest = d.get("A. 산림지")
    p(f"\n--- {os.path.basename(f)} :: {sheet} ---")
    if tot is None or net is None:
        p("  MISSING 총/순 rows!"); return
    bad_lulucf = bad_forest = signbad = 0
    for k, yr in enumerate(YEARS):
        t = float(tot[k]); n = float(net[k])
        lu = float(lulucf[k]) if lulucf else None
        fo = float(forest[k]) if forest else None
        if lu is not None and abs((t + lu) - n) > max(1e-6, abs(n)*1e-7):
            bad_lulucf += 1
        if fo is not None and abs((t + fo) - n) > max(1e-6, abs(n)*1e-7):
            bad_forest += 1
        # sign check: 흡수(=-lulucf)>=0 but 순>총 -> error
        if lu is not None and lu <= 0 and n > t + 1e-6:
            signbad += 1
    p(f"  순=총+LULUCF mismatch yrs: {bad_lulucf}/14    순=총+산림지 mismatch yrs: {bad_forest}/14    signerr: {signbad}/14")
    p(f"  e.g. 2023: 총={float(tot[-1]):.3f}  순={float(net[-1]):.3f}  "
      f"LULUCF={float(lulucf[-1]):.3f}  산림지={float(forest[-1]):.3f}   총+LULUCF={float(tot[-1])+float(lulucf[-1]):.3f}")

# vkt vs fuel 총배출량 for sejong metro
def compare_vkt_fuel(f):
    xl = pd.ExcelFile(f)
    rv = pd.read_excel(xl, "세종_광역(vkt)", header=None)
    rf = pd.read_excel(xl, "세종_광역(연료)", header=None)
    dv = direct_block(rv); df = direct_block(rf)
    p("\nVKT vs FUEL 총배출량 (sejong metro, Direct):")
    for k, yr in enumerate(YEARS):
        p(f"   {yr}: vkt={float(dv['총배출량'][k]):.3f}  fuel={float(df['총배출량'][k]):.3f}")

# Indirect block: confirm no 총/순/LULUCF
def indirect_cats(f, sheet):
    raw = pd.read_excel(pd.ExcelFile(f), sheet, header=None)
    hdr = [str(raw.iat[5, j]).strip() for j in range(raw.shape[1])]
    gub = [j for j, v in enumerate(hdr) if v == "구분"]
    rc = gub[1]
    cats = set()
    for i in range(6, len(raw)):
        v = raw.iat[i, rc]
        if isinstance(v, str) and v.strip():
            cats.add(v.strip())
    bad = cats & {"총배출량", "순배출량", "LULUCF", "A. 산림지"}
    p(f"\nIndirect block of {sheet}: contains 총/순/LULUCF? {bad if bad else 'NONE (good)'}")

files = {
    "sejong": os.path.join(RAW, "regional_ghg_2025_08_sejong.xlsx"),
    "seoul":  os.path.join(RAW, "regional_ghg_2025_01_seoul.xlsx"),
    "gyeongbuk": os.path.join(RAW, "regional_ghg_2025_15_gyeongbuk.xlsx"),
}
check_file(files["sejong"], "세종_광역(vkt)")
check_file(files["sejong"], "세종_세종시(vkt)")
check_file(files["seoul"], "서울_광역(vkt)")
check_file(files["seoul"], "서울_강남구(vkt)")
check_file(files["gyeongbuk"], "경북_광역(vkt)")
compare_vkt_fuel(files["sejong"])
indirect_cats(files["sejong"], "세종_광역(vkt)")

with open(OUT, "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines))
print("WROTE", OUT)
