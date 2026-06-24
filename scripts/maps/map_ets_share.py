#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Track B step 4 — ETS site 산업집중도 지도 (ETS ÷ 지역 정본 총배출, %).
입력: data/processed/ets_admin/ets_share_{sig,metro}_2023.csv + GIR 경계
산출: output/maps/ets_share_of_total_{sigungu,metro}_2023.png  (300 dpi)
규칙: 비율(0~100%+) sequential(Purples). >100%(생산기반>영토기반)=별색+해치, 캡션 명시.
실행: geo-ml3 env (geo-cbh matplotlib Agg 렌더 크래시) — source scripts/maps/_env_render.sh
"""
import os
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.colors import BoundaryNorm
from matplotlib.cm import ScalarMappable
from matplotlib.patches import Patch

mpl.rcParams["font.family"] = "Malgun Gothic"
mpl.rcParams["axes.unicode_minus"] = False

YEAR = 2023
OUTDIR = "output/maps"
os.makedirs(OUTDIR, exist_ok=True)
BINS = [0, 5, 15, 30, 50, 75, 100]   # % 구간, >100 별도
OVER = "#4d004b"   # >100% 진보라
NODATA = "#d9d9d9"
NOTE = ("분자: K-ETS site 배출 v0.7 ｜ 분모: 지역 정본 총배출(municipal/metro xlsx) ｜ 단위 동일 Gg CO₂eq ｜ "
        f"{YEAR}년\n[주의] ETS=생산기반·사업장위치 배분, 지역인벤토리=영토기반 → 발전·중공업 허브 >100% 가능"
        "(보정 안 함). 회색=ETS 사업장 없음. 경계: GIR 2024, EPSG:5179")


def draw(gdf, title, fname):
    have = gdf[gdf.share_pct.notna()]
    none = gdf[gdf.share_pct.isna()]
    over = have[have.share_pct > 100]
    le = have[have.share_pct <= 100]
    cmap = plt.get_cmap("Purples", len(BINS) - 1)
    norm = BoundaryNorm(BINS, cmap.N)

    fig, ax = plt.subplots(figsize=(9, 11))
    if len(none):
        none.plot(ax=ax, color=NODATA, edgecolor="white", linewidth=0.2)
    if len(le):
        le.plot(ax=ax, column="share_pct", cmap=cmap, norm=norm,
                edgecolor="white", linewidth=0.2)
    if len(over):
        over.plot(ax=ax, color=OVER, edgecolor="white", linewidth=0.2,
                  hatch="///")
    ax.set_title(title, fontsize=15, fontweight="bold", pad=12)
    ax.axis("off")

    sm = ScalarMappable(cmap=cmap, norm=norm); sm.set_array([])
    cbar = fig.colorbar(sm, ax=ax, fraction=0.035, pad=0.02,
                        ticks=BINS, format="%d")
    cbar.set_label("지역 총배출 대비 ETS 산업배출 비중 (%)", fontsize=10)
    cbar.ax.tick_params(labelsize=8)
    handles = [Patch(facecolor=OVER, hatch="///", label=">100% (생산>영토)"),
               Patch(facecolor=NODATA, label="ETS 사업장 없음")]
    ax.legend(handles=handles, loc="lower left", fontsize=8, frameon=True)

    fig.text(0.5, 0.045, NOTE, ha="center", va="top", fontsize=7.5, color="#333")
    plt.subplots_adjust(bottom=0.11, top=0.95)
    fig.savefig(f"{OUTDIR}/{fname}", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"[saved] {OUTDIR}/{fname}  (<=100:{len(le)}  >100:{len(over)}  nodata:{len(none)})")


# 기초
sig = pd.read_csv(f"data/processed/ets_admin/ets_share_sig_{YEAR}.csv", dtype={"SIG_CD": str})
sig["SIG_CD"] = sig["SIG_CD"].str.zfill(5)
b = gpd.read_file("data/raw/boundaries/municipal_gir_2024.shp")
b["geometry"] = b.geometry.make_valid()
b["SIG_CD"] = b["SIG_CD"].astype(str).str.zfill(5)
gb = b.merge(sig[["SIG_CD", "share_pct"]], on="SIG_CD", how="left")
draw(gb, f"시군구별 ETS 산업배출 집중도 ({YEAR})", f"ets_share_of_total_sigungu_{YEAR}.png")

# 광역
mt = pd.read_csv(f"data/processed/ets_admin/ets_share_metro_{YEAR}.csv", dtype={"CTPRVN_CD": str})
mt["CTPRVN_CD"] = mt["CTPRVN_CD"].str.zfill(2)
mb = gpd.read_file("data/raw/boundaries/metro_gir_2024.shp")
mb["geometry"] = mb.geometry.make_valid()
mb["CTPRVN_CD"] = mb["CTPRVN_CD"].astype(str).str.zfill(2)
gm = mb.merge(mt[["CTPRVN_CD", "share_pct"]], on="CTPRVN_CD", how="left")
draw(gm, f"시도별 ETS 산업배출 집중도 ({YEAR})", f"ets_share_of_total_metro_{YEAR}.png")
