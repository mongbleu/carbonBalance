# -*- coding: utf-8 -*-
"""Dry-run the 기초 name->SIG_CD match by (CTPRVN_CD, name) pair to get match rate BEFORE
   writing final scripts. Also compare seoul metro vkt vs fuel 총배출량 2010 and vs the
   existing fuel-standard ref (face-validity sanity). Enumerate unmatched basics."""
from __future__ import annotations
import glob, os, re
import pandas as pd
import geopandas as gpd

RAW = "E:/CarbonBalance/data/raw/regional_ghg_2025"
OUT = "E:/CarbonBalance/scripts/preprocess/_inspect_dump5.txt"
lines = []
def p(*a): lines.append(" ".join(str(x) for x in a))

SIDO2CODE = {
    "서울":"11","부산":"26","대구":"27","인천":"28","광주":"29","대전":"30","울산":"31",
    "세종":"36","경기":"41","강원":"42","충북":"43","충남":"44","전북":"45","전남":"46",
    "경북":"47","경남":"48","제주":"50",
}

mn = gpd.read_file("E:/CarbonBalance/data/raw/boundaries/municipal_gir_2024.shp")
mn["SIG_CD"] = mn["SIG_CD"].astype(str)
mn["CTPRVN_CD"] = mn["CTPRVN_CD"].astype(str)
# map (ctprvn, korname) -> sig_cd
gir_map = {}
gir_by_prov = {}
for _, r in mn.iterrows():
    gir_map[(r["CTPRVN_CD"], r["SIG_KOR_NM"])] = r["SIG_CD"]
    gir_by_prov.setdefault(r["CTPRVN_CD"], set()).add(r["SIG_KOR_NM"])

files = sorted(glob.glob(os.path.join(RAW, "regional_ghg_2025_*_*.xlsx")))
matched = unmatched = 0
unmatched_list = []
extra_in_gir = {}
for f in files:
    xl = pd.ExcelFile(f)
    # sido short name
    sido_short = None
    for s in xl.sheet_names:
        if s.endswith("광역(vkt)"):
            sido_short = str(pd.read_excel(xl, s, header=None).iat[6,1]).strip(); break
    cc = SIDO2CODE[sido_short]
    basics = sorted({s.rsplit("(",1)[0].split("_",1)[1] for s in xl.sheet_names
                     if s != "바로가기" and not s.endswith(("광역(vkt)","광역(연료)"))})
    basics = [b for b in basics if b not in ("광역",)]
    wb_basics_no_etc = [b for b in basics if b != "기타"]
    found_in_prov = set()
    for b in wb_basics_no_etc:
        if (cc, b) in gir_map:
            matched += 1; found_in_prov.add(b)
        else:
            unmatched += 1; unmatched_list.append((sido_short, cc, b))
    gir_names = gir_by_prov.get(cc, set())
    extra = gir_names - found_in_prov
    extra_in_gir[sido_short] = (len(gir_names), len(found_in_prov), sorted(extra))

p(f"기초 name->SIG_CD match (excluding 기타): matched={matched}  unmatched={unmatched}")
p("\nUnmatched workbook basics (sido, code, name):")
for t in unmatched_list:
    p("   ", t)
p("\nPer-province: (GIR count, matched, GIR names NOT matched by workbook):")
for k, v in extra_in_gir.items():
    p(f"   {k} ({SIDO2CODE[k]}): GIR={v[0]} matched={v[1]} extra_in_GIR={v[2]}")

# ---- seoul metro vkt vs fuel 총배출량 2010 vs ref ----
xl = pd.ExcelFile(os.path.join(RAW, "regional_ghg_2025_01_seoul.xlsx"))
def get_total(sheet):
    r = pd.read_excel(xl, sheet, header=None)
    for i in range(6, len(r)):
        if str(r.iat[i,0]).strip() == "총배출량":
            return float(r.iat[i,3])  # 2010
    return None
p("\nSeoul 총배출량 2010 Direct (Gg):")
p("   vkt :", get_total("서울_광역(vkt)"))
p("   fuel:", get_total("서울_광역(연료)"))
ref = pd.read_excel("E:/CarbonBalance/data/processed/metro_emissions_removals_net_by_fuel.xlsx")
rsum = ref[(ref["광역시도"]=="서울") & (ref["지표"]=="총배출량") & (ref["연도"]==2010) & (ref["배출 구분"]=="직접")]["값"].sum()
p("   ref(fuel,직접 sum over fuels):", rsum)
# also Indirect total
p("\nSeoul 총배출량/간접 — ref 간접 sum 2010:",
  ref[(ref["광역시도"]=="서울") & (ref["지표"]=="총배출량") & (ref["연도"]==2010) & (ref["배출 구분"]=="간접")]["값"].sum())

with open(OUT, "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines))
print("WROTE", OUT)
