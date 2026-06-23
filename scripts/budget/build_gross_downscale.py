#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
gross 배출 다운스케일 — 9분류 토지피복 → budget v0.1 gross(영토·직접) 학습 → dongri 예측.

설계(사용자 결정 2026-06-23):
  · 신규 재학습: 피처=9분류 토지피복(산림 제외=배출 비-driver), target=budget v0.1 gross_terr(Gg).
  · 학습 단위=229 시군구(Landuse_Basic). 예측 단위=18,810 dongri(Landuse_Dongri).
  · Ridge(alpha, positive) per-area. 공간 일반화는 CTPRVN-grouped CV로 정직 보고(C1 교훈).
  · **mass-preserving 캘리브레이션**: dongri 예측을 시군구 budget gross로 정규화 →
    시군구 총량 정확 보존(=budget), 모델은 시군구 *내부* 상대분포만 결정(dasymetric downscaling).
산출: data/processed/budget/dongri_gross_downscaled.csv (DR_CD,SIG_CD,gross_cal_tCO2)
      + validation/gross_downscale_report.txt
실행: geo-ml3 (source scripts/maps/_env_render.sh ; "$RENDERPY" ...)  단위: 학습 Gg, dongri 산출 tCO2.
"""
import os
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.metrics import r2_score

OUT = "data/processed/budget"
VALD = f"{OUT}/../../../results/_tmp"  # report는 스냅샷 시 이동
os.makedirs(OUT, exist_ok=True)
YEAR = 2023
# 배출 driver 피처(산림 제외 — 흡수원)
FEATS = ["VALUE_urban", "VALUE_port", "VALUE_rail", "VALUE_road",
         "VALUE_envfac", "VALUE_paddy", "VALUE_ranchfarm", "VALUE_other"]
ALPHA = 0.1
AREA = "area_ha_total"
rng = np.random.RandomState(42)

# ---------- 학습 데이터 (229 시군구) ----------
lb = pd.read_csv(f"data/processed/second/Landuse_Basic-{YEAR}_wide.csv", dtype={"SIG_CD": str})
lb["SIG_CD"] = lb.SIG_CD.str.zfill(5)
b = pd.read_csv(f"{OUT}/budget_municipal_ts.csv", dtype={"SIG_CD": str})
b = b[b.yr == YEAR].groupby("SIG_CD", as_index=False).gross_terr_Gg.sum()
tr = lb.merge(b, on="SIG_CD", how="inner")
tr = tr[tr[AREA] > 0].copy()
tr["CTP"] = tr.SIG_CD.str[:2]

Xden = tr[FEATS].to_numpy() / tr[AREA].to_numpy()[:, None]   # per-ha 피처
yden = (tr.gross_terr_Gg / tr[AREA]).to_numpy()              # per-ha target


def fit(X, y, a=ALPHA):
    m = Ridge(alpha=a, positive=True)
    m.fit(X, y)
    return m


# ---------- 공간 grouped CV (CTPRVN K-fold) ----------
ctps = tr.CTP.unique()
order = rng.permutation(len(ctps))
folds = np.array_split(order, 5)
r2s = []
for fi, te in enumerate(folds):
    te_ctp = set(ctps[te])
    tem = tr.CTP.isin(te_ctp).to_numpy()
    if tem.sum() == 0 or (~tem).sum() == 0:
        continue
    m = fit(Xden[~tem], yden[~tem])
    # 시군구 총량 스케일에서 평가: pred density × area
    pred_tot = m.predict(Xden[tem]) * tr[AREA].to_numpy()[tem]
    true_tot = tr.gross_terr_Gg.to_numpy()[tem]
    r2s.append(r2_score(true_tot, pred_tot))
cv_mean, cv_sd = float(np.mean(r2s)), float(np.std(r2s))

# ---------- 전체 재적합 ----------
model = fit(Xden, yden)
coef = pd.Series(model.coef_, index=FEATS).sort_values(ascending=False)
in_pred = model.predict(Xden) * tr[AREA].to_numpy()
in_r2 = r2_score(tr.gross_terr_Gg, in_pred)

# ---------- dongri 예측 + mass-preserving 캘리브레이션 ----------
dg = pd.read_csv(f"data/processed/second/Landuse_Dongri-{YEAR}_wide.csv",
                 dtype={"DR_CD": str, "SIG_CD": str})
dg["SIG_CD"] = dg.SIG_CD.str.zfill(5)
dg = dg[dg[AREA] > 0].copy()
Xd = dg[FEATS].to_numpy() / dg[AREA].to_numpy()[:, None]
dg["gross_raw"] = np.clip(model.predict(Xd), 0, None) * dg[AREA].to_numpy()  # tCO2-비례 raw(상대가중)
# 시군구별 budget gross(tCO2)로 정규화
bg = b.set_index("SIG_CD").gross_terr_Gg * 1000.0   # Gg→tCO2
sig_raw = dg.groupby("SIG_CD").gross_raw.transform("sum")
share = np.where(sig_raw > 0, dg.gross_raw / sig_raw, 0.0)
dg["gross_cal_tCO2"] = dg.SIG_CD.map(bg).to_numpy() * share

# 산림만 있는(driver 0) 시군구: raw=0 → 면적 균등 fallback
zero_sig = dg.groupby("SIG_CD").gross_raw.transform("sum") == 0
if zero_sig.any():
    af = dg.groupby("SIG_CD")[AREA].transform("sum")
    dg.loc[zero_sig, "gross_cal_tCO2"] = (dg.SIG_CD.map(bg).to_numpy()[zero_sig.to_numpy()]
                                          * (dg[AREA] / af).to_numpy()[zero_sig.to_numpy()])

res = dg[["DR_CD", "SIG_CD", "gross_cal_tCO2"]]
res.to_csv(f"{OUT}/dongri_gross_downscaled.csv", index=False, encoding="utf-8-sig")

# ---------- 검증: 시군구 롤업 == budget gross ----------
roll = res.groupby("SIG_CD").gross_cal_tCO2.sum() / 1000.0  # →Gg
cmp = roll.to_frame("agg_Gg").merge(b.set_index("SIG_CD"), left_index=True, right_index=True)
cmp["diff"] = (cmp.agg_Gg - cmp.gross_terr_Gg).abs()

rep = []
rep.append(f"gross 다운스케일 ({YEAR}) — 학습 {len(tr)} 시군구, 예측 {len(dg)} dongri")
rep.append(f"features(산림제외 8종): {FEATS}")
rep.append(f"[CV] CTPRVN-grouped 5-fold 시군구총량 R²: mean={cv_mean:.3f} sd={cv_sd:.3f}  (folds={[round(x,2) for x in r2s]})")
rep.append(f"[in-sample] 시군구총량 R²={in_r2:.3f}  (전체 재적합)")
rep.append(f"[mass-preserve] |Σdongri − budget gross| max={cmp['diff'].max():.4f} Gg (시군구 총량 보존)")
rep.append(f"[coef per-ha, positive Ridge a={ALPHA}]\n{coef.round(3).to_string()}")
rep.append(f"\ndongri gross top5 (tCO2):\n" +
           res.nlargest(5, "gross_cal_tCO2").merge(dg[['DR_CD','DR_KOR_NM']],on='DR_CD').to_string(index=False))
report = "\n".join(rep)
print(report)
os.makedirs(f"{OUT}/_validation", exist_ok=True)
open(f"{OUT}/_validation/gross_downscale_report.txt", "w", encoding="utf-8").write(report)
print(f"\n[saved] {OUT}/dongri_gross_downscaled.csv  + _validation/gross_downscale_report.txt")
