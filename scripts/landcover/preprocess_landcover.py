"""Preprocess Korean land-cover (토지피복지도 세분류) for one year into land-cover
area-by-class tables at ALL administrative levels (시도 / 시군구 / 읍면동 / 동리).

SOURCE  G:/세분류<YEAR>/{일반지역,접경지역}/LC*.gdb
  Each GDB holds one layer per 1:5000 map-sheet, named ``patch<도엽코드>`` (MultiPolygon).
  Fields: L1/L2/L3 _CODE/_NAME (대/중/세분류), Shape_Area (m², native CRS), IMG_DATE.
  CRS: EPSG:5186 (ITRF2000 TM, CM127, FE 200000, FN 600000) — NOT the project's 5179.

JOIN TARGET  data/boundary2024/dongri_2024.shp  (18,816 finest non-overlapping units;
  carries DR_CD[10], TYPE[동/리], SIG_CD[GIR 229], CTPRVN_CD[17] + names). Reprojected
  5179 → 5186 for the join.

METHOD  Representative-point spatial join: each LC polygon is assigned to the dongri whose
  polygon contains the LC polygon's interior point (GDAL PointOnSurface); its native
  Shape_Area is summed by (unit, class). Mirrors the dongri build's methodology;
  boundary-straddle error is small (LC polygons are tiny vs admin units). LC polygons
  whose point falls outside every land unit (sea / 해양 갯벌 / offshore) are tracked as
  UNASSIGNED — reported, never silently dropped (methodology §2.8). No fudge scaling.

  Reads each GDB with a SINGLE osgeo.ogr dataset open (≈25× faster than pyogrio's
  per-layer reopen on these 1000-layer GDBs).

ROLLUPS (all from DR_CD)  동리=DR_CD | 읍면동=DR_CD[:8]+'00' | 시군구=SIG_CD | 시도=CTPRVN_CD

OUTPUT  data/processed/landcover/lc_area_{sido,sigungu,emd,dongri}_<YEAR>.csv  (long, area_ha)
        + lc_class_lut_<YEAR>.csv, lc_report_<YEAR>.txt

Run:  python scripts/landcover/preprocess_landcover.py <YEAR> [--keep-tmp]
"""
from __future__ import annotations

import shutil
import sys
import time
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
from osgeo import ogr

ogr.UseExceptions()

YEAR = sys.argv[1]
KEEP_TMP = "--keep-tmp" in sys.argv

REPO = Path("E:/Yuujeong/CarbonBalance")
SRC_ROOT = Path(f"G:/세분류{YEAR}")
SUBDIRS = ["일반지역", "접경지역"]
DONGRI = REPO / "data/boundary2024/dongri_2024.shp"
TMP = REPO / "data/interim/lc_gdb_tmp"
OUT = REPO / "data/processed/landcover"
LC_CRS = 5186
ENC = "cp949"


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def load_dongri() -> gpd.GeoDataFrame:
    dr = gpd.read_file(DONGRI, encoding=ENC)
    dr["DR_CD"] = dr["DR_CD"].astype(str).str.zfill(10)
    dr = dr.to_crs(LC_CRS)
    dr["geometry"] = dr.geometry.make_valid()
    log(f"dongri: {len(dr)} units -> EPSG:{LC_CRS}")
    return dr[["DR_CD", "geometry"]]


def gdb_list() -> list[Path]:
    gdbs: list[Path] = []
    for sub in SUBDIRS:
        d = SRC_ROOT / sub
        if d.exists():
            gdbs += sorted(d.glob("*.gdb"), key=lambda p: p.name)
    return gdbs


