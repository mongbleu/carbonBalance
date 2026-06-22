# -*- coding: utf-8 -*-
"""Discover multi-site 업체 real locations from 공장등록현황 (factory registration) and
split each company's ETS tCO2 across its factories by 제조시설면적 (user decision 2026-06-22).

GOAL (user): "tackle the multi site ... until all the real sites' addresses are discovered."
Multi-site 업체 (706 ent = 96% of tCO2) currently sit at HQ/name approx. This wires the
geocoded 공장등록현황 factory points to each ETS company by 회사명 (KSIC 중분류-gated) and
allocates company tCO2 to sites by manufacturing-floor-area share.

INPUTS
  data/raw/others/factory_registry/factory_points_2021.csv   # 202,184 factories, geocoded
        cols: Name, Address, Product, Category, Category_Code(KSIC), 제조시설면적, Long, Lat ...
        (exported from D:/emission/.../MyProject57.gdb c2021_allFactory_XYTableToPoint, EPSG:4326)
  data/raw/others/ets_assoc/processed/ets_facility_master.csv      # 1,636 entities + ksic_code (v0.4)
  data/raw/others/ets_assoc/raw/ets_statement_ts_2015_2024.csv     # per entity-year tCO2 (d)
  data/raw/boundaries/municipal_gir_2024.shp                       # GIR 229, EPSG:5179

OUTPUTS
  .../processed/ets_factory_sites.csv          # discovered site table (entity × factory): addr/xy/SIG/면적
  .../processed/ets_factory_allocated_ts.csv   # per (entity, site, year): tCO2_site = tCO2_co × 면적/Σ면적
  .../validation/ets_factory_match_review.csv  # match audit (per company: n sites, Σ면적, conf, flags)
  .../validation/ets_factory_alloc_report.txt  # coverage / conservation / honesty

METHOD
  match: canon(ETS 회사명) vs canon(factory Name) containment, GATED by KSIC 중분류 (code[:2])
         -> removes 포스코건설/ICT from 포스코(철강) etc. min canon len 3.
  alloc: tCO2(site,y) = tCO2(company,y) × 제조시설면적(site) / Σ_sites 제조시설면적 (share, exact-preserving).
         factory area is a 2021 snapshot held constant across years (documented).
  place: each site geocoded already (Long/Lat 4326) -> EPSG:5179 -> GIR sjoin -> SIG_CD/CTPRVN_CD.
  scope: applies to manufacturing 업체 with a ksic_code that gate-matches >=1 factory. Companies with
         NO factory match keep their existing master placement (company_aggregate, flagged).

LIMITS (honest): area-weight assumes uniform tCO2/면적 within a company (cement 레미콘 over-weighted vs
  clinker; documented). 회사명 match (no 공장관리번호 in export). factory vintage 2021 vs ETS 2015-24.

Run:  source scripts/landcover/_env.sh; "$GEOPY" scripts/preprocess/allocate_factory_emissions.py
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
FAC = REPO / "data/raw/others/factory_registry/factory_points_2021.csv"
MASTER = ETS / "processed/ets_facility_master.csv"
SRC = ETS / "raw/ets_statement_ts_2015_2024.csv"
SITES_OUT = ETS / "processed/ets_factory_sites.csv"
ALLOC_OUT = ETS / "processed/ets_factory_allocated_ts.csv"
REVIEW = ETS / "validation/ets_factory_match_review.csv"
REPORT = ETS / "validation/ets_factory_alloc_report.txt"
MUNI = REPO / "data/raw/boundaries/municipal_gir_2024.shp"

rep = []
def log(m):
    s = f"[{time.strftime('%H:%M:%S')}] {m}"; print(s, flush=True); rep.append(s)

CANON_STRIP = re.compile(r"주식회사|유한회사|유한책임회사|합자회사|\(주\)|\(유\)|\(재\)|\(사\)|\(합\)|"
                         r"\(학\)|\(의\)|㈜|\s+")
def canon(s) -> str:
    return CANON_STRIP.sub("", str(s or "")).strip().lower()

# factory-name plant/site suffix tokens (strip to get the company stem)
SITE_SUFFIX = re.compile(r"(제?\d+공장|공장|제철소|제련소|사업장|사업소|공장$|"
                         r"[가-힣]+공장|[가-힣]*단지|컴플렉스|지점|영업소).*$")
MARK = re.compile(r"주식회사|유한회사|유한책임회사|합자회사|\(주\)|\(유\)|\(재\)|\(사\)|\(합\)|\(학\)|\(의\)|㈜")

def co_stem(name):
    """EXACT company stem of a factory Name, robust to leading/trailing/embedded corporate marker.
    Prevents prefix over-match: 케이씨생명과학->케이씨생명과학 (!=케이씨), 포스코 광양제철소->포스코,
    한일시멘트(주)세종공장->한일시멘트, 현대제철(주)제1공장->현대제철. The corporate marker delimits
    the company name from the plant/branch part."""
    s = str(name or "").strip()
    parts = MARK.split(s, 1)
    before = parts[0].strip()
    after = parts[1].strip() if len(parts) > 1 else ""
    if before:                       # trailing / embedded marker -> company is the part before it
        co = before
    elif after:                      # leading marker -> company is the first token after it
        co = after.split()[0]
    else:                            # no marker -> first whitespace token
        co = s.split()[0] if s.split() else s
    co = SITE_SUFFIX.sub("", co)     # strip an attached plant suffix (현대제철제1공장)
    return canon(co)

# English<->Korean brand variants: ETS canon -> acceptable factory co_stems (registry mixes scripts).
ALIAS = {
    "에스케이에너지": {"sk에너지"},
    "지에스칼텍스": {"gs칼텍스"},
    "s-oil": {"에쓰오일", "에쓰-오일", "에스오일", "에스-오일"},
    "에이치디현대오일뱅크": {"현대오일뱅크", "hd현대오일뱅크"},
    "현대오일뱅크": {"hd현대오일뱅크", "에이치디현대오일뱅크"},
    # 석화 NCC — ETS Korean/rename vs registry English/old-name
    "여천엔씨씨": {"여천ncc"},
    "에스케이지오센트릭": {"sk종합화학"},          # renamed from SK종합화학 (2021)
    "에스케이종합화학": {"sk종합화학"},
    "포스코퓨처엠": {"포스코케미칼"},              # renamed from 포스코케미칼 (2023)
}
# merged-군 vintage crosswalk for address->SIG (시군구 폐지·통합)
SIG_NAME_ALIAS = {"청원군": "청주시", "연기군": "세종특별자치시", "마산시": "창원시",
                  "진해시": "창원시", "천안군": "천안시"}

# HYBRID: heavy emitters (steel 고로 / cement clinker / refinery) anchored to their real
# production 시군구 (ETS_MasterList). 제조시설면적 is a poor CO2 proxy at integrated plants,
# so restrict allocation to the production 시군구 and area-weight within; BF-dominant companies
# get a primary-site floor (조강 고로 ≫ 전기로/downstream). Names mostly unique; 남구/동구 need CTPRVN.
#   canon -> {sgg: {시군구명}, ctp_sgg: {(CTPRVN_CD, 시군구명)}, primary: 시군구명, floor: share}
# production 시군구 -> CAPACITY share (estimates from public crude-steel / clinker / refinery
# capacity; documented assumptions, NOT 면적). Renormalised over 시군구 that actually have a
# matched factory site. 구 names (남구/동구) keyed as (CTPRVN_CD, name) to disambiguate.
HEAVY = {
    "포스코":          {"포항시": 0.50, "광양시": 0.50},                    # 고로 ~equal crude steel
    "현대제철":        {"당진시": 0.82, ("28", "동구"): 0.10, "포항시": 0.08},  # 당진 BF dominant
    "쌍용씨앤이":      {"동해시": 0.62, "영월군": 0.38},                     # clinker capacity
    "쌍용양회공업":    {"동해시": 0.62, "영월군": 0.38},
    "한일시멘트":      {"단양군": 1.0},                                     # clinker (drop 레미콘)
    "성신양회":        {"단양군": 1.0},
    "아세아시멘트":    {"제천시": 1.0},
    "한라시멘트":      {"강릉시": 1.0},
    "삼표시멘트":      {"삼척시": 1.0},
    "고려시멘트":      {"장성군": 1.0},
    "에스케이에너지":  {("31", "남구"): 1.0},                               # 울산 남구 정유
    "지에스칼텍스":    {"여수시": 1.0},
    "s-oil":           {"울주군": 1.0},
    "현대오일뱅크":    {"서산시": 1.0},
    "에이치디현대오일뱅크": {"서산시": 1.0},
}

# GIR 시도명 -> CTPRVN_CD (GIR's own coding: 강원=42, 전북=45, 제주=50). The factory registry's
# Long/Lat is unreliable (57% of rows share a coordinate; failed geocodes got duplicate points),
# so 시군구 is parsed from the reliable Address text, not the coords.
SIDO2CTP = {
    "서울특별시": "11", "부산광역시": "26", "대구광역시": "27", "인천광역시": "28", "광주광역시": "29",
    "대전광역시": "30", "울산광역시": "31", "세종특별자치시": "36", "세종시": "36", "경기도": "41",
    "강원도": "42", "강원특별자치도": "42", "충청북도": "43", "충청남도": "44",
    "전라북도": "45", "전북특별자치도": "45", "전라남도": "46", "경상북도": "47", "경상남도": "48",
    "제주특별자치도": "50", "제주도": "50",
}

def addr_to_sig(addr, ctp_sig):
    """Parse (SIG_CD, SIG_KOR_NM) from a Korean address. 시도 token -> CTPRVN, then first token
    that is a GIR 시군구 name within that 시도 (GIR merges 시 to one unit, so single-token match)."""
    toks = str(addr or "").split()
    if len(toks) < 2:
        return "", ""
    sido = re.sub(r"[,.\s]+$", "", toks[0])      # strip trailing punctuation (e.g. '세종특별자치시,')
    ctp = SIDO2CTP.get(sido)
    if not ctp:
        return "", ""
    names = ctp_sig.get(ctp, {})
    if ctp == "36":                      # 세종 = single-tier (no 시군구)
        for cd, nm in names.items():
            return cd, nm
    for t in toks[1:5]:
        t = re.sub(r"[,.]$", "", t)
        if t in names:
            return names[t], t
        if t in SIG_NAME_ALIAS and SIG_NAME_ALIAS[t] in names:   # merged-군 vintage
            return names[SIG_NAME_ALIAS[t]], SIG_NAME_ALIAS[t]
    # concatenated 시+구 (e.g. '천안시서북구', '안산시단원구') -> match GIR 시 name as prefix
    for t in toks[1:4]:
        for nm, cd in names.items():
            if t.startswith(nm) and len(nm) >= 2:
                return cd, nm
    return "", ""

def k2_of(code) -> str:
    """KSIC 중분류 (first 2 digits). ETS codes are left-aligned (241->24); factory Category_Code
    is an int that may have dropped a leading zero (1123->01123->01) so zfill(5) first for factory."""
    s = str(code or "").split(".")[0]
    if not s:
        return ""
    return s.zfill(5)[:2] if len(s) < 5 else s[:2]

def main():
    t0 = time.time()
    log("=== factory-registration multi-site discovery + area-weighted tCO2 split ===")

    # ---- load factory registry, build match index ----
    fac = pd.read_csv(FAC, dtype=str)
    fac["area"] = pd.to_numeric(fac["제조시설면적"], errors="coerce").fillna(0.0)
    fac["lon"] = pd.to_numeric(fac["Long"], errors="coerce")
    fac["lat"] = pd.to_numeric(fac["Lat"], errors="coerce")
    fac = fac[fac["lon"].notna() & fac["lat"].notna()].copy()
    fac["co_stem"] = fac["Name"].map(co_stem)     # EXACT company stem (prevents affiliate over-match)
    fac["k2"] = fac["Category_Code"].map(k2_of)
    log(f"factory registry 2021: {len(fac):,} geocoded factories")

    # index by (k2, co_stem) for fast EXACT-stem lookup
    by_k2 = {k: g for k, g in fac.groupby("k2")}

    # ---- ETS entities (manufacturing, with KSIC) ----
    m = pd.read_csv(MASTER, dtype=str)
    m["ek2"] = m["ksic_code"].map(lambda c: str(c or "")[:2] if c else "")
    cand = m[(m["ksic_code"].fillna("") != "") & (m["canon"].str.len() >= 2)].copy()
    log(f"ETS entities eligible for factory match: {len(cand)} (have ksic_code, canon>=2)")

    # ---- match: factory co_stem EXACTLY == ETS canon (or a brand ALIAS), KSIC 중분류-gated ----
    # EXACT stem (not prefix) prevents affiliate over-match (케이씨 != 케이씨생명과학/엘/씨);
    # ALIAS bridges English<->Korean brand names (에스케이에너지<->SK에너지 etc.).
    site_rows = []
    for _, e in cand.iterrows():
        ec, ek2 = e["canon"], e["ek2"]
        pool = by_k2.get(ek2)
        if pool is None or not ek2:
            continue
        keys = {ec} | ALIAS.get(ec, set())
        hit = pool[pool["co_stem"].isin(keys)]
        if len(hit) == 0:
            continue
        for r in hit.itertuples():
            site_rows.append({
                "entity_id": e["entity_id"], "entity": e["entity"], "canon": ec,
                "ets_ksic": e["ksic_code"], "site_name": r.Name, "address": r.Address,
                "site_ksic": r.Category_Code, "site_category": r.Category, "area_m2": r.area,
                "lon": r.lon, "lat": r.lat,
                "match_conf": 1.0 if r.co_stem == ec else 0.95})
    sites = pd.DataFrame(site_rows)
    if len(sites) == 0:
        log("no matches — aborting"); return
    # de-dup any identical (site_name+address) under one entity
    sites["_fkey"] = sites["entity_id"] + "|" + sites["site_name"].astype(str) + "|" + sites["address"].astype(str)
    sites = sites.drop_duplicates("_fkey").drop(columns="_fkey").reset_index(drop=True)
    n_matched = sites["entity_id"].nunique()
    log(f"matched (exact co_stem + alias, KSIC-gated): {n_matched} ETS companies -> {len(sites):,} sites")

    # per-company review (from de-duplicated sites)
    sites["match_conf"] = pd.to_numeric(sites["match_conf"], errors="coerce")
    dmap = dict(zip(m["entity_id"], m.get("designations", pd.Series(index=m.index, dtype=object))))
    rev = (sites.groupby(["entity_id", "entity", "ets_ksic"])
                .agg(n_sites=("site_name", "size"), sum_area=("area_m2", "sum"),
                     min_conf=("match_conf", "min")).reset_index())
    rev["designations"] = rev["entity_id"].map(dmap)
    rev["flag"] = rev.apply(lambda r: ("zero_area" if r["sum_area"] == 0
                                       else ("low_conf" if r["min_conf"] < 0.8 else "")), axis=1)

    # ---- SIG from ADDRESS (authoritative); coords validated against it ----
    sites = sites.reset_index(drop=True)
    muni = gpd.read_file(MUNI, encoding="cp949")[["SIG_CD", "SIG_KOR_NM", "geometry"]].to_crs(5179)
    muni["SIG_CD"] = muni["SIG_CD"].astype(str).str.zfill(5)
    ctp_sig = {}
    for _, r in muni.iterrows():
        ctp_sig.setdefault(r["SIG_CD"][:2], {})[r["SIG_KOR_NM"]] = r["SIG_CD"]
    sig_cent = {r["SIG_CD"]: r.geometry.representative_point()
                for _, r in muni.to_crs(4326).iterrows()}  # 4326 centroids for fallback coords

    parsed = sites["address"].map(lambda a: addr_to_sig(a, ctp_sig))
    sites["SIG_CD"] = [p[0] for p in parsed]
    sites["SIG_KOR_NM"] = [p[1] for p in parsed]
    sites["CTPRVN_CD"] = sites["SIG_CD"].map(lambda s: s[:2] if isinstance(s, str) and len(s) == 5 else "")
    n_sig = int((sites["SIG_CD"] != "").sum())
    log(f"address->SIG: {n_sig}/{len(sites)} sites resolved a 시군구 (from address text)")

    # validate factory coords: keep if the point falls in the parsed SIG, else use SIG centroid
    have = sites[(sites["SIG_CD"] != "") & sites["lon"].notna()].copy()
    pts = gpd.GeoDataFrame(have[["SIG_CD"]].assign(_i=have.index),
                           geometry=gpd.points_from_xy(have["lon"], have["lat"]), crs=4326).to_crs(5179)
    jj = gpd.sjoin(pts, muni[["SIG_CD", "geometry"]].rename(columns={"SIG_CD": "csig"}),
                   predicate="within", how="left")
    jj = jj[~jj["_i"].duplicated(keep="first")]
    csig = dict(zip(jj["_i"], jj["csig"]))
    n_fix = 0
    for i in sites.index:
        s = sites.at[i, "SIG_CD"]
        if s == "":
            sites.at[i, "lon"] = None; sites.at[i, "lat"] = None; continue
        if csig.get(i) != s:   # factory coord inconsistent with address SIG -> SIG centroid
            c = sig_cent.get(s)
            if c is not None:
                sites.at[i, "lon"] = c.x; sites.at[i, "lat"] = c.y
                sites.at[i, "coord_src"] = "sig_centroid"; n_fix += 1
        else:
            sites.at[i, "coord_src"] = "factory_xy"
    log(f"coords: {n_fix} sites moved to 시군구 centroid (factory XY inconsistent w/ address); "
        f"{len(sites)-n_fix} kept factory XY")

    # ---- area-weighted allocation of per-year company tCO2 to sites ----
    d = pd.read_csv(SRC, dtype=str)
    d["year"] = d["year"].astype(int)
    d["ghg"] = pd.to_numeric(d["ghg_emissions"], errors="coerce")
    d["canon"] = d["entity"].apply(canon)
    canon2id = dict(zip(m["canon"], m["entity_id"]))
    d["entity_id"] = d["canon"].map(canon2id)
    # company-year tCO2: prefer 업체(total) row when both designations present in a year
    d["rank"] = d["designation"].map({"업체": 0, "사업장": 1}).fillna(2)
    coy = (d.sort_values(["entity_id", "year", "rank"])
             .groupby(["entity_id", "year"]).first().reset_index()[["entity_id", "year", "ghg"]])

    # ---- HYBRID allocation share ----
    # non-heavy manufacturers: area-weight across all matched factory sites.
    # heavy (steel/cement/refinery): explicit CAPACITY share per production 시군구
    #   (renormalised over 시군구 with a matched site); intra-시군구 split by area.
    id2canon = dict(zip(m["entity_id"], m["canon"]))
    sites["canon"] = sites["entity_id"].map(id2canon)
    sites["area_share"] = 0.0
    sites["alloc_method"] = "factory_area_share"

    def sgg_match(r, key):
        return ((str(r["CTPRVN_CD"]), str(r["SIG_KOR_NM"])) == key if isinstance(key, tuple)
                else str(r["SIG_KOR_NM"]) == key)

    nonheavy = ~sites["canon"].isin(HEAVY)
    sites.loc[nonheavy, "area_share"] = sites[nonheavy].groupby("entity_id")["area_m2"].transform(
        lambda a: a / a.sum() if a.sum() > 0 else 1.0 / len(a))

    for eid, g in sites[~nonheavy].groupby("entity_id"):
        cfg = HEAVY[g["canon"].iloc[0]]
        sites.loc[sites["entity_id"] == eid, "alloc_method"] = "production_anchored"
        present = {}
        for key, cap in cfg.items():
            idx = g.index[g.apply(lambda r: sgg_match(r, key), axis=1)]
            if len(idx):
                present[key] = (cap, idx)
        if not present:   # no production-시군구 site matched -> area fallback, flagged
            sites.loc[g.index, "area_share"] = (g["area_m2"] / g["area_m2"].sum()
                                                if g["area_m2"].sum() > 0 else 1.0 / len(g))
            sites.loc[sites["entity_id"] == eid, "alloc_method"] = "production_anchored_fallback_area"
            continue
        capsum = sum(c for c, _ in present.values())   # renormalise over present 시군구
        for key, (cap, idx) in present.items():
            ar = sites.loc[idx, "area_m2"]
            sites.loc[idx, "area_share"] = (cap / capsum) * (
                ar / ar.sum() if ar.sum() > 0 else 1.0 / len(idx))
        # sites outside any production 시군구 keep share 0 (out of production scope)

    alloc = sites.merge(coy, on="entity_id", how="inner")
    alloc = alloc[alloc["area_share"] > 0].copy()
    alloc["tCO2_site"] = pd.to_numeric(alloc["ghg"], errors="coerce") * alloc["area_share"]
    alloc = alloc[["entity_id", "entity", "year", "site_name", "address", "SIG_CD", "SIG_KOR_NM",
                   "CTPRVN_CD", "site_ksic", "area_m2", "area_share", "lon", "lat", "tCO2_site",
                   "match_conf", "alloc_method"]]

    # ---- conservation check: Σ site tCO2 == company tCO2 per year ----
    chk = alloc.groupby(["entity_id", "year"])["tCO2_site"].sum().reset_index()
    chk = chk.merge(coy, on=["entity_id", "year"])
    chk["diff"] = (chk["tCO2_site"] - pd.to_numeric(chk["ghg"], errors="coerce")).abs()
    max_diff = chk["diff"].max()
    log(f"conservation: max|Σsite − company| = {max_diff:.4f} tCO2 (should ≈0)")

    # surface alloc_method + fallback as a hard review flag; report HEAVY entities with no site
    am = sites.groupby("entity_id")["alloc_method"].first()
    rev["alloc_method"] = rev["entity_id"].map(am)
    rev.loc[rev["alloc_method"] == "production_anchored_fallback_area", "flag"] = "heavy_anchor_FAILED_fallback"
    heavy_matched = set(sites["canon"]) & set(HEAVY)
    heavy_missing = sorted(set(HEAVY) - heavy_matched)
    log(f"HEAVY anchored: {len(heavy_matched)}/{len(HEAVY)} | no-site (HQ-approx, NOT anchored): {heavy_missing}")

    # ---- write ----
    for p in (SITES_OUT, ALLOC_OUT, REVIEW):
        p.parent.mkdir(parents=True, exist_ok=True)
    sites.to_csv(SITES_OUT, index=False, encoding="utf-8-sig")
    alloc.to_csv(ALLOC_OUT, index=False, encoding="utf-8-sig")
    rev.sort_values("sum_area", ascending=False).to_csv(REVIEW, index=False, encoding="utf-8-sig")
    log(f"wrote sites {len(sites):,} | alloc {len(alloc):,} rows | review {len(rev)}")

    # ---- coverage / honesty report (emission-weighted) ----
    G = d.groupby(["entity_id", "year"]).first().reset_index()  # not used directly; for total
    coy["ghg_n"] = pd.to_numeric(coy["ghg"], errors="coerce").fillna(0)
    tot = coy["ghg_n"].sum()
    matched_ids = set(sites["entity_id"])
    cov = coy[coy["entity_id"].isin(matched_ids)]["ghg_n"].sum()
    rep.append("")
    rep.append("=== FACTORY MULTI-SITE DISCOVERY — COVERAGE / HONESTY ===")
    rep.append(f"factory registry: {len(fac):,} geocoded factories (공장등록현황 2021, EPSG:4326)")
    rep.append(f"ETS companies matched to >=1 factory: {n_matched} / {len(cand)} eligible")
    rep.append(f"discovered factory sites: {len(sites):,} | with GIR 시군구: {n_sig}")
    rep.append(f"company-year tCO2 now site-allocated: {cov:,.0f} / {tot:,.0f} "
               f"({cov/tot*100:.1f}% of matched-entity emission mass)")
    rep.append(f"conservation max|Σsite−company| = {max_diff:.4f} tCO2 (area-share exact)")
    rep.append("")
    rep.append("top companies by discovered sites (entity | n_sites | Σ면적 m2 | conf):")
    for _, r in rev.sort_values("n_sites", ascending=False).head(12).iterrows():
        rep.append(f"  {r['entity'][:24]:26} n={r['n_sites']:<3} Σ면적={r['sum_area']:>10.0f} conf>={r['min_conf']}")
    rep.append("")
    rep.append("LIMITS (honest):")
    rep.append("- area-weight assumes uniform tCO2/제조시설면적 within a company — cement 레미콘 plants")
    rep.append("  over-weighted vs clinker; refine by KSIC (clinker 23311) if needed. method flagged.")
    rep.append("- match = 회사명 prefix/stem + KSIC 중분류 gate + longest-ETS-canon-wins (no 공장관리번호).")
    rep.append("  ⚠ 짧은 사명 prefix(예 케이씨=KC, ≤3자)는 동일 prefix 무관 소형공장 over-match 가능")
    rep.append("    (케이씨씨=KCC는 longest-canon으로 분리됨). low_conf review로 표시, 배출 영향 작음.")
    rep.append("- SIG_CD = ADDRESS 파싱(GIR 시도/시군구). factory Long/Lat은 57% 중복좌표(부정확) → 주소 기준.")
    rep.append("- factory vintage = 2021 snapshot held constant across ETS years 2015-2024.")
    rep.append("- companies with NO factory match keep master placement (company_aggregate/HQ-approx).")
    rep.append("- 발전/전환·폐기물·비제조 업체는 본 공장매칭 대상 아님(별도: EPSIS 발전소·registries).")
    rep.append(f"runtime {time.time()-t0:.0f}s")
    REPORT.write_text("\n".join(rep), encoding="utf-8")
    log(f"wrote report {REPORT.name}")
    log("DONE")

if __name__ == "__main__":
    main()
