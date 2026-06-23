#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
gross 다운스케일 v0.2 — ETS 점원 앵커 하이브리드 (토지피복-only v0.1 정밀화).

동기: v0.1 토지피복 회귀는 공간CV R²<0(시군구 내부분포 약함). ETS 명세서가 대형 점원의
      실제 dongri 위치·배출을 알려주므로 이를 직접 앵커로 투입.

방법 (시군구별, parameter-light·mass-preserving·생산>영토(>100%) 처리):
  budget_gross_sig = [ETS 점원 기여] + [비-ETS 잔차(토지피복 분포)]
  ets_sig = Σ_d ETS_dongri[d];  scale = min(1, budget/ets_sig)   (ETS>budget이면 ≤1로 캡)
  ets_contrib[d] = ETS_dongri[d]·scale
  nonets_budget  = max(budget − ets_sig, 0)
  nonets[d]      = nonets_budget · LC_share[d]      (LC_share = v0.1 모델 raw 가중 share)
  gross[d]       = ets_contrib[d] + nonets[d]        ⇒ Σ_sig gross == budget (정확)
산출: data/processed/budget/dongri_gross_downscaled_ets.csv
실행: geo-ml3 (PYTHONIOENCODING=utf-8).  단위: tCO2.
"""
import os
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

OUT = "data/processed/budget"
YEAR = 2023
FEATS = ["VALUE_urban", "VALUE_port", "VALUE_rail", "VALUE_road",
         "VALUE_envfac", "VALUE_paddy", "VALUE_ranchfarm", "VALUE_other"]
AREA = "area_ha_total"

# ---------- LC 모델 (v0.1과 동일) → dongri raw 가중 ----------
lb = pd.read_csv(f"data/processed/second/Landuse_Basic-{YEAR}_wide.csv", dtype={"SIG_CD": str})
lb["SIG_CD"] = lb.SIG_CD.str.zfill(5)
b = pd.read_csv(f"{OUT}/budget_municipal_ts.csv", dtype={"SIG_CD": str})
b = b[b.yr == YEAR].groupby("SIG_CD", as_index=False).gross_terr_Gg.sum()
tr = lb.merge(b, on="SIG_CD").query(f"{AREA} > 0")
Xt = tr[FEATS].to_numpy() / tr[AREA].to_numpy()[:, None]
yt = (tr.gross_terr_Gg / tr[AREA]).to_numpy()
model = Ridge(alpha=0.1, positive=True).fit(Xt, yt)

dg = pd.read_csv(f"data/processed/second/Landuse_Dongri-{YEAR}_wide.csv",
                 dtype={"DR_CD": str, "SIG_CD": str}).query(f"{AREA} > 0").copy()
dg["SIG_CD"] = dg.SIG_CD.str.zfill(5)
Xd = dg[FEATS].to_numpy() / dg[AREA].to_numpy()[:, None]
dg["lc_raw"] = np.clip(model.predict(Xd), 0, None) * dg[AREA].to_numpy()

# ---------- ETS dongri 2023 ----------
ets = pd.read_csv("data/processed/ets_admin/ets_dongri_emissions_ts.csv", dtype={"DR_CD": str})
ets = ets[ets.year == YEAR].groupby("DR_CD", as_index=False).tCO2.sum().rename(columns={"tCO2": "ets"})
dg = dg.merge(ets, on="DR_CD", how="left")
dg["ets"] = dg.ets.fillna(0.0)

# ---------- 시군구별 하이브리드 분할 ----------
bg = (b.set_index("SIG_CD").gross_terr_Gg * 1000.0)          # Gg→tCO2
dg["budget_sig"] = dg.SIG_CD.map(bg).fillna(0.0)
ets_sig = dg.groupby("SIG_CD").ets.transform("sum")
scale = np.where(ets_sig > 0, np.minimum(1.0, dg.budget_sig / ets_sig.replace(0, np.nan)), 0.0)
scale = np.nan_to_num(scale)
dg["ets_contrib"] = dg.ets * scale
nonets_budget = np.clip(dg.budget_sig - ets_sig, 0, None)
lc_sig = dg.groupby("SIG_CD").lc_raw.transform("sum")
area_sig = dg.groupby("SIG_CD")[AREA].transform("sum")
lc_share = np.where(lc_sig > 0, dg.lc_raw / lc_sig, dg[AREA] / area_sig)  # LC 0이면 면적균등
dg["nonets"] = nonets_budget * lc_share
dg["gross_cal_tCO2"] = dg.ets_contrib + dg.nonets

res = dg[["DR_CD", "SIG_CD", "ets", "ets_contrib", "nonets", "gross_cal_tCO2"]]
res.to_csv(f"{OUT}/dongri_gross_downscaled_ets.csv", index=False, encoding="utf-8-sig")

# ---------- 검증 + v0.1 비교 ----------
roll = res.groupby("SIG_CD").gross_cal_tCO2.sum() / 1e3
cmp = roll.to_frame("agg_Gg").merge(b.set_index("SIG_CD"), left_index=True, right_index=True)
print(f"[mass-preserve] |Σdongri − budget| max = {(cmp['agg_Gg'] - cmp.gross_terr_Gg).abs().max():.4f} Gg")
ets_anchored = res.ets_contrib.sum() / res.gross_cal_tCO2.sum() * 100
print(f"[ETS 앵커 비중] 전국 gross의 {ets_anchored:.1f}%가 ETS 점원 위치로 직접 배치")
print(f"  ETS>budget 캡 적용 시군구: {(res.groupby('SIG_CD').apply(lambda x:(x.ets.sum()>x.gross_cal_tCO2.sum()*1.0001), include_groups=False)).sum()}")

v1 = pd.read_csv(f"{OUT}/dongri_gross_downscaled.csv", dtype={"DR_CD": str}).rename(columns={"gross_cal_tCO2": "v1"})
c = res.merge(v1[["DR_CD", "v1"]], on="DR_CD", how="inner")
print(f"[v0.1 vs v0.2] dongri gross 상관={c.gross_cal_tCO2.corr(c.v1):.4f}  "
      f"|Δ| median={ (c.gross_cal_tCO2-c.v1).abs().median():.0f} max={(c.gross_cal_tCO2-c.v1).abs().max():.0f} tCO2")
print("\ndongri gross top8 v0.2 (tCO2):")
top = res.nlargest(8, "gross_cal_tCO2").merge(dg[["DR_CD", "DR_KOR_NM"]], on="DR_CD")
print(top[["DR_CD", "DR_KOR_NM", "ets", "ets_contrib", "nonets", "gross_cal_tCO2"]].round(0).to_string(index=False))
print(f"\n[saved] {OUT}/dongri_gross_downscaled_ets.csv")
