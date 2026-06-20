# -*- coding: utf-8 -*-
"""ghg_basic · Stage 2 — label table (VKT · Direct · 총/순배출) with GIR codes.

Spec (row 2, preprocess_2):
  Variables: 광역지자체명, 기초지자체명, 광역코드, 기초코드, 연도, 총배출량, 순배출량 (English);
  only DIRECT emissions calculated using VKT.
  second_output: Label_Basic-2010_2023_fuel.csv  (filename '_fuel' per spec; content VKT-direct)

GIR is the reference for codes (memory: gir-is-always-the-reference):
  - 군위군: raw 대구(27) → GIR 경북(47)  [vintage 2023 대구→경북; conform to GIR]
  - alias 세종시 → 세종특별자치시
  - each 시도's '기타' → 미분류 (no SIG_CD; kept for Σ reconciliation, flagged)
Output dir: data/processed/second/
"""
from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _ghg_parse as G

FIRST = Path("data/processed/first")
OUT = Path("data/processed/second")
START, END = 2010, 2023

# GIR-reference reconciliation
RECONCILE_PROVINCE = {("27", "군위군"): "47"}        # 대구 → 경북 (vintage 2023)
NAME_ALIAS = {"세종시": "세종특별자치시"}
UNCLASSIFIED = "기타"


def gir_muni():
    import geopandas as gpd
    g = gpd.read_file("data/raw/boundaries/municipal_gir_2024.shp")
    g = g[["SIG_CD", "SIG_KOR_NM", "SIG_ENG_NM", "CTPRVN_CD"]].copy()
    g["SIG_CD"] = g["SIG_CD"].astype(str).str.zfill(5)
    g["CTPRVN_CD"] = g["CTPRVN_CD"].astype(str)
    return g


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    src = pd.read_csv(FIRST / f"Basic-emission_{START}_{END}_vkt.csv", encoding="utf-8-sig")

    lab = src[(src.flow == "Direct") & (src.category.isin(["총배출량", "순배출량"]))]
    wide = (lab.pivot_table(index=["sido", "region"], columns="category",
                            values="value_tco2eq", aggfunc="sum").reset_index())
    wide = wide.rename(columns={"총배출량": "total_emission", "순배출량": "net_emission"})
    # ^ pivot drops the year; redo keeping year
    lab2 = lab.copy()
    wide = (lab2.pivot_table(index=["sido", "region", "year"], columns="category",
                             values="value_tco2eq", aggfunc="sum").reset_index()
            .rename(columns={"총배출량": "total_emission", "순배출량": "net_emission"}))
    wide["removal"] = wide["total_emission"] - wide["net_emission"]

    # province code (raw)
    wide["province_code"] = wide["sido"].map(G.SIDO2CODE)
    # normalize municipality name + GIR reconciliation
    wide["muni_kr"] = wide["region"].replace(NAME_ALIAS)
    prov_final, name_final = [], []
    for _, r in wide[["province_code", "muni_kr"]].iterrows():
        key = (r.province_code, r.muni_kr)
        prov_final.append(RECONCILE_PROVINCE.get(key, r.province_code))
        name_final.append(r.muni_kr)
    wide["province_code_gir"] = prov_final
    wide["muni_kr"] = name_final

    # match to GIR SIG_CD on (province, name); '기타' → 미분류
    gir = gir_muni()
    key2sig = {(c, n): s for c, n, s in zip(gir.CTPRVN_CD, gir.SIG_KOR_NM, gir.SIG_CD)}
    sig2en = dict(zip(gir.SIG_CD, gir.SIG_ENG_NM))

    def match(row):
        if row.region == UNCLASSIFIED:
            return pd.Series({"municipality_code": "미분류", "municipality_name_en": None})
        s = key2sig.get((row.province_code_gir, row.muni_kr))
        return pd.Series({"municipality_code": s, "municipality_name_en": sig2en.get(s)})

    wide = pd.concat([wide, wide.apply(match, axis=1)], axis=1)

    # English province names
    pn = G.gir_metro_names().set_index("CTPRVN_CD")
    wide["province_name_en"] = wide["province_code_gir"].map(lambda c: pn.loc[c, "CTP_ENG_NM"] if c in pn.index else None)

    out = wide.rename(columns={"sido": "province_name_kr", "region": "municipality_name_kr"})
    out = out[["province_name_kr", "province_name_en", "province_code_gir",
               "municipality_name_kr", "municipality_name_en", "municipality_code",
               "year", "total_emission", "net_emission", "removal"]].rename(
        columns={"province_code_gir": "province_code"})
    out["unit"] = "tCO2eq"
    out["standard"] = "vkt"
    out["flow"] = "Direct"
    out = out.sort_values(["province_code", "municipality_code", "year"]).reset_index(drop=True)

    path = OUT / f"Label_Basic-{START}_{END}_fuel.csv"
    out.to_csv(path, index=False, encoding="utf-8-sig")

    # ---- validation --------------------------------------------------------
    print("=" * 70)
    print("ghg_basic Stage 2 — Label_Basic (VKT · Direct) + GIR SIG_CD")
    print("=" * 70)
    print(f"-> {path}\n  rows={len(out):,}")
    units = out[out.municipality_code != "미분류"]
    matched_units = units[units.municipality_code.notna()]
    print(f"  매칭 단위(미분류 제외): {matched_units.municipality_code.nunique()} (GIR 229 기대)")
    unmatched = units[units.municipality_code.isna()][["province_name_kr", "municipality_name_kr"]].drop_duplicates()
    print(f"  미매칭(코드 없음): {len(unmatched)} "
          + ("✅ 없음" if unmatched.empty else f"\n{unmatched.to_string(index=False)}"))
    etc = out[out.municipality_code == "미분류"]
    print(f"  미분류(기타) 행: {len(etc)}  ({etc.groupby('province_name_kr').ngroups} 시도)")
    # checksum / LULUCF-source diagnostic (총·순은 원자료 직접 → 산식 내부 정합;
    # removal<0 은 §2.2 부호오류가 아니라 LULUCF 순배출원 셀)
    neg = out[out.removal < -1.0].copy()
    neg["pct"] = neg.removal / neg.total_emission * 100
    big = neg[neg.pct.abs() >= 1.0]
    print(f"  removal=총−순 <0 (순>총=LULUCF 순배출원) 셀: {len(neg)}개 "
          f"— §2.2 부호오류 아님(원자료 직접). 대부분 도심구 미미(median {neg.pct.median():.2f}%); "
          f"|순초과|≥1% 실제 LULUCF 이벤트 {len(big)}개 (예: 울진 2022 산불)")
    # face validity vs metro label
    metro = pd.read_csv(OUT / f"Label_Municipal-{START}_{END}_fuel.csv", encoding="utf-8-sig")
    for y in (2023,):
        b_all = out[out.year == y].total_emission.sum() / 1e6
        b_match = matched_units[matched_units.year == y].total_emission.sum() / 1e6
        b_etc = etc[etc.year == y].total_emission.sum() / 1e6
        m = metro[metro.year == y].total_emission.sum() / 1e6
        print(f"  [{y}] Σbasic(전체)={b_all:,.1f}Mt = 매칭{b_match:,.1f} + 미분류{b_etc:,.1f}  "
              f"| metro Σ={m:,.1f}Mt  (diff {b_all-m:+.2f}Mt)")
    print(f"\n  미분류 비중(2023): {etc[etc.year==2023].total_emission.sum()/out[out.year==2023].total_emission.sum()*100:.2f}%")


if __name__ == "__main__":
    main()
