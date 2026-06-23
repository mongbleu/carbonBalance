#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
탄소수지지도 (carbon budget choropleth) — 영토기반(직접) + 산림지 흡수.
입력: data/processed/budget/budget_{metro,municipal}_ts.csv + GIR 경계
산출: output/maps/budget_{gross,removal,net}_{metro,sigungu}_2023.png
      + output/maps/budget_net_perarea_{metro,sigungu}_2023.png  (면적당, outputs §4.2)
규칙(geospatial.md G.4/G.5):
  · 총배출/흡수(절대) = sequential.  순배출 = diverging(RdBu_r) 0기준.
  · 단위 Gg CO₂eq. 직접(territorial). 흡수=LULUCF 산림지. 캡션 명시.
실행: geo-ml3 (source scripts/maps/_env_render.sh ; "$RENDERPY" ...)
"""
import os
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.colors import BoundaryNorm, TwoSlopeNorm
from matplotlib.cm import ScalarMappable

mpl.rcParams["font.family"] = "Malgun Gothic"
mpl.rcParams["axes.unicode_minus"] = False
YEAR = 2023
OUTDIR = "output/maps"
os.makedirs(OUTDIR, exist_ok=True)
NODATA = "#d9d9d9"
CAP = ("출처: 지역 GHG 통계 정본(시도/시군구) ｜ 단위: Gg CO₂eq ｜ {yr}년 ｜ 기준: 직접배출(영토기반)\n"
       "순배출 = 총배출 - 흡수(LULUCF 산림지).  분류: 분위수.  회색=데이터 없음.  경계: GIR 2024, EPSG:5179")


def quantile_edges(v, k=6):
    return np.unique(np.quantile(v, np.linspace(0, 1, k + 1)))


def draw_seq(gdf, col, title, fname, cmap, label, use_abs=False):
    g = gdf.copy()
    g["_v"] = g[col].abs() if use_abs else g[col]
    have = g[g["_v"].notna()]
    none = g[g["_v"].isna()]
    edges = quantile_edges(have["_v"].values)
    cm = plt.get_cmap(cmap, len(edges) - 1)
    norm = BoundaryNorm(edges, cm.N)
    fig, ax = plt.subplots(figsize=(9, 11))
    if len(none):
        none.plot(ax=ax, color=NODATA, edgecolor="white", linewidth=0.2)
    have.plot(ax=ax, column="_v", cmap=cm, norm=norm, edgecolor="white", linewidth=0.2)
    _finish(fig, ax, title, fname, ScalarMappable(cmap=cm, norm=norm), label, edges)


def draw_div(gdf, col, title, fname, label):
    have = gdf[gdf[col].notna()]
    none = gdf[gdf[col].isna()]
    vmax = have[col].abs().max()
    vmin = have[col].min()
    norm = TwoSlopeNorm(vcenter=0, vmin=min(vmin, -1), vmax=vmax)
    cm = plt.get_cmap("RdBu_r")
    fig, ax = plt.subplots(figsize=(9, 11))
    if len(none):
        none.plot(ax=ax, color=NODATA, edgecolor="white", linewidth=0.2)
    have.plot(ax=ax, column=col, cmap=cm, norm=norm, edgecolor="white", linewidth=0.2)
    _finish(fig, ax, title, fname, ScalarMappable(cmap=cm, norm=norm), label, None)


def _finish(fig, ax, title, fname, sm, label, ticks):
    ax.set_title(title, fontsize=15, fontweight="bold", pad=12)
    ax.axis("off")
    sm.set_array([])
    cb = fig.colorbar(sm, ax=ax, fraction=0.035, pad=0.02,
                      ticks=ticks if ticks is not None else None,
                      format="%.0f")
    cb.set_label(label, fontsize=10)
    cb.ax.tick_params(labelsize=8)
    fig.text(0.5, 0.045, CAP.format(yr=YEAR), ha="center", va="top", fontsize=7.5, color="#333")
    plt.subplots_adjust(bottom=0.10, top=0.95)
    fig.savefig(f"{OUTDIR}/{fname}", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"[saved] {fname}")


def load_boundary(path, key):
    g = gpd.read_file(path)
    g["geometry"] = g.geometry.make_valid()
    g[key] = g[key].astype(str).str.zfill(2 if key == "CTPRVN_CD" else 5)
    g["area_km2"] = g.geometry.area / 1e6
    return g


# ---------- 데이터 ----------
me = pd.read_csv("data/processed/budget/budget_metro_ts.csv", dtype={"CTPRVN_CD": str})
me["CTPRVN_CD"] = me.CTPRVN_CD.str.zfill(2)
me = me[me.yr == YEAR]
mu = pd.read_csv("data/processed/budget/budget_municipal_ts.csv", dtype={"SIG_CD": str})
mu["SIG_CD"] = mu.SIG_CD.str.zfill(5)
mu = mu[mu.yr == YEAR].groupby("SIG_CD", as_index=False)[
    ["gross_terr_Gg", "removal_forest_Gg", "net_terr_Gg"]].sum()

gb_m = load_boundary("data/raw/boundaries/metro_gir_2024.shp", "CTPRVN_CD").merge(me, on="CTPRVN_CD", how="left")
gb_s = load_boundary("data/raw/boundaries/municipal_gir_2024.shp", "SIG_CD").merge(mu, on="SIG_CD", how="left")
print(f"[join] metro {gb_m.net_terr_Gg.notna().sum()}/17  sigungu {gb_s.net_terr_Gg.notna().sum()}/229")

for g in (gb_m, gb_s):
    g["net_perarea"] = g["net_terr_Gg"] / g["area_km2"]   # Gg/km²

# ---------- 지도 ----------
for gdf, scope, sc in [(gb_m, "metro", "시도"), (gb_s, "sigungu", "시군구")]:
    draw_seq(gdf, "gross_terr_Gg", f"{sc}별 총배출량 (직접, {YEAR})",
             f"budget_gross_{scope}_{YEAR}.png", "YlOrRd", "총배출량 (Gg CO₂eq)")
    draw_seq(gdf, "removal_forest_Gg", f"{sc}별 산림지 흡수량 ({YEAR})",
             f"budget_removal_{scope}_{YEAR}.png", "Greens", "산림지 흡수량 |값| (Gg CO₂eq)", use_abs=True)
    draw_div(gdf, "net_terr_Gg", f"{sc}별 순배출량 (총배출-산림흡수, {YEAR})",
             f"budget_net_{scope}_{YEAR}.png", "순배출량 (Gg CO₂eq)  ←흡수우세 | 배출우세→")
    draw_div(gdf, "net_perarea", f"{sc}별 면적당 순배출량 ({YEAR})",
             f"budget_net_perarea_{scope}_{YEAR}.png", "순배출 밀도 (Gg CO₂eq/km²)")
print("done")
