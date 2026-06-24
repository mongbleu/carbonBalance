"""Normalize L1/L2 class codes+names in landcover outputs for a YEAR, by reconstructing
the parent codes from the (authoritative, hierarchical) L3 code and re-aggregating.

Two source quirks this repairs:
  (1) 일반지역: a few records put the L3 name into L1_NAME/L2_NAME (codes ok).
  (2) 접경지역 2023 (LC2023.gdb): valid L3_CODE but BLANK L1_CODE/L2_CODE
      (~176k ha, mostly 경기 DMZ) — would otherwise be dropped to '미분류'.

The 환경부 세분류 code is hierarchical: L1 = L3//100*100, L2 = L3//10*10 (for L3 < 900).
L3 in {990,999} are genuine 미분류/배경 -> kept as '미분류'. Reconstruction is idempotent
on 일반지역 (already-correct codes are unchanged) and re-aggregation merges 접경 rows that
now collide with 일반 rows on the same (unit, L1, L2, L3).

Run:  python scripts/landcover/fix_class_names.py <YEAR>
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

YEAR = sys.argv[1]
OUT = Path("E:/Yuujeong/CarbonBalance/data/processed/landcover")

L1_NAMES = {"100": "시가화/건조지역", "200": "농업지역", "300": "산림지역",
            "400": "초지", "500": "습지", "600": "나지", "700": "수역"}

# canonical L2/L3 names: majority vote over non-blank LUT rows of BOTH years (union)
def load_name_maps():
    l2, l3 = {}, {}
    for y in ("2022", "2023"):
        p = OUT / f"lc_class_lut_{y}.csv"
        if not p.exists():
            continue
        lut = pd.read_csv(p, dtype=str).fillna("")
        lut = lut[lut["L3_CODE"].str.strip() != ""]
        lut["L3i"] = lut["L3_CODE"].astype(int)
        for c, s in lut[lut["L2_NAME"].str.strip() != ""].groupby(
                (lut["L3i"] // 10 * 10))["L2_NAME"]:
            l2.setdefault(int(c), []).extend(s.tolist())
        for c, s in lut[lut["L3_NAME"].str.strip() != ""].groupby("L3i")["L3_NAME"]:
            l3.setdefault(int(c), []).extend(s.tolist())
    l2 = {c: pd.Series(v).value_counts().idxmax() for c, v in l2.items()}
    l3 = {c: pd.Series(v).value_counts().idxmax() for c, v in l3.items()}
    return l2, l3

L2_NAMES, L3_NAMES = load_name_maps()


def relabel(df):
    l3 = df["L3_CODE"].astype(int)
    is_real = l3 < 900
    l1c = np.where(is_real, (l3 // 100 * 100).astype(str), "")
    l2c = np.where(is_real, (l3 // 10 * 10).astype(str), "")
    df = df.copy()
    df["L1_CODE"] = l1c
    df["L2_CODE"] = l2c
    df["L1_NAME"] = [L1_NAMES.get(c, "미분류") for c in l1c]
    df["L3_NAME"] = [L3_NAMES.get(int(c), "미분류") for c in l3]
    if "L2_NAME" in df.columns:
        df["L2_NAME"] = [L2_NAMES.get(int(c), "미분류") if c else "미분류" for c in l2c]
    return df


# ---- LUT ----
lut = pd.read_csv(OUT / f"lc_class_lut_{YEAR}.csv", dtype=str).fillna("")
lut = relabel(lut)
lut = (lut[["L1_CODE", "L1_NAME", "L2_CODE", "L2_NAME", "L3_CODE", "L3_NAME"]]
       .drop_duplicates().sort_values(["L1_CODE", "L2_CODE", "L3_CODE"]))
lut.to_csv(OUT / f"lc_class_lut_{YEAR}.csv", index=False, encoding="utf-8-sig")
print(f"[lut] {len(lut)} classes | L1={lut['L1_CODE'].replace('',np.nan).nunique()}")

# ---- level CSVs: relabel + re-aggregate ----
for lvl in ["sido", "sigungu", "emd", "dongri"]:
    p = OUT / f"lc_area_{lvl}_{YEAR}.csv"
    df = pd.read_csv(p, dtype=str)
    df["area_ha"] = df["area_ha"].astype(float)
    n0 = len(df)
    blank0 = (df["L1_CODE"].fillna("").str.strip() == "").sum()
    df = relabel(df)
    keys = [c for c in df.columns if c != "area_ha"]
    df = df.groupby(keys, dropna=False, observed=True)["area_ha"].sum().reset_index()
    df = df.sort_values([keys[0], "L3_CODE"])
    df.to_csv(p, index=False, encoding="utf-8-sig")
    print(f"[{lvl}] rows {n0}->{len(df)} | blank-L1 rows before={blank0} "
          f"미분류 area now={df.loc[df['L1_NAME']=='미분류','area_ha'].sum():,.0f} ha")
print("done")
