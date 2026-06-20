# -*- coding: utf-8 -*-
"""elec_epsis · Stage 1 — 전력통계_회사별발전량 (EPSIS) → long-form.

Spec (Prompt-Data-Preprocess ROW 2, preprocess_1):
  1. long-form dataset of electricity production statistics
  2. aggregate production by energy source
  3. energy sources include 석탄화력/유류및가스화력/내연력복합화력/원자력/수력/태양광/풍력/
     바이오매스/바이오중유/연료전지/석탄액화가스/신재생(기타) ...
first_output -> data/processed/first/5_Electricity_EPSIS_2022_2024_production.csv

ACTUAL RAW STRUCTURE (verified in scripts/preprocess/_inspect_epsis*.txt — does NOT
match the spec's assumed columns 회사명/발전소명/주소/좌표X/좌표Y/...):
  - 3 CSVs, encoding cp949, 14 cols, NO header shifting (col-count uniformly 14).
  - row0 = fuel-block headers, row1 = 발전소/발전량 sub-headers.
  - col0 = 회사명 (forward-filled; a company spans many rows).
  - 6 (plant, generation) blocks at col pairs:
        (1,2)=수력  (3,4)=석탄화력  (5,6)=유류및가스화력
        (7,8)=내연력,복합화력  (9,10)=원자력  (11,12)=신재생및기타
    col13 = 총계 (per-company total; ignored here).
  - generation unit = MWh (verified: 영흥 석탄 ~22.8M MWh ≈ plausible for a 5GW plant).
  - 2023/2024 cells carry embedded NUL bytes ('(복\x00 합)') and internal spaces
    ('영 흥 #1~6','보  령 C/C') — pandas truncates at NUL on display, but the VALUES
    are in the right columns. We strip NUL + internal spaces during cleaning.
  - 신재생및기타 block: the '발전소' cell is a renewable TYPE (태양광/풍력/바이오매스/
    연료전지/신재생(기타)/...), NOT a geocodable place. In 2024 this block also leaks
    nuclear plant names (export artifact) -> kept as fuel_type, not a fossil point.

⚠ Coverage gap vs spec: spec wants 2001–2024; only 2022–2024 files exist (flagged).

This stage keeps ALL fuel types and RAW generation (MWh), one row per (company, plant
cell, fuel block, year). Aggregate/subtotal rows are KEPT but flagged
(is_subtotal / is_aggregate_company) so nothing is hidden — Stage 2 filters precisely.
Pure-empty cells (no plant + 0/NaN generation) are dropped.

Output dir: data/processed/first/
"""
from __future__ import annotations
import csv
import glob
import os
import re
import sys
from pathlib import Path

import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

RAW = "data/raw/EPSIS"
OUT = Path("data/processed/first")

# (plant_col, gen_col) per fuel block — verified col layout
BLOCKS = {
    "수력":            (1, 2),
    "석탄화력":         (3, 4),
    "유류및가스화력":    (5, 6),
    "내연력복합화력":    (7, 8),
    "원자력":          (9, 10),
    "신재생및기타":      (11, 12),
}
# fossil per task definition (석탄 + 유류·가스 + 내연·복합)
FOSSIL_BLOCKS = {"석탄화력", "유류및가스화력", "내연력복합화력"}

AGG_COMPANY_KEYS = ["합계", "Total", "Subtotal", "자회사", "소계"]  # not real companies
EMPTY = {"", '""', "nan", "none", "-", "nat"}

# 2024 export artifact: KHNP's 신재생및기타 block (cols 11,12) is an EXACT duplicate of
# its 원자력 block (same plant names + same generation). Those nuclear rows are already
# counted in the 원자력 block, so when they LEAK into the 신재생 block we must drop them
# (else nuclear is double-counted: 2024 Σ inflates 594→770 TWh). Detected by nuclear
# plant token appearing in the 신재생및기타 block.
NUCLEAR_PLANT_TOKENS = {"고리", "신고리", "새울", "월성", "한빛", "한울",
                        "신월성", "신한울", "원자력"}

