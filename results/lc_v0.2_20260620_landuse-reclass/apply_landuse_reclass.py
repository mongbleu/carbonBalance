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
from pathlib import Path
import pandas as pd

OUT = Path("E:/Yuujeong/CarbonBalance/data/processed/landcover")
LEVELS = ["sido", "sigungu", "emd", "dongri"]
YEARS = ["2022", "2023"]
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
        lng.to_csv(OUT / f"lc_landuse_{lvl}_{yr}.csv", index=False, encoding="utf-8-sig")

        # wide (VALUE_<class> columns)
        wide = (df.groupby(admin + ["value_col"], observed=True)["area_ha"].sum()
                  .unstack("value_col", fill_value=0.0).reset_index())
        for v in val_order:
            if v not in wide.columns:
                wide[v] = 0.0
        wide["area_ha_total"] = wide[val_order].sum(axis=1)
        wide = wide[admin + val_order + ["area_ha_total"]]
        wide.to_csv(OUT / f"lc_landuse_{lvl}_{yr}_wide.csv", index=False, encoding="utf-8-sig")
        print(f"{lvl} {yr}: {len(df):,} L3 rows -> long {len(lng):,} | "
              f"wide {len(wide):,} units × {len(val_order)} classes")

# quick check: sido 2023 wide totals reconcile
w = pd.read_csv(OUT / "lc_landuse_sido_2023_wide.csv")
print(f"\n[check] sido 2023 wide Σ area_ha_total = {w['area_ha_total'].sum():,.0f} ha "
      f"(should ≈ 10,020,763)")
print("columns:", list(w.columns))
