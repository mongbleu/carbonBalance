# -*- coding: utf-8 -*-
"""comen_kiea · Stage 2 (PART A — feasible offline) — unit-align to MWh and sum
total production per 사업자(operator) per year.

Spec (Prompt-Data-Preprocess.xlsx, row 3, preprocess_2):
  1_Unit alignment to MWh (Gcal→MWh ×1.163), sum as total_production per 사업장
  2_extract designated year ; 3_point data ; 4_attach 광역/기초, aggregate ;
  second_output: comen_{Municipal,Basic,EMD,LI}-<start>_<end>.csv

⚠ DATA LIMITATION (verified in Stage 1): the 집단에너지편람 reports production per
  **사업자(operator)**, with **NO 사업장(site) breakdown and NO address/좌표**. So spec
  steps 3–4 (point geocode + 광역/기초 spatial aggregation) CANNOT be produced from this
  source alone — there is nothing to geocode, and dominant operators (e.g.
  한국지역난방공사) run many sites across many 시군구, so operator-level totals are not
  attributable to one unit. (Kakao geocoding is also IPS-blocked in this environment.)

  Therefore this stage produces the part that IS valid offline:
    data/processed/first/  →  (kept) raw long-form per operator
    data/processed/second/comen_operator-<start>_<end>.csv  →  total production
        (electricity + heat) in MWh, per operator per year.
  The 4-scale (Municipal/Basic/EMD/LI) outputs are DEFERRED pending an operator→site
  location table (user-provided) or a verified Kakao connection for single-site
  operators. A list of operators needing location resolution is written for follow-up.

Unit: 전기 already MWh; 열 Gcal → MWh ×1.163 (methodology §2.5 / command §3). Recorded.
"""
from __future__ import annotations
import glob
import re
import sys
from pathlib import Path

import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

FIRST = Path("data/processed/first")
OUT = Path("data/processed/second")
HERE = Path(__file__).resolve().parent
GCAL_TO_MWH = 1.163  # 1 Gcal = 1.163 MWh

_cands = sorted(glob.glob(str(FIRST / "6_comen_KIEA_*_production.csv")))
if not _cands:
    raise SystemExit("Stage-1 output not found — run comen_stage1.py first.")


def _span(p):
    m = re.findall(r"(20\d\d)", Path(p).name)
    return (int(m[0]), int(m[-1])) if len(m) >= 2 else (9999, 0)


STAGE1_PATH = max(_cands, key=lambda p: _span(p)[1] - _span(p)[0])
START, END = _span(STAGE1_PATH)


def to_mwh(row):
    u = str(row["unit_src"]).strip().lower()
    v = pd.to_numeric(row["production"], errors="coerce")
    if pd.isna(v):
        return 0.0
    if u == "gcal":
        return v * GCAL_TO_MWH
    return v  # already MWh


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(STAGE1_PATH)
    df["mwh"] = df.apply(to_mwh, axis=1)

    # split electricity vs heat (heat was Gcal-sourced) for transparency
    is_heat = df["unit_src"].astype(str).str.lower().eq("gcal")
    df["electricity_mwh"] = df["mwh"].where(~is_heat, 0.0)
    df["heat_mwh_equiv"] = df["mwh"].where(is_heat, 0.0)

    g = (df.groupby(["operator", "year"], as_index=False)
         .agg(electricity_mwh=("electricity_mwh", "sum"),
              heat_mwh_equiv=("heat_mwh_equiv", "sum"),
              n_source_rows=("mwh", "size"),
              is_ces=("is_ces", "max")))
    g["total_production_mwh"] = g["electricity_mwh"] + g["heat_mwh_equiv"]
    g["province_name"] = pd.NA      # DEFERRED — needs operator→site location table
    g["municipality_name"] = pd.NA  # DEFERRED
    g["CTPRVN_CD"] = pd.NA
    g["SIG_CD"] = pd.NA
    g["spatial_status"] = "데이터 없음 (편람=operator-level, no address; spatial attribution deferred)"
    g = g.sort_values(["operator", "year"]).reset_index(drop=True)

    out_path = OUT / f"comen_operator-{START}_{END}.csv"
    g.to_csv(out_path, index=False, encoding="utf-8-sig")

    # operators needing location resolution (for follow-up)
    ops = (g.groupby("operator")
           .agg(years=("year", "nunique"),
                mean_total_mwh=("total_production_mwh", "mean")).reset_index()
           .sort_values("mean_total_mwh", ascending=False))
    ops_path = HERE / "comen_operators_need_location.csv"
    ops.to_csv(ops_path, index=False, encoding="utf-8-sig")

    print("=" * 72)
    print("comen_kiea Stage 2 (PART A) — operator-level production, MWh")
    print("=" * 72)
    print(f"  source: {STAGE1_PATH}")
    print(f"  -> {out_path}  rows={len(g)}  operators={g.operator.nunique()}  "
          f"years={START}-{END}")
    print(f"  unit conversion: 열 Gcal → MWh ×{GCAL_TO_MWH} ; 전기 MWh ×1")
    for y in range(START, END + 1):
        sub = g[g.year == y]
        if len(sub):
            print(f"   [{y}] operators={len(sub):3d}  Σtotal={sub.total_production_mwh.sum()/1e6:7.2f} TWh "
                  f"(elec {sub.electricity_mwh.sum()/1e6:.2f} + heat-eq {sub.heat_mwh_equiv.sum()/1e6:.2f})")
    print("\n  ⚠ SPATIAL ATTRIBUTION DEFERRED — 편람 has operator-level production only,")
    print("    NO site address/좌표 → cannot map to 광역/기초 from this source alone.")
    print(f"    Operators needing a location table (top by output) -> {ops_path}")
    print(f"    Top operators: {ops.head(8).operator.tolist()}")


if __name__ == "__main__":
    main()
