"""Apply landuse_reclass.csv to the 세분류 area tables → reclassified land-use area
by the user's 9 final classes, at all admin levels × both years.

INPUT  (the "first" data — by 세분류 L3):
  data/processed/landcover/lc_area_{sido,sigungu,emd,dongri}_{2022,2023}.csv
MAP    data/processed/landcover/landuse_reclass.csv  (L3_CODE -> reclass_en, value_col)
OUTPUT (the "second" data — by final class):
  lc_landuse_{level}_{year}.csv         long:  admin keys | landuse | area_ha
  lc_landuse_{level}_{year}_wide.csv    wide:  admin keys | VALUE_<class>... | area_ha_total
                                              (model-ready, like old *_input_before.csv)

Run:  python scripts/landcover/apply_landuse_reclass.py
"""
import sys
from pathlib import Path
import pandas as pd

OUT = Path("E:/Yuujeong/CarbonBalance/data/processed/landcover")   # first-stage inputs + reclass map
SECOND = Path("E:/Yuujeong/CarbonBalance/data/processed/second")    # second-stage outputs (house style)
SECOND.mkdir(parents=True, exist_ok=True)
LEVELS = ["sido", "sigungu", "emd", "dongri"]
# second/ house naming: <Source>_<Scale>-<year>  (Municipal=광역, Basic=기초, EMD/Dongri=세분)
SCALE = {"sido": "Municipal", "sigungu": "Basic", "emd": "EMD", "dongri": "Dongri"}
# years = CLI args if given, else every year with a first-stage lc_area_sido_*.csv present
YEARS = sys.argv[1:] or sorted(
    p.stem.replace("lc_area_sido_", "") for p in OUT.glob("lc_area_sido_*.csv")
    if "_TEST" not in p.stem)
META = {"L1_CODE", "L1_NAME", "L2_CODE", "L3_CODE", "L3_NAME", "area_ha"}  # non-admin cols
CLASS_ORDER = ["urban area", "Port", "Railroad", "Road",
               "Environmental treatment facility", "rice paddy", "ranch and farm",
               "forest", "other"]

rc = pd.read_csv(OUT / "landuse_reclass.csv", dtype={"L3_CODE": str})
code2cls = dict(zip(rc["L3_CODE"], rc["reclass_en"]))
code2val = dict(zip(rc["L3_CODE"], rc["value_col"]))
val_order = [rc.loc[rc["reclass_en"] == c, "value_col"].iloc[0] for c in CLASS_ORDER]

for lvl in LEVELS:
    for yr in YEARS:
        src = OUT / f"lc_area_{lvl}_{yr}.csv"
        df = pd.read_csv(src, dtype=str)
        df["area_ha"] = df["area_ha"].astype(float)
        admin = [c for c in df.columns if c not in META]
        df["landuse"] = df["L3_CODE"].map(code2cls).fillna("other")
        df["value_col"] = df["L3_CODE"].map(code2val).fillna("VALUE_other")

        # long
        lng = (df.groupby(admin + ["landuse"], observed=True)["area_ha"].sum()
                 .reset_index())
        lng["landuse"] = pd.Categorical(lng["landuse"], CLASS_ORDER, ordered=True)
        lng = lng.sort_values(admin + ["landuse"])
        lng.to_csv(SECOND / f"Landuse_{SCALE[lvl]}-{yr}.csv", index=False, encoding="utf-8-sig")

        # wide (VALUE_<class> columns)
        wide = (df.groupby(admin + ["value_col"], observed=True)["area_ha"].sum()
                  .unstack("value_col", fill_value=0.0).reset_index())
        for v in val_order:
            if v not in wide.columns:
                wide[v] = 0.0
        wide["area_ha_total"] = wide[val_order].sum(axis=1)
        wide = wide[admin + val_order + ["area_ha_total"]]
        wide.to_csv(SECOND / f"Landuse_{SCALE[lvl]}-{yr}_wide.csv", index=False, encoding="utf-8-sig")
        print(f"{lvl} {yr} -> second/Landuse_{SCALE[lvl]}-{yr}{{,_wide}}.csv : "
              f"long {len(lng):,} | wide {len(wide):,} units × {len(val_order)} classes")

# quick check: 광역(Municipal) latest-year wide totals reconcile
yr_chk = YEARS[-1]
w = pd.read_csv(SECOND / f"Landuse_Municipal-{yr_chk}_wide.csv")
print(f"\n[check] Municipal {yr_chk} wide Σ area_ha_total = {w['area_ha_total'].sum():,.0f} ha")
print("columns:", list(w.columns))
