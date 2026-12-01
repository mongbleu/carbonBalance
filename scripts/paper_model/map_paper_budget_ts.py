#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
탄소수지논문 모델 2021–2023 시계열 choropleth.
용어(2026-12-02 통일): balance(순수지)·emission(총배출)·removal(흡수) + 연도.
스케일 3종: dongri(동리 18,816) · emd(읍면동 5,066) · sig(시군구 229).

연도 간 비교를 위해 **공통 분류구간**(3개년 pooled, 스케일별) 사용 (geospatial §G.4):
  · balance  — 발산형 RdBu_r, 0 기준, pooled p0.5–p99.5 클리핑(극단값 포화, 캡션 명시)
  · emission — YlOrRd, 3개년 pooled 분위수(k=6) 공통 경계
  · removal  — 연도상수이므로 스케일당 1장 (Greens, |값| 분위수)
단위 라벨 Gg CO₂eq. 렌더 geo-ml3.
산출: output/maps/paper/{balance,emission}_{dongri,emd,sig}_{YYYY}.png + removal_{dongri,emd,sig}.png (21종)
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


def robust_div_norm(v):
    lo = min(float(np.quantile(v, 0.005)), -1.0)
    hi = max(float(np.quantile(v, 0.995)), 1.0)
    return TwoSlopeNorm(vcenter=0, vmin=lo, vmax=hi)


def to_gg(df):
    for c in ["balance", "emission", "removal"]:
        if f"{c}_Gg" not in df.columns:
            df[f"{c}_Gg"] = df[f"{c}_t"] / 1e3
    return df


# ---------- 데이터 + 경계 (스케일 3종) ----------
dongri = to_gg(pd.read_csv(f"{PB}/balance_dongri_2021_2023.csv", dtype={"DR_CD": str, "SIG_CD": str}))
emd = to_gg(pd.read_csv(f"{PB}/balance_emd_2021_2023.csv", dtype={"EMD_CD": str, "SIG_CD": str}))
sig = pd.read_csv(f"{PB}/balance_sig_2021_2023.csv", dtype={"SIG_CD": str})

geo_d = gpd.read_file("data/boundary2024/dongri_2024.shp")
geo_d["geometry"] = geo_d.geometry.make_valid().apply(polygonal)
geo_d["DR_CD"] = geo_d.DR_CD.astype(str)
geo_d = geo_d[["DR_CD", "geometry"]]

geo_e = gpd.read_file("data/boundary2024/emd.shp", encoding="cp949").set_crs(epsg=5179, allow_override=True)
geo_e["geometry"] = geo_e.geometry.make_valid().apply(polygonal)
geo_e["EMD_CD"] = geo_e.EMD_CD.astype(str).str.zfill(8)
geo_e = geo_e[["EMD_CD", "geometry"]]

geo_s = gpd.read_file("data/raw/boundaries/municipal_gir_2024.shp").set_crs(epsg=5179, allow_override=True)
geo_s["geometry"] = geo_s.geometry.make_valid().apply(polygonal)
geo_s["SIG_CD"] = geo_s.SIG_CD.astype(str).str.zfill(5)
geo_s = geo_s[["SIG_CD", "geometry"]]

SCALES = [
    ("dongri", "동리별", dongri, geo_d, "DR_CD"),
    ("emd", "읍면동별", emd, geo_e, "EMD_CD"),
    ("sig", "시군구별", sig, geo_s, "SIG_CD"),
]

# ---------- 스케일별 공통 분류구간 + 연도별 지도 ----------
for key, kor, df, geo, jk in SCALES:
    norm = robust_div_norm(df.balance_Gg)
    pos = df.emission_Gg[df.emission_Gg > 0]
    edges = np.unique(np.quantile(pos, np.linspace(0, 1, 7)))
    print(f"[breaks {key}] balance [{norm.vmin:,.0f}, {norm.vmax:,.0f}] | emission edges {np.round(edges, 1).tolist()}")
    for y in YEARS:
        gy = geo.merge(df[df.year == y][[jk, "balance_Gg", "emission_Gg"]], on=jk, how="left")
        print(f"[join {key} {y}] {gy.balance_Gg.notna().sum()}/{len(gy)}")
        draw_div(gy, "balance_Gg", norm, f"{kor} 순수지 (탄소수지논문 모델, {y})",
                 f"balance_{key}_{y}.png", "순수지 (Gg CO₂eq)  <-흡수우세 | 배출우세->")
        draw_seq(gy, "emission_Gg", edges, "YlOrRd", f"{kor} 총배출량 (탄소수지논문 모델, {y})",
                 f"emission_{key}_{y}.png", "총배출량 (Gg CO₂eq)")
    # 흡수 (연도상수 → 1장)
    gy = geo.merge(df[df.year == YEARS[-1]][[jk, "removal_Gg"]], on=jk, how="left")
    gy["rm_abs"] = gy.removal_Gg.abs()
    pos_r = gy.rm_abs[gy.rm_abs > 0]
    edges_r = np.unique(np.quantile(pos_r, np.linspace(0, 1, 7)))
    draw_seq(gy, "rm_abs", edges_r, "Greens", f"{kor} 산림흡수량 (논문 balance, 연도상수)",
             f"removal_{key}.png", "산림흡수량 |값| (Gg CO₂eq)")
print("done")
