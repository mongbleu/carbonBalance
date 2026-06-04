# 2026-06-02 — Agent 팀 이식·도메인 적응

## 결정
자매 연구 `E:\5_개인연구\논문-우선구축국\.claude`의 합성지표 6-agent 팀 + 인프라를 본 탄소수지 프로젝트로 이식하고 도메인 적응.

## 변경 내용
- **7-agent 구성**:
  - retarget: research-orchestrator, eda-statistical-analyzer, literature-researcher, self-maintenance-coordinator
  - rename+retarget: data-collection-reviewer → **inventory-data-curator**, indicator-system-designer → **carbon-accounting-designer**
  - 신설: **geospatial-mapping-specialist** (shapefile 조인·CRS·코로플레스)
- **CLAUDE.md + rules 5종** 재작성: methodology(탄소회계), validation-signals(지역Σ↔국가총량), geospatial(CRS·조인·분류), outputs(지도+논문), references(본 프로젝트 파일 카탈로그)
- **skills 6종**: ghg-inventory-data·carbon-budget-accounting·emissions-eda·geospatial-choropleth(신규) + excel-edit-safety·korean-docx-pdf(이식)
- **hooks 3종**: protect_results_immutable(동일) · snapshot_reminder(산정/지도 스크립트로 regex 변경) · check_data_headers → **check_data_schema**(한글헤더 강제 폐지, long-format·단위 점검으로 전환)
- **commands 5종**: update-context(적응) + queue-add/next·github-init/push(이식)

## 근거
- 원본은 country-ranking 합성지표 — 본 연구는 GIS 기반 지역 탄소수지 지도화. 스켈레톤(분배·EDA·문헌·회고)은 전이 가능하나 지표설계 역할은 부적합 → 회계설계로 교체, 지도화 역할 신설.
- 원본의 "data/*.xlsx 영문 snake_case 헤더 강제" 규약은 본 프로젝트 정본 데이터(한글 long-format)와 충돌 → 폐지하고 단위·스키마 점검으로 재설계.

## 잔여 약점 / TODO
- **단위 미확정**: 천 톤 CO₂eq(=Gg) 추정 — 원천 통계로 확정 필요 (methodology §2.5).
- **CRS 미확정**: GIR .prj 원문 미확인 (geospatial §G.2).
- **dbf 기존 수지 속성 vs 신규 산정** 정본 관계 미정.
- `versioning.py` 미생성 (도입 시 §outputs 5.3 스냅샷 활성화).
- 원본의 composite-math/theoretical-foundation 지식은 비전이(도메인 불일치) — 본 프로젝트는 data_sources·domain_glossary로 대체.
