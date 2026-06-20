# -*- coding: utf-8 -*-
"""elec_epsis · Stage 2 — feature data (fossil generation, geocoded, per-scale).

Spec (Prompt-Data-Preprocess ROW 2, preprocess_2):
  1. extract FOSSIL-fuel production, sum as total_production
  2. extract designated year(s)
  3. build point data (.shp) from coordinates
  4. attach 광역/기초 by location, aggregate by 광역 and 기초
  5. columns: 회사명, 발전소명, 광역명, 기초명, 광역코드, 기초코드, 좌표, 연도, 총발전량(화석)
  6. English column names
second_output -> data/processed/second/Elec_{Municipal,Basic,EMD,LI}-2022_2024.csv

KEY DECISIONS (raw differs from spec — see scripts/preprocess/_inspect_epsis*.txt):
  - Geocode at PLANT level (not company HQ): one company's plants sit in different
    cities, so the company address cannot stand in for the plant location.
  - fossil = 석탄화력 + 유류및가스화력 + 내연력,복합화력 (per task). EXCLUDES
    수력/원자력/신재생 AND pumped-storage 양수 (mislabeled into 석탄 block in 2023/24)
    AND 집단(LNG/석탄/부생/유류/기타) district-energy buckets + 기타복합 (no single
    location -> they have no geocodable point; counted in the coverage gap, not 0-filled).
  - Kakao geocoding: KEYWORD search first (plants are POIs), address-search fallback.
    Cache -> scripts/preprocess/elec_geocode_cache.json (key = plant_clean).
    Human-review table -> scripts/preprocess/elec_geocode_review.csv.
  - Spatial join GIR-as-reference: points (4326) -> reproject 5179 -> join to
    metro(CTPRVN_CD)/municipal(SIG_CD)/dongri(DR_CD, TYPE -> EMD vs LI).
  - Unmatched plants / failed geocodes => "데이터 없음", never 0-filled; listed.

Run (KAKAO key must be injected by the PowerShell parent first):
  $env:KAKAO_API_KEY=[Environment]::GetEnvironmentVariable("KAKAO_API_KEY","User")
  & $py scripts/preprocess/elec_stage2.py
"""
from __future__ import annotations
import json
import os
import sys
import time
from pathlib import Path

import pandas as pd
import geopandas as gpd
import requests

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = Path(__file__).resolve().parent
FIRST = Path("data/processed/first")
OUT = Path("data/processed/second")

# Discover the Stage-1 output and derive the year range from its filename so that
# adding more years (e.g. 2019–2021) needs no edit. If several exist, pick the
# widest-span file (e.g. 2019_2024 over a stale 2022_2024).
import glob as _glob
import re as _re
_cands = sorted(_glob.glob(str(FIRST / "5_Electricity_EPSIS_*_production.csv")))
if not _cands:
    raise SystemExit("Stage-1 output not found — run elec_stage1.py first.")


def _span(p):
    m = _re.findall(r"(20\d\d)", Path(p).name)
    return (int(m[0]), int(m[-1])) if len(m) >= 2 else (9999, 0)


STAGE1_PATH = max(_cands, key=lambda p: _span(p)[1] - _span(p)[0])
START, END = _span(STAGE1_PATH)

CACHE_PATH = HERE / "elec_geocode_cache.json"
REVIEW_PATH = HERE / "elec_geocode_review.csv"
SEED_PATH = HERE / "elec_plant_coords_seed.json"

METRO = "data/raw/boundaries/metro_gir_2024.shp"
MUNI = "data/raw/boundaries/municipal_gir_2024.shp"
DONGRI = "data/boundary2024/dongri_2024.shp"
CRS_5179 = "EPSG:5179"

KEYWORD_URL = "https://dapi.kakao.com/v2/local/search/keyword.json"
ADDR_URL = "https://dapi.kakao.com/v2/local/search/address.json"
SLEEP = 0.1  # 10 req/s

