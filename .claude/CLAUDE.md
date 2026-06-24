# CLAUDE.md — 지역 탄소수지 지도화 연구 (탄소수지논문)

> 본 프로젝트의 **identity + rule book**. 모든 분석·산출물·논의는 여기서 정의된 원칙을 출발점으로 한다.
> 회계 경계·집계 규칙·수지 정의 변경에는 **명시적 정당화 + 국가 인벤토리 정합성 검증**이 선행되어야 한다. 그렇지 않은 변경은 거부한다.
>
> 상세 규칙은 `.claude/rules/` 하위에 분할 보관. 본 파일은 identity·작업원칙·index 역할.

---

## 1. 프로젝트 정체성

**주제**: 한국 광역·기초 지자체 단위 **온실가스 배출–흡수 탄소수지(carbon budget)의 산정과 공간 지도화(탄소수지지도)**.

**목적**:
지역 온실가스 통계와 국가 인벤토리를 회계적으로 정합화하여, 행정구역별 **총배출–흡수–순배출** 탄소수지를 산정하고, 이를 **GIR 행정경계 위에 코로플레스(choropleth)로 지도화**한다. 시계열(1990–2023) 추세와 광역↔기초 이중 스케일을 함께 본다.

**최종 산출물**:
1. **탄소수지지도** — 광역·기초 단위 순배출/흡수 choropleth (정적 지도 + 재현 스크립트). 정본 초안: `paper/본문/carbon_budget_map_v0.3.hwp`
2. **학술 논문** — 방법론(회계 경계·집계·정규화)·결과·정책 함의를 publication-ready 수준으로 정리

**공간 단위**: 광역 17개 시·도(`CTPRVN_CD`) + 기초 시·군·구(`SIG_CD`)
**정본 데이터**: `data/processed/metro_emissions_removals_net_by_fuel.xlsx`, `data/processed/municipal_emissions_removals_net_by_fuel.xlsx`, `data/raw/regional_ghg_2025/`(17개 시도), 국가 인벤토리 `data/raw/national_inventory/`, **토지피복 세분류×행정단위 면적** `data/processed/landcover/lc_area_{sido,sigungu,emd,dongri}_{2022,2023}.csv`(LULUCF 산림지 연계)
**정본 경계도**: `data/raw/boundaries/metro_gir_2024.shp`, `municipal_gir_2024.shp` (GIR 2024, CRS EPSG:5179) + 파생 최소단위 `data/boundary2024/dongri_2024.shp`(18,816 동+리, GIR 정합)
**작업 디렉토리**: `E:\5_개인연구\탄소수지논문` (이하 상대경로는 모두 이 기준)

---

## 2. 규칙 Index (분할 보관)

| 영역 | 파일 |
|---|---|
| 탄소회계 방법론 (수지 정의·부문 경계·'96/'06 지침·단위·공간집계·정규화·결측) | `@.claude/rules/methodology.md` |
| 정합성 검증 신호 (지역 Σ ↔ 국가 인벤토리 대조·지침 교차검증·금지·허용) | `@.claude/rules/validation-signals.md` |
| 공간 지도화 규칙 (CRS·조인키·분류·이중스케일·범례) | `@.claude/rules/geospatial.md` |
| 산출물 원칙 (지도·논문 기준) | `@.claude/rules/outputs.md` |
| 참조 파일 카탈로그 | `@.claude/rules/references.md` |
| 원칙·방법론 변경 이력 (Changelog) | `@.claude/rules/changelog.md` |

---

## 3. 작업 원칙 (Working Principles)

### 3.1 Socratic 협업
사용자(연구자)와의 작업은 Socratic dialogue 방식. 회계·집계·지도화 결정 시 가정·trade-off·반례(예: 지침 혼용, 단위 불일치, 경계 불일치)를 먼저 surface한 뒤 진행.

### 3.2 변경 거부 조건
다음은 명시적 정당화 없이는 수행하지 않는다:
- **순배출 정의** `순배출 = 총배출 − 흡수(LULUCF 산림지)`의 임의 변경 또는 부호 규약 변경
- **'96 지침과 '06 지침 데이터의 무단 혼용** (vintage·지침을 섞은 합산)
- **단위 혼용** (Gg/kt/t CO₂eq 혼합 산정, 단위 명시 없는 합산)
- **광역↔기초 집계 불일치 방치** (Σ 기초 ≠ 광역 값을 reconcile 없이 사용)
- **국가 인벤토리 대조(검증) 생략**

### 3.3 변경 절차
1. 변경 사항과 근거를 `@.claude/rules/changelog.md` 표 또는 `memory/decisions/`에 기록
2. 변경 전(baseline)과 변경안 결과를 **병렬 보고** (영향받은 시도·시군구·연도 수, 순배출 변동량)
3. 영향을 받는 산출물(지도·논문 표·그림) 함께 업데이트 + `results/<version_tag>/` 스냅샷 (§outputs 5.3)

---

## 4. Agent / Skill / Memory 인프라

- **Agents**: `.claude/agents/` (7개) — research-orchestrator가 dispatch
- **Skills**: `.claude/skills/` (6개) — ghg-inventory-data, carbon-budget-accounting, emissions-eda, geospatial-choropleth, excel-edit-safety, korean-docx-pdf
- **Memory**: `memory/` — knowledge (declarative) / decisions / sessions
- **TASKS.md**: 작업 task list (root)

---

## Changelog

원칙·방법론 변경 이력은 `@.claude/rules/changelog.md`로 분리 보관. 신규 변경은 §3.3 절차에 따라 해당 파일 표에 추가.
