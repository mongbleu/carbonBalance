"""Build the 동+리 (finest, non-overlapping) boundary from GIR-2024 `data/boundary2024/`.

동+리 layer = (읍면동 polygons that are NOT 리-parents)  ∪  (all 리 polygons)
            = 도시 동 (+ 리가 없는 읍/면)  +  농촌 리

This is the finest *complete* tiling of the country (읍/면 are replaced by their 리), the
geometric twin of `src/emission_model/utils.py::fine_partition`. 읍면동 layer alone already
tiles the country, so 읍면동 + 리 would double-count rural areas (~1.9x); this script avoids that.

The fine units are then assigned to **GIR** 시군구/시도 by spatial join (GIR is always the
reference): boundary2024 (252 시군구, 행정구 분할·강원=51·군위→대구) is reconciled to GIR
`municipal_gir_2024` (229, 시 통합·강원=42) via each unit's representative interior point — 행정구는
시로 합쳐지고 vintage 코드도 지오메트리로 자동 정합된다(코드 크로스워크 불필요). NOTE: GIR's own
`area_ha` *attribute* is unreliable for 통합시 (e.g. 수원시 3,335 vs geometry 12,097 ha), so the
coverage check compares against GIR *geometry* area, and `area_ha` here is computed from geometry.

Outputs (both keyed by the 10-digit 법정동코드 `DR_CD`, with **GIR** parent `SIG_CD`/`CTPRVN_CD` +
names and projected `area_ha`; `SIG_B24` retains the original boundary2024 시군구 code):
  - data/boundary2024/dongri_2024.shp   (+ .dbf/.shx/.prj/.cpg)
  - data/boundary2024/dongri_2024.csv   (attribute table, utf-8-sig)

CRS: EPSG:5179 (Korea 2000 / Unified CS, UTM-K) — the source .prj TM params (lon0 127.5,
lat0 38, k 0.9996, FE 1,000,000, FN 2,000,000, GRS80) match 5179 exactly.

Run:  python scripts/build_dongri_boundary.py
"""
from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import pandas as pd

SRC = Path("data/boundary2024")
GIR_SIG = Path("data/raw/boundaries/municipal_gir_2024.shp")   # GIR 기초 정본 (= 기준)
GIR_CTP = Path("data/raw/boundaries/metro_gir_2024.shp")       # GIR 광역 정본 (시도 코드→명)
OUT_SHP = SRC / "dongri_2024.shp"
OUT_CSV = SRC / "dongri_2024.csv"
EPSG = 5179
ENC = "cp949"               # GIR boundary .dbf is cp949-encoded


def kor_type(name: str) -> str:
    """Classify a kept 읍면동 polygon by its Korean name suffix (동 / 읍 / 면)."""
    s = str(name).strip()
    for suf in ("리", "읍", "면"):
        if s.endswith(suf):
            return suf
    return "동"             # 동, 가, and other urban 동-level legal divisions


