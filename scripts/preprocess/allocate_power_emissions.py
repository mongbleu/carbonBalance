# -*- coding: utf-8 -*-
"""Allocate K-ETS POWER-sector COMPANY emissions to individual POWER PLANTS by generation.

PROBLEM  ETS 명세서 reports power emissions at the 업체(company) level (5 public GenCos +
  private gens), NOT per plant — so the company-aggregate coordinate is the HQ, not the
  emitting plant. We have plant-level coordinates (POW, master_facilities) and plant-level
  GENERATION (EPSIS, Elec_points: production_fossil_mwh) for 48–54 plants.

DECISION / METHOD (record precisely)
  For each ETS power company c and year y, distribute its reported emission E[c,y] across its
  plants p in proportion to each plant's annual FOSSIL-fuel electricity generation G[p,y]:

        Emission[p,y] = E[c,y] · G[p,y] / Σ_{p∈c} G[p,y]

  - **Generation basis = FOSSIL generation only** (`production_fossil_mwh`, EPSIS). Nuclear /
    hydro / renewable generation is excluded — it produces no combustion CO₂, so emissions must
    not be allocated to it. Pumped-storage / non-plant tokens already excluded upstream.
  - **Company→plant mapping**:
      · Public utilities (5 GenCos + KEPCO): EXACT operator match (ETS company name ↔ EPSIS
        company), each company's plant set taken from EPSIS.
      · Private gens (EPSIS lumps as "타사 Others"): EXPLICIT name crosswalk below; single-plant
        gens get 100% of the company emission, multi-plant split by generation. Uncertain
        mappings carry flag `verify_mapping`.
  - **Years**: EPSIS generation covers 2019–2024. For ETS years 2015–2018 (no generation), the
    company's NEAREST available generation-year share (2019) is used as a proxy → flag
    `gen_share_proxy_pre2019`. (Plant set/shares are fairly stable for these fleets.)
  - **Conservation**: shares sum to 1 → Σ_p Emission[p,y] = E[c,y] exactly (company total
    preserved; no emission created or lost). Verified per company-year.

ASSUMPTION / LIMITATION (flagged, not hidden)
  ⚠ Emissions ∝ fossil generation assumes a ~uniform emission intensity (tCO₂/MWh_fossil) across
  a company's plants. It does NOT correct for fuel mix — a coal plant emits ~2× per MWh of an LNG
  plant, so for a mixed coal+LNG company this OVER-allocates to LNG plants and UNDER to coal.
  A fuel-weighted refinement (Σ G[p,fuel]·EF[fuel]) is possible from EPSIS fuel_type but adds
  EF assumptions; left as an option. Each allocated row is flagged `alloc=fossil_gen_share`.
  Companies with no fossil POW plant (e.g. 한수원, district-heating CHPs not in POW) are NOT
  allocated and stay company_aggregate (flag `power_unallocated`).

INPUT  ets_facility_master.csv, ets_facility_emissions_ts.csv, Elec_points-2019_2024.csv
OUTPUT data/raw/others/ets_assoc/processed/
         ets_power_plant_emissions.csv        per (company, plant, year): allocated emission + flag
         ets_power_allocation_crosswalk.csv   company→plant mapping actually used (audit)
Run:  python scripts/preprocess/allocate_power_emissions.py
"""
import re
import sys
from pathlib import Path
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P = Path("E:/Yuujeong/CarbonBalance/data/raw/others/ets_assoc/processed")
ELEC = Path("E:/Yuujeong/CarbonBalance/data/processed/second/Elec_points-2019_2024.csv")
OUT = P / "ets_power_plant_emissions.csv"
XW = P / "ets_power_allocation_crosswalk.csv"

# private gen ETS-company -> POW/EPSIS plant name(s). confident unless marked verify.
PRIVATE_XWALK = {
    "고성그린파워 주식회사": ["고성"],
    "동두천드림파워": ["동두천복합"],
    "(주)지에스동해전력": ["북평화력"],
    "씨지앤율촌전력 주식회사": ["율촌복합"],
    "신평택발전(주)": ["신평택복합"],
    "포천파워(주)": ["포천복합"],
    "(주)에스파워": ["안산복합"],
    "파주에너지서비스": ["파주문산복합"],
    "지에스이피에스": ["당진복합"],                      # GS EPS = 당진
}
PRIVATE_XWALK_VERIFY = {                                  # plausible but not certain -> flag
    "평택에너지앤파워주식회사": ["오성복합"],
    "포천민자발전 주식회사": ["포천천연복합"],
    "주식회사 포스코인터내셔널": ["광양복합", "포스코에너지복합"],
}


