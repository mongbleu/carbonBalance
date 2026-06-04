"""Join budget tables to GIR boundaries and render the 탄소수지지도 (choropleth maps).

Procedure: .claude/skills/geospatial-choropleth.md
Rules: .claude/rules/geospatial.md
Agent: geospatial-mapping-specialist
"""
from __future__ import annotations

import geopandas as gpd
import pandas as pd

from carbon_budget import config


def load_boundaries(scope: str = "metro") -> gpd.GeoDataFrame:
    """Load GIR 2024 boundaries (scope ∈ {"metro", "municipal"}) in the project CRS."""
    shp = config.METRO_SHP if scope == "metro" else config.MUNICIPAL_SHP
    gdf = gpd.read_file(shp)
    if gdf.crs is None:
        gdf = gdf.set_crs(config.CRS)
    return gdf


def join_budget(gdf: gpd.GeoDataFrame, table: pd.DataFrame, scope: str = "metro") -> gpd.GeoDataFrame:
    """Left-join a budget table onto boundaries by zero-padded admin code.

    Unmatched polygons keep NaN (rendered as "no data", never 0). See geospatial.md §G.3.
    """
    key = config.METRO_KEY if scope == "metro" else config.MUNICIPAL_KEY
    width = 2 if scope == "metro" else 5
    gdf = gdf.copy()
    gdf[key] = gdf[key].astype(str).str.zfill(width)
    table = table.copy()
    table[key] = table[key].astype(str).str.zfill(width)
    return gdf.merge(table, on=key, how="left")


def choropleth(*args, **kwargs):
    """Render a choropleth: diverging palette (centred at 0) for net budget,
    sequential for gross/removals. See geospatial-choropleth.md §3–4."""
    raise NotImplementedError("choropleth rendering — see geospatial-choropleth §4")
