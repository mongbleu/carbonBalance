# -*- coding: utf-8 -*-
"""Validate the 5m-resampled landcover (2020/2021) against the EXACT 1m raster .vat.dbf.

The 1m .vat.dbf holds the true national pixel count per class (1 px = 1 m²). The 5m pipeline
output gives area_ha per admin × L3; summed nationally per L1 it must match the 1m vat L1
area (1 px_5m = 25 m²) within tolerance — proving the 5m resampling preserves areas for the
admin-level carbon map. Reports per-L1 % deviation.

Run:  python scripts/landcover/_validate_5m_vs_vat.py
"""
import sys
from pathlib import Path
import pandas as pd, pyogrio

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
OUT = Path("E:/Yuujeong/CarbonBalance/data/processed/landcover")
SRC = Path("E:/Yuujeong/CarbonBalance/data/interim/lc_src")
L1NAME = {100: "시가화", 200: "농업", 300: "산림", 400: "초지", 500: "습지",
          600: "나지", 700: "수역", 900: "미분류"}

for year in ["2020", "2021"]:
    sido = OUT / f"lc_area_sido_{year}.csv"
    vat = SRC / f"LC{year}_withborder.tif.vat.dbf"
    if not sido.exists() or not vat.exists():
        print(f"{year}: missing ({sido.exists()=}, {vat.exists()=})"); continue
    # 5m result national L1 (ha)
    d = pd.read_csv(sido)
    d["L1"] = pd.to_numeric(d["L1_CODE"], errors="coerce").fillna(900).astype(int)
    five = d.groupby("L1")["area_ha"].sum()
    # 1m vat national L1 (ha): count m² /1e4
    v = pyogrio.read_dataframe(vat)
    v = v[v["Value"] != 65535].copy()
    v["L1"] = (v["Value"].astype(int) // 100 * 100).clip(upper=900)
    v.loc[v["Value"] >= 990, "L1"] = 900
    one = v.groupby("L1")["Count"].sum() / 1e4
    print(f"\n=== {year}: 5m (admin-summed) vs 1m vat.dbf — national L1 area (ha) ===")
    print(f"  {'L1':<8}{'5m_ha':>14}{'1m_ha':>14}{'Δ%':>9}")
    for k in sorted(set(one.index) | set(five.index)):
        a = float(five.get(k, 0)); b = float(one.get(k, 0))
        d_ = (a - b) / b * 100 if b else float('nan')
        print(f"  {L1NAME.get(k,k):<8}{a:>14,.0f}{b:>14,.0f}{d_:>8.2f}%")
    # land total (excl 수역700, 미분류900) — note: 5m result excludes UNASSIGNED sea already
    land5 = five[[k for k in five.index if k not in (700, 900)]].sum()
    land1 = one[[k for k in one.index if k not in (700, 900)]].sum()
    print(f"  land(100-600) 5m {land5:,.0f} vs 1m {land1:,.0f} ha (Δ {(land5-land1)/land1*100:.2f}%)")
