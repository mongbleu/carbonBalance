#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
LCE v3.0 (=v0.3) 2019–2023 예측 정확도 — 단위면적당 배출·흡수·수지 R²/RMSE/MAE + total 정리표.

예측값(prediction):
  · 배출(emission) = LCE v3.0 pred_gross_tCO2  (lce_pred_sigungu_{y}.csv, 연도별)
  · 흡수(removal)  = dongri_carbon_budget removal_m1_tCO2 → 시군구 합 (sum_grid_c 산림배분, 음수, ⚠연도불변 lab추정)
  · 수지(net)      = 배출예측 + 흡수예측  (mass-preserving gross가 아닌 순수 LCE 예측 net)
정답값(GIR truth, budget_municipal_ts.csv, ×1000 → tCO2):
  · gross_terr_Gg / removal_forest_Gg(음수) / net_terr_Gg  (229 시군구 × 연도)
지표: 단위(행정)면적당(tCO2/ha) 값으로 R²·RMSE·MAE, 시군구(229)·시도(17) 레벨.
부호: 배출 +, 흡수 −(methodology §2.1), 수지=배출+흡수.
산출: data/processed/budget/_validation/lce_v3_accuracy_2019_2023.xlsx
  시트 metrics_perarea / totals_national / data_sigungu