def norm(s):
    return re.sub(r"주식회사|\(주\)|㈜|\s+|KOMIPO|KOSPO|KOWEPO|KEWESPO|KOSEPCO|KEPCO", "",
                  str(s)).lower()


def main():
    elec = pd.read_csv(ELEC, dtype=str)
    elec["g"] = pd.to_numeric(elec["production_fossil_mwh"], errors="coerce").fillna(0.0)
    elec["year"] = elec["year"].astype(int)
    gen_years = sorted(elec["year"].unique())
    PROXY_Y = min(gen_years)                              # 2019

    m = pd.read_csv(P / "ets_facility_master.csv", dtype=str)
    ts = pd.read_csv(P / "ets_facility_emissions_ts.csv", dtype=str)
    ts["ghg"] = pd.to_numeric(ts["ghg_emissions"], errors="coerce")
    ts["year"] = ts["year"].astype(int)

    # power companies = master.sector 전환 & company_aggregate (HQ-level, need splitting)
    powc = m[(m["sector"] == "전환") & (m["level"] == "company_aggregate")].copy()
    e2name = dict(zip(m["entity_id"], m["entity"]))
    name2eid = {v: k for k, v in e2name.items()}

    # EPSIS company normals for public match
    elec["cnorm"] = elec["company"].map(norm)
    pub_companies = elec[elec["company"] != "타사 Others"]["company"].unique()
    pubnorm = {norm(c): c for c in pub_companies}

    rows, xwrows = [], []
    for _, c in powc.iterrows():
        eid, ename = c["entity_id"], c["entity"]
        cn = norm(ename)
        plants_df = None; method = None
        if cn in pubnorm:                                # public utility, operator-matched
            plants_df = elec[elec["company"] == pubnorm[cn]]
            method = "operator_match"
        elif ename in PRIVATE_XWALK or ename in PRIVATE_XWALK_VERIFY:
            verify = ename in PRIVATE_XWALK_VERIFY
            names = (PRIVATE_XWALK if not verify else PRIVATE_XWALK_VERIFY)[ename]
            plants_df = elec[elec["plant"].isin(names) & (elec["company"] == "타사 Others")]
            method = "name_match" + ("(verify)" if verify else "")
        if plants_df is None or plants_df.empty:
            xwrows.append({"entity_id": eid, "company": ename, "method": "UNALLOCATED",
                           "plants": "", "note": "no fossil POW plant matched"})
            continue
        plant_set = sorted(plants_df["plant"].unique())
        xwrows.append({"entity_id": eid, "company": ename, "method": method,
                       "plants": ";".join(plant_set), "n_plant": len(plant_set)})
        # company total per year (dedup name-variant duplicates -> one 업체 value per year)
        emis = (ts[(ts["entity_id"] == eid) & (ts["designation"] == "업체")]
                .groupby("year", as_index=False)["ghg"].max())
        for _, er in emis.iterrows():
            y, E = int(er["year"]), er["ghg"]
            if pd.isna(E):
                continue
            gy = y if y in gen_years else PROXY_Y
            gsub = plants_df[plants_df["year"] == gy]
            tot = gsub["g"].sum()
            if tot <= 0:                                  # plants exist but 0 fossil gen that yr
                gsub = plants_df[plants_df["year"] == PROXY_Y]; tot = gsub["g"].sum()
                gy = PROXY_Y
            if tot <= 0:
                continue
            for _, pr in gsub.iterrows():
                share = pr["g"] / tot
                fl = ["alloc=fossil_gen_share", method]
                if y not in gen_years:
                    fl.append("gen_share_proxy_pre2019")
                rows.append({
                    "entity_id": eid, "company": ename, "plant": pr["plant"],
                    "year": y, "fuel_block": pr.get("fuel_block", ""),
                    "company_ghg": round(E, 1), "gen_year_used": gy,
                    "fossil_gen_mwh": round(pr["g"], 1), "gen_share": round(share, 4),
                    "allocated_ghg": round(E * share, 1),
                    "lon": pr.get("lon", ""), "lat": pr.get("lat", ""),
                    "CTPRVN_CD": pr.get("CTPRVN_CD", ""), "SIG_CD": pr.get("SIG_CD", ""),
                    "municipality": pr.get("municipality_name", ""),
                    "flag": ";".join(fl)})

    out = pd.DataFrame(rows)
    out.to_csv(OUT, index=False, encoding="utf-8-sig")
    pd.DataFrame(xwrows).to_csv(XW, index=False, encoding="utf-8-sig")

    # ---- integrated facility-resolved table: replace allocated power aggregates w/ plant rows ----
    fe = pd.read_csv(P / "ets_facility_emissions.csv", dtype=str)
    alloc_ids = set(out["entity_id"]) if len(out) else set()
    drop = (fe["entity_id"].isin(alloc_ids)) & (fe["level"] == "company_aggregate")
    kept = fe[~drop].copy()
    add = out.assign(
        facility_name=out["company"] + " · " + out["plant"], parent_company=out["company"],
        designation="업체→plant", level="plant_allocated", sector="전환", industry="",
        ghg_emissions=out["allocated_ghg"], energy_use="", SIG_KOR_NM=out["municipality"],
        matched_place=out["plant"], address="", name_match="", coord_source="EPSIS_plant"
    )[["entity_id", "facility_name", "parent_company", "designation", "level", "year", "sector",
       "industry", "ghg_emissions", "energy_use", "lon", "lat", "CTPRVN_CD", "SIG_CD",
       "SIG_KOR_NM", "matched_place", "address", "name_match", "coord_source", "flag"]]
    integ = pd.concat([kept, add], ignore_index=True)
    integ.to_csv(P / "ets_facility_emissions_allocated.csv", index=False, encoding="utf-8-sig")

    # ---- report + conservation check ----
    alloc_c = set(out["entity_id"]) if len(out) else set()
    tot_pow = pd.to_numeric(powc["ghg_latest"], errors="coerce").fillna(0).sum() / 1e6
    tot_alloc = pd.to_numeric(powc[powc.entity_id.isin(alloc_c)]["ghg_latest"],
                              errors="coerce").fillna(0).sum() / 1e6
    print(f"=== power allocation ===")
    print(f"  power company_aggregates (전환): {len(powc)} companies, {tot_pow:,.1f} Mt latest")
    print(f"  ALLOCATED to plants: {len(alloc_c)} companies -> {out['plant'].nunique()} plants, "
          f"{tot_alloc:,.1f} Mt ({tot_alloc/tot_pow*100:.0f}% of power); "
          f"unallocated {len(powc)-len(alloc_c)} companies")
    # conservation per company-year
    if len(out):
        chk = out.groupby(["entity_id", "year"]).apply(
            lambda d: abs(d["allocated_ghg"].sum() - d["company_ghg"].iloc[0])).max()
        print(f"  conservation: max |Σplant − company| over all company-years = {chk:,.1f} t (≈0 ok)")
    print(f"\n=== allocation crosswalk ===")
    xw = pd.DataFrame(xwrows)
    for meth, sub in xw.groupby("method"):
        print(f"  [{meth}] {len(sub)}: " + ", ".join(f"{r.company[:14]}→{r.plants[:28]}"
              for _, r in sub.head(8).iterrows()))
    print(f"\n=== 2024 plant-level allocated emissions (top 12) ===")
    if len(out):
        t = out[out.year == 2024].sort_values("allocated_ghg", ascending=False)
        for _, r in t.head(12).iterrows():
            print(f"  {r.allocated_ghg:>12,.0f} t  {r.company[:14]:<14} / {r.plant:<10} "
                  f"{r.municipality:<7} ({r.gen_share*100:.0f}% gen) {r.flag.split(';')[-1]}")
    print(f"\nwrote {OUT.name} ({len(out):,} rows), {XW.name}")


if __name__ == "__main__":
    main()
