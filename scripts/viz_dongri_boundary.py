# -*- coding: utf-8 -*-
"""dongri_2024 경계 빠른 시각화 (동/리 유형별 + 시도별).
CRS EPSG:5179 (UTM-K) 원본 그대로. 18,816 features = 동 + 리.
"""
from pathlib import Path
import geopandas as gpd
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

mpl.rcParams["font.family"] = "Malgun Gothic"
mpl.rcParams["axes.unicode_minus"] = False

SHP = Path(r"E:\CarbonBalance\data\boundary2024\dongri_2024.shp")
OUT = Path(r"E:\CarbonBalance\output\figures\dongri_boundary_overview.png")
OUT.parent.mkdir(parents=True, exist_ok=True)

gdf = gpd.read_file(SHP)
print("CRS       :", gdf.crs)
print("features  :", len(gdf))
print("columns   :", list(gdf.columns))
print("TYPE counts:\n", gdf["TYPE"].value_counts())

fig, axes = plt.subplots(1, 2, figsize=(18, 11))

# Panel 1 — 동/리 유형별 (다운스케일 정본의 도시(동)/농촌(리) 분할 구조)
type_colors = {"동": "#d95f02", "리": "#1b9e77"}
counts = gdf["TYPE"].value_counts()
for t, sub in gdf.groupby("TYPE"):
    sub.plot(ax=axes[0], color=type_colors.get(t, "#999999"), linewidth=0)
handles = [Patch(facecolor=type_colors.get(t, "#999999"),
                 label=f"{t} ({counts.get(t, 0):,})") for t in ["동", "리"]]
axes[0].set_title(f"유형별 (동/리) · 총 {len(gdf):,} features", fontsize=14)
axes[0].legend(handles=handles, loc="upper right", title="TYPE", framealpha=0.9)
axes[0].set_axis_off()

# Panel 2 — 시도별 (GIR 17 광역)
gdf.plot(ax=axes[1], column="CTP_KOR_NM", cmap="tab20", categorical=True,
         linewidth=0, legend=True,
         legend_kwds={"loc": "upper right", "fontsize": 7, "title": "시도",
                      "framealpha": 0.9})
axes[1].set_title("시도별 (GIR 17 광역)", fontsize=14)
axes[1].set_axis_off()

fig.suptitle("dongri_2024 경계 (파생 정본) · CRS EPSG:5179 (UTM-K) · GIR 2024 정합",
             fontsize=15, y=0.99)
fig.tight_layout(rect=[0, 0, 1, 0.97])
fig.savefig(OUT, dpi=200, bbox_inches="tight")
print("SAVED:", OUT)
