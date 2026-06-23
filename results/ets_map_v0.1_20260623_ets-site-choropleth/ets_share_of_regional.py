#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Track B step 3 — ETS site 산업배출 ÷ 지역 정본 총배출 = 산업(점원) 집중도.

분자: data/processed/ets_admin/ets_{sig,metro}_emissions_ts.csv (Gg, 2023)
분모: data/processed/municipal_emissions_removals_net_by_fuel.xlsx  (정본, Gg, 2023, 이름키)
      + metro_emissions_removals_net_by_fuel.xlsx (광역 정본)

크로스워크: 정본(시도,시군구 이름) → GIR SIG_CD (municipal_gir_2024 SIG_KOR_NM + CTPRVN_CD).
산출: data/processed/ets_admin/ets_share_{sig,metro}_2023.csv + 매칭 리포트(stdout).

[주의] ETS는 생산기반·사업장 위치 배분, 지역 인벤토리는 영토기반 →
       발전·중공업 허브는 share>100% 가능(전력 소비지 배분과 불일치). 캡처·보고하되 보정 안 함.
"""
import pandas as pd
import geopandas as gpd

YEAR = 2023
OUT = "data/processed/ets_admin"

# GIR CTPRVN 코드 → 시도명 (정본 표기 정합용; GIR: 강원42·전북45·제주50)
CTP2NAME = {
    "11": "서울", "26": "부산", "27": "대구", "28": "인천", "29": "광주",
    "30": "대전", "31": "울산", "36": "세종", "41": "경기", "42": "강원",
    "43": "충북", "44": "충남", "45": "전북", "46": "전남", "47": "경북",
    "48": "경남", "50": "제주",
}


def norm(s):
    return str(s).replace(" ", "").strip()


# ---------- 정본 로드 ----------
m = pd.read_excel("data/processed/municipal_emissions_removals_net_by_fuel.xlsx")
m.columns = ["시도", "시군구", "지표", "연도", "연료", "값"]
mt = (m[(m.지표 == "총배출량") & (m.연도 == YEAR)]
      .groupby(["시도", "시군구"], as_index=False).값.sum()
      .rename(columns={"값": "tot_Gg"}))
print(f"[정본 municipal] {YEAR} 총배출 {len(mt)} 시군구, 합 {mt.tot_Gg.sum():,.0f} Gg")

# ---------- 크로스워크: (시도,시군구 이름) → SIG_CD ----------
b = gpd.read_file("data/raw/boundaries/municipal_gir_2024.shp")
b["SIG_CD"] = b["SIG_CD"].astype(str).str.zfill(5)
b["CTPRVN_CD"] = b["CTPRVN_CD"].astype(str).str.zfill(2)
b["sido"] = b["CTPRVN_CD"].map(CTP2NAME)
b["sgg"] = b["SIG_KOR_NM"].map(norm)
xwalk = b[["SIG_CD", "sido", "sgg", "SIG_KOR_NM"]].copy()

mt["sido_n"] = mt["시도"].map(lambda s: norm(s)[:2])   # '서울특별시'->'서울'
mt["sgg_n"] = mt["시군구"].map(norm)

# 통합시(예: 청주시 상당구) → 정본 시군구가 GIR보다 세분일 수 있어 시 단위로도 시도
merged = mt.merge(xwalk, left_on=["sido_n", "sgg_n"], right_on=["sido", "sgg"], how="left")
matched = merged[merged.SIG_CD.notna()]
unmatched = merged[merged.SIG_CD.isna()]
print(f"[크로스워크] 정본 {len(mt)} → SIG_CD 매칭 {len(matched)}  미매칭 {len(unmatched)}")
if len(unmatched):
    print("  미매칭 정본 시군구(상위 15):")
    print(unmatched[["시도", "시군구", "tot_Gg"]].nlargest(15, "tot_Gg").to_string(index=False))

# 정본을 SIG_CD로 집계(미매칭은 UNASSIGNED로 별도)
den = matched.groupby("SIG_CD", as_index=False).tot_Gg.sum()

# ---------- ETS 분자 ----------
ets = pd.read_csv(f"{OUT}/ets_sig_emissions_ts.csv", dtype={"SIG_CD": str})
ets["SIG_CD"] = ets["SIG_CD"].str.zfill(5)
ets = ets[ets.year == YEAR][["SIG_CD", "SIG_KOR_NM", "Gg"]].rename(columns={"Gg": "ets_Gg"})

share = ets.merge(den, on="SIG_CD", how="left")
share["share_pct"] = 100 * share["ets_Gg"] / share["tot_Gg"]
share = share.sort_values("ets_Gg", ascending=False)
share.to_csv(f"{OUT}/ets_share_sig_{YEAR}.csv", index=False, encoding="utf-8-sig")
over = share[share.share_pct > 100]
print(f"\n[SIG share] ETS site {ets.SIG_CD.nunique()} SIG 중 분모 매칭 {share.tot_Gg.notna().sum()}")
print(f"  share>100% (생산기반-영토기반 불일치): {len(over)} SIG")
print(share.head(12)[["SIG_CD", "SIG_KOR_NM", "ets_Gg", "tot_Gg", "share_pct"]].round(1).to_string(index=False))

# ---------- 광역 share ----------
M = pd.read_excel("data/processed/metro_emissions_removals_net_by_fuel.xlsx")
M.columns = ["시도", "지표", "연도", "연료", "값"]
Mt = (M[(M.지표 == "총배출량") & (M.연도 == YEAR)]
      .groupby("시도", as_index=False).값.sum().rename(columns={"값": "tot_Gg"}))
Mt["CTPRVN_CD"] = Mt["시도"].map(lambda s: norm(s)[:2]).map(
    {v: k for k, v in CTP2NAME.items()})
em = pd.read_csv(f"{OUT}/ets_metro_emissions_ts.csv", dtype={"CTPRVN_CD": str})
em["CTPRVN_CD"] = em["CTPRVN_CD"].str.zfill(2)
em = em[em.year == YEAR][["CTPRVN_CD", "Gg"]].rename(columns={"Gg": "ets_Gg"})
ms = em.merge(Mt[["CTPRVN_CD", "tot_Gg"]], on="CTPRVN_CD", how="left")
ms["sido"] = ms["CTPRVN_CD"].map(CTP2NAME)
ms["share_pct"] = 100 * ms["ets_Gg"] / ms["tot_Gg"]
ms = ms.sort_values("share_pct", ascending=False)
ms.to_csv(f"{OUT}/ets_share_metro_{YEAR}.csv", index=False, encoding="utf-8-sig")
print(f"\n[METRO share] 매칭 {ms.tot_Gg.notna().sum()}/17")
print(ms[["sido", "ets_Gg", "tot_Gg", "share_pct"]].round(1).to_string(index=False))
