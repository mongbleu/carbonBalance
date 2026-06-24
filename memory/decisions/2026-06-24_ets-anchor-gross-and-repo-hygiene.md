# 2026-06-24 — dongri gross v0.2 (ETS 점원 앵커) repo 반영 + repo hygiene

> 세션 성격: 주로 **git 위생/배포** 세션. 분석 산출물(`build_gross_downscale_ets.py`, `dongri_gross_downscaled_ets.csv`)은 **직전 세션(2026-06-23 21:58) 생성**, 이번 세션은 이를 커밋·push하고 method를 카탈로그화. **결과 수치는 이번 세션에서 독립 검증하지 않음**.

## 1. dongri gross 다운스케일 v0.2 — ETS 점원 앵커 하이브리드

### 동기
- dongri_budget v0.1 gross는 **토지피복-only Ridge**(8 산림제외 피처) → 공간CV(CTPRVN-grouped 5-fold) 시군구총량 **R²=−0.55±0.68**, in-sample 0.04. 시군구 내부분포가 약함(§한계).
- ETS 명세서가 대형 점원의 실제 위치·배출을 줌 → 토지피복 회귀 대신 **점원을 직접 앵커**로.

### 방법 (스크립트 `scripts/budget/build_gross_downscale_ets.py` 기준 — authoritative)
시군구별 budget gross를 ETS 기여 + 비-ETS 잔차로 분해:
```
ets_sig        = Σ_d ETS_dongri[d]                       # 시군구 내 ETS 합
scale          = min(1, budget_sig / ets_sig)            # ETS>budget이면 ≤1로 캡
ets_contrib[d] = ETS_dongri[d] · scale
nonets_budget  = max(budget_sig − ets_sig, 0)
nonets[d]      = nonets_budget · LC_share[d]             # LC_share = v0.1 토지피복 모델 raw 가중 share
gross[d]       = ets_contrib[d] + nonets[d]
```
- **불변식**: `Σ_{d∈sig} gross[d] == budget_sig` 정확 → **mass-preserving 유지**(시군구 총량 = budget v0.1 정확 보존, dasymetric 성격 유지).
- 입력: `data/processed/ets_admin/ets_dongri_emissions_ts.csv`(2023, ets_map v0.2) + v0.1 LC share.
- 산출: `data/processed/budget/dongri_gross_downscaled_ets.csv` (컬럼 `DR_CD, SIG_CD, ets, ets_contrib, nonets, gross_cal_tCO2`; tCO2).

### baseline(v0.1) 대비
- **공통**: 시군구 총량 = budget gross 정확 보존(|Σ−budget|=0). 양쪽 다 dasymetric.
- **차이**: v0.1은 시군구 내부분포 100% 토지피복 회귀(점원 무시) → 산업 점원 위치 부정확. v0.2는 대형 점원을 ETS 위치로 직접 배치하고 **잔차만** 토지피복 분포에 맡김 → 점원 dongri의 공간정밀 개선 기대.
- ⚠ **정량 개선폭 미측정**: v0.2 전용 결과 리포트 미생성. `data/processed/budget/_validation/gross_downscale_report.txt`(21:27)는 v0.1 토지피복-only 잔존(스크립트 21:58보다 이전) → v0.2 출력의 리포트 아님. 혼동 금지.

### 잔여 약점 / NEXT
- **net 미통합**: 최종 deliverable `dongri_carbon_budget.csv`(net=gross+removal)는 여전히 v0.1 LC-only gross 사용. v0.2 gross를 net에 통합·지도 재생성·스냅샷(dongri_budget v0.2) 필요.
- 결과 검증(점원 dongri top·ETS가 설명하는 budget 비율·v0.1 대비 분포 shift) 미수행.
- ETS 캡(scale≤1)으로 ETS>budget 시군구의 초과분이 비-ETS로 흐르지 않고 잘림 — 회계차(생산기반 ETS ↔ 영토기반 budget) 흡수 방식의 한 선택지. 영향 점검 필요.

## 2. Repo hygiene 결정

### 발견·차단
- `push it` 요청에 `git add .` 실행 시 **`data/interim/`가 비-gitignore 상태**로 38GB를 스테이징하려 함:
  - `data/interim/lc_src/` = **38GB** 5m decimated 래스터(LC2020/2021 tif). `git check-attr filter` = **unspecified → LFS 아님**(생 git에 38GB 유입).
  - `data/interim/lc_raster_tmp/`(261MB gpkg), `kakao_*_cache.json`(3.4MB), `_audit*.txt`·`_*_pivot.csv` 스크래치.
- **결정**: blanket add 중단 → **정본 산출물만 scoped commit**(`build_gross_downscale_ets.py`, `dongri_gross_downscaled_ets.csv`, `_validation/gross_downscale_report.txt`, `.gitignore`).

### .gitignore 보강
- 1차: 개별 규칙(`data/interim/lc_src/`, `kakao_*_cache.json` 등).
- 2차(`gitignore the interim caches too`): **디렉터리 단위로 일반화** — `data/interim/*` + `!data/interim/.gitkeep` + `scripts/**/*.log`. interim 전체(현재·미래 캐시·스크래치 모두) local-only.
- **근거**: interim = 재생성 가능 스크래치. 38GB 래스터·캐시는 비-LFS라 push 부적절. raw 보존 원칙(outputs §5.3)은 `data/raw/`·`data/processed/`에 적용, interim은 제외.

### kakao 캐시 untrack 점검 (`untrack the kakao caches`)
- `git ls-files data/interim/` = `.gitkeep`만. `git log --all -- 'data/interim/kakao_*_cache.json'` = 이력 없음.
- → 캐시는 **과거 한 번도 커밋된 적 없음**(초기 차단으로 진입 자체 봉쇄). `git rm --cached` 불요.

### 결과
- 커밋 2건 push `origin/gis`(github.com/mongbleu/carbonBalance): `33a5790`(deliverables+gitignore), `22dd2a6`(interim 디렉터리 무시). working tree clean(`git status --porcelain` 공백, ahead/behind 0).

## 영향 산출물
- 새 코드/데이터: `scripts/budget/build_gross_downscale_ets.py`, `data/processed/budget/dongri_gross_downscaled_ets.csv` (repo 추적).
- 미변경: `dongri_carbon_budget.csv`·`output/maps/*`·`results/` 스냅샷(v0.2 net 미통합 → dongri_budget v0.1 그대로). 결과 문서화 버전관리(results/ 스냅샷)는 **net 통합·검증 후** 트리거 권장(현재 중간 산출물이라 미트리거).
