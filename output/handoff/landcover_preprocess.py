# -*- coding: utf-8 -*-
"""세분류토지피복도(2019) → lc_{Municipal,Basic,EMD,LI}-2019.csv  (area by admin × 7 LC types, ha).

RUN ON THE DESKTOP THAT HAS THE LANDCOVER SHAPEFILES.
Requires: geopandas, pandas, shapely, pyproj, fiona  (e.g. conda env `carbonBalance`).

Files to bring from the repo (boundaries; GIR = reference, EPSG:5179):
  data/raw/boundaries/metro_gir_2024.shp      (+ .shx/.dbf/.prj)   key CTPRVN_CD (시도, 17)
  data/raw/boundaries/municipal_gir_2024.shp  (+ siblings)         key SIG_CD   (시군구, 229)
  data/boundary2024/dongri_2024.shp           (+ siblings)         key DR_CD    (동리, 18,816; has SIG_CD/CTPRVN_CD)

Landcover source: 환경부 환경공간정보서비스(EGIS) 세분류토지피복지도 2019 (polygon .shp, per-도 tiles).
  → put all tile .shp under LC_DIR below.

STEP 0 first: run with --inspect to print each tile's columns + the classification field's
unique values, THEN set CLASS_FIELD + verify LC_MAP below against your data.
"""
from __future__ import annotations
import argparse, glob, sys, os
from pathlib import Path
import pandas as pd
import geopandas as gpd

# ----------------------------- CONFIG (EDIT) --------------------------------
LC_DIR = "data/raw/landcover_2019"          # folder holding the 세분류 tile .shp files
METRO  = "data/raw/boundaries/metro_gir_2024.shp"
MUNI   = "data/raw/boundaries/municipal_gir_2024.shp"
DONGRI = "data/boundary2024/dongri_2024.shp"
OUT    = "data/processed/second"
CRS    = "EPSG:5179"

# The 세분류(L3) classification NAME field in the landcover shp. Confirm via --inspect.
# Common names: 'L3_NAME', 'L3_CODE', '세분류', 'CL3', 'LV3_NM' ... set the one your data uses.
CLASS_FIELD = "L3_NAME"     # ← VERIFY with --inspect

# 7 target types ← match by keyword in the L3 name (VERIFY against your tile's unique values).
# 환경부 세분류 분류체계: 시가화건조(주거/상업/공업/교통/공공) · 농업(논/밭/…) · 산림 · 초지 · 습지 · 나지 · 수역.
LC_MAP = {
    "road":         ["도로"],                    # 교통지역 도로
    "port":         ["항만"],                    # 교통지역 항만
    "railway":      ["철도"],                    # 교통지역 철도
    "paddy":        ["논"],                      # 농업지역 논(경지정리답/미경지정리답)
    "ranch_farm":   ["목장", "농장", "양식"],     # ⚠ VERIFY: may be 기타재배지/인공초지/목장·양식장
    "urban":        ["주거지역", "상업지역", "공업지역"],  # 시가화건조 (체육/문화 제외 — adjust if needed)
    "env_facility": ["환경기초시설"],            # 공공시설지역 환경기초시설
}
# ---------------------------------------------------------------------------


def classify(name: str):
    if not isinstance(name, str):
        return None
    for t, kws in LC_MAP.items():
        if any(k in name for k in kws):
            return t
    return None   # not one of the 7 → excluded


def load_landcover():
    tiles = sorted(glob.glob(os.path.join(LC_DIR, "*.shp")))
    if not tiles:
        sys.exit(f"no .shp under {LC_DIR}")
    parts = []
    for t in tiles:
        g = gpd.read_file(t)
        if g.crs is None:
            sys.exit(f"{t} has no CRS (.prj missing) — set it before continuing")
        g = g.to_crs(CRS)
        parts.append(g)
        print(f"  loaded {os.path.basename(t)}: {len(g):,} polygons")
    return gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=CRS)