def read_gdb_points(gdb_local: Path, seen: set[str], lut: dict, vintage: dict):
    """Single-open read of all NEW patch layers -> point GeoDataFrame
    (cols L1_CODE,L2_CODE,L3_CODE,area) in EPSG:5186."""
    ds = ogr.Open(str(gdb_local))
    nlyr = ds.GetLayerCount()
    X, Y, L1, L2, L3, AR = [], [], [], [], [], []
    n_new = 0
    for k in range(nlyr):
        L = ds.GetLayerByIndex(k)
        name = L.GetName()
        if name in seen:
            continue
        seen.add(name)
        n_new += 1
        first = True
        for feat in L:
            g = feat.GetGeometryRef()
            if g is None:
                continue
            p = g.PointOnSurface()
            X.append(p.GetX()); Y.append(p.GetY())
            c1 = feat.GetFieldAsString("L1_CODE")
            c2 = feat.GetFieldAsString("L2_CODE")
            c3 = feat.GetFieldAsInteger("L3_CODE")
            L1.append(c1); L2.append(c2); L3.append(c3)
            AR.append(feat.GetFieldAsDouble("Shape_Area"))
            if c3 not in lut:
                lut[c3] = (c1, feat.GetFieldAsString("L1_NAME"),
                           c2, feat.GetFieldAsString("L2_NAME"),
                           feat.GetFieldAsString("L3_NAME"))
            if first:
                d = feat.GetFieldAsString("IMG_DATE")  # 'YYYY/MM/DD...' or ''
                yr = d[:4]
                if yr.isdigit():
                    vintage[yr] = vintage.get(yr, 0) + 1
                first = False
    ds = None
    if not X:
        return None, n_new
    gdf = gpd.GeoDataFrame(
        {"L1_CODE": L1, "L2_CODE": L2, "L3_CODE": np.array(L3, dtype="int32"),
         "area": np.array(AR, dtype="float64")},
        geometry=gpd.points_from_xy(X, Y), crs=LC_CRS)
    return gdf, n_new


def join_agg(pts: gpd.GeoDataFrame, dongri: gpd.GeoDataFrame) -> pd.DataFrame:
    j = gpd.sjoin(pts, dongri, predicate="within", how="left")
    j = j[~j.index.duplicated(keep="first")]
    j["DR_CD"] = j["DR_CD"].fillna("UNASSIGNED")
    return (j.groupby(["DR_CD", "L1_CODE", "L2_CODE", "L3_CODE"], observed=True)["area"]
              .sum().reset_index())


