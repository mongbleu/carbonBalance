# -*- coding: utf-8 -*-
"""ghg_basic · Stage 1 — 지역온실가스인벤토리_기초 → long-form (vkt / fuel).

Spec (row 2): Long-form of 기초(Basic) in BOTH vkt and fuel standards, unit → tCO2-eq,
include all emissions (Direct & Indirect).
first_output: Basic-emission_2010_2023_vkt.csv, Basic-emission_2010_2023_fuel.csv
Output dir: data/processed/first/
"""
from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _ghg_parse as G

OUT = Path("data/processed/first")
START, END = 2010, 2023
COLS = ["sido", "region", "category", "flow", "year", "value_tco2eq", "standard"]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tidy = G.parse_files("basic")
    tidy = tidy[COLS + ["unit_src", "src_sheet"]].copy()

    written = {}
    for std in ("vkt", "fuel"):
        sub = tidy[tidy["standard"] == std].sort_values(["sido", "region", "category", "flow", "year"])
        path = OUT / f"Basic-emission_{START}_{END}_{std}.csv"
        sub.to_csv(path, index=False, encoding="utf-8-sig")
        written[std] = (path, sub)

    print("=" * 70)
    print("ghg_basic Stage 1 — long-form (Basic / 기초)")
    print("=" * 70)
    for std, (path, sub) in written.items():
        print(f"\n[{std}] -> {path}")
        print(f"  rows={len(sub):,}  연도:{sub.year.min()}..{sub.year.max()}  "
              f"시도:{sub.sido.nunique()}  기초(region):{sub.region.nunique()}  "
              f"category:{sub.category.nunique()}  flow:{sorted(sub.flow.unique())}")
    vkt = written["vkt"][1]
    # '기타' (미분류) region count
    etc = vkt[vkt.region == "기타"]
    print(f"\n  '기타'(미분류) region 포함: {etc[['sido']].drop_duplicates().shape[0]}개 시도")
    # face validity: Σ basic 총배출 Direct vkt 2023 vs metro
    s = vkt[(vkt.category == "총배출량") & (vkt.flow == "Direct") & (vkt.year == 2023)]
    print(f"  [check] 총배출·Direct·vkt·2023  Σ(기초, 기타 포함) = {s.value_tco2eq.sum()/1e6:,.1f} Mt "
          f"(metro Σ=674.7Mt 와 정합되어야)")
    s_noetc = s[s.region != "기타"]
    print(f"          Σ(기초, 기타 제외) = {s_noetc.value_tco2eq.sum()/1e6:,.1f} Mt")
    print(f"  region 표본(서울): {sorted(vkt[vkt.sido=='서울'].region.unique())[:30]}")


if __name__ == "__main__":
    main()