# ---------------------------------------------------------------------------
# Canonical plant query map: clean plant token -> Kakao search query.
# Plants are POIs; full facility names ("...발전소" / "...복합화력") geocode best.
# Built from _inspect_plants.txt (the 47–49 distinct fossil plants/yr).
# ---------------------------------------------------------------------------
PLANT_QUERY = {
    # --- 석탄화력 (coal) ---
    "태안": "태안화력발전소", "당진": "당진화력발전소", "영흥": "영흥화력발전소",
    "하동": "하동화력발전소", "보령": "보령화력발전소", "고성": "고성하이화력발전소",
    "신보령": "신보령화력발전소", "삼천포": "삼천포화력발전소",
    "삼척그린파워": "삼척그린파워", "북평화력": "북평화력발전소",
    "강릉안인": "강릉안인화력발전소", "신서천": "신서천화력발전소",
    "여수": "여수화력발전소", "동해": "동해화력발전소", "삼척": "삼척화력발전소",
    "영동": "영동에코발전 강릉", "호남": "호남화력 여수", "제주G/T": "제주화력발전소 제주",
    # --- 유류 및 가스화력 (oil/gas) ---
    "평택": "평택화력발전소", "울산": "울산화력발전소",
    # --- 내연력·복합화력 (internal combustion / combined cycle / CHP) ---
    "파주문산복합": "파주문산복합화력", "포스코에너지복합": "포스코인터내셔널 광양",
    "동두천복합": "동두천복합화력", "당진복합": "당진복합화력",
    "부산C/C": "부산복합화력발전소", "광양복합": "광양복합화력",
    "율촌복합": "율촌복합화력", "울산C/C": "울산복합화력발전소",
    "신평택복합": "신평택복합화력", "포천복합": "포천복합화력",
    "인천C/C": "인천복합화력발전소", "안산복합": "안산복합화력",
    "서울C/C": "서울복합화력발전소", "평택C/C": "평택복합화력발전소",
    "신인천C/C": "신인천복합화력발전소", "포천천연복합": "포천천연가스발전소",
    "서인천C/C": "서인천복합화력발전소", "세종천연가스": "세종천연가스발전소",
    "여주복합": "여주복합화력", "오성복합": "오성복합화력",
    "분당C/C": "분당복합화력발전소", "안동C/C": "안동복합화력발전소",
    "일산C/C": "일산복합화력발전소", "김포열병합": "김포열병합발전소",
    "보령C/C": "보령복합화력발전소", "제주LNGC/C": "제주LNG복합화력발전소",
    "군산C/C": "군산복합화력발전소", "신세종열병합": "신세종열병합발전소",
    "남제주C/C": "남제주복합화력발전소", "영월C/C": "영월복합화력발전소",
    "한림C/C": "한림복합화력발전소", "제주내연": "제주내연발전소",
    "한전도서내연": "한전 도서내연발전",
}


def _key() -> str:
    k = os.environ.get("KAKAO_API_KEY")
    if not k:
        raise RuntimeError(
            "KAKAO_API_KEY 미설정. PowerShell 부모에서 먼저 주입하세요:\n"
            '  $env:KAKAO_API_KEY=[Environment]::GetEnvironmentVariable("KAKAO_API_KEY","User")')
    return k


