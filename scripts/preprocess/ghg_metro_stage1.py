# -*- coding: utf-8 -*-
"""ghg_metro · Stage 1 — 지역온실가스인벤토리_광역 → long-form (vkt / fuel).

Spec (Prompt-Data-Preprocess.xlsx, row 1):
  preprocess_1: Long-form of 광역(Municipal) in BOTH vkt and fuel(연료) standards,
                unit → tCO2-eq, include all emissions (Direct & Indirect).
  first_output: Municipal-emission_2010_2023_vkt.csv, Municipal-emission_2010_2023_fuel.csv

Output dir: data/processed/first/
"""
from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")           # console may be cp949
except Exception:
    pass
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _ghg_parse as G

OUT = Path("data/processed/first")
START, END = 2010, 2023

COLS = ["sido", "category", "flow", "year", "value_tco2eq", "standard"]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    G.assert_codes_match_gir()                       # GIR-reference sanity (codes exist in GIR)

    tidy = G.parse_files("metro")
    # metro sheets: region is always '광역'; sido carries the province name
    tidy = tidy[COLS + ["unit_src", "src_sheet"]].copy()

    n_written = {}
    for std in ("vkt", "fuel"):
        sub = tidy[tidy["standard"] == std].sort_values(["sido", "category", "flow", "year"])
        path = OUT / f"Municipal-emission_{START}_{END}_{std}.csv"
        sub.to_csv(path, index=False, encoding="utf-8-sig")
        n_written[std] = (path, sub)

    # ---- validation report -------------------------------------------------
    print("=" * 70)
    print("ghg_metro Stage 1 — long-form (Municipal / 광역)")
    print("=" * 70)
    for std, (path, sub) in n_written.items():
        yrs = sorted(sub["year"].unique())
        print(f"\n[{std}] -> {path}")
        print(f"  rows={len(sub):,}  cols={list(sub.columns)}")
        print(f"  연도: {yrs[0]}..{yrs[-1]} ({len(yrs)})   시도: {sub['sido'].nunique()}   "
              f"category: {sub['category'].nunique()}   flow: {sorted(sub['flow'].unique())}")
        print(f"  단위 출처: {sub['unit_src'].iloc[0]}  →  값 단위: tCO2eq (Gg×1000)")
    # sample: 총배출량 Direct, all provinces, 2023, vkt
    vkt = n_written["vkt"][1]
    s = (vkt[(vkt.category == "총배출량") & (vkt.flow == "Direct") & (vkt.year == 2023)]
         .set_index("sido")["value_tco2eq"].sort_values(ascending=False))
    print(f"\n  [check] 총배출량·Direct·vkt·2023  전국 Σ = {s.sum():,.0f} tCO2eq "
          f"({s.sum()/1e6:,.1f} Mt);  시도 {len(s)}개")
    print("  top5(Mt):", {k: round(v / 1e6, 1) for k, v in s.head().items()})


if __name__ == "__main__":
    main()