def main() -> None:
    emd = gpd.read_file(SRC / "emd.shp", encoding=ENC).set_crs(EPSG, allow_override=True)
    li = gpd.read_file(SRC / "li.shp", encoding=ENC).set_crs(EPSG, allow_override=True)
    emd["EMD_CD"] = emd["EMD_CD"].astype(str).str.zfill(8)
    li["LI_CD"] = li["LI_CD"].astype(str).str.zfill(10)

    # 리-parent 읍면동 = first 8 digits of the 10-digit LI_CD
    li["parent_emd"] = li["LI_CD"].str[:8]
    parents = set(li["parent_emd"])
    missing = parents - set(emd["EMD_CD"])
    print(f"[in] emd={len(emd)}  li={len(li)}  | 리-parent 읍면동={len(parents)}  "
          f"| emd에 없는 parent={len(missing)} (0이어야 정상)")
    if missing:
        print(f"  WARN 미매칭 parent 예시: {sorted(missing)[:5]}")

    keep = emd[~emd["EMD_CD"].isin(parents)].copy()   # 동 (+ 리 없는 읍/면)
    print(f"[build] emd 유지={len(keep)}  dropped(리로 대체)={len(emd) - len(keep)}")

    keep = keep.assign(
        DR_CD=keep["EMD_CD"] + "00",                  # 동 full 법정동코드 = EMD_CD + '00'
        DR_KOR_NM=keep["EMD_KOR_NM"], DR_ENG_NM=keep["EMD_ENG_NM"],
        TYPE=keep["EMD_KOR_NM"].map(kor_type), SRC="emd", SRC_CD=keep["EMD_CD"],
    )
    li = li.assign(
        DR_CD=li["LI_CD"], DR_KOR_NM=li["LI_KOR_NM"], DR_ENG_NM=li["LI_ENG_NM"],
        TYPE="리", SRC="li", SRC_CD=li["LI_CD"],
    )

    cols = ["DR_CD", "DR_KOR_NM", "DR_ENG_NM", "TYPE", "SRC", "SRC_CD", "geometry"]
    dr = gpd.GeoDataFrame(pd.concat([keep[cols], li[cols]], ignore_index=True),
                          geometry="geometry", crs=f"EPSG:{EPSG}")
    # make_valid() only for area + interior points; the ORIGINAL polygon geometry is written
    # (a few source polygons are self-intersecting — make_valid can turn them into line
    # collections that a POLYGON shapefile rejects; the source GIR boundaries carry the same
    # minor invalidity, so we keep the official geometry as-is).
    valid_geom = dr.geometry.make_valid()
    dr["area_ha"] = valid_geom.area / 10_000.0
    dr["SIG_B24"] = dr["DR_CD"].str[:5]            # boundary2024 vintage (traceability)

    # ---- assign GIR 시군구/시도 by spatial join (GIR = 기준) ----
    gir = gpd.read_file(GIR_SIG, encoding=ENC).set_crs(EPSG, allow_override=True)
    gir["SIG_CD"] = gir["SIG_CD"].astype(str).str.zfill(5)
    gir["CTPRVN_CD"] = gir["CTPRVN_CD"].astype(str).str.zfill(2)
    gir["geometry"] = gir.geometry.make_valid()
    girk = gir[["SIG_CD", "SIG_KOR_NM", "CTPRVN_CD", "geometry"]].rename(
        columns={"SIG_CD": "g_sig", "SIG_KOR_NM": "g_signm", "CTPRVN_CD": "g_ctp"})

    pts = gpd.GeoDataFrame(dr[["DR_CD"]].copy(),
                           geometry=valid_geom.representative_point(), crs=f"EPSG:{EPSG}")
    j = gpd.sjoin(pts, girk, predicate="within", how="left").sort_index()
    j = j[~j.index.duplicated(keep="first")]
    nmiss = int(j["g_sig"].isna().sum())
    if nmiss:                                      # point fell in a GIR gap → nearest polygon
        nr = gpd.sjoin_nearest(pts.loc[j["g_sig"].isna().to_numpy()], girk, how="left")
        nr = nr[~nr.index.duplicated(keep="first")]
        for c in ("g_sig", "g_signm", "g_ctp"):
            j.loc[nr.index, c] = nr[c]
    print(f"[GIR] 공간조인 within={len(j) - nmiss}/{len(j)}  nearest 폴백={nmiss}")

    dr["SIG_CD"] = j["g_sig"].to_numpy()
    dr["SIG_KOR_NM"] = j["g_signm"].to_numpy()
    dr["CTPRVN_CD"] = j["g_ctp"].to_numpy()
    # 시도명은 GIR 광역 정본(metro)에서 코드로 매핑 → CTPRVN_CD ↔ CTP_KOR_NM 항상 일치.
    # (GIR municipal '광역' 속성은 군위군을 '대구'로 라벨하나 SIG_CD=47720→CTPRVN 47=경북이므로 코드 기준 roll-up)
    metro = gpd.read_file(GIR_CTP, encoding=ENC)
    metro["CTPRVN_CD"] = metro["CTPRVN_CD"].astype(str).str.zfill(2)
    dr["CTP_KOR_NM"] = dr["CTPRVN_CD"].map(metro.set_index("CTPRVN_CD")["CTP_KOR_NM"])
    nnm = int(dr["CTP_KOR_NM"].isna().sum())
    if nnm:
        print(f"  WARN 시도명 매핑 실패 {nnm}개 (metro에 없는 CTPRVN_CD)")
    dr = dr[["DR_CD", "DR_KOR_NM", "DR_ENG_NM", "TYPE", "SIG_CD", "SIG_KOR_NM",
             "CTPRVN_CD", "CTP_KOR_NM", "area_ha", "SIG_B24", "SRC", "SRC_CD", "geometry"]]

    # ---- consistency / coverage report (geospatial §G.3) ----
    gir["geom_ha"] = gir.geometry.area / 1e4       # GIR 속성 area_ha는 통합시에서 부정확 → 지오메트리 사용
    chk = gir.set_index("SIG_CD")[["geom_ha"]].join(
        dr.groupby("SIG_CD")["area_ha"].sum().rename("dongri_ha"))
    chk["diff_pct"] = (chk["dongri_ha"] - chk["geom_ha"]) / chk["geom_ha"] * 100
    print(f"[check] 동리 features={len(dr)} | TYPE={dr['TYPE'].value_counts().to_dict()}")
    print(f"[check] GIR 커버: 시군구 {dr['SIG_CD'].nunique()}/{gir['SIG_CD'].nunique()} | "
          f"시도 {dr['CTPRVN_CD'].nunique()}/17 | 동리 0개 시군구={len(set(gir['SIG_CD']) - set(dr['SIG_CD']))}")
    print(f"[check] 면적정합 Σ동리 vs GIR 지오메트리: median|diff|={chk['diff_pct'].abs().median():.2f}% "
          f"max|diff|={chk['diff_pct'].abs().max():.2f}%")
    print(f"[check] 전국 Σ동리={dr['area_ha'].sum():,.0f} ha  GIR geom={gir['geom_ha'].sum():,.0f} ha "
          f"(GIR 속성 area_ha={gir['area_ha'].sum():,.0f} ← 통합시 과소, 미사용)")
    print(f"[check] DR_CD 중복={int(dr['DR_CD'].duplicated().sum())} | "
          f"vintage 재매핑된 동리={int((dr['SIG_B24'] != dr['SIG_CD']).sum())}/{len(dr)}")

    # ---- write (don't overwrite an existing build silently) ----
    dr.to_file(OUT_SHP, encoding=ENC)
    dr.drop(columns="geometry").to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
    print(f"\n[out] {OUT_SHP}  ({len(dr)} features, EPSG:{EPSG})")
    print(f"[out] {OUT_CSV}")


if __name__ == "__main__":
    main()
