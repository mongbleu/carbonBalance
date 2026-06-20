# -*- coding: utf-8 -*-
"""E1-seed · Build the seed Master facility list (대형사업장) from the LOCAL design xlsx.

Source: data/raw/others/공장KSIC매칭_설계_v2.xlsx, sheet 'ETS_MasterList' (manual 19 사업장).
This is the *pre-expansion* seed of step C1/S1 in
  data/raw/others/대형사업장_배출생산량_수집가공설계_v1.md
The ETS-전수 expansion (E1) is filled later from the public ETS data the user provides.

Outputs (data/raw/others/ets_assoc/processed/):
  - master_facilities.csv           (§4 schema: facility_id|변수|업체명|사업장명|대표KSIC|시도|시군구|주소|lon|lat|crs|source|dedup_key|note)
  - ets_master_for_classify.csv     (classify_factories.py --ets input: 회사명, 시군구명)
  - facility_emissions_production_ts.csv   (EMPTY template w/ headers; filled at E4)
Also: data/raw/others/ets_assoc/validation/seed_geocode_review.csv  (audit the geocoding)

Geocoding: Kakao Local API (§6 of /carbon-preprocess). KAKAO_API_KEY from env (NOT hardcoded).
Admin codes: GIR is the reference — point(4326)→reproject 5179→sjoin GIR municipal/metro.
Aggregate rows (NCC 단지, 화력발전 묶음) cannot be a single point → lon/lat null, flag=aggregate.
"""
from __future__ import annotations
import os, sys, json, time, re
from pathlib import Path

import pandas as pd
import requests
import geopandas as gpd
from shapely.geometry import Point

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(".")
SRC_XLSX = ROOT / "data/raw/others/공장KSIC매칭_설계_v2.xlsx"
BASE = ROOT / "data/raw/others/ets_assoc"
PROC = BASE / "processed"
VALID = BASE / "validation"
CACHE = ROOT / "scripts/ets/seed_geocode_cache.json"

GIR_MUNI = ROOT / "data/raw/boundaries/municipal_gir_2024.shp"
GIR_METRO = ROOT / "data/raw/boundaries/metro_gir_2024.shp"

# representative KSIC per 변수 (seed; approximate — refine when ETS 명세서 KSIC arrives)
KSIC_BY_VAR = {"①철강": "24111", "②화학·정유": "19210", "③시멘트": "23311", "④발전": "35111"}

KAKAO_KEYWORD = "https://dapi.kakao.com/v2/local/search/keyword.json"
KAKAO_ADDRESS = "https://dapi.kakao.com/v2/local/search/address.json"


def kakao_headers():
    key = os.environ.get("KAKAO_API_KEY")
    if not key:
        sys.exit("KAKAO_API_KEY not set — inject from registry before running (see /carbon-preprocess §6).")
    return {"Authorization": f"KakaoAK {key}"}


def load_cache():
    if CACHE.exists():
        return json.loads(CACHE.read_text(encoding="utf-8"))
    return {}


def save_cache(c):
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(c, ensure_ascii=False, indent=2), encoding="utf-8")


def geocode(query: str, cache: dict):
    """Kakao keyword search → (lon, lat, matched_name, address, n). Cached. None if no hit."""
    if query in cache:
        return cache[query]
    hdr = kakao_headers()
    res = None
    try:
        r = requests.get(KAKAO_KEYWORD, headers=hdr, params={"query": query, "size": 5}, timeout=10)
        time.sleep(0.1)                                   # rate limit: <=10/s
        docs = r.json().get("documents", []) if r.status_code == 200 else []
        if docs:
            d = docs[0]
            res = {"lon": float(d["x"]), "lat": float(d["y"]),
                   "matched": d.get("place_name") or d.get("address_name"),
                   "address": d.get("road_address_name") or d.get("address_name"),
                   "n": len(docs)}
    except Exception as e:
        res = {"error": str(e)}
    cache[query] = res
    return res


def read_seed():
    raw = pd.read_excel(SRC_XLSX, sheet_name="ETS_MasterList", header=None, dtype=str)
    rows = []
    for i in range(len(raw)):
        var = str(raw.iat[i, 0]).strip()
        if re.match(r"^[①②③④]", var):
            site = str(raw.iat[i, 1]).strip()
            loc = "" if pd.isna(raw.iat[i, 2]) else str(raw.iat[i, 2]).strip()
            note = "" if pd.isna(raw.iat[i, 3]) else str(raw.iat[i, 3]).strip()
            rows.append((var, site, loc, note))
    return rows


def split_company_site(cell: str):
    parts = cell.split(" ", 1)
    if len(parts) == 2:
        return parts[0], parts[1]
    return cell, ""


def is_aggregate(cell: str, loc: str) -> bool:
    return ("등" in cell) or ("·" in loc) or ("NCC" in cell and "등" in cell) or ("주요" in cell)


