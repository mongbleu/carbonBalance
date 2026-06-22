# -*- coding: utf-8 -*-
"""Phase A.2 — UNIFY all ETS emissions into one site-level table: factory sites (산업) +
power plants (전환) + honest company-aggregate residual. The capstone for "discover all the
real sites' addresses" — every ETS entity-year is placed at real sites where discoverable,
else flagged company_aggregate (HQ-approx).

INPUTS
  ets_factory_allocated_ts.csv   # 산업: 635 companies area/capacity-anchored to 1,559 factory sites
  ets_power_plant_emissions.csv  # 전환: 16 GenCos -> 47 EPSIS fossil plants (v0.3, already SIG-resolved)
  ets_statement_ts_2015_2024.csv # company tCO2 per entity-year (for residual)
  ets_facility_master.csv        # master placement (SIG/lon/lat) for residual aggregates

OUTPUT
  ets_site_emissions_ts.csv      # entity×site×year, site_type ∈ {factory, power, company_aggregate}
  validation/ets_site_coverage_report.txt

Conservation: Σ_site tCO2 (all types) == total ETS company tCO2 (per entity-year), exact.
Run:  source scripts/landcover/_env.sh; "$GEOPY" scripts/preprocess/build_ets_site_emissions.py
"""
from __future__ import annotations
import re, sys, time
from pathlib import Path
import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

REPO = Path("E:/Yuujeong/CarbonBalance")
ETS = REPO / "data/raw/others/ets_assoc"
FACT = ETS / "processed/ets_factory_allocated_ts.csv"
POW = ETS / "processed/ets_power_plant_emissions.csv"
SRC = ETS / "raw/ets_statement_ts_2015_2024.csv"
MASTER = ETS / "processed/ets_facility_master.csv"
OUT = ETS / "processed/ets_site_emissions_ts.csv"
REPORT = ETS / "validation/ets_site_coverage_report.txt"

rep = []
def log(m):
    s = f"[{time.strftime('%H:%M:%S')}] {m}"; print(s, flush=True); rep.append(s)

def canon(s):
    return re.sub(r"주식회사|유한회사|\(주\)|\(유\)|\(재\)|㈜|\s+", "", str(s or "")).strip().lower()

SCHEMA = ["entity_id", "entity", "year", "site_type", "site_name", "location",
          "SIG_CD", "SIG_KOR_NM", "CTPRVN_CD", "lon", "lat", "tCO2_site", "alloc_method"]

