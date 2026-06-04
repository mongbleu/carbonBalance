# 2026-06-04 — 워크스페이스 GitHub 레이아웃 재편 (영문화)

## 결정
연구 포트폴리오용 GitHub 공개를 전제로, 한글·평면 구조의 워크스페이스를 **Cookiecutter-Data-Science(CCDS)** 기반 표준 레이아웃 + Python 패키지로 재편하고 **모든 파일명을 영문화**.

## 적용 구조
- `carbon_budget/` (Python 패키지): config·data·accounting·eda·visualization (각 모듈 ↔ `.claude/skills/`)
- `data/{raw/{regional_ghg_2025, national_inventory, boundaries}, interim, processed}`
- `reports/{figures, maps, manuscript}` · `references/` · `results/` · `scripts/` · `archive/`(legacy, git-ignored)
- 패키징: `pyproject.toml`(hatchling) · `requirements.txt` · `Makefile`
- Git: `.gitignore`(zip·archive·locks·caches 제외) + `.gitattributes`(Git LFS: xlsx·shp·dbf·hwp·pdf·pptx) + `README.md` · `data/README.md`

## 실행
- `scripts/reorganize_workspace.py` — 46 파일 move/rename, 8 stale `.sr.lock` → `.migration/stale_locks/` 격리, 빈 `ref/`·`과거자료/` 제거
- 매니페스트 `.migration/manifest.csv`, 되돌리기 `.migration/undo_reorganize.py`
- 검증: shapefile 재로드 OK (metro 17 / municipal 229 features), 패키지 import OK, config 경로 전부 resolve

## 부수 성과
- **CRS 확정**: GIR 2024 .prj = **EPSG:5179** (Korea 2000 / Unified CS, UTM-K; TM lon₀127.5, lat₀38, k0.9996, FE 1,000,000, FN 2,000,000). 기존 open TODO 해소.
- municipal 경계 = **229** features 확인.

## 영향
- `.claude/`(CLAUDE.md·rules 5·skills 3·agents 2·command 1) + `memory/`(data_sources·이 로그) 경로 참조 전면 갱신. 잔여 stale 참조 0 (grep 확인).

## 잔여 약점 / TODO
- **단위 미확정**: 천 톤 CO₂eq(=Gg) 추정 — 원천 통계로 확정 필요.
- **archive/ 내부 legacy 파일**은 영문화하지 않음 (provenance 보존, git-ignored). 의도적 결정.
- 로컬 root 폴더명(`탄소수지논문`)은 미변경 (세션 cwd·.claude 경로 보존) — GitHub repo명은 `gh repo create` 시 영문(예: `korea-regional-carbon-budget`)으로 지정.
- Git 미초기화 — `/github-init` 시 `git lfs install` 선행.