실행: "<pythoncore-3.14>/python.exe" scripts/budget/build_lce_v3_accuracy_2019_2023.py
"""
import os, sys
import numpy as np, pandas as pd
from sklearn.metrics import r2_score
sys.stdout.reconfigure(encoding="utf-8")
os.chdir("E:/CarbonBalance")
OUT, SEC = "data/processed/budget", "data/processed/second"
PRED, VAL = f"{OUT}/lce_predictions/allyears", f"{OUT}/_validation"
YEARS, GG2T = [2019, 2020, 2021, 2022, 2023], 1000.0

# ---- GIR 정답 ----
bud = pd.read_csv(f"{OUT}/budget_municipal_ts.csv", dtype={"SIG_CD": str}); bud["SIG_CD"] = bud.SIG_CD.str.zfill(5)
bud = bud[bud.yr.isin(YEARS)].copy()
for c in ["gross_terr_Gg", "removal_forest_Gg", "net_terr_Gg"]:
    bud[c.replace("_Gg", "_t")] = bud[c] * GG2T          # → tCO2

# ---- 흡수 예측 (연도불변): dongri removal_m1 → 시군구 ----
dgb = pd.read_csv(f"{OUT}/dongri_carbon_budget.csv", dtype={"SIG_CD": str}); dgb["SIG_CD"] = dgb.SIG_CD.str.zfill(5)
pred_rm = dgb.groupby("SIG_CD", as_index=False).removal_m1_tCO2.sum().rename(columns={"removal_m1_tCO2": "pred_removal_t"})

# ---- 면적 (행정면적, 연도별 토지피복; 2019=2020 proxy) ----
def area_year(y):
    ay = 2020 if y == 2019 else y
    a = pd.read_csv(f"{SEC}/Landuse_Basic-{ay}_wide.csv", dtype={"SIG_CD": str})
    a["SIG_CD"] = a.SIG_CD.str.zfill(5)
    return a[["SIG_CD", "area_ha_total"]].rename(columns={"area_ha_total": "area_ha"})

# ---- per-sigungu × year 통합표 ----
rows = []
for y in YEARS:
    lp = pd.read_csv(f"{PRED}/lce_pred_sigungu_{y}.csv", dtype={"SIG_CD": str}); lp["SIG_CD"] = lp.SIG_CD.str.zfill(5)
    g = bud[bud.yr == y][["SIG_CD", "gross_terr_t", "removal_forest_t", "net_terr_t"]]
    d = (lp[["SIG_CD", "pred_gross_tCO2"]].rename(columns={"pred_gross_tCO2": "pred_emission_t"})
         .merge(pred_rm, on="SIG_CD", how="left").merge(g, on="SIG_CD", how="inner").merge(area_year(y), on="SIG_CD", how="left"))
    d["yr"] = y
    d["pred_net_t"] = d.pred_emission_t + d.pred_removal_t                      # net = 배출 + 흡수(−)
    d = d.rename(columns={"gross_terr_t": "gir_emission_t", "removal_forest_t": "gir_removal_t", "net_terr_t": "gir_net_t"})
    rows.append(d)
df = pd.concat(rows, ignore_index=True)
df["CTPRVN_CD"] = df.SIG_CD.str[:2]

QUANT = [("emission", "pred_emission_t", "gir_emission_t"),
         ("removal", "pred_removal_t", "gir_removal_t"),
         ("net", "pred_net_t", "gir_net_t")]


def metrics(p, t):
    p, t = np.asarray(p, float), np.asarray(t, float)
    return dict(n=len(p), R2=r2_score(t, p), RMSE=float(np.sqrt(np.mean((p - t) ** 2))),
                MAE=float(np.mean(np.abs(p - t))))


# ---- metrics: 단위면적당(tCO2/ha) + total(절대총량 Gg) — 시군구 / 시도 ----
mrows, trows = [], []
for y in YEARS:
    dy = df[df.yr == y]
    # 시도 집계(절대총량 합 → 시도면적으로 per-area)
    sido = dy.groupby("CTPRVN_CD", as_index=False).agg(
        area_ha=("area_ha", "sum"),
        pred_emission_t=("pred_emission_t", "sum"), gir_emission_t=("gir_emission_t", "sum"),
        pred_removal_t=("pred_removal_t", "sum"), gir_removal_t=("gir_removal_t", "sum"),
        pred_net_t=("pred_net_t", "sum"), gir_net_t=("gir_net_t", "sum"))
    for level, tab in [("sigungu", dy), ("sido", sido)]:
        for q, pc, gc in QUANT:
            mpa = metrics(tab[pc] / tab.area_ha, tab[gc] / tab.area_ha)       # 단위면적당 tCO2/ha
            mrows.append({"level": level, "year": y, "quantity": q, "n_units": mpa["n"],
                          "R2": mpa["R2"], "RMSE_tCO2_ha": mpa["RMSE"], "MAE_tCO2_ha": mpa["MAE"]})
            mt = metrics(tab[pc], tab[gc])                                    # 절대총량 tCO2
            trows.append({"level": level, "year": y, "quantity": q, "n_units": mt["n"],
                          "R2": mt["R2"], "RMSE_Gg": mt["RMSE"] / GG2T, "MAE_Gg": mt["MAE"] / GG2T})
metr = pd.DataFrame(mrows)
metr_tot = pd.DataFrame(trows)

# ---- total 정리표 (전국 절대합, 예측 vs GIR) ----
tot = []
for y in YEARS:
    dy = df[df.yr == y]
    for q, pc, gc in QUANT:
        ps, gs = dy[pc].sum(), dy[gc].sum()
        tot.append({"year": y, "quantity": q, "pred_total_Gg": ps / GG2T, "GIR_total_Gg": gs / GG2T,
                    "diff_Gg": (ps - gs) / GG2T, "diff_pct": 100 * (ps - gs) / gs if gs else np.nan})
totals = pd.DataFrame(tot)

# ---- per-sigungu 전체 값(절대 + 단위면적당), 모든 예측·GIR ----
data = df[["SIG_CD", "CTPRVN_CD", "yr", "area_ha",
           "pred_emission_t", "gir_emission_t", "pred_removal_t", "gir_removal_t", "pred_net_t", "gir_net_t"]].copy()
for q, pc, gc in QUANT:
    data[f"pred_{q}_tCO2_ha"] = data[pc] / data.area_ha
    data[f"gir_{q}_tCO2_ha"] = data[gc] / data.area_ha

# ---- 저장 ----
os.makedirs(VAL, exist_ok=True)
xlsx = f"{VAL}/lce_v3_accuracy_2019_2023.xlsx"
note = pd.DataFrame({"항목": [
    "모델", "배출 예측", "흡수 예측", "수지 예측", "GIR 정답", "지표 단위", "레벨", "부호규약", "⚠주의1", "⚠주의2"],
    "내용": [
    "LCE v3.0 (=v0.3, 선형 positive Ridge α0.25 + 정직증강60×, 2020–2023 적합 고정)",
    "lce_pred_sigungu_{year}.csv pred_gross_tCO2 (연도별)",
    "dongri_carbon_budget removal_m1_tCO2 → 시군구 합 (sum_grid_c 산림배분, 음수)",
    "배출예측 + 흡수예측 (mass-preserving gross 아닌 순수 LCE 예측 net)",
    "budget_municipal_ts.csv gross/removal/net_terr_Gg ×1000 (연도별 229 시군구)",
    "metrics_perarea=단위(행정)면적당 tCO2/ha · metrics_total=절대총량(RMSE/MAE Gg), 둘다 R²·RMSE·MAE",
    "sigungu(229) / sido(17)",
    "배출 +, 흡수 −(흡수량 음수), 수지=배출+흡수",
    "흡수 예측은 sum_grid_c lab 추정으로 연도불변 → 흡수/수지의 연도별 R² 변동은 GIR 흡수 변동분만 반영",
    "2019는 토지피복·공장 피처 2020 proxy(LCE 예측 한계), 2020–2023은 학습년(in-sample)·2019만 진정 OOS"]})
with pd.ExcelWriter(xlsx, engine="openpyxl") as xw:
    note.to_excel(xw, sheet_name="README", index=False)
    metr.round(4).to_excel(xw, sheet_name="metrics_perarea", index=False)
    metr_tot.round(4).to_excel(xw, sheet_name="metrics_total", index=False)
    totals.round(2).to_excel(xw, sheet_name="totals_national", index=False)
    data.round(4).to_excel(xw, sheet_name="data_sigungu", index=False)

# ---- 콘솔 요약 ----
print("=" * 78)
print("LCE v3.0 — 단위면적당(tCO2/ha) 정확도 [시군구]")
print("=" * 78)
piv = metr[metr.level == "sigungu"].pivot_table(index="year", columns="quantity", values=["R2", "RMSE_tCO2_ha", "MAE_tCO2_ha"])
for q in ["emission", "removal", "net"]:
    sub = metr[(metr.level == "sigungu") & (metr.quantity == q)]
    print(f"\n[{q}]  (단위면적당, 시군구 n=229)")
    print(sub[["year", "R2", "RMSE_tCO2_ha", "MAE_tCO2_ha"]].to_string(index=False,
          formatters={"R2": "{:.3f}".format, "RMSE_tCO2_ha": "{:.2f}".format, "MAE_tCO2_ha": "{:.2f}".format}))
print("\n" + "=" * 78)
print("LCE v3.0 — 절대총량(total) 정확도 [시군구]")
print("=" * 78)
for q in ["emission", "removal", "net"]:
    sub = metr_tot[(metr_tot.level == "sigungu") & (metr_tot.quantity == q)]
    print(f"\n[{q}]  (절대총량, 시군구 n=229)")
    print(sub[["year", "R2", "RMSE_Gg", "MAE_Gg"]].to_string(index=False,
          formatters={"R2": "{:.3f}".format, "RMSE_Gg": "{:.1f}".format, "MAE_Gg": "{:.1f}".format}))
print("\n[전국 total 예측 vs GIR (Gg)]")
print(totals.pivot_table(index="year", columns="quantity", values=["pred_total_Gg", "GIR_total_Gg"]).round(0).to_string())
print(f"\n[saved] {xlsx}")