def main():
    t0 = time.time()
    log("=== Phase A.2 — unified ETS site-level emissions (factory + power + residual) ===")

    # ---- 산업: factory sites ----
    fa = pd.read_csv(FACT, dtype=str)
    fa["tCO2_site"] = pd.to_numeric(fa["tCO2_site"], errors="coerce")
    fa_u = pd.DataFrame({
        "entity_id": fa["entity_id"], "entity": fa["entity"], "year": fa["year"],
        "site_type": "factory", "site_name": fa["site_name"], "location": fa["address"],
        "SIG_CD": fa["SIG_CD"], "SIG_KOR_NM": fa["SIG_KOR_NM"], "CTPRVN_CD": fa["CTPRVN_CD"],
        "lon": fa["lon"], "lat": fa["lat"], "tCO2_site": fa["tCO2_site"],
        "alloc_method": fa["alloc_method"]})

    # ---- 전환: power plants (already SIG-resolved in v0.3) ----
    pw = pd.read_csv(POW, dtype=str)
    pw["tCO2_site"] = pd.to_numeric(pw["allocated_ghg"], errors="coerce")
    pw_u = pd.DataFrame({
        "entity_id": pw["entity_id"], "entity": pw["company"], "year": pw["year"],
        "site_type": "power", "site_name": pw["plant"], "location": pw["municipality"],
        "SIG_CD": pw["SIG_CD"].str.zfill(5), "SIG_KOR_NM": pw["municipality"],
        "CTPRVN_CD": pw["CTPRVN_CD"].str.zfill(2), "lon": pw["lon"], "lat": pw["lat"],
        "tCO2_site": pw["tCO2_site"], "alloc_method": "power_fossil_gen_share"})

    site_eids = set(fa_u["entity_id"]) | set(pw_u["entity_id"])

    # ---- residual: company-year tCO2 not site-resolved -> 1 aggregate row at master placement ----
    d = pd.read_csv(SRC, dtype=str)
    d["year"] = d["year"].astype(int)
    d["ghg"] = pd.to_numeric(d["ghg_emissions"], errors="coerce")
    d["canon"] = d["entity"].apply(canon)
    m = pd.read_csv(MASTER, dtype=str)
    canon2id = dict(zip(m["canon"], m["entity_id"]))
    d["entity_id"] = d["canon"].map(canon2id)
    d["rank"] = d["designation"].map({"업체": 0, "사업장": 1}).fillna(2)
    coy = (d.sort_values(["entity_id", "year", "rank"]).groupby(["entity_id", "year"])
             .first().reset_index()[["entity_id", "year", "ghg"]])
    coy["year"] = coy["year"].astype(str)
    mi = m.set_index("entity_id")
    resid = coy[~coy["entity_id"].isin(site_eids) & coy["entity_id"].notna()].copy()
    resid_u = pd.DataFrame({
        "entity_id": resid["entity_id"],
        "entity": resid["entity_id"].map(mi["entity"]),
        "year": resid["year"], "site_type": "company_aggregate",
        "site_name": resid["entity_id"].map(mi["entity"]),
        "location": resid["entity_id"].map(mi["address"]),
        "SIG_CD": resid["entity_id"].map(mi["SIG_CD"]), "SIG_KOR_NM": resid["entity_id"].map(mi["SIG_KOR_NM"]),
        "CTPRVN_CD": resid["entity_id"].map(mi["CTPRVN_CD"]), "lon": resid["entity_id"].map(mi["lon"]),
        "lat": resid["entity_id"].map(mi["lat"]), "tCO2_site": resid["ghg"],
        "alloc_method": "company_aggregate_HQ_approx"})

    site = pd.concat([fa_u, pw_u, resid_u], ignore_index=True)[SCHEMA]
    site["SIG_CD"] = site["SIG_CD"].apply(
        lambda s: str(s).split(".")[0].zfill(5) if pd.notna(s) and str(s) not in ("", "nan") else "")
    site["CTPRVN_CD"] = site["SIG_CD"].map(lambda s: s[:2] if len(s) == 5 else "")
    site.to_csv(OUT, index=False, encoding="utf-8-sig")
    log(f"wrote unified site table: {len(site):,} rows "
        f"(factory {len(fa_u):,} / power {len(pw_u):,} / aggregate {len(resid_u):,})")

    # ---- conservation: Σ all sites == total ETS company tCO2 per entity-year ----
    chk = site.groupby(["entity_id", "year"])["tCO2_site"].sum().reset_index().merge(
        coy.rename(columns={"ghg": "company"}), on=["entity_id", "year"], how="left")
    chk["diff"] = (chk["tCO2_site"] - pd.to_numeric(chk["company"], errors="coerce")).abs()
    log(f"conservation: max|Σsite − company| = {chk['diff'].max():.4f} tCO2 over {len(chk)} cells")

    # ---- coverage by site_type, emission-weighted (2023 + cumulative) ----
    site["t"] = pd.to_numeric(site["tCO2_site"], errors="coerce").fillna(0)
    def cov(df, tag):
        tot = df["t"].sum()
        by = df.groupby("site_type")["t"].sum()
        real = by.get("factory", 0) + by.get("power", 0)
        rep.append(f"  {tag}: total {tot/1e6:,.0f} Mt | REAL-SITE {real/1e6:,.0f} Mt ({real/tot*100:.0f}%) "
                   f"[factory {by.get('factory',0)/1e6:.0f} + power {by.get('power',0)/1e6:.0f}] | "
                   f"aggregate {by.get('company_aggregate',0)/1e6:.0f} Mt ({by.get('company_aggregate',0)/tot*100:.0f}%)")
    rep.append("")
    rep.append("=== UNIFIED ETS SITE COVERAGE (emission-weighted) ===")
    cov(site, "cumulative 2015-2024")
    cov(site[site["year"] == "2023"], "2023")
    cov(site[site["year"] == "2024"], "2024")
    rep.append("")
    rep.append("2023 top-12 시군구 by real-site (factory+power) tCO2:")
    r23 = site[(site["year"] == "2023") & site["site_type"].isin(["factory", "power"])]
    for sg, v in r23.groupby("SIG_KOR_NM")["t"].sum().sort_values(ascending=False).head(12).items():
        rep.append(f"   {str(sg):10} {v/1e6:.1f} Mt")
    rep.append("")
    rep.append("NOTES: site_type=factory(공장등록현황 area/capacity anchor) / power(EPSIS fossil-gen share v0.3)")
    rep.append("  / company_aggregate(HQ-approx, NOT site-discovered — waste·transport·building·집단에너지·한수원 등).")
    rep.append("  ⚠ 집단에너지(comen) 시군구별 가용(comen_Basic-2018_2024.csv) — 본 통합 미반영(다음 단계).")
    rep.append(f"runtime {time.time()-t0:.0f}s")
    REPORT.write_text("\n".join(rep), encoding="utf-8")
    log(f"wrote {REPORT.name}")
    log("DONE")

if __name__ == "__main__":
    main()
