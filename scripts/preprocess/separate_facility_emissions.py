# -*- coding: utf-8 -*-
"""Separate K-ETS 명세서 emissions to FACILITY level as far as the data allows, and flag
every row whose facility location is NOT accurate (company aggregates, weak geocodes).

DATA REALITY (ets_statement_ts_2015_2024):
  - 사업장(site) rows ARE facility-level (individual workplaces). ~933 entities, ~14 Mt.
  - 업체(company) rows are COMPANY TOTALS with NO site breakdown reported. ~438 entities but
    ~507 Mt (≈90% of national K-ETS). These multi-site firms (발전사·정유·철강·반도체…) cannot be
    split to facilities from this dataset → their HQ-geocoded coordinate is NOT the emitting site.
  => "separate as much as possible" = keep 사업장 as facilities; for 업체 keep the company total
     but FLAG it as company_aggregate (not facility-resolved). No fabricated facility splits.

INPUT  data/raw/others/ets_assoc/processed/{ets_facility_master, ets_facility_emissions_ts}.csv
OUTPUT
  ets_facility_emissions.csv     per (entity, year): level(facility/company_aggregate) + flag
  ets_company_inspection.csv     one row / company: designation·총배출·해소수준·geocode품질·flag
                                 (정확도 낮은 행은 flag 유지 — 사용자 수작업 검토용; sorted by ghg)

Run:  python scripts/preprocess/separate_facility_emissions.py
"""
import sys
from pathlib import Path
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P = Path("E:/Yuujeong/CarbonBalance/data/raw/others/ets_assoc/processed")
OUT_FAC = P / "ets_facility_emissions.csv"
OUT_INSP = P / "ets_company_inspection.csv"


def geocode_flags(r):
    f = []
    src = str(r.get("coord_source", ""))
    nm = pd.to_numeric(pd.Series([r.get("name_match")]), errors="coerce").iloc[0]
    if src == "no_match" or str(r.get("lon", "")) in ("", "nan"):
        f.append("no_coord")
    elif src == "kakao_lowconf" or (pd.notna(nm) and nm < 0.6):
        f.append("low_geocode_conf")
    if str(r.get("SIG_CD", "")) in ("", "nan", "None"):
        if "no_coord" not in f:
            f.append("no_시군구")
    return f


