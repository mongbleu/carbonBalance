---
name: ghg-inventory-data
description: Parse and curate Korean GHG inventory / regional statistics workbooks into a consistent long-format with metadata — the 17 시·도 regional GHG statistics, the processed 광역/기초 budget tables, and the national inventory ('96/'06). Records source, sheet, vintage, unit, coverage; preserves raw + processed. Use whenever inventory data must be ingested reproducibly.
---

# GHG 인벤토리 데이터 수집·파싱 절차

> inventory-data-curator agent의 핵심 procedural skill. 1차 source 우선, vintage·단위 메타 동봉, raw 보존이 본질.

## 0. 로컬 기수집 데이터 우선 확인 (신규 파싱 전 필수)

신규 원천 파싱 전 **이미 가공된 정본부터 확인**한다:

1. **가공 정본 (long-format)** — 바로 사용 가능:
   - `data/processed/metro_emissions_removals_net_by_fuel.xlsx` (`시도｜지표｜연도｜연료 구분｜값`, 1,429행)
   - `data/processed/municipal_emissions_removals_net_by_fuel.xlsx` (`시도｜시군구｜지표｜연도｜연료 구분｜값`, 20,665행)
2. **원천 통계** — 17개 시도 xlsx (`data/raw/regional_ghg_2025/regional_ghg_2025_NN_<region>.xlsx`) + `regional_ghg_statistics_2025.zip`. 가공 정본 재현·검증용.
3. **국가 인벤토리** — `data/raw/national_inventory/national_ghg_inventory_1990_2023_ipcc2006.xlsx`·`_ipcc1996.xlsx`. validation 대조 기준.
4. **과거자료** — `archive/output_emi_bal/`·`carbon_budget_paper/`(zip 추출본, git-ignored). 이전 산출 재활용(정합 확인 후).

## 0.1 단위 확인 (MUST, 가장 흔한 함정)

값 스케일(예: 서울 총배출 ~28,000)은 **천 톤 CO₂eq(=Gg CO₂eq) 추정**이나, 원천 통계 헤더/단위 표기를 **반드시 확인해 확정**하고 `_metadata.xlsx`에 기록. 단위 불명 데이터 합산 금지(methodology §2.5).

## 1. 정규화 long-format 스키마 (정본 보존)

본 프로젝트는 **한글 헤더 long-format이 정본** — 영문화 강제하지 않는다.

| scope | 컬럼 |
|---|---|
| 광역 | `시도 ｜ 지표 ｜ 연도 ｜ 연료 구분 ｜ 값` (+권장: `CTPRVN_CD`, `unit`) |
| 기초 | `시도 ｜ 시군구 ｜ 지표 ｜ 연도 ｜ 연료 구분 ｜ 값` (+권장: `SIG_CD`, `unit`) |

- `지표` 값: `총배출량`·`순배출량`·`흡수`·`LULUCF 산림지` 등 (원자료 표기 보존)
- **출처·vintage·접근일자·license는 데이터 파일이 아닌 `_metadata.xlsx`에만** 보관
- 조인용 행정코드(`CTPRVN_CD`/`SIG_CD`) 컬럼 부여 권장 (geospatial 조인 정합)

## 2. pandas 파싱 패턴 (대형 파일 안전)

```python
import pandas as pd
df = pd.read_excel("data/processed/metro_emissions_removals_net_by_fuel.xlsx", sheet_name="Sheet1")
# long-format 확인: df.columns == ['시도','지표','연도','연료 구분','값']
piv = df.pivot_table(index=['시도','연도'], columns='지표', values='값', aggfunc='sum')
```

- 수만 행은 openpyxl 셀 편집 대신 pandas 변환 → 새 파일 저장 (excel-edit-safety §2)
- 원천 17개 시도 xlsx는 시트 구조가 제각각일 수 있음 → 시트명·헤더행 위치를 파일마다 확인

## 3. 국가 인벤토리 파싱 (validation 기준)

- '96지침·'06지침 파일을 **별도로** 로드. 같은 표에 섞지 않는다(methodology §2.4).
- 전국 총배출·부문별 값을 연도축으로 추출 → `Σ(17개 시도) ↔ 국가 총량` 대조표 생성(validation §3).

## 4. raw + 가공 동시 보존 (MUST)

파싱·정규화 시점에 변환을 해도 ① raw 원자료 사본과 ② 가공 long-format을 **둘 다** 저장(§outputs 5.3). 재현 스크립트(`parse_inventory.py` 등) 보존.

## 5. 산출물

- `data/<scope>_*.xlsx` (정규화 long-format) + `data/_metadata.xlsx`
- `_metadata.xlsx` 컬럼: `scope·지표·연도범위·source_org(GIR/통계청/MOIS)·dataset·vintage('96/'06)·unit·coverage·접근일자·note`
- 결측·coverage gap 리포트 (시도×연도×부문 / 미매칭 시군구)
- 조인키 사전점검 결과 → geospatial-mapping-specialist 인계

## 6. 흔한 실패 패턴

- **단위 미확인 합산** (천톤 vs 톤 혼용)
- **'96/'06 지침 혼용 합산**
- **순배출 부호 혼동** (흡수를 양수로 두고 합산 → carbon-budget-accounting §검산으로 차단)
- **조인키 zero-padding 손실** (`CTPRVN_CD`/`SIG_CD`를 정수로 읽어 앞자리 0 소실)
- **원천 시도 xlsx 시트 구조 가정** (파일마다 다름 → 개별 확인)

## 참조
- `rules/methodology.md` (단위·지침·집계), `rules/validation-signals.md` (대조)
- `.claude/skills/carbon-budget-accounting.md` (순배출 산정·정합화)
- `.claude/agents/inventory-data-curator.md`
