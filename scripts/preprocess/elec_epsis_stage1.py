# -*- coding: utf-8 -*-
"""elec_epsis · Stage 1 — 전력통계_회사별발전량(EPSIS) → long-form.

Spec (row 3, preprocess_1): long-form of electricity production, aggregated by energy source.
first_output: Electricity_EPSIS_<start>_<end>_production.csv

⚠ Raw reality (differs from spec's assumed variables):
  - EPSIS export is a WIDE ragged pivot: 구분(=회사) × {energy source → (발전소, 발전량) 컬럼쌍} + 총계.
  - NO address / 좌표X/Y columns  → stage-2 geocoding must use plant names (decision pending).
  - Only 2022, 2023, 2024 files present (spec said 2001–2024) → coverage gap flagged.

Output dir: data/processed/first/
"""
from __future__ import annotations
import sys
import glob
import os
import re
from pathlib import Path

import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

OUT = Path("data/processed/first")
RAW = "data/raw/EPSIS"

# energy-source plant column -> its 발전량 column (the 'Unnamed: N' to the right)
ES_GEN = {
    "수력": "Unnamed: 2",
    "석탄화력": "Unnamed: 4",
    "유류 및 가스화력": "Unnamed: 6",
    "내연력,복합화력": "Unnamed: 8",
    "원자력": "Unnamed: 10",
    "신재생 및 기타": "Unnamed: 12",
}
FOSSIL = {"석탄화력", "유류 및 가스화력", "내연력,복합화력"}
EMPTY = {"", '""', "nan", "None", "-"}


def _year(path):
    m = re.search(r"(20\d\d)", os.path.basename(path))
    return int(m.group(1)) if m else None


def load_long(path):
    df = pd.read_csv(path, encoding="cp949")
    df = df.drop(index=0).reset_index(drop=True)        # row0 = 발전소/발전량 sub-header
    df["구분"] = df["구분"].ffill()                       # company filled down
    # drop aggregate rows ('한전및자회사계 Subtotal', '합계 Total') — they double-count plants
    df = df[~df["구분"].astype(str).str.contains("Subtotal|Total|소계|합계", case=False, na=False)]
    recs = []
    yr = _year(path)
    for es, gcol in ES_GEN.items():
        if es not in df.columns or gcol not in df.columns:
            continue
        for _, r in df.iterrows():
            plant = str(r[es]).strip()
            if plant in EMPTY or plant == "nan":
                continue
            gen = pd.to_numeric(str(r[gcol]).replace(",", "").strip("\""), errors="coerce")
            recs.append({"company": str(r["구분"]).strip(), "plant": plant,
                         "energy_source": es, "generation_mwh": gen,
                         "is_fossil": es in FOSSIL, "year": yr})
    return pd.DataFrame(recs)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    files = sorted(glob.glob(os.path.join(RAW, "*.csv")))
    longs = [load_long(f) for f in files]
    full = pd.concat(longs, ignore_index=True)
    yrs = sorted(y for y in full.year.dropna().unique())
    start, end = int(min(yrs)), int(max(yrs))
    path = OUT / f"Electricity_EPSIS_{start}_{end}_production.csv"
    full.to_csv(path, index=False, encoding="utf-8-sig")

    print("=" * 70)
    print("elec_epsis Stage 1 — long-form (EPSIS 발전량)")
    print("=" * 70)
    print(f"-> {path}\n  rows={len(full):,}  files={[os.path.basename(f) for f in files]}")
    print(f"  연도: {yrs}  (⚠ 스펙 2001–2024 대비 {start}–{end}만 수집됨)")
    print(f"  energy_source: {sorted(full.energy_source.unique())}")
    print(f"  좌표 컬럼: 없음 → stage-2는 발전소명 지오코딩 필요(KAKAO, 결정 대기)")
    g = full.dropna(subset=["generation_mwh"])
    for y in yrs:
        sub = g[g.year == y]
        tot = sub.generation_mwh.sum()
        fos = sub[sub.is_fossil].generation_mwh.sum()
        print(f"  [{int(y)}] 발전량 Σ={tot/1e6:,.1f} TWh  화석 Σ={fos/1e6:,.1f} TWh "
              f"({fos/tot*100:.0f}%)  plants={sub.plant.nunique()}  companies={sub.company.nunique()}")


if __name__ == "__main__":
    main()
