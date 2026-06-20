"""Preprocess Korean land-cover from a RASTERIZED 세분류 GeoTIFF (1 m, EPSG:5186)
into land-cover area-by-class tables at ALL admin levels (시도/시군구/읍면동/동리).

Used for years whose source VECTOR was deleted and only the user's ArcGIS-made
nationwide raster survives:
  2020 -> G:/FinalRaster/LC2020_withborder.tif   (16-bit, ~13 GB)
  2021 -> G:/FinalRaster/LC2021_withborder.tif   (32-bit, ~26 GB)

RASTER  643,756 x 613,704 px @ 1 m, EPSG:5186 (PCS_ITRF2000_TM, CM127 FE200k FN600k),
  PixelType unsigned integer, NoData = 65535. Pixel VALUE == 세분류 L3 code (111..799),
  990/999 = 미분류. Area of a class in a unit = (#pixels) x 1 m^2 -> /1e4 = ha.

METHOD  Zonal histogram by per-BLOCK on-the-fly rasterization. dongri_2024 (18,816 finest
  units, reprojected 5179->5186, integer ZIDX) is rasterized — within the exact LC
  geotransform — only for the polygons intersecting each block window (GPKG rtree filter).
  A pixel is assigned to the dongri whose polygon contains the pixel CENTER (GDAL default,
  ALL_TOUCHED=off) — the raster analogue of the vector pipeline's representative-point join,
  and exactly mirrors how the LC raster itself was burned. dongri are non-overlapping
  (minimal tiling) so no pixel is double-counted; block windows are disjoint and tile the
  grid, so each pixel is written exactly once (in its own block). Pixels whose center is
  outside every land unit (sea/offshore) are tracked as UNASSIGNED — reported, never dropped
  (methodology 2.8). No fudge scaling.

INTERNAL CHECK  sum over (all zones + UNASSIGNED) of class c == direct histogram of class c
  over the same valid pixels (asserted). Coverage Sigma_land / admin-geometry reported.

ROLLUPS (all from DR_CD)  동리=DR_CD | 읍면동=DR_CD[:8]+'00' | 시군구=SIG_CD | 시도=CTPRVN_CD

OUTPUT  data/processed/landcover/lc_area_{sido,sigungu,emd,dongri}_<YEAR>.csv (long, area_ha)
        + lc_class_lut_<YEAR>.csv, lc_report_<YEAR>.txt

Run:  python preprocess_landcover_raster.py <YEAR> <RASTER.tif> [--block N] [--bbox minx,miny,maxx,maxy]
  --bbox limits processing to a sub-window (TEST mode): runs the full accumulation + self-check
         on just that window, fast, before committing to the multi-hour national run.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # Korean report on cp949 console
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import geopandas as gpd
import numpy as np
import pandas as pd
from osgeo import gdal, ogr, osr

gdal.UseExceptions()
ogr.UseExceptions()

# ---- args ----
YEAR = sys.argv[1]
RASTER = sys.argv[2]
BLOCK = 8192
BBOX = None
DECIMATE = 1    # >1 => read each block decimated by this factor (process at DECIMATE-m res)
for i, a in enumerate(sys.argv):
    if a == "--block":
        BLOCK = int(sys.argv[i + 1])
    if a == "--bbox":
        BBOX = [float(x) for x in sys.argv[i + 1].split(",")]
    if a == "--decimate":
        DECIMATE = int(sys.argv[i + 1])

OUTYEAR = YEAR + ("_TEST" if BBOX else "")   # TEST runs never clobber real outputs

REPO = Path("E:/Yuujeong/CarbonBalance")
DONGRI = REPO / "data/boundary2024/dongri_2024.shp"
OUT = REPO / "data/processed/landcover"
TMP = REPO / "data/interim/lc_raster_tmp"
LC_CRS = 5186
NODATA = 65535
ENC = "cp949"

L1NAME = {100: "시가화/건조지역", 200: "농업지역", 300: "산림지역", 400: "초지",
          500: "습지", 600: "나지", 700: "수역", 900: "미분류"}


def log(m: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {m}", flush=True)


def derive_l1l2(v: int):
    """raster value (세분류 L3 code) -> (L1, L2). Non-standard/990/999/<100 -> 미분류(900)."""
    if 100 <= v <= 799:
        return (v // 100) * 100, (v // 10) * 10
    return 900, 990


def build_zone_gpkg() -> tuple[str, gpd.GeoDataFrame]:
    """dongri -> 5186, integer ZIDX, written to a temp GPKG (rtree) for fast block filter."""
    dr = gpd.read_file(DONGRI, encoding=ENC)
    dr["DR_CD"] = dr["DR_CD"].astype(str).str.zfill(10)
    dr = dr.to_crs(LC_CRS)
    dr["geometry"] = dr.geometry.make_valid()
    dr = dr.reset_index(drop=True)
    dr["ZIDX"] = np.arange(len(dr), dtype="int32")
    TMP.mkdir(parents=True, exist_ok=True)
    gpkg = str(TMP / f"dongri_5186_{YEAR}.gpkg")
    dr[["ZIDX", "DR_CD", "geometry"]].to_file(gpkg, driver="GPKG")
    log(f"zone gpkg: {len(dr)} dongri -> EPSG:{LC_CRS}  {gpkg}")
    return gpkg, dr


def main() -> None:
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)

    # ---- raster ----
    ds = gdal.Open(RASTER)
    band = ds.GetRasterBand(1)
    gt = ds.GetGeoTransform()
    nx, ny = ds.RasterXSize, ds.RasterYSize
    px = abs(gt[1]) * DECIMATE                       # effective (decimated) pixel size, m
    pix_area_m2 = abs(gt[1] * gt[5]) * DECIMATE * DECIMATE   # area per decimated cell, m^2
    log(f"raster {Path(RASTER).name}: {nx}x{ny} src px, decimate {DECIMATE} -> {px} m cells, "
        f"area/cell {pix_area_m2} m^2, dtype {gdal.GetDataTypeName(band.DataType)}, "
        f"nodata {band.GetNoDataValue()}")

    gpkg, dr = build_zone_gpkg()
    NZ = len(dr)
    zds = ogr.Open(gpkg)
    zlyr = zds.GetLayer(0)
    srs = osr.SpatialReference(); srs.ImportFromEPSG(LC_CRS)

    # ---- class index = raw pixel value itself (세분류 L3 code, 0..999) ----
    # Every valid value is KEPT as its own L3; L1/L2 are derived from the code hierarchy later
    # (and re-normalised by fix_class_names.py, identical to 2022/2023). No value is folded into
    # 미분류 by this script, so non-canonical edge codes (e.g. 114) stay in their correct L1.
    canon = pd.read_csv(OUT / "lc_class_lut_2023.csv")
    NC = 1000
    log(f"classes: value-as-L3 (NC {NC}); zones {NZ} (+UNASSIGNED)")

    acc = np.zeros((NZ + 1) * NC, dtype="int64")      # row z in [0..NZ]; NZ = UNASSIGNED
    direct = np.zeros(NC, dtype="int64")              # independent global histogram (vs vat.dbf)

    # ---- block grid ----
    if BBOX:
        minx, miny, maxx, maxy = BBOX
        x0 = max(0, int((minx - gt[0]) / gt[1]))
        x1 = min(nx, int((maxx - gt[0]) / gt[1]) + 1)
        y0 = max(0, int((maxy - gt[3]) / gt[5]))      # gt[5] < 0
        y1 = min(ny, int((miny - gt[3]) / gt[5]) + 1)
        log(f"TEST bbox -> cols[{x0}:{x1}] rows[{y0}:{y1}]")
    else:
        x0, x1, y0, y1 = 0, nx, 0, ny
    xr = list(range(x0, x1, BLOCK))
    yr = list(range(y0, y1, BLOCK))
    nblk = len(xr) * len(yr)
    log(f"block {BLOCK} -> {nblk} blocks  (cols {x0}:{x1} rows {y0}:{y1})")

    mem = gdal.GetDriverByName("MEM")
    done = 0; npix_valid = 0; t_io = 0.0
    for yoff in yr:
        ys = min(BLOCK, ny - yoff)
        for xoff in xr:
            xs = min(BLOCK, nx - xoff)
            # decimated buffer dims; nearest-resample read at DECIMATE-m cells (1 pass, no warp)
            bxs = max(1, round(xs / DECIMATE)); bys = max(1, round(ys / DECIMATE))
            ox = gt[0] + xoff * gt[1]; oy = gt[3] + yoff * gt[5]
            wminx = ox; wmaxx = ox + xs * gt[1]
            wmaxy = oy; wminy = oy + ys * gt[5]
            # decimated cell geotransform (so zone raster aligns 1:1 with the decimated LC)
            wgt = (ox, xs * gt[1] / bxs, 0.0, oy, 0.0, ys * gt[5] / bys)

            ti = time.time()
            lc = band.ReadAsArray(xoff, yoff, xs, ys, buf_xsize=bxs, buf_ysize=bys)
            t_io += time.time() - ti
            valid = lc != NODATA
            nv = int(valid.sum())
            done += 1
            if nv == 0:
                continue

            # rasterize only dongri intersecting this window, at the decimated grid
            zlyr.SetSpatialFilterRect(wminx, wminy, wmaxx, wmaxy)
            zblk = np.full((bys, bxs), -1, dtype="int32")
            if zlyr.GetFeatureCount() > 0:
                zr = mem.Create("", bxs, bys, 1, gdal.GDT_Int32)
                zr.SetGeoTransform(wgt); zr.SetProjection(srs.ExportToWkt())
                zb = zr.GetRasterBand(1); zb.SetNoDataValue(-1); zb.Fill(-1)
                gdal.RasterizeLayer(zr, [1], zlyr, options=["ATTRIBUTE=ZIDX"])
                zblk = zb.ReadAsArray()
                zr = None

            v = lc[valid].astype(np.int64)
            v[(v < 0) | (v > 999)] = 990                # 32-bit safety: stray value -> 미분류
            z = zblk[valid]
            zrow = np.where(z < 0, NZ, z).astype("int64")   # UNASSIGNED -> row NZ
            combined = zrow * NC + v
            acc += np.bincount(combined, minlength=(NZ + 1) * NC)
            direct += np.bincount(v, minlength=NC)
            npix_valid += nv

            if done % 200 == 0:
                log(f"  block {done}/{nblk}  valid_px {npix_valid:,}  io {t_io:.0f}s  "
                    f"elapsed {time.time()-t0:.0f}s")
    zds = None; ds = None

    acc2d = acc.reshape(NZ + 1, NC)
    # ---- conservation check: every valid pixel landed in exactly one (zone,class) cell ----
    if acc.sum() != npix_valid or acc2d.sum(axis=0).sum() != direct.sum():
        raise SystemExit(f"CONSERVATION FAILED: acc {acc.sum():,} vs valid {npix_valid:,}")
    # acc2d.sum(axis=0) == direct holds by construction; the meaningful test is the next one.
    log(f"conservation OK: {npix_valid:,} valid px == acc total")

    # ---- INDEPENDENT cross-check: my global histogram vs ArcGIS .vat.dbf, compared in HECTARES
    # (area is DECIMATE-invariant: my cells × cell-area ≈ vat 1 m² px × count) ----
    vat_path = RASTER + ".vat.dbf"
    vat_msg = "vat.dbf not found — skipped"
    if not BBOX and Path(vat_path).exists():
        try:
            import pyogrio
            vat = pyogrio.read_dataframe(vat_path)
            vatc = vat.groupby(vat["Value"].astype(int))["Count"].sum()
            vatc = vatc[(vatc.index >= 0) & (vatc.index < 1000)]
            vat_ha = vatc / 1e4                                    # 1 m² px -> ha
            mine_ha = pd.Series(direct[:1000]) * pix_area_m2 / 1e4  # decimated cells -> ha
            mine_ha = mine_ha[mine_ha > 0]
            tot_mine = float(mine_ha.sum()); tot_vat = float(vat_ha.sum())
            # per-value relative deviation > 2% on classes with >100 ha
            big = sorted(set(vatc.index[vatc / 1e4 > 100]))
            dev = {int(i): round((float(mine_ha.get(i, 0)) - float(vat_ha.get(i, 0)))
                                 / max(1.0, float(vat_ha.get(i, 0))) * 100, 1) for i in big}
            worst = sorted(dev.items(), key=lambda kv: -abs(kv[1]))[:6]
            vat_msg = (f"vat.dbf(1m) vs my{'@%dm' % px if DECIMATE > 1 else ''}: total {tot_mine:,.0f} "
                       f"vs {tot_vat:,.0f} ha (delta {(tot_mine-tot_vat)/tot_vat*100:+.2f}%); "
                       f"worst per-class dev%: {worst}")
        except Exception as e:
            vat_msg = f"vat.dbf cross-check errored (non-fatal): {e}"
    log(vat_msg)

    noncanon_codes = set(int(c) for c in canon["L3_CODE"].dropna().astype(int)) | {990, 999}
    nc_px = int(direct[[i for i in range(1000) if i not in noncanon_codes and direct[i] > 0]].sum())
    log(f"non-canonical L3 pixels (edge codes kept, not 미분류): {nc_px:,} "
        f"({nc_px*pix_area_m2/1e4:,.1f} ha)")

    # ---- assemble fine (DR_CD x value) ----
    nz = np.argwhere(acc2d > 0)                        # (zrow, value) pairs with count>0
    fine = pd.DataFrame({"zrow": nz[:, 0], "L3_CODE": nz[:, 1],
                         "count": acc2d[nz[:, 0], nz[:, 1]]})
    fine["area_ha"] = fine["count"] * pix_area_m2 / 1e4
    l1l2 = fine["L3_CODE"].map(lambda v: derive_l1l2(int(v)))
    fine["L1_CODE"] = [a for a, _ in l1l2]
    fine["L2_CODE"] = [b for _, b in l1l2]

    # zrow -> DR_CD (NZ = UNASSIGNED)
    zmap = dr[["ZIDX", "DR_CD"]].set_index("ZIDX")["DR_CD"]
    fine["DR_CD"] = fine["zrow"].map(lambda z: "UNASSIGNED" if z == NZ else zmap.get(z))

    fine = (fine.groupby(["DR_CD", "L1_CODE", "L2_CODE", "L3_CODE"], as_index=False)["area_ha"]
                .sum())

    # ---- class LUT (names from canonical; raster-only codes labelled) ----
    cl = canon.dropna(subset=["L3_CODE"]).copy()
    cl["L3_CODE"] = cl["L3_CODE"].astype(int)
    l3nm = cl.drop_duplicates("L3_CODE").set_index("L3_CODE")["L3_NAME"]
    l2nm = cl.drop_duplicates("L2_CODE").set_index("L2_CODE")["L2_NAME"] if "L2_NAME" in cl else {}
    present = sorted(fine["L3_CODE"].unique())
    lut = pd.DataFrame({"L3_CODE": present})
    lut["L1_CODE"] = lut["L3_CODE"].map(lambda v: derive_l1l2(int(v))[0])
    lut["L2_CODE"] = lut["L3_CODE"].map(lambda v: derive_l1l2(int(v))[1])
    lut["L1_NAME"] = lut["L1_CODE"].map(L1NAME)
    lut["L2_NAME"] = lut["L2_CODE"].map(lambda c: (l2nm.get(c) if hasattr(l2nm, "get") else None))
    lut["L3_NAME"] = lut["L3_CODE"].map(lambda c: l3nm.get(c, f"기타(코드{c})"))
    lut = lut[["L1_CODE", "L1_NAME", "L2_CODE", "L2_NAME", "L3_CODE", "L3_NAME"]]
    lut.to_csv(OUT / f"lc_class_lut_{OUTYEAR}.csv", index=False, encoding="utf-8-sig")

    l1map = lut.drop_duplicates("L1_CODE").set_index("L1_CODE")["L1_NAME"]
    l3map = lut.drop_duplicates("L3_CODE").set_index("L3_CODE")["L3_NAME"]

    # ---- admin attributes (same as vector pipeline) ----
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
        f"=== LANDCOVER PREPROCESS REPORT — {YEAR} (RASTER source) ===",
        f"runtime {time.time()-t0:.0f}s | raster {Path(RASTER).name} | "
        f"{nx}x{ny}@{px}m EPSG:{LC_CRS} | blocks {done}{' [TEST bbox]' if BBOX else ''}",
        f"valid pixels {npix_valid:,} ({npix_valid*pix_area_m2/1e4:,.0f} ha mapped)",
        f"classes present: L1={lut['L1_CODE'].nunique()} L2={lut['L2_CODE'].nunique()} "
        f"L3={lut['L3_CODE'].nunique()}",
        f"validation: {vat_msg}",
        f"non-canonical L3 (edge codes kept in their L1): {nc_px:,} px "
        f"({nc_px*pix_area_m2/1e4:,.1f} ha)",
        "",
        f"land area assigned: {total_land_ha:,.0f} ha",
        f"UNASSIGNED (sea/offshore): {sea_ha:,.0f} ha "
        f"({sea_ha/(total_land_ha+sea_ha)*100:.1f}% of mapped)" if (total_land_ha+sea_ha) else "",
        f"dongri admin total (geometry @{LC_CRS}): {total_admin_ha:,.0f} ha",
        f"coverage Sigma_land/admin: {total_land_ha/total_admin_ha*100:.1f}%"
        + ("  [TEST bbox — partial]" if BBOX else "  (<100% normal if sea/water not in land polys)"),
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
        "NOTE: source = user's ArcGIS-rasterized 세분류 GeoTIFF (1 m, EPSG:5186); the original",
        "      vector for this edition was deleted. Pixel value == 세분류 L3 code; area = pixel",
        "      count x 1 m^2. Method differs from 2022/2023 (vector point-join) but assignment",
        "      rule (pixel center in dongri) is the raster analogue. Filename-year provenance has",
        "      ArcGIS rename history (see decision log); treated as the YEAR edition per user labels.",
        "      L1/L2 codes+names are finalized by fix_class_names.py (hierarchy from L3), as 2022/2023.",
    ]
    report = "\n".join(r for r in rep if r is not None)
    (OUT / f"lc_report_{OUTYEAR}.txt").write_text(report, encoding="utf-8")
    print("\n" + report)
    log("DONE")


if __name__ == "__main__":
    main()
