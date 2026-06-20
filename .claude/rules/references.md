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
| `data/raw/boundaries/metro_gir_2024.shp` (+ .shx/.dbf/.prj/.sbn/.sbx/.shp.xml) | 광역 시도 경계 (17 features). 조인키 `CTPRVN_CD`. dbf에 탄소수지 속성 다수 보유 (GIR 공식 탄소데이터 보유 경계) |
| `data/raw/boundaries/municipal_gir_2024.shp` (+ 동반파일) | 기초 시군구 경계 (**229** features). 조인키 `SIG_CD`. dbf에 GIR 공식 탄소수지 속성(총배출·순배출·LULUCF·산림지 등) 보유 |
| `data/boundary2024/{CTPRVN,sig,emd,li}.shp` | 순수 지오메트리 경계 (속성=코드+명칭). CTPRVN 17 / **sig 252** / emd 5,066(읍면동) / li 15,161(리). 다운스케일 모델의 fine-unit 지도화·집계용 |
| `data/boundary2024/dongri_2024.shp` (+ .csv) | **동+리 최종 분할 (파생 정본, 18,816 features = 동 3,655 + 리 15,161)** — `scripts/build_dongri_boundary.py`가 boundary2024의 emd(동)+li(리)에서 생성. 리-부모 읍/면은 emd에서 제거(이중계산 방지, `utils.fine_partition`의 지오메트리 쌍둥이). **GIR 기준으로 정합** — 각 동리의 대표점을 `municipal_gir_2024`에 공간조인해 GIR 시군구(229)/시도(17)로 귀속(행정구→시 통합, 강원 51→42, 군위 대구→경북 등 vintage 자동 정합). 컬럼: `DR_CD`(10자리 법정동코드, 단위키)·`DR_KOR_NM`·`TYPE`(동/리)·`SIG_CD`+`SIG_KOR_NM`(GIR 기초)·`CTPRVN_CD`+`CTP_KOR_NM`(GIR 광역, metro에서 매핑)·`area_ha`(EPSG:5179 지오메트리)·`SIG_B24`(원 boundary2024 시군구코드, 추적용). 동리→시군구→시도 정합(18,816→229→17), 면적 median|diff| 0.00%/max 6.91% vs GIR 지오메트리 |

- **CRS 확정**: EPSG:5179 (Korea 2000 / Unified CS, UTM-K; TM lon₀ 127.5, scale 0.9996). `.prj`로 확인 완료 (boundary2024·dongri_2024 동일).
- **기준은 항상 GIR**: 시군구 vintage 충돌은 GIR로 정합한다. `boundary2024/sig`(252, 시→행정구 분할·강원=51·군위→대구) ≠ `municipal_gir_2024`(229, 시 통합·강원=42). `dongri_2024`는 공간조인으로 **GIR 229 체계에 직접 정합 완료**(크로스워크 불필요); 원 코드는 `SIG_B24`에 보존.
- ⚠ **GIR `area_ha` 속성 신뢰 불가(통합시)**: 예) 수원시 속성 3,335 ha vs 지오메트리 12,097 ha. 면적은 **지오메트리에서 계산**할 것(속성 area_ha 합 9,749,565 ≪ 지오메트리 합 10,008,096).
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
