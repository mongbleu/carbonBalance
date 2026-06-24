#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
★ 최종 결과물 ★ — dongri(동리, 최소단위) 탄소수지 = 다운스케일 gross − 산림흡수, 집계·검증·지도.

dongri net(tCO2) = gross_cal(다운스케일, 시군구 budget 보존) + removal(sum_grid_c 배분, 음수).
  · 흡수 2variant(M1 시군구보존 / M2 전국균일) 각각 net 산출·비교.
입력: dongri_gross_downscaled.csv, dongri_removal_forest.csv, dongri_2024.shp
산출: data/processed/budget/dongri_carbon_budget.csv (gross/removal_m1,m2/net_m1,m2)
      output/maps/dongri_{gross,removal,net}_2023.png  (+ emd/sig 집계 검증)
실행: geo-ml3 (source scripts/maps/_env_render.sh ; "$RENDERPY" ...)  단위: tCO2(지도 라벨 Gg).
"""
import os
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm, BoundaryNorm
from matplotlib.cm import ScalarMappable

mpl.rcParams["font.family"] = "Malgun Gothic"
mpl.rcParams["axes.unicode_minus"] = False
OUT = "data/processed/budget"
OUTDIR = "output/maps"
os.makedirs(OUTDIR, exist_ok=True)
YEAR = 2023

# ---------- 조립 ----------
g = pd.read_csv(f"{OUT}/dongri_gross_downscaled.csv", dtype={"DR_CD": str, "SIG_CD": str})
r = pd.read_csv(f"{OUT}/dongri_removal_forest.csv", dtype={"DR_CD": str, "SIG_CD": str})
d = g.merge(r[["DR_CD", "removal_m1_tCO2", "removal_m2_tCO2"]], on="DR_CD", how="left").fillna(
    {"removal_m1_tCO2": 0, "removal_m2_tCO2": 0})
d["net_m1_tCO2"] = d.gross_cal_tCO2 + d.removal_m1_tCO2
d["net_m2_tCO2"] = d.gross_cal_tCO2 + d.removal_m2_tCO2
d.to_csv(f"{OUT}/dongri_carbon_budget.csv", index=False, encoding="utf-8-sig")
print(f"[dongri budget] {len(d)} 동리")
print(f"  전국합(Gg): gross={d.gross_cal_tCO2.sum()/1e3:,.0f}  removal_m1={d.removal_m1_tCO2.sum()/1e3:,.0f}"
      f"  net_m1={d.net_m1_tCO2.sum()/1e3:,.0f}  net_m2={d.net_m2_tCO2.sum()/1e3:,.0f}")
print(f"  순흡수 동리(net<0): m1={ (d.net_m1_tCO2<0).sum()}  m2={(d.net_m2_tCO2<0).sum()}")

# ---------- 집계 검증 (dongri→시군구 == budget gross / sum_grid_c) ----------
b = pd.read_csv(f"{OUT}/budget_municipal_ts.csv", dtype={"SIG_CD": str})
b = b[b.yr == YEAR].groupby("SIG_CD", as_index=False).gross_terr_Gg.sum()
agg = d.groupby("SIG_CD").agg(gross=("gross_cal_tCO2", "sum"), net1=("net_m1_tCO2", "sum")).reset_index()
agg["gross_Gg"] = agg.gross / 1e3
chk = agg.merge(b, on="SIG_CD", how="left")
print(f"[검증] |Σdongri gross − budget gross| max = {(chk.gross_Gg - chk.gross_terr_Gg).abs().max():.4f} Gg")

# ---------- dongri 지도 ----------
geo = gpd.read_file("data/boundary2024/dongri_2024.shp")
geo["geometry"] = geo.geometry.make_valid()
geo["DR_CD"] = geo.DR_CD.astype(str)
gd = geo.merge(d, on="DR_CD", how="left")
print(f"[map join] {gd.net_m1_tCO2.notna().sum()}/{len(geo)} dongri matched")

CAP = ("다운스케일: 9분류 토지피복 회귀→budget v0.1 gross(시군구) mass-preserving 캘리브레이션 ｜ "
       "흡수: 연구실 sum_grid_c 산림면적 배분(M1) ｜ 단위 Gg CO₂eq ｜ {y}\n"
       "[주의] 시군구 내부 분포는 토지피복 가중(공간CV R²<0, §한계). 회색=데이터없음. 경계 GIR/dongri_2024 EPSG:5179")


def _finish(fig, ax, title, fname, sm, label, ticks=None):
    ax.set_title(title, fontsize=15, fontweight="bold", pad=12); ax.axis("off")
    sm.set_array([])
    cb = fig.colorbar(sm, ax=ax, fraction=0.035, pad=0.02, ticks=ticks)
    cb.set_label(label, fontsize=10); cb.ax.tick_params(labelsize=8)
    fig.text(0.5, 0.045, CAP.format(y=YEAR), ha="center", va="top", fontsize=7.5, color="#333")
    plt.subplots_adjust(bottom=0.10, top=0.95)
    fig.savefig(f"{OUTDIR}/{fname}", dpi=300, bbox_inches="tight"); plt.close(fig)
    print(f"[saved] {fname}")


def draw_div(col, title, fname, label):
    have = gd[gd[col].notna()]; none = gd[gd[col].isna()]
    v = have[col] / 1e3   # Gg
    norm = TwoSlopeNorm(vcenter=0, vmin=min(v.min(), -1), vmax=v.max())
    cm = plt.get_cmap("RdBu_r")
    fig, ax = plt.subplots(figsize=(9, 11))
    if len(none): none.plot(ax=ax, color="#d9d9d9", edgecolor="none")
    have.assign(_v=v).plot(ax=ax, column="_v", cmap=cm, norm=norm, edgecolor="none")
    _finish(fig, ax, title, fname, ScalarMappable(cmap=cm, norm=norm), label)


def draw_seq(col, title, fname, cmap, label, absval=False):
    have = gd[gd[col].notna()]; none = gd[gd[col].isna()]
    v = (have[col].abs() if absval else have[col]) / 1e3
    edges = np.unique(np.quantile(v[v > 0], np.linspace(0, 1, 7))) if (v > 0).any() else np.array([0, 1])
    cm = plt.get_cmap(cmap, max(len(edges) - 1, 1)); norm = BoundaryNorm(edges, cm.N)
    fig, ax = plt.subplots(figsize=(9, 11))
    if len(none): none.plot(ax=ax, color="#d9d9d9", edgecolor="none")
    have.assign(_v=v).plot(ax=ax, column="_v", cmap=cm, norm=norm, edgecolor="none")
    _finish(fig, ax, title, fname, ScalarMappable(cmap=cm, norm=norm), label, edges)


draw_div("net_m1_tCO2", f"동리별 순배출량 ({YEAR})", f"dongri_net_{YEAR}.png",
         "순배출량 (Gg CO₂eq)  <-흡수 | 배출->")
draw_seq("gross_cal_tCO2", f"동리별 총배출량 (다운스케일, {YEAR})", f"dongri_gross_{YEAR}.png",
         "YlOrRd", "총배출량 (Gg CO₂eq)")
draw_seq("removal_m1_tCO2", f"동리별 산림흡수량 ({YEAR})", f"dongri_removal_{YEAR}.png",
         "Greens", "산림흡수량 |값| (Gg CO₂eq)", absval=True)
print("done")
