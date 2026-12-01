#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
탄소수지논문 모델(에너지·토지피복 Ridge 다운스케일)로 2021–2023 시계열 탄소수지 산정.

논문 파이프라인(src/emission_model) 재현·확장:
  훈련: ctprvn 2018–2019 augment → Ridge(α=0.25, positive)  [논문과 동일]
  예측: dongri_2024(18,816 fine partition = 논문 fine_partition의 지오메트리 쌍둥이) 연도별 피처
        · VALUE_* ← lc_area_dongri_{y}.csv (세분류 L3, ha→m²)
        · VALUE_urban ← L3 {111,112,131,132,141,162,163} (역공학 검증 corr 0.9975)
        · energy ← Elec_{LI,EMD}-2019_2024.csv (EPSIS 화석발전량 MWh, 모델 energy와 동일 스케일 검증)
        · Population ← 논문 2019 입력 고정 (사용자 결정 2026-12-02; 변화 미반영 한계 명시)
  캘리브레이션: 연도별 Σ17시도 공식 총배출(직접) = budget_metro_ts (사용자 결정; factor 보고 §3.4)
  흡수: 논문 balance_emd/li.xlsx 'SUM'(ArcGIS zonal) 연도상수 (사용자 결정), removal = −SUM
  balance = emission + removal  (부호: 배출 +, 흡수 −; 용어 2026-12-02 통일: gross→emission·net→balance)

산출: data/processed/paper_budget/balance_{dongri,emd,sig,sido}_2021_2023.csv
      (스케일: dongri=동리 18,816·emd=읍면동 5,066·sig=시군구 229·sido=시도 17; dongri/emd=tCO2, sig/sido=Gg 병기)
      data/processed/paper_budget/_validation/paper_budget_build_report.txt
