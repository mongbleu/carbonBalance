"""Project-wide paths and constants.

Single source of truth for directory paths, the working CRS, the unit convention,
the net-budget definition, and administrative region codes. Mirrors the rules in
.claude/rules/ (methodology, geospatial).
"""
from __future__ import annotations

from pathlib import Path

# --- paths ---------------------------------------------------------------
# this file lives at <repo>/src/carbon_budget/config.py → repo root is 3 levels up
ROOT = Path(__file__).resolve().parent.parent.parent
DATA = ROOT / "data"
RAW = DATA / "raw"
PROCESSED = DATA / "processed"
INTERIM = DATA / "interim"

REGIONAL_RAW = RAW / "regional_ghg_2025"
NATIONAL_RAW = RAW / "national_inventory"
BOUNDARIES = RAW / "boundaries"

OUTPUT = ROOT / "output"
FIGURES = OUTPUT / "figures"
MAPS = OUTPUT / "maps"
RESULTS = OUTPUT / "results"

PAPER = ROOT / "paper"  # writing workspace (not pushed to GitHub)

# canonical processed datasets
METRO_BUDGET = PROCESSED / "metro_emissions_removals_net_by_fuel.xlsx"
MUNICIPAL_BUDGET = PROCESSED / "municipal_emissions_removals_net_by_fuel.xlsx"

# boundary shapefiles
METRO_SHP = BOUNDARIES / "metro_gir_2024.shp"        # 17 features, key CTPRVN_CD
MUNICIPAL_SHP = BOUNDARIES / "municipal_gir_2024.shp"  # 229 features, key SIG_CD

# --- coordinate reference system -----------------------------------------
# Confirmed from the GIR 2024 .prj: Korea 2000 / Unified CS (UTM-K).
CRS = "EPSG:5179"
WEB_CRS = "EPSG:4326"  # for web/lat-lon display only

# --- units ---------------------------------------------------------------
# Working unit for all aggregation. 1 Gg CO2eq = 1 kt = 1,000 t CO2eq.
# NOTE: source-value unit still to be verified against the original statistics.
UNIT = "Gg CO2eq"

# --- accounting ----------------------------------------------------------
# net = gross emissions - removals(LULUCF forest); removals enter negative.
INDICATORS = {
    "gross": "총배출량",
    "net": "순배출량",
    "removals": "흡수",
    "lulucf_forest": "LULUCF 산림지",
}

# --- spatial join keys ---------------------------------------------------
METRO_KEY = "CTPRVN_CD"   # 2-digit, zero-padded string
MUNICIPAL_KEY = "SIG_CD"  # 5-digit, zero-padded string

# --- 17 시·도 index → romanized (matches raw filename numbering) ----------
REGIONS = {
    1: "seoul", 2: "busan", 3: "daegu", 4: "incheon", 5: "gwangju",
    6: "daejeon", 7: "ulsan", 8: "sejong", 9: "gyeonggi", 10: "gangwon",
    11: "chungbuk", 12: "chungnam", 13: "jeonbuk", 14: "jeonnam",
    15: "gyeongbuk", 16: "gyeongnam", 17: "jeju",
}