def inspect():
    for t in sorted(glob.glob(os.path.join(LC_DIR, "*.shp"))):
        g = gpd.read_file(t, rows=1)
        print(f"\n{os.path.basename(t)}  crs={g.crs}")
        print("  columns:", list(g.columns))
    # show unique L3 names from the first tile (full read of one tile)
    t0 = sorted(glob.glob(os.path.join(LC_DIR, "*.shp")))[0]
    g0 = gpd.read_file(t0)
    if CLASS_FIELD in g0.columns:
        print(f"\nunique {CLASS_FIELD} ({t0}):")
        print(sorted(g0[CLASS_FIELD].dropna().unique()))
    else:
        print(f"\n⚠ CLASS_FIELD '{CLASS_FIELD}' not found — pick from columns above.")


def aggregate(lc, boundary, key, name_cols, out_path):
    """Overlay intersection lc×boundary → area_ha summed by (key × lc_type)."""
    bcols = [key] + name_cols + ["geometry"]
    b = boundary[bcols].copy()
    # intersection; keep only needed attrs to limit memory
    inter = gpd.overlay(lc[["lc_type", "geometry"]], b, how="intersection",
                        keep_geom_type=True)
    inter["area_ha"] = inter.geometry.area / 10_000.0      # m² → ha (EPSG:5179 metres)
    agg = (inter.groupby([key] + name_cols + ["lc_type"], dropna=False)["area_ha"]
           .sum().reset_index())
    wide = (agg.pivot_table(index=[key] + name_cols, columns="lc_type",
                            values="area_ha", aggfunc="sum", fill_value=0.0).reset_index())
    for t in LC_MAP:                          # ensure all 7 columns exist
        if t not in wide.columns:
            wide[t] = 0.0
    wide["total_ha"] = wide[list(LC_MAP)].sum(axis=1)
    wide["year"] = 2019
    wide.to_csv(out_path, index=False, encoding="utf-8-sig")
    print(f"  -> {out_path}  rows={len(wide)}  Σtotal_ha={wide['total_ha'].sum():,.0f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inspect", action="store_true", help="print columns + L3 names, then exit")
    ap.add_argument("--scales", default="metro,basic,emd,li",
                    help="which scales to build (comma list)")
    args = ap.parse_args()
    if args.inspect:
        inspect(); return

    Path(OUT).mkdir(parents=True, exist_ok=True)
    print("loading landcover tiles...")
    lc = load_landcover()
    lc["lc_type"] = lc[CLASS_FIELD].map(classify)
    n0 = len(lc)
    lc = lc[lc.lc_type.notna()].copy()
    print(f"  kept {len(lc):,}/{n0:,} polygons matching the 7 types "
          f"({sorted(lc.lc_type.unique())})")

    scales = set(args.scales.split(","))
    if "metro" in scales:
        m = gpd.read_file(METRO).to_crs(CRS)
        m["CTPRVN_CD"] = m["CTPRVN_CD"].astype(str).str.zfill(2)
        aggregate(lc, m, "CTPRVN_CD", ["CTP_KOR_NM"], f"{OUT}/lc_Municipal-2019.csv")
    if "basic" in scales:
        mu = gpd.read_file(MUNI).to_crs(CRS)
        mu["SIG_CD"] = mu["SIG_CD"].astype(str).str.zfill(5)
        aggregate(lc, mu, "SIG_CD", ["SIG_KOR_NM"], f"{OUT}/lc_Basic-2019.csv")
    if "emd" in scales or "li" in scales:
        dr = gpd.read_file(DONGRI).to_crs(CRS)
        dr["DR_CD"] = dr["DR_CD"].astype(str).str.zfill(10)
        if "emd" in scales:
            aggregate(lc, dr[dr.TYPE == "동"], "DR_CD",
                      ["DR_KOR_NM", "SIG_CD", "CTPRVN_CD"], f"{OUT}/lc_EMD-2019.csv")
        if "li" in scales:
            aggregate(lc, dr[dr.TYPE == "리"], "DR_CD",
                      ["DR_KOR_NM", "SIG_CD", "CTPRVN_CD"], f"{OUT}/lc_LI-2019.csv")
    print("done. (raw landcover preserved; processed outputs in", OUT, ")")


if __name__ == "__main__":
    main()
