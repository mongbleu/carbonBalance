#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
2023 읍면동 9유형 재군집 (k=9, 단일레벨) + 시군구 두 방식 분류.

- 입력 피처 = C5 입력변수 전체(토지피복9 + 산업·에너지 + 인구·건축 + emission/수지),
  build_clustering_c5_reproduce.py 와 동일 피처 빌드. 단일레벨 KMeans k=9.
- 유형 번호 = emission_ha 오름차순으로 1..9 안정 부여(낮은 배출 자연지역→높은 배출 산업지역).
- 시군구 분류 2방식:
   (A) dominant  : 시군구 내 면적우세(주) + 개수우세(부) 읍면동 유형 (9색 공유)
   (B) separate  : 시군구를 읍면동-유형 면적구성비 벡터로 별도 KMeans(최적 k 2..9 silhouette)
산출: output/figures/clustering_2023_k9.xlsx
실행: "<pythoncore-3.14>/python.exe" scripts/budget/build_clustering_2023_k9.py
"""
import os, sys
sys.stdout.reconfigure(encoding="utf-8")
import numpy as np, pandas as pd
from sklearn.preprocessing import StandardScaler, QuantileTransformer
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score, davies_bouldin_score, calinski_harabasz_score
os.chdir("E:/CarbonBalance")


def three_metrics(X, lab):
    """내부 검증지표: silhouette(↑), Davies-Bouldin(↓), Calinski-Harabasz(↑)."""
    return (silhouette_score(X, lab), davies_bouldin_score(X, lab), calinski_harabasz_score(X, lab))

SEC, OUT, FIG = "data/processed/second", "data/processed/budget", "output/figures"
YEAR, SEED, AREA, K9 = 2023, 42, "area_ha_total", 9
RATIOS = ["urban", "forest", "paddy", "ranchfarm", "road", "rail", "port", "envfac", "other"]

# ---- 토지피복 + 면적 ----
lc = pd.read_csv(f"{SEC}/Landuse_EMD-{YEAR}_wide.csv", dtype=str)
lc["EMD_CD"] = lc.EMD_CD.astype(str).str.split(".").str[0].str[:8]
lc["SIG_CD"] = lc.get("SIG_CD", lc.EMD_CD.str[:5]).astype(str).str.split(".").str[0].str.zfill(5)
for c in lc.columns:
    if c.startswith("VALUE_") or c == AREA: lc[c] = pd.to_numeric(lc[c], errors="coerce").fillna(0.0)
df = lc.copy(); df["fex_area"] = (df[AREA] - df.get("VALUE_forest", 0.0)).clip(lower=1.0)
for r in RATIOS: df[f"ratio_{r}"] = df.get(f"VALUE_{r}", 0.0) / df[AREA].clip(lower=1.0)

# ---- 산업·에너지 ----
re_ = pd.read_csv(f"{SEC}/Energy_Dongri_reconciled-2020_2023.csv", dtype={"DR_CD": str})
re_ = re_[re_.yr == YEAR].copy(); re_["EMD_CD"] = re_.DR_CD.str.zfill(10).str[:8]
df = df.merge(re_.groupby("EMD_CD", as_index=False).energy_mwh.sum(), on="EMD_CD", how="left").fillna({"energy_mwh": 0.0})
fac = pd.read_csv(f"{SEC}/Factory_Basic_ext-2020_2023_wide.csv", dtype={"SIG_CD": str}); fac["SIG_CD"] = fac.SIG_CD.str.zfill(5)
fac = fac[fac.yr == YEAR]; fac["fac_tot"] = fac[["fac_steel", "fac_chemref", "fac_cement", "fac_other"]].sum(axis=1)
df["sig_fexsum"] = df.groupby("SIG_CD").fex_area.transform("sum")
df = df.merge(fac[["SIG_CD", "fac_tot"]], on="SIG_CD", how="left").fillna({"fac_tot": 0.0})
df["manufac_emd"] = df.fac_tot * (df.fex_area / df.sig_fexsum)

# ---- 인구·건축 (SGIS 공간조인) ----
pb = pd.read_csv(f"{SEC}/emd_pop_building_2023_sgis_spatial.csv", dtype={"EMD_CD": str})
pb["EMD_CD"] = pb.EMD_CD.astype(str).str.zfill(8)
df = df.merge(pb[["EMD_CD", "pop_dense", "house_dense"]], on="EMD_CD", how="left")
for c in ["pop_dense", "house_dense"]:
    df[c] = df[c].fillna(df.groupby("SIG_CD")[c].transform("median")).fillna(df[c].median())

# ---- emission/흡수/수지 ----
b = pd.read_csv(f"{OUT}/dongri_carbon_budget.csv", dtype={"DR_CD": str, "SIG_CD": str})
b["EMD_CD"] = b.DR_CD.str.zfill(10).str[:8]
be = b.groupby("EMD_CD", as_index=False).agg(gross=("gross_cal_tCO2", "sum"),
                                             removal=("removal_m1_tCO2", "sum"), net=("net_m1_tCO2", "sum"))
df = df.merge(be, on="EMD_CD", how="left").fillna({"gross": 0.0, "removal": 0.0, "net": 0.0})
df["pop"] = (df.pop_dense * df[AREA]).clip(lower=1.0)
df["emission_ha"] = df.gross / df[AREA].clip(lower=1.0)
df["emission_cap"] = df.gross / df["pop"]
df["seq_ha"] = (-df.removal) / df[AREA].clip(lower=1.0)
df["balance_ha"] = df.net / df[AREA].clip(lower=1.0)
df["has_energy"] = (df.energy_mwh > 0).astype(float)
df["energy_dens"] = np.log1p(df.energy_mwh / df[AREA].clip(lower=1.0))
df["manufac_dens"] = np.log1p(df.manufac_emd / df[AREA].clip(lower=1.0))
df["pop_dense_f"] = np.log1p(df.pop_dense); df["house_dense_f"] = np.log1p(df.house_dense)
df["emission_ha_f"] = np.log1p(df.emission_ha); df["emission_cap_f"] = np.log1p(df.emission_cap.clip(lower=0))
df["seq_ha_f"] = np.log1p(df.seq_ha)
df = df[df[AREA] > 0].reset_index(drop=True)

# ---- C5 입력변수 전체 (L1 ∪ L2) ----
L1 = ["ratio_urban", "ratio_forest", "ratio_ranchfarm", "ratio_paddy",
      "energy_dens", "has_energy", "manufac_dens", "pop_dense_f", "house_dense_f", "balance_ha"]
L2 = [f"ratio_{r}" for r in RATIOS] + ["pop_dense_f", "house_dense_f", "emission_ha_f", "emission_cap_f", "seq_ha_f"]
FEATS = sorted(set(L1 + L2))
# QuantileTransformer(균등분포화): 극단 점원 압축 + 본류(산림 등) 내부 변이 확대 → 자연 하위분할
S = QuantileTransformer(output_distribution="uniform", n_quantiles=min(1000, len(df)),
                        random_state=SEED).fit_transform(df[FEATS].fillna(0.0))
print(f"[features] {len(FEATS)}개 (quantile-uniform): {FEATS}")

# ---- 단일레벨 KMeans k=9 ----
km = KMeans(K9, random_state=SEED, n_init=20).fit(S)
sil = silhouette_score(S, km.labels_)
df["raw"] = km.labels_
# emission_ha 오름차순으로 1..9 재라벨
order = df.groupby("raw").emission_ha.mean().sort_values().index.tolist()
remap = {old: i + 1 for i, old in enumerate(order)}
df["cluster"] = df.raw.map(remap)
print(f"[k=9] silhouette={sil:.3f}  sizes={dict(df.cluster.value_counts().sort_index())}")

# ---- 검증지표 (Level-2 = 읍면동) : 채택 k=9 + k-sweep 2..9 ----
emd_sweep = []
for k in range(2, K9 + 1):
    lab = KMeans(k, random_state=SEED, n_init=20).fit_predict(S)
    s, db, ch = three_metrics(S, lab)
    emd_sweep.append({"k": k, "silhouette": s, "davies_bouldin": db, "calinski_harabasz": ch})
    print(f"  [emd L2 k={k}] sil={s:.3f} DB={db:.3f} CH={ch:.1f}")
emd_sil, emd_db, emd_ch = three_metrics(S, km.labels_)

# ---- 읍면동 유형 프로파일 (labeling 지원) ----
tot_area = df[AREA].sum()
prof = df.groupby("cluster").agg(
    n_emd=("cluster", "size"), area_ha=(AREA, "sum"),
    urban=("ratio_urban", "mean"), forest=("ratio_forest", "mean"),
    paddy=("ratio_paddy", "mean"), ranchfarm=("ratio_ranchfarm", "mean"),
    road=("ratio_road", "mean"), pop_dense=("pop_dense", "mean"), house_dense=("house_dense", "mean"),
    energy_mwh_ha=("energy_mwh", lambda s: (s / df.loc[s.index, AREA]).mean()),
    manufac=("manufac_dens", "mean"),
    emission_ha=("emission_ha", "mean"), seq_ha=("seq_ha", "mean"), balance_ha=("balance_ha", "mean")).reset_index()
prof["area_share_pct"] = 100 * prof.area_ha / tot_area
prof["emd_share_pct"] = 100 * prof.n_emd / len(df)

# ===== 시군구 (A) dominant =====
ar = df.groupby(["SIG_CD", "cluster"])[AREA].sum().unstack(fill_value=0.0)
cn = df.groupby(["SIG_CD", "cluster"]).size().unstack(fill_value=0)
sig = pd.DataFrame(index=ar.index)
sig["dominant_area"] = ar.idxmax(axis=1)
sig["dominant_count"] = cn.idxmax(axis=1)
comp_area = ar.div(ar.sum(axis=1), axis=0)            # 면적 구성비 (시군구 × 9유형)
comp_area.columns = [f"area_ratio_t{c}" for c in comp_area.columns]
sig = sig.join(comp_area).reset_index()

# ===== 시군구 (B) separate (구성비 별도군집) =====
X = StandardScaler().fit_transform(ar.div(ar.sum(axis=1), axis=0).values)
best_k, best_s, best_lab = 2, -1, None
sig_sweep = []
for k in range(2, K9 + 1):
    lab = KMeans(k, random_state=SEED, n_init=20).fit_predict(X)
    s, db, ch = three_metrics(X, lab)
    sig_sweep.append({"k": k, "silhouette": s, "davies_bouldin": db, "calinski_harabasz": ch})
    print(f"  [sig L1 separate k={k}] sil={s:.3f} DB={db:.3f} CH={ch:.1f}")
    if s > best_s: best_k, best_s, best_lab = k, s, lab
sig_sep = pd.DataFrame({"SIG_CD": ar.index, "raw": best_lab})
# 시군구 평균 emission_ha 오름차순 재라벨
sig_em = df.groupby("SIG_CD").emission_ha.mean()
sig_sep["em"] = sig_sep.SIG_CD.map(sig_em)
seporder = sig_sep.groupby("raw").em.mean().sort_values().index.tolist()
seprmp = {old: i + 1 for i, old in enumerate(seporder)}
sig_sep["sig_cluster"] = sig_sep.raw.map(seprmp)
sig = sig.merge(sig_sep[["SIG_CD", "sig_cluster"]], on="SIG_CD", how="left")
print(f"[sig-separate] 최적 k={best_k} (silhouette {best_s:.3f}), sizes={dict(sig.sig_cluster.value_counts().sort_index())}")

# separate 유형 프로파일 (구성비 평균 + 배출)
comp_cols = [c for c in sig.columns if c.startswith("area_ratio_t")]
sigprof = sig.groupby("sig_cluster").agg(n_sig=("SIG_CD", "size")).reset_index()
for c in comp_cols:
    sigprof[c] = sig.groupby("sig_cluster")[c].mean().values
sigprof["emission_ha"] = sig.groupby("sig_cluster").apply(
    lambda g: df[df.SIG_CD.isin(g.SIG_CD)].emission_ha.mean(), include_groups=False).values

# ---- 저장 ----
emd_out = df[["EMD_CD", "SIG_CD", AREA, "cluster", "emission_ha", "seq_ha", "balance_ha",
              "ratio_urban", "ratio_forest", "pop_dense", "house_dense", "energy_mwh", "manufac_dens"]]
xlsx = f"{FIG}/clustering_2023_k9.xlsx"
with pd.ExcelWriter(xlsx, engine="openpyxl") as xw:
    emd_out.to_excel(xw, sheet_name="emd_clusters", index=False)
    sig.to_excel(xw, sheet_name="sigungu_class", index=False)
    prof.round(3).to_excel(xw, sheet_name="emd9_profile", index=False)
    sigprof.round(3).to_excel(xw, sheet_name="sig_separate_profile", index=False)
print(f"\n[읍면동 9유형 프로파일 — 번호=emission_ha 오름차순]\n{prof.round(2).to_string(index=False)}")
print(f"\n[시군구 separate 프로파일]\n{sigprof.round(3).to_string(index=False)}")
print(f"\n[saved] {xlsx}")

# ================= 클러스터 검증지표 (Level-1 시군구 / Level-2 읍면동) =================
dom_lab = ar.idxmax(axis=1).values                       # dominant 라벨 (시군구 공간에서 평가)
dom_sil, dom_db, dom_ch = three_metrics(X, dom_lab)
sep_sil, sep_db, sep_ch = three_metrics(X, best_lab)
summary = pd.DataFrame([
    {"level": "Level-2 (읍면동/emd, 미시)", "model": "KMeans k=9 (quantile-uniform 18피처)",
     "unit": "읍면동", "n": len(df), "k": K9, "feature_space": "18 표준화피처(QuantileTransformer)",
     "silhouette": emd_sil, "davies_bouldin": emd_db, "calinski_harabasz": emd_ch, "note": "본 9유형 지도"},
    {"level": "Level-1 (시군구/sigungu, 거시) — separate", "model": f"KMeans k={best_k} (구성비)",
     "unit": "시군구", "n": len(sig), "k": best_k, "feature_space": "9유형 면적구성비(표준화)",
     "silhouette": sep_sil, "davies_bouldin": sep_db, "calinski_harabasz": sep_ch, "note": "★논문 채택 결과"},
    {"level": "Level-1 (시군구/sigungu, 거시) — dominant", "model": "면적우세 라벨전이(파생)",
     "unit": "시군구", "n": len(sig), "k": int(pd.Series(dom_lab).nunique()), "feature_space": "9유형 면적구성비(표준화)",
     "silhouette": dom_sil, "davies_bouldin": dom_db, "calinski_harabasz": dom_ch, "note": "보존(보조)"},
])
sweep_emd = pd.DataFrame(emd_sweep); sweep_sig = pd.DataFrame(sig_sweep)
mxlsx = f"{FIG}/clustering_2023_validity_metrics.xlsx"
with pd.ExcelWriter(mxlsx, engine="openpyxl") as xw:
    summary.round(4).to_excel(xw, sheet_name="summary", index=False)
    sweep_emd.round(4).to_excel(xw, sheet_name="ksweep_L2_emd", index=False)
    sweep_sig.round(4).to_excel(xw, sheet_name="ksweep_L1_sigungu", index=False)
print(f"\n[검증지표 summary]\n{summary[['level','k','silhouette','davies_bouldin','calinski_harabasz']].round(3).to_string(index=False)}")
print(f"[saved] {mxlsx}")
