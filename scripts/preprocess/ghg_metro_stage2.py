# -*- coding: utf-8 -*-
"""ghg_metro · Stage 2 — label table (VKT · Direct · 총/순배출).

Spec (row 1, preprocess_2):
  Variables: 광역지자체명, 광역코드, 연도, 총배출량, 순배출량 (English names);
  only DIRECT emissions calculated using VKT are included.
  second_output: Label_Municipal-2010_2023_fuel.csv
  (filename literally says '_fuel' in the spec; CONTENT is VKT-direct per the instruction —
   spec filename/standard mismatch noted; we keep the spec filename, VKT-direct content.)

Checksum (methodology §2.2): removal = total − net ≥ 0  (흡수는 음의 기여).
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


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    src = pd.read_csv(FIRST / f"Municipal-emission_{START}_{END}_vkt.csv", encoding="utf-8-sig")

    lab = src[(src.flow == "Direct") & (src.category.isin(["총배출량", "순배출량"]))]
    wide = (lab.pivot_table(index=["sido", "year"], columns="category",
                            values="value_tco2eq", aggfunc="sum").reset_index())
    wide = wide.rename(columns={"총배출량": "total_emission", "순배출량": "net_emission"})
    wide["removal"] = wide["total_emission"] - wide["net_emission"]

    # GIR-reference codes + English names
    names = G.gir_metro_names().set_index("CTPRVN_CD")
    code = {k: v for k, v in G.SIDO2CODE.items()}
    wide["province_code"] = wide["sido"].map(code)
    en = {c: names.loc[c, "CTP_ENG_NM"] for c in names.index}
    wide["province_name_en"] = wide["province_code"].map(en)
    wide = wide.rename(columns={"sido": "province_name_kr"})

    out = wide[["province_name_kr", "province_name_en", "province_code", "year",
                "total_emission", "net_emission", "removal"]].sort_values(
        ["province_code", "year"]).reset_index(drop=True)
    out["unit"] = "tCO2eq"
    out["standard"] = "vkt"
    out["flow"] = "Direct"

    path = OUT / f"Label_Municipal-{START}_{END}_fuel.csv"
    out.to_csv(path, index=False, encoding="utf-8-sig")

    # ---- validation --------------------------------------------------------
    print("=" * 70)
    print("ghg_metro Stage 2 — Label_Municipal (VKT · Direct)")
    print("=" * 70)
    print(f"-> {path}")
    print(f"  rows={len(out)} (expect 17×14=238)  provinces={out.province_code.nunique()}  "
          f"years={out.year.min()}..{out.year.max()}")
    miss = out.province_code.isna().sum()
    print(f"  코드 매칭 미스: {miss}  |  GIR 17개 코드 일치: {G.assert_codes_match_gir()}")
    # checksum: removal >= 0  (net <= total)
    neg = out[out.removal < -1.0]                         # tolerance 1 t
    print(f"  검산 removal=총−순 ≥ 0:  위반 {len(neg)} 행"
          + ("" if neg.empty else f"  ⚠ {neg[['province_name_kr','year','removal']].head().to_dict('records')}"))
    # face validity
    for y in (2018, 2023):
        s = out[out.year == y]
        print(f"  [{y}] 총배출 Σ={s.total_emission.sum()/1e6:,.1f}Mt  "
              f"순배출 Σ={s.net_emission.sum()/1e6:,.1f}Mt  흡수 Σ={s.removal.sum()/1e6:,.2f}Mt")
    print("\n  sample (서울·경기·충남, 2023):")
    print(out[(out.year == 2023) & (out.province_name_kr.isin(["서울", "경기", "충남"]))]
          .to_string(index=False))


if __name__ == "__main__":
    main()
