#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Track B step 2 — ETS site 산업배출 choropleth (기초 시군구 + 광역 시도).

입력:
  data/processed/ets_admin/ets_sig_emissions_ts.csv
  data/processed/ets_admin/ets_metro_emissions_ts.csv
  data/raw/boundaries/municipal_gir_2024.shp  (SIG_CD, 229)
  data/raw/boundaries/metro_gir_2024.shp       (CTPRVN_CD, 17)
산출: output/maps/ets_site_emissions_{sigungu,metro}_{YEAR}.png  (300 dpi)

규칙(geospatial.md):
 - ETS 배출은 모두 양수 → sequential 팔레트(YlOrRd).
 - 분류: 분위수(quantile) k=6, 구간 경계 캡션 명시.
 - ETS 사업장 없는 시군구(36) = 회색 + "ETS 사업장 없음"(0 아님, 대형점원 부재).
 - 단위 Gg CO₂eq. ⚠ETS=대형 점원 부분집합(지역 총배출 아님) 캡션 명시.
"""
import os
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.colors import BoundaryNorm
from matplotlib.cm import ScalarMappable

mpl.rcParams["font.family"] = "Malgun Gothic"
mpl.rcParams["axes.unicode_minus"] = False

YEAR = 2023
OUTDIR = "output/maps"
os.makedirs(OUTDIR, exist_ok=True)
PALETTE = "YlOrRd"
NODATA = "#d9d9d9"

NOTE = ("출처: K-ETS 명세서(2015–2024) site-level 배분 v0.7  ｜  "
        "단위: Gg CO₂eq (=천 t)  ｜  분류: 분위수(quantile) k=6\n"
        "[주의] ETS 대형 점원 배출만 — 지역 총배출 아님(부분집합).  "
        "회색=ETS 사업장 없음(대형 점원 부재).  경계: GIR 2024, EPSG:5179")


def quantile_bins(vals, k=6):
    qs = np.linspace(0, 1, k + 1)
    edges = np.unique(np.quantile(vals, qs))
    return edges


def draw(gdf, valcol, title, fname, k=6):
    have = gdf[gdf[valcol].notna() & (gdf[valcol] > 0)]
    none = gdf[gdf[valcol].isna() | (gdf[valcol] <= 0)]
    edges = quantile_bins(have[valcol].values, k)
    cmap = plt.get_cmap(PALETTE, len(edges) - 1)
    norm = BoundaryNorm(edges, cmap.N)

    fig, ax = plt.subplots(1, 1, figsize=(9, 11))
    if len(none):
        none.plot(ax=ax, color=NODATA, edgecolor="white", linewidth=0.2)
    have.plot(ax=ax, column=valcol, cmap=cmap, norm=norm,
              edgecolor="white", linewidth=0.2)
    ax.set_title(title, fontsize=15, fontweight="bold", pad=12)
    ax.axis("off")

    # 범례 (구간 경계 명시)
    sm = ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, ax=ax, fraction=0.035, pad=0.02,
                        ticks=edges, format="%.0f")
    cbar.set_label("ETS site 배출량 (Gg CO₂eq)", fontsize=10)
    cbar.ax.tick_params(labelsize=8)

    fig.text(0.5, 0.045, NOTE, ha="center", va="top", fontsize=7.5, color="#333")
    plt.subplots_adjust(bottom=0.11, top=0.95)
    out = f"{OUTDIR}/{fname}"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"[saved] {out}  ({len(have)} colored, {len(none)} nodata, "
          f"bins={np.round(edges,1).tolist()})")


# ---------- 기초 시군구 ----------
sig = pd.read_csv("data/processed/ets_admin/ets_sig_emissions_ts.csv", dtype={"SIG_CD": str})
sig["SIG_CD"] = sig["SIG_CD"].str.zfill(5)
s = sig[sig.year == YEAR][["SIG_CD", "Gg"]]
b = gpd.read_file("data/raw/boundaries/municipal_gir_2024.shp")
b["geometry"] = b.geometry.make_valid()   # GIR 경계 13개 invalid → 렌더 전 복구
b["SIG_CD"] = b["SIG_CD"].astype(str).str.zfill(5)
gb = b.merge(s, on="SIG_CD", how="left")
print(f"[기초] matched {gb.Gg.notna().sum()}/{len(gb)}  nodata {gb.Gg.isna().sum()}")
draw(gb, "Gg", f"시군구별 K-ETS 산업 배출 ({YEAR})",
     f"ets_site_emissions_sigungu_{YEAR}.png")

# ---------- 광역 시도 ----------
metro = pd.read_csv("data/processed/ets_admin/ets_metro_emissions_ts.csv",
                    dtype={"CTPRVN_CD": str})
metro["CTPRVN_CD"] = metro["CTPRVN_CD"].str.zfill(2)
m = metro[metro.year == YEAR][["CTPRVN_CD", "Gg"]]
mb = gpd.read_file("data/raw/boundaries/metro_gir_2024.shp")
mb["geometry"] = mb.geometry.make_valid()
mb["CTPRVN_CD"] = mb["CTPRVN_CD"].astype(str).str.zfill(2)
gm = mb.merge(m, on="CTPRVN_CD", how="left")
print(f"[광역] matched {gm.Gg.notna().sum()}/{len(gm)}")
draw(gm, "Gg", f"시도별 K-ETS 산업 배출 ({YEAR})",
     f"ets_site_emissions_metro_{YEAR}.png", k=6)