실행: geo-ml3 env, repo 루트에서.
"""
import os
import sys
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import numpy as np
import pandas as pd

sys.path.insert(0, "src/emission_model")
import utils  # noqa: E402

OUT = "data/processed/paper_budget"
VALD = f"{OUT}/_validation"
os.makedirs(VALD, exist_ok=True)
YEARS = [2021, 2022, 2023]
URBAN_L3 = [111, 112, 131, 132, 141, 162, 163]
DIRECT_L3 = {121: "VALUE_121", 151: "VALUE_151", 152: "VALUE_152", 153: "VALUE_153",
             154: "VALUE_154", 161: "VALUE_161", 251: "VALUE_251"}

lines = []
def log(s=""):
    print(s); lines.append(s)

log("=== 탄소수지논문 모델 — 2021–2023 시계열 산정 ===")

# ---------- 1. 훈련 (논문 재현) ----------
ct = utils.engineer_features(utils.load_csv("data/emission_model/ctprvn_input_before.csv"))
aug = utils.build_augmented(ct, years=(2018, 2019))
tr = utils.make_training_table(aug)
model = utils.train_ridge(tr[utils.FEATURES], tr["label_unit"])
ins = utils.evaluate(model, tr[utils.FEATURES], tr["label_unit"])
log(f"[train] augment rows={len(tr):,} (2018–2019)  in-sample R2={ins['r2']:.3f}")
cv, cvs = utils.grouped_cv(ct, k=5)
log(f"[CV] province-grouped K-fold k=5: R2 = {cvs['r2_mean']:.2f} ± {cvs['r2_std']:.2f} "
    f"(정직 일반화 성능; 논문 §한계 — 공간 외삽 난이도)")
coef = utils.feature_coef(model)
coef.to_csv(f"{VALD}/paper_model_coef.csv", index=False, encoding="utf-8-sig")
log("[coef] " + "  ".join(f"{r.feature}={r.coef:.3g}" for r in coef.itertuples()))

# ---------- 2. 공통 입력 ----------
base = pd.read_csv("data/boundary2024/dongri_2024.csv",
                   dtype={"DR_CD": str, "SIG_CD": str, "CTPRVN_CD": str})
base = base[["DR_CD", "DR_KOR_NM", "TYPE", "SIG_CD", "SIG_KOR_NM",
             "CTPRVN_CD", "CTP_KOR_NM", "area_ha"]].copy()
log(f"[units] dongri_2024 fine partition {len(base):,} (동 {(base.TYPE=='동').sum():,} + 리 {(base.TYPE=='리').sum():,})")


# ---------- 2019↔2024 법정동코드 크로스워크 ----------
# 개편 4건: 강원 42→51(2023) · 전북 45→52(2024) · 군위 경북47720→대구27720(2023) · 부천 일반구 부활(2024)
def build_code_crosswalk(base, old_codes_by_type):
    """dongri DR_CD → 2019 vintage 코드. 반환: DR_CD→OLD_CD dict + 방법별 카운트."""
    xw = {}
    method = {"exact": 0, "gangwon": 0, "jeonbuk": 0, "gunwi": 0, "name": 0, "unmatched": 0}
    old_all = {t: set(s) for t, s in old_codes_by_type.items()}
    for _, r in base.iterrows():
        dr, t = r.DR_CD, r.TYPE
        olds = old_all.get(t, set())
        if dr in olds:
            xw[dr] = dr; method["exact"] += 1
        elif dr.startswith("51") and ("42" + dr[2:]) in olds:
            xw[dr] = "42" + dr[2:]; method["gangwon"] += 1
        elif dr.startswith("52") and ("45" + dr[2:]) in olds:
            xw[dr] = "45" + dr[2:]; method["jeonbuk"] += 1
        elif dr.startswith("27720") and ("47720" + dr[5:]) in olds:
            xw[dr] = "47720" + dr[5:]; method["gunwi"] += 1
    return xw, method


def apply_crosswalk_names(base, xw, method, old_df_by_type):
    """잔여 미매칭은 (TYPE, 시단위 앞4자리, 이름) 유일 매칭으로 보완 (부천 일반구 등)."""
    for t, od in old_df_by_type.items():
        od = od.copy()
        od["p4"] = od.OLD_CD.str[:4]
        lut = od.groupby(["p4", "NAME"]).filter(lambda g: len(g) == 1).set_index(["p4", "NAME"]).OLD_CD
        sub = base[(base.TYPE == t) & (~base.DR_CD.isin(xw))]
        for _, r in sub.iterrows():
            key = (r.DR_CD[:4], r.DR_KOR_NM)
            if key in lut.index:
                xw[r.DR_CD] = lut.loc[key]; method["name"] += 1
    method["unmatched"] = len(base) - len(xw)
    return xw, method

# 2019 정본(balance_emd/li: pop + sink + 이름) 로드 → 크로스워크 매핑
old = pd.read_csv(f"{OUT}/balance_fine_2019.csv", dtype={"OLD_CD": str})
old_codes = {t: old[old.TYPE == t].OLD_CD.tolist() for t in ["동", "리"]}
old_dfs = {t: old[old.TYPE == t][["OLD_CD", "NAME"]] for t in ["동", "리"]}
xw, method = build_code_crosswalk(base, old_codes)
xw, method = apply_crosswalk_names(base, xw, method, old_dfs)
log(f"[crosswalk 2019↔2024] exact={method['exact']:,}  강원42→51={method['gangwon']:,}  "
    f"전북45→52={method['jeonbuk']:,}  군위47720→27720={method['gunwi']:,}  "
    f"이름매칭={method['name']:,}  미매칭={method['unmatched']:,}")
base["OLD_CD"] = base.DR_CD.map(xw)
oldv = old.groupby("OLD_CD", as_index=False)[["sink_t", "pop2019"]].sum()
base = base.merge(oldv, on="OLD_CD", how="left")
dup_old = base.OLD_CD.dropna().duplicated().sum()
if dup_old:
    log(f"  ⚠ OLD_CD 중복 매핑 {dup_old}건 (sink/pop 이중배정 위험) — 검토 필요")

# 인구 (논문 2019 입력 고정)
base["Population"] = base.pop2019.fillna(0)
log(f"[pop2019] 매칭 {base.pop2019.notna().sum():,}/{len(base):,}  Σ={base.Population.sum()/1e6:,.1f}M "
    f"(논문 입력 그대로; 읍면동 인구 과대계상 이력 §한계)")

# 흡수 sink (연도상수), removal = −SUM
n_sink = base.sink_t.notna().sum()
unused = old[~old.OLD_CD.isin(set(xw.values()))]
base["removal_t"] = -base.sink_t.fillna(0)   # 흡수 음수 규약
log(f"[sink] 매칭 {n_sink:,}/{len(base):,}  Σsink(fine)={base.sink_t.sum()/1e6:,.1f} Mt "
    f"(balance 'SUM', ArcGIS zonal, 연도상수) | 2019측 미사용 {len(unused):,}건 "
    f"sink {unused.sink_t.sum()/1e6:,.2f} Mt(소멸·병합 코드, 재배분 안 함 §2.8)")

# 에너지 (연도별): Elec_LI + Elec_EMD
el = pd.concat([
    pd.read_csv("data/processed/second/Elec_LI-2019_2024.csv", dtype={"DR_CD": str}),
    pd.read_csv("data/processed/second/Elec_EMD-2019_2024.csv", dtype={"DR_CD": str})])
el = el.groupby(["DR_CD", "year"], as_index=False).total_production_fossil_mwh.sum()

# 캘리브레이션 타깃 (연도별 Σ17시도 공식 직접 총배출)
mb = pd.read_csv("data/processed/budget/budget_metro_ts.csv", dtype={"CTPRVN_CD": str})
targets = {y: mb[mb.yr == y].gross_terr_Gg.sum() * 1e3 for y in YEARS}   # Gg→t
log("[calib targets t] " + "  ".join(f"{y}: {t:,.0f}" for y, t in targets.items()))

# ---------- 3. 연도별 피처 → 예측 → 캘리브레이션 → net ----------
frames = []
for y in YEARS:
    lc = pd.read_csv(f"data/processed/landcover/lc_area_dongri_{y}.csv",
                     dtype={"DR_CD": str, "SIG_CD": str, "CTPRVN_CD": str})
    piv = lc.pivot_table(index="DR_CD", columns="L3_CODE", values="area_ha",
                         aggfunc="sum").fillna(0) * 1e4   # ha → m² (모델 단위)
    f = base.merge(piv, left_on="DR_CD", right_index=True, how="left")
    n_lc = f[piv.columns[0]].notna().sum() if len(piv.columns) else 0
    for code, col in DIRECT_L3.items():
        f[col] = f[code] if code in f.columns else 0.0
    f["VALUE_urban"] = f[[c for c in URBAN_L3 if c in f.columns]].sum(axis=1)
    f = f.merge(el[el.year == y][["DR_CD", "total_production_fossil_mwh"]]
                .rename(columns={"total_production_fossil_mwh": "energy"}), on="DR_CD", how="left")
    n_en = f.energy.notna().sum()
    f["energy"] = f.energy.fillna(0)
    pred = utils.predict_units(model, f[["DR_CD", "area_ha"] + utils.FEATURES].copy())
    f["emission_pred_t"] = pred.pred_total.to_numpy()
    pre_sum = f.emission_pred_t.sum()
    factor = targets[y] / pre_sum
    f["emission_t"] = f.emission_pred_t * factor
    f["balance_t"] = f.emission_t + f.removal_t
    f["year"] = y
    log(f"[{y}] lc매칭 {n_lc:,}  energy>0 유닛 {int((f.energy > 0).sum())}(매칭 {n_en:,})  "
        f"pre-cal Σ={pre_sum/1e6:,.1f} Mt → factor={factor:.4f} → Σ={f.emission_t.sum()/1e6:,.1f} Mt  "
        f"balance Σ={f.balance_t.sum()/1e6:,.1f} Mt  순흡수 동리={int((f.balance_t < 0).sum()):,}")
    frames.append(f[["DR_CD", "DR_KOR_NM", "TYPE", "SIG_CD", "SIG_KOR_NM", "CTPRVN_CD",
                     "CTP_KOR_NM", "area_ha", "year", "Population", "energy",
                     "emission_pred_t", "emission_t", "removal_t", "balance_t"]])

fine = pd.concat(frames, ignore_index=True)

# ---------- 4. 검산 + 롤업 ----------
resid = (fine.balance_t - (fine.emission_t + fine.removal_t)).abs().max()
log(f"[검산] balance = emission + removal: max|resid| = {resid:.2e} t (§2.2)")
fine.to_csv(f"{OUT}/balance_dongri_2021_2023.csv", index=False, encoding="utf-8-sig")

# 읍면동(emd) 롤업: EMD_CD = DR_CD[:8] (동=자기 자신, 리=부모 읍/면 — 비중첩 타일링이라 정확)
emd = (fine.assign(EMD_CD=fine.DR_CD.str[:8])
       .groupby(["EMD_CD", "SIG_CD", "SIG_KOR_NM", "CTPRVN_CD", "year"], as_index=False)
       [["emission_t", "removal_t", "balance_t"]].sum())
emd.to_csv(f"{OUT}/balance_emd_2021_2023.csv", index=False, encoding="utf-8-sig")
log(f"[emd 롤업] {emd.EMD_CD.nunique():,} 읍면동 × {emd.year.nunique()}yr (경계 5,066 대비)")

sig = (fine.groupby(["SIG_CD", "SIG_KOR_NM", "CTPRVN_CD", "year"], as_index=False)
       [["emission_t", "removal_t", "balance_t"]].sum())
for c in ["emission", "removal", "balance"]:
    sig[f"{c}_Gg"] = sig[f"{c}_t"] / 1e3
sig.to_csv(f"{OUT}/balance_sig_2021_2023.csv", index=False, encoding="utf-8-sig")
sido = (fine.groupby(["CTPRVN_CD", "CTP_KOR_NM", "year"], as_index=False)
        [["emission_t", "removal_t", "balance_t"]].sum())
for c in ["emission", "removal", "balance"]:
    sido[f"{c}_Gg"] = sido[f"{c}_t"] / 1e3
sido.to_csv(f"{OUT}/balance_sido_2021_2023.csv", index=False, encoding="utf-8-sig")
log(f"[saved] balance_dongri({len(fine):,}) / balance_emd({len(emd):,}) / balance_sig({len(sig):,}) "
    f"/ balance_sido({len(sido):,}) → {OUT}/")

# ---------- 5. 공식 통계 대조 (face validity, 보정 없음 §3.2) ----------
mu = pd.read_csv("data/processed/budget/budget_municipal_ts.csv", dtype={"SIG_CD": str})
for y in YEARS:
    a = sig[sig.year == y].groupby("SIG_CD").emission_Gg.sum()
    b = mu[mu.yr == y].groupby("SIG_CD").gross_terr_Gg.sum()
    j = pd.concat([a, b], axis=1).dropna()
    r = j.corr().iloc[0, 1]
    j["diff"] = j.emission_Gg - j.gross_terr_Gg
    top = j.reindex(j["diff"].abs().nlargest(3).index)
    log(f"[대조 {y}] 모델 시군구 emission vs 공식: corr={r:.3f} (n={len(j)}) — 모델은 전국총량만 보정"
        f"(시군구 강제 없음); 최대 격차: " +
        ", ".join(f"{i} {row['diff']:+,.0f}Gg" for i, row in top.iterrows()))

log("\n[연도별 전국 요약 Gg] (emission / removal / balance)")
for y in YEARS:
    s = sido[sido.year == y]
    log(f"  {y}: {s.emission_Gg.sum():,.0f} / {s.removal_Gg.sum():,.0f} / {s.balance_Gg.sum():,.0f}")

cv.to_csv(f"{VALD}/paper_model_cv_folds.csv", index=False, encoding="utf-8-sig")
with open(f"{VALD}/paper_budget_build_report.txt", "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines) + "\n")
log(f"[report] {VALD}/paper_budget_build_report.txt")
log("done")