def main() -> None:
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    TMP.mkdir(parents=True, exist_ok=True)
    dongri = load_dongri()
    gdbs = gdb_list()
    log(f"{len(gdbs)} GDBs under {SRC_ROOT}")

    seen: set[str] = set()
    lut: dict = {}
    vintage: dict = {}
    master: list[pd.DataFrame] = []

    for i, gdb in enumerate(gdbs, 1):
        local = TMP / gdb.name
        log(f"[{i}/{len(gdbs)}] {gdb.parent.name}/{gdb.name} copy...")
        if local.exists():
            shutil.rmtree(local)
        shutil.copytree(gdb, local)
        try:
            pts, n_new = read_gdb_points(local, seen, lut, vintage)
            if pts is not None:
                npoly = len(pts)
                agg = join_agg(pts, dongri)
                una = agg.loc[agg["DR_CD"] == "UNASSIGNED", "area"].sum() / 1e4
                master.append(agg)
                log(f"    {n_new} new layers, {npoly:,} polys, unassigned={una:,.0f} ha, "
                    f"elapsed {time.time()-t0:.0f}s")
            else:
                log(f"    no new layers, elapsed {time.time()-t0:.0f}s")
        finally:
            if not KEEP_TMP:
                shutil.rmtree(local, ignore_errors=True)

    # ---- finest aggregate (DR_CD x class) ----
    fine = (pd.concat(master, ignore_index=True)
              .groupby(["DR_CD", "L1_CODE", "L2_CODE", "L3_CODE"], observed=True)["area"]
              .sum().reset_index())
    fine["area_ha"] = fine["area"] / 1e4

    class_lut = pd.DataFrame(
        [(c3, *v) for c3, v in lut.items()],
        columns=["L3_CODE", "L1_CODE", "L1_NAME", "L2_CODE", "L2_NAME", "L3_NAME"]
    ).sort_values(["L1_CODE", "L2_CODE", "L3_CODE"])
    class_lut = class_lut[["L1_CODE", "L1_NAME", "L2_CODE", "L2_NAME", "L3_CODE", "L3_NAME"]]

    # Canonical L1/L2 names: a few source records put the L3 name into the L1_NAME/L2_NAME
    # field (e.g. L3=211 -> L1_NAME "경지정리가 된 논" instead of "농업지역"). L*_CODE is always
    # correct, so pick each code's name by majority vote across its L3 children.
    def canonical(code_col, name_col):
        m = (class_lut.groupby(code_col)[name_col]
             .agg(lambda s: s.value_counts().idxmax()))
        return m
    l1c = canonical("L1_CODE", "L1_NAME")
    l2c = canonical("L2_CODE", "L2_NAME")
    class_lut["L1_NAME"] = class_lut["L1_CODE"].map(l1c)
    class_lut["L2_NAME"] = class_lut["L2_CODE"].map(l2c)
    class_lut.to_csv(OUT / f"lc_class_lut_{YEAR}.csv", index=False, encoding="utf-8-sig")
    l1nm = l1c
    l3nm = class_lut.drop_duplicates("L3_CODE").set_index("L3_CODE")["L3_NAME"]

    # ---- unit attributes ----
    attr = gpd.read_file(DONGRI, encoding=ENC)
    attr["DR_CD"] = attr["DR_CD"].astype(str).str.zfill(10)
    attr["SIG_CD"] = attr["SIG_CD"].astype(str).str.zfill(5)
    attr["CTPRVN_CD"] = attr["CTPRVN_CD"].astype(str).str.zfill(2)
    attr["EMD_CD"] = attr["DR_CD"].str[:8] + "00"
    a = attr[["DR_CD", "TYPE", "EMD_CD", "DR_KOR_NM",
              "SIG_CD", "SIG_KOR_NM", "CTPRVN_CD", "CTP_KOR_NM"]]

    sea = fine[fine["DR_CD"] == "UNASSIGNED"].copy()
    land = fine[fine["DR_CD"] != "UNASSIGNED"].merge(a, on="DR_CD", how="left")
    land["L1_NAME"] = land["L1_CODE"].map(l1nm)
    land["L3_NAME"] = land["L3_CODE"].map(l3nm)

    def write_level(keys, name):
        g = (land.groupby(keys + ["L1_CODE", "L1_NAME", "L2_CODE", "L3_CODE", "L3_NAME"],
                          observed=True, dropna=False)["area_ha"].sum().reset_index())
        g = g.sort_values(keys + ["L3_CODE"])
        g.to_csv(OUT / f"lc_area_{name}_{YEAR}.csv", index=False, encoding="utf-8-sig")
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
        f"=== LANDCOVER PREPROCESS REPORT — {YEAR} ===",
        f"runtime {time.time()-t0:.0f}s | GDBs {len(gdbs)} | patches {len(seen)}",
        f"IMG_DATE year distribution (per-sheet, vintage check): {dict(sorted(vintage.items()))}",
        f"classes: L1={class_lut['L1_CODE'].nunique()} L2={class_lut['L2_CODE'].nunique()} "
        f"L3={class_lut['L3_CODE'].nunique()}",
        "",
        f"land area assigned: {total_land_ha:,.0f} ha",
        f"UNASSIGNED (sea/offshore): {sea_ha:,.0f} ha "
        f"({sea_ha/(total_land_ha+sea_ha)*100:.1f}% of mapped)",
        f"dongri admin total (geometry @5186): {total_admin_ha:,.0f} ha",
        f"coverage Σland/admin: {total_land_ha/total_admin_ha*100:.1f}% "
        f"(<100% normal: roads/water/sea not all in land polygons)",
        "",
        "L1 (대분류) national area_ha:",
    ]
    for _, r in l1tot.sort_values("L1_CODE").iterrows():
        rep.append(f"  {r['L1_CODE']} {r['L1_NAME']:<12s} {r['area_ha']:>14,.0f} ha")
    rep += [
        "",
        f"levels: 시도 {sido['CTPRVN_CD'].nunique()} | 시군구 {sig['SIG_CD'].nunique()} | "
        f"읍면동 {land['EMD_CD'].nunique()} | 동리 {land['DR_CD'].nunique()}",
    ]
    report = "\n".join(rep)
    (OUT / f"lc_report_{YEAR}.txt").write_text(report, encoding="utf-8")
    print("\n" + report)
    log("DONE")


if __name__ == "__main__":
    main()