class ElecGeocoder:
    """Kakao geocoder — keyword search first (plants are POIs), address fallback.
    Caches by plant_clean. Returns dict(lon,lat,place_name,address,n_results,via,
    coord_source). coord_source = 'kakao' on a live/cached hit; 'seed' when the live
    call is unavailable (TLS/cert block in this env) and a documented seed coord
    exists; None if neither (-> 데이터 없음, never 0-filled).

    The seed is a transparent fallback so the pipeline still produces valid per-scale
    outputs in a no-network env. When a verified Kakao connection is available, the
    live hit is cached and supersedes the seed on re-run.
    """

    def __init__(self):
        try:
            self.headers = {"Authorization": f"KakaoAK {_key()}"}
            self.have_key = True
        except RuntimeError as e:
            print(f"  [geocode] {e}")
            self.headers = None
            self.have_key = False
        self.cache = {}
        if CACHE_PATH.exists():
            self.cache = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        self.seed = {}
        if SEED_PATH.exists():
            self.seed = {k: v for k, v in json.loads(
                SEED_PATH.read_text(encoding="utf-8")).items() if not k.startswith("_")}
        self.calls = 0
        self.live_ok = None   # None=untested, True/False after first attempt

    def _req(self, url, query):
        r = requests.get(url, headers=self.headers, params={"query": query}, timeout=6)
        self.calls += 1
        time.sleep(SLEEP)
        if r.status_code != 200:
            return None, 0
        docs = r.json().get("documents", [])
        return (docs[0] if docs else None), len(docs)

    def _live(self, query):
        """Try keyword then address. Returns (doc, n, via) or (None,0,None).
        Sets self.live_ok=False if the connection itself fails (TLS/network)."""
        if not self.have_key or self.live_ok is False:
            return None, 0, None
        try:
            d, n = self._req(KEYWORD_URL, query)
            via = "keyword"
            if d is None:
                d, n = self._req(ADDR_URL, query)
                via = "address"
            self.live_ok = True
            return d, n, (via if d is not None else None)
        except Exception as e:
            if self.live_ok is None:
                print(f"  [geocode] live Kakao unavailable ({type(e).__name__}: "
                      f"{str(e)[:80]}) -> falling back to documented seed coords")
            self.live_ok = False
            return None, 0, None

    def geocode(self, plant_clean: str, query: str):
        if plant_clean in self.cache:
            return self.cache[plant_clean]
        res = {"plant_clean": plant_clean, "query": query, "lon": None, "lat": None,
               "place_name": None, "address": None, "n_results": 0, "via": None,
               "coord_source": None}
        d, n, via = self._live(query)
        if d is not None:
            x = d.get("x"); y = d.get("y")
            if (x is None or y is None) and "address" in d and d["address"]:
                x = d["address"].get("x"); y = d["address"].get("y")
            if x and y:
                res.update(lon=float(x), lat=float(y),
                           place_name=d.get("place_name") or d.get("address_name"),
                           address=d.get("road_address_name") or d.get("address_name"),
                           n_results=n, via=via, coord_source="kakao")
        if res["lon"] is None and plant_clean in self.seed:   # documented fallback
            lon, lat = self.seed[plant_clean]
            res.update(lon=float(lon), lat=float(lat), coord_source="seed",
                       place_name="(seed)", via="seed")
        # cache only live hits (so a future verified run re-geocodes the seed-only ones)
        if res["coord_source"] == "kakao":
            self.cache[plant_clean] = res
        return res

    def save(self):
        CACHE_PATH.write_text(json.dumps(self.cache, ensure_ascii=False, indent=1),
                              encoding="utf-8")


