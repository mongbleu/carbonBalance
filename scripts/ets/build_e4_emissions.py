# -*- coding: utf-8 -*-
"""E4/E5/E7 — join 2024 ETS verified emissions onto the master facilities.

E4: match master_facilities.업체명 → ets_entity_ts.entity (2024), fill tCO2_verified.
    - power genco (1:N plants): allocate genco tCO2 across its plants by 2024 production
      share (allocation_method=shared); single facility (cement/refinery): direct.
    - steel 포스코 (2 sites, no production yet) → entity tCO2 recorded, flag=missing_prod
      (cannot split without production).
E5: implied_EF = tCO2_verified / 생산량 (where production exists).
E7: ETS coverage by 부문/sector vs what our master captures.

Writes:
  data/raw/others/ets_assoc/processed/facility_emissions_production_ts.csv  (tCO2 merged)
  data/raw/others/ets_assoc/validation/ets_match_review.csv                 (audit — VERIFY)
  data/raw/others/ets_assoc/validation/ets_coverage_by_sector.csv
"""
from __future__ import annotations
import re, sys
from pathlib import Path
import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

PROC = Path("data/raw/others/ets_assoc/processed")
VALID = Path("data/raw/others/ets_assoc/validation")
YEAR = 2024

SECTOR_KW = {
    "①철강": ["제철", "제강", "철강"],
    "③시멘트": ["시멘트", "요업", "비금속"],
    "②화학·정유": ["정유", "석유정제", "석유", "화학", "정제"],
    "④발전": ["발전", "전기업", "전력", "집단에너지", "열공급"],
}
ENG = re.compile(r"[A-Za-z]")
# English-only / variant master names that norm() would blank or mis-key → Korean ETS name
ALIAS = {"S-OIL": "에쓰오일", "에스오일": "에쓰오일"}


def norm(s):
    if not isinstance(s, str):
        return ""
    s = re.sub(r"\(주\)|㈜|주식회사|\(유\)|보유|컨소시엄", "", s)
    s = ENG.sub("", s)                       # drop English tokens (KOSEPCO, NCC, …)
    s = re.sub(r"[\s·,()&\-]+", "", s)        # drop spaces/punct
    return s.strip().lower()


