# -*- coding: utf-8 -*-
"""List the distinct FOSSIL plant_clean values (real plants only) that Stage 2 must
geocode, with the companies & years they appear in and their summed fossil MWh."""
import pandas as pd

df = pd.read_csv("data/processed/first/5_Electricity_EPSIS_2022_2024_production.csv")
OUT = "scripts/preprocess/_inspect_plants.txt"
lines=[]
def p(*a): lines.append(" ".join(str(x) for x in a))

foss = df[(df.is_fossil) & (~df.is_subtotal) & (~df.is_aggregate_company)
          & (~df.is_nonplant_token)].copy()
p("distinct fossil real-plant plant_clean values:", foss.plant_clean.nunique())
agg = (foss.groupby("plant_clean")
       .agg(mwh=("generation_mwh","sum"),
            years=("year", lambda s: sorted(set(s))),
            blocks=("fuel_block", lambda s: sorted(set(s))),
            companies=("company", lambda s: sorted(set(c.split()[0] for c in s))))
       .sort_values("mwh", ascending=False))
for name, r in agg.iterrows():
    p(f"  {name!r:18} mwh={r.mwh/1e6:8.2f}TWh blocks={r.blocks} yrs={r.years} co={r.companies}")

# also: fossil rows in 타사 Others (no plant detail -> the coverage gap)
others = df[(df.is_fossil) & (df.company.str.contains("타사|Others"))]
p("\n타사 Others fossil rows (these are 계 subtotals -> no plant detail):")
oa = others.groupby(["year","fuel_block"]).generation_mwh.sum().reset_index()
for _, r in oa.iterrows():
    p(f"   {int(r.year)} {r.fuel_block:14} {r.generation_mwh/1e6:8.2f} TWh")

with open(OUT,"w",encoding="utf-8") as fh: fh.write("\n".join(lines))
print("wrote", OUT)
