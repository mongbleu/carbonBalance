# TASKS — CarbonBalance

> 분석(src/data/output) + 논문(paper/) 병합 리포지토리. research-orchestrator 워크플로우 기준.

## Open

- [ ] **단위 확정**: 지역 통계 값 단위(천 톤 CO₂eq=Gg 추정) 원천 확인 (methodology §2.5)
- [ ] **노트북 ↔ 새 구조 정합**: `src/*.ipynb`가 repo root 기준 `data/...` 경로로 동작하는지 재실행 확인 (conda env)
- [ ] **분석 데이터 영문화(후속)**: `data/` 한글 파일명(광역2019_BLG 등) → 영문 + 노트북 참조 갱신 (별도 refactor pass)
- [ ] **정합성 검증**: Σ(17 시도) ↔ 국가 인벤토리 총량 대조 (validation §3.1)
- [ ] **광역↔기초 reconcile**: Σ(기초) vs 광역 차이 점검 (carbon-budget-accounting §5)
- [ ] **순배출 검산**: 총배출 − 흡수 = 순배출 (`carbon_budget.accounting.check_identity`)
- [ ] **git 초기화**: `git lfs install` → `git init` → `.gitattributes` 확인 → push
- [ ] **versioning.py 도입**: §outputs 5.3 불변 스냅샷

## Done

- [x] 2026-06-04 — **병합**: carbonBalance + 탄소수지논문 → `E:\CarbonBalance` (349파일·2.98GB, copy→verify 0-mismatch). `scripts/migrate_merge.py`·`verify_merge.py`
- [x] 2026-06-04 — CRS 확정 EPSG:5179 (UTM-K) / municipal 229 features
- [x] 2026-06-02~04 — agent 팀(7) + GitHub 레이아웃 + 패키지 스캐폴딩