def main():
    VALID.mkdir(parents=True, exist_ok=True)
    ets = pd.read_csv(PROC / "ets_entity_ts.csv", dtype=str)
    ets = ets[ets["year"].astype(str) == str(YEAR)].copy()
    ets["tco2"] = pd.to_numeric(ets["ghg_emissions"].astype(str).str.replace(",", "", regex=False),
                                errors="coerce")
    ets["nkey"] = ets["entity"].map(norm)
    ets["plan"] = (ets["sector"].fillna("") + " " + ets.get("industry", pd.Series("", index=ets.index)).fillna(""))

    mf = pd.read_csv(PROC / "master_facilities.csv", dtype=str)
    mf["nkey"] = mf["업체명"].map(norm)

    review, fac_tco2 = [], {}     # facility_id -> entity tCO2 (entity-level)
    fac_entity = {}
    for _, f in mf.iterrows():
        nk = f["nkey"]
        if not nk and f["업체명"] in ALIAS:
            nk = norm(ALIAS[f["업체명"]])
        var = f["변수"]
        if not nk:
            review.append({**_rev(f), "match": None, "n_cand": 0, "status": "no_name"})
            continue
        cand = ets[(ets.nkey == nk) | (ets.nkey.str.contains(re.escape(nk), na=False))
                   | (ets.nkey.apply(lambda e: e in nk if e else False))]
        if cand.empty:
            review.append({**_rev(f), "match": None, "n_cand": 0, "status": "데이터 없음"})
            continue
        kws = SECTOR_KW.get(var, [])
        pref = cand[cand.plan.apply(lambda p: any(k in p for k in kws))] if kws else cand
        pick_pool = pref if not pref.empty else cand
        pick = pick_pool.loc[pick_pool.tco2.idxmax()]      # largest-emission candidate
        fac_tco2[f["facility_id"]] = float(pick.tco2) if pd.notna(pick.tco2) else None
        fac_entity[f["facility_id"]] = pick.entity
        review.append({**_rev(f), "match": pick.entity, "matched_tco2": pick.tco2,
                       "plan": pick.plan.strip(), "n_cand": len(cand),
                       "status": "ok" if (not pref.empty) else "ok(sector-unconfirmed)"})
    rev = pd.DataFrame(review)
    rev.to_csv(VALID / "ets_match_review.csv", index=False, encoding="utf-8-sig")

    # ---- merge into the production TS (E4 allocation + E5 implied EF) -------
    ts = pd.read_csv(PROC / "facility_emissions_production_ts.csv")
    ts = ts[ts["facility_id"].notna()].copy().astype(object)   # avoid float64-column LossySetitem
    # production per facility for YEAR
    prodY = ts[ts["연도"] == YEAR].set_index("facility_id")["생산량"].to_dict()
    # genco totals: sum YEAR production per matched entity (only facilities that have production)
    ent_prod = {}
    for fid, p in prodY.items():
        e = fac_entity.get(fid)
        if e and pd.notna(p):
            ent_prod[e] = ent_prod.get(e, 0.0) + float(p)

    def alloc(fid):
        e = fac_entity.get(fid); t = fac_tco2.get(fid)
        if e is None or t is None:
            return (None, None, "ets_only", "missing_emis")
        p = prodY.get(fid)
        tot = ent_prod.get(e, 0.0)
        n_fac = sum(1 for k, v in fac_entity.items() if v == e)
        if pd.notna(p) and tot > 0:                       # allocate by production share
            share = float(p) / tot
            tco2 = t * share
            method = "direct" if n_fac == 1 else "shared"
            return (tco2, (tco2 / float(p) if float(p) else None), method, "ok")
        # matched emission but no production to split on
        return (t if n_fac == 1 else None, None,
                "direct" if n_fac == 1 else "shared",
                "missing_prod")

    # update existing YEAR rows; add YEAR rows for matched facilities without a TS row
    ts_year_ids = set(ts[ts["연도"] == YEAR]["facility_id"])
    for fid in fac_tco2:
        if fid not in ts_year_ids:
            ts = pd.concat([ts, pd.DataFrame([{"facility_id": fid, "연도": YEAR,
                "생산단위": "MWh", "생산_source": "", "vintage": "IPCC2006"}])],
                ignore_index=True)
    upd = 0
    for i, r in ts.iterrows():
        if r["연도"] == YEAR and r["facility_id"] in fac_tco2:
            tco2, ef, method, flag = alloc(r["facility_id"])
            ts.at[i, "tCO2_verified"] = tco2
            ts.at[i, "tCO2_source"] = f"공공데이터포털 15148894 명세서배출량({YEAR})"
            ts.at[i, "implied_EF"] = ef
            ts.at[i, "allocation_method"] = method
            ts.at[i, "vintage"] = "IPCC2006"
            ts.at[i, "flag"] = flag
            upd += 1
    ts = ts.sort_values(["facility_id", "연도"])
    ts.to_csv(PROC / "facility_emissions_production_ts.csv", index=False, encoding="utf-8-sig")

    # ---- E7 coverage -------------------------------------------------------
    ets_total = ets.tco2.sum()
    by_sector = ets.groupby("sector")["tco2"].agg(["sum", "count"]).reset_index()
    by_sector["share_pct"] = by_sector["sum"] / ets_total * 100
    by_sector.to_csv(VALID / "ets_coverage_by_sector.csv", index=False, encoding="utf-8-sig")
    matched_tco2 = sum(v for v in fac_tco2.values() if v)

    print("=" * 72)
    print(f"E4/E5/E7 — ETS {YEAR} verified emissions joined to master facilities")
    print("=" * 72)
    print(f"  ETS entities {YEAR}: {len(ets)}  Σ온실가스배출량={ets_total/1e6:,.1f} M tCO2eq "
          f"(max={ets.tco2.max()/1e6:,.1f} M — sanity-check unit)")
    print(f"  master facilities matched: {len(fac_tco2)}/{len(mf)}  "
          f"(Σ matched entity tCO2={matched_tco2/1e6:,.1f} M)")
    print(f"  TS rows updated with tCO2 ({YEAR}): {upd}")
    okp = ts[(ts['연도'] == YEAR) & (ts['flag'] == 'ok')]
    eff = pd.to_numeric(okp['implied_EF'], errors='coerce').dropna()
    print(f"  power plants with implied_EF: {len(eff)}  "
          + (f"EF range tCO2/MWh: {eff.min():.3f}–{eff.max():.3f}" if len(eff) else "(none)"))
    print("\n  ETS coverage by 부문 (sector):")
    for _, r in by_sector.sort_values('sum', ascending=False).iterrows():
        print(f"    {r['sector']:10s}  {r['sum']/1e6:7,.1f} M tCO2  ({r['share_pct']:4.1f}%)  n={int(r['count'])}")
    print(f"\n  review (VERIFY matches): {VALID/'ets_match_review.csv'}")
    print(f"  ⚠ tCO2 unit assumed tCO2eq; confirm against dataset header.")


def _rev(f):
    return {"facility_id": f["facility_id"], "변수": f["변수"], "업체명": f["업체명"],
            "사업장명": f.get("사업장명")}


if __name__ == "__main__":
    main()