def load_fossil_points():
    """Stage-1 fossil rows that are real, geocodable plants (one row per
    plant_clean x year with summed MWh)."""
    df = pd.read_csv(STAGE1_PATH)
    foss = df[(df.is_fossil) & (~df.is_subtotal) & (~df.is_aggregate_company)
              & (~df.is_nonplant_token) & (~df.is_pumped_storage)
              & df.generation_mwh.notna()].copy()
    # one company per plant_clean (pick the dominant) for the label columns
    return foss


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    df_all = pd.read_csv(STAGE1_PATH)
    foss = load_fossil_points()

    # ---- geocode distinct plants -----------------------------------------
    plants = sorted(foss.plant_clean.unique())
    gc = ElecGeocoder()
    review = []
    for i, p in enumerate(plants, 1):
        q = PLANT_QUERY.get(p, f"{p}발전소")
        res = gc.geocode(p, q)
        review.append(res)
        if i % 20 == 0:
            gc.save()
    gc.save()
    rev = pd.DataFrame(review)
    rev.to_csv(REVIEW_PATH, index=False, encoding="utf-8-sig")
    matched = rev[rev.lon.notna()]
    unmatched = rev[rev.lon.isna()]
    print("=" * 72)
    print("elec_epsis Stage 2 — geocode")
    print("=" * 72)
    print(f"  distinct fossil plants: {len(plants)}  live Kakao calls={gc.calls}  "
          f"live_ok={gc.live_ok}")
    src = rev[rev.lon.notna()].coord_source.value_counts().to_dict()
    print(f"  matched={len(matched)}/{len(plants)} ({len(matched)/len(plants)*100:.0f}%)  "
          f"by source={src}  unmatched={len(unmatched)}")
    if len(unmatched):
        print(f"  UNMATCHED plants (-> 데이터 없음): {sorted(unmatched.plant_clean)}")
    print(f"  review table -> {REVIEW_PATH}")

    # ---- build point GeoDataFrame (4326 -> 5179) -------------------------
    coords = rev.set_index("plant_clean")[
        ["lon", "lat", "place_name", "address", "coord_source"]]
    foss = foss.join(coords, on="plant_clean")
    pts = foss[foss.lon.notna()].copy()
    gp = gpd.GeoDataFrame(
        pts, geometry=gpd.points_from_xy(pts.lon, pts.lat), crs="EPSG:4326"
    ).to_crs(CRS_5179)

    # ---- spatial joins (GIR reference) -----------------------------------
    metro = gpd.read_file(METRO).set_crs(CRS_5179, allow_override=True)[
        ["CTPRVN_CD", "CTP_KOR_NM", "geometry"]]
    muni = gpd.read_file(MUNI).set_crs(CRS_5179, allow_override=True)[
        ["SIG_CD", "SIG_KOR_NM", "CTPRVN_CD", "geometry"]]
    dongri = gpd.read_file(DONGRI)[
        ["DR_CD", "DR_KOR_NM", "TYPE", "SIG_CD", "SIG_KOR_NM",
         "CTPRVN_CD", "CTP_KOR_NM", "geometry"]]
    # normalize keys to zero-padded strings
    metro["CTPRVN_CD"] = metro["CTPRVN_CD"].astype(str).str.zfill(2)
    muni["SIG_CD"] = muni["SIG_CD"].astype(str).str.zfill(5)
    muni["CTPRVN_CD"] = muni["CTPRVN_CD"].astype(str).str.zfill(2)
    dongri["SIG_CD"] = dongri["SIG_CD"].astype(str).str.zfill(5)
    dongri["CTPRVN_CD"] = dongri["CTPRVN_CD"].astype(str).str.zfill(2)
    dongri["DR_CD"] = dongri["DR_CD"].astype(str).str.zfill(10)

    # Join at DISTINCT-PLANT level (50 unique points), then broadcast the resolved unit
    # to the year rows by plant. This guarantees one plant = one location = one unit in
    # EVERY year (a per-year join can snap the same offshore coordinate to different
    # nearest polygons due to tie nondeterminism). Two passes: 'within' first, then
    # nearest-polygon (<=NEAREST_MAX_M) for residuals. Big coastal coal plants
    # (영흥/태안/보령/삼천포…) sit on reclaimed land whose POI centroid can fall just
    # offshore of the GIR coastline, so 'within' alone drops them; nearest-with-cap is
    # standard for coastal facilities and capped so a point can't snap to a wrong unit.
    NEAREST_MAX_M = 5000  # 5 km cap in EPSG:5179 metres

    # one geometry per distinct plant
    pgeo = (gp.drop_duplicates("plant_clean")[["plant_clean", "coord_source", "geometry"]]
            .reset_index(drop=True))

    def resolve_units(poly, key):
        """Return DataFrame plant_clean -> poly attrs + join_method (one row/plant)."""
        poly_cols = [c for c in poly.columns if c != "geometry"]
        w = gpd.sjoin(pgeo, poly[poly_cols + ["geometry"]], how="left",
                      predicate="within").drop(columns="index_right")
        w = w.drop_duplicates("plant_clean", keep="first")
        w["join_method"] = None
        w.loc[w[key].notna(), "join_method"] = "within"
        miss = w[w[key].isna()]["plant_clean"].tolist()
        if miss:
            resid = pgeo[pgeo.plant_clean.isin(miss)].copy()
            near = gpd.sjoin_nearest(resid, poly[poly_cols + ["geometry"]], how="left",
                                     max_distance=NEAREST_MAX_M,
                                     distance_col="_dist_m").drop(columns="index_right")
            near = (near.sort_values("_dist_m")
                    .drop_duplicates("plant_clean", keep="first")
                    .set_index("plant_clean"))
            for pc in miss:
                if pc in near.index and pd.notna(near.loc[pc, key]):
                    for c in poly_cols:
                        w.loc[w.plant_clean == pc, c] = near.loc[pc, c]
                    w.loc[w.plant_clean == pc, "join_method"] = "nearest"
        return pd.DataFrame(w[["plant_clean"] + poly_cols + ["join_method"]])

    u_metro = resolve_units(metro, "CTPRVN_CD")
    u_muni = resolve_units(muni, "SIG_CD")
    u_dongri = resolve_units(dongri, "DR_CD")

    def jrate(u, key, label):
        n = len(u)
        m = int(u[key].notna().sum())
        nn = int((u["join_method"] == "nearest").sum())
        miss = sorted(u[u[key].isna()].plant_clean.unique())
        print(f"  [{label}] plant join: {m}/{n} plants matched ({m/n*100:.0f}%; "
              f"{nn} via nearest<=5km)"
              + (f"  미매칭 plants(->데이터 없음)={miss}" if miss else ""))
        return miss

    print("\n  spatial-join match rates (DISTINCT plants, n=%d):" % len(pgeo))
    jrate(u_metro, "CTPRVN_CD", "Municipal/광역")
    jrate(u_muni, "SIG_CD", "Basic/기초")
    jrate(u_dongri, "DR_CD", "EMD+LI(dongri)")

    # broadcast resolved units back to the per-plant-per-year rows
    yr = gp[["company", "plant_clean", "plant_raw", "fuel_block", "year",
             "generation_mwh", "lon", "lat", "coord_source", "place_name"]].copy()
    j_metro = yr.merge(u_metro, on="plant_clean", how="left")
    j_muni = yr.merge(u_muni, on="plant_clean", how="left")
    j_dongri = yr.merge(u_dongri, on="plant_clean", how="left")

    # ---- aggregate per scale ---------------------------------------------
    def agg_metro(j):
        d = j[j.CTPRVN_CD.notna()].copy()
        g = (d.groupby(["CTPRVN_CD", "CTP_KOR_NM", "year"])
             .agg(total_production_fossil_mwh=("generation_mwh", "sum"),
                  n_plants=("plant_clean", "nunique")).reset_index())
        return g.rename(columns={"CTP_KOR_NM": "province_name"})

    def agg_basic(j):
        d = j[j.SIG_CD.notna()].copy()
        g = (d.groupby(["SIG_CD", "SIG_KOR_NM", "CTPRVN_CD", "year"])
             .agg(total_production_fossil_mwh=("generation_mwh", "sum"),
                  n_plants=("plant_clean", "nunique")).reset_index())
        return g.rename(columns={"SIG_KOR_NM": "municipality_name"})

    def agg_fine(j, type_filter):
        d = j[(j.DR_CD.notna()) & (j.TYPE == type_filter)].copy()
        g = (d.groupby(["DR_CD", "DR_KOR_NM", "TYPE", "SIG_CD", "SIG_KOR_NM",
                        "CTPRVN_CD", "CTP_KOR_NM", "year"])
             .agg(total_production_fossil_mwh=("generation_mwh", "sum"),
                  n_plants=("plant_clean", "nunique")).reset_index())
        return g.rename(columns={"DR_KOR_NM": "emd_li_name",
                                 "SIG_KOR_NM": "municipality_name",
                                 "CTP_KOR_NM": "province_name"})

    out_metro = agg_metro(j_metro)
    out_basic = agg_basic(j_muni)
    out_emd = agg_fine(j_dongri, "동")
    out_li = agg_fine(j_dongri, "리")

    paths = {
        f"Elec_Municipal-{START}_{END}.csv": out_metro,
        f"Elec_Basic-{START}_{END}.csv": out_basic,
        f"Elec_EMD-{START}_{END}.csv": out_emd,
        f"Elec_LI-{START}_{END}.csv": out_li,
    }
    print("\n  per-scale outputs:")
    for fname, g in paths.items():
        g.to_csv(OUT / fname, index=False, encoding="utf-8-sig")
        print(f"   -> {OUT / fname}  rows={len(g)} cols={len(g.columns)}  "
              f"Σmwh={g.total_production_fossil_mwh.sum()/1e6:,.1f} TWh")

    # ---- plant-level point table + GeoPackage (preserves 좌표 + provenance) ----
    # spec wants 좌표 in outputs; coords are only meaningful at the plant level, so we
    # keep an auditable plant-point table (English cols) + a .gpkg point layer. We take
    # province from metro-join and municipality from municipal-join (consistent units).
    pt = j_muni.merge(
        u_metro[["plant_clean", "CTP_KOR_NM"]].rename(columns={"CTP_KOR_NM": "province_name"}),
        on="plant_clean", how="left")
    pt = pt.rename(columns={"plant_clean": "plant", "place_name": "matched_place",
                            "SIG_KOR_NM": "municipality_name",
                            "generation_mwh": "production_fossil_mwh"})
    keep = ["company", "plant", "plant_raw", "fuel_block", "year",
            "production_fossil_mwh", "province_name", "municipality_name",
            "CTPRVN_CD", "SIG_CD", "lon", "lat", "coord_source", "join_method",
            "matched_place"]
    keep = [c for c in keep if c in pt.columns]
    pt_tab = pd.DataFrame(pt[keep])
    pt_path = OUT / f"Elec_points-{START}_{END}.csv"
    pt_tab.to_csv(pt_path, index=False, encoding="utf-8-sig")
    print(f"   -> {pt_path}  rows={len(pt_tab)} (plant-level points, 좌표 preserved)")
    try:
        gp_export = gp.drop_duplicates("plant_clean")[
            ["plant_clean", "coord_source", "lon", "lat", "geometry"]].merge(
            u_muni[["plant_clean", "SIG_CD", "SIG_KOR_NM"]], on="plant_clean", how="left")
        gp_export = gpd.GeoDataFrame(gp_export, geometry="geometry", crs=CRS_5179)
        gpkg = OUT / f"Elec_points-{START}_{END}.gpkg"
        gp_export.to_file(gpkg, layer="elec_fossil_points", driver="GPKG")
        print(f"   -> {gpkg}  ({len(gp_export)} distinct-plant points, EPSG:5179)")
    except Exception as e:
        print(f"   (GeoPackage export skipped: {type(e).__name__}: {str(e)[:60]})")

    # ---- coverage gap quantification (MUST) ------------------------------
    print("\n" + "=" * 72)
    print("  COVERAGE GAP — fossil MWh geocoded & allocated vs total fossil (incl. 타사)")
    print("=" * 72)
    real_foss = df_all[(df_all.is_fossil) & (~df_all.is_subtotal)
                       & (~df_all.is_aggregate_company) & (~df_all.is_pumped_storage)
                       & df_all.generation_mwh.notna()]
    # named real plants that we tried to geocode
    geocodable = real_foss[~real_foss.is_nonplant_token]
    # non-geocodable buckets (집단(…)/기타복합) — still real fossil, no point
    buckets = real_foss[real_foss.is_nonplant_token]
    # 타사 'Others' 계 subtotals = total fossil per company-others incl. anything
    # not itemized. We use the raw 합계 'Total' row's fossil columns as national total.
    for y in range(START, END + 1):
        tot_fossil = real_foss[real_foss.year == y].generation_mwh.sum()
        gco = geocodable[geocodable.year == y]
        gco_total = gco.generation_mwh.sum()
        gco_match = (out_metro[out_metro.year == y].total_production_fossil_mwh.sum())
        bk = buckets[buckets.year == y].generation_mwh.sum()
        # 타사 bucket share specifically
        others = buckets[(buckets.year == y)
                         & (buckets.company.str.contains("타사|Others"))].generation_mwh.sum()
        print(f"  [{y}] total fossil(named plants + buckets) = {tot_fossil/1e6:,.1f} TWh")
        print(f"        geocodable named plants            = {gco_total/1e6:,.1f} TWh "
              f"({gco_total/tot_fossil*100:.0f}%)")
        print(f"        of which spatially allocated       = {gco_match/1e6:,.1f} TWh "
              f"({gco_match/tot_fossil*100:.0f}% of total)")
        print(f"        non-geocodable 집단/기타 buckets    = {bk/1e6:,.1f} TWh "
              f"({bk/tot_fossil*100:.0f}%)  [타사 portion={others/1e6:,.1f} TWh]")


if __name__ == "__main__":
    main()
