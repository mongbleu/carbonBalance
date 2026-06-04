# Data

All datasets are tracked via Git LFS (see `../.gitattributes`).

## Layout

| Path | Description |
|---|---|
| `raw/regional_ghg_2025/` | 2025 regional GHG statistics, one workbook per metropolitan city / province (17) + the original bundle zip |
| `raw/national_inventory/` | National GHG inventory 1990–2023, IPCC 1996 and 2006 guideline versions |
| `raw/boundaries/` | GIR 2024 administrative boundary shapefiles |
| `interim/` | Intermediate transforms (regenerated; git-ignored) |
| `processed/` | Canonical long-format budget tables |

## Canonical processed schema (long format)

| File | Columns |
|---|---|
| `processed/metro_emissions_removals_net_by_fuel.xlsx` | `시도 ｜ 지표 ｜ 연도 ｜ 연료 구분 ｜ 값` |
| `processed/municipal_emissions_removals_net_by_fuel.xlsx` | `시도 ｜ 시군구 ｜ 지표 ｜ 연도 ｜ 연료 구분 ｜ 값` |

- `지표` (indicator) ∈ {총배출량 gross, 순배출량 net, 흡수 removals, LULUCF 산림지}
- **Units**: assumed Gg CO₂eq (= kt). Verify against source statistics before aggregating.
- Join keys for mapping: metro `CTPRVN_CD` (2-digit), municipal `SIG_CD` (5-digit).

## Boundaries

- `metro_gir_2024` — 17 features, key `CTPRVN_CD`
- `municipal_gir_2024` — 229 features, key `SIG_CD`
- **CRS**: EPSG:5179 (Korea 2000 / Unified CS, "UTM-K"; Transverse Mercator, lon₀ 127.5, scale 0.9996).
- The `.dbf` already carries carbon-budget attributes — reconcile against `processed/` before use.

## Provenance — original (Korean) → English filename mapping

Workspace was reorganized on 2026-06-04 (`scripts/reorganize_workspace.py`). Full machine-readable
mapping: `../.migration/merge_manifest.csv`. Selected highlights:

| Original | New |
|---|---|
| `광역_연료기준_전체연도_총배출_순배출_LULUC산림지.xlsx` | `processed/metro_emissions_removals_net_by_fuel.xlsx` |
| `기초_연료기준_전체연도_총배출_순배출_LULUC산림지.xlsx` | `processed/municipal_emissions_removals_net_by_fuel.xlsx` |
| `N. 2025 지역 온실가스 통계_<시도>.xlsx` | `raw/regional_ghg_2025/regional_ghg_2025_NN_<region>.xlsx` |
| `★국가 온실가스 인벤토리(1990_2023)('06지침).xlsx` | `raw/national_inventory/national_ghg_inventory_1990_2023_ipcc2006.xlsx` |
| `★국가 온실가스 인벤토리(1990_2023)('96지침).xlsx` | `raw/national_inventory/national_ghg_inventory_1990_2023_ipcc1996.xlsx` |
| `광역-GIR-2024.*` | `raw/boundaries/metro_gir_2024.*` |
| `기초-GIR-2024.*` | `raw/boundaries/municipal_gir_2024.*` |

Region index: 01 seoul · 02 busan · 03 daegu · 04 incheon · 05 gwangju · 06 daejeon ·
07 ulsan · 08 sejong · 09 gyeonggi · 10 gangwon · 11 chungbuk · 12 chungnam ·
13 jeonbuk · 14 jeonnam · 15 gyeongbuk · 16 gyeongnam · 17 jeju.
