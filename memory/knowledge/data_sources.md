# 데이터 출처 (declarative)

> 인벤토리·통계·경계도의 출처·구조·단위·vintage. inventory-data-curator/carbon-accounting-designer가 참조.
> 2026-06-04 GitHub 레이아웃으로 재편(영문 파일명). 원본↔영문 매핑: `.migration/manifest.csv`.

## 가공 정본 (long-format, 바로 사용)

| 파일 | scope | 스키마 | 행 |
|---|---|---|---|
| `data/processed/metro_emissions_removals_net_by_fuel.xlsx` | 광역(17 시도) | `시도｜지표｜연도｜연료 구분｜값` | 1,429 |
| `data/processed/municipal_emissions_removals_net_by_fuel.xlsx` | 기초(시군구) | `시도｜시군구｜지표｜연도｜연료 구분｜값` | 20,665 |

- 지표 값: `총배출량`·`순배출량`·`흡수`·`LULUCF 산림지`
- 연도: 2010~ (확인된 시작 2010). 국가 인벤토리는 1990–2023
- **단위: 천 톤 CO₂eq(=Gg CO₂eq) 추정 — 원천으로 확정 필요** (예: 서울 총배출 2010 ≈ 28,437)

## 원천 (`data/raw/`)

| 위치 | 비고 |
|---|---|
| `data/raw/regional_ghg_2025/regional_ghg_2025_01_seoul.xlsx … _17_jeju.xlsx` | 17개 시도. 인덱스: 01 seoul·02 busan·03 daegu·04 incheon·05 gwangju·06 daejeon·07 ulsan·08 sejong·09 gyeonggi·10 gangwon·11 chungbuk·12 chungnam·13 jeonbuk·14 jeonnam·15 gyeongbuk·16 gyeongnam·17 jeju. 시트구조 파일마다 상이 |
| `data/raw/national_inventory/national_ghg_inventory_1990_2023_ipcc2006.xlsx` | 국가 인벤토리 '06지침 (validation 기준) |
| `data/raw/national_inventory/national_ghg_inventory_1990_2023_ipcc1996.xlsx` | 국가 인벤토리 '96지침 (vintage 교차검증) |

## 경계도 (GIR 2024, `data/raw/boundaries/`)

| shapefile | 키 | features | 비고 |
|---|---|---|---|
| `metro_gir_2024.shp` | `CTPRVN_CD` (2자리) | 17 | dbf에 `CTP_KOR_NM`·`CTP_ENG_NM`·`area_ha` + 탄소수지 속성(총배출량·순배출량·흡수·LULUCF 등) 다수 |
| `municipal_gir_2024.shp` | `SIG_CD` (5자리) | 229 | 동반 .prj |

- **CRS 확정**: **EPSG:5179** (Korea 2000 / Unified CS, UTM-K; TM lon₀ 127.5, lat₀ 38, scale 0.9996, FE 1,000,000, FN 2,000,000).
- dbf 속성 인코딩 cp949. 구 `*.sr.lock`(stale)은 `.migration/stale_locks/`로 격리.
- dbf 기존 탄소수지 값 vs 신규 산정값 정합 대조 필요(어느 쪽 정본인지 명시).

## 참조·과거자료

- `paper/references/mois_2024_local_admin_districts_population.pdf` — 1인당 정규화 인구·행정코드
- `archive/{carbon_budget_paper, output_emi_bal, carbon_balance}` (+zip, git-ignored) — 이전 산출 (재활용 시 정합 확인)
- `paper/본문/carbon_budget_map_v0.3.hwp` — 논문 정본 초안

## 코드 진입점

- `carbon_budget.config` — 경로·CRS(EPSG:5179)·단위(Gg CO₂eq)·지표명·조인키·시도 인덱스
- `carbon_budget.data.load_metro_budget()` / `load_municipal_budget()` — 정본 long-format 로드
