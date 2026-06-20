"""Cross-year + cross-scale validation of landcover area outputs (2020..2024).

Checks (face validity, validation-signals 3):
  1. 4-scale consistency: Sigma(dongri)==Sigma(emd)==Sigma(sigungu)==sido per year (rollups must match).
  2. National L1 (대분류) area matrix across years -> forest(300) should be a coherent series
     (no spurious duplication of an existing year).
  3. National land total vs dongri admin geometry (~10,020,355 ha).
  4. Per-sido total land area stability across years (no gross outlier from a method/vintage error).

Run:  python scripts/landcover/validate_lc_years.py
"""
import sys
from pathlib import Path
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
OUT = Path("E:/Yuujeong/CarbonBalance/data/processed/landcover")
YEARS = ["2020", "2021", "2022", "2023", "2024"]
ADMIN_HA = 10_020_355
L1NAME = {100: "시가화", 200: "농업", 300: "산림", 400: "초지", 500: "습지",
          600: "나지", 700: "수역", 900: "미분류"}


def l1_of(df):
    c = pd.to_numeric(df["L1_CODE"], errors="coerce").fillna(900).astype(int)
    return c


print("=== 1. 4-scale rollup consistency (total land ha per year) ===")
for y in YEARS:
    tots = {}
    for lvl in ["dongri", "emd", "sigungu", "sido"]:
        p = OUT / f"lc_area_{lvl}_{y}.csv"
        if not p.exists():
            tots[lvl] = None; continue
        tots[lvl] = pd.read_csv(p)["area_ha"].sum()
    vals = [v for v in tots.values() if v is not None]
    ok = (max(vals) - min(vals)) < 1.0 if vals else False
    msg = "  ".join(f"{k}={v:,.0f}" if v is not None else f"{k}=NA" for k, v in tots.items())
    print(f"  {y}: {msg}  -> {'OK' if ok else 'MISMATCH' if vals else 'absent'}")

print("\n=== 2. National L1 area_ha across years (forest=산림 trend) ===")
mat = {}
for y in YEARS:
    p = OUT / f"lc_area_sido_{y}.csv"
    if not p.exists():
        continue
    df = pd.read_csv(p)
    df["L1i"] = l1_of(df)
    mat[y] = df.groupby("L1i")["area_ha"].sum()
m = pd.DataFrame(mat).fillna(0)
m.index = [L1NAME.get(i, i) for i in m.index]
pd.options.display.float_format = lambda x: f"{x:,.0f}"
print(m.to_string())
land = m.loc[[i for i in m.index if i != "수역" and i != "미분류"]].sum()
print("\n  land total (excl 수역/미분류):")
print("   ", "  ".join(f"{y}={land[y]:,.0f}" for y in m.columns))
print(f"  dongri admin geometry (@5186): {ADMIN_HA:,} ha")

print("\n=== 3. per-sido total land ha across years (stability) ===")
rows = {}
for y in YEARS:
    p = OUT / f"lc_area_sido_{y}.csv"
    if not p.exists():
        continue
    df = pd.read_csv(p)
    rows[y] = df.groupby("CTP_KOR_NM")["area_ha"].sum()
s = pd.DataFrame(rows).fillna(0)
print(s.to_string())
print("done")
