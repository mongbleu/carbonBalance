#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Track B step 1 — ETS site-level 배출(tCO2)을 행정단위(SIG_CD / CTPRVN_CD)로 집계.

입력: data/raw/others/ets_assoc/processed/ets_site_emissions_ts.csv  (v0.7, entity×site×year)
산출:
  data/processed/ets_admin/ets_sig_emissions_ts.csv     (SIG_CD × year, tCO2 + Gg)
  data/processed/ets_admin/ets_metro_emissions_ts.csv   (CTPRVN_CD × year, tCO2 + Gg)
  data/processed/ets_admin/ets_unassigned_report.csv    (SIG_CD 결측 = UNASSIGNED 별도 집계)

단위: tCO2 → Gg CO₂eq (÷1000).  지역 정본(municipal_*.xlsx)은 Gg 추정 → 동일 단위로 정합.
⚠ ETS = 대형 점원만 → 지역 총배출의 부분집합. 같다고 단정하지 않음(보완 레이어).
"""
import os
import pandas as pd

SRC = "data/raw/others/ets_assoc/processed/ets_site_emissions_ts.csv"
OUTDIR = "data/processed/ets_admin"
os.makedirs(OUTDIR, exist_ok=True)

d = pd.read_csv(SRC)
print(f"[load] {len(d)} rows, years {d.year.min()}-{d.year.max()}")

# --- UNASSIGNED: SIG_CD 결측 (company_aggregate 등 위치 미해소) ---
unassigned = d[d.SIG_CD.isna()].copy()
assigned = d[d.SIG_CD.notna()].copy()
print(f"[split] assigned={len(assigned)}  unassigned(SIG_CD NaN)={len(unassigned)}")

# UNASSIGNED 보고 (연도×site_type×tCO2)
if len(unassigned):
    rep = (unassigned.groupby(["year", "site_type"], as_index=False)
           .agg(n_rows=("tCO2_site", "size"), tCO2=("tCO2_site", "sum")))
    rep["Gg"] = rep["tCO2"] / 1000.0
    rep.to_csv(f"{OUTDIR}/ets_unassigned_report.csv", index=False, encoding="utf-8-sig")
    tot = unassigned.groupby("year").tCO2_site.sum() / 1e6
    print("[UNASSIGNED] Mt by year:\n", tot.round(2).to_string())

# --- 데이터 정정: 세종시 SIG_CD↔SIG_KOR_NM swap 버그 (upstream v0.7) ---
#   14 entity·124행: SIG_CD에 한글명, SIG_KOR_NM에 코드 36110, CTPRVN_CD NaN.
def _isnum(x):
    try:
        int(float(x)); return True
    except (ValueError, TypeError):
        return False
swap = assigned["SIG_CD"].notna() & ~assigned["SIG_CD"].map(_isnum)
n_swap = int(swap.sum())
if n_swap:
    print(f"[fix] 세종시 SIG_CD↔SIG_KOR_NM swap 정정: {n_swap}행")
    code = assigned.loc[swap, "SIG_KOR_NM"]
    assigned.loc[swap, "SIG_KOR_NM"] = assigned.loc[swap, "SIG_CD"]
    assigned.loc[swap, "SIG_CD"] = code

# --- SIG_CD zero-pad 5자리 문자열 (조인키 정합) ---
assigned["SIG_CD"] = assigned["SIG_CD"].astype(float).astype("int64").astype(str).str.zfill(5)
# CTPRVN_CD: 결측은 SIG_CD 앞 2자리에서 복원
assigned["CTPRVN_CD"] = assigned["SIG_CD"].str[:2]

# --- (SIG_CD, year) 집계 ---
sig = (assigned.groupby(["SIG_CD", "year"], as_index=False)
       .agg(tCO2=("tCO2_site", "sum"),
            n_sites=("site_name", "nunique"),
            n_entities=("entity_id", "nunique")))
# 시군구명 (최빈/대표) 부착
nm = assigned.dropna(subset=["SIG_KOR_NM"]).groupby("SIG_CD").SIG_KOR_NM.first()
sig["SIG_KOR_NM"] = sig["SIG_CD"].map(nm)
sig["CTPRVN_CD"] = sig["SIG_CD"].str[:2]
sig["Gg"] = sig["tCO2"] / 1000.0
sig = sig[["SIG_CD", "SIG_KOR_NM", "CTPRVN_CD", "year", "tCO2", "Gg", "n_sites", "n_entities"]]
sig.to_csv(f"{OUTDIR}/ets_sig_emissions_ts.csv", index=False, encoding="utf-8-sig")
print(f"[SIG]  {sig.SIG_CD.nunique()} 시군구 × {sig.year.nunique()} yr -> {len(sig)} rows")

# --- (CTPRVN_CD, year) 집계 ---
metro = (assigned.groupby(["CTPRVN_CD", "year"], as_index=False)
         .agg(tCO2=("tCO2_site", "sum"),
              n_sites=("site_name", "nunique"),
              n_entities=("entity_id", "nunique")))
metro["Gg"] = metro["tCO2"] / 1000.0
metro.to_csv(f"{OUTDIR}/ets_metro_emissions_ts.csv", index=False, encoding="utf-8-sig")
print(f"[METRO] {metro.CTPRVN_CD.nunique()} 시도 × {metro.year.nunique()} yr -> {len(metro)} rows")

# --- 보존 검산: assigned + unassigned == raw ---
for y in sorted(d.year.unique()):
    raw = d[d.year == y].tCO2_site.sum()
    rec = sig[sig.year == y].tCO2.sum() + (unassigned[unassigned.year == y].tCO2_site.sum() if len(unassigned) else 0)
    diff = abs(raw - rec)
    flag = "OK" if diff < 1.0 else "!!"
    if y in (2022, 2023, 2024):
        print(f"  [conserve {y}] raw={raw/1e6:.3f} Mt  SIG+UNASSIGNED={rec/1e6:.3f} Mt  |diff|={diff:.2f} t {flag}")

print("\n[2023 top 10 SIG by ETS site emission (Gg)]")
t23 = sig[sig.year == 2023].nlargest(10, "Gg")[["SIG_CD", "SIG_KOR_NM", "Gg", "n_sites"]]
print(t23.to_string(index=False))
