#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
dongri 탄소수지 v0.2 — gross = ETS 점원 앵커 하이브리드(build_gross_downscale_ets.py) 통합.

net(tCO2) = gross_cal(v0.2 ETS-anchor, 시군구 budget mass-preserving) + removal(sum_grid_c 배분, 음수).
  · 흡수 2variant(M1 시군구보존 / M2 전국균일) 각각 net.
입력: dongri_gross_downscaled_ets.csv (v0.2), dongri_removal_forest.csv, dongri_2024.shp
      + dongri_gross_downscaled.csv (v0.1, 비교용), budget_municipal_ts.csv (검증 기준)
산출: data/processed/budget/dongri_carbon_budget.csv (v0.2로 갱신: +ets/ets_contrib/nonets 추적컬럼)
      output/maps/dongri_{gross,removal,net}_2023.png (v0.2)
      data/processed/budget/_validation/dongri_budget_v0.2_report.txt
실행: geo-ml3 (source scripts/maps/_env_render.sh ; "$RENDERPY" ...).  단위 tCO2(지도 라벨 Gg).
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

mpl.rcParams["font.family"] = "Malgun Gothic"
mpl.rcParams["axes.unicode_minus"] = False
OUT = "data/processed/budget"
OUTDIR = "output/maps"
VALD = f"{OUT}/_validation"
os.makedirs(OUTDIR, exist_ok=True)
os.makedirs(VALD, exist_ok=True)
YEAR = 2023
SIGD = {"DR_CD": str, "SIG_CD": str}

# ---------- 조립 (v0.2 ETS-anchor gross) ----------
g = pd.read_csv(f"{OUT}/dongri_gross_downscaled_ets.csv", dtype=SIGD, encoding="utf-8-sig")
r = pd.read_csv(f"{OUT}/dongri_removal_forest.csv", dtype=SIGD, encoding="utf-8-sig")
d = g.merge(r[["DR_CD", "removal_m1_tCO2", "removal_m2_tCO2"]], on="DR_CD", how="left").fillna(
    {"removal_m1_tCO2": 0, "removal_m2_tCO2": 0})
d["net_m1_tCO2"] = d.gross_cal_tCO2 + d.removal_m1_tCO2
d["net_m2_tCO2"] = d.gross_cal_tCO2 + d.removal_m2_tCO2
d.to_csv(f"{OUT}/dongri_carbon_budget.csv", index=False, encoding="utf-8-sig")

lines = []
def log(s=""):
    print(s); lines.append(s)

log(f"=== dongri 탄소수지 v0.2 (ETS 점원 앵커 gross) — {YEAR} ===")
log(f"[budget] {len(d)} 동리")
log(f"  전국합(Gg): gross={d.gross_cal_tCO2.sum()/1e3:,.0f}  removal_m1={d.removal_m1_tCO2.sum()/1e3:,.0f}"
    f"  net_m1={d.net_m1_tCO2.sum()/1e3:,.0f}  net_m2={d.net_m2_tCO2.sum()/1e3:,.0f}")
log(f"  순흡수 동리(net<0): m1={(d.net_m1_tCO2<0).sum()}  m2={(d.net_m2_tCO2<0).sum()}")
log(f"  ETS 점원 기여 전국합(Gg): ets_contrib={d.ets_contrib.sum()/1e3:,.0f}"
    f"  nonets={d.nonets.sum()/1e3:,.0f}  (gross 중 ETS 비중 {100*d.ets_contrib.sum()/d.gross_cal_tCO2.sum():.1f}%)")

# ---------- 집계 검증 (dongri→시군구 == budget gross) ----------
b = pd.read_csv(f"{OUT}/budget_municipal_ts.csv", dtype={"SIG_CD": str})
b = b[b.yr == YEAR].groupby("SIG_CD", as_index=False).gross_terr_Gg.sum()
agg = d.groupby("SIG_CD").agg(gross=("gross_cal_tCO2", "sum"),
                             ets=("ets", "sum"), etsc=("ets_contrib", "sum")).reset_index()
agg["gross_Gg"] = agg.gross / 1e3
chk = agg.merge(b, on="SIG_CD", how="left")
log(f"[검증] |Σdongri gross − budget gross| max = {(chk.gross_Gg - chk.gross_terr_Gg).abs().max():.6f} Gg "
    f"(mass-preserving)")
