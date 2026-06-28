#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
2023 읍면동·시군구 클러스터(유형) 지도 — 배출/수지 지도와 동일 양식, 질적 팔레트.

- 팔레트: Tableau-10 계열 9색(distinct·일관·세련, 수지/배출 지도와 다른 colormap).
- 양식: 제목없음·N방위·스케일바·EPSG:5179·make_valid, 배출/수지 지도와 동일.
- 지도: 순수 코로플레스(legend 없음·inset 막대 없음).
- 막대그래프: 별도 standalone 파일로 분리(유형별 비율%).
- excel: 막대 수치값 export(사용자가 직접 그래프 디자인).
지도 3종 (legend·inset 없음):
  map_cluster_emd_2023.png              (읍면동 9유형)
  map_cluster_sigungu_dominant_2023.png (시군구 = 면적우세 읍면동유형, 9색 공유)
  map_cluster_sigungu_separate_2023.png (시군구 = 구성비 별도군집)
막대그래프 3종 (standalone):
  bar_cluster_emd_2023.png
  bar_cluster_sigungu_dominant_2023.png
  bar_cluster_sigungu_separate_2023.png
수치 excel:
  output/figures/cluster_type_proportions_2023.xlsx (sheet 3종)
+ 비교 리포트: data/processed/budget/_validation/clustering_k9_map_comparison.md
실행: "<pythoncore-3.14>/python.exe" scripts/budget/build_map_clustering_2023.py
"""
import os, sys
import numpy as np, pandas as pd, geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.colors import ListedColormap, BoundaryNorm, LinearSegmentedColormap, to_hex
from shapely.validation import make_valid
sys.stdout.reconfigure(encoding="utf-8")
os.chdir("E:/CarbonBalance")
plt.rcParams["font.family"] = "Malgun Gothic"; plt.rcParams["axes.unicode_minus"] = False
OUTM = "output/maps"; OUTF = "output/figures"; VALD = "data/processed/budget/_validation"
os.makedirs(OUTM, exist_ok=True); os.makedirs(OUTF, exist_ok=True); os.makedirs(VALD, exist_ok=True)
XLSX = "output/figures/clustering_2023_k9.xlsx"

# 9유형 팔레트 — CARTO Geyser (발산형 청록→크림→적색, 7색 anchor → 9색 보간).
# 유형번호 = emission_ha 오름차순(1=저배출 자연 → 9=고배출 도심/산업)이므로
# 저배출 자연·산림·농경 유형 = 청록/녹색, 고배출 도심·산업 유형 = 주황/적색으로 의미 매칭.
GEYSER = ["#008080", "#70a494", "#b4c8a8", "#f6edbd", "#edbb8a", "#de8a5a", "#ca562c"]
_geyser_cm = LinearSegmentedColormap.from_list("geyser", GEYSER)
PALETTE = [to_hex(_geyser_cm(i / 8)) for i in range(9)]
CMAP = {i + 1: PALETTE[i] for i in range(9)}

emd = pd.read_excel(XLSX, sheet_name="emd_clusters", dtype={"EMD_CD": str, "SIG_CD": str})
emd["EMD_CD"] = emd.EMD_CD.str.zfill(8); emd["SIG_CD"] = emd.SIG_CD.str.zfill(5)
sig = pd.read_excel(XLSX, sheet_name="sigungu_class", dtype={"SIG_CD": str})
sig["SIG_CD"] = sig.SIG_CD.str.zfill(5)
prof = pd.read_excel(XLSX, sheet_name="emd9_profile")


def load(path, key):
    g = gpd.read_file(path); g[key] = g[key].astype(str)
    if key == "SIG_CD": g[key] = g[key].str.zfill(5)
    elif key == "EMD_CD": g[key] = g[key].str.split(".").str[0].str[:8]
    g["geometry"] = g.geometry.apply(lambda x: make_valid(x) if not x.is_valid else x)
    return g.to_crs("EPSG:5179")


def render(name, gdf, key, df, cluster_col, lw):
    """범주형 클러스터 지도 — 순수 코로플레스(legend 없음·inset 없음)."""
    g = gdf.merge(df[[key, cluster_col]].rename(columns={key: "k"}), left_on=key, right_on="k", how="left")
    g["color"] = g[cluster_col].map(CMAP)
    fig, ax = plt.subplots(figsize=(7.2, 8.8))
    g[g.color.notna()].plot(ax=ax, color=g.loc[g.color.notna(), "color"], linewidth=lw, edgecolor="0.35")
    miss = g[g.color.isna()]
    if len(miss): miss.plot(ax=ax, color="white", linewidth=lw, edgecolor="0.6", hatch="///")
    ax.axis("off")
    xr, yr = ax.get_xlim(), ax.get_ylim()
    # N 방위표
    ax.annotate("N", xy=(xr[1] - 55000, yr[1] - 60000), xytext=(xr[1] - 55000, yr[1] - 130000),
                ha="center", fontsize=11, fontweight="bold", arrowprops=dict(arrowstyle="-|>", color="k", lw=1.6))
    # 스케일바
    x0 = xr[0] + 40000; y0 = yr[0] + 55000
    ax.plot([x0, x0 + 100000], [y0, y0], "k-", lw=2.2); ax.text(x0 + 50000, y0 + 14000, "100 km", ha="center", fontsize=7)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.04)
    out = f"{OUTM}/{name}.png"
    fig.savefig(out, dpi=220, bbox_inches="tight"); plt.close(fig)
    nmiss = int(g.color.isna().sum())
    print(f"  [saved] {out}  (n={g['k'].notna().sum()}, missing={nmiss})")
    return g


def render_bar(name, bar_share, types):
    """유형별 비율 막대그래프 — standalone 파일."""
    fig, ax = plt.subplots(figsize=(5, 3))
    vals = [bar_share.get(t, 0.0) for t in types]
    ax.bar(range(len(types)), vals, color=[CMAP[t] for t in types], edgecolor="0.3", linewidth=0.6)
    ax.set_xticks(range(len(types))); ax.set_xticklabels([str(t) for t in types])
    ax.set_xlabel("유형(Cluster)"); ax.set_ylabel("비율(%)")
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    fig.tight_layout()
    out = f"{OUTF}/{name}.png"
    fig.savefig(out, dpi=220, bbox_inches="tight"); plt.close(fig)
    print(f"  [saved] {out}")


# ---- 막대 비율 데이터 (단위 개수 비율 — 세 지도 일관) ----
emd_share = dict(zip(prof.cluster, prof.emd_share_pct))                           # 읍면동: 읍면동수%
emd_area_share = dict(zip(prof.cluster, prof.area_share_pct))                     # 읍면동: 면적%
dom_share = (sig.dominant_area.value_counts(normalize=True) * 100).to_dict()      # 시군구 dominant: 시군구수%
sep_share = (sig.sig_cluster.value_counts(normalize=True) * 100).to_dict()        # 시군구 separate: 시군구수%
emd_count = emd.cluster.value_counts().to_dict()                                  # 읍면동: 유형별 개수
dom_count = sig.dominant_area.value_counts().to_dict()                            # 시군구 dominant: 개수
sep_count = sig.sig_cluster.value_counts().to_dict()                             # 시군구 separate: 개수
sep_types = sorted(sig.sig_cluster.dropna().unique().astype(int))

emd_g = load("data/boundary2024/emd.shp", "EMD_CD")
sig_g = load("data/raw/boundaries/municipal_gir_2024.shp", "SIG_CD")

print("[render] 클러스터 지도 3종 (legend·inset 없음)")
render("map_cluster_emd_2023", emd_g, "EMD_CD", emd, "cluster", 0.12)
render("map_cluster_sigungu_dominant_2023", sig_g, "SIG_CD", sig, "dominant_area", 0.35)
render("map_cluster_sigungu_separate_2023", sig_g, "SIG_CD", sig, "sig_cluster", 0.35)

print("[render] 막대그래프 3종 (standalone)")
render_bar("bar_cluster_emd_2023", emd_share, list(range(1, 10)))
render_bar("bar_cluster_sigungu_dominant_2023", dom_share, list(range(1, 10)))
render_bar("bar_cluster_sigungu_separate_2023", sep_share, sep_types)

# ---- 막대 수치값 → excel (sheet 3종) ----
emd_df = pd.DataFrame({
    "type": list(range(1, 10)),
    "n_emd": [int(emd_count.get(t, 0)) for t in range(1, 10)],
    "proportion_pct": [float(emd_share.get(t, 0.0)) for t in range(1, 10)],
    "area_share_pct": [float(emd_area_share.get(t, 0.0)) for t in range(1, 10)],
    "hex_color": [CMAP[t] for t in range(1, 10)],
})
dom_df = pd.DataFrame({
    "type": list(range(1, 10)),
    "n_sigungu": [int(dom_count.get(t, 0)) for t in range(1, 10)],
    "proportion_pct": [float(dom_share.get(t, 0.0)) for t in range(1, 10)],
    "hex_color": [CMAP[t] for t in range(1, 10)],
})
sep_df = pd.DataFrame({
    "type": sep_types,
    "n_sigungu": [int(sep_count.get(t, 0)) for t in sep_types],
    "proportion_pct": [float(sep_share.get(t, 0.0)) for t in sep_types],
    "hex_color": [CMAP[t] for t in sep_types],
})
xlsx_out = f"{OUTF}/cluster_type_proportions_2023.xlsx"
with pd.ExcelWriter(xlsx_out, engine="openpyxl") as xw:
    emd_df.to_excel(xw, sheet_name="emd", index=False)
    dom_df.to_excel(xw, sheet_name="sigungu_dominant", index=False)
    sep_df.to_excel(xw, sheet_name="sigungu_separate", index=False)
print(f"[saved] {xlsx_out}  (sheets: emd, sigungu_dominant, sigungu_separate)")

# ================= 비교 리포트 (dominant vs separate) =================
def stats(series, types):
    vc = series.value_counts().reindex(types, fill_value=0)
    p = vc / vc.sum()
    ent = -(p[p > 0] * np.log(p[p > 0])).sum()
    return vc, ent, int((vc > 0).sum()), int(((vc > 0) & (vc < 3)).sum()), vc.max()

dom_vc, dom_ent, dom_used, dom_tiny, dom_max = stats(sig.dominant_area, range(1, 10))
sep_vc, sep_ent, sep_used, sep_tiny, sep_max = stats(sig.sig_cluster, sep_types)
agree = float((sig.dominant_area.astype("Int64") == sig.sig_cluster.astype("Int64")).mean()) * 100

md = [
    "# 시군구 클러스터 지도 — dominant vs separate 비교 (2023, k=9)\n",
    "> 읍면동 9유형 재군집(KMeans k=9, C5 입력변수 18개, silhouette 0.237) 기반.",
    "> 시군구 표현 두 방식의 공간분포 적절성 비교 → 함께 검토 후 최종 확정.\n",
    "## 1. 방식 정의",
    "- **(A) dominant**: 각 시군구를 내부 면적우세 읍면동 유형으로 색칠. 읍면동·시군구가 같은 9유형 색을 공유(legend 일관, 1회 labeling).",
    f"- **(B) separate**: 시군구를 읍면동-유형 면적구성비(9차원)로 별도 KMeans. 최적 k=9 (silhouette 0.532). 색 의미가 읍면동과 다름.\n",
    "## 2. 유형 분포 (229 시군구)",
    "| 지표 | (A) dominant | (B) separate |",
    "|---|---|---|",
    f"| 실제 사용 유형 수 | {dom_used} / 9 | {sep_used} / 9 |",
    f"| 최대 유형 크기(시군구) | {int(dom_max)} | {int(sep_max)} |",
    f"| 군소 유형(1~2개) 수 | {dom_tiny} | {sep_tiny} |",
    f"| 분포 엔트로피(↑균형) | {dom_ent:.3f} | {sep_ent:.3f} |",
    "",
    "### 유형별 시군구 수",
    "| 유형 | (A) dominant | (B) separate |",
    "|---|---|---|",
]
for t in range(1, 10):
    md.append(f"| {t} | {int(dom_vc.get(t, 0))} | {int(sep_vc.get(t, 0))} |")
md += [
    "",
    "## 3. 판단 포인트",
    f"- 두 방식 라벨 일치율(동일 번호): {agree:.1f}% (번호 의미가 달라 참고용).",
    f"- **(A) dominant**: {dom_used}개 유형만 발현 — 면적우세라 산림형(2)·도시형이 다수 시군구를 흡수, 군소 점원유형(4·6·9)은 시군구 우세로는 거의 안 나타남. 읍면동 지도와 색·legend 완전 일관.",
    f"- **(B) separate**: 9유형 모두 사용하나 군소 유형 {sep_tiny}개(1~2개 시군구) 발생 → 지도가 파편적일 수 있음. 시군구 자체 구성특성은 더 잘 반영.",
    "- 최종 선택 기준: 공간적으로 매끄럽고 해석 가능한 유형 수 vs 읍면동과의 색 일관성. 지도 3종을 함께 보고 확정.",
]
rep = f"{VALD}/clustering_k9_map_comparison.md"
open(rep, "w", encoding="utf-8").write("\n".join(md))
print(f"\n[saved] {rep}")
print(f"  dominant: 사용유형 {dom_used} (군소 {dom_tiny}), entropy {dom_ent:.3f}")
print(f"  separate: 사용유형 {sep_used} (군소 {sep_tiny}), entropy {sep_ent:.3f}")
