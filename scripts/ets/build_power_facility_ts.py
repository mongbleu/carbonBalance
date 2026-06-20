# -*- coding: utf-8 -*-
"""E2/E4 (sector ④발전) — materialize the large-facility PRODUCTION dataset from EPSIS.

Per 대형사업장_배출생산량_수집가공설계_v1.md: sector ④발전's physical production anchor
is EPSIS 발전(기)별 발전량 (design §1, E2). We already preprocessed EPSIS to plant level
(scripts/preprocess/elec_stage2.py → data/processed/second/Elec_points-2019_2024.csv),
with GIR admin codes + coords. This script lifts that into the ets_assoc facility schema
(design §4), producing a completed, saved large-facility production time-series — without
waiting on the ETS verified-emissions endpoint (that fills tCO2 later; flag=missing_emis).

Inputs:
  data/processed/second/Elec_points-2019_2024.csv  (plant × year × fuel_block, fossil MWh)
  data/raw/others/ets_assoc/processed/master_facilities.csv  (seed; ④발전 placeholder row)
Outputs (data/raw/others/ets_assoc/processed/):
  facility_emissions_production_ts.csv   (filled for ④발전 power facilities)
  master_facilities.csv                  (POW aggregate row → real plants w/ coords+codes)
"""
from __future__ import annotations
import glob
import re
import sys
from pathlib import Path

import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

SECOND = Path("data/processed/second")
PROC = Path("data/raw/others/ets_assoc/processed")
KSIC_POWER = "35111"   # 화력 발전업 (대표)

_pts = sorted(glob.glob(str(SECOND / "Elec_points-*.csv")))
if not _pts:
    raise SystemExit("Elec_points not found — run elec_stage2.py first.")


def _span(p):
    m = re.findall(r"(20\d\d)", Path(p).name)
    return (int(m[0]), int(m[-1])) if len(m) >= 2 else (9999, 0)


PTS_PATH = max(_pts, key=lambda p: _span(p)[1] - _span(p)[0])
START, END = _span(PTS_PATH)


def main():
    PROC.mkdir(parents=True, exist_ok=True)
    pts = pd.read_csv(PTS_PATH, dtype={"CTPRVN_CD": str, "SIG_CD": str})

    # plant × year fossil production (sum across fuel blocks)
    py = (pts.groupby(["plant", "year"], as_index=False)
          .agg(production_fossil_mwh=("production_fossil_mwh", "sum")))

    # one row per plant for master attrs (dominant company + admin + coords)
    attr = (pts.sort_values("production_fossil_mwh", ascending=False)
            .drop_duplicates("plant")
            .set_index("plant")[["company", "province_name", "municipality_name",
                                  "CTPRVN_CD", "SIG_CD", "lon", "lat", "coord_source"]])

    plants = sorted(py.plant.unique())
    fid = {p: f"POW{ i+1:02d}" for i, p in enumerate(plants)}

    # ---- master rows for power facilities -----------------------------------
    mrows = []
    for p in plants:
        a = attr.loc[p]
        mrows.append({
            "facility_id": fid[p], "변수": "④발전", "업체명": a.company,
            "사업장명": p, "대표KSIC": KSIC_POWER,
            "시도": a.province_name, "시군구": a.municipality_name,
            "CTPRVN_CD": a.CTPRVN_CD, "SIG_CD": a.SIG_CD, "주소": None,
            "lon": a.lon, "lat": a.lat,
            "crs": "EPSG:4326 (lon/lat); GIR codes via EPSG:5179 sjoin",
            "source": f"EPSIS 회사별 발전량 (5_Electricity_EPSIS_{START}_{END})",
            "dedup_key": f"{a.company}|{a.municipality_name}",
            "note": f"fossil generation; coord_source={a.coord_source}",
        })
    mpow = pd.DataFrame(mrows)

    # merge into existing master: keep non-④발전 seed rows, drop POW aggregate
    mpath = PROC / "master_facilities.csv"
    base = pd.read_csv(mpath)
    base = base[base["변수"] != "④발전"]
    master = pd.concat([base, mpow], ignore_index=True)
    master.to_csv(mpath, index=False, encoding="utf-8-sig")

    # ---- production time-series (design §4 schema) --------------------------
    ts = py.copy()
    ts["facility_id"] = ts.plant.map(fid)
    ts = ts.rename(columns={"year": "연도", "production_fossil_mwh": "생산량"})
    ts["tCO2_verified"] = pd.NA
    ts["tCO2_source"] = pd.NA
    ts["생산단위"] = "MWh"
    ts["생산_source"] = "EPSIS 회사별 발전량"
    ts["implied_EF"] = pd.NA
    ts["vintage"] = pd.NA
    ts["allocation_method"] = "direct"   # plant = site (1:1)
    ts["flag"] = "missing_emis"          # production present; ETS verified tCO2 pending
    ts = ts[["facility_id", "연도", "tCO2_verified", "tCO2_source", "생산량",
             "생산단위", "생산_source", "implied_EF", "vintage",
             "allocation_method", "flag"]].sort_values(["facility_id", "연도"])

    tpath = PROC / "facility_emissions_production_ts.csv"
    ts.to_csv(tpath, index=False, encoding="utf-8-sig")

    print("=" * 72)
    print("E2/E4 sector ④발전 — large-facility PRODUCTION dataset materialized")
    print("=" * 72)
    print(f"  source: {PTS_PATH}")
    print(f"  -> {tpath}")
    print(f"     rows={len(ts)}  facilities={ts.facility_id.nunique()}  연도={START}-{END}")
    print(f"     생산단위=MWh  allocation_method=direct  flag=missing_emis (tCO2 pending ETS)")
    print(f"  -> {mpath}")
    print(f"     master rows={len(master)} (steel {sum(master['변수']=='①철강')}, "
          f"cement {sum(master['변수']=='③시멘트')}, chem {sum(master['변수']=='②화학·정유')}, "
          f"power {sum(master['변수']=='④발전')})")
    print(f"  power facilities with coords: {mpow.lon.notna().sum()}/{len(mpow)}")
    for y in range(START, END + 1):
        s = ts[ts['연도'] == y]
        if len(s):
            print(f"   [{y}] facilities={s.facility_id.nunique():3d}  "
                  f"Σ생산량={s['생산량'].sum()/1e6:7.1f} TWh (fossil)")


if __name__ == "__main__":
    main()
