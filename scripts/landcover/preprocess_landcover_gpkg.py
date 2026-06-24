"""Preprocess Korean land-cover from a single merged 세분류 GeoPackage (2024 edition)
into land-cover area-by-class tables at ALL admin levels (시도/시군구/읍면동/동리).

SOURCE  G:/세분류2024/토지피복통판(환경부제공6월11일)/v00_세분류토지피복지도_raw_merge.gpkg
  Layer v00_세분류토지피복지도_raw_merge : 41,683,804 MultiPolygons, EPSG:5186
  (PCS_ITRF2000_TM). Fields L1/L2/L3_CODE/_NAME (string), IMG_DATE (DateTime), etc.
  Same schema as the per-sheet GDB patches — so the existing VECTOR methodology applies,
  just from one container instead of 1000-layer GDBs.

METHOD  Representative-point spatial join (identical rule to preprocess_landcover.py): each
  polygon's interior point (GDAL PointOnSurface) is assigned to the dongri containing it; the
  polygon's planar area (GetArea, m^2 @5186) is summed by (unit, L3). Features are streamed in
  CHUNKS (single osgeo open) and each chunk's points are sjoined to dongri_2024 (5186) and
  accumulated. Polygons whose point falls outside every land unit -> UNASSIGNED (reported,
  never dropped; methodology 2.8). No fudge scaling.

ROLLUPS (all from DR_CD)  동리=DR_CD | 읍면동=DR_CD[:8]+'00' | 시군구=SIG_CD | 시도=CTPRVN_CD

OUTPUT  data/processed/landcover/lc_area_{sido,sigungu,emd,dongri}_2024.csv (long, area_ha)
        + lc_class_lut_2024.csv, lc_report_2024.txt

Run:  python preprocess_landcover_gpkg.py [--chunk N] [--limit N]
  --limit N : stop after N features (TEST mode).
"""
from __future__ import annotations

import sys
import time
from collections import Counter
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from osgeo import ogr

sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # Korean report on cp949 console
sys.stderr.reconfigure(encoding="utf-8", errors="replace")
ogr.UseExceptions()

YEAR = "2024"
GPKG = r"G:/세분류2024/토지피복통판(환경부제공6월11일)/v00_세분류토지피복지도_raw_merge.gpkg"
CHUNK = 2_000_000
LIMIT = None
for i, a in enumerate(sys.argv):
    if a == "--chunk":
        CHUNK = int(sys.argv[i + 1])
    if a == "--limit":
        LIMIT = int(sys.argv[i + 1])
    if a == "--gpkg":
        GPKG = sys.argv[i + 1]
OUTYEAR = YEAR + ("_TEST" if LIMIT else "")   # TEST runs never clobber real outputs

REPO = Path("E:/Yuujeong/CarbonBalance")
DONGRI = REPO / "data/boundary2024/dongri_2024.shp"
OUT = REPO / "data/processed/landcover"
LC_CRS = 5186
ENC = "cp949"
L1NAME = {100: "시가화/건조지역", 200: "농업지역", 300: "산림지역", 400: "초지",
          500: "습지", 600: "나지", 700: "수역", 900: "미분류"}


