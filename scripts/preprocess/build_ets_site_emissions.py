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
import geopandas as gpd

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
COMEN = REPO / "scripts/preprocess/comen_address_review.csv"   # 집단에너지 operator -> 시군구
MUNI = REPO / "data/raw/boundaries/municipal_gir_2024.shp"
OUT = ETS / "processed/ets_site_emissions_ts.csv"
REPORT = ETS / "validation/ets_site_coverage_report.txt"

SIDO2CTP = {
    "서울특별시": "11", "부산광역시": "26", "대구광역시": "27", "인천광역시": "28", "광주광역시": "29",
    "대전광역시": "30", "울산광역시": "31", "세종특별자치시": "36", "세종시": "36", "경기도": "41",
    "강원도": "42", "강원특별자치도": "42", "충청북도": "43", "충청남도": "44", "전라북도": "45",
    "전북특별자치도": "45", "전라남도": "46", "경상북도": "47", "경상남도": "48",
    "제주특별자치도": "50", "제주도": "50",
}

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

    # ---- 집단에너지 (comen) operator -> GIR 시군구 ----
    muni = gpd.read_file(MUNI, encoding="cp949")[["SIG_CD", "SIG_KOR_NM"]]
    muni["SIG_CD"] = muni["SIG_CD"].astype(str).str.zfill(5)
    ctp_sig = {}
    for _, r in muni.iterrows():
        ctp_sig.setdefault(r["SIG_CD"][:2], {})[r["SIG_KOR_NM"]] = r["SIG_CD"]
    def to_gir(ctp_nm, sig_nm):
        ctp = SIDO2CTP.get(re.sub(r"[,.\s]+$", "", str(ctp_nm or "")))
        if not ctp:
            return "", "", ""
        names = ctp_sig.get(ctp, {})
        sn = str(sig_nm or "")
        if sn in names:
            return names[sn], sn, ctp
        for nm, cd in names.items():        # 창원시 성산구 -> 창원시
            if sn.startswith(nm) and len(nm) >= 2:
                return cd, nm, ctp
        return "", "", ctp
    cm = pd.read_csv(COMEN, dtype=str)
    cm["ccanon"] = cm["operator"].apply(canon)
    comen_map = {}
    for _, r in cm.iterrows():
        cd, nm, ctp = to_gir(r.get("ctp_nm"), r.get("sig_nm"))
        if cd and r["ccanon"] not in comen_map:
            ms = str(r.get("multi_site", "")).strip().lower() in ("true", "1", "y", "yes")
            comen_map[r["ccanon"]] = (cd, nm, ctp, r.get("rep_address", ""), ms)

    # ---- residual -> district_energy (comen) / facility_single (사업장 real site) / aggregate ----
    resid = coy[~coy["entity_id"].isin(site_eids) & coy["entity_id"].notna()].copy()
    def has(v):
        return pd.notna(v) and str(v) not in ("", "nan")
    rows = []
    for _, r in resid.iterrows():
        eid, yr, g = r["entity_id"], r["year"], r["ghg"]
        cn = mi.loc[eid, "canon"]; ent = mi.loc[eid, "entity"]; desig = str(mi.loc[eid, "designations"])
        if cn in comen_map:                               # 집단에너지 operator -> 시군구
            cd, nm, ctp, addr, ms = comen_map[cn]
            rows.append(dict(entity_id=eid, entity=ent, year=yr, site_type="district_energy",
                             site_name=ent, location=addr, SIG_CD=cd, SIG_KOR_NM=nm, CTPRVN_CD=ctp,
                             lon="", lat="", tCO2_site=g,
                             alloc_method="comen_multisite_rep" if ms else "comen_site"))
        elif desig == "사업장" and has(mi.loc[eid, "lon"]):  # single-site filer: master coord IS the site
            rows.append(dict(entity_id=eid, entity=ent, year=yr, site_type="facility_single",
                             site_name=ent, location=mi.loc[eid, "address"], SIG_CD=mi.loc[eid, "SIG_CD"],
                             SIG_KOR_NM=mi.loc[eid, "SIG_KOR_NM"], CTPRVN_CD=mi.loc[eid, "CTPRVN_CD"],
                             lon=mi.loc[eid, "lon"], lat=mi.loc[eid, "lat"], tCO2_site=g,
                             alloc_method="ets_facility_single"))
        else:                                             # irreducible: distributed / HQ-approx
            rows.append(dict(entity_id=eid, entity=ent, year=yr, site_type="company_aggregate",
                             site_name=ent, location=mi.loc[eid, "address"], SIG_CD=mi.loc[eid, "SIG_CD"],
                             SIG_KOR_NM=mi.loc[eid, "SIG_KOR_NM"], CTPRVN_CD=mi.loc[eid, "CTPRVN_CD"],
                             lon=mi.loc[eid, "lon"], lat=mi.loc[eid, "lat"], tCO2_site=g,
                             alloc_method="company_aggregate_HQ_approx"))
    resid_u = pd.DataFrame(rows)

    site = pd.concat([fa_u, pw_u, resid_u], ignore_index=True)[SCHEMA]
    site["SIG_CD"] = site["SIG_CD"].apply(
        lambda s: str(s).split(".")[0].zfill(5) if pd.notna(s) and str(s) not in ("", "nan") else "")
    site["CTPRVN_CD"] = site["SIG_CD"].map(lambda s: s[:2] if len(s) == 5 else "")
    site.to_csv(OUT, index=False, encoding="utf-8-sig")
    vc = resid_u["site_type"].value_counts().to_dict()
    log(f"wrote unified site table: {len(site):,} rows | factory {len(fa_u):,} / power {len(pw_u):,} / "
        f"district_energy {vc.get('district_energy',0)} / facility_single {vc.get('facility_single',0)} / "
        f"aggregate {vc.get('company_aggregate',0)}")

    # ---- conservation: Σ all sites == total ETS company tCO2 per entity-year ----
    chk = site.groupby(["entity_id", "year"])["tCO2_site"].sum().reset_index().merge(
        coy.rename(columns={"ghg": "company"}), on=["entity_id", "year"], how="left")
    chk["diff"] = (chk["tCO2_site"] - pd.to_numeric(chk["company"], errors="coerce")).abs()
    log(f"conservation: max|Σsite − company| = {chk['diff'].max():.4f} tCO2 over {len(chk)} cells")

    # ---- coverage by site_type, emission-weighted (2023 + cumulative) ----
    site["t"] = pd.to_numeric(site["tCO2_site"], errors="coerce").fillna(0)
    REAL = ["factory", "power", "facility_single", "district_energy"]
    def cov(df, tag):
        tot = df["t"].sum()
        by = df.groupby("site_type")["t"].sum()
        real = sum(by.get(k, 0) for k in REAL)
        agg = by.get("company_aggregate", 0)
        rep.append(f"  {tag}: total {tot/1e6:,.0f} Mt | SITE-RESOLVED {real/1e6:,.0f} Mt ({real/tot*100:.0f}%) "
                   f"[factory {by.get('factory',0)/1e6:.0f} + power {by.get('power',0)/1e6:.0f} + "
                   f"district_energy {by.get('district_energy',0)/1e6:.0f} + facility_single {by.get('facility_single',0)/1e6:.0f}] "
                   f"| aggregate {agg/1e6:.0f} Mt ({agg/tot*100:.0f}%)")
    rep.append("")
    rep.append("=== UNIFIED ETS SITE COVERAGE (emission-weighted) ===")
    cov(site, "cumulative 2015-2024")
    cov(site[site["year"] == "2023"], "2023")
    cov(site[site["year"] == "2024"], "2024")
    rep.append("")
    rep.append("2023 top-12 시군구 by site-resolved tCO2 (factory+power+district+facility):")
    r23 = site[(site["year"] == "2023") & site["site_type"].isin(REAL)]
    for sg, v in r23.groupby("SIG_KOR_NM")["t"].sum().sort_values(ascending=False).head(12).items():
        rep.append(f"   {str(sg):10} {v/1e6:.1f} Mt")
    rep.append("")
    rep.append("=== IRREDUCIBLE aggregate (genuinely NOT a single real site) — by entity, 2023 top ===")
    a23 = site[(site["year"] == "2023") & (site["site_type"] == "company_aggregate")]
    for e, v in a23.groupby("entity")["t"].sum().sort_values(ascending=False).head(10).items():
        rep.append(f"   {str(e)[:26]:28} {v/1e6:.1f} Mt")
    rep.append("")
    rep.append("NOTES: site_type — factory(공장등록현황 area/capacity anchor) · power(EPSIS fossil-gen v0.3) ·")
    rep.append("  district_energy(집단에너지 comen operator 시군구; multi-site=rep site) · facility_single(사업장 단일")
    rep.append("  filer, master Kakao 좌표=실사이트) · company_aggregate(HQ-approx, 미발견).")
    rep.append("  ⚠ company_aggregate 잔여 = 본질적 분산(철도망·항공사 fleet·소매체인 다점포·분산 폐기물수거)·")
    rep.append("    한수원(원자력 무연소)·미매칭 산업(석화 NCC 명칭변형: 여천NCC·SK지오센트릭 등 — 추후 factory alias로 회수 가능).")
    rep.append(f"runtime {time.time()-t0:.0f}s")
    REPORT.write_text("\n".join(rep), encoding="utf-8")
    log(f"wrote {REPORT.name}")
    log("DONE")

if __name__ == "__main__":
    main()