# normalize renewable fuel_type labels in the 신재생및기타 block (raw is inconsistent
# across years: 바이오 vs 바이오매스, 한전태양광 vs 태양광)
RENEW_NORM = {
    "바이오": "바이오매스",
    "한전태양광": "태양광",
    "한전 태양광": "태양광",
    "(신재생)": "신재생(기타)",
}


def _year(path: str):
    m = re.search(r"(20\d\d)", os.path.basename(path))
    return int(m.group(1)) if m else None


def _clean_cell(s) -> str:
    """Strip NUL bytes / surrounding quotes / collapse whitespace."""
    if s is None:
        return ""
    t = str(s).replace("\x00", "").strip().strip('"').strip()
    t = re.sub(r"\s+", " ", t)
    return t


def clean_plant(raw: str) -> str:
    """Canonical plant name: remove NUL, internal spaces, unit-range suffixes (#3~6,
    #1,2, #1~10), trailing C/C marker kept-ish. Returns '' for non-plant tokens."""
    t = _clean_cell(raw)
    if not t:
        return ""
    # drop unit-range / unit-list suffixes:  #3~6  #1,2  #1~10  #2  #1
    t = re.sub(r"#\s*[\d,~\-\s]+", "", t)
    # remove all internal spaces (영 흥 -> 영흥, 보  령 C/C -> 보령C/C)
    t = t.replace(" ", "")
    # strip trailing punctuation
    t = t.strip(" .-")
    return t


def is_subtotal(plant_clean: str) -> bool:
    return plant_clean == "계"


def is_nonplant_token(plant_clean: str) -> bool:
    """Tokens that are fuel categories / aggregate buckets, not a single geocodable
    place. e.g. (양수)(원자력)(복합)(집단)(기타)(신재생), 무연탄/유연탄, LNG, 유류,
    내연력, 복합/집단, 부생가스, 기타, 기타상용자가, 폐기물에너지, 수력/양수 echoes,
    and the 집단(…) district-energy buckets + 기타복합 (have NO single location)."""
    if not plant_clean:
        return True
    if plant_clean.startswith("(") and plant_clean.endswith(")"):
        return True
    if plant_clean.startswith("집단("):     # 집단(LNG)/집단(석탄)/집단(부생)/… buckets
        return True
    NONPLACE = {
        "무연탄", "유연탄", "LNG", "유류", "내연력", "복합/집단", "부생가스",
        "기타", "기타상용자가", "폐기물에너지", "수력", "양수", "원자력",
        "신재생에너지", "복합집단", "기타복합", "기타소수력", "기타소수",
    }
    return plant_clean in NONPLACE


def is_pumped_storage(plant_clean: str) -> bool:
    """Pumped-storage / 양수 hydro. In 2023/2024 KHNP's 양수 rows leaked into the
    석탄화력 block (export artifact) — they are NOT coal/fossil and must be excluded
    from the fossil sum (else 석탄화력 inflates by ~7.5 TWh of hydro)."""
    return plant_clean.endswith("양수")


