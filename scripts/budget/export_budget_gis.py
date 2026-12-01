#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
탄소수지 산정 결과 → GIS 탑재용 GeoPackage/GeoJSON export (시스템 연계 전달용).

레이어 (carbon_budget_2023.gpkg, EPSG:5179):
  · dongri_budget_2023    — 동리 18,816 폴리곤 + dongri_carbon_budget.csv v0.2 (단위 tCO2)
  · municipal_budget_2023 — 시군구 229 폴리곤 + budget_municipal_ts.csv 2023 (단위 Gg CO2eq)
  · metro_budget_2023     — 시도 17 폴리곤 + budget_metro_ts.csv 2023 (단위 Gg CO2eq)
  · ets_sites_point       — ETS 사업장 포인트 1,971 (보완 레이어, tCO2)
+ 웹용 WGS84 GeoJSON: metro/municipal (dongri는 용량상 gpkg만).
+ Shapefile (shp/, EPSG:5179, UTF-8 .cpg): 동일 3개 레이어 — dbf 10자 제한으로 필드명 축약
  (매핑은 리포트·README 참조. _T=tCO2, _GG=Gg CO2eq).

조인 매칭률·전국합 교차검증을 stdout + validation 리포트로 출력 (geospatial §G.3).
실행: repo 루트에서  "$RENDERPY" scripts/budget/export_budget_gis.py [출력폴더]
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


def polygonal(geom):
    """make_valid가 만든 GeometryCollection에서 폴리곤 성분만 유지 (shp는 혼합타입 불가)."""
    if geom is None or geom.geom_type in ("Polygon", "MultiPolygon"):
        return geom
    if geom.geom_type == "GeometryCollection":
        polys = [g for g in geom.geoms if g.geom_type in ("Polygon", "MultiPolygon")]
        if polys:
            return unary_union(polys)
    return geom

OUT_DIR = sys.argv[1] if len(sys.argv) > 1 else "deliverables/carbon_map_system_v1.0_20261201/03_output/gis"
VAL_DIR = os.path.join(os.path.dirname(OUT_DIR), "validation")
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(VAL_DIR, exist_ok=True)
GPKG = os.path.join(OUT_DIR, "carbon_budget_2023.gpkg")
SHP_DIR = os.path.join(OUT_DIR, "shp")
os.makedirs(SHP_DIR, exist_ok=True)
if os.path.exists(GPKG):
    os.remove(GPKG)
YEAR = 2023

lines = []
def log(s=""):
    print(s); lines.append(s)

log(f"=== GIS export — carbon_budget_{YEAR}.gpkg (EPSG:5179) ===")

# ---------- 1. dongri (최종 결과물, tCO2) ----------
geo = gpd.read_file("data/boundary2024/dongri_2024.shp")
geo["geometry"] = geo.geometry.make_valid().apply(polygonal)
nonpoly = (~geo.geometry.geom_type.isin(["Polygon", "MultiPolygon"])).sum()
log(f"[geometry] dongri make_valid+폴리곤화: 비폴리곤 잔존 {nonpoly}")
geo["DR_CD"] = geo.DR_CD.astype(str)
keep = [c for c in ["DR_CD", "DR_KOR_NM", "DR_ENG_NM", "TYPE", "SIG_CD", "SIG_KOR_NM",
                    "CTPRVN_CD", "CTP_KOR_NM", "area_ha"] if c in geo.columns]
geo = geo[keep + ["geometry"]]
bud = pd.read_csv("data/processed/budget/dongri_carbon_budget.csv",
                  dtype={"DR_CD": str, "SIG_CD": str}, encoding="utf-8-sig")
bud = bud.drop(columns=["SIG_CD"])  # 경계 쪽 SIG_CD 사용
gd = geo.merge(bud, on="DR_CD", how="left")
n_match = gd.gross_cal_tCO2.notna().sum()
log(f"[dongri] 경계 {len(geo)} × budget {len(bud)} -> 매칭 {n_match} / 미매칭(데이터없음 NULL) {len(geo)-n_match}")
log(f"  전국합(Gg): gross={gd.gross_cal_tCO2.sum()/1e3:,.0f}  removal_m1={gd.removal_m1_tCO2.sum()/1e3:,.0f}"
    f"  net_m1={gd.net_m1_tCO2.sum()/1e3:,.0f}")
gd.to_file(GPKG, layer=f"dongri_budget_{YEAR}", driver="GPKG")
log(f"[saved] layer dongri_budget_{YEAR} (단위 tCO2, 흡수 음수)")

# ---------- 2. 시군구 (Gg) ----------
sig = gpd.read_file("data/raw/boundaries/municipal_gir_2024.shp")
# GIR .prj는 EPSG 코드 없는 동일-파라미터 WKT(PCS_ITRF2000_TM) → 5179 명시 태깅(재투영 아님)
sig = sig.set_crs(epsg=5179, allow_override=True)
sig["geometry"] = sig.geometry.make_valid().apply(polygonal)
sig["SIG_CD"] = sig.SIG_CD.astype(str).str.zfill(5)
sig = sig[[c for c in ["SIG_CD", "SIG_KOR_NM", "CTPRVN_CD"] if c in sig.columns] + ["geometry"]]
mu = pd.read_csv("data/processed/budget/budget_municipal_ts.csv", dtype={"SIG_CD": str}, encoding="utf-8-sig")
mu23 = mu[mu.yr == YEAR].groupby("SIG_CD", as_index=False)[["gross_terr_Gg", "removal_forest_Gg", "net_terr_Gg"]].sum()
sg = sig.merge(mu23, on="SIG_CD", how="left")
log(f"[sigungu] 경계 {len(sig)} × budget {len(mu23)} -> 매칭 {sg.gross_terr_Gg.notna().sum()}"
    f" / 미매칭 {sg.gross_terr_Gg.isna().sum()}")
