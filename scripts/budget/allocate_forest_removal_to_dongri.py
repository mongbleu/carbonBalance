#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
시군구 산림흡수(sum_grid_c, 연구실 grid 모델) → dongri 면적 배분.

사용자 지시(2026-06-23):
  · 흡수 = 연구실 모델값 `sum_grid_c`(municipal_gir_2024 dbf, 시군구, tCO2, 전부 ≥0).
  · 모든 연도 동일 적용(연도 상수) — 연차 토지피복 증감은 map edition 아티팩트(methodology §2.3).
  · dongri로 산림면적 배분, **2가지 배분 방식 모두 계산·비교**.
  ※ 면적 소스: 9분류 VALUE_forest == LULUCF 산림지 L1=300 (정의상 동일, 검증됨) → 단일 산림면적 사용.
배분 2방식:
  Method 1 (시군구 내 정규화, 시군구 sum_grid_c 총량 정확 보존):
      removal[d] = sum_grid_c[sig] × forest[d] / Σ_{d'∈sig} forest[d']
  Method 2 (전국 균일 흡수원단위, 공간 균질 가정·시군구 총량 비보존):
      rate = Σ sum_grid_c / Σ forest ;  removal[d] = rate × forest[d]
산출: data/processed/budget/dongri_removal_forest.csv  (removal_m1_tCO2, removal_m2_tCO2)
부호: 흡수 = 음(-)으로 저장(순배출 합산용). 단위: tCO2.
"""
import os
import numpy as np
import pandas as pd
import geopandas as gpd

OUT = "data/processed/budget"
os.makedirs(OUT, exist_ok=True)
YEAR_FOREST = 2023   # 면적 share 기준 연도(흡수는 연도 상수)

# ---------- 1) 시군구 sum_grid_c (연구실 흡수 모델) ----------
g = gpd.read_file("data/raw/boundaries/municipal_gir_2024.shp")
g["SIG_CD"] = g.SIG_CD.astype(str).str.zfill(5)
g["sum_grid_c"] = pd.to_numeric(g["sum_grid_c"], errors="coerce").fillna(0.0)
sg = g[["SIG_CD", "sum_grid_c"]].copy()
print(f"[sum_grid_c] {len(sg)} 시군구  전국합 {sg.sum_grid_c.sum():,.0f} tCO2")

# ---------- 2) dongri 산림면적 2종 ----------
# Variant A: 9분류 VALUE_forest
da = pd.read_csv(f"data/processed/second/Landuse_Dongri-{YEAR_FOREST}_wide.csv",
                 dtype={"DR_CD": str, "SIG_CD": str})
da["SIG_CD"] = da.SIG_CD.str.zfill(5)
fa = da[["DR_CD", "SIG_CD", "VALUE_forest"]].rename(columns={"VALUE_forest": "forest_A"})

# Variant B: LULUCF 산림지 L1=300
lb = pd.read_csv(f"data/processed/landcover/lc_area_dongri_{YEAR_FOREST}.csv",
                 dtype={"DR_CD": str, "SIG_CD": str})
fb = (lb[lb.L1_CODE == 300].groupby("DR_CD", as_index=False).area_ha.sum()
      .rename(columns={"area_ha": "forest_B"}))

d = fa.merge(fb, on="DR_CD", how="left")
d["forest_B"] = d.forest_B.fillna(0.0)
print(f"[dongri] {len(d)} 동리  산림면적 9분류={d.forest_A.sum():,.0f} ha  L1=300={d.forest_B.sum():,.0f} ha"
      f"  (동일? {np.allclose(d.forest_A, d.forest_B)})")
d["forest"] = d.forest_A   # 두 소스 동일 → 단일 산림면적
d = d.merge(sg, on="SIG_CD", how="left")
d["sum_grid_c"] = d.sum_grid_c.fillna(0.0)

# Method 1: 시군구 내 정규화 (sum_grid_c 시군구 총량 보존)
tot = d.groupby("SIG_CD").forest.transform("sum")
share = np.where(tot > 0, d.forest / tot, 0.0)
d["removal_m1_tCO2"] = -(d.sum_grid_c * share)

# Method 2: 전국 균일 흡수원단위(t/ha) × dongri 산림면적
rate = sg.sum_grid_c.sum() / d.forest.sum()
d["removal_m2_tCO2"] = -(rate * d.forest)
print(f"[Method2] 전국 흡수원단위 = {rate:.3f} tCO2/ha")

res = d[["DR_CD", "SIG_CD", "forest", "removal_m1_tCO2", "removal_m2_tCO2"]]
res.to_csv(f"{OUT}/dongri_removal_forest.csv", index=False, encoding="utf-8-sig")

# ---------- 3) 검증 ----------
# Method1 시군구 롤업 == sum_grid_c (총량 보존)
roll = res.groupby("SIG_CD").removal_m1_tCO2.sum().abs()
roll = roll.to_frame("m1").merge(sg.set_index("SIG_CD"), left_index=True, right_index=True)
roll["d"] = (roll.m1 - roll.sum_grid_c).abs()
print(f"\n[보존검산 M1] |Σdongri - sum_grid_c| max = {roll.d.max():.3f} tCO2 (시군구 총량 보존)")
miss = sg[(sg.sum_grid_c > 0)].merge(
    res.groupby("SIG_CD").forest.sum().rename("f"), on="SIG_CD", how="left")
miss_amt = miss[(miss.f.fillna(0) == 0)].sum_grid_c.sum()
print(f"  산림면적 0 시군구 미배분 흡수량: {miss_amt:,.0f} tCO2 ({(miss.f.fillna(0)==0).sum()} 시군구)")
print(f"[M1 전국합] {res.removal_m1_tCO2.sum():,.0f}  [M2 전국합] {res.removal_m2_tCO2.sum():,.0f} tCO2")
print(f"[M1 vs M2] 상관={res.removal_m1_tCO2.corr(res.removal_m2_tCO2):.4f}  "
      f"|M1-M2| median={(res.removal_m1_tCO2-res.removal_m2_tCO2).abs().median():.2f} max={(res.removal_m1_tCO2-res.removal_m2_tCO2).abs().max():.1f}")
print(f"\n[saved] {OUT}/dongri_removal_forest.csv  ({len(res)} 동리, 흡수 음수 tCO2)")
print("dongri 흡수 top5 (Method1):")
print(res.nsmallest(5, "removal_m1_tCO2")[["DR_CD", "SIG_CD", "removal_m1_tCO2", "removal_m2_tCO2"]].round(0).to_string(index=False))