def load_long(path: str) -> pd.DataFrame:
    with open(path, encoding="cp949", newline="") as fh:
        rows = list(csv.reader(fh))
    yr = _year(path)
    body = rows[2:]  # skip 2 header rows
    # forward-fill company in col0
    company = None
    recs = []
    for r in body:
        if len(r) < 14:
            r = r + [""] * (14 - len(r))
        c0 = _clean_cell(r[0])
        if c0:
            company = c0
        if company is None:
            continue
        is_agg_co = any(k in company for k in AGG_COMPANY_KEYS)
        for fuel, (pc, gc) in BLOCKS.items():
            plant_raw = _clean_cell(r[pc])
            gen = pd.to_numeric(_clean_cell(r[gc]).replace(",", ""), errors="coerce")
            plant_clean = clean_plant(plant_raw)
            # drop pure-empty: no plant token AND no generation
            if (not plant_raw or plant_raw.lower() in EMPTY) and (pd.isna(gen) or gen == 0):
                continue
            if not plant_raw or plant_raw.lower() in EMPTY:
                continue
            # 신재생 block: the plant cell IS the renewable fuel type
            if fuel == "신재생및기타":
                # 2024 export artifact: nuclear plants duplicated into this block ->
                # drop (already counted in 원자력 block). See NUCLEAR_PLANT_TOKENS note.
                if plant_clean in NUCLEAR_PLANT_TOKENS:
                    continue
                ft = plant_clean if plant_clean else "신재생(기타)"
                fuel_type = RENEW_NORM.get(ft, ft)
            else:
                fuel_type = fuel
            recs.append({
                "company": company,
                "plant_raw": plant_raw,
                "plant_clean": plant_clean,
                "fuel_block": fuel,
                "fuel_type": fuel_type,
                "year": yr,
                "generation_mwh": gen,
                "is_fossil": fuel in FOSSIL_BLOCKS,
                "is_subtotal": is_subtotal(plant_clean),
                "is_aggregate_company": is_agg_co,
                "is_nonplant_token": is_nonplant_token(plant_clean),
                "is_pumped_storage": is_pumped_storage(plant_clean),
            })
    return pd.DataFrame(recs)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    files = sorted(glob.glob(os.path.join(RAW, "*.csv")))
    longs = [load_long(f) for f in files]
    full = pd.concat(longs, ignore_index=True)
    yrs = sorted(int(y) for y in full.year.dropna().unique())
    start, end = min(yrs), max(yrs)
    out_path = OUT / f"5_Electricity_EPSIS_{start}_{end}_production.csv"
    full.to_csv(out_path, index=False, encoding="utf-8-sig")

    print("=" * 72)
    print("elec_epsis Stage 1 — long-form (EPSIS 회사별 발전량)")
    print("=" * 72)
    print(f"-> {out_path}")
    print(f"  rows={len(full):,}  cols={len(full.columns)}  -> {list(full.columns)}")
    print(f"  files={[os.path.basename(f) for f in files]}")
    print(f"  연도: {yrs}   ⚠ COVERAGE GAP: spec wants 2001–2024, only {start}–{end} present")
    print(f"  unit: generation_mwh = MWh (raw, unconverted)")
    print(f"  fuel_block: {sorted(full.fuel_block.unique())}")
    print(f"  fuel_type (distinct): {sorted(full.fuel_type.unique())}")
    g = full.dropna(subset=["generation_mwh"])
    # exclude subtotals & aggregate companies for the per-year sanity sums
    real = g[(~g.is_subtotal) & (~g.is_aggregate_company)]
    print("\n  per-year plant-level (excl. 계 & aggregate companies):")
    for y in yrs:
        sub = real[real.year == y]
        tot = sub.generation_mwh.sum()
        # fossil for sums excludes pumped-storage (mislabeled into 석탄 block)
        fos = sub[sub.is_fossil & ~sub.is_pumped_storage].generation_mwh.sum()
        print(f"   [{y}] Σ={tot/1e6:>7,.1f} TWh  fossil={fos/1e6:>7,.1f} TWh"
              f" ({fos/tot*100:4.0f}%)  geocodable-plants="
              f"{sub[sub.is_fossil & ~sub.is_nonplant_token & ~sub.is_pumped_storage].plant_clean.nunique()}")
    print(f"\n  flagged rows: subtotal(계)={int(full.is_subtotal.sum())}  "
          f"aggregate_company={int(full.is_aggregate_company.sum())}  "
          f"nonplant_token={int(full.is_nonplant_token.sum())}  "
          f"pumped_storage={int(full.is_pumped_storage.sum())}")


if __name__ == "__main__":
    main()