def main():
    m = pd.read_csv(P / "ets_facility_master.csv", dtype=str)
    ts = pd.read_csv(P / "ets_facility_emissions_ts.csv", dtype=str)
    ts["ghg"] = pd.to_numeric(ts["ghg_emissions"], errors="coerce")

    # entity facility-resolution level (from designation pattern) — for the master/inspection
    def level_of(d):
        d = str(d)
        if "사업장" in d:
            return "facility"          # has site-level reporting -> facility-resolved
        return "company_aggregate"     # 업체-only -> company total, NOT facility-resolved
    m["level"] = m["designations"].map(level_of)

    gi = m.set_index("entity_id")
    # ---- per-row flag on the master ----
    def row_flag(r):
        f = []
        if r["level"] == "company_aggregate":
            f.append("company_aggregate")          # 업체 총량: 시설 미분리, 좌표=본사 근사
        f += geocode_flags(r)
        return ";".join(f)
    m["flag"] = m.apply(row_flag, axis=1)
    m["accurate"] = (m["flag"] == "")              # blank flag = trustworthy facility coordinate

    # ---- facility-level emissions (per ROW, no double-count) ----
    # level is per-row (by that row's designation). Where an (entity,year) has site rows, drop
    # the redundant 업체 company-total for that year (the sites ARE the breakdown).
    ts["level"] = ts["designation"].map({"사업장": "facility", "업체": "company_aggregate"})
    has_site = set(map(tuple, ts.loc[ts["designation"] == "사업장", ["entity_id", "year"]].values))
    keep = ts.apply(lambda r: r["designation"] == "사업장"
                    or (r["entity_id"], r["year"]) not in has_site, axis=1)
    fac = ts[keep].copy()
    for c in ["lon", "lat", "CTPRVN_CD", "SIG_CD", "SIG_KOR_NM", "name_match", "coord_source",
              "matched_place", "address"]:
        fac[c] = fac["entity_id"].map(gi[c]) if c in gi.columns else ""
    # per-row flag (company_aggregate only on 업체 rows) + geocode flags from master
    base_geoflag = m.set_index("entity_id").apply(lambda r: ";".join(geocode_flags(r)), axis=1)
    fac["flag"] = fac.apply(
        lambda r: ";".join(([("company_aggregate")] if r["level"] == "company_aggregate" else [])
                           + ([base_geoflag.get(r["entity_id"])] if base_geoflag.get(r["entity_id"]) else [])),
        axis=1)
    fac = fac.rename(columns={"entity_raw": "facility_name"})
    fac["parent_company"] = fac["entity_id"].map(gi["entity"])
    fac = fac[["entity_id", "facility_name", "parent_company", "designation", "level", "year",
               "sector", "industry", "ghg_emissions", "energy_use", "lon", "lat",
               "CTPRVN_CD", "SIG_CD", "SIG_KOR_NM", "matched_place", "address",
               "name_match", "coord_source", "flag"]]
    fac.to_csv(OUT_FAC, index=False, encoding="utf-8-sig")

    # ---- write back enriched master ----
    m.to_csv(P / "ets_facility_master.csv", index=False, encoding="utf-8-sig")

    # ---- company inspection (one row / company, sorted by latest ghg) ----
    insp = m[["entity_id", "entity", "designations", "level", "industry", "sector",
              "year_first", "year_last", "n_years", "year_latest", "ghg_latest",
              "matched_place", "SIG_KOR_NM", "name_match", "coord_source", "flag", "accurate"]].copy()
    insp["ghg_latest_n"] = pd.to_numeric(insp["ghg_latest"], errors="coerce").fillna(0)
    insp = insp.sort_values("ghg_latest_n", ascending=False).drop(columns="ghg_latest_n")
    insp.to_csv(OUT_INSP, index=False, encoding="utf-8-sig")

    # ---- report ----
    nfac = (m["level"] == "facility").sum()
    nagg = (m["level"] == "company_aggregate").sum()
    g = pd.to_numeric(m["ghg_latest"], errors="coerce").fillna(0)
    gfac = g[m["level"] == "facility"].sum() / 1e6
    gagg = g[m["level"] == "company_aggregate"].sum() / 1e6
    print(f"=== facility separation ===")
    print(f"  facility-resolved (사업장 보유): {nfac} entities, {gfac:,.1f} Mt latest")
    print(f"  company_aggregate (업체-only, NOT facility): {nagg} entities, {gagg:,.1f} Mt latest")
    print(f"  flagged rows (any inaccuracy): {(m['flag']!='').sum()}/{len(m)} "
          f"({(m['flag']!='').mean()*100:.0f}%); accurate(blank flag): {m['accurate'].sum()}")
    print(f"\n=== flag breakdown ===")
    fl = m["flag"].str.split(";").explode().replace("", pd.NA).dropna().value_counts()
    print(fl.to_string())
    print(f"\n=== TOP 15 company_aggregates by latest ghg (need manual facility breakdown) ===")
    top = insp[insp.level == "company_aggregate"].head(15)
    for _, r in top.iterrows():
        print(f"  {pd.to_numeric(pd.Series([r.ghg_latest]),errors='coerce').iloc[0]:>12,.0f} t  "
              f"{str(r.entity)[:26]:<26} {str(r.SIG_KOR_NM):<8} flag={r.flag}")
    print(f"\nwrote {OUT_FAC.name} ({len(fac):,} rows), {OUT_INSP.name} ({len(insp):,} companies)")


if __name__ == "__main__":
    main()
