#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
탄소수지논문 모델 2021–2023 시계열 choropleth.
파일명·용어 통일(2026-12-02): balance(순수지)=구 net · emission(총배출)=구 gross.

연도 간 비교를 위해 **공통 분류구간**(3개년 pooled) 사용 (geospatial §G.4):
  · balance  — 발산형 RdBu_r, 0 기준, pooled p0.5–p99.5 클리핑(극단값 포화, 캡션 명시)
  · emission — YlOrRd, 3개년 pooled 분위수(k=6) 공통 경계
  · removal  — 연도상수이므로 1장 (Greens, |값| 분위수)
스케일: fine(동리 18,816) + 시군구(229).  단위 라벨 Gg CO₂eq. 렌더 geo-ml3.
산출: output/maps/paper/{balance,emission}_{fine,sig}_{YYYY}.png + removal_{fine,sig}.png
"""
import os
import sys
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm, BoundaryNorm
from matplotlib.cm import ScalarMappable
from shapely.ops import unary_union

mpl.rcParams["font.family"] = "Malgun Gothic"
mpl.rcParams["axes.unicode_minus"] = False
OUTDIR = "output/maps/paper"
os.makedirs(OUTDIR, exist_ok=True)
YEARS = [2021, 2022, 2023]
PB = "data/processed/paper_budget"


def polygonal(geom):
    if geom is None or geom.geom_type in ("Polygon", "MultiPolygon"):
        return geom
    if geom.geom_type == "GeometryCollection":
        polys = [g for g in geom.geoms if g.geom_type in ("Polygon", "MultiPolygon")]
        if polys:
            return unary_union(polys)
    return geom


CAP = ("탄소수지논문 모델(Ridge 다운스케일: 인구·토지피복·에너지) ｜ 캘리브레이션: 연도별 Σ17시도 공식 총배출(직접) ｜ "
       "흡수: 논문 balance(ArcGIS zonal, 연도상수) ｜ 단위 Gg CO₂eq ｜ 분류구간 2021–2023 공통(비교가능)·순수지 색은 p0.5–p99.5 클리핑(극단값 포화)\n"
       "[한계] 공간분포는 모델 추정(공간CV R2 0.1±1.5)·시군구 공식통계와 불일치 가능. 회색=데이터없음. GIR/dongri_2024 EPSG:5179")


def finish(fig, ax, title, fname, sm, label, ticks=None):
    ax.set_title(title, fontsize=15, fontweight="bold", pad=12)
    ax.axis("off")
    sm.set_array([])
    cb = fig.colorbar(sm, ax=ax, fraction=0.035, pad=0.02, ticks=ticks)
    cb.set_label(label, fontsize=10)
    cb.ax.tick_params(labelsize=8)
    fig.text(0.5, 0.045, CAP, ha="center", va="top", fontsize=7.5, color="#333")
    plt.subplots_adjust(bottom=0.10, top=0.95)
    fig.savefig(f"{OUTDIR}/{fname}", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"[saved] {fname}")


def draw_div(gdf, col, norm, title, fname, label):
    have, none = gdf[gdf[col].notna()], gdf[gdf[col].isna()]
    cm = plt.get_cmap("RdBu_r")
    fig, ax = plt.subplots(figsize=(9, 11))
    if len(none):
        none.plot(ax=ax, color="#d9d9d9", edgecolor="none")
    have.plot(ax=ax, column=col, cmap=cm, norm=norm, edgecolor="none")
    finish(fig, ax, title, fname, ScalarMappable(cmap=cm, norm=norm), label)


def draw_seq(gdf, col, edges, cmap, title, fname, label):
    have, none = gdf[gdf[col].notna()], gdf[gdf[col].isna()]
    cm = plt.get_cmap(cmap, max(len(edges) - 1, 1))
    norm = BoundaryNorm(edges, cm.N)
    fig, ax = plt.subplots(figsize=(9, 11))
    if len(none):
        none.plot(ax=ax, color="#d9d9d9", edgecolor="none")
    have.plot(ax=ax, column=col, cmap=cm, norm=norm, edgecolor="none")
    finish(fig, ax, title, fname, ScalarMappable(cmap=cm, norm=norm), label, edges)


# ---------- 데이터 ----------
fine = pd.read_csv(f"{PB}/balance_fine_2021_2023.csv", dtype={"DR_CD": str, "SIG_CD": str})
sig = pd.read_csv(f"{PB}/balance_sig_2021_2023.csv", dtype={"SIG_CD": str})

geo_f = gpd.read_file("data/boundary2024/dongri_2024.shp")
geo_f["geometry"] = geo_f.geometry.make_valid().apply(polygonal)
geo_f["DR_CD"] = geo_f.DR_CD.astype(str)
geo_f = geo_f[["DR_CD", "geometry"]]

geo_s = gpd.read_file("data/raw/boundaries/municipal_gir_2024.shp").set_crs(epsg=5179, allow_override=True)
geo_s["geometry"] = geo_s.geometry.make_valid().apply(polygonal)
geo_s["SIG_CD"] = geo_s.SIG_CD.astype(str).str.zfill(5)
geo_s = geo_s[["SIG_CD", "geometry"]]

# ---------- 공통 분류구간 (3개년 pooled, Gg) ----------
fine["balance_Gg"] = fine.balance_t / 1e3
fine["emission_Gg"] = fine.emission_t / 1e3
fine["removal_Gg"] = fine.removal_t / 1e3


def robust_div_norm(v):
    lo = min(float(np.quantile(v, 0.005)), -1.0)
    hi = max(float(np.quantile(v, 0.995)), 1.0)
    return TwoSlopeNorm(vcenter=0, vmin=lo, vmax=hi)


norm_f = robust_div_norm(fine.balance_Gg)
pos_f = fine.emission_Gg[fine.emission_Gg > 0]
edges_f = np.unique(np.quantile(pos_f, np.linspace(0, 1, 7)))
norm_s = robust_div_norm(sig.balance_Gg)
pos_s = sig.emission_Gg[sig.emission_Gg > 0]
edges_s = np.unique(np.quantile(pos_s, np.linspace(0, 1, 7)))
print(f"[breaks] fine balance [{norm_f.vmin:,.0f}, {norm_f.vmax:,.0f}] | emission edges {np.round(edges_f, 1).tolist()}")
print(f"[breaks] sig  balance [{norm_s.vmin:,.0f}, {norm_s.vmax:,.0f}] | emission edges {np.round(edges_s, 1).tolist()}")

# ---------- 연도별 지도 ----------
for y in YEARS:
    fy = geo_f.merge(fine[fine.year == y][["DR_CD", "balance_Gg", "emission_Gg"]], on="DR_CD", how="left")
    print(f"[join fine {y}] {fy.balance_Gg.notna().sum()}/{len(fy)}")
    draw_div(fy, "balance_Gg", norm_f, f"동리별 순수지 (탄소수지논문 모델, {y})",
             f"balance_fine_{y}.png", "순수지 (Gg CO₂eq)  <-흡수우세 | 배출우세->")
    draw_seq(fy, "emission_Gg", edges_f, "YlOrRd", f"동리별 총배출량 (탄소수지논문 모델, {y})",
             f"emission_fine_{y}.png", "총배출량 (Gg CO₂eq)")

    sy = geo_s.merge(sig[sig.year == y][["SIG_CD", "balance_Gg", "emission_Gg"]], on="SIG_CD", how="left")
    print(f"[join sig {y}] {sy.balance_Gg.notna().sum()}/{len(sy)}")
    draw_div(sy, "balance_Gg", norm_s, f"시군구별 순수지 (탄소수지논문 모델, {y})",
             f"balance_sig_{y}.png", "순수지 (Gg CO₂eq)  <-흡수우세 | 배출우세->")
    draw_seq(sy, "emission_Gg", edges_s, "YlOrRd", f"시군구별 총배출량 (탄소수지논문 모델, {y})",
             f"emission_sig_{y}.png", "총배출량 (Gg CO₂eq)")

# ---------- 흡수 (연도상수 → 1장씩) ----------
f0 = fine[fine.year == YEARS[-1]]
fy = geo_f.merge(f0[["DR_CD", "removal_Gg"]], on="DR_CD", how="left")
fy["rm_abs"] = fy.removal_Gg.abs()
pos_r = fy.rm_abs[fy.rm_abs > 0]
edges_r = np.unique(np.quantile(pos_r, np.linspace(0, 1, 7)))
draw_seq(fy, "rm_abs", edges_r, "Greens", "동리별 산림흡수량 (논문 balance, 연도상수)",
         "removal_fine.png", "산림흡수량 |값| (Gg CO₂eq)")
sy = geo_s.merge(sig[sig.year == YEARS[-1]][["SIG_CD", "removal_Gg"]], on="SIG_CD", how="left")
sy["rm_abs"] = sy.removal_Gg.abs()
pos_r = sy.rm_abs[sy.rm_abs > 0]
edges_r = np.unique(np.quantile(pos_r, np.linspace(0, 1, 7)))
draw_seq(sy, "rm_abs", edges_r, "Greens", "시군구별 산림흡수량 (논문 balance, 연도상수)",
         "removal_sig.png", "산림흡수량 |값| (Gg CO₂eq)")
print("done")
