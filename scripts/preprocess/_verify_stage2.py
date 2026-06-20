# -*- coding: utf-8 -*-
"""Verify Stage 2 outputs: per-year reconciliation across scales, no row duplication,
key formats, and the coord_source / join provenance."""
import pandas as pd

OUT = "scripts/preprocess/_verify_stage2.txt"
lines=[]
def p(*a): lines.append(" ".join(str(x) for x in a))

S="data/processed/second/"
metro = pd.read_csv(S+"Elec_Municipal-2022_2024.csv", dtype={"CTPRVN_CD":str})
basic = pd.read_csv(S+"Elec_Basic-2022_2024.csv", dtype={"CTPRVN_CD":str,"SIG_CD":str})
emd = pd.read_csv(S+"Elec_EMD-2022_2024.csv", dtype={"DR_CD":str,"SIG_CD":str,"CTPRVN_CD":str})
li = pd.read_csv(S+"Elec_LI-2022_2024.csv", dtype={"DR_CD":str,"SIG_CD":str,"CTPRVN_CD":str})
pts = pd.read_csv(S+"Elec_points-2022_2024.csv", dtype={"CTPRVN_CD":str,"SIG_CD":str})

p("=== row/col ===")
for nm,d in [("metro",metro),("basic",basic),("emd",emd),("li",li),("points",pts)]:
    p(f"  {nm}: rows={len(d)} cols={list(d.columns)}")

p("\n=== key format checks ===")
p("  metro CTPRVN_CD sample:", list(metro.CTPRVN_CD.unique())[:5], "len2 all?",
  metro.CTPRVN_CD.str.len().eq(2).all())
p("  basic SIG_CD sample:", list(basic.SIG_CD.unique())[:5], "len5 all?",
  basic.SIG_CD.str.len().eq(5).all())
p("  emd DR_CD sample:", list(emd.DR_CD.unique())[:3], "len10 all?",
  emd.DR_CD.str.len().eq(10).all())

p("\n=== per-year reconciliation (TWh) ===")
for y in [2022,2023,2024]:
    m = metro[metro.year==y].total_production_fossil_mwh.sum()/1e6
    b = basic[basic.year==y].total_production_fossil_mwh.sum()/1e6
    e = emd[emd.year==y].total_production_fossil_mwh.sum()/1e6
    l = li[li.year==y].total_production_fossil_mwh.sum()/1e6
    pt= pts[pts.year==y].production_fossil_mwh.sum()/1e6
    p(f"  [{y}] metro={m:.1f}  basic={b:.1f}  (metro==basic? {abs(m-b)<0.01})  "
      f"emd+li={e+l:.1f}  points(joined)={pt:.1f}")

p("\n=== duplication check: any (plant,year) appearing >1 in points? ===")
dup = pts.groupby(["plant","year"]).size()
p("  max count per (plant,year):", int(dup.max()), " -> ", "OK no dup" if dup.max()==1 else "DUPLICATES!")
p("  n distinct plants in points:", pts.plant.nunique())

p("\n=== coord_source / where the big plants landed ===")
big = pts.sort_values("production_fossil_mwh", ascending=False).head(12)
for _,r in big.iterrows():
    p(f"  {r['plant']:14} {int(r['year'])} {r['production_fossil_mwh']/1e6:6.2f}TWh "
      f"-> {r.get('province_name','?')} / {r.get('municipality_name','?')} "
      f"src={r.get('coord_source','?')}")

p("\n=== top municipalities (basic) by fossil TWh, 2022 ===")
b22 = basic[basic.year==2022].sort_values("total_production_fossil_mwh", ascending=False).head(10)
for _,r in b22.iterrows():
    p(f"  {r.SIG_CD} {r.municipality_name:10} {r.total_production_fossil_mwh/1e6:6.2f} TWh "
      f"n_plants={r.n_plants}")

with open(OUT,"w",encoding="utf-8") as fh: fh.write("\n".join(lines))
print("wrote", OUT)
