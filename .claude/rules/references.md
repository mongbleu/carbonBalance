# 참조 파일 (References)

> 모든 경로는 작업 디렉토리(`E:\5_개인연구\탄소수지논문`) 기준 상대경로.
> 2026-06-04 GitHub 표준 레이아웃으로 재편(영문 파일명). 원본↔영문 매핑: `.migration/manifest.csv`, `data/README.md`.

## 핵심 데이터 — 가공 정본 (long-format)

| 파일 | 용도 |
|---|---|
| `data/processed/metro_emissions_removals_net_by_fuel.xlsx` | **광역(시도) 정본**. long-format: `시도｜지표｜연도｜연료 구분｜값` (1,429행). 지표=총배출량·순배출량·흡수·LULUCF 산림지 |
| `data/processed/municipal_emissions_removals_net_by_fuel.xlsx` | **기초(시군구) 정본**. `시도｜시군구｜지표｜연도｜연료 구분｜값` (20,665행) |

⚠ 단위(천 톤 CO₂eq = Gg CO₂eq 추정)는 원자료로 확인·확정 필요(methodology §2.5).

## 원천 데이터 (`data/raw/`)

| 파일 | 용도 |
|---|---|
| `data/raw/regional_ghg_2025/regional_ghg_2025_NN_<region>.xlsx` | 17개 시도 원천 통계 (01 seoul ~ 17 jeju) + `regional_ghg_statistics_2025.zip` 번들 |
| `data/raw/national_inventory/national_ghg_inventory_1990_2023_ipcc2006.xlsx` | 국가 인벤토리 '06지침 — 지역 Σ 정합성 대조 기준 (validation §3) |
| `data/raw/national_inventory/national_ghg_inventory_1990_2023_ipcc1996.xlsx` | 국가 인벤토리 '96지침 — vintage 교차검증 |
| `data/raw/national_inventory/national_ghg_inventory_1990_2023_ipcc1996_2006.zip` | 위 두 인벤토리 원본 zip |

## 경계도 (GIS 정본, `data/raw/boundaries/`)

| 파일 | 용도 |
|---|---|
| `data/raw/boundaries/metro_gir_2024.shp` (+ .shx/.dbf/.prj/.sbn/.sbx/.shp.xml) | 광역 시도 경계 (17 features). 조인키 `CTPRVN_CD`. dbf에 탄소수지 속성 다수 보유 |
| `data/raw/boundaries/municipal_gir_2024.shp` (+ 동반파일) | 기초 시군구 경계 (229 features). 조인키 `SIG_CD` |

- **CRS 확정**: EPSG:5179 (Korea 2000 / Unified CS, UTM-K; TM lon₀ 127.5, scale 0.9996). `.prj`로 확인 완료.
- ⚠ 구 ArcGIS `*.sr.lock`(stale)은 `.migration/stale_locks/`로 격리.

## 참조 문서

| 파일 | 용도 |
|---|---|
| `paper/references/mois_2024_local_admin_districts_population.pdf` | 1인당 정규화 인구·행정구역 코드 (methodology §2.7) |
| `paper/본문/carbon_budget_map_v0.3.hwp` | **논문 정본 초안** (v0.2는 직전본, 같은 폴더) |
| `paper/study_presentation.pptx` | 발표 자료 |

## 과거자료 (`archive/`, git-ignored, 재활용 가능)

| 위치 | 용도 |
|---|---|
| `archive/carbon_budget_paper/` (+ `.zip`) | 이전 분석 산출 — 방법·결과 참조 |
| `archive/output_emi_bal/` (+ `.zip`) | 배출+수지 산출물 (재활용 가능, 정합 확인 후) |
| `archive/carbon_balance.zip` | 탄소수지 산정 관련 과거 자료 |

## 코드·인프라

| 위치 | 용도 |
|---|---|
| `src/carbon_budget/` | **Python 패키지** — config(경로·CRS·단위·코드) / data(ingest) / accounting(순배출·정합) / eda / visualization(choropleth). 각 모듈은 대응 skill 참조 |
| `scripts/reorganize_workspace.py` | 워크스페이스 재편(영문화) 1회성 스크립트. 산출: `.migration/manifest.csv`·`undo_reorganize.py` |
| `pyproject.toml`·`requirements.txt`·`Makefile`·`.gitignore`·`.gitattributes`(LFS) | 패키징·재현·GitHub 설정 |
| `.claude/agents/` | 7개 subagent (research-orchestrator 포함) |
| `.claude/skills/` | 6개 procedural skill |
| `.claude/rules/` | CLAUDE.md 분할 (이 파일들) |
| `.claude/commands/` · `.claude/hooks/` | 슬래시 명령 5종 · hooks 3종 |
| `memory/knowledge/` · `memory/decisions/` · `memory/sessions/` | declarative 지식 · 의사결정 로그 · 세션 로그 |
| `output/{figures,maps}/` · `paper/본문/` · `results/<version_tag>/{budget,accounting,eda,maps,validation}/` | 산출 그림·지도·원고 · 버전 스냅샷 |
| `TASKS.md` | 작업 task list (root) |