# ETS>budget 으로 캡(scale<1) 걸린 시군구
chk["ets_Gg"] = chk.ets / 1e3
capped = chk[chk.ets_Gg > chk.gross_terr_Gg + 1e-6]
log(f"[ETS 캡] ETS_sig > budget_sig 인 시군구 {len(capped)}개 (scale<1, 초과분 절단→비-ETS 0)")
if len(capped):
    for _, row in capped.sort_values("ets_Gg", ascending=False).head(8).iterrows():
        log(f"    SIG {row.SIG_CD}: ETS {row.ets_Gg:,.0f} > budget {row.gross_terr_Gg:,.0f} Gg")

# ---------- v0.1 대비 재분배 ----------
v1 = pd.read_csv("results/dongri_budget_v0.1_20260623_downscale-final/dongri_carbon_budget.csv",
                 dtype=SIGD, encoding="utf-8-sig")[["DR_CD", "gross_cal_tCO2", "net_m1_tCO2"]]
v1.columns = ["DR_CD", "gross_v1", "net1_v1"]
cmp = d.merge(v1, on="DR_CD", how="inner")
dg = (cmp.gross_cal_tCO2 - cmp.gross_v1) / 1e3
log(f"[v0.1→v0.2] dongri gross 상관 r={cmp.gross_cal_tCO2.corr(cmp.gross_v1):.3f}  "
    f"|Δgross| 동리 max={dg.abs().max():,.0f} Gg  mean={dg.abs().mean():.3f} Gg  "
    f"이동≥1Gg 동리={int((dg.abs()>=1).sum())}")
log("[v0.2 top10 동리 gross]")
top = d.merge(gpd.read_file("data/boundary2024/dongri_2024.shp")[["DR_CD", "DR_KOR_NM"]].astype({"DR_CD": str}),
              on="DR_CD", how="left").sort_values("gross_cal_tCO2", ascending=False).head(10)
for _, row in top.iterrows():
    log(f"    {row.DR_CD} {str(row.DR_KOR_NM):8s} SIG {row.SIG_CD}  gross={row.gross_cal_tCO2/1e3:,.0f} Gg"
        f"  (ETS {row.ets_contrib/1e3:,.0f})")
with open(f"{VALD}/dongri_budget_v0.2_report.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
log(f"[report] {VALD}/dongri_budget_v0.2_report.txt")

# ---------- dongri 지도 (v0.2) ----------
geo = gpd.read_file("data/boundary2024/dongri_2024.shp")
geo["geometry"] = geo.geometry.make_valid()
geo["DR_CD"] = geo.DR_CD.astype(str)
gd = geo.merge(d, on="DR_CD", how="left")
log(f"[map join] {gd.net_m1_tCO2.notna().sum()}/{len(geo)} dongri matched")

CAP = ("gross: ETS 점원 앵커 하이브리드(v0.2) — 시군구 budget v0.1 mass-preserving, 점원=ETS 위치·잔차=토지피복분포 ｜ "
       "흡수: 연구실 sum_grid_c 산림면적 배분(M1) ｜ 단위 Gg CO₂eq ｜ {y}\n"
       "[주의] ETS 외 잔차 분포는 토지피복 가중(공간CV R²<0, §한계). 회색=데이터없음. 경계 GIR/dongri_2024 EPSG:5179")


def _finish(fig, ax, title, fname, sm, label, ticks=None):
    ax.set_title(title, fontsize=15, fontweight="bold", pad=12); ax.axis("off")
    sm.set_array([])
    cb = fig.colorbar(sm, ax=ax, fraction=0.035, pad=0.02, ticks=ticks)
    cb.set_label(label, fontsize=10); cb.ax.tick_params(labelsize=8)
    fig.text(0.5, 0.045, CAP.format(y=YEAR), ha="center", va="top", fontsize=7.5, color="#333")
    plt.subplots_adjust(bottom=0.10, top=0.95)
    fig.savefig(f"{OUTDIR}/{fname}", dpi=300, bbox_inches="tight"); plt.close(fig)
    log(f"[saved] {fname}")


def draw_div(col, title, fname, label):
    have = gd[gd[col].notna()]; none = gd[gd[col].isna()]
    v = have[col] / 1e3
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


draw_div("net_m1_tCO2", f"동리별 순배출량 (ETS 앵커 v0.2, {YEAR})", f"dongri_net_{YEAR}.png",
         "순배출량 (Gg CO₂eq)  <-흡수 | 배출->")
draw_seq("gross_cal_tCO2", f"동리별 총배출량 (ETS 앵커 v0.2, {YEAR})", f"dongri_gross_{YEAR}.png",
         "YlOrRd", "총배출량 (Gg CO₂eq)")
draw_seq("removal_m1_tCO2", f"동리별 산림흡수량 ({YEAR})", f"dongri_removal_{YEAR}.png",
         "Greens", "산림흡수량 |값| (Gg CO₂eq)", absval=True)
log("done")
