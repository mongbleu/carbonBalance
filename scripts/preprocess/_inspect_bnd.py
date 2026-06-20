# -*- coding: utf-8 -*-
"""Inspect boundary shapefiles: columns, CRS, key formats, record counts."""
import geopandas as gpd

OUT = "scripts/preprocess/_inspect_bnd.txt"
lines = []
def p(*a): lines.append(" ".join(str(x) for x in a))

for path, name in [
    ("data/raw/boundaries/metro_gir_2024.shp", "metro(광역)"),
    ("data/raw/boundaries/municipal_gir_2024.shp", "municipal(기초)"),
    ("data/boundary2024/dongri_2024.shp", "dongri(EMD+LI)"),
]:
    g = gpd.read_file(path, rows=5)
    p("=" * 70); p("FILE:", path, "|", name)
    p("  CRS:", g.crs)
    p("  columns:", list(g.columns))
    # full read just for count + key samples (small files)
    gf = gpd.read_file(path)
    p("  n_features:", len(gf))
    for kc in ["CTPRVN_CD", "SIG_CD", "DR_CD", "TYPE", "CTP_KOR_NM", "SIG_KOR_NM", "DR_KOR_NM"]:
        if kc in gf.columns:
            sample = gf[kc].dropna().astype(str).unique()[:6]
            p(f"    {kc}: dtype={gf[kc].dtype} sample={list(sample)}")
    if "TYPE" in gf.columns:
        p("    TYPE value counts:", gf["TYPE"].value_counts().to_dict())

with open(OUT, "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines))
print("wrote", OUT)