def main():
    PROC.mkdir(parents=True, exist_ok=True)
    VALID.mkdir(parents=True, exist_ok=True)
    (BASE / "raw").mkdir(parents=True, exist_ok=True)
    for sub in ("ets_public", "kosa", "cement_assoc", "petronet", "epsis"):
        (BASE / "raw" / sub).mkdir(parents=True, exist_ok=True)

    seed = read_seed()
    cache = load_cache()

    recs, review = [], []
    seq = {"①철강": 0, "②화학·정유": 0, "③시멘트": 0, "④발전": 0}
    pref = {"①철강": "STEEL", "②화학·정유": "CHEM", "③시멘트": "CEM", "④발전": "POW"}

    for var, cell, loc, note in seed:
        comp, site = split_company_site(cell)
        seq[var] += 1
        fid = f"{pref[var]}{seq[var]:02d}"
        agg = is_aggregate(cell, loc)
        lon = lat = matched = address = None
        nres = 0
        if not agg:
            q1 = cell if site else f"{comp} {loc}".strip()
            g = geocode(q1, cache)
            if not g or g.get("lon") is None:
                g2 = geocode(f"{comp} {loc}".strip(), cache)
                g = g2 or g
            if g and g.get("lon") is not None:
                lon, lat = g["lon"], g["lat"]
                matched, address, nres = g.get("matched"), g.get("address"), g.get("n", 0)
        recs.append({"facility_id": fid, "변수": var, "업체명": comp, "사업장명": site,
                     "대표KSIC": KSIC_BY_VAR.get(var, ""), "주소": address,
                     "lon": lon, "lat": lat, "위치_원본": loc, "비고": note,
                     "aggregate": agg})
        review.append({"facility_id": fid, "query_cell": cell, "위치": loc,
                       "matched_place": matched, "matched_address": address,
                       "lon": lon, "lat": lat, "n_results": nres,
                       "status": "aggregate" if agg else ("ok" if lon else "GEOCODE_FAIL")})
    save_cache(cache)

    df = pd.DataFrame(recs)

    # GIR codes via spatial join (point 4326 -> 5179) ----------------------------
    df["시도"] = None; df["시군구"] = None; df["SIG_CD"] = None; df["CTPRVN_CD"] = None
    pts = df[df.lon.notna()].copy()
    if len(pts):
        gpts = gpd.GeoDataFrame(pts, geometry=[Point(xy) for xy in zip(pts.lon, pts.lat)], crs="EPSG:4326").to_crs(5179)
        muni = gpd.read_file(GIR_MUNI)[["SIG_CD", "SIG_KOR_NM", "CTPRVN_CD", "geometry"]]
        muni["SIG_CD"] = muni["SIG_CD"].astype(str).str.zfill(5)
        muni["CTPRVN_CD"] = muni["CTPRVN_CD"].astype(str)
        j = gpd.sjoin(gpts, muni, how="left", predicate="within")
        metro = gpd.read_file(GIR_METRO)[["CTPRVN_CD", "CTP_KOR_NM"]]
        metro["CTPRVN_CD"] = metro["CTPRVN_CD"].astype(str)
        ctp = dict(zip(metro.CTPRVN_CD, metro.CTP_KOR_NM))
        for idx, r in j.iterrows():
            df.loc[idx, "SIG_CD"] = r.get("SIG_CD")
            df.loc[idx, "시군구"] = r.get("SIG_KOR_NM")
            df.loc[idx, "CTPRVN_CD"] = r.get("CTPRVN_CD")
            df.loc[idx, "시도"] = ctp.get(r.get("CTPRVN_CD"))

    df["crs"] = "EPSG:4326 (lon/lat); GIR codes via EPSG:5179 sjoin"
    df["source"] = "공장KSIC매칭_설계_v2.xlsx:ETS_MasterList (seed, manual)"
    df["dedup_key"] = df["업체명"].fillna("") + "|" + df["시군구"].fillna("")
    df["note"] = df["비고"].fillna("") + df["aggregate"].map(lambda a: " [aggregate→expand via ETS/EPSIS]" if a else "")

    out_cols = ["facility_id", "변수", "업체명", "사업장명", "대표KSIC", "시도", "시군구",
                "CTPRVN_CD", "SIG_CD", "주소", "lon", "lat", "crs", "source", "dedup_key", "note"]
    master = df[out_cols]
    master.to_csv(PROC / "master_facilities.csv", index=False, encoding="utf-8-sig")

    # classify input (회사명, 시군구명) — concrete (non-aggregate, matched) only
    clf = df[(~df["aggregate"])][["업체명", "시군구"]].dropna().drop_duplicates()
    clf.columns = ["회사명", "시군구명"]
    clf.to_csv(PROC / "ets_master_for_classify.csv", index=False, encoding="utf-8-sig")

    # empty TS template (filled at E4)
    ts_cols = ["facility_id", "연도", "tCO2_verified", "tCO2_source", "생산량", "생산단위",
               "생산_source", "implied_EF", "vintage", "allocation_method", "flag"]
    pd.DataFrame(columns=ts_cols).to_csv(PROC / "facility_emissions_production_ts.csv",
                                         index=False, encoding="utf-8-sig")

    pd.DataFrame(review).to_csv(VALID / "seed_geocode_review.csv", index=False, encoding="utf-8-sig")

    # report -------------------------------------------------------------------
    print("=" * 70)
    print("Seed Master List built (pre-ETS-expansion)")
    print("=" * 70)
    print(f"  master_facilities.csv      rows={len(master)}  -> {PROC/'master_facilities.csv'}")
    print(f"  by 변수: " + ", ".join(f"{k}={v}" for k, v in seq.items()))
    geo_ok = df[df.lon.notna()]
    print(f"  geocoded(point): {len(geo_ok)}/{len(df)}  | aggregate(no point): {df['aggregate'].sum()}")
    sig_ok = df[df.SIG_CD.notna()]
    print(f"  GIR SIG_CD matched: {len(sig_ok)}/{len(geo_ok)} geocoded")
    fails = [r['facility_id'] for r in review if r['status'] == 'GEOCODE_FAIL']
    print(f"  GEOCODE_FAIL: {fails if fails else 'none'}")
    print(f"  ets_master_for_classify.csv rows={len(clf)} (concrete matched)")
    print(f"  facility_emissions_production_ts.csv  -> EMPTY template (filled at E4)")
    print(f"  review: {VALID/'seed_geocode_review.csv'}")


if __name__ == "__main__":
    main()