def log(m: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {m}", flush=True)


def to_int_code(s):
    try:
        return int(str(s).strip())
    except (ValueError, TypeError):
        return -1


def load_dongri() -> gpd.GeoDataFrame:
    dr = gpd.read_file(DONGRI, encoding=ENC)
    dr["DR_CD"] = dr["DR_CD"].astype(str).str.zfill(10)
    dr = dr.to_crs(LC_CRS)
    dr["geometry"] = dr.geometry.make_valid()
    log(f"dongri: {len(dr)} units -> EPSG:{LC_CRS}")
    return dr[["DR_CD", "geometry"]]


def flush_chunk(X, Y, L3, AR, dongri, master):
    pts = gpd.GeoDataFrame({"L3_CODE": np.array(L3, dtype="int32"),
                            "area": np.array(AR, dtype="float64")},
                           geometry=gpd.points_from_xy(X, Y), crs=LC_CRS)
    j = gpd.sjoin(pts, dongri, predicate="within", how="left")
    j = j[~j.index.duplicated(keep="first")]
    j["DR_CD"] = j["DR_CD"].fillna("UNASSIGNED")
    g = j.groupby(["DR_CD", "L3_CODE"], observed=True)["area"].sum().reset_index()
    master.append(g)


def main() -> None:
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    dongri = load_dongri()

    ds = ogr.Open(GPKG)
    lyr = ds.GetLayer(0)
    ntot = lyr.GetFeatureCount()
    log(f"gpkg layer {lyr.GetName()}: {ntot:,} features")

    X, Y, L3, AR = [], [], [], []
    master: list[pd.DataFrame] = []
    vintage = Counter()
    n = 0; n_null = 0; n_err = 0
    for feat in lyr:
        n += 1
        try:
            g = feat.GetGeometryRef()
            if g is None or g.IsEmpty():
                n_null += 1; continue
            p = g.PointOnSurface()
            X.append(p.GetX()); Y.append(p.GetY())
            L3.append(to_int_code(feat.GetField("L3_CODE")))
            AR.append(g.GetArea())
            d = feat.GetField("IMG_DATE")
            if d:
                vintage[str(d)[:4]] += 1
        except Exception:                      # one bad geom must not abort a 41.7M-feat run
            n_err += 1
        if len(X) >= CHUNK:
            flush_chunk(X, Y, L3, AR, dongri, master)
            X, Y, L3, AR = [], [], [], []
            log(f"  {n:,}/{ntot:,} feats  err {n_err}  elapsed {time.time()-t0:.0f}s")
        if LIMIT and n >= LIMIT:
            break
    if X:
        flush_chunk(X, Y, L3, AR, dongri, master)
    ds = None
    log(f"streamed {n:,} feats ({n_null:,} null geom, {n_err:,} errored); "
        f"vintage IMG_DATE {dict(sorted(vintage.items()))}")

    fine = (pd.concat(master, ignore_index=True)
              .groupby(["DR_CD", "L3_CODE"], observed=True)["area"].sum().reset_index())
    fine["area_ha"] = fine["area"] / 1e4
    fine.loc[fine["L3_CODE"] < 0, "L3_CODE"] = 990          # unparseable code -> 미분류
    fine["L1_CODE"] = fine["L3_CODE"].map(lambda v: (v // 100) * 100 if 100 <= v <= 799 else 900)
    fine["L2_CODE"] = fine["L3_CODE"].map(lambda v: (v // 10) * 10 if 100 <= v <= 799 else 990)
    fine = fine.groupby(["DR_CD", "L1_CODE", "L2_CODE", "L3_CODE"], as_index=False)["area_ha"].sum()

    # ---- class LUT (names from canonical 2023; gpkg-only codes labelled) ----
    canon = pd.read_csv(OUT / "lc_class_lut_2023.csv").dropna(subset=["L3_CODE"]).copy()
    canon["L3_CODE"] = canon["L3_CODE"].astype(int)
    l3nm = canon.drop_duplicates("L3_CODE").set_index("L3_CODE")["L3_NAME"]
    l2nm = canon.drop_duplicates("L2_CODE").set_index("L2_CODE")["L2_NAME"]
    present = sorted(fine["L3_CODE"].unique())
    lut = pd.DataFrame({"L3_CODE": present})
    lut["L1_CODE"] = lut["L3_CODE"].map(lambda v: (v // 100) * 100 if 100 <= v <= 799 else 900)
    lut["L2_CODE"] = lut["L3_CODE"].map(lambda v: (v // 10) * 10 if 100 <= v <= 799 else 990)
    lut["L1_NAME"] = lut["L1_CODE"].map(L1NAME)
    lut["L2_NAME"] = lut["L2_CODE"].map(lambda c: l2nm.get(c))
    lut["L3_NAME"] = lut["L3_CODE"].map(lambda c: l3nm.get(c, f"기타(코드{c})"))
    lut = lut[["L1_CODE", "L1_NAME", "L2_CODE", "L2_NAME", "L3_CODE", "L3_NAME"]]
    lut.to_csv(OUT / f"lc_class_lut_{OUTYEAR}.csv", index=False, encoding="utf-8-sig")
    l1map = lut.drop_duplicates("L1_CODE").set_index("L1_CODE")["L1_NAME"]
    l3map = lut.drop_duplicates("L3_CODE").set_index("L3_CODE")["L3_NAME"]

    # ---- admin attributes ----
    attr = gpd.read_file(DONGRI, encoding=ENC)
    attr["DR_CD"] = attr["DR_CD"].astype(str).str.zfill(10)
    attr["SIG_CD"] = attr["SIG_CD"].astype(str).str.zfill(5)
    attr["CTPRVN_CD"] = attr["CTPRVN_CD"].astype(str).str.zfill(2)
    attr["EMD_CD"] = attr["DR_CD"].str[:8] + "00"
    a = attr[["DR_CD", "TYPE", "EMD_CD", "DR_KOR_NM",
              "SIG_CD", "SIG_KOR_NM", "CTPRVN_CD", "CTP_KOR_NM"]]

    sea = fine[fine["DR_CD"] == "UNASSIGNED"].copy()
    land = fine[fine["DR_CD"] != "UNASSIGNED"].merge(a, on="DR_CD", how="left")
    land["L1_NAME"] = land["L1_CODE"].map(l1map)
    land["L3_NAME"] = land["L3_CODE"].map(l3map)

    def write_level(keys, name):
        g = (land.groupby(keys + ["L1_CODE", "L1_NAME", "L2_CODE", "L3_CODE", "L3_NAME"],
                          observed=True, dropna=False)["area_ha"].sum().reset_index())
        g = g.sort_values(keys + ["L3_CODE"])
        g.to_csv(OUT / f"lc_area_{name}_{OUTYEAR}.csv", index=False, encoding="utf-8-sig")
        log(f"wrote {name}: {len(g):,} rows, {g[keys[0]].nunique()} units")
        return g

    write_level(["DR_CD", "DR_KOR_NM", "TYPE", "SIG_CD", "CTPRVN_CD"], "dongri")
    write_level(["EMD_CD", "SIG_CD", "SIG_KOR_NM", "CTPRVN_CD", "CTP_KOR_NM"], "emd")
    sig = write_level(["SIG_CD", "SIG_KOR_NM", "CTPRVN_CD", "CTP_KOR_NM"], "sigungu")
    sido = write_level(["CTPRVN_CD", "CTP_KOR_NM"], "sido")

    # ---- report ----
    dr_full = gpd.read_file(DONGRI, encoding=ENC).to_crs(LC_CRS)
    total_admin_ha = dr_full.geometry.area.sum() / 1e4
    total_land_ha = land["area_ha"].sum()
    sea_ha = sea["area_ha"].sum()
    l1tot = land.groupby(["L1_CODE", "L1_NAME"], observed=True)["area_ha"].sum().reset_index()
    rep = [
        f"=== LANDCOVER PREPROCESS REPORT — {YEAR} (GeoPackage vector source) ===",
        f"runtime {time.time()-t0:.0f}s | gpkg merged 세분류 | features streamed {n:,}"
        + (f" [LIMIT {LIMIT}]" if LIMIT else ""),
        f"IMG_DATE year distribution (vintage check): {dict(sorted(vintage.items()))}",
        f"classes: L1={lut['L1_CODE'].nunique()} L2={lut['L2_CODE'].nunique()} "
        f"L3={lut['L3_CODE'].nunique()}",
        "",
        f"land area assigned: {total_land_ha:,.0f} ha",
        f"UNASSIGNED (sea/offshore): {sea_ha:,.0f} ha "
        f"({sea_ha/(total_land_ha+sea_ha)*100:.1f}% of mapped)" if (total_land_ha+sea_ha) else "",
        f"dongri admin total (geometry @{LC_CRS}): {total_admin_ha:,.0f} ha",
        f"coverage Sigma_land/admin: {total_land_ha/total_admin_ha*100:.1f}%"
        + ("  [LIMIT — partial]" if LIMIT else "  (<100% normal if sea/water not in land polys)"),
        "",
        "L1 (대분류) area_ha:",
    ]
    for _, r in l1tot.sort_values("L1_CODE").iterrows():
        rep.append(f"  {int(r['L1_CODE'])} {str(r['L1_NAME']):<12s} {r['area_ha']:>14,.0f} ha")
    rep += [
        "",
        f"levels: 시도 {sido['CTPRVN_CD'].nunique()} | 시군구 {sig['SIG_CD'].nunique()} | "
        f"읍면동 {land['EMD_CD'].nunique()} | 동리 {land['DR_CD'].nunique()}",
        "",
        "NOTE: 2024 edition = merged nationwide 세분류 gpkg (IMG_DATE 2023). Same vector",
        "      representative-point methodology as 2022/2023. Area = planar polygon area @5186.",
    ]
    report = "\n".join(r for r in rep if r is not None)
    (OUT / f"lc_report_{OUTYEAR}.txt").write_text(report, encoding="utf-8")
    print("\n" + report)
    log("DONE")


if __name__ == "__main__":
    main()
