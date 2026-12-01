#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
탄소수지논문 모델 2021–2023 시계열 → GIS 탑재용 export (시스템 연계 전달).
용어(2026-12-02 통일): balance(순수지)·emission(총배출)·removal(흡수) + 연도.

GPKG carbon_balance_2021_2023.gpkg (EPSG:5179) — 연도 wide 컬럼(지오메트리 1회 저장):
  · balance_dongri(18,816)+pop2019 · balance_emd(5,066) · balance_sig(229) · balance_sido(17)
  **단위: 전 스케일 tCO2eq 통일**(2026-12-02; 1 Gg = 1,000 t)
+ Shapefile(shp/, 10자 필드 E21_T·B21_T·RMV_T, UTF-8 .cpg) + WGS84 GeoJSON(지표×{emd,sig,sido} 6종).
조인 매칭률·연도별 4스케일 전국합 교차검증 → validation 리포트. 실행: geo-ml3, repo 루트.
"""
import os
import sys
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import pandas as pd
import geopandas as gpd
from shapely.ops import unary_union

OUT_DIR = sys.argv[1] if len(sys.argv) > 1 else \
    "deliverables/carbon_map_system_v2.0_20261202/03_output/gis"
VAL_DIR = os.path.join(os.path.dirname(OUT_DIR), "validation")
SHP_DIR = os.path.join(OUT_DIR, "shp")
os.makedirs(SHP_DIR, exist_ok=True)
os.makedirs(VAL_DIR, exist_ok=True)
GPKG = os.path.join(OUT_DIR, "carbon_balance_2021_2023.gpkg")
if os.path.exists(GPKG):
    os.remove(GPKG)
YEARS = [2021, 2022, 2023]
PB = "data/processed/paper_budget"

lines = []
def log(s=""):
    print(s); lines.append(s)


def polygonal(geom):
    if geom is None or geom.geom_type in ("Polygon", "MultiPolygon"):
        return geom
    if geom.geom_type == "GeometryCollection":
        polys = [g for g in geom.geoms if g.geom_type in ("Polygon", "MultiPolygon")]
        if polys:
            return unary_union(polys)
    return geom


log("=== GIS export — carbon_balance_2021_2023.gpkg (EPSG:5179) ===")
dongri = pd.read_csv(f"{PB}/balance_dongri_2021_2023.csv", dtype={"DR_CD": str, "SIG_CD": str, "CTPRVN_CD": str})
emd = pd.read_csv(f"{PB}/balance_emd_2021_2023.csv", dtype={"EMD_CD": str, "SIG_CD": str, "CTPRVN_CD": str})
sig = pd.read_csv(f"{PB}/balance_sig_2021_2023.csv", dtype={"SIG_CD": str, "CTPRVN_CD": str})
sido = pd.read_csv(f"{PB}/balance_sido_2021_2023.csv", dtype={"CTPRVN_CD": str})


def widen(df, key, cols, suffix):
    """long(year) → wide: {col}_{year}{suffix}. removal은 연도상수 → 1개 컬럼."""
    out = None
    for y in YEARS:
        d = df[df.year == y][key + cols].copy()
        d = d.rename(columns={c: f"{c.split('_')[0]}_{y}{suffix}" for c in cols})
        out = d if out is None else out.merge(d, on=key, how="outer")
    rm_col = "removal_t" if suffix == "_t" else "removal_Gg"
    rm = df[df.year == YEARS[-1]][key + [rm_col]].rename(
        columns={rm_col: "removal" + suffix})
    return out.merge(rm, on=key, how="outer")


# ---------- 1. dongri (동리, tCO2) ----------
fw = widen(dongri, ["DR_CD"], ["emission_t", "balance_t"], "_t")
meta = dongri[dongri.year == YEARS[-1]][["DR_CD", "DR_KOR_NM", "TYPE", "SIG_CD", "SIG_KOR_NM",
                                         "CTPRVN_CD", "CTP_KOR_NM", "area_ha", "Population"]]
fw = meta.rename(columns={"Population": "pop2019"}).merge(fw, on="DR_CD", how="outer")
geo = gpd.read_file("data/boundary2024/dongri_2024.shp")
geo["geometry"] = geo.geometry.make_valid().apply(polygonal)
geo["DR_CD"] = geo.DR_CD.astype(str)
gf = geo[["DR_CD", "geometry"]].merge(fw, on="DR_CD", how="left")
log(f"[dongri] 경계 {len(geo):,} -> 매칭 {gf.emission_2023_t.notna().sum():,} / 미매칭 {gf.emission_2023_t.isna().sum()}")
gf.to_file(GPKG, layer="balance_dongri", driver="GPKG")
log("[saved] layer balance_dongri (tCO2, 흡수 음수, 연도 wide)")

# ---------- 2. emd (읍면동, tCO2) ----------
ew = widen(emd, ["EMD_CD"], ["emission_t", "balance_t"], "_t")
ew = emd[emd.year == YEARS[-1]][["EMD_CD", "SIG_CD", "SIG_KOR_NM", "CTPRVN_CD"]].merge(ew, on="EMD_CD", how="outer")
ge = gpd.read_file("data/boundary2024/emd.shp", encoding="cp949").set_crs(epsg=5179, allow_override=True)
ge["geometry"] = ge.geometry.make_valid().apply(polygonal)
ge["EMD_CD"] = ge.EMD_CD.astype(str).str.zfill(8)
ge = ge[["EMD_CD", "EMD_KOR_NM", "geometry"]].merge(ew, on="EMD_CD", how="left")
log(f"[emd] 경계 {len(ge):,} -> 매칭 {ge.emission_2023_t.notna().sum():,} / 미매칭 {ge.emission_2023_t.isna().sum()}")
ge.to_file(GPKG, layer="balance_emd", driver="GPKG")
log("[saved] layer balance_emd (tCO2, 흡수 음수, 연도 wide)")

# ---------- 3. 시군구 (tCO2) ----------
sw = widen(sig, ["SIG_CD"], ["emission_t", "balance_t"], "_t")
sw = sig[sig.year == YEARS[-1]][["SIG_CD", "SIG_KOR_NM", "CTPRVN_CD"]].merge(sw, on="SIG_CD", how="outer")
gs = gpd.read_file("data/raw/boundaries/municipal_gir_2024.shp").set_crs(epsg=5179, allow_override=True)
gs["geometry"] = gs.geometry.make_valid().apply(polygonal)
gs["SIG_CD"] = gs.SIG_CD.astype(str).str.zfill(5)
gs = gs[["SIG_CD", "geometry"]].merge(sw, on="SIG_CD", how="left")
log(f"[sig] 경계 {len(gs)} -> 매칭 {gs.emission_2023_t.notna().sum()} / 미매칭 {gs.emission_2023_t.isna().sum()}")
gs.to_file(GPKG, layer="balance_sig", driver="GPKG")
log("[saved] layer balance_sig (tCO2)")

# ---------- 4. 시도 (tCO2) ----------
dw = widen(sido, ["CTPRVN_CD"], ["emission_t", "balance_t"], "_t")
dw = sido[sido.year == YEARS[-1]][["CTPRVN_CD", "CTP_KOR_NM"]].merge(dw, on="CTPRVN_CD", how="outer")
gm = gpd.read_file("data/raw/boundaries/metro_gir_2024.shp").set_crs(epsg=5179, allow_override=True)
gm["geometry"] = gm.geometry.make_valid().apply(polygonal)
gm["CTPRVN_CD"] = gm.CTPRVN_CD.astype(str).str.zfill(2)
gm = gm[["CTPRVN_CD", "geometry"]].merge(dw, on="CTPRVN_CD", how="left")
log(f"[sido] 경계 {len(gm)} -> 매칭 {gm.emission_2023_t.notna().sum()} / 미매칭 {gm.emission_2023_t.isna().sum()}")
gm.to_file(GPKG, layer="balance_sido", driver="GPKG")
log("[saved] layer balance_sido (tCO2)")

# ---------- 5. 교차검증: 연도별 4스케일 전국합 ----------
for y in YEARS:
    t_d = gf[f"emission_{y}_t"].sum() / 1e3
    t_e = ge[f"emission_{y}_t"].sum() / 1e3
    t_s = gs[f"emission_{y}_t"].sum() / 1e3
    t_m = gm[f"emission_{y}_t"].sum() / 1e3
    diffs = max(abs(t_d - t_e), abs(t_e - t_s), abs(t_s - t_m))
    log(f"[교차검증 {y} emission Gg환산] dongri={t_d:,.1f}  emd={t_e:,.1f}  sig={t_s:,.1f}  sido={t_m:,.1f}  "
        f"max|diff|={diffs:,.3f}")

# ---------- 6. WGS84 GeoJSON — 지표(emission/balance)×스케일(dongri/emd/sig/sido) 분리 파일 ----------
# balance 파일에 removal 동반(balance=emission+removal). ⚠dongri는 풀해상도 18,816 폴리곤 — 대용량.
GJ = [("dongri", gf, "_t", ["DR_CD", "DR_KOR_NM", "TYPE", "SIG_CD", "SIG_KOR_NM", "CTPRVN_CD"]),
      ("emd", ge, "_t", ["EMD_CD", "EMD_KOR_NM", "SIG_CD", "SIG_KOR_NM", "CTPRVN_CD"]),
      ("sig", gs, "_t", ["SIG_CD", "SIG_KOR_NM", "CTPRVN_CD"]),
      ("sido", gm, "_t", ["CTPRVN_CD", "CTP_KOR_NM"])]
for key, layer, suf, meta_cols in GJ:
    w = layer.to_crs(4326)
    for metric in ["emission", "balance"]:
        cols = [c for c in meta_cols if c in w.columns] + [f"{metric}_{y}{suf}" for y in YEARS]
        if metric == "balance":
            cols += ["removal" + suf]
        p = os.path.join(OUT_DIR, f"{metric}_{key}_2021_2023_wgs84.geojson")
        try:
            w[cols + ["geometry"]].to_file(p, driver="GeoJSON", COORDINATE_PRECISION=6)
        except Exception:
            w[cols + ["geometry"]].to_file(p, driver="GeoJSON")
        log(f"[saved] {metric}_{key}_2021_2023_wgs84.geojson ({len(w)} features, EPSG:4326)")

# ---------- 7. Shapefile (10자 필드) ----------
def shp_rename(cols, suffix):
    ren = {}
    for c in cols:
        if c.startswith("emission_"):
            ren[c] = f"E{c.split('_')[1][2:]}{suffix}"     # emission_2021_t -> E21_T
        elif c.startswith("balance_"):
            ren[c] = f"B{c.split('_')[1][2:]}{suffix}"     # balance_2021_t -> B21_T
        elif c.startswith("removal"):
            ren[c] = f"RMV{suffix}"
    return ren


for fname, layer, suf in [("balance_dongri_2021_2023", gf, "_T"), ("balance_emd_2021_2023", ge, "_T"),
                          ("balance_sig_2021_2023", gs, "_T"), ("balance_sido_2021_2023", gm, "_T")]:
    ren = shp_rename(layer.columns, suf)
    layer.rename(columns=ren).to_file(os.path.join(SHP_DIR, f"{fname}.shp"),
                                      driver="ESRI Shapefile", encoding="utf-8")
    log(f"[saved] shp/{fname}.shp  필드매핑: " + "  ".join(f"{k}->{v}" for k, v in ren.items()))

with open(os.path.join(VAL_DIR, "gis_export_report.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines) + "\n")
log(f"[report] {VAL_DIR}/gis_export_report.txt")
log("done")
