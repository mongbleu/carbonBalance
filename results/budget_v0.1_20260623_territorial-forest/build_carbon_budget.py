#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
탄소수지(carbon budget) 정본 재계산 — 영토기반(직접) + 산림지 흡수.

사용자 결정(2026-06-23):
  · 순배출 = 총배출(직접) − 흡수(LULUCF 산림지)   ← 프로젝트 정의 고수(정본 순배출량 컬럼 미사용)
  · 배출 기준 = 직접(territorial)만               ← 국가 인벤토리 정합, IPCC 영토기반
정본 순배출량 컬럼은 더 넓은 LULUCF를 빼므로 본 재계산과 ~7.9% 차이(한계점에 명시).

입력: data/processed/{metro,municipal}_emissions_removals_net_by_fuel.xlsx (Gg CO₂eq)
산출: data/processed/budget/budget_{metro,municipal}_ts.csv  (+코드 크로스워크)
단위: Gg CO₂eq. 부호: 배출 +, 흡수 −(저장값), net 부호 그대로.
"""
import os
import pandas as pd
import geopandas as gpd

OUT = "data/processed/budget"
os.makedirs(OUT, exist_ok=True)

CTP2NAME = {"11": "서울", "26": "부산", "27": "대구", "28": "인천", "29": "광주",
            "30": "대전", "31": "울산", "36": "세종", "41": "경기", "42": "강원",
            "43": "충북", "44": "충남", "45": "전북", "46": "전남", "47": "경북",
            "48": "경남", "50": "제주"}
NAME2CTP = {v: k for k, v in CTP2NAME.items()}


def labels(df, has_sgg):
    cols = (["sido", "sgg", "ind", "yr", "fuel", "val"] if has_sgg
            else ["sido", "ind", "yr", "fuel", "val"])
    df.columns = cols
    u = df.ind.unique()
    TOT = [c for c in u if c.encode() == b'\xec\xb4\x9d\xeb\xb0\xb0\xec\xb6\x9c\xeb\x9f\x89'][0]
    LUL = [c for c in u if c.encode().startswith(b'LULUC')][0]
    DIR = [c for c in df.fuel.unique() if c.encode() == b'\xec\xa7\x81\xec\xa0\x91'][0]
    return TOT, LUL, DIR


def build(path, has_sgg):
    d = pd.read_excel(path)
    TOT, LUL, DIR = labels(d, has_sgg)
    keys = (["sido", "sgg", "yr"] if has_sgg else ["sido", "yr"])
    # 총배출(직접) territorial
    gross = (d[(d.ind == TOT) & (d.fuel == DIR)].groupby(keys, as_index=False).val.sum()
             .rename(columns={"val": "gross_terr_Gg"}))
    # 흡수(LULUCF 산림지) — 직접에 전량(간접=0), 안전하게 fuel 합
    rem = (d[d.ind == LUL].groupby(keys, as_index=False).val.sum()
           .rename(columns={"val": "removal_forest_Gg"}))
    b = gross.merge(rem, on=keys, how="outer")
    b["net_terr_Gg"] = b.gross_terr_Gg + b.removal_forest_Gg   # removal 음수
    return b


# ---------- 광역 ----------
me = build("data/processed/metro_emissions_removals_net_by_fuel.xlsx", False)
me["CTPRVN_CD"] = me.sido.str[:2].map(NAME2CTP)
assert me.CTPRVN_CD.notna().all(), me[me.CTPRVN_CD.isna()].sido.unique()
me = me[["CTPRVN_CD", "sido", "yr", "gross_terr_Gg", "removal_forest_Gg", "net_terr_Gg"]]
me.to_csv(f"{OUT}/budget_metro_ts.csv", index=False, encoding="utf-8-sig")
print(f"[metro] {me.CTPRVN_CD.nunique()} 시도 × {me.yr.nunique()} yr -> {len(me)} rows")

# ---------- 기초 (이름→SIG_CD 크로스워크) ----------
mu = build("data/processed/municipal_emissions_removals_net_by_fuel.xlsx", True)
g = gpd.read_file("data/raw/boundaries/municipal_gir_2024.shp")
g["SIG_CD"] = g.SIG_CD.astype(str).str.zfill(5)
g["sido_n"] = g.CTPRVN_CD.astype(str).str.zfill(2).map(CTP2NAME)
g["sgg_n"] = g.SIG_KOR_NM.map(lambda s: str(s).replace(" ", ""))
xw = g[["SIG_CD", "sido_n", "sgg_n"]]
mu["sido_n"] = mu.sido.str[:2]
mu["sgg_n"] = mu.sgg.map(lambda s: str(s).replace(" ", ""))
mm = mu.merge(xw, on=["sido_n", "sgg_n"], how="left")
# 명시 alias: 세종시(GIR 36110)·대구 군위군(2023 경북 이관, GIR 47720)
ALIAS = {("세종", "세종시"): "36110", ("대구", "군위군"): "47720"}
for (sd, sg), code in ALIAS.items():
    hit = mm.SIG_CD.isna() & (mm.sido_n == sd) & (mm.sgg_n == sg)
    mm.loc[hit, "SIG_CD"] = code
    print(f"  [alias] {sd} {sg} -> {code} ({hit.sum()}행)")
matched = mm[mm.SIG_CD.notna()]
unm = mm[mm.SIG_CD.isna()]
print(f"[기초] 크로스워크 매칭 {matched[['sido','sgg']].drop_duplicates().shape[0]} 시군구 / "
      f"미매칭 {unm[['sido','sgg']].drop_duplicates().shape[0]}")
if len(unm):
    uu = unm[unm.gross_terr_Gg.abs() > 0][["sido", "sgg", "gross_terr_Gg"]].drop_duplicates()
    print("  배출>0 미매칭(상위):")
    print(uu.nlargest(8, "gross_terr_Gg").to_string(index=False))
out = matched[["SIG_CD", "sido", "sgg", "yr", "gross_terr_Gg", "removal_forest_Gg", "net_terr_Gg"]]
out.to_csv(f"{OUT}/budget_municipal_ts.csv", index=False, encoding="utf-8-sig")
unm.to_csv(f"{OUT}/budget_municipal_unmatched.csv", index=False, encoding="utf-8-sig")
print(f"[기초] {out.SIG_CD.nunique()} 시군구 × yr -> {len(out)} rows")

# ---------- 검산 + 요약 ----------
print("\n[순배출 항등식] net == gross + removal (구성상 정확):")
print("  metro max|resid|:", float((me.net_terr_Gg - (me.gross_terr_Gg + me.removal_forest_Gg)).abs().max()))
print("\n[2023 광역 요약 Gg] (gross_terr / removal_forest / net_terr):")
s = me[me.yr == 2023].copy()
print(f"  Σ시도: gross={s.gross_terr_Gg.sum():,.0f}  removal={s.removal_forest_Gg.sum():,.0f}  net={s.net_terr_Gg.sum():,.0f}")
print("  순흡수>배출(net<0) 시도 수:", (s.net_terr_Gg < 0).sum())
print(s.assign(b=s.sido.map(lambda x: x.encode())).sort_values("net_terr_Gg", ascending=False)
      [["b", "gross_terr_Gg", "removal_forest_Gg", "net_terr_Gg"]].round(0).to_string(index=False))