log(f"  전국합(Gg): gross={sg.gross_terr_Gg.sum():,.0f}  removal={sg.removal_forest_Gg.sum():,.0f}"
    f"  net={sg.net_terr_Gg.sum():,.0f}")
sg.to_file(GPKG, layer=f"municipal_budget_{YEAR}", driver="GPKG")
log(f"[saved] layer municipal_budget_{YEAR} (단위 Gg CO2eq)")

# ---------- 3. 시도 (Gg) ----------
met = gpd.read_file("data/raw/boundaries/metro_gir_2024.shp")
met = met.set_crs(epsg=5179, allow_override=True)
met["geometry"] = met.geometry.make_valid().apply(polygonal)
met["CTPRVN_CD"] = met.CTPRVN_CD.astype(str).str.zfill(2)
met = met[[c for c in ["CTPRVN_CD", "CTP_KOR_NM", "CTP_ENG_NM"] if c in met.columns] + ["geometry"]]
me = pd.read_csv("data/processed/budget/budget_metro_ts.csv", dtype={"CTPRVN_CD": str}, encoding="utf-8-sig")
me23 = me[me.yr == YEAR][["CTPRVN_CD", "sido", "gross_terr_Gg", "removal_forest_Gg", "net_terr_Gg"]]
mt = met.merge(me23, on="CTPRVN_CD", how="left")
log(f"[metro] 경계 {len(met)} × budget {len(me23)} -> 매칭 {mt.gross_terr_Gg.notna().sum()}"
    f" / 미매칭 {mt.gross_terr_Gg.isna().sum()}")
log(f"  전국합(Gg): gross={mt.gross_terr_Gg.sum():,.0f}  removal={mt.removal_forest_Gg.sum():,.0f}"
    f"  net={mt.net_terr_Gg.sum():,.0f}")
mt.to_file(GPKG, layer=f"metro_budget_{YEAR}", driver="GPKG")
log(f"[saved] layer metro_budget_{YEAR} (단위 Gg CO2eq)")

# ---------- 4. ETS 사업장 포인트 (보완 레이어) ----------
pts = gpd.read_file("data/processed/ets_admin/ets_sites_point.shp")
pts.to_file(GPKG, layer="ets_sites_point", driver="GPKG")
log(f"[ets_sites_point] {len(pts)} 포인트 (tCO2; district_energy 399개 사업장은 좌표 없어 미포함)")

# ---------- 5. 교차검증: 3스케일 전국합 일치 ----------
t_d, t_s, t_m = gd.gross_cal_tCO2.sum()/1e3, sg.gross_terr_Gg.sum(), mt.gross_terr_Gg.sum()
log(f"[교차검증 {YEAR} gross 전국합 Gg] dongri={t_d:,.1f}  sigungu={t_s:,.1f}  metro={t_m:,.1f}"
    f"  max|diff|={max(abs(t_d-t_s), abs(t_s-t_m)):,.3f}")

# ---------- 6. 웹용 WGS84 GeoJSON (광역·기초) ----------
for name, layer in [("budget_metro_2023_wgs84", mt), ("budget_municipal_2023_wgs84", sg)]:
    p = os.path.join(OUT_DIR, f"{name}.geojson")
    layer.to_crs(4326).to_file(p, driver="GeoJSON")
    log(f"[saved] {name}.geojson (EPSG:4326)")

# ---------- 7. Shapefile (dbf 10자 필드명 매핑, EPSG:5179) ----------
REN_T = {"ets": "ETS_T", "ets_contrib": "ETSCONTR_T", "nonets": "NONETS_T",
         "gross_cal_tCO2": "GROSS_T", "removal_m1_tCO2": "REMOVM1_T",
         "removal_m2_tCO2": "REMOVM2_T", "net_m1_tCO2": "NETM1_T", "net_m2_tCO2": "NETM2_T"}
REN_GG = {"gross_terr_Gg": "GROSS_GG", "removal_forest_Gg": "REMOVAL_GG", "net_terr_Gg": "NET_GG"}
log("[shp 필드명 매핑] " + "  ".join(f"{k}->{v}" for k, v in {**REN_T, **REN_GG}.items()))
for fname, layer, ren in [(f"budget_dongri_{YEAR}", gd, REN_T),
                          (f"budget_municipal_{YEAR}", sg, REN_GG),
                          (f"budget_metro_{YEAR}", mt, REN_GG)]:
    p = os.path.join(SHP_DIR, f"{fname}.shp")
    layer.rename(columns=ren).to_file(p, driver="ESRI Shapefile", encoding="utf-8")
    log(f"[saved] shp/{fname}.shp (EPSG:5179, UTF-8)")
pts.to_file(os.path.join(SHP_DIR, "ets_sites_point.shp"), driver="ESRI Shapefile", encoding="utf-8")
log("[saved] shp/ets_sites_point.shp")

with open(os.path.join(VAL_DIR, "gis_export_report.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
log(f"[report] {VAL_DIR}/gis_export_report.txt")
log("done")
