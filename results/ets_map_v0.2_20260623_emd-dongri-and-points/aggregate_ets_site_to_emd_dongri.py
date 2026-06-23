#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
ETS site 배출 → 읍면동(EMD)·동리(DR) 집계 + site point.shp.

입력: data/raw/others/ets_assoc/processed/ets_site_emissions_ts.csv (v0.7, lon/lat WGS84)
      data/boundary2024/dongri_2024.shp (18,816 최소단위, EPSG:5179)
산출:
  data/processed/ets_admin/ets_emd_emissions_ts.csv      (EMD_CD × year, tCO2+Gg)
  data/processed/ets_admin/ets_dongri_emissions_ts.csv   (DR_CD × year, tCO2+Gg)
  data/processed/ets_admin/ets_emd_dongri_unassigned.csv (point 없음/조인실패 = SIG-only)
  data/processed/ets_admin/ets_sites_point.shp           (고유 site 포인트, EPSG:5179)

⚠ factory 좌표 57% 부정확(v0.7) → EMD/DR 점귀속은 SIG 내부 jitter 가능.
   SIG_CD(주소기반)가 authoritative → sjoin-SIG vs 기존 SIG_CD 일치율 검증·보고.
"""
import os
import pandas as pd
import geopandas as gpd

SRC = "data/raw/others/ets_assoc/processed/ets_site_emissions_ts.csv"
OUT = "data/processed/ets_admin"
os.makedirs(OUT, exist_ok=True)

d = pd.read_csv(SRC)
# 세종 swap 정정(aggregate_ets_site_to_admin.py와 동일)
def _isnum(x):
    try:
        int(float(x)); return True
    except (ValueError, TypeError):
        return False
sw = d.SIG_CD.notna() & ~d.SIG_CD.map(_isnum)
if sw.any():
    code = d.loc[sw, "SIG_KOR_NM"]
    d.loc[sw, "SIG_KOR_NM"] = d.loc[sw, "SIG_CD"]
    d.loc[sw, "SIG_CD"] = code
d["SIG_CD_ex"] = pd.to_numeric(d.SIG_CD, errors="coerce").astype("Int64").astype(str).str.zfill(5)
d["site_key"] = d.entity_id.astype(str) + "|" + d.site_name.astype(str)

# ---------- 고유 site (좌표 대표값) ----------
sites = (d.sort_values(["site_key", "year"])
         .groupby("site_key")
         .agg(entity_id=("entity_id", "first"), entity=("entity", "first"),
              site_name=("site_name", "first"), site_type=("site_type", "first"),
              SIG_CD_ex=("SIG_CD_ex", "first"), SIG_KOR_NM=("SIG_KOR_NM", "first"),
              alloc=("alloc_method", "first"),
              lon=("lon", "first"), lat=("lat", "first")).reset_index())
print(f"[sites] 고유 {len(sites)}  좌표보유 {sites[['lon','lat']].notna().all(1).sum()}")

with_xy = sites[sites.lon.notna() & sites.lat.notna()].copy()
no_xy = sites[~(sites.lon.notna() & sites.lat.notna())].copy()

# ---------- 포인트 GeoDataFrame (WGS84 → 5179) ----------
gpts = gpd.GeoDataFrame(with_xy,
                        geometry=gpd.points_from_xy(with_xy.lon, with_xy.lat),
                        crs="EPSG:4326").to_crs(5179)

# ---------- dongri_2024 대표점 조인 (point within polygon) ----------
dr = gpd.read_file("data/boundary2024/dongri_2024.shp")
dr["geometry"] = dr.geometry.make_valid()
drk = dr[["DR_CD", "DR_KOR_NM", "TYPE", "SIG_CD", "SIG_KOR_NM",
          "CTPRVN_CD", "CTP_KOR_NM", "geometry"]].rename(
    columns={"SIG_CD": "SIG_dr", "SIG_KOR_NM": "SIGNM_dr"})
j = gpd.sjoin(gpts, drk, how="left", predicate="within")
# within 실패(경계 밖) → nearest 보정
miss = j[j.DR_CD.isna()]
if len(miss):
    near = gpd.sjoin_nearest(gpts.loc[miss.index], drk, how="left",
                             max_distance=2000)  # 2km 이내만
    for c in ["DR_CD", "DR_KOR_NM", "TYPE", "SIG_dr", "SIGNM_dr", "CTPRVN_CD", "CTP_KOR_NM"]:
        j.loc[near.index, c] = near[c]
j["EMD_CD"] = j.DR_CD.str[:8] + "00"
joined = j.DR_CD.notna()
print(f"[sjoin] dongri 귀속 {joined.sum()}/{len(gpts)}  조인실패 {(~joined).sum()}")

# SIG 일치율 (sjoin SIG vs 기존 주소기반 SIG_CD)
chk = j[joined & j.SIG_CD_ex.notna()]
agree = (chk.SIG_dr.astype(str).str.zfill(5) == chk.SIG_CD_ex).mean()
print(f"[SIG 일치율] sjoin-SIG == 주소기반 SIG_CD : {agree*100:.1f}% "
      f"({len(chk)} site)  ← factory 좌표부정확 영향 지표")

# ---------- DR/EMD 매핑을 전체 ts에 부착 후 집계 ----------
m = (j.loc[joined, ["site_key", "DR_CD", "DR_KOR_NM", "TYPE",
                    "SIG_dr", "SIGNM_dr", "CTPRVN_CD", "CTP_KOR_NM", "EMD_CD"]]
     .rename(columns={"CTPRVN_CD": "CTP_dr"}))
ts = d.merge(m, on="site_key", how="left")
res = ts[ts.DR_CD.notna()].copy()
unres = ts[ts.DR_CD.isna()].copy()    # 좌표없음 + 조인실패 = SIG-only

# EMD 명칭(읍면동 = TYPE '동'이면 DR명, '리'면 부모 읍/면명은 dongri에 없음 → DR명 대표)
emd_nm = (dr.assign(EMD_CD=dr.DR_CD.str[:8] + "00")
          .sort_values("DR_CD").groupby("EMD_CD").DR_KOR_NM.first())

def agg(df, keys):
    g = (df.groupby(keys, as_index=False)
         .agg(tCO2=("tCO2_site", "sum"),
              n_sites=("site_key", "nunique"),
              n_entities=("entity_id", "nunique")))
    g["Gg"] = g.tCO2 / 1000.0
    return g

dongri = agg(res, ["DR_CD", "DR_KOR_NM", "TYPE", "SIG_dr", "CTP_dr", "year"]).rename(
    columns={"SIG_dr": "SIG_CD", "CTP_dr": "CTPRVN_CD"})
dongri.to_csv(f"{OUT}/ets_dongri_emissions_ts.csv", index=False, encoding="utf-8-sig")

emd = agg(res, ["EMD_CD", "SIG_dr", "CTP_dr", "year"]).rename(
    columns={"SIG_dr": "SIG_CD", "CTP_dr": "CTPRVN_CD"})
emd["EMD_KOR_NM"] = emd.EMD_CD.map(emd_nm)
emd = emd[["EMD_CD", "EMD_KOR_NM", "SIG_CD", "CTPRVN_CD", "year", "tCO2", "Gg", "n_sites", "n_entities"]]
emd.to_csv(f"{OUT}/ets_emd_emissions_ts.csv", index=False, encoding="utf-8-sig")
print(f"[EMD]    {emd.EMD_CD.nunique()} 읍면동 × yr -> {len(emd)} rows")
print(f"[DONGRI] {dongri.DR_CD.nunique()} 동리   × yr -> {len(dongri)} rows")

# ---------- UNASSIGNED 리포트 (EMD/DR 미귀속 = SIG-only) ----------
if len(unres):
    rep = (unres.groupby(["year", "site_type"], as_index=False)
           .agg(n_rows=("tCO2_site", "size"), tCO2=("tCO2_site", "sum")))
    rep["Gg"] = rep.tCO2 / 1000
    rep.to_csv(f"{OUT}/ets_emd_dongri_unassigned.csv", index=False, encoding="utf-8-sig")
    print("[UNASSIGNED EMD/DR] 2023 Mt by type:")
    print((unres[unres.year == 2023].groupby("site_type").tCO2_site.sum() / 1e6).round(2).to_string())

# 보존 검산 (2023)
raw23 = d[d.year == 2023].tCO2_site.sum()
rec23 = res[res.year == 2023].tCO2_site.sum() + unres[unres.year == 2023].tCO2_site.sum()
print(f"[conserve 2023] raw={raw23/1e6:.3f}  resolved+unassigned={rec23/1e6:.3f} Mt  |diff|={abs(raw23-rec23):.2f} t")

# ---------- site point.shp ----------
def piv(yr):
    return (d[d.year == yr].groupby("site_key").tCO2_site.sum()
            .rename(f"t{yr}"))
pt = gpts.merge(j[["site_key", "DR_CD", "EMD_CD", "SIG_dr"]], on="site_key", how="left")
for yr in (2022, 2023, 2024):
    pt = pt.merge(piv(yr), on="site_key", how="left")
shp = pt[["entity_id", "entity", "site_name", "site_type", "alloc",
          "SIG_CD_ex", "SIG_KOR_NM", "SIG_dr", "DR_CD", "EMD_CD",
          "lon", "lat", "t2022", "t2023", "t2024", "geometry"]].rename(
    columns={"entity_id": "ent_id", "site_name": "site_nm", "site_type": "site_typ",
             "SIG_CD_ex": "SIG_CD", "SIG_KOR_NM": "SIG_NM", "SIG_dr": "SIG_sjoin"})
shp.to_file(f"{OUT}/ets_sites_point.shp", driver="ESRI Shapefile", encoding="utf-8")
print(f"[point.shp] {len(shp)} site points (EPSG:5179) -> {OUT}/ets_sites_point.shp")
print(f"  좌표없는 site {len(no_xy)}개는 point 제외(district_energy 등) = SIG-only")
